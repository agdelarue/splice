"""Spec proofs for the delivery lifecycle, budget and usage, delivery records and command-line requirements that the
other delivery tests do not already exercise directly."""

from __future__ import annotations

import csv
import dataclasses
import io
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from delivery import lifecycle, usage, usage_cli
from delivery.common import Gh
from delivery.github import LANES, Comment, UnavailableError
from delivery_fakes import DEFAULT_BRANCH, QUEUE_LABEL, REPOSITORY, sample_config, sample_settings
from delivery_world import (
    ANSWER,
    ASSISTANT_LINK,
    DECIDE,
    PROFILES,
    RESULTS,
    SESSION,
    Lead,
    World,
    contract_body,
)

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]


def writes(world: World, start: int = 0) -> list[str]:
    return [name for name, _detail in world.gh.log[start:]]


def completed(world: World) -> Lead:
    """A completed hitl-decide Lead that has not closed yet."""
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    return lead


def record_of(world: World, issue: int, kind: str) -> dict[str, Any]:
    return next(r for r in reversed(world.gh.records(issue)) if r["kind"] == kind)


# Delivery lifecycle ----------------------------------------------------------------------------------------------


@pytest.mark.spec("LIFE-LANE-1")
def test_the_lane_not_a_draft_pr_is_the_lifecycle_state(world: World) -> None:
    assert LANES == ("Draft", "Approved", "Working", "Input needed", "Merging", "Done")
    lead = world.lead()
    lead.commit(src__draft_py="d\n")
    lead.push()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Draft", f"Closes #{lead.issue}\n")
    assert world.gh.pulls[pull.number].draft
    mark = len(world.gh.log)
    outcome = lead.run("status")
    assert outcome["state"] == "Working" and outcome["consistent"], outcome
    assert writes(world, mark) == [] and world.gh.issues[lead.issue].lane == "Working"


@pytest.mark.spec("LIFE-LANE-2")
def test_a_command_illegal_from_the_observed_lane_refuses_and_writes_nothing(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    mark = len(world.gh.log)
    outcome = lead.run("queue")
    assert not outcome["ok"] and not outcome["changed"]
    assert outcome["refusal"]["code"] == "illegal-transition"
    assert writes(world, mark) == [] and world.gh.issues[lead.issue].lane == "Input needed"


# Budget and usage ------------------------------------------------------------------------------------------------


@pytest.mark.spec("BUDGET-SPEND-2")
def test_status_shows_unreadable_spend_as_null_and_partial(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=None, models_used=None, gaps=("session log not located",))
    budget = lead.run("status")["budget"]
    assert budget["spent"] is None and budget["session_spent"] is None and budget["coverage"] == "partial"
    assert budget["budget"] == 500


@pytest.mark.spec("BUDGET-SPEND-5")
def test_proof_queue_and_complete_refuse_at_the_budget_naming_the_budget_pause(world: World) -> None:
    command = "pause --budget --completion PCT --remaining-credits N"
    lead = world.lead()
    lead.commit(src__b_py="b\n")
    lead.push()
    lead.prove()
    world.session = replace(SESSION, credits_used=500.0)
    for refused in (lead.run("proof", RESULTS), lead.run("queue")):
        assert refused["refusal"]["code"] == "budget-reached" and command in refused["refusal"]["reason"]
    world.session = SESSION
    decider = world.lead(DECIDE)
    record = decider.decide()
    world.session = replace(SESSION, credits_used=500.0)
    refused = decider.run("complete", lifecycle.revision(world.gh.issues[decider.issue].body), record)
    assert refused["refusal"]["code"] == "budget-reached" and command in refused["refusal"]["reason"]
    assert world.gh.issues[decider.issue].lane == "Working"


@pytest.mark.spec("BUDGET-SPEND-6")
def test_only_the_budget_limits_a_delivery(world: World) -> None:
    lead = world.lead()
    world.gh.tick(60 * 60 * 48)
    world.session = replace(
        SESSION,
        credits_used=499.0,
        model_calls=1_000_000,
        tokens={"input": 10**12, "cached_input": 10**12, "output": 10**11},
        active_min=60 * 48,
    )
    lead.commit(src__long_py="l\n")
    lead.push()
    assert lead.run("proof", RESULTS)["ok"]
    assert lead.run("queue")["ok"]


@pytest.mark.spec("BUDGET-USAGE-2")
def test_the_usage_record_names_the_observed_model_not_the_tiers(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    assert lead.deliver()["ok"]
    assert lead.cli("watch")["state"] == "Done"
    world.session = replace(SESSION, model="observed-model")
    assert lead.close()["ok"]
    usage = record_of(world, lead.issue, "usage")["usage"]
    assert world.private is not None
    detail = world.private.usage(usage["event"])
    assert detail is not None and detail["model"] == "observed-model" and "effort" not in detail
    assert usage["tier"] == "standard" and "model" not in usage and "effort" not in usage


@pytest.mark.spec("BUDGET-USAGE-5")
def test_one_usage_record_counts_every_rework_round(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.on_poll = lambda gh: gh.finish_active("failure")
    assert lead.cli("watch")["state"] == "Working"
    lead.commit(src__fix_py="fixed\n")
    lead.push()
    lead.prove()
    assert lead.run("queue")["ok"]
    world.on_poll = lambda gh: gh.finish_active()
    assert lead.cli("watch")["state"] == "Done"
    assert lead.close()["ok"]
    usages = [r["usage"] for r in world.gh.records(lead.issue) if r["kind"] == "usage"]
    assert len(usages) == 1
    assert usages[0]["rework_cycles"] == 1 and usages[0]["budget_pauses"] == 0
    assert usages[0]["credits_used"] == SESSION.credits_used


@pytest.mark.spec("BUDGET-USAGE-9", "REC-CLOSE-1")
def test_status_offers_close_again_while_a_marked_closure_lacks_its_usage(world: World) -> None:
    lead = completed(world)
    assert lead.close()["ok"]
    assert (
        lead.cli("status")["final_action"]["rename_chat"]
        == f"Done #{lead.issue} {lead.world.gh.issues[lead.issue].title}"
    )
    comments = world.gh.comments_by_issue[lead.issue]
    (usage,) = [c for c in comments if '"kind":"usage"' in c.body]
    comments.remove(usage)
    reopened = lead.cli("status")
    assert "close" in reopened["final_action"] and "rename_chat" not in reopened["final_action"]
    assert lead.close()["ok"]
    assert [r["kind"] for r in world.gh.records(lead.issue)].count("usage") == 1
    assert (
        lead.cli("status")["final_action"]["rename_chat"]
        == f"Done #{lead.issue} {lead.world.gh.issues[lead.issue].title}"
    )
    comments = world.gh.comments_by_issue[lead.issue]
    (usage,) = [c for c in comments if '"kind":"usage"' in c.body]
    comments.remove(usage)
    (report,) = [c for c in comments if '"flag":"completion-unreported"' in c.body]
    comments[comments.index(report)] = replace(report, body=report.body.replace(',"usage_recorded":true', ""))
    assert (
        lead.cli("status")["final_action"]["rename_chat"]
        == f"Done #{lead.issue} {lead.world.gh.issues[lead.issue].title}"
    )


@pytest.mark.spec("BUDGET-USAGE-8")
def test_status_names_a_mistyped_usage_field_before_close(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lead = completed(world)
    real = world.gh.project_field_types

    def mistyped() -> list[dict[str, Any]]:
        return [{**field, "dataType": "TEXT"} if field["name"] == "Budget" else field for field in real()]

    monkeypatch.setattr(world.gh, "project_field_types", mistyped)
    problems = lead.cli("status")["final_action"]["close"]["usage_fields"]
    (budget,) = [problem for problem in problems if problem.startswith("Budget")]
    assert "TEXT" in budget and "NUMBER" in budget
    assert problems[-1] == "github-setup project --apply creates missing ones"


@pytest.mark.spec("BUDGET-PROFILE-2")
def test_dispatch_refuses_a_tier_without_a_model_before_reserving(profiled: World) -> None:
    world = profiled
    issue = world.issue(contract_body(profile="medium, 500"))
    world.approve(issue)
    without_medium = {"tiers": {name: tier for name, tier in PROFILES["tiers"].items() if name != "medium"}}
    world.gh.settings = sample_settings(sample_config(executionProfiles=without_medium))
    mark = len(world.gh.log)
    refused = world.assistant("dispatch", issue)
    assert refused["refusal"]["code"] == "model-mismatch" and "no configured model" in refused["refusal"]["reason"]
    assert writes(world, mark) == [] and lifecycle.observe(world.gh, issue).reservation is None


@pytest.mark.spec("BUDGET-EXPORT-1", "BUDGET-EXPORT-2", "CLI-TOOL-5")
@pytest.mark.parametrize("since", [None, "2026-11-01"])
@pytest.mark.parametrize("to_file", [False, True])
def test_usage_writes_the_csv_to_a_file_and_reports_its_rows(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    since: str | None,
    to_file: bool,
) -> None:
    from splice import COMMANDS

    assert {"usage", "setup", "upgrade", "install"} <= set(COMMANDS)
    leads = [completed(world) for _ in range(3)]
    comments = []
    for lead, created in zip(
        leads, ["2026-10-31T12:00:00Z", "2026-11-01T00:00:00Z", "2026-11-02T12:00:00Z"], strict=True
    ):
        assert lead.close()["ok"]
        comment = next(c for c in world.gh.comments(lead.issue) if '"kind":"usage"' in c.body)
        comments.append(
            {
                "id": comment.id,
                "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{lead.issue}",
                "html_url": comment.url,
                "body": comment.body,
                "user": {"login": comment.author},
                "created_at": created,
                "updated_at": "2026-11-03T12:00:00Z",
            }
        )
    filler = {**comments[0], "body": None}
    forged = {**comments[2], "id": 10**9, "user": {"login": "mallory"}}
    pages = [[comments[0], *[{**filler, "id": 10**6 + i} for i in range(98)], forged], comments[1:]]
    query = f"&since={since}" if since else ""
    paths = [
        f"repos/{REPOSITORY}/issues/comments?sort=created&direction=asc{query}&per_page=100&page={page}"
        for page in (1, 2)
    ]
    reads: list[str] = []

    def api(
        self: Gh, path: str, data: dict[str, Any] | None = None, *, method: str | None = None
    ) -> list[dict[str, Any]]:
        assert self.repo == REPOSITORY and data is None and method is None
        assert path == paths[len(reads)]
        reads.append(path)
        return pages[len(reads) - 1]

    monkeypatch.setattr(usage_cli, "load_config", lambda **_kw: sample_config())
    monkeypatch.setattr(usage_cli, "repository", lambda: REPOSITORY)
    monkeypatch.setattr(Gh, "api", api)
    mark = len(world.gh.log)
    output = tmp_path / "usage.csv"
    arguments = ["--output", str(output)] if to_file else []
    if since:
        arguments += ["--since", since]
    assert usage_cli.main(arguments) == 0
    stdout = capsys.readouterr().out
    expected = leads[1:] if since else leads
    if to_file:
        assert json.loads(stdout) == {"state": "written", "output": str(output), "rows": len(expected)}
        text = output.read_text(encoding="utf-8")
    else:
        text = stdout
    header, *rows = list(csv.reader(io.StringIO(text)))
    assert header == list(usage.USAGE_FIELDS)
    assert len(rows) == len(expected) and all(len(row) == len(header) for row in rows)
    assert [row[1] for row in rows] == [str(lead.issue) for lead in expected]
    assert reads == paths and writes(world, mark) == []


# Delivery records ------------------------------------------------------------------------------------------------


def latest(world: World, issue: int, kind: str) -> dict[str, Any]:
    return json.loads(json.dumps(record_of(world, issue, kind)))


def malformed(data: dict[str, Any], issue: int) -> bool:
    try:
        lifecycle.check_record(data, issue)
    except ValueError:
        return True
    return False


@pytest.mark.spec("REC-FORMAT-2")
def test_a_record_naming_another_issue_is_malformed(world: World) -> None:
    lead = world.lead()
    record = latest(world, lead.issue, "acknowledgement")
    assert not malformed(record, lead.issue)
    assert malformed(record, lead.issue + 1)
    assert malformed({key: value for key, value in record.items() if key != "evidence"}, lead.issue)
    comments = world.gh.comments_by_issue[lead.issue]
    comments[-1] = replace(comments[-1], body=lifecycle.format_record({**record, "issue": lead.issue + 1}))
    outcome = world.assistant("status", lead.issue)
    assert not outcome["consistent"] and outcome["allowed_commands"] == ["status", "card"]
    assert any("malformed delivery record" in item for item in outcome["discrepancies"])


@pytest.mark.spec("REC-FORMAT-3", "REC-FORMAT-5")
def test_pause_extensions_are_checked(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Budget", ASSISTANT_LINK, {"completion_pct": 50, "remaining_credits": 10})
    pause = latest(world, lead.issue, "pause")
    intervention = pause["intervention"]
    assert intervention == {
        "case": "budget-beyond-delegation",
        "question": intervention["question"],
        "notification_required": True,
    }
    assert world.resolved(intervention["question"], lead.issue, "question") == {"question": "Budget"}
    assert not malformed(pause, lead.issue)
    assert malformed({**pause, "next_actor": ""}, lead.issue)
    assert malformed({**pause, "reason": " "}, lead.issue)
    assert malformed({**pause, "budget": {**pause["budget"], "completion_pct": 120}}, lead.issue)
    assert malformed({**pause, "budget": {**pause["budget"], "remaining_credits": -1}}, lead.issue)
    assert malformed({**pause, "budget": {**pause["budget"], "extra": 1}}, lead.issue)
    for wrong in (
        {"case": "clarification"},
        {"notification_required": False},
        {"question": " "},
        {"lead_chat": "the Lead chat"},
    ):
        assert malformed({**pause, "intervention": {**intervention, **wrong}}, lead.issue), wrong
    missing = {key: value for key, value in intervention.items() if key != "notification_required"}
    assert malformed({**pause, "intervention": missing}, lead.issue)
    # Review and budget extensions go exactly with their cases.
    assert malformed({**pause, "review": {"criterion": "AC-1", "login": "octo"}}, lead.issue)
    signoff = {**intervention, "case": "human-signoff"}
    no_budget = {key: value for key, value in pause.items() if key != "budget"}
    review = {"criterion": "AC-1", "login": "octo"}
    assert not malformed({**no_budget, "intervention": signoff, "review": review}, lead.issue)
    assert malformed({**no_budget, "intervention": signoff, "review": {**review, "at": "now"}}, lead.issue)
    assert malformed({**no_budget, "intervention": signoff}, lead.issue)
    # A legacy pause, written before intervention records, stays well-formed.
    legacy = {key: value for key, value in pause.items() if key != "intervention"}
    assert not malformed(legacy, lead.issue)
    assert not malformed({**legacy, "review": review}, lead.issue)
    copy = Comment(10**9, "u", lifecycle.format_record(pause), "mallory", "")
    assert lifecycle.parse_record(copy, lead.issue, world.gh.settings.trusted_authors) is None


@pytest.mark.spec("REC-FORMAT-6")
def test_answer_extensions_are_checked(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)
    response, resumed = [record for record in world.gh.records(lead.issue) if record["kind"] == "answer"]
    for answer in (response, resumed):
        body = answer["answer"]
        assert not malformed(answer, lead.issue)
        assert malformed({**answer, "answer": {**body, "source": None, "quote": None}}, lead.issue)
        assert malformed({**answer, "answer": {**body, "source": None}}, lead.issue)
        assert malformed({**answer, "answer": {**body, "event": " "}}, lead.issue)
    assert response["answer"]["amendment"] == "none" and "response" not in response["answer"]
    assert resumed["answer"]["response"] and "amendment" not in resumed["answer"]
    body = response["answer"]
    assert malformed({**response, "answer": {k: v for k, v in body.items() if k != "amendment"}}, lead.issue)
    assert malformed({**response, "answer": {**body, "amendment": "maybe"}}, lead.issue)
    assert not malformed({**response, "answer": {**body, "amendment": "required"}}, lead.issue)
    assert malformed({**resumed, "answer": {k: v for k, v in resumed["answer"].items() if k != "response"}}, lead.issue)
    # A delegated extension is recorded Working to Working.
    running = {**response, "from": "Working", "to": "Working"}
    plain = {k: v for k, v in body.items() if k != "amendment"}
    extension = {"limit": 900, "authority": "delegated-assistant", "delegation": "private:" + "0" * 32}
    assert not malformed({**running, "answer": {**plain, "budget": extension}}, lead.issue)
    assert malformed({**running, "answer": plain}, lead.issue)
    for wrong in ({"limit": 0}, {"limit": 9.5}, {"authority": "human"}, {"delegation": None}):
        assert malformed({**running, "answer": {**plain, "budget": {**extension, **wrong}}}, lead.issue), wrong
    assert malformed({**response, "answer": {**body, "budget": extension}}, lead.issue)
    # A legacy answer (no event) keeps the earlier shape: an amendment alone, or a human-approved extension.
    legacy = {"revision": body["revision"], "source": ASSISTANT_LINK, "quote": "Proceed."}
    assert not malformed({**resumed, "answer": {**legacy, "source": None, "quote": None}}, lead.issue)
    human = {"limit": 900, "authority": "human", "delegation": None}
    assert not malformed({**resumed, "answer": {**legacy, "budget": human}}, lead.issue)
    assert malformed({**resumed, "answer": {**legacy, "source": None}}, lead.issue)
    copy = Comment(10**9, "u", lifecycle.format_record(response), "mallory", "")
    assert lifecycle.parse_record(copy, lead.issue, world.gh.settings.trusted_authors) is None


@pytest.mark.spec("REC-FORMAT-7")
def test_closure_records_are_checked(world: World) -> None:
    lead = completed(world)
    assert lead.close()["ok"]
    usage, report, learnings = (latest(world, lead.issue, kind) for kind in ("usage", "report", "learnings"))
    for record in (usage, report, learnings):
        assert not malformed(record, lead.issue)
        assert malformed({**record, "actor": "assistant"}, lead.issue)
    assert malformed({**usage, "from": "Merging"}, lead.issue)
    assert malformed({**learnings, "to": "Working"}, lead.issue)
    assert malformed({**usage, "usage": {**usage["usage"], "coverage": "estimated"}}, lead.issue)
    assert report["usage_recorded"] is True
    assert malformed({**report, "usage_recorded": False}, lead.issue)
    acked = completed(world)
    assert world.assistant("ack", acked.issue, "Lead chat deleted")["ok"]
    ack = latest(world, acked.issue, "ack")
    assert not malformed(ack, acked.issue) and malformed({**ack, "actor": "lead"}, acked.issue)


@pytest.mark.spec("REC-REV-1")
def test_the_contract_revision_digests_the_exact_body_bytes() -> None:
    body = "### Goal\nCafé.\n"
    assert lifecycle.revision(body) == "sha256:" + __import__("hashlib").sha256(body.encode()).hexdigest()
    assert lifecycle.revision(body) != lifecycle.revision(body.rstrip("\n"))
    assert lifecycle.revision(body) != lifecycle.revision(body.replace("\n", "\r\n"))


@pytest.mark.spec("REC-PROOF-1", "REC-PROOF-2")
def test_the_proof_record_binds_the_committed_head_and_its_own_diff(world: World) -> None:
    lead = world.lead()
    lead.commit(src__own_py="own\n")
    base = world.gh.branches[DEFAULT_BRANCH]
    world.gh.advance_main(docs__later_md="later\n")
    tip = lead.repo.head
    lead.prove()
    proof = record_of(world, lead.issue, "proof")
    assert proof["proof"]["base"] == lead.repo.merge_base(world.gh.branches[DEFAULT_BRANCH], tip) == base
    digest = lead.repo.diff_digest(base, tip)
    assert proof["proof"] == {"base": base, "tip": tip, "diff": digest}
    assert proof["subject"] == {"head": tip, "diff": digest, "proof": None}


@pytest.mark.spec("REC-STATE-4")
def test_the_unresolved_pause_active_queue_entry_and_current_proof(world: World) -> None:
    lead = world.lead()
    assert lifecycle.observe(world.gh, lead.issue).proof is None
    lead.prove()
    proven = lifecycle.observe(world.gh, lead.issue)
    assert proven.proof is not None and proven.proof.kind == "proof"
    lead.run("pause", "question", ASSISTANT_LINK)
    assert lifecycle.observe(world.gh, lead.issue).pause is not None
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)
    assert lifecycle.observe(world.gh, lead.issue).pause is None
    assert lead.deliver()["ok"]
    assert lifecycle.observe(world.gh, lead.issue).queue is not None
    world.on_poll = lambda gh: gh.finish_active("failure")
    assert lead.cli("watch")["state"] == "Working"
    assert lifecycle.observe(world.gh, lead.issue).queue is None


@pytest.mark.spec("REC-STATE-5")
def test_a_ci_run_outside_merging_is_an_unauthorized_run(world: World) -> None:
    lead = world.lead()
    lead.commit(src__run_py="r\n")
    lead.push()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Draft", f"Closes #{lead.issue}\n")
    assert world.gh.start_run(world.gh.pulls[pull.number], "someone") is not None
    outcome = lead.run("status")
    assert outcome["state"] == "Working" and not outcome["consistent"]
    assert any(item.startswith("unauthorized-run") for item in outcome["discrepancies"])
    assert outcome["allowed_commands"] == ["status"]


@pytest.mark.spec("REC-OPERATION-1")
def test_a_repeated_release_step_writes_no_second_release_record(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.gh.pulls[lead.pr].state = "closed"
    original = world.gh.set_lane

    def lose_running(number: int, value: str) -> None:
        if value == "Working":
            raise UnavailableError("lane write lost")
        original(number, value)

    world.gh.set_lane = lose_running  # type: ignore[method-assign]
    with pytest.raises(lifecycle.PartialWriteError):
        world.step()
    world.gh.set_lane = original  # type: ignore[method-assign]
    first = [r["operation"] for r in world.gh.records(lead.issue) if r["kind"] == "release"]
    world.step()
    world.step()
    releases = [r["operation"] for r in world.gh.records(lead.issue) if r["kind"] == "release"]
    assert releases == first and len(releases) == 1
    assert world.gh.issues[lead.issue].lane == "Working"


# Command line ----------------------------------------------------------------------------------------------------


@pytest.mark.spec("CLI-RESULT-1")
def test_lifecycle_exit_codes(world: World) -> None:
    lead = world.lead()
    assert lifecycle.exit_code(lead.run("status")) == 0
    refused = lead.run("queue")
    assert refused["refusal"]["code"] == "proof-missing" and lifecycle.exit_code(refused) == 2
    world.gh.crash_after = 1
    outcome = lead.run("pause", "question", ASSISTANT_LINK)
    world.gh.crash_after = None
    assert outcome["remaining"] == ["lane Input needed"] and lifecycle.exit_code(outcome) == 3


@pytest.mark.spec("CLI-RESULT-3")
def test_a_start_whose_lane_write_fails_reports_the_remaining_write(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    world.gh.crash_after = 1
    outcome = lead.run("start")
    world.gh.crash_after = None
    assert not outcome["ok"] and outcome["changed"] is True
    assert outcome["refusal"]["code"] == "state-unavailable" and outcome["refusal"]["retryable"] is True
    assert outcome["remaining"] == ["lane Working"]
    main = world.gh.branches[DEFAULT_BRANCH]
    world.gh.branches[DEFAULT_BRANCH] = world.objects.commit((main,), {**world.objects.files(main), "later": "later\n"})
    assert lead.run("start")["state"] == "Working"
    assert sum(record["kind"] == "acknowledgement" for record in world.gh.records(issue)) == 1


@pytest.mark.spec("CLI-RESULT-2")
def test_a_refusal_carries_one_code_reason_and_retryable(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    outcome = lead.run("queue")
    assert outcome["ok"] is False and outcome["changed"] is False
    assert outcome["refusal"] == {
        "code": "illegal-transition",
        "reason": "queue requires Working; observed Input needed",
        "retryable": False,
    }


@pytest.mark.spec("CLI-RETRY-1")
def test_a_completed_queue_repeated_writes_nothing(world: World) -> None:
    lead = world.lead()
    first = lead.deliver()
    assert first["ok"] and first["changed"]
    mark = len(world.gh.log)
    again = lead.run("queue")
    assert again["ok"] and again["changed"] is False and again["operation"] == first["operation"]
    assert again["evidence"] == first["evidence"] and writes(world, mark) == []


@pytest.mark.spec("CLI-RETRY-3")
def test_queue_rereads_a_lagging_label_every_two_seconds(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lead = world.lead()
    lead.commit(src__label_py="l\n")
    lead.push()
    lead.prove()
    added: list[int] = []
    real_add, real_pull = world.gh.add_label, world.gh.pull

    def add_label(number: int, label: str) -> None:
        real_add(number, label)
        if label == QUEUE_LABEL:
            added.append(world.gh.clock)

    def pull(number: int) -> Any:
        value = real_pull(number)
        if added and world.gh.clock < added[0] + 10:
            return dataclasses.replace(value, labels=value.labels - {QUEUE_LABEL})
        return value

    monkeypatch.setattr(world.gh, "add_label", add_label)
    monkeypatch.setattr(world.gh, "pull", pull)
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        world.gh.tick(int(seconds))

    ctx = dataclasses.replace(lead.ctx, sleep=sleep)
    outcome = lifecycle.execute(ctx, "queue", lambda: lifecycle.queue(ctx))
    assert outcome["ok"] and outcome["state"] == "Merging", outcome
    assert sleeps and set(sleeps) == {lifecycle.READBACK_POLL_SECONDS} and sum(sleeps) >= 10
    assert QUEUE_LABEL in real_pull(lead.pr).labels

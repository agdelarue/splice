"""Lead closure: `close` records learnings, usage (with execution profiles) and the completion report; only then is
the DONE rename offered, the completion message comes last, and the Assistant archives on that report's turn."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
from test_lane_migration import Board

from delivery import lifecycle, queue_step
from delivery.github import DONE, LANES, UnavailableError
from delivery_world import (
    ANSWER,
    ASSISTANT_LINK,
    DECIDE,
    LEARNING,
    LEGACY_PROFILE,
    LEGACY_RESULTS,
    NOTIFICATION,
    RESULTS,
    SESSION,
    Lead,
    World,
    legacy_body,
    legacy_pause_answered,
)

if TYPE_CHECKING:
    from collections.abc import Callable

pytest_plugins = ["delivery_fixtures"]


def closure_records(world: World, issue: int) -> list[dict[str, Any]]:
    """The closure checkpoints: learnings, usage and the completion report (not a pause's report)."""
    return [
        record
        for record in world.gh.records(issue)
        if record["kind"] in {"learnings", "usage"}
        or (record["kind"] == "report" and record["report"]["flag"] == "completion-unreported")
    ]


def asks_to_close(lead: Lead, value: dict[str, Any]) -> None:
    """Before close: the final action is close, with no rename and no completion `report` command."""
    assert value["state"] == DONE and value["flags"] == ["completion-unreported"], value
    action = value["final_action"]
    assert set(action) == {"close", "then"} and "rename_chat" not in json.dumps(action)
    assert action["close"]["record"] == f"splice.py lead --issue {lead.issue} close --learnings <FILE> --report <FILE>"
    assert action["close"]["report"] == {"summary": "..."} and "slow-or-flaky" in action["close"]["categories"]
    assert "close" in value["allowed_commands"] and "report" not in value["allowed_commands"]
    assert lead.cli("report", "Completion.")["refusal"]["code"] == "report-missing"


def closed_final_action(lead: Lead, value: dict[str, Any], summary: str = "Delivered.") -> dict[str, Any]:
    """After close: rename first, then the recorded completion report goes to the Assistant last."""
    assert value["state"] == DONE and value["flags"] == [] and "close" not in value["allowed_commands"]
    action = value["final_action"]
    assert list(action) == ["rename_chat", "send_message", "then"]
    assert action["rename_chat"] == f"Done #{lead.issue} {lead.world.gh.issues[lead.issue].title}"
    assert value["private"]["references"][action["send_message"]["session"]] == ASSISTANT_LINK
    message = action["send_message"]["message"]
    assert message["issue"].endswith(f"/{lead.issue}") and message["summary"] == summary
    assert action["then"].startswith("Rename first") and "last action" in action["then"]
    return message


def completed(world: World) -> Lead:
    """A completed no-PR contract: a hitl-decide, or with execution profiles a medium-tier evidence contract approved
    in the legacy work form (usage does not depend on the contract form)."""
    if world.gh.settings.tiers:
        lead = world.lead(legacy_body(outcome="evidence", profile=LEGACY_PROFILE), legacy=True)
        lead.prove(LEGACY_RESULTS)
        assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
        return lead
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    return lead


@pytest.mark.spec("LEARN-ENTRY-1", "LEARN-ENTRY-5", "LEAD-CLOSE-1")
@pytest.mark.spec("LIFE-CLOSE-3", "BUDGET-USAGE-1")
def test_close_records_learnings_and_the_report_content_in_order_without_a_message_link(world: World) -> None:
    """Without execution profiles, usage is still recorded against the contract's Tier and Budget, with no model."""
    lead = completed(world)
    asks_to_close(lead, lead.cli("status"))
    value = lead.close([LEARNING], "All criteria pass.")
    assert value["ok"] and value["changed"] and value["command"] == "close"
    learnings, usage, report = closure_records(world, lead.issue)
    assert [learnings["kind"], usage["kind"], report["kind"]] == ["learnings", "usage", "report"]
    assert value["evidence"] == [r.url for r in lifecycle.observe(world.gh, lead.issue).records[-3:]]
    acceptance = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    assert learnings["learnings"] == {"event": acceptance.url, "entries": [LEARNING], "reviewed": True}
    record = usage["usage"]
    assert record["tier"] == "critical" and record["budget_credits"] == 500
    assert record["credits_used"] == SESSION.credits_used
    assert set(report["report"]) == {"event", "flag", "assistant", "content"} and "message" not in report["report"]
    assert report["report"]["flag"] == "completion-unreported"
    assert world.resolved(report["report"]["assistant"], lead.issue, "assistant") == ASSISTANT_LINK
    assert report["report"]["content"]["criteria"] == acceptance.data["criteria"]
    assert report["report"]["content"]["summary"] == "All criteria pass."
    assert {learnings["operation"], usage["operation"]} == {report["operation"]}
    again = lead.close([LEARNING], "All criteria pass.")
    assert again["ok"] and not again["changed"] and again["operation"] == value["operation"]
    assert lead.close([], "All criteria pass.")["refusal"]["code"] == "invalid-learnings"
    assert lead.close([LEARNING], "Something else.")["refusal"]["code"] == "invalid-report"
    assert len(closure_records(world, lead.issue)) == 3
    closed_final_action(lead, lead.cli("status"), "All criteria pass.")


@pytest.mark.spec("BUDGET-USAGE-6")
def test_close_with_execution_profiles_records_and_mirrors_usage(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    value = lead.close([LEARNING], "All criteria pass.")
    assert value["ok"] and value["skipped_project_fields"] == []
    learnings, usage, report = closure_records(world, lead.issue)
    assert [learnings["kind"], usage["kind"], report["kind"]] == ["learnings", "usage", "report"]
    assert value["evidence"] == [r.url for r in lifecycle.observe(world.gh, lead.issue).records[-3:]]
    acceptance = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    record = usage["usage"]
    assert record["event"] == acceptance.url and record["tier"] == "standard" and record["budget_credits"] == 500
    assert record["credits_used"] == SESSION.credits_used and record["coverage"] == "complete"
    assert record["model"] == SESSION.model and record["tokens"] == SESSION.tokens
    fields = world.gh.fields[lead.issue]
    assert (fields["Tier"], fields["Model"], fields["Budget"], fields["AI credits used"]) == (
        "standard",
        SESSION.model,
        500.0,
        SESSION.credits_used,
    )
    assert (fields["Agent-min"], fields["Elapsed min"], fields["Resource coverage"]) == (
        SESSION.active_min,
        record["elapsed_min"],
        "Complete",
    )
    assert {learnings["operation"], usage["operation"]} == {report["operation"]}
    closed_final_action(lead, lead.cli("status"), "All criteria pass.")


@pytest.mark.spec("BUDGET-USAGE-7")
def test_close_skips_and_reports_project_fields_the_project_lacks(profiled: World) -> None:
    world = profiled
    world.gh.project_field_names = {"Tier", "AI credits used"}
    lead = completed(world)
    value = lead.close()
    assert value["ok"], value
    assert set(value["skipped_project_fields"]) == {
        "Budget",
        "Budget extensions",
        "Models used",
        "Model",
        "Model calls",
        "Input tokens",
        "Cached-input tokens",
        "Output tokens",
        "Agent-min",
        "Elapsed min",
        "Rework cycles",
        "Budget pauses",
        "Resource coverage",
    }
    assert world.gh.fields[lead.issue] == {"Tier": "standard", "AI credits used": SESSION.credits_used}
    assert [r["kind"] for r in closure_records(world, lead.issue)] == ["learnings", "usage", "report"]


@pytest.mark.spec("BUDGET-USAGE-4")
def test_unreadable_usage_stays_null_with_partial_coverage(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.session = replace(SESSION, credits_used=None, models_used=None, gaps=("session log not located",))
    assert lead.close()["ok"]
    usage = closure_records(world, lead.issue)[1]["usage"]
    assert usage["credits_used"] is None and usage["coverage"] == "partial"
    assert "AI credits used" not in world.gh.fields[lead.issue]


def test_close_after_a_merge_reports_the_merged_pr_and_commit(world: World) -> None:
    lead = world.lead()
    lead.commit(src__watched_py="w\n")
    lead.push()
    assert lead.cli("proof", RESULTS)["ok"]
    queued = lead.cli("queue")
    assert queued["state"] == "Merging"
    assert queued["final_action"] == {"rename_chat": f"Merging #{lead.issue} {world.gh.issues[lead.issue].title}"}
    asks_to_close(lead, lead.cli("watch"))
    message = closed_final_action(lead, lead.close())
    assert message["pr"] == world.gh.pull(lead.pr).url
    assert message["merge_commit"] == world.gh.pull(lead.pr).merge_commit
    assert message["criteria"] == RESULTS["criteria"]


@pytest.mark.spec("INSTALL-LANES-1", "INSTALL-LANES-5", "INSTALL-LANES-7", "REC-MIGRATE-3", "REC-TRUST-2")
def test_new_release_close_previews_then_migrates_its_own_old_records_before_validation(
    world: World,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import copy

    from delivery import common, github_setup, lane_migration, lead_cli

    lead = world.lead()
    assert lead.deliver()["ok"]
    assert lead.cli("watch")["state"] == DONE
    settings = world.gh.settings
    reverse = {target: source for source, target in lane_migration.UPGRADE_LANES.items()}
    board = Board(list(lane_migration.UPGRADE_LANES))
    board.project["id"], board.project["field"]["id"], _options = settings.lane_field()
    for card in board.cards:
        card["content"] = None
    for comment in world.gh.comments(lead.issue):
        data = json.loads(comment.body.split("```json\n")[1].rsplit("\n```", 1)[0])
        data.update({"from": reverse[data["from"]], "to": reverse[data["to"]]})
        old = lifecycle.format_record(data)
        saved = board.comment(old, issue=lead.issue)
        saved.update(id=comment.id, html_url=comment.url)
    world.gh.comments_by_issue[lead.issue] = [
        replace(comment, body=saved["body"])
        for comment, saved in zip(world.gh.comments(lead.issue), board.comments, strict=True)
    ]
    world.gh.issues[lead.issue] = replace(world.gh.issues[lead.issue], lane="Completed")
    config = copy.deepcopy(settings.config)
    config[common.PIN_KEY] = "synthetic-new-release"
    config["project"]["statusField"]["options"] = json.loads(
        lane_migration.additive_config(
            json.dumps(
                {
                    "project": {
                        "statusField": {
                            "options": {option["name"]: option["id"] for option in board.project["field"]["options"]}
                        }
                    }
                }
            )
        )
    )["project"]["statusField"]["options"]
    world.gh.settings = replace(settings, config=config, project=config["project"])
    snapshot = copy.deepcopy((config, world.objects.files(lead.repo.head)))
    monkeypatch.setattr(common, "default_pin", lambda *_args: ("synthetic-new-release", "trunk"))
    monkeypatch.setattr(lane_migration, "repository_records", lambda *_args: copy.deepcopy(board.comments))

    def graphql(query: str, **variables: Any) -> dict[str, Any]:
        if 'field(name:"Status")' in query:
            return {"node": copy.deepcopy(board.project)}
        result = board.graphql(query, **variables)
        if "updateProjectV2Field" in query:
            world.gh.issues[lead.issue] = replace(world.gh.issues[lead.issue], lane="Done")
        return result

    def gh(*args: str, **kwargs: Any) -> Any:
        if args[1].endswith(f"/issues/{lead.issue}"):
            return {"labels": [{"name": settings.upgrade_label}]}
        result = board.gh(*args, **kwargs)
        if "--method" in args:
            world.gh.comments_by_issue[lead.issue] = [
                replace(comment, body=next(saved["body"] for saved in board.comments if saved["id"] == comment.id))
                for comment in world.gh.comments(lead.issue)
            ]
        return result

    monkeypatch.setattr(github_setup, "graphql", graphql)
    monkeypatch.setattr(github_setup, "gh", gh)
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: lead.ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: world.step())
    learnings, report = tmp_path / "learnings.json", tmp_path / "report.json"
    learnings.write_text('{"entries": []}\n')
    report.write_text('{"summary": "Delivered."}\n')
    args = ["--issue", str(lead.issue), "close", "--learnings", str(learnings), "--report", str(report)]
    trusted = world.gh.login
    world.gh.login = "untrusted-carol"
    assert lead_cli.main([*args, "--confirm", "attempted-go"]) == 2
    assert json.loads(capsys.readouterr().out)["refusal"]["code"] == "untrusted-author"
    assert board.writes == []
    world.gh.login = trusted
    assert lead_cli.main(args) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["applied"] is False and "final_action" not in preview and board.writes == []
    assert preview["migration"]["affected_comments"] == len(board.comments)
    assert lead_cli.main([*args, "--confirm", preview["migration"]["confirmation"]]) == 0
    closed = json.loads(capsys.readouterr().out)
    closed_final_action(lead, closed)
    assert snapshot == (config, world.objects.files(lead.repo.head))
    assert all(record["from"] in LANES and record["to"] in LANES for record in world.gh.records(lead.issue))
    board.writes.clear()
    assert lead_cli.main(args) == 0
    assert board.writes == []
    closed_final_action(lead, json.loads(capsys.readouterr().out))


@pytest.mark.parametrize(
    "learnings,report",
    [
        ({"entries": [{**LEARNING, "category": "bad-luck"}]}, {"summary": "ok"}),
        ({"entries": []}, {"summary": "  "}),
        ({"entries": []}, {"summary": "ok", "extra": 1}),
        ({"entries": []}, "ok"),
    ],
)
def test_a_malformed_close_body_is_refused_without_writes(world: World, learnings: object, report: object) -> None:
    lead = completed(world)
    mark = len(world.gh.log)
    value = lead.run("close", learnings, report)
    assert value["refusal"]["code"] in {"invalid-learnings", "invalid-report"}
    assert len(world.gh.log) == mark
    assert "close" in lead.run("status")["allowed_commands"]


@pytest.mark.spec("LEARN-ENTRY-5")
def test_an_interrupted_close_finishes_on_retry_without_duplicate_checkpoints(
    profiled: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = profiled
    lead = completed(world)
    world.gh.unavailable_reads.add("project_fields")
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["refusal"]["code"] == "state-unavailable"
    assert [r["kind"] for r in closure_records(world, lead.issue)] == ["learnings", "usage"]
    assert "close" in lead.run("status")["allowed_commands"]
    world.gh.unavailable_reads.clear()
    original = world.gh.comment

    def fail_readback(*args: Any, **kwargs: Any) -> None:
        original(*args, **kwargs)
        raise UnavailableError("readback unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(world.gh, "comment", fail_readback)
        assert not lead.run("close", {"entries": []}, {"summary": "ok"})["ok"]
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["ok"]
    assert [r["kind"] for r in closure_records(world, lead.issue)] == ["learnings", "usage", "report"]


@pytest.mark.parametrize("setup", ["running", "merging"])
def test_close_follows_acceptance_only(world: World, setup: str) -> None:
    lead = world.lead()
    if setup == "merging":
        assert lead.deliver()["ok"]
    assert "close" not in lead.run("status")["allowed_commands"]
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["refusal"]["code"] == "illegal-transition"
    assert closure_records(world, lead.issue) == []


@pytest.mark.spec("LIFE-CLOSE-4")
def test_status_offers_the_done_rename_only_after_close(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    asks_to_close(lead, lead.cli("watch"))
    asks_to_close(lead, lead.cli("status"))
    assert lead.close()["ok"]
    closed_final_action(lead, lead.cli("status"))


def test_an_assistant_ack_does_not_offer_the_rename_before_close(world: World) -> None:
    lead = completed(world)
    assert world.assistant("ack", lead.issue, "Lead chat unavailable; completion relayed")["ok"]
    value = lead.cli("status")
    assert value["flags"] == [] and "close" in value["final_action"] and "rename_chat" not in value["final_action"]
    closed_final_action(lead, lead.close())


@pytest.mark.spec("LEAD-CLOSE-1")
@pytest.mark.spec("LIFE-CLOSE-4")
def test_the_completion_message_is_the_recorded_report_and_comes_after_the_rename(world: World) -> None:
    lead = completed(world)
    message = closed_final_action(lead, lead.close(summary="Done; renamed."), "Done; renamed.")
    report = closure_records(world, lead.issue)[-1]["report"]
    assert message == report["content"]


def test_an_unreported_pause_is_reported_before_the_rename_and_the_completion_message(world: World) -> None:
    """A legacy pause toward the Assistant answered from another source stays unreported until its report; only a
    legacy pause can, since a direct-human pause resumes only after its notification report."""
    lead = world.lead(DECIDE)
    record = lead.decide()
    legacy_pause_answered(world, lead, "human")
    value = lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)
    assert value["flags"] == ["pause-unreported", "completion-unreported"] and "close" in value["final_action"]
    value = lead.close()
    assert value["flags"] == ["pause-unreported"]
    observed = lifecycle.observe(world.gh, lead.issue)
    message = value["final_action"]["send_message"]["message"]
    assert message == {"issue": observed.issue.url, "lead_chat": observed.lead_chat}
    assert value["private"]["references"][message["lead_chat"]] == lead.owner
    assert "rename_chat" not in value["final_action"]
    closed_final_action(lead, lead.cli("report", "Paused on a question."))


@pytest.mark.spec("CLI-RESULT-7", "LIFE-PROOF-5", "LIFE-PROOF-6", "LIFE-PAUSE-6")
def test_stage_renames_preserve_title_at_start_resume_queue_and_observed_release(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    seen = [lead.cli("status")]  # Approved
    seen.append(lead.cli("start"))  # Working
    seen.append(lead.cli("watch"))  # refused outside Merging
    seen.append(lead.cli("pause", "question", ASSISTANT_LINK))  # Input needed
    observed = lifecycle.observe(world.gh, issue)
    assert seen[-1]["report_action"]["send_message"]["message"] == {
        "issue": observed.issue.url,
        "lead_chat": observed.lead_chat,
    }
    assert seen[-1]["private"]["references"][str(observed.lead_chat)] == lead.owner
    seen.append(lead.cli("status"))
    seen.append(lead.cli("resume", lifecycle.revision(world.gh.issues[issue].body), ANSWER))
    queued = lead.deliver()
    assert queued["ok"]
    assert queued["final_action"] == {"rename_chat": f"Merging #{issue} {world.gh.issues[issue].title}"}
    seen.append(lead.cli("status"))  # Merging
    world.on_poll = lambda gh: gh.finish_active("failure")
    seen.append(lead.cli("watch"))  # released to Working
    assert [value["state"] for value in seen] == [
        "Approved",
        "Working",
        None,
        "Input needed",
        "Input needed",
        "Working",
        "Merging",
        "Working",
    ]
    name = f"Working #{issue} {world.gh.issues[issue].title}"
    for index, value in enumerate(seen):
        if index in (1, 5, 7):
            assert value["final_action"] == {"rename_chat": name}
        else:
            assert "final_action" not in value
    assert lead.cli("status")["final_action"] == {"rename_chat": name}


@pytest.mark.spec("CLI-RESULT-7", "LIFE-PROOF-6")
def test_release_applying_a_pause_offers_input_at_report_never_an_intermediate_working_rename(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    pending = lead.cli("pause", "Human decision needed", ASSISTANT_LINK)
    assert pending["pending"] == "release-then-pause" and "final_action" not in pending
    assert world.step()["ok"]
    value = lead.cli("status")
    assert value["state"] == "Input needed" and "final_action" not in value
    reported = lead.cli("report", "Please clarify the boundary.", NOTIFICATION)
    assert reported["ok"], reported
    assert reported["final_action"]["rename_chat"] == f"Input needed #{lead.issue} {world.gh.issues[lead.issue].title}"
    assert (
        "Never say a question is open or pending unless the host shows it waiting for the human's input."
        in reported["final_action"]["then"]
    )
    assert "including agent-started turns" in reported["final_action"]["then"]


def assistant_cli(world: World, issue: int, command: str, *args: Any) -> dict[str, Any]:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    functions = {"status": lifecycle.status, "ack": lifecycle.ack}
    return queue_step.run_command(ctx, command, lambda: functions[command](ctx, *args), step=lambda _ctx: {})


def rewrite_starts(world: World, issue: int, change: Callable[[dict[str, Any]], dict[str, Any] | None]) -> None:
    comments = world.gh.comments_by_issue[issue]
    for index, comment in list(enumerate(comments))[::-1]:
        record = lifecycle.parse_record(comment, issue, world.gh.settings.trusted_authors)
        if record is not None and record.kind == "acknowledgement":
            data = change(json.loads(json.dumps(record.data)))
            if data is None:
                del comments[index]
            else:
                comments[index] = replace(comment, body=lifecycle.format_record(data))


@pytest.mark.spec("LIFE-CLOSE-2")
def test_assistant_is_not_offered_the_archive_before_the_completion_report(world: World) -> None:
    lead = completed(world)
    value = assistant_cli(world, lead.issue, "status")
    assert value["state"] == DONE and value["flags"] == ["completion-unreported"]
    assert value["report_action"]["record"].endswith("close --learnings <FILE> --report <FILE>")
    assert "final_action" not in value


@pytest.mark.spec("ASSIST-SUPERVISE-2")
@pytest.mark.spec("LIFE-CLOSE-5")
def test_assistant_status_offers_the_archive_on_the_turn_of_the_report_message(world: World) -> None:
    lead = completed(world)
    message = closed_final_action(lead, lead.close())
    # The Lead's last action delivers `message`; the Assistant's status on that same turn already finds the record.
    value = assistant_cli(world, lead.issue, "status")
    assert value["flags"] == [] and value["private"]["references"][value["final_action"]["archive_chat"]] == lead.owner
    assert message["lead"] == lead.identity
    refused = assistant_cli(world, lead.issue, "ack", "late")
    assert refused["refusal"]["code"] == "report-missing" and "final_action" not in refused


@pytest.mark.spec("LIFE-CLOSE-6")
def test_assistant_archive_is_offered_after_an_ack_without_closure_learnings(world: World) -> None:
    """`ack` is the path for a Lead that cannot close: the archive follows it without learnings."""
    lead = completed(world)
    assert "final_action" not in assistant_cli(world, lead.issue, "status")  # neither close nor ack yet
    acked = assistant_cli(world, lead.issue, "ack", "Lead chat unavailable; completion relayed")
    assert (
        acked["ok"]
        and acked["flags"] == []
        and acked["private"]["references"][acked["final_action"]["archive_chat"]] == lead.owner
    )
    assert not [record for record in world.gh.records(lead.issue) if record["kind"] == "learnings"]
    status = assistant_cli(world, lead.issue, "status")
    assert status["private"]["references"][status["final_action"]["archive_chat"]] == lead.owner


def test_assistant_is_never_offered_the_archive_before_completion(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    seen = [assistant_cli(world, issue, "status")]  # Approved
    lead = world.dispatch(issue)
    assert lead.cli("start")["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Working
    assert lead.cli("pause", "question", ASSISTANT_LINK)["ok"]
    assert lead.cli("report", "Paused on a question.", NOTIFICATION)["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Input needed, pause reported
    assert lead.cli("resume", lifecycle.revision(world.gh.issues[issue].body), ANSWER)["ok"]
    assert lead.deliver()["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Merging
    assert [value["state"] for value in seen] == ["Approved", "Working", "Input needed", "Merging"]
    assert all("final_action" not in value for value in seen)


def test_assistant_is_not_offered_the_archive_for_an_unbound_owner(world: World) -> None:
    lead = completed(world)
    assert lead.close()["ok"]
    rewrite_starts(world, lead.issue, lambda _data: None)
    value = assistant_cli(world, lead.issue, "status")
    assert value["state"] == DONE and value["facts"]["owner"] is None
    assert "final_action" not in value


def test_assistant_is_not_offered_the_archive_for_a_chat_other_than_the_completing_owner(world: World) -> None:
    lead = completed(world)
    assert lead.close()["ok"]
    other = "asg_" + "0" * 32
    rewrite_starts(
        world,
        lead.issue,
        lambda data: {
            **data,
            "owner": other,
            "acknowledgement": {**data["acknowledgement"], "binding": {"branch": "agents/other", "assignment": other}},
        },
    )
    value = assistant_cli(world, lead.issue, "status")
    assert value["facts"]["owner"] == other
    assert "final_action" not in value


@pytest.mark.parametrize("state", [*LANES, None])
def test_the_result_builder_adds_final_action_only_from_closure_facts(state: str | None) -> None:
    closed = {"rename_chat": "Done #7", "send_message": {"session": ASSISTANT_LINK, "message": {"summary": "ok"}}}
    value = lifecycle.result("status", 7, state=state, closed_action=closed)
    lead = lifecycle.with_final_action(value, "lead")
    assert ("final_action" in lead) == (state == DONE)
    if state == DONE:
        assert lead["final_action"]["rename_chat"] == "Done #7"
    assert "final_action" not in lifecycle.with_final_action(value, "assistant")
    assert "final_action" not in lifecycle.with_final_action(lifecycle.result("status", 7, state=DONE), "lead")


@pytest.mark.spec("BUDGET-USAGE-9", "REC-CLOSE-1")
def test_a_closure_is_closed_only_with_its_usage_record_unless_it_predates_usage_on_every_closure(world: World) -> None:
    lead = completed(world)
    assert lead.close([LEARNING], "All criteria pass.")["ok"]
    observed = lifecycle.observe(world.gh, lead.issue)
    acceptance = observed.latest("acceptance")
    assert observed.closed(acceptance)
    comments = world.gh.comments_by_issue[lead.issue]
    (usage,) = [c for c in comments if '"kind":"usage"' in c.body]
    comments.remove(usage)
    assert not lifecycle.observe(world.gh, lead.issue).closed(acceptance)
    # A legacy closure's report carries no usage_recorded marker: it stays closed without a usage record.
    (report,) = [c for c in comments if '"flag":"completion-unreported"' in c.body]
    legacy = replace(report, body=report.body.replace(',"usage_recorded":true', ""))
    assert legacy.body != report.body
    comments[comments.index(report)] = legacy
    assert lifecycle.observe(world.gh, lead.issue).closed(acceptance)


@pytest.mark.spec("BUDGET-USAGE-8")
def test_status_reports_project_usage_fields_the_usage_record_cannot_be_mirrored_to(world: World) -> None:
    lead = completed(world)
    assert "usage_fields" not in lead.cli("status")["final_action"]["close"]
    world.gh.project_field_names = {"Tier", "Budget"}
    problems = lead.cli("status")["final_action"]["close"]["usage_fields"]
    assert "Model is missing" in problems and "Tier is missing" not in problems
    assert problems[-1] == "github-setup project --apply creates missing ones"

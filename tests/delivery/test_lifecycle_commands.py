"""AC-1: every section 1 transition and command — success, ordered writes with readback, idempotent retry after
each partial write, and every listed refusal code."""

from __future__ import annotations

import copy
import dataclasses
import json
import subprocess
from typing import TYPE_CHECKING, Any

import pytest

from delivery import github, lead_cli, lifecycle, queue_step, specs
from delivery.github import Worktree
from delivery_fakes import (
    BINDING_KEY,
    DEFAULT_BRANCH,
    QUEUE_CONTEXT,
    QUEUE_LABEL,
    READY_LABEL,
    REPO_URL,
    TAKEN_LABEL,
    lead_checkout,
)
from delivery_world import (
    ANSWER,
    APPROVAL,
    ASSISTANT_LINK,
    CRITERIA,
    DECISION,
    DISCARD,
    DISPOSITION,
    LEGACY_RESULTS,
    NOTIFICATION,
    RESULTS,
    SUBJECT,
    Lead,
    World,
    contract_body,
    legacy_body,
)
from test_specs import PRODUCT, index_doc, python_test, spec

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]


def table(*rows: str) -> str:
    """An Acceptance criteria table with these `AC | Criterion | Judged by | Evidence` rows."""
    return "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n" + "\n".join(f"| {row} |" for row in rows)


NO_CHANGE = "AC-9 | No specified behavior changes | hard: spec check | checker output"


# A proof judging a changed implemented feature by its independent review verdict.

BUILT = {PRODUCT: spec(status="implemented"), "tests/test_outcome.py": python_test("RPT-EXAMPLE-1")}
REWORDED = BUILT[PRODUCT].replace("report its outcome", "publish its outcome")
FEATURE = PRODUCT + "#reporting"


def review(verdict: str) -> list[dict[str, object]]:
    return [{"feature": FEATURE, "verdict": verdict, "evidence": ["https://example.test/review/independent"]}]


@pytest.mark.spec("SPEC-RUN-5", "CLI-REFUSE-1")
def test_a_changed_implemented_feature_keeps_its_status_only_on_a_mirrors_review_verdict(world: World) -> None:
    world.gh.advance_main(**BUILT)
    lead = world.lead()
    lead.commit(**{PRODUCT: REWORDED})
    missing = lead.run("proof", RESULTS)
    assert missing["refusal"]["code"] == "spec-review-missing" and FEATURE in missing["refusal"]["reason"]
    differs = lead.run("proof", {**RESULTS, "spec_reviews": review("differs")})
    assert differs["refusal"]["code"] == "spec-review-missing" and "must not stay implemented" in str(differs)
    malformed = lead.run("proof", {**RESULTS, "spec_reviews": [{"feature": FEATURE, "verdict": "mirrors"}]})
    assert malformed["refusal"]["code"] == "spec-review-missing"
    unhashable = [{"feature": FEATURE, "verdict": [], "evidence": ["https://example.test/review/independent"]}]
    assert lead.run("proof", {**RESULTS, "spec_reviews": unhashable})["refusal"]["code"] == "spec-review-missing"
    lead.prove({**RESULTS, "spec_reviews": review("mirrors")})
    lead.commit(**{PRODUCT: REWORDED.replace("Status: implemented", "Status: approved")})
    lead.prove({**RESULTS, "spec_reviews": review("differs")})
    unlisted = [
        {"feature": PRODUCT + "#other", "verdict": "mirrors", "evidence": ["https://example.test/review/independent"]}
    ]
    stray = lead.run("proof", {**RESULTS, "spec_reviews": review("differs") + unlisted})
    assert stray["refusal"]["code"] == "spec-review-missing" and "not a changed implemented" in str(stray)


@pytest.mark.spec("SPEC-RUN-6", "SPEC-CONF-5", "CHECK-CONF-4")
@pytest.mark.parametrize("kind", ["afk-deliver", "afk-fix"])
@pytest.mark.parametrize("status", ["implemented", "approved", "proposed"])
@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("The report report stays available.\n", "The report stays available.\n"),
        ("See [Reports](missing.md).\n", "See [Reports](reports.md).\n"),
    ],
)
def test_unnumbered_cleanup_passes_check_and_proof_without_status_assessment(
    world: World, kind: str, status: str, old: str, new: str
) -> None:
    before = {
        PRODUCT: spec(status=status, requirement=old),
        "docs/README.md": index_doc("Documentation", "project", ("Product specs", "product-specs/README.md", "Tree.")),
        "docs/product-specs/README.md": index_doc(
            "Product specs", "project", ("Export", "export/README.md", "Domain.")
        ),
        "docs/product-specs/export/README.md": index_doc(
            "Export", "export", ("Reports", "reports.md", "The documented behavior.")
        ),
    }
    after = {**before, PRODUCT: spec(status=status, requirement=new)}
    world.gh.advance_main(**before)
    subject = "A regression test fails before the fix and passes after; no specified behavior changes"
    lead = world.lead(contract_body(kind=kind, criteria=table(f"AC-1 | {subject} | hard: tests | run link")))
    lead.commit(**after)
    errors = specs.report(after, before, specs.LAYOUT)["errors"]
    results = {
        "criteria": [
            {"id": "AC-1", "verdict": "pass", "subject": subject, "evidence": ["https://example.test/log/cleanup"]}
        ],
        **({"requirements": "no-behavior-change"} if kind == "afk-fix" else {}),
    }
    if status == "proposed":
        assert any("invalid feature status: proposed" in error for error in errors)
        refused = lead.run("proof", {**results, "spec_reviews": review("cleanup")})
        assert not refused["ok"] and "proposed" in refused["refusal"]["reason"]
        return
    assert errors == []
    missing = lead.run("proof", results)
    assert missing["refusal"]["code"] == "spec-review-missing"
    for verdict in ("mirrors", "differs"):
        refused = lead.run("proof", {**results, "spec_reviews": review(verdict)})
        assert refused["refusal"]["code"] == "spec-review-missing"
    lead.prove({**results, "spec_reviews": review("cleanup")})
    assert specs.catalog(after).requirements == {} and specs.test_markers(after) == {}


@pytest.mark.spec("SPEC-RUN-6")
def test_a_meaning_change_needs_conversion_and_a_cleanup_cannot_change_status(world: World) -> None:
    before = {PRODUCT: spec(status="implemented", requirement="Reports stay available.\n")}
    world.gh.advance_main(**before)
    lead = world.lead()
    lead.commit(**{PRODUCT: spec(status="implemented", requirement="Reports are deleted.\n")})
    refused = lead.run("proof", {**RESULTS, "spec_reviews": review("differs")})
    assert refused["refusal"]["code"] == "spec-review-missing" and "convert" in str(refused)
    lead.commit(**{PRODUCT: spec(status="approved", requirement="Reports are deleted.\n")})
    refused = lead.run("proof", {**RESULTS, "spec_reviews": review("cleanup")})
    assert refused["refusal"]["code"] == "spec-review-missing" and "status" in str(refused)
    lead.commit(**{PRODUCT: spec(status="approved")})
    lead.prove({**RESULTS, "spec_reviews": review("differs")})
    lead.commit(**{PRODUCT: spec(status="implemented")})
    refused = lead.run("proof", {**RESULTS, "spec_reviews": review("cleanup")})
    assert refused["refusal"]["code"] == "spec-review-missing"
    lead.prove({**RESULTS, "spec_reviews": review("mirrors")})


def writes(world: World, start: int = 0) -> list[str]:
    return [name for name, _detail in world.gh.log[start:]]


def kinds(world: World, issue: int) -> list[str]:
    return [record["kind"] for record in world.gh.records(issue)]


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"] and not outcome["changed"], outcome
    assert lifecycle.exit_code(outcome) == 2
    return str(outcome["refusal"]["code"])


# Success and ordered writes ------------------------------------------------------------------------------------


INTEGRATION = "python3 -m pytest tests/integration"


def integration_policy(paths: list[str], _base: str, _tip: str | None, _issue: int) -> list[str]:
    """An enforced local-proof policy: any change under src/ selects the integration command."""
    return [INTEGRATION] if any(path.startswith("src/") for path in paths) else []


def passing_commands(required: list[str], results: list[Any]) -> list[str]:
    passed = {
        item.get("command")
        for item in results
        if isinstance(item, dict) and item.get("passed") and item.get("failed") == 0
    }
    return [f"local proof {command}: no passing result" for command in required if command not in passed]


@pytest.mark.spec("LIFE-STATUS-3", "LIFE-STATUS-4")
def test_status_guidance_selects_own_diff_and_template_can_be_recorded(world: World) -> None:
    lead = world.lead(
        body=contract_body(criteria=table("AC-1 | Connection edit path | hard: unit tests | run link", NO_CHANGE))
    )
    lead.commit(src__storage__feature_py="x = 1\n")
    ctx = dataclasses.replace(lead.ctx, local_proof=integration_policy, check_commands=passing_commands)
    mark = len(world.gh.log)
    fetched = list(lead.repo.fetched)

    outcome = lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx))

    assert outcome["ok"], outcome
    assert outcome["local_proof"]["commands"] == [INTEGRATION] and outcome["local_proof"]["enforced"]
    assert outcome["local_proof"]["tip"] == lead.repo.head
    assert outcome["proof_template"] == {
        "criteria": [
            {"id": "AC-1", "verdict": "inconclusive", "subject": "Connection edit path", "evidence": []},
            {"id": "AC-9", "verdict": "inconclusive", "subject": "No specified behavior changes", "evidence": []},
        ],
        "commands": [
            {
                "command": INTEGRATION,
                "head": lead.repo.head,
                "base": outcome["local_proof"]["base"],
                "passed": 0,
                "failed": 0,
                "duration_seconds": 0,
            }
        ],
    }
    assert writes(world, mark) == []
    assert lead.repo.fetched == [*fetched, (world.gh.main_sha(),)]
    assert "proof" not in kinds(world, lead.issue)
    template = outcome["proof_template"]
    template["criteria"][0].update(verdict="pass", evidence=["https://example.test/log/integration"])
    assert refusal(lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, template))) == "invalid-plan"
    template["commands"][0].update(passed=12, duration_seconds=40)
    recorded = lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, template))
    assert recorded["ok"], recorded
    assert world.gh.records(lead.issue)[-1]["criteria"] == template["criteria"]


def test_status_guidance_empty_diff_and_selector_failure(world: World) -> None:
    lead = world.lead()
    ctx = dataclasses.replace(lead.ctx, local_proof=integration_policy)
    outcome = lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx))
    assert outcome["ok"] and outcome["local_proof"]["commands"] == []

    def unavailable(_paths: list[str], _base: str, _tip: str | None, _issue: int) -> list[str]:
        raise lifecycle.UnavailableError("Local proof selection unavailable")

    ctx = dataclasses.replace(ctx, local_proof=unavailable)
    failed = lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx))
    assert not failed["ok"] and failed["refusal"]["code"] == "state-unavailable"
    assert "Local proof selection unavailable" in failed["refusal"]["reason"]
    assert "local_proof" not in failed


@pytest.mark.spec("LIFE-STATUS-5")
def test_status_names_queued_remote_branch_without_changing_assistant_output(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    outcome = lead.cli("status")
    assert outcome["ok"] and outcome["state"] == "Merging"
    assert outcome["facts"]["pr"]["number"] == lead.pr
    assert outcome["facts"]["pr"]["head_ref"] == str(lead.issue)
    assert outcome["facts"]["pr"]["head_ref"] != lead.repo.current_branch
    assert outcome["unboarded_contracts"] == []
    assert "proof_template" not in outcome
    assistant = world.assistant("status", lead.issue)
    assert "head_ref" not in assistant["facts"]["pr"]
    assert "local_proof" not in assistant and "proof_template" not in assistant


def test_approve_writes_checkpoint_then_ready_lane_then_label(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    mark = len(world.gh.log)
    outcome = world.assistant("approve", issue, revision, APPROVAL, "human", None)
    assert outcome["ok"] and outcome["state"] == "Approved" and outcome["changed"]
    assert writes(world, mark) == ["comment", "lane", "add_label"]
    record = world.gh.records(issue)[-1]
    assert record["approval"] == {
        "revision": revision,
        "decision": "approved",
        "authority": "human",
        "source": "session",
        "summary": "The human approved this exact revision in chat.",
        "delegation": None,
    }
    assert READY_LABEL in world.gh.issues[issue].labels


@pytest.mark.spec("LIFE-PROOF-3")
def test_queue_creates_draft_pr_then_checkpoint_stamp_lane_and_label_last(world: World) -> None:
    lead = world.lead()
    lead.commit(src__feature_py="x = 1\n")
    lead.push()
    lead.prove()
    mark = len(world.gh.log)
    outcome = lead.run("queue")
    assert outcome["ok"] and outcome["state"] == "Merging" and outcome["phase"] == "queued"
    assert writes(world, mark) == ["push", "create_pull", "comment", "status", "lane", "add_label"]
    pull = world.gh.pulls[lead.pr]
    assert pull.head_ref == str(lead.issue)
    assert ("push", (str(lead.issue), lead.repo.head)) in world.gh.log[mark:]
    assert lead.repo.current_branch != str(lead.issue)
    assert lead.repo.config_values(f"branch.{lead.repo.current_branch}.{BINDING_KEY}") == [str(lead.issue)]
    assert pull.draft and pull.closing == (lead.issue,) and QUEUE_LABEL in pull.labels
    record = world.gh.records(lead.issue)[-1]
    stamp = world.gh.status_by_sha[pull.head_sha][QUEUE_CONTEXT]
    assert stamp.state == "success"
    assert lifecycle.status_json(stamp) == {"v": 1, "issue": lead.issue, "record": world.gh.comment_id}
    assert record["subject"]["head"] == pull.head_sha and record["pr"] == pull.number


@pytest.mark.parametrize(
    ("outcome_of_push", "lands"),
    [("ok", True), ("rejected", False), ("rejected", True), ("expired", True), ("expired", False)],
    ids=["published", "hook-rejected", "landed", "expired-landed", "expired"],
)
@pytest.mark.spec("QUEUE-PUSH-1")
def test_queue_waits_for_slow_push_and_reports_its_result(
    world: World, monkeypatch: pytest.MonkeyPatch, outcome_of_push: str, lands: bool
) -> None:
    """The push runs without prompts and with a long, finite limit, so a slow pre-push hook finishes; a failed or
    expired push whose remote branch nevertheless holds HEAD counts as pushed and tracks origin/<issue>, any other
    failure reports git's own message."""
    lead = world.lead()
    lead.commit(src__feature_py="x = 1\n")
    lead.push()
    lead.prove()
    real = github.GitRepo(lead.repo.top)
    hook_seconds = 90
    started = world.clock()
    pushes: list[dict[str, Any]] = []
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh -i key")

    def git(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert kwargs["cwd"] == lead.repo.top and kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        command = args[3]
        if command in {"push", "ls-remote"}:
            assert kwargs["env"]["GIT_SSH_COMMAND"] == "ssh -i key -o BatchMode=yes"
        if command == "push":
            assert args[3:] == ["push", "--set-upstream", "origin", f"HEAD:refs/heads/{lead.issue}"]
            pushes.append(kwargs)
            assert kwargs["timeout"] == github.PUSH_SECONDS > hook_seconds
            world.gh.tick(hook_seconds)
            if lands:
                world.gh.push(str(lead.issue), lead.repo.head)
            if outcome_of_push == "expired":
                raise subprocess.TimeoutExpired(args, kwargs["timeout"])
            rejected = outcome_of_push == "rejected"
            return subprocess.CompletedProcess(args, int(rejected), "", "pre-push hook rejected" if rejected else "")
        assert kwargs["timeout"] == github.GIT_SECONDS
        if command == "rev-parse":
            return subprocess.CompletedProcess(args, 0, lead.repo.head + "\n", "")
        if command == "ls-remote":
            remote = world.gh.branches.get(str(lead.issue))
            return subprocess.CompletedProcess(args, 0, f"{remote}\trefs/heads/{lead.issue}\n" if remote else "", "")
        if command == "symbolic-ref":
            return subprocess.CompletedProcess(args, 0, f"{lead.repo.current_branch}\n", "")
        assert command == "config"
        lead.repo.set_config(args[4], args[5])
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(github.subprocess, "run", git)
    monkeypatch.setattr(lead.repo, "push", real.push)

    outcome = lead.cli("queue")

    assert len(pushes) == 1 and world.clock() - started >= hook_seconds
    if lands:
        assert outcome["ok"] and outcome["state"] == "Merging", outcome
        assert world.gh.branches[str(lead.issue)] == lead.repo.head
        assert world.gh.pulls[lead.pr].head_sha == lead.repo.head
        assert outcome["evidence"]
        if outcome_of_push != "ok":
            branch = lead.repo.current_branch
            assert lead.repo.config_values(f"branch.{branch}.merge") == [f"refs/heads/{lead.issue}"]
            assert lead.repo.config_values(f"branch.{branch}.remote") == ["origin"]
    else:
        assert not outcome["ok"], outcome
        assert lead.cli("status")["state"] == "Working"
        assert outcome["refusal"]["code"] == "state-unavailable"
        message = "pre-push hook rejected" if outcome_of_push == "rejected" else "did not complete"
        assert message in outcome["refusal"]["reason"]
        assert str(lead.issue) not in world.gh.branches
        assert not world.gh.pulls


def test_queue_reuses_an_existing_pr_and_returns_it_to_draft(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    world.gh.push(str(lead.issue), lead.repo.head)
    created = world.gh.create_pull(str(lead.issue), "t", f"Closes #{lead.issue}\n")
    world.gh.pulls[created.number].draft = False
    lead.prove()
    assert lead.run("queue", f"Replacement description\n\nCloses #{lead.issue}\n")["ok"]
    assert len(world.gh.pulls) == 1 and world.gh.pulls[created.number].draft
    assert world.gh.pulls[created.number].body == f"Closes #{lead.issue}\n"


@pytest.mark.spec("LIFE-PROOF-3", "LIFE-PR-1", "LIFE-PR-2", "QUEUE-BODY-1")
@pytest.mark.parametrize("template", [True, False], ids=["template", "no-template"])
def test_queue_creates_pr_with_lead_authored_body(world: World, template: bool) -> None:
    lead = world.lead()
    files = {"src/feature.py": "x = 1\n"}
    if template:
        files[".github/pull_request_template.md"] = "## Summary\n\n## Validation\n"
    lead.commit(**files)
    lead.prove()
    body = (
        "## Summary\n\n<!-- Describe the change -->\n\nPreserve exported columns.\n\n"
        f"## Validation\n\n- [x] `pytest`: passed.\n\nCloses #{lead.issue}<!-- assigned issue -->\n"
    )

    outcome = lead.run("queue", body)

    assert outcome["ok"], outcome
    pull = world.gh.pulls[lead.pr]
    assert pull.body == body
    assert pull.closing == (lead.issue,) and pull.draft


@pytest.mark.spec("LIFE-PR-1", "QUEUE-BODY-1")
@pytest.mark.parametrize(
    "template",
    [
        ".github/pull_request_template.md",
        "PULL_REQUEST_TEMPLATE.md",
        "docs/pull_request_template.md",
        ".github/PULL_REQUEST_TEMPLATE/change.md",
    ],
)
def test_queue_requires_authored_body_for_template_before_push(world: World, template: str) -> None:
    lead = world.lead()
    lead.commit(**{template: "## Summary\n"})
    lead.prove()
    mark = len(world.gh.log)

    outcome = lead.run("queue")

    assert refusal(outcome) == "invalid-pr"
    assert "--body-file" in outcome["refusal"]["reason"]
    assert writes(world, mark) == []


@pytest.mark.spec("LIFE-PR-2", "QUEUE-BODY-1")
def test_queue_without_template_keeps_closing_body(world: World) -> None:
    lead = world.lead()
    lead.commit(src__feature_py="x = 1\n")
    lead.prove()

    assert lead.run("queue")["ok"]

    assert world.gh.pulls[lead.pr].body == f"Closes #{lead.issue}\n"
    assert world.gh.pulls[lead.pr].closing == (lead.issue,)


@pytest.mark.spec("LIFE-PR-2")
@pytest.mark.parametrize("extra", ["other", "additional"])
def test_queue_created_pr_refuses_other_closing_references(world: World, extra: str) -> None:
    lead = world.lead()
    lead.commit(src__feature_py="x = 1\n")
    lead.prove()
    body = "Closes #1\n"
    if extra == "additional":
        body += f"Closes #{lead.issue}\n"

    outcome = lead.run("queue", body)

    assert refusal(outcome) == "invalid-pr"
    assert lead.run("status")["state"] == "Working"
    assert "queue" not in kinds(world, lead.issue)
    assert all(QUEUE_LABEL not in pull.labels for pull in world.gh.pulls.values())


@pytest.mark.spec("LIFE-PR-1", "QUEUE-BODY-1")
@pytest.mark.parametrize(
    "content", [None, b"\xff", b" \n", b"Missing closing reference\n", b"## Summary\n\nAuthored.\n\nCloses #401\n"]
)
def test_queue_cli_reads_body_file(
    world: World,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: bytes | None,
) -> None:
    lead = world.lead()
    lead.commit(**{".github/pull_request_template.md": "## Summary\n"})
    lead.prove()
    body_file = tmp_path / "pr.md"
    if content is not None:
        body_file.write_bytes(content)
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: lead.ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda *_args: {"ok": True})
    mark = len(world.gh.log)

    code = lead_cli.main(["--issue", str(lead.issue), "queue", "--body-file", str(body_file)])
    outcome = json.loads(capsys.readouterr().out)

    if content is not None and content.startswith(b"##"):
        assert code == 0 and outcome["ok"], outcome
        assert world.gh.pulls[lead.pr].body == content.decode()
    else:
        assert code == 2 and refusal(outcome) == "invalid-pr"
        assert writes(world, mark) == []


@pytest.mark.spec("LIFE-PAUSE-1")
def test_pause_in_running_checkpoints_then_needs_input(world: World) -> None:
    lead = world.lead()
    mark = len(world.gh.log)
    outcome = lead.run("pause", "spec contradiction", ASSISTANT_LINK)
    assert outcome["ok"] and outcome["state"] == "Input needed"
    assert writes(world, mark) == ["comment", "lane"]
    next_actor = world.gh.records(lead.issue)[-1]["next_actor"]
    assert world.resolved(next_actor, lead.issue, "assistant") == ASSISTANT_LINK


@pytest.mark.spec("LIFE-PAUSE-2", "CLI-RESULT-6")
def test_pause_in_merging_is_a_durable_request_not_a_lane_change(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    mark = len(world.gh.log)
    outcome = lead.run("pause", "human pause", ASSISTANT_LINK)
    assert outcome["ok"] and outcome["changed"] and outcome["state"] == "Merging"
    assert outcome["pending"] == "release-then-pause" and lifecycle.exit_code(outcome) == 0
    assert writes(world, mark) == ["comment"]
    again = lead.run("pause", "human pause", ASSISTANT_LINK)
    assert again["ok"] and not again["changed"] and writes(world, mark) == ["comment"]


@pytest.mark.spec("LIFE-PAUSE-4", "LIFE-PAUSE-5", "LIFE-PAUSE-8", "REC-INPUT-2", "REC-INPUT-3", "LEAD-EDGE-8")
def test_resume_records_answer_then_running(world: World) -> None:
    """Pause, the verified notification report, the human's quoted answer from the Lead chat recorded in Needs
    input, then resume resolving that pause on the unchanged revision."""
    lead = world.lead()
    paused = lead.run("pause", "question", ASSISTANT_LINK)
    assert set(paused["report_action"]["send_message"]["message"]) == {"issue", "lead_chat"}
    pause_url = paused["evidence"][0]
    reported = lead.cli("report", "Waiting for the human's answer in my chat.", NOTIFICATION)
    assert reported["final_action"]["rename_chat"].startswith(f"Input needed #{lead.issue} ")
    answered = lead.respond("The human decided to use the own diff.", "none")
    assert answered["ok"] and answered["state"] == "Input needed" and "final_action" not in answered
    status = lead.run("status")
    assert status["facts"]["pause"] == pause_url and world.assistant("status", lead.issue)["consistent"]
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.cli("resume", revision)
    assert outcome["ok"] and outcome["state"] == "Working"
    assert outcome["final_action"] == {"rename_chat": f"Working #{lead.issue} {world.gh.issues[lead.issue].title}"}
    assert writes(world, mark) == ["comment", "lane"]
    answer = world.gh.records(lead.issue)[-1]
    assert answer["answer"] == {
        "source": "session",
        "summary": "The human decided to use the own diff.",
        "revision": revision,
        "event": pause_url,
        "response": answered["evidence"][0],
    }
    assert answer["affected"] == [] and lead.run("status")["facts"]["pause"] is None
    again = lead.cli("resume", revision)
    assert again["ok"] and not again["changed"] and again["final_action"] == outcome["final_action"]


def test_report_after_settling_pause_says_no_report_is_owed(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Question resolved", ASSISTANT_LINK)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    lead.run("resume", revision, ANSWER)

    outcome = lead.run("report", "The question is resolved.")

    assert outcome["refusal"]["code"] == "report-missing"
    assert outcome["refusal"]["reason"].startswith("No pause report is owed")


@pytest.mark.spec("LIFE-CLOSE-1", "EXP-END-2", "EXI-OUT-3", "EXI-OUT-4")
def test_complete_evidence_only_checkpoints_lane_then_closes(world: World) -> None:
    lead = world.lead(DISCARD)
    record = lead.prove_discard()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.run("complete", revision)
    assert outcome["ok"] and outcome["state"] == "Done"
    assert writes(world, mark) == ["comment", "lane", "close"]
    acceptance = world.gh.records(lead.issue)[-1]
    decided = [
        {"id": "AC-1", "verdict": "pass", "subject": DECISION, "evidence": [record]},
        {
            "id": "AC-2",
            "verdict": "pass",
            "subject": DISPOSITION,
            "evidence": ["Clean checkout and disposition reviewed"],
        },
    ]
    assert acceptance["kind"] == "acceptance" and acceptance["criteria"] == decided
    assert acceptance["exploration"]["ending"] == "keep-nothing"
    assert "decision_record" not in acceptance and "published" not in acceptance
    assert acceptance["ci"] is None and not world.gh.pulls


@pytest.mark.parametrize("merged", [False, True], ids=["closed", "merged"])
def test_complete_ignores_a_historical_branch_pr_closing_another_issue(world: World, merged: bool) -> None:
    lead = world.lead(DISCARD)
    foreign = world.issue()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Historical delivery", f"Closes #{foreign}\n")
    historical = world.gh.pulls[pull.number]
    historical.state = "closed"
    historical.merge_commit = lead.repo.head if merged else None
    previous = copy.deepcopy(historical)
    lead.prove_discard()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.run("complete", revision)
    assert outcome["ok"] and outcome["state"] == "Done"
    assert writes(world, mark) == ["comment", "lane", "close"]
    assert world.gh.issues[foreign].state == "open" and world.gh.pulls[pull.number] == previous


@pytest.mark.parametrize(
    ("closes", "state"), [("other", "open"), ("own", "open"), ("own", "closed"), ("own", "merged")]
)
@pytest.mark.spec("CONTRACT-CHANGE-2")
def test_complete_refuses_an_open_branch_pr_or_one_closing_this_issue(world: World, closes: str, state: str) -> None:
    lead = world.lead(DISCARD)
    closing = lead.issue if closes == "own" else world.issue()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Delivery", f"Closes #{closing}\n")
    world.gh.pulls[pull.number].state = "open" if state == "open" else "closed"
    world.gh.pulls[pull.number].merge_commit = lead.repo.head if state == "merged" else None
    lead.prove_discard()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    assert refusal(lead.run("complete", revision)) == "not-evidence-only"
    assert writes(world, mark) == [] and world.gh.issues[lead.issue].state == "open"


@pytest.mark.spec("CLI-RESULT-5")
@pytest.mark.spec("CONTRACT-FORM-9")
def test_validate_prints_the_result_and_writes_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """Validating a draft writes no comment, label, field or queue step."""
    issue = world.issue()
    mark = len(world.gh.log)
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: pytest.fail("validate ran a queue step"))
    ctx = world.context(world.assistant_repo, issue, "assistant")
    outcome = queue_step.run_command(ctx, "validate", lambda: lifecycle.validate(ctx, None))
    assert outcome["ok"] and outcome["state"] == "Draft" and not outcome["changed"]
    assert outcome["validated"] == lifecycle.revision(world.gh.issues[issue].body)
    candidate = contract_body("Candidate wording.")
    assert world.assistant("validate", issue, candidate)["validated"] == lifecycle.revision(candidate)
    assert refusal(world.assistant("validate", issue, "nope")) == "invalid-contract"
    assert writes(world, mark) == [] and kinds(world, issue) == []
    assert world.gh.issues[issue].lane == "Draft" and READY_LABEL not in world.gh.issues[issue].labels


@pytest.mark.parametrize("defect", ["missing-field", "post-merge"])
@pytest.mark.spec("CONTRACT-FORM-7")
def test_approve_refuses_an_invalid_contract_without_recording_an_approval(world: World, defect: str) -> None:
    """Approval re-runs every validate check and records nothing for an invalid contract."""
    late = table("AC-1 | The live check on staging passes after merge | hard: live check | log", NO_CHANGE)
    body = contract_body().replace("### References\nNone.\n", "") if defect == "missing-field" else None
    issue = world.issue(body or contract_body(criteria=late))
    mark = len(world.gh.log)
    revision = lifecycle.revision(world.gh.issues[issue].body)
    outcome = world.assistant("approve", issue, revision, APPROVAL, "human", None)
    assert refusal(outcome) == ("invalid-contract" if defect == "missing-field" else "post-merge-evidence")
    assert writes(world, mark) == [] and kinds(world, issue) == []
    assert world.gh.issues[issue].lane == "Draft"


@pytest.mark.spec("CONTRACT-APPROVE-7")
def test_amend_records_old_and_new_approval_then_replaces_the_body(world: World) -> None:
    issue = world.issue()
    old = lifecycle.revision(world.gh.issues[issue].body)
    new_body = contract_body(criteria=CRITERIA.replace("Fixtures pass", "Fixtures pass twice"))
    mark = len(world.gh.log)
    outcome = world.assistant("amend", issue, new_body, old, "The human approved the doubled fixture criterion.")
    assert outcome["ok"] and outcome["contract"] == lifecycle.revision(new_body)
    assert writes(world, mark) == ["comment", "edit_body"]
    record = world.gh.records(issue)[-1]
    assert record["previous_contract"] == old and record["contract"] == lifecycle.revision(new_body)
    assert record["affected"] == ["AC-1"]
    assert record["approval"]["new"] == "The human approved the doubled fixture criterion."


@pytest.mark.spec("LIFE-PAUSE-5", "LIFE-PROOF-2")
@pytest.mark.spec("CONTRACT-APPROVE-7")
def test_amend_invalidates_old_acknowledgement_and_resume_reacknowledges(world: World) -> None:
    lead = world.lead()
    lead.prove()
    lead.run("pause", "contract gap", ASSISTANT_LINK, None, None, "boundary-expansion")
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.notify()["ok"]
    response = lead.respond("Yes, widen it.", "required")["evidence"][0]
    assert refusal(lead.run("resume", old)) == "revision-mismatch"
    new_body = contract_body("Amended work.")
    assert world.assistant("amend", lead.issue, new_body, old, response)["ok"]
    status = lead.run("status")
    assert status["state"] == "Input needed" and status["allowed_commands"] == ["status", "answer", "resume", "pause"]
    outcome = lead.run("resume", lifecycle.revision(new_body))
    assert outcome["ok"]
    assert world.gh.records(lead.issue)[-1]["affected"] == ["AC-1"]
    # The old proof no longer authorizes queueing under the new revision.
    lead.commit(src__x_py="x\n")
    lead.push()
    assert refusal(lead.run("queue")) == "proof-stale"


@pytest.mark.spec("LIFE-SHELVE-1")
def test_shelve_releases_ownership_and_keeps_the_issue_open(world: World) -> None:
    lead = world.lead()
    owner = lead.identity
    lead.run("pause", "human decision", ASSISTANT_LINK)
    mark = len(world.gh.log)
    outcome = world.assistant("shelve", lead.issue, "The human decided to shelve this for now.")
    assert outcome["ok"] and outcome["state"] == "Draft"
    assert writes(world, mark) == ["comment", "remove_label", "remove_label", "lane"]
    issue = world.gh.issues[lead.issue]
    assert issue.state == "open" and not issue.labels & {TAKEN_LABEL, READY_LABEL}
    record = world.gh.records(lead.issue)[-1]["shelve"]
    assert record["previous_owner"] == owner and record["branch"] == lead.repo.current_branch
    assert world.assistant("status", lead.issue)["consistent"]


@pytest.mark.parametrize("reserved", [False, True])
@pytest.mark.spec("LIFE-SHELVE-1", "CLI-RETRY-1")
def test_shelve_returns_unstarted_ready_work_to_not_ready(world: World, reserved: bool) -> None:
    """Shelving before start voids the reservation, its token and the approval."""
    issue = world.issue()
    world.approve(issue)
    token = world.assistant("dispatch", issue)["token"] if reserved else None
    mark = len(world.gh.log)
    outcome = world.assistant("shelve", issue, "The human decided to shelve this for now.")
    assert outcome["ok"] and outcome["state"] == "Draft" and outcome["changed"]
    removed = ["remove_label"] * (2 if reserved else 1)
    assert writes(world, mark) == ["comment", *removed, "lane"]
    assert world.gh.issues[issue].state == "open" and not world.gh.issues[issue].labels & {TAKEN_LABEL, READY_LABEL}
    record = world.gh.records(issue)[-1]
    assert record["kind"] == "shelve" and record["owner"] is None
    assert (record["from"], record["to"]) == ("Approved", "Draft")
    observed = lifecycle.observe(world.gh, issue)
    assert observed.reservation is None and observed.approved(observed.revision) is None
    assert (record["shelve"]["reservation"] is not None) == reserved
    status = world.assistant("status", issue)
    assert status["consistent"] and status["allowed_commands"] == ["status", "validate", "approve", "amend", "card"]
    again = world.assistant("shelve", issue, "The human decided to shelve this for now.")
    assert again["ok"] and not again["changed"] and again["operation"] == outcome["operation"]
    if token is not None:
        world.approve(issue)
        repo = lead_checkout(world.objects, issue, world.gh.branches[DEFAULT_BRANCH], "agents/late")
        world.trees.append(Worktree(repo.top, repo.current_branch))
        repo.trees = list(world.trees)
        late = Lead(world, issue, repo, "agent-host-session://lead/late", token)
        assert refusal(late.run("start")) == "wrong-context"


@pytest.mark.spec("LIFE-SHELVE-2")
def test_shelve_refuses_a_ready_issue_a_lead_started(world: World) -> None:
    lead = world.lead()
    world.gh.issues[lead.issue].lane = "Approved"
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "owner-conflict"


@pytest.mark.spec("REC-STATE-3")
def test_shelving_voids_the_approval_until_the_contract_is_approved_again(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["ok"]
    world.gh.issues[issue].lane = "Approved"  # a manual lane write cannot restore the voided approval
    outcome = world.assistant("status", issue)
    assert not outcome["consistent"] and "approval-missing" in outcome["discrepancies"][0]
    assert refusal(world.assistant("dispatch", issue, None)) == "approval-missing"
    world.gh.issues[issue].lane = "Draft"
    revision = lifecycle.revision(world.gh.issues[issue].body)
    approved = world.assistant("approve", issue, revision, "session", "human", None)
    assert approved["ok"] and approved["state"] == "Approved" and READY_LABEL in world.gh.issues[issue].labels
    status = world.assistant("status", issue)
    assert status["consistent"] and status["allowed_commands"] == ["status", "validate", "dispatch", "shelve", "card"]
    lead = world.dispatch(issue)
    assert lead.run("start")["state"] == "Working"


def test_ready_lane_after_shelving_offers_only_the_shelve_retry(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["ok"]
    world.gh.issues[issue].lane = "Approved"
    assert world.assistant("status", issue)["allowed_commands"] == ["status", "shelve", "card"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert refusal(world.assistant("approve", issue, revision, APPROVAL, "human", None)) == "owner-conflict"
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["state"] == "Draft"
    assert world.assistant("status", issue)["consistent"]


@pytest.mark.spec("LIFE-PROOF-1")
def test_proof_records_results_for_the_gates_table_as_one_checkpoint(world: World) -> None:
    """Results for AC-1 and AC-9 make one proof checkpoint; no plan record is required."""
    lead = world.lead(contract_body(criteria=table("AC-1 | Unit tests pass | hard: unit tests | run link", NO_CHANGE)))
    tip = lead.commit(src__y_py="y\n")
    results = {
        "criteria": [
            {
                "id": "AC-1",
                "verdict": "pass",
                "subject": "Unit tests pass",
                "evidence": ["https://example.test/log/unit"],
            },
            {"id": "AC-9", "verdict": "pass", "subject": "No specified behavior changes", "evidence": ["spec check"]},
        ]
    }
    before = kinds(world, lead.issue)
    mark = len(world.gh.log)
    assert lead.run("proof", results)["ok"]
    assert writes(world, mark) == ["comment"] and kinds(world, lead.issue) == [*before, "proof"]
    proof = world.gh.records(lead.issue)[-1]
    assert proof["proof"]["diff"] == lead.repo.diff_digest(proof["proof"]["base"], tip)


def test_proof_accepts_no_local_commands_for_an_empty_own_diff(world: World) -> None:
    lead = world.lead()
    ctx = dataclasses.replace(lead.ctx, local_proof=integration_policy, check_commands=passing_commands)
    results = {**RESULTS, "commands": []}

    outcome = lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, results))

    assert outcome["ok"], outcome
    proof = world.gh.records(lead.issue)[-1]
    assert proof["kind"] == "proof" and proof["commands"] == []
    assert proof["criteria"] == results["criteria"]


@pytest.mark.parametrize("recorded", ["missing", "failed", "passed"])
@pytest.mark.spec("PLAN-LOCAL-1")
def test_proof_requires_the_local_proof_commands_selected_for_the_own_diff(world: World, recorded: str) -> None:
    """A diff an enforced local-proof policy selects a command for needs that command's passing result."""
    lead = world.lead()
    lead.commit(src__storage__x_py="x\n")
    ctx = dataclasses.replace(lead.ctx, local_proof=integration_policy, check_commands=passing_commands)
    result = {"command": INTEGRATION, "passed": 12, "failed": 0 if recorded == "passed" else 1, "duration_seconds": 40}
    results = {**RESULTS, "commands": [] if recorded == "missing" else [result]}
    outcome = lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, results))
    if recorded == "passed":
        assert outcome["ok"] and world.gh.records(lead.issue)[-1]["commands"] == [result]
    else:
        assert refusal(outcome) == "invalid-plan" and INTEGRATION in outcome["refusal"]["reason"]


# Idempotent retry after each partial write ---------------------------------------------------------------------


def _approve(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    return lambda: world.assistant("approve", issue, revision, APPROVAL, "human", None)


def _start(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    return lambda: lead.run("start")


def _queue(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    lead.commit(src__q_py="q\n")
    lead.push()
    lead.prove()
    return lambda: lead.run("queue")


def _pause(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    return lambda: lead.run("pause", "why", ASSISTANT_LINK)


def _resume(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    lead.run("pause", "why", ASSISTANT_LINK)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    return lambda: lead.run("resume", revision, ANSWER)


def _complete(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead(DISCARD)
    lead.prove_discard()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    return lambda: lead.run("complete", revision)


def _shelve(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    lead.run("pause", "why", ASSISTANT_LINK)
    return lambda: world.assistant("shelve", lead.issue, "The human decided to shelve this for now.")


def _lead_chat(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue)["ok"]
    return lambda: world.assistant("dispatch", issue, "agent-host-session://lead/r")


def _amend(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    old = lifecycle.revision(world.gh.issues[issue].body)
    return lambda: world.assistant("amend", issue, contract_body("Amended."), old, APPROVAL)


SETUPS = {
    "approve": _approve,
    "start": _start,
    "queue": _queue,
    "pause": _pause,
    "resume": _resume,
    "complete": _complete,
    "shelve": _shelve,
    "dispatch-lead": _lead_chat,
    "amend": _amend,
}


def snapshot(world: World) -> dict[str, Any]:
    gh = world.gh
    return {
        "issues": {n: (i.lane, i.state, sorted(i.labels), i.body) for n, i in gh.issues.items()},
        "pulls": {n: (p.draft, sorted(p.labels), p.head_sha) for n, p in gh.pulls.items()},
        "statuses": {sha: {c: (s.state, s.description) for c, s in v.items()} for sha, v in gh.status_by_sha.items()},
        "kinds": {n: kinds(world, n) for n in gh.issues},
        "config": copy.deepcopy(world.objects.config),
    }


@pytest.mark.parametrize("command", sorted(SETUPS))
@pytest.mark.spec("CLI-RETRY-2")
def test_retry_after_each_partial_write_finishes_only_the_remaining_effects(
    command: str, world_factory: Callable[[], World]
) -> None:
    reference = world_factory()
    run = SETUPS[command](reference)
    assert run()["ok"]
    expected = snapshot(reference)
    crash = 0
    while True:
        world = world_factory()
        run = SETUPS[command](world)
        world.gh.crash_after = crash
        first = run()
        world.gh.crash_after = None
        if first["ok"]:
            break
        assert lifecycle.exit_code(first) == 3 and first["changed"] in {True, False}, first
        retried = run()
        assert retried["ok"], (crash, retried["refusal"], first)
        assert snapshot(world) == expected, f"{command}: crash after write {crash}"
        crash += 1
    assert crash >= 1


# Refusal codes --------------------------------------------------------------------------------------------------


@pytest.mark.spec("CONTRACT-APPROVE-1", "CONTRACT-APPROVE-4")
def test_approve_refusals(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert refusal(world.assistant("approve", issue, "sha256:" + "0" * 64, APPROVAL, "human", None)) == (
        "revision-mismatch"
    )
    assert refusal(world.assistant("approve", issue, revision, None, "human", None)) == "approval-missing"
    assert refusal(world.assistant("approve", issue, revision, APPROVAL, "delegated-assistant", None)) == (
        "approval-missing"
    )
    broken = world.issue("not a contract")
    broken_revision = lifecycle.revision("not a contract")
    assert refusal(world.assistant("approve", broken, broken_revision, APPROVAL, "human", None)) == "invalid-contract"
    lead = world.lead()
    current = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(world.assistant("approve", lead.issue, current, APPROVAL, "human", None)) == "illegal-transition"


@pytest.mark.parametrize("problem", ["revision", "source", "delegation", "contract", "stale-approval", "reservation"])
def test_ready_approval_repair_preserves_authority_checks(world: World, problem: str) -> None:
    issue = world.issue(lane="Approved")
    current = lifecycle.revision(world.gh.issues[issue].body)
    contract, source, authority, delegation = current, APPROVAL, "human", None
    expected = "approval-missing"
    if problem == "revision":
        contract, expected = "sha256:" + "0" * 64, "revision-mismatch"
    elif problem == "source":
        source = None
    elif problem == "delegation":
        authority = "delegated-assistant"
    elif problem == "contract":
        world.gh.issues[issue].body = "not a contract"
        contract, expected = lifecycle.revision("not a contract"), "invalid-contract"
    else:
        assert world.assistant("approve", issue, current, APPROVAL, "human", None)["ok"]
        if problem == "stale-approval":
            # A body edited other than through amend or an attested repair (CONTRACT-APPROVE-8).
            world.gh.issues[issue].body += "changed\n"
            contract = lifecycle.revision(world.gh.issues[issue].body)
            expected = "revision-mismatch"
        else:
            assert world.assistant("dispatch", issue, None)["ok"]
            world.gh.comments_by_issue[issue] = [
                c for c in world.gh.comments(issue) if '"kind":"approval"' not in c.body
            ]
            expected = "owner-conflict"
    assert refusal(world.assistant("approve", issue, contract, source, authority, delegation)) == expected


@pytest.mark.parametrize("crash", [0, 1])
def test_ready_approval_repair_retries_after_checkpoint_or_label_failures(world: World, crash: int) -> None:
    issue = world.issue(lane="Approved")
    current = lifecycle.revision(world.gh.issues[issue].body)
    world.gh.crash_after = crash
    first = world.assistant("approve", issue, current, APPROVAL, "human", None)
    assert not first["ok"] and first["refusal"]["code"] == "state-unavailable"
    world.gh.crash_after = None
    assert world.assistant("approve", issue, current, APPROVAL, "human", None)["ok"]
    assert len(world.gh.records(issue)) == 1
    assert READY_LABEL in world.gh.issues[issue].labels


@pytest.mark.spec("CONTRACT-APPROVE-4")
def test_delegated_approval_is_recorded_with_its_delegation(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    delegation = "technical choices inside contracts under #40"
    assert world.assistant("approve", issue, revision, APPROVAL, "delegated-assistant", delegation)["ok"]
    assert world.gh.records(issue)[-1]["approval"]["delegation"] == delegation


def test_start_refusals(world: World) -> None:
    blocker = world.issue()
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    world.gh.issues[issue].blocked_by = (blocker,)  # a prerequisite added after dispatch
    assert refusal(lead.run("start")) == "blocked-dependency"
    world.gh.issues[blocker].state = "closed"
    world.gh.issues[issue].body += "edited\n"
    assert refusal(lead.run("start")) == "revision-mismatch"


@pytest.mark.spec("LIFE-PROOF-2")
@pytest.mark.spec("GATE-JUDGE-3")
def test_queue_refusals(world: World) -> None:
    lead = world.lead()
    lead.repo.is_dirty = True
    assert refusal(lead.run("queue")) == "dirty-worktree"
    lead.repo.is_dirty = False
    lead.commit(src__z_py="z\n")
    assert refusal(lead.run("queue")) == "proof-missing"
    lead.push()
    assert refusal(lead.run("queue")) == "proof-missing"
    assert lead.run("proof", RESULTS)["ok"]
    failing = {
        "criteria": [{"id": "AC-1", "verdict": "fail", "subject": SUBJECT, "evidence": ["https://example.test/log/f"]}]
    }
    assert lead.run("proof", failing)["ok"]
    assert refusal(lead.run("queue")) == "proof-missing"
    assert lead.run("proof", RESULTS)["ok"]
    lead.commit(src__z_py="changed after proof\n")
    lead.push()
    assert refusal(lead.run("queue")) == "proof-stale"


@pytest.mark.spec("LIFE-PR-2")
def test_queue_refuses_invalid_prs_and_unapproved_or_changed_contracts(world: World) -> None:
    lead = world.lead()
    lead.commit(src__p_py="p\n")
    lead.push()
    lead.prove()
    world.gh.create_pull(lead.repo.current_branch or "", "t", f"Closes #{lead.issue}\nCloses #1\n")
    assert refusal(lead.run("queue")) == "invalid-pr"
    world.gh.pulls.clear()
    world.gh.issues[lead.issue].body += "drift\n"
    assert refusal(lead.run("queue")) == "revision-mismatch"


@pytest.mark.spec("LIFE-PR-2")
def test_queue_refusal_names_missing_closing_reference(world: World) -> None:
    lead = world.lead()
    lead.commit(src__p_py="p\n")
    world.gh.branches[str(lead.issue)] = lead.repo.head
    lead.push()
    lead.prove()
    missing_reference = world.gh.create_pull(str(lead.issue), "t", "No closing reference\n")

    outcome = lead.run("queue")

    assert outcome["refusal"]["code"] == "invalid-pr"
    assert outcome["refusal"]["reason"] == (
        f"PR #{missing_reference.number} must include `Closes #{lead.issue}` as its sole closing reference"
    )


def test_queue_refuses_approval_missing(world: World) -> None:
    lead = world.lead()
    lead.commit(src__m_py="m\n")
    lead.push()
    lead.prove()
    comments = world.gh.comments_by_issue[lead.issue]
    world.gh.comments_by_issue[lead.issue] = [c for c in comments if '"kind":"approval"' not in c.body]
    assert refusal(lead.run("queue")) == "approval-missing"


@pytest.mark.spec("LIFE-PAUSE-1", "LIFE-LANE-2")
def test_pause_resume_and_complete_refusals(world: World) -> None:
    lead = world.lead(DISCARD)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(lead.run("pause", " ", ASSISTANT_LINK)) == "reason-missing"
    assert refusal(lead.run("resume", revision, ANSWER)) == "illegal-transition"
    assert refusal(lead.run("complete", revision)) == "proof-missing"
    lead.run("proof", RESULTS)
    assert refusal(lead.run("complete", "sha256:" + "1" * 64)) == "revision-mismatch"
    lead.prove_discard()
    lead.commit(src__c_py="c\n")
    assert refusal(lead.run("complete", revision)) == "not-evidence-only"
    lead.run("pause", "q", ASSISTANT_LINK)
    assert refusal(lead.run("resume", revision, None)) == "invalid-report"
    assert lead.notify()["ok"]
    assert refusal(lead.run("resume", revision, None)) == "answer-missing"
    assert refusal(lead.run("resume", "sha256:" + "2" * 64, ANSWER)) == "revision-mismatch"
    world.gh.issues[lead.issue].body += "unapproved\n"
    changed = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(lead.run("resume", changed, ANSWER)) == "approval-missing"


def test_complete_refuses_unresolved_wait_and_stale_proof(world: World) -> None:
    lead = world.lead(DISCARD)
    lead.prove_discard()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    pause = lifecycle.new_record(
        "pause",
        issue=lead.issue,
        actor="lead",
        owner=lead.owner,
        contract=revision,
        source="Merging",
        target="Input needed",
        operation="00000000-0000-0000-0000-0000000000aa",
        reason="r",
        next_actor="a",
        pending="release-then-pause",
    )
    world.gh.comment(lead.issue, lifecycle.format_record(pause))
    assert refusal(lead.run("complete", revision)) == "unresolved-wait"
    world.gh.comments_by_issue[lead.issue].pop()
    proof = world.gh.comments_by_issue[lead.issue][-1]
    stale = proof.body.replace(revision, "sha256:" + "3" * 64)
    world.gh.comments_by_issue[lead.issue][-1] = type(proof)(proof.id, proof.url, stale, proof.author, proof.created_at)
    assert refusal(lead.run("complete", revision)) == "proof-stale"


@pytest.mark.spec("LIFE-PROOF-1")
@pytest.mark.spec("CONTRACT-APPROVE-8")
def test_proof_refusals(world: World) -> None:
    lead = world.lead()
    assert refusal(lead.run("proof", ["not", "an", "object"])) == "invalid-plan"
    undeclared = {"criteria": [*RESULTS["criteria"], {"id": "AC-9", "verdict": "pass", "subject": "s", "evidence": []}]}
    assert refusal(lead.run("proof", undeclared)) == "invalid-plan"
    assert refusal(lead.run("proof", {**RESULTS, "commands": "python3 x"})) == "invalid-plan"
    assert refusal(lead.run("proof", {**RESULTS, "plan": []})) == "invalid-plan"
    wrong = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": "own diff", "evidence": ["log"]}]}
    refused = lead.run("proof", wrong)
    assert refusal(refused) == "invalid-plan" and "Subject/inputs text verbatim" in refused["refusal"]["reason"]
    world.gh.issues[lead.issue].body += "drift\n"
    assert refusal(lead.run("proof", RESULTS)) == "revision-mismatch"


@pytest.mark.spec("CONTRACT-FORM-7")
def test_validate_refusals(world: World) -> None:
    issue = world.issue()
    assert refusal(world.assistant("validate", issue, "nope")) == "invalid-contract"
    late = contract_body(
        criteria=table("AC-1 | The live check passes | hard: live check | post-merge run link", NO_CHANGE)
    )
    assert refusal(world.assistant("validate", issue, late)) == "post-merge-evidence"


@pytest.mark.parametrize("field", [1, 2, 3])
@pytest.mark.parametrize(
    "workflow",
    [
        "CI",
        "fast gate",
        "premerge",
        "merged",
        "CI passes",
        "CI run URL",
        "pre-merge pass",
        "PR is merged",
        f"merged to {DEFAULT_BRANCH}",
        "GitHub Actions success",
    ],
)
@pytest.mark.spec("CONTRACT-FORM-8")
def test_validate_refuses_required_workflow_owned_criteria(world: World, field: int, workflow: str) -> None:
    issue = world.issue()
    cells = ["AC-1", "Unit tests pass", "hard: unit tests", "test names"]
    cells[field] = f"hard: {workflow}" if field == 2 else workflow
    result = world.assistant("validate", issue, contract_body(criteria=table(" | ".join(cells), NO_CHANGE)))
    assert refusal(result) == "invalid-contract"
    assert "workflow-owned" in result["refusal"]["reason"]
    assert not world.gh.records(issue)


@pytest.mark.parametrize(
    "gate",
    [
        "AC-1 | Unit tests over CI configuration fixtures pass | hard: unit tests | test names",
        "AC-1 | The premerge source implements the policy | agentic: review | source diff",
        "AC-1 | Unit tests over fast gate configuration fixtures pass | hard: unit tests | test names",
        "AC-1 | The merged flag is true for merge result fixtures | hard: unit tests | test names",
        "AC-1 | Integration tests over merge algorithm fixtures pass | hard: integration tests | test names",
    ],
)
def test_validate_allows_local_proof_and_ci_source_review(world: World, gate: str) -> None:
    issue = world.issue()
    assert world.assistant("validate", issue, contract_body(criteria=table(gate, NO_CHANGE)))["ok"]


@pytest.mark.spec("CONTRACT-APPROVE-7")
def test_amend_refusals(world: World) -> None:
    lead = world.lead()
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(world.assistant("amend", lead.issue, contract_body("x"), old, APPROVAL)) == "illegal-transition"
    lead.run("pause", "q", ASSISTANT_LINK)
    assert refusal(world.assistant("amend", lead.issue, contract_body("x"), "sha256:" + "4" * 64, APPROVAL)) == (
        "revision-mismatch"
    )
    assert refusal(world.assistant("amend", lead.issue, "bad", old, APPROVAL)) == "invalid-contract"
    assert refusal(world.assistant("amend", lead.issue, contract_body("x"), old, None)) == "approval-missing"


@pytest.mark.spec("LIFE-SHELVE-2")
def test_shelve_refusals(world: World) -> None:
    lead = world.lead()
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "illegal-transition"
    assert lead.deliver()["ok"]
    lead.run("pause", "q", ASSISTANT_LINK)
    world.gh.issues[lead.issue].lane = "Input needed"  # observed lane without the workflow's release
    assert refusal(world.assistant("shelve", lead.issue, None)) == "approval-missing"
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "queue-active"


@pytest.mark.spec("LIFE-SHELVE-2")
def test_shelve_refuses_an_unsettled_pause(world: World) -> None:
    lead = world.lead()
    world.gh.issues[lead.issue].lane = "Input needed"
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "unresolved-wait"


@pytest.mark.spec("LIFE-START-4", "CLI-CONTEXT-1", "CLI-CONTEXT-3")
def test_every_command_refuses_the_wrong_context(world: World) -> None:
    lead = world.lead()
    primary = world.assistant_repo
    head = primary.head
    as_lead = Lead(world, lead.issue, primary, lead.owner)
    for command in ("status", "start", "queue", "complete"):
        args = (lifecycle.revision(world.gh.issues[lead.issue].body),) if command == "complete" else ()
        assert refusal(as_lead.run(command, *args)) == "wrong-context"
    assert primary.head == head
    ctx = world.context(lead.repo, lead.issue, "assistant")
    outcome = lifecycle.execute(ctx, "validate", lambda: lifecycle.validate(ctx, None))
    assert refusal(outcome) == "wrong-context"
    world.gh.login = "drive-by"
    assert refusal(lead.cli("pause", "q", ASSISTANT_LINK)) == "untrusted-author"


@pytest.mark.spec("CLI-RESULT-1")
def test_unreadable_github_is_state_unavailable_with_exit_3(world: World) -> None:
    lead = world.lead()
    world.gh.unavailable_reads.add("comments")
    outcome = lead.run("status")
    assert not outcome["ok"] and outcome["refusal"]["code"] == "state-unavailable"
    assert lifecycle.exit_code(outcome) == 3


@pytest.mark.parametrize(("lag", "succeeds"), [(10, True), (lifecycle.QUEUE_READBACK_SECONDS + 10, False)])
@pytest.mark.spec("LIFE-PROOF-4", "CLI-RETRY-3")
def test_queue_rereads_a_lagging_pr_readback_for_up_to_60_seconds(
    world: World, monkeypatch: pytest.MonkeyPatch, lag: int, succeeds: bool
) -> None:
    """GitHub shows the new PR's closing issue only after `lag` seconds."""
    lead = world.lead()
    lead.commit(src__lag_py="lag\n")
    lead.push()
    lead.prove()
    created = world.gh.create_pull
    shown_at: list[int] = []

    def lagging_create(branch: str, title: str, body: str) -> Any:
        pull = created(branch, title, body)
        shown_at.append(world.gh.clock + lag)
        return dataclasses.replace(pull, closing_issues=())

    real_pull = world.gh.pull

    def lagging_pull(number: int) -> Any:
        pull = real_pull(number)
        return pull if not shown_at or world.gh.clock >= shown_at[0] else dataclasses.replace(pull, closing_issues=())

    monkeypatch.setattr(world.gh, "create_pull", lagging_create)
    monkeypatch.setattr(world.gh, "pull", lagging_pull)
    start = world.gh.clock
    outcome = lead.run("queue")
    if succeeds:
        assert outcome["ok"] and outcome["refusal"] is None and outcome["state"] == "Merging"
        assert lag <= world.gh.clock - start < lifecycle.QUEUE_READBACK_SECONDS
    else:
        assert outcome["refusal"]["code"] == "state-unavailable" and "readback" in outcome["refusal"]["reason"]
        assert world.gh.clock - start >= lifecycle.QUEUE_READBACK_SECONDS


# Outcome -------------------------------------------------------------------------------------------------------


def test_queue_refuses_a_legacy_evidence_contract(world: World) -> None:
    lead = world.lead(legacy_body(outcome="evidence"), legacy=True)
    lead.commit(src__e_py="e\n")
    lead.push()
    lead.prove(LEGACY_RESULTS)
    mark = len(world.gh.log)
    assert refusal(lead.run("queue")) == "evidence-outcome"
    assert writes(world, mark) == [] and not world.gh.pulls


@pytest.mark.spec("CONTRACT-CHANGE-2")
def test_complete_refuses_a_pull_request_contract(world: World) -> None:
    lead = world.lead()
    lead.prove()
    outcome = lead.run("complete", lifecycle.revision(world.gh.issues[lead.issue].body))
    assert refusal(outcome) == "not-evidence-only" and "queue its PR" in outcome["refusal"]["reason"]


def test_approve_and_amend_record_the_classification(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    typed = {"kind": "afk-deliver"}
    assert world.gh.records(issue)[-1]["classification"] == typed
    validation = world.assistant("validate", issue, None)["validation"]
    assert validation == {
        "revision": lifecycle.revision(world.gh.issues[issue].body),
        "classification": typed,
        "mode": "AFK",
        "profile": {"tier": "standard", "model": None, "budget": 500, "budget_range": {"minimum": 150, "maximum": 800}},
    }


@pytest.mark.spec("CONTRACT-APPROVE-6")
def test_approve_refuses_a_kind_changed_outside_amend(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["ok"]
    world.gh.issues[issue].body = DISCARD
    mark = len(world.gh.log)
    outcome = world.assistant("approve", issue, lifecycle.revision(DISCARD), APPROVAL, "human", None)
    assert refusal(outcome) == "kind-change"
    assert "'hitl-explore'" in outcome["refusal"]["reason"] and writes(world, mark) == []
    world.gh.issues[issue].body = contract_body()
    amended = world.assistant("amend", issue, DISCARD, lifecycle.revision(contract_body()), APPROVAL)
    assert amended["ok"] and world.gh.records(issue)[-1]["classification"] == {"kind": "hitl-explore"}
    assert world.assistant("approve", issue, lifecycle.revision(DISCARD), APPROVAL, "human", None)["ok"]


@pytest.mark.spec("GATE-HUMAN-4")
def test_a_human_gate_passes_only_with_a_comment_by_the_named_account(world: World) -> None:
    lead = world.lead(
        body=contract_body(criteria=CRITERIA + "\n| AC-3 | The sample is approved | human: @alice | comment link |")
    )
    unit = {"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": ["https://example.test/log/unit"]}

    def prove(link: str) -> dict[str, Any]:
        human = {"id": "AC-3", "verdict": "pass", "subject": "The sample is approved", "evidence": [link]}
        return lead.run("proof", {"criteria": [unit, human]})

    assert lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")["ok"]
    mine = world.gh.comment(lead.issue, "Approved.")
    with world.gh.acting("alice"):
        hers = world.gh.comment(lead.issue, "Approved.")
    assert lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)["ok"]
    outcome = prove(mine.url)
    assert refusal(outcome) == "invalid-plan" and "@alice" in outcome["refusal"]["reason"]
    assert prove(hers.url)["ok"]


SHAPE_CRITERIA = (
    "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
    "| AC-1 | @alice accepts the final spec diff on the proven head | human: @alice | acceptance comment |"
)


@pytest.mark.spec("LEAD-SHAPE-6")
def test_a_spec_shaping_acceptance_is_the_named_humans_own_comment_on_the_proven_head(world: World) -> None:
    """A `hitl-spec` acceptance passes only by @alice's own comment citing the head being proven; a spec change
    committed after it needs a new acceptance, and queue merges the accepted head as a pull request."""
    lead = world.lead(body=contract_body(kind="hitl-spec", criteria=SHAPE_CRITERIA))
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    lead.commit(**{"docs/product-specs/app/export.md": "Shaped.\n"})
    head = lead.repo.head

    def prove(*links: str) -> dict[str, Any]:
        verdict = "pass" if links else "inconclusive"
        subject = "@alice accepts the final spec diff on the proven head"
        entry = {"id": "AC-1", "verdict": verdict, "subject": subject, "evidence": [*links]}
        return lead.run("proof", {"criteria": [entry]})

    (review,) = prove()["human_review"]
    assert review["review"]["commit"] == head
    assert review["next"].endswith(f"--reason 'Human review of AC-1 by @alice on commit {head}' --case human-signoff")
    assert lead.run("pause", "Human review of AC-1 by @alice", ASSISTANT_LINK, None, "AC-1")["ok"]
    mine = world.gh.comment(lead.issue, f"Accepted at {head}.")
    with world.gh.acting("alice"):
        unpinned = world.gh.comment(lead.issue, "Accepted.")
        accepted = world.gh.comment(lead.issue, f"I accept the spec diff at {head[:12]}.")
    assert lead.run("resume", revision, ANSWER)["ok"]
    own = prove(mine.url)
    assert refusal(own) == "invalid-plan" and "a comment by @alice" in own["refusal"]["reason"]
    loose = prove(unpinned.url)
    assert refusal(loose) == "invalid-plan" and f"must cite the proven head {head}" in loose["refusal"]["reason"]
    assert prove(accepted.url)["ok"]

    lead.commit(**{"docs/product-specs/app/export.md": "Shaped again.\n"})
    moved = prove(accepted.url)
    assert refusal(moved) == "invalid-plan"
    assert f"must cite the proven head {lead.repo.head}" in moved["refusal"]["reason"]
    assert lead.run("pause", "Human review of AC-1 by @alice", ASSISTANT_LINK, None, "AC-1")["ok"]
    with world.gh.acting("alice"):
        again = world.gh.comment(lead.issue, f"Accepted at {lead.repo.head}.")
    assert lead.run("resume", revision, ANSWER)["ok"]
    assert prove(again.url)["ok"]
    assert lead.run("queue")["state"] == "Merging"


@pytest.mark.spec("GATE-HUMAN-1", "GATE-HUMAN-2", "GATE-HUMAN-3", "GATE-HUMAN-5", "GATE-HUMAN-6", "GATE-HUMAN-7")
def test_a_pending_human_criterion_asks_for_review_and_waits_for_a_fresh_sign_off(world: World) -> None:
    """Once every other criterion passes, proof and status name the review (who, the exact commit, PR and evidence,
    and the review pause to wait in Input needed). Only a comment by @login newer than a review pause for that
    criterion on the current revision passes it; queue refuses a sign-off a later review pause made stale."""
    lead = world.lead(
        body=contract_body(criteria=CRITERIA + "\n| AC-3 | The sample is approved | human: @alice | sample review |")
    )
    unit = {"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": ["https://example.test/log/unit"]}
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)

    def human(*links: str) -> dict[str, Any]:
        verdict = "pass" if links else "inconclusive"
        return {"id": "AC-3", "verdict": verdict, "subject": "The sample is approved", "evidence": list(links)}

    assert "human_review" not in lead.run("proof", {"criteria": [{**unit, "verdict": "fail"}, human()]})
    proved = lead.run("proof", {"criteria": [unit, human()]})
    (review,) = proved["human_review"]
    assert review["criterion"] == "AC-3" and review["login"] == "@alice"
    assert review["review"] == {"commit": lead.repo.head, "pr": None, "evidence": "sample review"}
    assert review["next"].endswith(
        "pause --review AC-3 --reason 'Human review of AC-3 by @alice on this candidate' --case human-signoff"
    )
    assert lead.run("status")["human_review"] == [review]
    assert refusal(lead.run("queue")) == "proof-missing"

    with world.gh.acting("alice"):
        early = world.gh.comment(lead.issue, "Looks fine.")
    unpaused = lead.run("proof", {"criteria": [unit, human(early.url)]})
    assert refusal(unpaused) == "invalid-plan" and "no review pause recorded" in unpaused["refusal"]["reason"]
    assert refusal(lead.run("pause", "Review", ASSISTANT_LINK, None, "AC-1")) == "invalid-plan"
    assert lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")["ok"]
    form = lead.notify()["final_action"]
    assert (
        "Never say a question is open or pending unless the host shows it waiting for the human's input."
        in form["then"]
    )
    assert 'addressed to the human as "you", never a report to the Assistant.' in form["then"]
    with world.gh.acting("alice"):
        signed = world.gh.comment(lead.issue, "Approved.")
    assert lead.run("resume", revision, ANSWER)["ok"]
    stale = lead.run("proof", {"criteria": [unit, human(early.url)]})
    assert refusal(stale) == "invalid-plan" and "newer than the latest review pause" in stale["refusal"]["reason"]
    assert lead.run("proof", {"criteria": [unit, human(signed.url)]})["ok"]
    assert "human_review" not in lead.run("status")
    # Another review pause makes the sign-off stale again: queue refuses until a new one is proven.
    assert lead.run("pause", "Another look", ASSISTANT_LINK, None, "AC-3")["ok"]
    with world.gh.acting("alice"):
        world.gh.comment(lead.issue, "Still approved.")
    assert lead.run("resume", revision, ANSWER)["ok"]
    queued = lead.run("queue")
    assert refusal(queued) == "proof-stale" and "newer than the latest review pause" in queued["refusal"]["reason"]


def failure_contract(world: World, *, label: bool = True) -> int:
    """A just-filed full CI failure contract: an afk-fix with the failure label, not yet on the Project."""
    body = contract_body(kind="afk-fix", criteria=FIX_CRITERIA)
    labels = {world.gh.settings.failure_label} if label else set()
    return world.gh.add_issue("[CI] Full CI failed", body, lane=None, labels=labels, has_item=False)


FIX_CRITERIA = (
    "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
    "| AC-1 | A regression test fails before the fix and passes after | hard: pytest | run link |"
)


@pytest.mark.parametrize("label", [True, False])
@pytest.mark.spec("CI-FAIL-6")
@pytest.mark.spec("CONTRACT-APPROVE-5")
def test_the_failure_reporter_approves_only_the_failure_contract_it_filed(world: World, label: bool) -> None:
    issue = failure_contract(world, label=label)
    world.gh.add_to_project(issue)
    world.gh.set_lane(issue, "Draft")
    revision = lifecycle.revision(world.gh.issues[issue].body)
    outcome = world.assistant("approve", issue, revision, f"{REPO_URL}/actions/runs/7", "full-failure-reporter", None)
    if label:
        assert outcome["ok"] and world.gh.issues[issue].lane == "Approved"
        assert world.gh.records(issue)[-1]["approval"]["authority"] == "full-failure-reporter"
    else:
        assert refusal(outcome) == "approval-missing"


@pytest.mark.parametrize("trusted", [True, False])
@pytest.mark.spec("CI-FAIL-6")
def test_failure_ready_puts_the_contract_on_the_project_and_approves_it(
    world: World, monkeypatch: pytest.MonkeyPatch, trusted: bool
) -> None:
    from delivery import ci

    issue = failure_contract(world)
    monkeypatch.setattr(
        lifecycle, "cli_context", lambda _cwd, number, role: world.context(world.assistant_repo, number, role)
    )
    monkeypatch.setattr(ci, "run_url", lambda _github, run: f"{REPO_URL}/actions/runs/{run}")
    if not trusted:
        world.gh.login = "someone-else"
    outcome = ci.failure_ready(issue, 7)
    if trusted:
        assert outcome == {"state": "ready", "issue": issue} and world.gh.issues[issue].lane == "Approved"
        assert world.gh.records(issue)[-1]["approval"]["source"] == f"{REPO_URL}/actions/runs/7"
    else:
        assert outcome["state"] == "skipped" and world.gh.issues[issue].lane is None

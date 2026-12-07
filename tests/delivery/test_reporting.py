"""Dispatch-bound native reporting obligations and their evidence-only clearing rules."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

from conftest import cli_module
from delivery import lifecycle
from delivery.github import UnavailableError
from delivery_world import ANSWER, ASSISTANT_LINK, DECIDE, Lead, World

pytest_plugins = ["delivery_fixtures"]

REPORT = "Paused on AC-2: which subject applies? Options: the own diff, or the merged head."


def completed(world: World) -> Lead:
    """A completed evidence-only Lead that has not yet closed."""
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    return lead


def paused(world: World) -> Lead:
    """A Lead paused for the Assistant, so a pause report is owed."""
    lead = world.lead()
    assert lead.run("pause", "question", ASSISTANT_LINK)["ok"]
    return lead


@pytest.mark.spec("LIFE-DISPATCH-1")
def test_dispatch_records_the_assistant_on_the_reservation_and_lead_chat(world: World) -> None:
    lead = world.lead()
    dispatches = [record["dispatch"] for record in world.gh.records(lead.issue) if record["kind"] == "dispatch"]
    assert [record["phase"] for record in dispatches] == ["reservation", "lead"]
    assert all(record["assistant"] == ASSISTANT_LINK for record in dispatches)
    assert lead.run("status")["facts"]["assistant"] == ASSISTANT_LINK


def test_dispatch_requires_assistant_for_new_reservation(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    ctx = world.context(world.assistant_repo, issue, "assistant")
    value = lifecycle.execute(ctx, "dispatch", lambda: lifecycle.dispatch(ctx, None))
    assert value["refusal"]["code"] == "wrong-context"
    assert lifecycle.observe(world.gh, issue).reservation is None


@pytest.mark.spec("LIFE-PAUSE-3", "LIFE-PAUSE-4", "REC-FLAG-1")
def test_pause_report_is_visible_to_both_roles_and_idempotent(world: World) -> None:
    """The checkpoint carries the report text, never a message link; the flag clears."""
    lead = world.lead()
    value = lead.cli("pause", "contract question", ASSISTANT_LINK)
    assert value["flags"] == ["pause-unreported"]
    assert value["report_action"]["send_message"]["session"] == ASSISTANT_LINK
    assert value["report_action"]["send_message"]["message"]["reason"] == "contract question"
    assert "report" in value["allowed_commands"]
    assert world.assistant("status", lead.issue)["flags"] == ["pause-unreported"]
    report = lead.cli("report", REPORT)
    assert report["ok"] and not report["flags"]
    assert report["final_action"] == {"rename_chat": f"INPUT #{lead.issue} {world.gh.issues[lead.issue].title}"}
    assert report["state"] == "Needs input"
    record = world.gh.records(lead.issue)[-1]["report"]
    assert set(record) == {"event", "flag", "assistant", "content"} and record["content"]["summary"] == REPORT
    assert record["content"]["reason"] == "contract question" and record["assistant"] == ASSISTANT_LINK
    count = len(world.gh.records(lead.issue))
    again = lead.cli("report", REPORT)
    assert again["ok"] and not again["changed"] and again["operation"] == report["operation"]
    assert again["final_action"] == report["final_action"]
    assert len(world.gh.records(lead.issue)) == count
    assert not world.assistant("status", lead.issue)["flags"]


def test_merging_pause_returns_report_instruction_without_changing_queue_semantics(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    value = lead.run("pause", "stop for an answer", ASSISTANT_LINK)
    assert value["state"] == "Merging" and value["pending"] == "release-then-pause"
    assert value["flags"] == ["pause-unreported"]
    assert value["report_action"]["send_message"]["session"] == ASSISTANT_LINK


@pytest.mark.parametrize(
    "source,cleared",
    [(ASSISTANT_LINK, True), ("agent-host-session://other", False), ("The human, in the Lead chat", False)],
)
@pytest.mark.spec("REC-FLAG-1")
def test_resume_records_the_quoted_answer_and_only_an_assistant_answer_clears_pause(
    world: World, source: str, cleared: bool
) -> None:
    """The checkpoint carries the quoted answer and its source, never a message link."""
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    value = lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), {**ANSWER, "source": source})
    assert value["ok"] and value["state"] == "Running"
    answer = world.gh.records(lead.issue)[-1]["answer"]
    assert answer["quote"] == ANSWER["quote"] and answer["source"] == source
    assert ("pause-unreported" not in value["flags"]) == cleared


def test_a_human_pause_does_not_require_assistant_reporting(world: World) -> None:
    lead = world.lead()
    value = lead.run("pause", "human decision", "human")
    assert not value["flags"] and value["report_action"] is None


def test_the_same_report_text_for_a_later_pause_records_a_new_report(world: World) -> None:
    """An identical retry is one for the same pause; the same text for a later pause reports that pause."""
    lead = world.lead()
    lead.run("pause", "first question", ASSISTANT_LINK)
    first = lead.run("report", REPORT)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)
    second_pause = lead.run("pause", "second question", ASSISTANT_LINK)
    assert second_pause["flags"] == ["pause-unreported"]
    second = lead.run("report", REPORT)
    assert second["ok"] and second["changed"] and second["operation"] != first["operation"]
    assert second["flags"] == [] and not world.assistant("status", lead.issue)["flags"]
    reports = [record["report"] for record in world.gh.records(lead.issue) if record["kind"] == "report"]
    assert len(reports) == 2 and reports[0]["event"] != reports[1]["event"]
    retry = lead.run("report", REPORT)
    assert retry["ok"] and not retry["changed"] and retry["operation"] == second["operation"]


def test_completion_does_not_silently_clear_a_previous_unreported_pause(world: World) -> None:
    lead = world.lead(DECIDE)
    lead.run("pause", "question", ASSISTANT_LINK)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), {**ANSWER, "source": "human"})
    record = lead.decide()
    value = lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)
    assert value["flags"] == ["pause-unreported", "completion-unreported"]
    first = lead.cli("report", REPORT)
    assert first["flags"] == ["completion-unreported"]
    assert "rename_chat" not in first["final_action"] and "close" in first["final_action"]
    assert lead.cli("report", "Another report.")["refusal"]["code"] == "report-missing"
    assert "rename_chat" in lead.close()["final_action"]


@pytest.mark.spec("LIFE-CLOSE-6", "REC-FLAG-1")
def test_completion_reports_criteria_before_rename_and_ack_is_idempotent(world: World) -> None:
    lead = completed(world)
    status = world.assistant("status", lead.issue)
    assert status["flags"] == ["completion-unreported"] and "ack" in status["allowed_commands"]
    acceptance = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    assert acceptance is not None
    assert status["report_action"]["send_message"]["message"]["criteria"] == acceptance.data["criteria"]
    value = world.assistant("ack", lead.issue, "Lead chat deleted; completion relayed to human")
    assert value["ok"] and not value["flags"]
    assert world.assistant("ack", lead.issue, "Lead chat deleted; completion relayed to human")["changed"] is False
    assert "close" in lead.cli("status")["final_action"]


def test_ack_cannot_clear_a_pause_or_precede_completion(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    assert not world.assistant("ack", lead.issue, "why")["ok"]
    assert lead.run("status")["flags"] == ["pause-unreported"]


@pytest.mark.spec("LIFE-CLOSE-2")
def test_completion_flag_does_not_expire_or_write_during_status(world: World) -> None:
    lead = completed(world)
    world.gh.tick(60 * 60 * 24 * 30)
    count = len(world.gh.log)
    assert lead.cli("status")["flags"] == ["completion-unreported"]
    assert world.assistant("status", lead.issue)["flags"] == ["completion-unreported"]
    assert len(world.gh.log) == count


@pytest.mark.parametrize("role,command", [("lead", "report"), ("assistant", "ack"), ("assistant", "dispatch")])
def test_role_cli_wires_reporting_commands(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    role: str,
    command: str,
) -> None:
    spec = importlib.util.spec_from_file_location(f"{role}_reporting_cli", cli_module(role))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if command == "dispatch":
        issue = world.issue()
        world.approve(issue)
        ctx = world.context(world.assistant_repo, issue, role)
        arguments = ["--assistant", ASSISTANT_LINK]
    else:
        lead = paused(world) if role == "lead" else completed(world)
        issue = lead.issue
        ctx = lead.ctx if role == "lead" else world.context(world.assistant_repo, issue, role)
        body = tmp_path / "report.txt"
        body.write_text(REPORT, encoding="utf-8")
        arguments = ["--body", str(body)] if role == "lead" else ["--source", "Lead chat unavailable"]
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: ctx)
    assert module.main(["--issue", str(issue), command, *arguments]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["command"] == command and value["changed"] and not value["flags"]
    if command == "dispatch":
        assert lifecycle.observe(world.gh, issue).reservation.data["dispatch"]["assistant"] == ASSISTANT_LINK
    elif role == "lead":
        assert value["state"] == "Needs input"
        assert value["final_action"] == {"rename_chat": f"INPUT #{issue} {world.gh.issues[issue].title}"}
    else:
        assert value["final_action"] == {"archive_chat": lead.owner}  # an ack needs no closure learnings


@pytest.mark.parametrize("body", ["", "  \n"])
def test_report_refuses_an_empty_body_without_writes(world: World, body: str) -> None:
    lead = paused(world)
    mark = len(world.gh.log)
    value = lead.run("report", body)
    assert value["refusal"]["code"] == "invalid-report"
    assert "final_action" not in value
    assert len(world.gh.log) == mark
    assert lead.run("status")["flags"] == ["pause-unreported"]


def test_partial_report_write_retries_without_duplicate_checkpoint(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = paused(world)
    original = world.gh.comment

    def fail_readback(*args: Any, **kwargs: Any) -> None:
        original(*args, **kwargs)
        raise UnavailableError("readback unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(world.gh, "comment", fail_readback)
        failed = lead.run("report", REPORT)
        assert not failed["ok"] and "final_action" not in failed
    retried = lead.run("report", REPORT)
    assert retried["ok"]
    assert retried["final_action"] == {"rename_chat": f"INPUT #{lead.issue} {world.gh.issues[lead.issue].title}"}
    assert len([record for record in world.gh.records(lead.issue) if record["kind"] == "report"]) == 1


@pytest.mark.parametrize("body", [ANSWER, {"quote": "only a quote"}, "not json"])
@pytest.mark.spec("LIFE-PAUSE-5")
def test_lead_cli_reads_the_resume_answer_from_its_file(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path, body: object
) -> None:
    spec = importlib.util.spec_from_file_location("lead_answer_cli", cli_module("lead"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lead = paused(world)
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    path = tmp_path / "answer.json"
    path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    code = module.main(["--issue", str(lead.issue), "resume", "--contract", revision, "--answer", str(path)])
    value = json.loads(capsys.readouterr().out)
    if body == ANSWER:
        assert code == 0 and value["state"] == "Running" and not value["flags"]
        assert world.gh.records(lead.issue)[-1]["answer"] == {**ANSWER, "revision": revision}
    else:
        assert code == 2 and value["refusal"]["code"] == "answer-missing"

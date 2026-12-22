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
from delivery_world import ANSWER, ASSISTANT_LINK, DECIDE, NOTIFICATION, Lead, World, legacy_pause_answered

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
    reference = dispatches[0]["assistant"]
    assert all(record["assistant"] == reference for record in dispatches)
    assert world.resolved(reference, lead.issue, "assistant") == ASSISTANT_LINK
    assert lead.run("status")["facts"]["assistant"] == reference


def test_dispatch_requires_assistant_for_new_reservation(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    ctx = world.context(world.assistant_repo, issue, "assistant")
    value = lifecycle.execute(ctx, "dispatch", lambda: lifecycle.dispatch(ctx, None))
    assert value["refusal"]["code"] == "wrong-context"
    assert lifecycle.observe(world.gh, issue).reservation is None


@pytest.mark.spec("LIFE-PAUSE-3", "LIFE-PAUSE-4", "REC-FLAG-1", "REC-INPUT-1", "CLI-INPUT-2", "LEAD-EDGE-4")
def test_pause_report_is_visible_to_both_roles_and_idempotent(world: World) -> None:
    """The report attests the notification already sent, carries the report text (never a message link), clears the
    flag, and only then offers the INPUT rename followed by the native form as a future host action."""
    lead = world.lead()
    value = lead.cli("pause", "contract question", ASSISTANT_LINK)
    assert value["flags"] == ["pause-unreported"] and "final_action" not in value
    action = value["report_action"]
    assert value["private"]["references"][action["send_message"]["session"]] == ASSISTANT_LINK
    message = action["send_message"]["message"]
    observed = lifecycle.observe(world.gh, lead.issue)
    assert message == {"issue": observed.issue.url, "lead_chat": observed.lead_chat}
    assert value["private"]["references"][message["lead_chat"]] == lead.owner
    assert action["record"].endswith("report --body <FILE> --notification <SENT_MESSAGE>")
    assert "report" in value["allowed_commands"]
    assert world.assistant("status", lead.issue)["flags"] == ["pause-unreported"]
    planned = lead.cli("report", "I will notify the Assistant, then open my form.")
    assert planned["refusal"]["code"] == "invalid-report" and "final_action" not in planned
    assert lead.cli("status")["flags"] == ["pause-unreported"]
    report = lead.cli("report", REPORT, NOTIFICATION)
    assert report["ok"] and not report["flags"] and report["state"] == "Input needed"
    form = report["final_action"]
    assert form["rename_chat"] == f"Input needed #{lead.issue} {world.gh.issues[lead.issue].title}"
    references = report["private"]["references"]
    assert references[form["open_form"]["chat"]] == lead.owner
    # The question stays in the Lead chat; the form action carries only the public reason (PRIV-ROUTE-3).
    assert form["open_form"]["reason"] == "contract question" and "question" not in form["open_form"]
    assert "not open yet" in form["then"]
    record = world.gh.records(lead.issue)[-1]["report"]
    assert set(record) == {"event", "flag", "assistant", "content", "notification"}
    assert record["content"]["summary"] == REPORT and record["content"]["issue"] == message["issue"]
    pause = lifecycle.observe(world.gh, lead.issue).pause
    # The send is attested by the recorded Assistant route reference; no copy of the message is kept (REC-INPUT-1).
    assert pause is not None and record["notification"] == {"sent": True}
    assert record["assistant"] == observed.assistant_for()
    assert world.resolved(record["assistant"], lead.issue, "assistant") == ASSISTANT_LINK
    assert NOTIFICATION not in json.dumps(world.private_files())
    count = len(world.gh.records(lead.issue))
    again = lead.cli("report", REPORT, NOTIFICATION)
    assert again["ok"] and not again["changed"] and again["operation"] == report["operation"]
    assert again["final_action"] == report["final_action"]
    assert len(world.gh.records(lead.issue)) == count
    assert not world.assistant("status", lead.issue)["flags"]
    assert "final_action" not in world.assistant("status", lead.issue)


@pytest.mark.spec("LEAD-EDGE-4", "LIFE-PAUSE-7", "CLI-INPUT-2")
def test_unavailable_form_instructions_preserve_the_human_wait(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Human decision", ASSISTANT_LINK, None, None, "intent-change")
    reported = lead.notify()
    instruction = reported["final_action"]["then"]
    assert "unavailable or auto-answered" in instruction
    assert "full question and options visibly in your own chat" in instruction
    assert "stay in Input needed" in instruction
    assert "not a human answer" in instruction
    assert (
        "Never say a question is open or pending unless the host shows it waiting for the human's input." in instruction
    )
    assert (
        "While waiting on the human, end every turn, including agent-started turns, with the question addressed "
        'to the human as "you", never a report to the Assistant.'
    ) in instruction
    status = lead.run("status")
    assert status["state"] == "Input needed"
    assert status["final_action"]["open_form"]["reason"] == "Human decision"
    assert not [record for record in world.gh.records(lead.issue) if record["kind"] == "answer"]


def test_merging_pause_returns_report_instruction_without_changing_queue_semantics(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    value = lead.run("pause", "stop for an answer", ASSISTANT_LINK)
    assert value["state"] == "Merging" and value["pending"] == "release-then-pause"
    assert value["flags"] == ["pause-unreported"]
    assert value["private"]["references"][value["report_action"]["send_message"]["session"]] == ASSISTANT_LINK


@pytest.mark.spec("REC-FLAG-1", "REC-INPUT-5", "LIFE-PAUSE-5", "CLI-INPUT-4")
def test_an_answer_before_the_notification_report_is_refused_and_the_flag_stays(world: World) -> None:
    """An attempted human answer is no proof of the earlier notification: nothing is written."""
    lead = world.lead()
    pause = lead.run("pause", "question", ASSISTANT_LINK)["evidence"][0]
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    for value in (lead.respond(), lead.run("resume", revision)):
        assert value["refusal"]["code"] == "invalid-report"
    assert len(world.gh.log) == mark
    status = lead.run("status")
    assert status["flags"] == ["pause-unreported"] and status["facts"]["pause"] == pause
    assert status["state"] == "Input needed" and status["facts"]["owner"] == lead.identity


@pytest.mark.spec("REC-INPUT-5")
def test_an_out_of_order_answer_already_written_is_a_discrepancy(world: World) -> None:
    lead = world.lead()
    pause = lead.run("pause", "question", ASSISTANT_LINK)["evidence"][0]
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    answer = lifecycle.new_record(
        "answer",
        issue=lead.issue,
        actor="lead",
        owner=lead.identity,
        contract=revision,
        source="Input needed",
        target="Input needed",
        operation=world.new_id(),
        evidence=[pause],
        answer={"revision": revision, "source": lead.owner, "quote": "Go.", "event": pause, "amendment": "none"},
        affected=[],
    )
    world.gh.comment(lead.issue, lifecycle.format_record(answer))
    status = world.assistant("status", lead.issue)
    assert not status["consistent"] and status["flags"] == ["pause-unreported"]
    assert any(problem.startswith("answer-out-of-order") for problem in status["discrepancies"])
    assert status["facts"]["pause"] == pause


@pytest.mark.spec("LIFE-PAUSE-1", "CLI-INPUT-1")
def test_the_next_actor_is_the_originating_assistant_to_notify(world: World) -> None:
    lead = world.lead()
    value = lead.run("pause", "human decision", "agent-host-session://someone-else")
    reference = lifecycle.observe(world.gh, lead.issue).assistant_for()
    assert value["refusal"]["code"] == "reason-missing" and str(reference) in value["refusal"]["reason"]
    assert "agent-host-session" not in json.dumps(value)
    assert lifecycle.observe(world.gh, lead.issue).issue.lane == "Working"


def test_the_same_report_text_for_a_later_pause_records_a_new_report(world: World) -> None:
    """An identical retry is one for the same pause; the same text for a later pause reports that pause."""
    lead = world.lead()
    lead.run("pause", "first question", ASSISTANT_LINK)
    first = lead.run("report", REPORT, NOTIFICATION)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)
    second_pause = lead.run("pause", "second question", ASSISTANT_LINK)
    assert second_pause["flags"] == ["pause-unreported"]
    second = lead.run("report", REPORT, NOTIFICATION)
    assert second["ok"] and second["changed"] and second["operation"] != first["operation"]
    assert second["flags"] == [] and not world.assistant("status", lead.issue)["flags"]
    reports = [record["report"] for record in world.gh.records(lead.issue) if record["kind"] == "report"]
    assert len(reports) == 2 and reports[0]["event"] != reports[1]["event"]
    retry = lead.run("report", REPORT, NOTIFICATION)
    assert retry["ok"] and not retry["changed"] and retry["operation"] == second["operation"]


def test_completion_does_not_silently_clear_a_previous_unreported_pause(world: World) -> None:
    """Only a legacy pause can stay unreported to completion: a direct-human pause resumes only after its report."""
    lead = world.lead(DECIDE)
    record = lead.decide()
    legacy_pause_answered(world, lead, "human")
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
        arguments = (
            ["--body", str(body), "--notification", NOTIFICATION]
            if role == "lead"
            else ["--source", "Lead chat unavailable"]
        )
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: ctx)
    assert module.main(["--issue", str(issue), command, *arguments]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["command"] == command and value["changed"] and not value["flags"]
    if command == "dispatch":
        reference = lifecycle.observe(world.gh, issue).reservation.data["dispatch"]["assistant"]
        assert world.resolved(reference, issue, "assistant") == ASSISTANT_LINK
    elif role == "lead":
        assert value["state"] == "Input needed"
        assert value["final_action"]["rename_chat"] == f"Input needed #{issue} {world.gh.issues[issue].title}"
    else:
        # An ack needs no closure learnings.
        assert value["private"]["references"][value["final_action"]["archive_chat"]] == lead.owner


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
        failed = lead.run("report", REPORT, NOTIFICATION)
        assert not failed["ok"] and "final_action" not in failed
    retried = lead.run("report", REPORT, NOTIFICATION)
    assert retried["ok"]
    assert retried["final_action"]["rename_chat"] == f"Input needed #{lead.issue} {world.gh.issues[lead.issue].title}"
    assert len([record for record in world.gh.records(lead.issue) if record["kind"] == "report"]) == 1


@pytest.mark.parametrize(
    "body", ["valid", {"quote": "only a quote"}, "not json", "no amendment", "a quote", "bad amendment"]
)
@pytest.mark.spec("LIFE-PAUSE-8", "CLI-INPUT-3", "LEAD-EDGE-8", "REC-FORMAT-6")
def test_lead_cli_records_the_human_answer_from_its_file_without_resuming(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path, body: object
) -> None:
    """`answer --answer FILE` records the quoted answer with the waiting Lead chat as source and whether it needs an
    amendment; the issue stays in Input needed with the same owner."""
    spec = importlib.util.spec_from_file_location("lead_answer_cli", cli_module("lead"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lead = paused(world)
    assert lead.notify()["ok"]
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    valid = {"summary": "The human decided to use the own diff.", "amendment": "none"}
    content = (
        {
            "valid": valid,
            "no amendment": {"summary": "The human decided to use the own diff."},
            "a quote": {**valid, "quote": "Use the own diff."},
            "bad amendment": {**valid, "amendment": "maybe"},
        }.get(body, body)
        if isinstance(body, str)
        else body
    )
    path = tmp_path / "answer.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    code = module.main(["--issue", str(lead.issue), "answer", "--answer", str(path)])
    value = json.loads(capsys.readouterr().out)
    if body == "valid":
        assert code == 0 and value["state"] == "Input needed" and not value["flags"]
        record = world.gh.records(lead.issue)[-1]
        assert (record["from"], record["to"], record["owner"]) == ("Input needed", "Input needed", lead.identity)
        pause = lifecycle.observe(world.gh, lead.issue).pause
        assert pause is not None
        assert record["answer"] == {
            "amendment": "none",
            "source": "session",
            "summary": valid["summary"],
            "revision": record["contract"],
            "event": pause.url,
        }
        assert "Use the own diff" not in json.dumps(world.private_files())
    else:
        assert code == 2 and value["refusal"]["code"] == "answer-missing"

"""Direct-human intervention: the five pause cases, notification before the form, recorded human answers, the
amendment they may require, and agent clarifications that never leave Working."""

from __future__ import annotations

import importlib.util
import json
from typing import Any

import pytest

from conftest import cli_module
from delivery import lifecycle
from delivery_world import ASSISTANT_LINK, CRITERIA, NOTIFICATION, World, contract_body

pytest_plugins = ["delivery_fixtures"]


def refusal(outcome: dict[str, Any]) -> str | None:
    return None if outcome["ok"] else str(outcome["refusal"]["code"])


def records(world: World, issue: int, kind: str) -> list[dict[str, Any]]:
    return [record for record in world.gh.records(issue) if record["kind"] == kind]


@pytest.mark.spec("LIFE-PAUSE-1", "CLI-INPUT-1", "LIFE-PAUSE-9")
def test_an_agent_question_is_not_a_pause(world: World) -> None:
    """Without one of the five cases, pause refuses and nothing changes: the clarification stays Working."""
    lead = world.lead()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    for case in (None, "clarification"):
        value = lead.run("pause", "Which requirement applies?", ASSISTANT_LINK, None, None, case or "")
        assert refusal(value) == "reason-missing" and "clarification while Working" in value["refusal"]["reason"]
    ctx = lead.ctx
    missing = lifecycle.execute(
        ctx, "pause", lambda: lifecycle.pause(ctx, "Why?", ASSISTANT_LINK, None, None, "cannot-converge", " ")
    )
    assert refusal(missing) == "reason-missing"
    mismatched = lead.run("pause", "Review", ASSISTANT_LINK, None, "AC-1", "boundary-expansion", "Expand?")
    assert refusal(mismatched) == "reason-missing"
    assert len(world.gh.log) == mark
    status = lead.run("status")
    assert status["state"] == "Working" and status["facts"]["contract"] == revision and not status["flags"]
    assert not records(world, lead.issue, "pause") and not records(world, lead.issue, "answer")
    # A clarification records no answer either: in Working, answer records only a delegated Budget extension.
    clarified = lead.run("answer", {"quote": "Use AC-1.", "source": ASSISTANT_LINK})
    assert refusal(clarified) == "invalid-budget" and len(world.gh.log) == mark


@pytest.mark.parametrize("case", [None, "clarification"])
@pytest.mark.spec("LIFE-PAUSE-1", "CLI-INPUT-1")
def test_the_lead_cli_refuses_a_pause_without_a_direct_human_case(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], case: str | None
) -> None:
    spec = importlib.util.spec_from_file_location("lead_pause_cli", cli_module("lead"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lead = world.lead()
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    argv = ["--issue", str(lead.issue), "pause", "--reason", "Which applies?", "--next-actor", ASSISTANT_LINK]
    argv += ["--question", "Which requirement applies?"] + (["--case", case] if case else [])
    assert module.main(argv) == 2
    value = json.loads(capsys.readouterr().out)
    assert value["refusal"]["code"] == "reason-missing" and value["command"] == "pause"
    assert lifecycle.observe(world.gh, lead.issue).issue.lane == "Working"


@pytest.mark.spec("LIFE-PAUSE-1", "CLI-INPUT-1", "REC-FORMAT-5")
def test_a_boundary_pause_records_the_case_and_requires_the_notification_next(world: World) -> None:
    lead = world.lead()
    value = lead.run(
        "pause", "The fix needs the excluded service", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand?"
    )
    assert value["ok"] and value["state"] == "Input needed"
    (pause,) = records(world, lead.issue, "pause")
    question = pause["intervention"]["question"]
    assert pause["intervention"] == {
        "case": "boundary-expansion",
        "question": question,
        "notification_required": True,
    }
    assert world.resolved(question, lead.issue, "question") == {"question": "Expand?"}
    assert world.resolved(pause["next_actor"], lead.issue, "assistant-chat") == ASSISTANT_LINK
    # The notification is the next host action; neither it nor the form is claimed done.
    session = value["report_action"]["send_message"]["session"]
    assert value["flags"] == ["pause-unreported"] and value["private"]["references"][session] == ASSISTANT_LINK
    assert "final_action" not in value and "final_action" not in lead.run("status")
    assert not records(world, lead.issue, "report")


@pytest.mark.spec("LIFE-PAUSE-2", "LIFE-PAUSE-7", "CLI-INPUT-2")
def test_a_pause_requested_during_ci_offers_the_form_only_once_needs_input_is_applied(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    paused = lead.run("pause", "Stop for the human", ASSISTANT_LINK)
    assert paused["pending"] == "release-then-pause"
    assert set(paused["report_action"]["send_message"]["message"]) == {"issue", "lead_chat"}
    reported = lead.run("report", "Notified the Assistant.", NOTIFICATION)
    assert reported["ok"] and reported["state"] == "Merging" and "final_action" not in reported
    assert "final_action" not in lead.run("status")
    world.step()
    status = lead.run("status")
    assert status["state"] == "Input needed" and not status["flags"]
    form = status["final_action"]
    assert form["rename_chat"].startswith(f"Input needed #{lead.issue} ")
    assert status["private"]["references"][form["open_form"]["chat"]] == lead.owner
    assert lead.respond()["ok"]
    assert "final_action" not in lead.run("status")  # answered: no form to open again


@pytest.mark.spec("LIFE-PAUSE-5", "CLI-INPUT-4", "LEAD-EDGE-10", "REC-STATE-4")
def test_a_contract_changing_answer_resumes_only_on_the_amendment_citing_it(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Excluded path", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand to the path?")
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.notify()["ok"]
    # An agent's cited clarification is no human response.
    assert refusal(lead.run("resume", old)) == "answer-missing"
    response = lead.respond("Yes, include the path.", "required")
    assert response["state"] == "Input needed"
    status = world.assistant("status", lead.issue)
    assert status["consistent"] and status["facts"]["pause"] is not None  # recorded, still unresolved
    mark = len(world.gh.log)
    stopped = lead.run("resume", old)
    assert refusal(stopped) == "revision-mismatch" and len(world.gh.log) == mark
    assert lead.run("status")["state"] == "Input needed"
    assert lifecycle.observe(world.gh, lead.issue).owner == lead.identity
    new = contract_body("Synthetic delivery, path included.")
    assert world.assistant("amend", lead.issue, new, old, response["evidence"][0])["ok"]
    resumed = lead.run("resume", lifecycle.revision(new))
    assert resumed["ok"] and resumed["state"] == "Working"
    assert records(world, lead.issue, "answer")[-1]["answer"]["response"] == response["evidence"][0]


@pytest.mark.spec("LEAD-EDGE-9", "REC-FORMAT-6")
def test_a_clarifying_answer_resumes_on_the_unchanged_revision(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Apparent conflict", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand or not?")
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.notify()["ok"] and lead.respond("It is already in scope.", "none")["ok"]
    resumed = lead.run("resume", revision)
    assert resumed["ok"] and lifecycle.revision(world.gh.issues[lead.issue].body) == revision
    assert not records(world, lead.issue, "amendment")


@pytest.mark.spec("CONTRACT-APPROVE-7", "LIFE-PAUSE-5", "ASSIST-SUPERVISE-6")
def test_amending_a_started_contract_needs_the_recorded_human_answer(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "Excluded path", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand?")
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    body = world.gh.issues[lead.issue].body
    assert lead.notify()["ok"]
    new = contract_body("Synthetic delivery, expanded.")
    clarification = ASSISTANT_LINK + "/clarification"
    refused = world.assistant("amend", lead.issue, new, old, clarification)
    assert refusal(refused) == "approval-missing" and "clarification is no approval" in refused["refusal"]["reason"]
    assert world.gh.issues[lead.issue].body == body and not records(world, lead.issue, "amendment")
    assert lifecycle.observe(world.gh, lead.issue).owner == lead.identity
    # An amended revision without the recorded answer: resume still needs the human's answer.
    assert refusal(lead.run("resume", old)) == "answer-missing"
    response = lead.respond("Expand it.", "required")["evidence"][0]
    assert world.assistant("amend", lead.issue, new, old, response)["ok"]
    assert records(world, lead.issue, "amendment")[-1]["approval"]["new"] == response


@pytest.mark.spec("GATE-HUMAN-8", "LEAD-EDGE-9")
def test_a_sign_off_answer_cites_the_named_accounts_own_comment(world: World) -> None:
    """A form answer from someone else never passes a named-human review."""
    criteria = CRITERIA + "\n| AC-3 | The sample is approved | human: @alice | sample review |"
    lead = world.lead(body=contract_body(criteria=criteria))
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")["ok"]
    assert lead.notify()["ok"]
    with world.gh.acting("bob"):
        proxy = world.gh.comment(lead.issue, "Approved on Alice's behalf.")
    refused = lead.respond("Approved.", "none", evidence=[proxy.url])
    assert refusal(refused) == "answer-missing" and "@alice" in refused["refusal"]["reason"]
    assert refusal(lead.run("resume", revision)) == "answer-missing"
    with world.gh.acting("alice"):
        signed = world.gh.comment(lead.issue, "Approved.")
    answered = lead.respond("Approved.", "none", evidence=[signed.url])
    assert answered["ok"] and signed.url in records(world, lead.issue, "answer")[-1]["evidence"]
    assert lead.run("resume", revision)["ok"]

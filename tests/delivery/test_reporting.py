"""Dispatch-bound native reporting: reporting flags and their evidence-only clearing rules, the Lead's completion
report before its DONE rename (`final_action`), and the Assistant's archive of the completed Lead chat."""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from conftest import SCRIPTS
from delivery import lifecycle, queue_step
from delivery.github import COMPLETED, LANES, UnavailableError, Worktree
from delivery_fakes import DEFAULT_BRANCH, SETTINGS, lead_checkout
from delivery_world import ASSISTANT_LINK, PLAN, RESULTS, Lead, World

if TYPE_CHECKING:
    from collections.abc import Callable

pytest_plugins = ["delivery_fixtures"]
MESSAGE = ASSISTANT_LINK + "?message=sent-message-id"


def completed(world: World) -> Lead:
    lead = world.lead()
    lead.prove()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
    return lead


def assistant_cli(world: World, issue: int, command: str, *args: Any) -> dict[str, Any]:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    functions: dict[str, Callable[..., dict[str, Any]]] = {"status": lifecycle.status, "ack": lifecycle.ack}
    return queue_step.run_command(ctx, command, lambda: functions[command](ctx, *args), step=lambda _ctx: {})


def rewrite_dispatches(
    world: World, issue: int, change: Callable[[dict[str, Any]], dict[str, Any] | None], *, receipts: bool = True
) -> None:
    comments = world.gh.comments_by_issue[issue]
    for index, comment in list(enumerate(comments))[::-1]:
        record = lifecycle.parse_record(comment, issue, SETTINGS.trusted_authors)
        if record is None or record.kind != "dispatch" or (receipts and record.data["dispatch"]["phase"] != "receipt"):
            continue
        data = change(json.loads(json.dumps(record.data)))
        if data is None:
            del comments[index]
        else:
            comments[index] = replace(comment, body=lifecycle.format_record(data))


# Flags and the report command ------------------------------------------------------------------------------------


def test_dispatch_binds_the_assistant_through_reservation_refresh_and_receipt(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    world.trees.append(Worktree("/repo.worktrees/stale", "agents/stale"))
    assert world.assistant("dispatch", issue, None, True)["changed"]
    lead = world.dispatch(issue)
    dispatches = [record["dispatch"] for record in world.gh.records(issue) if record["kind"] == "dispatch"]
    assert [record["phase"] for record in dispatches] == ["reservation", "reservation", "receipt"]
    assert all(record["assistant"] == ASSISTANT_LINK for record in dispatches)
    assert lead.run("status")["facts"]["assistant"] == ASSISTANT_LINK
    ctx = world.context(world.assistant_repo, issue, "assistant")
    other = "agent-host-session://other"
    changed = lifecycle.execute(ctx, "dispatch", lambda: lifecycle.dispatch(ctx, lead.owner, assistant=other))
    assert changed["refusal"]["code"] == "owner-conflict"


@pytest.mark.parametrize("mode", ["re-reserve", "refresh"])
def test_a_reservation_without_an_assistant_gets_one_before_its_receipt(world: World, mode: str) -> None:
    issue = world.issue()
    world.approve(issue)
    ctx = world.context(world.assistant_repo, issue, "assistant")

    def dispatch(owner: str | None, refresh: bool = False, assistant: str | None = None) -> dict[str, Any]:
        context = world.context(world.assistant_repo, issue, "assistant")
        return lifecycle.execute(context, "dispatch", lambda: lifecycle.dispatch(context, owner, refresh, assistant))

    assert dispatch(None, assistant=ASSISTANT_LINK)["ok"]

    def drop(data: dict[str, Any]) -> dict[str, Any]:
        del data["dispatch"]["assistant"]  # as an earlier kit recorded it
        return data

    rewrite_dispatches(world, issue, drop, receipts=False)
    legacy = lifecycle.observe(world.gh, issue).reservation
    assert legacy is not None and "assistant" not in legacy.data["dispatch"]
    assert dispatch(None)["refusal"]["code"] == "wrong-context"
    assert dispatch(None, True)["refusal"]["code"] == "wrong-context"
    repo = lead_checkout(world.objects, issue, world.gh.branches[DEFAULT_BRANCH])
    owner = f"agent-host-session://lead/{issue}"

    def create_lead() -> None:
        world.trees.append(Worktree(repo.top, repo.current_branch))
        repo.trees = list(world.trees)
        world.gh.branches[repo.current_branch or ""] = repo.head

    if mode == "re-reserve":
        create_lead()  # the Lead chat already exists when the Assistant notices
        assert dispatch(owner)["refusal"]["code"] == "wrong-context"
    recorded = dispatch(None, mode == "refresh", ASSISTANT_LINK)
    assert recorded["ok"] and recorded["changed"]
    reservation = lifecycle.observe(world.gh, issue).reservation
    assert reservation is not None and reservation.data["dispatch"]["supersedes"] == legacy.url
    assert reservation.data["dispatch"]["assistant"] == ASSISTANT_LINK
    snapshot = legacy.data["dispatch"]["worktrees"] if mode == "re-reserve" else [t.path for t in ctx.repo.worktrees()]
    assert reservation.data["dispatch"]["worktrees"] == snapshot
    if mode == "refresh":
        create_lead()
    assert dispatch(owner)["ok"]
    receipt = lifecycle.observe(world.gh, issue).receipt
    assert receipt is not None and receipt.data["dispatch"]["assistant"] == ASSISTANT_LINK
    assert Lead(world, issue, repo, owner).run("start")["state"] == "Running"


@pytest.mark.parametrize("assistant", [None, "https://example.test/chat", "agent-host-session://a?message=m"])
def test_a_new_reservation_needs_the_exact_assistant_chat_link(world: World, assistant: str | None) -> None:
    issue = world.issue()
    world.approve(issue)
    ctx = world.context(world.assistant_repo, issue, "assistant")
    value = lifecycle.execute(ctx, "dispatch", lambda: lifecycle.dispatch(ctx, None, assistant=assistant))
    assert value["refusal"]["code"] == "wrong-context"
    assert lifecycle.observe(world.gh, issue).reservation is None


def test_pause_report_is_visible_to_both_roles_and_idempotent(world: World) -> None:
    lead = world.lead()
    value = lead.cli("pause", "contract question", ASSISTANT_LINK)
    assert value["flags"] == ["pause-unreported"]
    assert value["report_action"]["send_message"]["session"] == ASSISTANT_LINK
    assert value["report_action"]["send_message"]["message"]["reason"] == "contract question"
    assert "report" in value["allowed_commands"]
    assert world.assistant("status", lead.issue)["flags"] == ["pause-unreported"]
    report = lead.cli("report", MESSAGE)
    assert report["ok"] and not report["flags"] and "final_action" not in report
    assert report["state"] == "Needs input"
    record = world.gh.records(lead.issue)[-1]
    assert record["kind"] == "report" and record["report"]["flag"] == "pause-unreported"
    assert (record["report"]["assistant"], record["report"]["message"]) == (ASSISTANT_LINK, MESSAGE)
    count = len(world.gh.records(lead.issue))
    again = lead.cli("report", MESSAGE)
    assert again["ok"] and not again["changed"] and again["operation"] == report["operation"]
    assert len(world.gh.records(lead.issue)) == count
    assert not world.assistant("status", lead.issue)["flags"]


def test_merging_pause_request_needs_a_report_without_changing_queue_semantics(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    value = lead.run("pause", "stop for an answer", ASSISTANT_LINK)
    assert value["state"] == "Merging" and value["pending"] == "release-then-pause"
    assert value["flags"] == ["pause-unreported"]
    assert value["report_action"]["send_message"]["session"] == ASSISTANT_LINK


@pytest.mark.parametrize(
    ("source", "cleared"), [(MESSAGE, True), (ASSISTANT_LINK, False), ("agent-host-session://other?message=a", False)]
)
def test_only_an_assistant_message_answer_clears_a_pause(world: World, source: str, cleared: bool) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    value = lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), source)
    assert value["ok"] and value["state"] == "Running"
    assert ("pause-unreported" not in value["flags"]) == cleared


def test_a_pause_for_another_actor_needs_no_assistant_report(world: World) -> None:
    lead = world.lead()
    value = lead.run("pause", "human decision", "human")
    assert not value["flags"] and value["report_action"] is None
    assert lead.run("report", MESSAGE)["refusal"]["code"] == "report-missing"


def test_a_report_retry_cannot_silently_clear_a_later_event(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "first question", ASSISTANT_LINK)
    first = lead.run("report", MESSAGE)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), MESSAGE)
    lead.run("pause", "second question", ASSISTANT_LINK)
    retry = lead.run("report", MESSAGE)
    assert retry["operation"] == first["operation"] and not retry["changed"]
    assert retry["flags"] == ["pause-unreported"]
    assert lead.run("report", ASSISTANT_LINK + "?message=second")["flags"] == []


def test_completion_does_not_silently_clear_an_earlier_unreported_pause(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), "human answer")
    lead.prove()
    value = lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))
    assert value["flags"] == ["pause-unreported", "completion-unreported"]
    first = lead.cli("report", MESSAGE)
    assert first["flags"] == ["completion-unreported"] and "rename_chat" not in first["final_action"]
    assert "rename_chat" in lead.cli("report", ASSISTANT_LINK + "?message=completion")["final_action"]


def test_completion_report_names_the_criteria_and_ack_is_idempotent(world: World) -> None:
    lead = completed(world)
    status = world.assistant("status", lead.issue)
    assert status["flags"] == ["completion-unreported"] and "ack" in status["allowed_commands"]
    assert status["report_action"]["send_message"]["message"]["criteria"] == RESULTS["criteria"]
    explanation = "Lead chat deleted; completion relayed to the human"
    value = world.assistant("ack", lead.issue, explanation)
    assert value["ok"] and not value["flags"]
    record = world.gh.records(lead.issue)[-1]
    assert record["kind"] == "ack" and record["actor"] == "assistant" and record["ack"]["source"] == explanation
    assert (record["from"], record["to"]) == ("Completed", "Completed")
    assert world.assistant("ack", lead.issue, explanation)["changed"] is False
    assert lead.cli("status")["final_action"] == {"rename_chat": f"DONE #{lead.issue}"}


def test_a_replaced_leads_unreported_pause_never_blocks_the_next_lead_and_the_assistant_acks_it(
    world: World,
) -> None:
    first = world.lead()
    assert first.run("pause", "contract question", ASSISTANT_LINK)["flags"] == ["pause-unreported"]
    assert world.assistant("shelve", first.issue, "agent-host-session://human/shelve")["ok"]
    world.approve(first.issue)
    second = world.dispatch(first.issue, "agents/second", "agent-host-session://lead/second")
    assert second.run("start")["ok"]
    assert second.run("status")["flags"] == [] and "report" not in second.run("status")["allowed_commands"]
    second.prove()
    done = second.cli("complete", lifecycle.revision(world.gh.issues[second.issue].body))
    assert done["flags"] == ["completion-unreported"]
    message = done["final_action"]["send_message"]["message"]
    assert (message["lead"], message["flag"]) == (second.owner, "completion-unreported")
    assert renamed(second.cli("report", MESSAGE), second.issue)
    status = second.cli("status")
    assert renamed(status, second.issue) and "report" not in status["allowed_commands"]
    # The first Lead's pause stays flagged for the Assistant, which alone can settle it.
    assistant = world.assistant("status", second.issue)
    assert assistant["flags"] == ["pause-unreported"] and "ack" in assistant["allowed_commands"]
    action = assistant["report_action"]
    assert action["send_message"]["message"]["lead"] == first.owner and "unavailable" in action
    assert action["record"] == f"assistant.py --issue {second.issue} ack --source <EXPLANATION>"
    pause = next(r for r in lifecycle.observe(world.gh, second.issue).records if r.kind == "pause")
    acked = world.assistant("ack", second.issue, "First Lead replaced; its question was answered at shelving")
    assert acked["ok"] and acked["acknowledged"] == {"event": pause.url, "flag": "pause-unreported"}
    assert world.gh.records(second.issue)[-1]["ack"]["flag"] == "pause-unreported"
    assert not acked["flags"] and acked["final_action"] == {"archive_chat": second.owner}


def test_ack_cannot_clear_a_pause_or_precede_completion(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    assert world.assistant("ack", lead.issue, "why")["refusal"]["code"] == "report-missing"
    assert lead.run("status")["flags"] == ["pause-unreported"]
    done = completed(world)
    assert world.assistant("ack", done.issue, " ")["refusal"]["code"] == "approval-missing"


def test_flags_never_expire_and_status_never_writes(world: World) -> None:
    lead = completed(world)
    world.gh.tick(60 * 60 * 24 * 30)
    count = len(world.gh.log)
    assert lead.cli("status")["flags"] == ["completion-unreported"]
    assert world.assistant("status", lead.issue)["flags"] == ["completion-unreported"]
    assert len(world.gh.log) == count


@pytest.mark.parametrize(
    "message",
    [
        ASSISTANT_LINK,
        "agent-host-session://wrong?message=id",
        ASSISTANT_LINK + "?message=",
        ASSISTANT_LINK + "?message=a&message=b",
        ASSISTANT_LINK + "?chat=wrong&message=id",
        ASSISTANT_LINK + "?message=id#fragment",
        "https://example.test?message=id",
    ],
)
def test_report_refuses_a_missing_message_or_another_chat_without_writes(world: World, message: str) -> None:
    lead = completed(world)
    mark = len(world.gh.log)
    assert lead.run("report", message)["refusal"]["code"] == "invalid-report"
    assert len(world.gh.log) == mark
    assert lead.run("status")["flags"] == ["completion-unreported"]


def test_chat_identity_includes_a_nested_chat_and_accepts_a_reordered_query() -> None:
    assistant = "agent-host-session://host-session/session?chat=child"
    assert lifecycle.assistant_message(assistant + "&message=id", assistant)
    assert lifecycle.assistant_message("agent-host-session://host-session/session?message=id&chat=child", assistant)
    assert not lifecycle.assistant_message("agent-host-session://host-session/session?message=id", assistant)
    assert not lifecycle.assistant_message("agent-host-session://host-session/session?chat=other&message=id", assistant)


def test_a_partial_report_write_retries_without_a_duplicate_checkpoint(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = completed(world)
    original = world.gh.comment

    def fail_readback(*args: Any, **kwargs: Any) -> Any:
        original(*args, **kwargs)
        raise UnavailableError("readback unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(world.gh, "comment", fail_readback)
        assert not lead.run("report", MESSAGE)["ok"]
    assert lead.run("report", MESSAGE)["ok"]
    assert len([record for record in world.gh.records(lead.issue) if record["kind"] == "report"]) == 1


def test_a_dispatch_without_a_recorded_assistant_is_explicit_and_needs_an_ack(world: World) -> None:
    lead = completed(world)

    def drop(data: dict[str, Any]) -> dict[str, Any]:
        del data["dispatch"]["assistant"]
        return data

    rewrite_dispatches(world, lead.issue, drop, receipts=False)
    value = lead.cli("status")
    assert value["flags"] == ["completion-unreported"]
    assert "unavailable" in value["final_action"] and "rename_chat" not in value["final_action"]
    assert lead.run("report", MESSAGE)["refusal"]["code"] == "invalid-report"
    assert not world.assistant("ack", lead.issue, "No dispatch destination; manually relayed")["flags"]


@pytest.mark.parametrize(("role", "command"), [("lead", "report"), ("assistant", "ack"), ("assistant", "dispatch")])
def test_role_clis_wire_the_reporting_commands(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], role: str, command: str
) -> None:
    spec = importlib.util.spec_from_file_location(f"{role}_reporting_cli", SCRIPTS / f"{role}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if command == "dispatch":
        issue = world.issue()
        world.approve(issue)
        ctx = world.context(world.assistant_repo, issue, role)
        arguments = ["--assistant", ASSISTANT_LINK]
    else:
        lead = completed(world)
        issue = lead.issue
        ctx = lead.ctx if role == "lead" else world.context(world.assistant_repo, issue, role)
        arguments = ["--message", MESSAGE] if role == "lead" else ["--source", "Lead chat unavailable"]
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(module.queue_step, "local_step", lambda _ctx: {})
    assert module.main(["--issue", str(issue), command, *arguments]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["command"] == command and value["changed"] and not value["flags"]
    if command == "dispatch":
        reservation = lifecycle.observe(world.gh, issue).reservation
        assert reservation is not None and reservation.data["dispatch"]["assistant"] == ASSISTANT_LINK
    elif role == "lead":
        assert value["final_action"] == {"rename_chat": f"DONE #{issue}"}
    else:
        assert value["final_action"] == {"archive_chat": lifecycle.observe(world.gh, issue).owner}


# final_action: report before the DONE rename, then the Assistant archives ----------------------------------------


def renamed(value: dict[str, Any], issue: int) -> bool:
    assert value["state"] == COMPLETED, value
    return bool(value["final_action"] == {"rename_chat": f"DONE #{issue}"})


def report_then_rename(lead: Lead, value: dict[str, Any]) -> None:
    assert value["flags"] == ["completion-unreported"]
    action = value["final_action"]
    assert "rename_chat" not in action and "report" in action["then"]
    assert action["send_message"]["session"] == ASSISTANT_LINK
    assert action["send_message"]["message"]["issue"].endswith(f"/{lead.issue}")
    assert action["record"] == f"lead.py --issue {lead.issue} report --message <LINK>"
    assert renamed(lead.cli("report", ASSISTANT_LINK + "?message=completion"), lead.issue)


def test_evidence_only_complete_reports_then_offers_the_done_rename(world: World) -> None:
    lead = world.lead()
    lead.prove()
    report_then_rename(lead, lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body)))


def test_the_watch_that_observes_the_merge_reports_then_offers_the_done_rename(world: World) -> None:
    lead = world.lead()
    lead.commit(src__watched_py="w\n")
    lead.push()
    assert lead.cli("proof-plan", PLAN, None)["ok"]
    assert lead.cli("proof-plan", None, RESULTS)["ok"]
    queued = lead.cli("queue")
    assert queued["state"] == "Merging" and "final_action" not in queued
    done = lead.cli("watch")
    message = done["final_action"]["send_message"]["message"]
    pull = world.gh.pull(lead.pr)
    assert (message["pr"], message["merge_commit"], message["criteria"]) == (
        pull.url,
        pull.merge_commit,
        RESULTS["criteria"],
    )
    assert message["lead"] == lead.owner and message["flag"] == "completion-unreported"
    report_then_rename(lead, done)
    assert renamed(lead.cli("status"), lead.issue)


def test_no_other_lead_state_or_refusal_carries_final_action(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    seen = [lead.cli("status")]  # Ready
    seen.append(lead.cli("start"))  # Running
    seen.append(lead.cli("watch"))  # refused outside Merging
    seen.append(lead.cli("pause", "question", ASSISTANT_LINK))  # Needs input
    seen.append(lead.cli("status"))
    seen.append(lead.cli("resume", lifecycle.revision(world.gh.issues[issue].body), ASSISTANT_LINK + "/a"))
    assert lead.deliver()["ok"]
    seen.append(lead.cli("status"))  # Merging
    world.on_poll = lambda gh: gh.finish_active("failure")
    seen.append(lead.cli("watch"))  # released to Running
    assert [value["state"] for value in seen] == [
        "Ready",
        "Running",
        None,
        "Needs input",
        "Needs input",
        "Running",
        "Merging",
        "Running",
    ]
    assert all("final_action" not in value for value in seen)


def test_the_assistant_is_offered_no_archive_before_the_completion_report(world: World) -> None:
    lead = completed(world)
    value = assistant_cli(world, lead.issue, "status")
    assert value["state"] == COMPLETED and value["flags"] == ["completion-unreported"]
    assert "final_action" not in value


def test_the_assistant_archives_the_exact_owner_chat_after_the_lead_report(world: World) -> None:
    lead = completed(world)
    assert lead.cli("report", ASSISTANT_LINK + "?message=completion")["ok"]
    assert assistant_cli(world, lead.issue, "status")["final_action"] == {"archive_chat": lead.owner}
    refused = assistant_cli(world, lead.issue, "ack", "late")
    assert refused["refusal"]["code"] == "report-missing" and "final_action" not in refused


def test_the_assistant_archives_the_exact_owner_chat_after_its_ack(world: World) -> None:
    lead = completed(world)
    acked = assistant_cli(world, lead.issue, "ack", "Lead chat unavailable; completion relayed")
    assert acked["ok"] and acked["final_action"] == {"archive_chat": lead.owner}
    assert assistant_cli(world, lead.issue, "status")["final_action"] == {"archive_chat": lead.owner}
    assert lead.cli("status")["final_action"] == {"rename_chat": f"DONE #{lead.issue}"}


def test_the_assistant_is_never_offered_the_archive_before_completion(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    seen = [assistant_cli(world, issue, "status")]  # Ready
    lead = world.dispatch(issue)
    assert lead.cli("start")["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Running
    assert lead.cli("pause", "question", ASSISTANT_LINK)["ok"]
    assert lead.cli("report", ASSISTANT_LINK + "?message=pause")["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Needs input, pause reported
    assert lead.cli("resume", lifecycle.revision(world.gh.issues[issue].body), ASSISTANT_LINK + "?message=a")["ok"]
    assert lead.deliver()["ok"]
    seen.append(assistant_cli(world, issue, "status"))  # Merging
    assert [value["state"] for value in seen] == ["Ready", "Running", "Needs input", "Merging"]
    assert all("final_action" not in value for value in seen)


@pytest.mark.parametrize("owner", [None, "agent-host-session://lead/other"])
def test_the_assistant_archives_no_chat_but_the_bound_completing_owner(world: World, owner: str | None) -> None:
    lead = completed(world)
    assert lead.cli("report", ASSISTANT_LINK + "?message=completion")["ok"]
    rewrite_dispatches(world, lead.issue, lambda data: None if owner is None else {**data, "owner": owner})
    value = assistant_cli(world, lead.issue, "status")
    assert value["state"] == COMPLETED and value["facts"]["owner"] == owner
    assert "final_action" not in value


@pytest.mark.parametrize("state", [*LANES, None])
def test_only_a_completed_lead_result_carries_final_action(state: str | None) -> None:
    value = lifecycle.result("status", 7, state=state)
    lead = lifecycle.with_final_action(value, "lead")
    assert ("final_action" in lead) == (state == COMPLETED)
    if state == COMPLETED:
        assert lead["final_action"] == {"rename_chat": "DONE #7"}
    assert "final_action" not in lifecycle.with_final_action(value, "assistant")

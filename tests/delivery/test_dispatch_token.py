"""Dispatch token binding: the Assistant reserves with a single-use token, the Lead binds its own fresh worktree,
checks its model and acknowledges in one start checkpoint, and the Assistant records the Lead chat."""

from __future__ import annotations

import copy
import dataclasses
import json
import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from delivery import lead_cli, lifecycle, queue_step
from delivery.github import Comment, Worktree
from delivery_fakes import BINDING_KEY, DEFAULT_BRANCH, TAKEN_LABEL, lead_checkout
from delivery_world import DECIDE, RESULTS, Lead, World

pytest_plugins = ["delivery_fixtures"]

LEAD_CHAT = "agent-host-session://lead/chat"
KIT = Path(__file__).resolve().parents[2] / "kit/.github"


def writes(world: World, start: int = 0) -> list[str]:
    return [name for name, _detail in world.gh.log[start:]]


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"] and not outcome["changed"], outcome
    return str(outcome["refusal"]["code"])


def reserved(world: World, body: str | None = None) -> tuple[int, str]:
    issue = world.issue(body)
    world.approve(issue)
    outcome = world.assistant("dispatch", issue)
    assert outcome["ok"], outcome
    return issue, str(outcome["token"])


def fresh_lead(world: World, issue: int, token: str, name: str = "lead") -> Lead:
    """A new Lead chat in its own fresh linked worktree, as the host creates it."""
    repo = lead_checkout(world.objects, issue, world.gh.branches[DEFAULT_BRANCH], f"agents/{name}")
    world.trees.append(Worktree(repo.top, repo.current_branch))
    repo.trees = list(world.trees)
    return Lead(world, issue, repo, LEAD_CHAT, token)


def binding(world: World, lead: Lead) -> list[str]:
    return world.objects.config.get(f"branch.{lead.repo.current_branch}.{BINDING_KEY}", [])


@pytest.mark.spec("LIFE-DISPATCH-1", "LIFE-DISPATCH-5", "REC-FORMAT-4")
def test_dispatch_records_a_token_digest_and_prints_the_token_once(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    mark = len(world.gh.log)
    outcome = world.assistant("dispatch", issue)
    assert outcome["ok"] and outcome["state"] == "Approved"
    assert outcome["lead_chat_name"] == f"Working #{issue} {world.gh.issues[issue].title}"
    assert writes(world, mark) == ["comment", "add_label"]
    reservation = world.gh.records(issue)[-1]["dispatch"]
    token = outcome["token"]
    copy = Comment(10**9, "u", lifecycle.format_record(world.gh.records(issue)[-1]), "mallory", "")
    assert lifecycle.parse_record(copy, issue, world.gh.settings.trusted_authors) is None
    assert reservation["phase"] == "reservation" and reservation["token"] == lifecycle.token_digest(token)
    assert all(token not in comment.body for comment in world.gh.comments_by_issue[issue])
    assert world.assistant("status", issue)["allowed_commands"] == ["status", "validate", "dispatch", "shelve", "card"]


def with_token_source(world: World, monkeypatch: pytest.MonkeyPatch, new_token: Callable[[], str]) -> None:
    context = world.context
    monkeypatch.setattr(world, "context", lambda *args: dataclasses.replace(context(*args), new_token=new_token))


@pytest.mark.spec("LIFE-DISPATCH-6")
def test_dispatch_redraws_a_token_beginning_with_a_dash(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    draws = iter(["-" + "a" * 42, "-" + "b" * 42, "c" * 43])
    monkeypatch.setattr(lifecycle.secrets, "token_urlsafe", lambda size: next(draws))
    with_token_source(world, monkeypatch, lifecycle.start_token)
    issue = world.issue()
    world.approve(issue)
    outcome = world.assistant("dispatch", issue)
    assert outcome["ok"] and outcome["token"] == "c" * 43 + ".off"
    reservation = world.gh.records(issue)[-1]["dispatch"]
    assert reservation["token"] == lifecycle.token_digest("c" * 43 + ".off")
    monkeypatch.undo()
    token = lifecycle.start_token()
    assert len(token) == 43 and not token.startswith("-")


def prompt_start_command(issue: int, token: str) -> list[str]:
    """The Lead's start command exactly as the dispatch prompt renders it, as argv after `splice.py`."""
    text = (KIT / "skills/splice-factory-assistant/references/dispatch.md").read_text(encoding="utf-8")
    prompt = text.split("Prompt for step 5:", 1)[1].split("```text\n", 1)[1].split("```", 1)[0]
    line = next(line for line in prompt.splitlines() if line.startswith("Start, from your worktree's root"))
    command = line.split("`")[1].replace("<issue number>", str(issue)).replace("<token>", token)
    argv = shlex.split(command)
    assert argv[:2] == ["python3", ".github/skills/splice-cli/scripts/splice.py"]
    return argv[2:]


@pytest.mark.spec("LIFE-START-6")
def test_the_dispatch_prompt_start_command_starts_with_a_token_beginning_with_a_dash(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A token issued before dispatch stopped drawing dash-leading tokens still starts its Lead."""
    token = "-" + "x" * 42
    with_token_source(world, monkeypatch, lambda: token)
    issue, issued = reserved(world)
    assert issued == token + ".off"
    comments = world.gh.comments_by_issue[issue]
    reservation = comments[-1]
    comments[-1] = dataclasses.replace(
        reservation, body=reservation.body.replace(lifecycle.token_digest(issued), lifecycle.token_digest(token))
    )
    lead = fresh_lead(world, issue, token)
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: lead.ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda *_args: {"ok": True})
    role, *argv = prompt_start_command(issue, token)
    assert role == "lead"
    code = lead_cli.main(argv)
    outcome = json.loads(capsys.readouterr().out)
    assert code == 0 and outcome["ok"] and outcome["state"] == "Working", outcome
    assert binding(world, lead) == [str(issue)]


@pytest.mark.spec("LIFE-START-4")
def test_proof_from_another_worktree_refuses(world: World) -> None:
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    assert lead.run("start")["ok"]
    other = fresh_lead(world, issue, token, "other")
    mark = len(world.gh.log)
    assert refusal(other.run("proof", RESULTS)) == "wrong-context"
    assert writes(world, mark) == [] and binding(world, other) == []


@pytest.mark.spec("LIFE-DISPATCH-3")
def test_dispatching_an_unstarted_reservation_again_voids_the_earlier_token(world: World) -> None:
    issue, first = reserved(world)
    previous = lifecycle.observe(world.gh, issue).reservation
    second = world.assistant("dispatch", issue)
    assert second["ok"] and second["token"] != first
    current = lifecycle.observe(world.gh, issue).reservation
    assert current is not None and previous is not None and current.data["dispatch"]["supersedes"] == previous.url
    lead = fresh_lead(world, issue, first)
    assert refusal(lead.run("start")) == "wrong-context" and binding(world, lead) == []
    assert fresh_lead(world, issue, second["token"], "second").run("start")["ok"]


@pytest.mark.spec("LIFE-START-1", "LIFE-PAUSE-6")
def test_start_with_the_token_binds_and_acknowledges_in_one_checkpoint(world: World) -> None:
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    assert lead.run("status")["allowed_commands"] == ["status", "start"]  # read-only before binding
    mark = len(world.gh.log)
    outcome = lead.run("start")
    assert outcome["ok"] and outcome["state"] == "Working"
    name = f"Working #{issue} {world.gh.issues[issue].title}"
    assert outcome["final_action"] == {"rename_chat": name}
    assert writes(world, mark) == ["comment", "lane"]
    assert binding(world, lead) == [str(issue)]
    starts = [r for r in world.gh.records(issue) if r["kind"] == "acknowledgement"]
    assert len(starts) == 1
    assert starts[0]["owner"] == lead.identity and starts[0]["from"] == "Approved" and starts[0]["to"] == "Working"
    assert starts[0]["acknowledgement"]["binding"] == {"branch": "agents/lead", "assignment": lead.identity}
    assert starts[0]["acknowledgement"]["revision"] == lifecycle.revision(world.gh.issues[issue].body)
    count = len(world.gh.records(issue))
    again = lead.run("start")
    assert again["ok"] and not again["changed"] and len(world.gh.records(issue)) == count
    assert again["final_action"] == outcome["final_action"]


def test_a_partial_start_retry_finishes_only_the_remaining_writes(world: World) -> None:
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    world.gh.crash_after = 0  # the checkpoint lands; the lane write fails
    first = lead.run("start")
    world.gh.crash_after = None
    assert lifecycle.exit_code(first) == 3 and binding(world, lead) == []
    assert "final_action" not in first
    assert lead.run("status")["allowed_commands"] == ["status", "start"]
    retried = lead.run("start")
    assert retried["ok"] and retried["state"] == "Working" and binding(world, lead) == [str(issue)]
    assert retried["final_action"] == {"rename_chat": f"Working #{issue} {world.gh.issues[issue].title}"}
    assert sum(1 for r in world.gh.records(issue) if r["kind"] == "acknowledgement") == 1


@pytest.mark.parametrize("context", ["primary", "main", "bound", "dirty", "stale"])
@pytest.mark.spec("LIFE-START-5")
def test_start_refuses_a_context_that_is_not_a_fresh_linked_worktree(world: World, context: str) -> None:
    """A primary checkout, the default branch, a bound branch, uncommitted changes or unpublished commits."""
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    repo = lead.repo
    if context == "primary":
        lead.repo = dataclasses.replace(world.assistant_repo)
    elif context == "main":
        repo.current_branch = DEFAULT_BRANCH
    elif context == "bound":
        world.objects.config[f"branch.{repo.current_branch}.{BINDING_KEY}"] = [str(issue + 7)]
    elif context == "dirty":
        repo.is_dirty = True
    else:
        lead.commit(src__old_py="old = 1\n")
    head = lead.repo.head
    reservation = lifecycle.observe(world.gh, issue).reservation
    assert reservation is not None
    token_digest = reservation.data["dispatch"]["token"]
    config = copy.deepcopy(world.objects.config)
    mark = len(world.gh.log)
    assert refusal(lead.run("start")) == "wrong-context"
    assert writes(world, mark) == [] and world.objects.config == config
    assert lead.repo.head == head
    after = lifecycle.observe(world.gh, issue).reservation
    assert after is not None and after.data["dispatch"]["token"] == token_digest
    assert world.gh.issues[issue].lane == "Approved"


@pytest.mark.spec("LIFE-START-2")
def test_start_fast_forwards_a_fresh_worktree_behind_the_remote_default_branch(world: World) -> None:
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    stale = lead.repo.head
    main = world.objects.commit((stale,), {**world.objects.files(stale), "new.py": "new = 1\n"})
    world.gh.branches[DEFAULT_BRANCH] = main
    mark = len(world.gh.log)

    outcome = lead.cli("start")

    assert outcome["ok"] and outcome["state"] == "Working" and outcome["queue_step"]["ok"]
    assert lead.repo.head == main and lead.repo.head != stale
    assert writes(world, mark) == ["comment", "lane"] and binding(world, lead) == [str(issue)]
    assert outcome["final_action"] == {"rename_chat": f"Working #{issue} {world.gh.issues[issue].title}"}


@pytest.mark.spec("LIFE-START-3")
def test_a_used_or_wrong_token_refuses_without_binding(world: World) -> None:
    issue, token = reserved(world)
    assert fresh_lead(world, issue, token).run("start")["ok"]
    for name, attempt in (("other", token), ("guess", "not-the-token")):
        other = fresh_lead(world, issue, attempt, name)
        config = copy.deepcopy(world.objects.config)
        assert refusal(other.run("start")) == "wrong-context"
        assert world.objects.config == config and binding(world, other) == []


@pytest.mark.parametrize("model", ["example-model-low", None])
@pytest.mark.spec("BUDGET-PROFILE-3")
def test_start_refuses_a_session_model_other_than_the_contract_model(profiled: World, model: str | None) -> None:
    """With execution profiles, a wrong or unreadable session model never starts."""
    world = profiled
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    world.session = dataclasses.replace(world.session, model=model)
    mark = len(world.gh.log)
    assert refusal(lead.run("start")) == "model-mismatch"
    assert writes(world, mark) == [] and binding(world, lead) == []
    assert world.gh.issues[issue].lane == "Approved"
    world.session = dataclasses.replace(world.session, model="example-model-medium")
    assert lead.run("start")["ok"]


@pytest.mark.parametrize("model", ["any-model", None])
@pytest.mark.spec("BUDGET-PROFILE-3")
def test_without_execution_profiles_start_checks_no_model(world: World, model: str | None) -> None:
    issue, token = reserved(world)
    world.session = dataclasses.replace(world.session, model=model)
    assert fresh_lead(world, issue, token).run("start")["ok"]


@pytest.mark.spec("LIFE-DISPATCH-4", "LIFE-CLOSE-5")
def test_the_assistant_records_the_lead_chat_after_start_without_changing_the_lane(world: World) -> None:
    issue, token = reserved(world, DECIDE)
    lead = fresh_lead(world, issue, token)
    assert lead.run("start")["ok"]
    status = world.assistant("status", issue)
    assert status["allowed_commands"] == ["status", "dispatch", "card"] and status["facts"]["lead_chat"] is None
    mark = len(world.gh.log)
    outcome = world.assistant("dispatch", issue, LEAD_CHAT)
    assert outcome["ok"] and outcome["state"] == "Working" and writes(world, mark) == ["comment"]
    record = world.gh.records(issue)[-1]
    reference = record["dispatch"]["lead"]
    reservation = lifecycle.observe(world.gh, issue).reservation
    assert reservation is not None
    assert world.resolved(reference, issue, "lead") == {"route": LEAD_CHAT, "reservation": reservation.url}
    assert record["owner"] == lead.identity and LEAD_CHAT not in json.dumps(world.gh.records(issue))
    status = world.assistant("status", issue)
    assert status["facts"]["lead_chat"] == reference and status["allowed_commands"] == ["status", "card"]
    again = world.assistant("dispatch", issue, LEAD_CHAT)
    assert again["ok"] and not again["changed"]
    assert refusal(world.assistant("dispatch", issue, "agent-host-session://lead/other")) == "owner-conflict"
    record = lead.decide()
    assert lead.run("complete", lifecycle.revision(world.gh.issues[issue].body), record)["ok"]
    assert lead.close()["ok"]
    assert archived(world, issue) == LEAD_CHAT


@pytest.mark.spec("LIFE-CLOSE-5")
def test_archiving_waits_for_the_lead_chat(world: World) -> None:
    """A delivery that never paused completes without the Lead chat record; archiving waits for it."""
    issue, token = reserved(world)
    lead = fresh_lead(world, issue, token)
    assert lead.run("start")["ok"]
    assert lead.deliver()["ok"]
    assert lead.cli("watch")["state"] == "Done"
    assert lead.close()["ok"]
    status = world.assistant("status", issue)
    assert "final_action" not in status and "dispatch" in status["allowed_commands"]
    assert world.assistant("dispatch", issue, LEAD_CHAT)["ok"]
    assert archived(world, issue) == LEAD_CHAT


@pytest.mark.spec("LIFE-DISPATCH-2")
def test_dispatch_refusals(world: World) -> None:
    issue = world.issue()
    assert refusal(world.assistant("dispatch", issue)) == "illegal-transition"
    assert refusal(world.assistant("dispatch", issue, LEAD_CHAT)) == "illegal-transition"
    world.gh.issues[issue].lane = "Approved"
    assert refusal(world.assistant("dispatch", issue)) == "approval-missing"
    blocker = world.issue()
    blocked = world.issue(blocked_by=(blocker,))
    world.approve(blocked)
    assert refusal(world.assistant("dispatch", blocked)) == "blocked-dependency"
    world.gh.issues[blocker].state, world.gh.issues[blocker].reason = "closed", "not_planned"
    assert world.assistant("dispatch", blocked)["ok"]
    world.approve(issue := world.issue())
    ctx = world.context(world.assistant_repo, issue, "assistant")
    no_assistant = lifecycle.execute(ctx, "dispatch", lambda: lifecycle.dispatch(ctx, None, None))
    assert refusal(no_assistant) == "wrong-context"
    assert refusal(world.assistant("dispatch", issue, "not-a-chat-link")) == "wrong-context"
    outcome = world.assistant("dispatch", issue)
    assert outcome["ok"] and TAKEN_LABEL in world.gh.issues[issue].labels
    assert fresh_lead(world, issue, outcome["token"]).run("start")["ok"]
    world.gh.issues[issue].lane = "Approved"
    assert refusal(world.assistant("dispatch", issue)) == "owner-conflict"


@pytest.mark.spec("REC-STATE-2")
def test_a_start_that_loses_a_race_stays_unbound_and_inert(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two chats pass the token check together: the first checkpoint wins; the loser binds nothing."""
    issue, token = reserved(world)
    stale = lifecycle.observe(world.gh, issue)
    winner, loser = fresh_lead(world, issue, token), fresh_lead(world, issue, token, "loser")
    assert winner.run("start")["ok"]
    real = lifecycle.observe
    reads = iter([stale])

    def observe(gh: Any, number: int, pulls: Any = None) -> lifecycle.Observed:
        return next(reads, None) or real(gh, number, pulls)

    monkeypatch.setattr(lifecycle, "observe", observe)
    outcome = loser.run("start")
    monkeypatch.setattr(lifecycle, "observe", real)
    assert outcome["refusal"]["code"] == "wrong-context" and binding(world, loser) == []
    status = winner.run("status")
    assert status["consistent"] and status["facts"]["owner"] == winner.identity
    assert world.assistant("status", issue)["consistent"]


def stale_once(monkeypatch: pytest.MonkeyPatch, stale: lifecycle.Observed) -> None:
    """The next issue read returns `stale`, as when another chat wrote between this command's read and its write."""
    real = lifecycle.observe
    reads = iter([stale])

    def observe(gh: Any, number: int, pulls: Any = None) -> lifecycle.Observed:
        return next(reads, None) or real(gh, number, pulls)

    monkeypatch.setattr(lifecycle, "observe", observe)


@pytest.mark.spec("REC-STATE-2", "LIFE-DISPATCH-3")
def test_a_start_with_a_token_a_re_dispatch_voided_stays_unbound_and_inert(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Lead reads before a re-dispatch and starts with the voided token after it: it loses cleanly."""
    issue, first = reserved(world, DECIDE)
    stale = lifecycle.observe(world.gh, issue)
    second = world.assistant("dispatch", issue)["token"]
    late = fresh_lead(world, issue, first, "late")
    with monkeypatch.context() as patch:
        stale_once(patch, stale)
        outcome = late.run("start")
    assert outcome["refusal"]["code"] == "wrong-context" and binding(world, late) == []
    observed = lifecycle.observe(world.gh, issue)
    assert observed.start is None and observed.reservation is not None
    assert observed.reservation.data["dispatch"]["token"] == lifecycle.token_digest(second)
    assert world.gh.issues[issue].lane == "Approved" and world.assistant("status", issue)["consistent"]
    lead = fresh_lead(world, issue, second, "current")
    assert lead.run("start")["ok"] and binding(world, lead) == [str(issue)]
    assert lead.run("status")["facts"]["owner"] == lead.identity
    assert world.assistant("dispatch", issue, LEAD_CHAT)["ok"]
    record = lead.decide()
    assert lead.run("complete", lifecycle.revision(world.gh.issues[issue].body), record)["ok"]
    assert lead.close()["ok"]
    assert archived(world, issue) == LEAD_CHAT


def test_a_re_dispatch_that_races_a_start_reports_it_and_voids_the_new_token(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Assistant reads before a Lead starts and reserves again after: the start keeps the issue."""
    issue, token = reserved(world)
    stale = lifecycle.observe(world.gh, issue)
    lead = fresh_lead(world, issue, token)
    assert lead.run("start")["ok"]
    with monkeypatch.context() as patch:
        stale_once(patch, stale)
        outcome = world.assistant("dispatch", issue)
    assert outcome["refusal"]["code"] == "owner-conflict" and "start" in outcome["refusal"]["reason"]
    observed = lifecycle.observe(world.gh, issue)
    assert observed.start is not None and observed.owner == lead.identity
    assert observed.reservation is not None and observed.reservation.data["dispatch"]["token"] == (
        lifecycle.token_digest(token)
    )
    status = lead.run("status")
    assert status["state"] == "Working" and status["consistent"], status
    assert world.assistant("status", issue)["consistent"]
    void = [r["dispatch"] for r in world.gh.records(issue) if r["kind"] == "dispatch"][-1]
    assert void["phase"] == "reservation" and void["token"] != lifecycle.token_digest(token)
    other = fresh_lead(world, issue, "token-void", "other")
    assert refusal(other.run("start")) == "wrong-context" and binding(world, other) == []


def archived(world: World, issue: int) -> str | None:
    """The Lead chat route the Assistant's status offers to archive, resolved through its private section."""
    status = world.assistant("status", issue)
    reference = (status.get("final_action") or {}).get("archive_chat")
    return None if reference is None else status["private"]["references"][reference]

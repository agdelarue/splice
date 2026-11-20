"""AC-1: every section 1 transition and command — success, ordered writes with readback, idempotent retry after
each partial write, and every listed refusal code."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

import pytest

from delivery import lifecycle
from delivery.github import Worktree
from delivery_fakes import BINDING_KEY, DEFAULT_BRANCH, QUEUE_CONTEXT, QUEUE_LABEL, READY_LABEL, TAKEN_LABEL
from delivery_world import (
    APPROVAL,
    ASSISTANT_LINK,
    GATES,
    PLAN,
    RESULTS,
    Lead,
    World,
    contract_body,
)

if TYPE_CHECKING:
    from collections.abc import Callable

pytest_plugins = ["delivery_fixtures"]


def writes(world: World, start: int = 0) -> list[str]:
    return [name for name, _detail in world.gh.log[start:]]


def kinds(world: World, issue: int) -> list[str]:
    return [record["kind"] for record in world.gh.records(issue)]


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"] and not outcome["changed"], outcome
    assert lifecycle.exit_code(outcome) == 2
    return str(outcome["refusal"]["code"])


# Success and ordered writes ------------------------------------------------------------------------------------


def test_approve_writes_checkpoint_then_ready_lane_then_label(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    mark = len(world.gh.log)
    outcome = world.assistant("approve", issue, revision, APPROVAL, "human", None)
    assert outcome["ok"] and outcome["state"] == "Ready" and outcome["changed"]
    assert writes(world, mark) == ["comment", "lane", "add_label"]
    record = world.gh.records(issue)[-1]
    assert record["approval"] == {
        "revision": revision,
        "decision": "approved",
        "authority": "human",
        "source": APPROVAL,
        "delegation": None,
    }
    assert READY_LABEL in world.gh.issues[issue].labels


def test_start_acknowledges_the_dispatched_revision_then_sets_running(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    mark = len(world.gh.log)
    outcome = lead.run("start")
    assert outcome["ok"] and outcome["state"] == "Running"
    assert writes(world, mark) == ["comment", "lane"]
    ack = world.gh.records(issue)[-1]
    assert ack["kind"] == "acknowledgement" and ack["owner"] == lead.owner
    assert ack["acknowledgement"]["revision"] == lifecycle.revision(world.gh.issues[issue].body)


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


def test_queue_reuses_an_existing_pr_and_returns_it_to_draft(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    world.gh.push(str(lead.issue), lead.repo.head)
    created = world.gh.create_pull(str(lead.issue), "t", f"Closes #{lead.issue}\n")
    world.gh.pulls[created.number].draft = False
    lead.prove()
    assert lead.run("queue")["ok"]
    assert len(world.gh.pulls) == 1 and world.gh.pulls[created.number].draft


def test_pause_in_running_checkpoints_then_needs_input(world: World) -> None:
    lead = world.lead()
    mark = len(world.gh.log)
    outcome = lead.run("pause", "spec contradiction", ASSISTANT_LINK)
    assert outcome["ok"] and outcome["state"] == "Needs input"
    assert writes(world, mark) == ["comment", "lane"]
    assert world.gh.records(lead.issue)[-1]["next_actor"] == ASSISTANT_LINK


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


def test_resume_records_answer_then_running(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "question", ASSISTANT_LINK)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.run("resume", revision, "agent-host-session://assistant/answer")
    assert outcome["ok"] and outcome["state"] == "Running"
    assert writes(world, mark) == ["comment", "lane"]
    answer = world.gh.records(lead.issue)[-1]
    assert answer["answer"] == {"source": "agent-host-session://assistant/answer", "revision": revision}
    assert answer["affected"] == []


def test_complete_evidence_only_checkpoints_lane_then_closes(world: World) -> None:
    lead = world.lead()
    lead.prove()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.run("complete", revision)
    assert outcome["ok"] and outcome["state"] == "Completed"
    assert writes(world, mark) == ["comment", "lane", "close"]
    acceptance = world.gh.records(lead.issue)[-1]
    assert acceptance["kind"] == "acceptance" and acceptance["criteria"] == RESULTS["criteria"]
    assert acceptance["ci"] is None and not world.gh.pulls


@pytest.mark.parametrize("merged", [False, True], ids=["closed", "merged"])
def test_complete_ignores_a_historical_branch_pr_closing_another_issue(world: World, merged: bool) -> None:
    lead = world.lead()
    foreign = world.issue()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Historical delivery", f"Closes #{foreign}\n")
    historical = world.gh.pulls[pull.number]
    historical.state = "closed"
    historical.merge_commit = lead.repo.head if merged else None
    previous = copy.deepcopy(historical)
    lead.prove()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    outcome = lead.run("complete", revision)
    assert outcome["ok"] and outcome["state"] == "Completed"
    assert writes(world, mark) == ["comment", "lane", "close"]
    assert world.gh.issues[foreign].state == "open" and world.gh.pulls[pull.number] == previous


@pytest.mark.parametrize(
    ("closes", "state"), [("other", "open"), ("own", "open"), ("own", "closed"), ("own", "merged")]
)
def test_complete_refuses_an_open_branch_pr_or_one_closing_this_issue(world: World, closes: str, state: str) -> None:
    lead = world.lead()
    closing = lead.issue if closes == "own" else world.issue()
    pull = world.gh.create_pull(lead.repo.current_branch or "", "Delivery", f"Closes #{closing}\n")
    world.gh.pulls[pull.number].state = "open" if state == "open" else "closed"
    world.gh.pulls[pull.number].merge_commit = lead.repo.head if state == "merged" else None
    lead.prove()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    mark = len(world.gh.log)
    assert refusal(lead.run("complete", revision)) == "not-evidence-only"
    assert writes(world, mark) == [] and world.gh.issues[lead.issue].state == "open"


def test_validate_checkpoints_the_exact_digest_and_never_approves(world: World) -> None:
    issue = world.issue()
    outcome = world.assistant("validate", issue, None)
    assert outcome["ok"] and outcome["state"] == "Not ready"
    assert kinds(world, issue) == ["validation"]
    candidate = contract_body("Candidate wording.")
    outcome = world.assistant("validate", issue, candidate)
    assert outcome["validated"] == lifecycle.revision(candidate)
    assert world.gh.issues[issue].lane == "Not ready" and READY_LABEL not in world.gh.issues[issue].labels


def test_dispatch_reserves_then_records_receipt_and_binds_the_new_worktree(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    mark = len(world.gh.log)
    assert world.assistant("dispatch", issue, None)["ok"]
    assert writes(world, mark) == ["comment", "add_label"]
    reservation = world.gh.records(issue)[-1]["dispatch"]
    assert reservation["phase"] == "reservation" and reservation["worktrees"] == ["/repo"]
    world.trees.append(Worktree("/repo.worktrees/x", "agents/x"))
    outcome = world.assistant("dispatch", issue, "agent-host-session://lead/x")
    assert outcome["ok"] and outcome["binding"] == "agents/x"
    receipt = world.gh.records(issue)[-1]
    assert receipt["owner"] == "agent-host-session://lead/x"
    assert receipt["dispatch"]["binding"] == {"branch": "agents/x", "worktree": "/repo.worktrees/x"}
    assert world.objects.config[f"branch.agents/x.{BINDING_KEY}"] == [str(issue)]


@pytest.mark.parametrize("unbound_count", [0, 1, 2])
def test_dispatch_receipt_ignores_other_issues_bound_worktrees(world: World, unbound_count: int) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    for index in range(2):
        branch = f"agents/other-{index}"
        world.trees.append(Worktree(f"/repo.worktrees/other-{index}", branch))
        world.objects.config[f"branch.{branch}.{BINDING_KEY}"] = [str(issue + index + 1)]
    for index in range(unbound_count):
        world.trees.append(Worktree(f"/repo.worktrees/new-{index}", f"agents/new-{index}"))
    mark = len(world.gh.log)
    outcome = world.assistant("dispatch", issue, "agent-host-session://lead/new")
    if unbound_count == 1:
        assert outcome["ok"] and outcome["binding"] == "agents/new-0"
        assert world.objects.config[f"branch.agents/new-0.{BINDING_KEY}"] == [str(issue)]
    else:
        assert refusal(outcome) == ("owner-conflict" if unbound_count == 0 else "wrong-context")
        assert writes(world, mark) == []
    for index in range(2):
        assert world.objects.config[f"branch.agents/other-{index}.{BINDING_KEY}"] == [str(issue + index + 1)]


def test_dispatch_refresh_supersedes_stale_snapshot_before_creation(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    previous = lifecycle.observe(world.gh, issue).reservation
    assert previous is not None
    world.trees.append(Worktree("/repo.worktrees/stale", "agents/stale"))
    mark = len(world.gh.log)
    outcome = world.assistant("dispatch", issue, None, True)
    assert outcome["ok"] and outcome["changed"] and outcome["state"] == "Ready"
    assert writes(world, mark) == ["comment"]
    refreshed = lifecycle.observe(world.gh, issue).reservation
    assert refreshed is not None and refreshed.operation != previous.operation
    assert refreshed.data["dispatch"] == {
        "phase": "reservation",
        "revision": previous.contract,
        "worktrees": ["/repo", "/repo.worktrees/stale"],
        "supersedes": previous.url,
        "assistant": ASSISTANT_LINK,
    }
    assert previous.data == lifecycle.observe(world.gh, issue).records[-2].data
    assert world.assistant("status", issue)["allowed_commands"] == ["status", "validate", "dispatch", "withdraw"]
    again = world.assistant("dispatch", issue, None, True)
    assert again["ok"] and not again["changed"] and again["operation"] == refreshed.operation
    world.trees.append(Worktree("/repo.worktrees/new", "agents/new"))
    receipt = world.assistant("dispatch", issue, "agent-host-session://lead/new")
    assert receipt["ok"] and receipt["binding"] == "agents/new"
    assert f"branch.agents/stale.{BINDING_KEY}" not in world.objects.config


def test_dispatch_refresh_refuses_without_reservation_or_after_receipt(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert refusal(world.assistant("dispatch", issue, None, True)) == "illegal-transition"
    assert world.assistant("dispatch", issue, None)["ok"]
    assert refusal(world.assistant("dispatch", issue, "agent-host-session://lead/new", True)) == "illegal-transition"
    world.trees.append(Worktree("/repo.worktrees/new", "agents/new"))
    assert world.assistant("dispatch", issue, "agent-host-session://lead/new")["ok"]
    mark = len(world.gh.log)
    assert refusal(world.assistant("dispatch", issue, None, True)) == "owner-conflict"
    assert writes(world, mark) == []


def test_dispatch_refresh_refuses_changed_revision_and_new_blocker(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    old_body = world.gh.issues[issue].body
    world.gh.issues[issue].body = contract_body("Changed contract.")
    assert refusal(world.assistant("dispatch", issue, None, True)) == "approval-missing"
    comments = world.gh.comments_by_issue[issue]
    original = list(comments)
    for index, comment in enumerate(comments):
        if '"kind":"approval"' in comment.body:
            body = comment.body.replace(lifecycle.revision(old_body), lifecycle.revision(world.gh.issues[issue].body))
            comments[index] = type(comment)(comment.id, comment.url, body, comment.author, comment.created_at)
    assert refusal(world.assistant("dispatch", issue, None, True)) == "revision-mismatch"
    world.gh.comments_by_issue[issue] = original
    world.gh.issues[issue].body = old_body
    world.gh.issues[issue].blocked_by = (world.issue(),)
    assert refusal(world.assistant("dispatch", issue, None, True)) == "blocked-dependency"


def test_dispatch_receipt_retry_never_overwrites_a_foreign_binding(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    world.trees.append(Worktree("/repo.worktrees/new", "agents/new"))
    owner = "agent-host-session://lead/new"
    assert world.assistant("dispatch", issue, owner)["ok"]
    world.objects.config[f"branch.agents/new.{BINDING_KEY}"] = [str(issue + 1)]
    assert refusal(world.assistant("dispatch", issue, owner)) == "owner-conflict"
    assert world.objects.config[f"branch.agents/new.{BINDING_KEY}"] == [str(issue + 1)]


def test_amend_records_old_and_new_approval_then_replaces_the_body(world: World) -> None:
    issue = world.issue()
    old = lifecycle.revision(world.gh.issues[issue].body)
    new_body = contract_body(gates=GATES.replace("all pass", "all pass twice"))
    mark = len(world.gh.log)
    outcome = world.assistant("amend", issue, new_body, old, APPROVAL)
    assert outcome["ok"] and outcome["contract"] == lifecycle.revision(new_body)
    assert writes(world, mark) == ["comment", "edit_body"]
    record = world.gh.records(issue)[-1]
    assert record["previous_contract"] == old and record["contract"] == lifecycle.revision(new_body)
    assert record["affected"] == ["AC-1"] and record["approval"]["new"] == APPROVAL


def test_amend_invalidates_old_acknowledgement_and_resume_reacknowledges(world: World) -> None:
    lead = world.lead()
    lead.prove()
    lead.run("pause", "contract gap", ASSISTANT_LINK)
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    new_body = contract_body("Amended work.")
    assert world.assistant("amend", lead.issue, new_body, old, APPROVAL)["ok"]
    status = lead.run("status")
    assert status["state"] == "Needs input" and status["allowed_commands"] == ["status", "resume", "report"]
    outcome = lead.run("resume", lifecycle.revision(new_body), None)
    assert outcome["ok"]
    assert world.gh.records(lead.issue)[-1]["affected"] == ["AC-1"]
    # The old proof no longer authorizes queueing under the new revision.
    lead.commit(src__x_py="x\n")
    lead.push()
    assert refusal(lead.run("queue")) == "proof-stale"


def test_shelve_releases_ownership_and_keeps_the_issue_open(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "human decision", ASSISTANT_LINK)
    mark = len(world.gh.log)
    outcome = world.assistant("shelve", lead.issue, "agent-host-session://human/shelve")
    assert outcome["ok"] and outcome["state"] == "Not ready"
    assert writes(world, mark) == ["comment", "remove_label", "remove_label", "lane"]
    issue = world.gh.issues[lead.issue]
    assert issue.state == "open" and not issue.labels & {TAKEN_LABEL, READY_LABEL}
    record = world.gh.records(lead.issue)[-1]["shelve"]
    assert record["previous_owner"] == lead.owner and record["branch"] == lead.repo.current_branch
    assert world.assistant("status", lead.issue)["consistent"]


WITHDRAWAL = "agent-host-session://human/withdraw"


def test_withdraw_returns_unreserved_ready_work_to_not_ready(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    approval = lifecycle.observe(world.gh, issue).approved(lifecycle.revision(world.gh.issues[issue].body))
    assert approval is not None
    mark = len(world.gh.log)
    outcome = world.assistant("withdraw", issue, WITHDRAWAL)
    assert outcome["ok"] and outcome["state"] == "Not ready" and outcome["changed"]
    assert writes(world, mark) == ["comment", "remove_label", "lane"]
    assert world.gh.issues[issue].state == "open" and READY_LABEL not in world.gh.issues[issue].labels
    record = world.gh.records(issue)[-1]
    assert record["kind"] == "withdraw" and record["owner"] is None
    assert (record["from"], record["to"]) == ("Ready", "Not ready")
    assert record["withdraw"] == {"source": WITHDRAWAL, "approval": approval.url}
    status = world.assistant("status", issue)
    assert status["consistent"] and status["allowed_commands"] == ["status", "validate", "approve", "amend"]
    again = world.assistant("withdraw", issue, WITHDRAWAL)
    assert again["ok"] and not again["changed"] and again["operation"] == outcome["operation"]


def test_withdrawal_voids_the_approval_until_the_contract_is_approved_again(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("withdraw", issue, WITHDRAWAL)["ok"]
    world.gh.issues[issue].lane = "Ready"  # a manual lane write cannot restore the voided approval
    outcome = world.assistant("status", issue)
    assert not outcome["consistent"] and "approval-missing" in outcome["discrepancies"][0]
    assert refusal(world.assistant("dispatch", issue, None)) == "approval-missing"
    world.gh.issues[issue].lane = "Not ready"
    revision = lifecycle.revision(world.gh.issues[issue].body)
    approved = world.assistant("approve", issue, revision, "agent-host-session://human/again", "human", None)
    assert approved["ok"] and approved["state"] == "Ready" and READY_LABEL in world.gh.issues[issue].labels
    status = world.assistant("status", issue)
    assert status["consistent"] and status["allowed_commands"] == ["status", "validate", "dispatch", "withdraw"]
    lead = world.dispatch(issue)
    assert lead.run("start")["state"] == "Running"


def test_ready_lane_after_withdrawal_offers_only_the_withdraw_retry(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("withdraw", issue, WITHDRAWAL)["ok"]
    world.gh.issues[issue].lane = "Ready"
    assert world.assistant("status", issue)["allowed_commands"] == ["status", "withdraw"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert refusal(world.assistant("approve", issue, revision, APPROVAL, "human", None)) == "owner-conflict"
    assert world.assistant("withdraw", issue, WITHDRAWAL)["state"] == "Not ready"
    assert world.assistant("status", issue)["consistent"]


def test_proof_plan_records_plan_then_results_bound_to_own_diff(world: World) -> None:
    lead = world.lead()
    tip = lead.commit(src__y_py="y\n")
    assert lead.run("proof-plan", PLAN, None)["ok"]
    assert lead.run("proof-plan", None, RESULTS)["ok"]
    proof = world.gh.records(lead.issue)[-1]
    assert proof["kind"] == "proof" and proof["proof"]["tip"] == tip
    assert proof["proof"]["base"] == world.gh.branches[DEFAULT_BRANCH]
    assert proof["proof"]["diff"] == lead.repo.diff_digest(proof["proof"]["base"], tip)
    assert proof["plan"] == proof["subject"]["plan"]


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
    return lambda: lead.run("resume", revision, "agent-host-session://answer")


def _complete(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    lead.prove()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    return lambda: lead.run("complete", revision)


def _shelve(world: World) -> Callable[[], dict[str, Any]]:
    lead = world.lead()
    lead.run("pause", "why", ASSISTANT_LINK)
    return lambda: world.assistant("shelve", lead.issue, "agent-host-session://human")


def _withdraw(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    return lambda: world.assistant("withdraw", issue, WITHDRAWAL)


def _reserve(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    return lambda: world.assistant("dispatch", issue, None)


def _receipt(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    world.assistant("dispatch", issue, None)
    world.trees.append(Worktree("/repo.worktrees/r", "agents/r"))
    return lambda: world.assistant("dispatch", issue, "agent-host-session://lead/r")


def _refresh(world: World) -> Callable[[], dict[str, Any]]:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    world.trees.append(Worktree("/repo.worktrees/stale", "agents/stale"))
    world.gh.issues[issue].labels.remove(TAKEN_LABEL)
    return lambda: world.assistant("dispatch", issue, None, True)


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
    "withdraw": _withdraw,
    "dispatch-reserve": _reserve,
    "dispatch-receipt": _receipt,
    "dispatch-refresh": _refresh,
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
    issue = world.issue(lane="Ready")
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
            world.gh.issues[issue].body += "changed\n"
            contract = lifecycle.revision(world.gh.issues[issue].body)
        else:
            assert world.assistant("dispatch", issue, None)["ok"]
            world.gh.comments_by_issue[issue] = [
                c for c in world.gh.comments(issue) if '"kind":"approval"' not in c.body
            ]
        expected = "owner-conflict"
    assert refusal(world.assistant("approve", issue, contract, source, authority, delegation)) == expected


@pytest.mark.parametrize("crash", [0, 1])
def test_ready_approval_repair_retries_after_checkpoint_or_label_failures(world: World, crash: int) -> None:
    issue = world.issue(lane="Ready")
    current = lifecycle.revision(world.gh.issues[issue].body)
    world.gh.crash_after = crash
    first = world.assistant("approve", issue, current, APPROVAL, "human", None)
    assert not first["ok"] and first["refusal"]["code"] == "state-unavailable"
    world.gh.crash_after = None
    assert world.assistant("approve", issue, current, APPROVAL, "human", None)["ok"]
    assert len(world.gh.records(issue)) == 1
    assert READY_LABEL in world.gh.issues[issue].labels


def test_delegated_approval_is_recorded_with_its_delegation(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    delegation = "agent-host-session://human/delegation"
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


def test_start_refuses_a_competing_owner_and_wrong_context(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    other = Lead(world, issue, lead.repo, "agent-host-session://lead/other")
    stranger = copy.copy(lead.repo)
    stranger.current_branch = "agents/elsewhere"
    assert refusal(Lead(world, issue, stranger, lead.owner).run("start")) == "wrong-context"
    # A second receipt for a different owner without shelving is a competing owner.
    world.trees.append(Worktree("/repo.worktrees/second", "agents/second"))
    world.gh.records(issue)
    receipt = next(r for r in world.gh.records(issue) if r.get("dispatch", {}).get("phase") == "receipt")
    duplicate = dict(receipt, operation="00000000-0000-0000-0000-0000000000ff", owner=other.owner)
    world.gh.comment(issue, lifecycle.format_record(duplicate))
    assert refusal(lead.run("start")) == "owner-conflict"


def test_queue_refusals(world: World) -> None:
    lead = world.lead()
    lead.repo.is_dirty = True
    assert refusal(lead.run("queue")) == "dirty-worktree"
    lead.repo.is_dirty = False
    lead.commit(src__z_py="z\n")
    assert refusal(lead.run("queue")) == "proof-missing"
    lead.push()
    assert refusal(lead.run("queue")) == "proof-missing"
    assert lead.run("proof-plan", PLAN, None)["ok"]
    failing = {"criteria": [{"id": "AC-1", "verdict": "fail", "subject": "own diff", "evidence": ["log://f"]}]}
    assert lead.run("proof-plan", None, failing)["ok"]
    assert refusal(lead.run("queue")) == "proof-missing"
    assert lead.run("proof-plan", None, RESULTS)["ok"]
    lead.commit(src__z_py="changed after proof\n")
    lead.push()
    assert refusal(lead.run("queue")) == "proof-stale"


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


def test_queue_refuses_approval_missing(world: World) -> None:
    lead = world.lead()
    lead.commit(src__m_py="m\n")
    lead.push()
    lead.prove()
    comments = world.gh.comments_by_issue[lead.issue]
    world.gh.comments_by_issue[lead.issue] = [c for c in comments if '"kind":"approval"' not in c.body]
    assert refusal(lead.run("queue")) == "approval-missing"


def test_pause_resume_and_complete_refusals(world: World) -> None:
    lead = world.lead()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(lead.run("pause", " ", ASSISTANT_LINK)) == "reason-missing"
    assert refusal(lead.run("resume", revision, "x")) == "illegal-transition"
    assert refusal(lead.run("complete", revision)) == "proof-missing"
    lead.run("proof-plan", PLAN, None)
    assert refusal(lead.run("complete", "sha256:" + "1" * 64)) == "revision-mismatch"
    lead.commit(src__c_py="c\n")
    lead.prove()
    assert refusal(lead.run("complete", revision)) == "not-evidence-only"
    lead.run("pause", "q", ASSISTANT_LINK)
    assert refusal(lead.run("resume", revision, None)) == "answer-missing"
    assert refusal(lead.run("resume", "sha256:" + "2" * 64, "x")) == "revision-mismatch"
    world.gh.issues[lead.issue].body += "unapproved\n"
    changed = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert refusal(lead.run("resume", changed, "x")) == "approval-missing"


def test_complete_refuses_unresolved_wait_and_stale_proof(world: World) -> None:
    lead = world.lead()
    lead.prove()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    pause = lifecycle.new_record(
        "pause",
        issue=lead.issue,
        actor="lead",
        owner=lead.owner,
        contract=revision,
        source="Merging",
        target="Needs input",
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


def test_proof_plan_refusals(world: World) -> None:
    lead = world.lead()
    assert refusal(lead.run("proof-plan", {"criteria": [], "commands": []}, None)) == "invalid-plan"
    assert refusal(lead.run("proof-plan", None, RESULTS)) == "invalid-plan"
    world.gh.issues[lead.issue].body += "drift\n"
    assert refusal(lead.run("proof-plan", PLAN, None)) == "revision-mismatch"


def test_validate_refusals(world: World) -> None:
    issue = world.issue()
    assert refusal(world.assistant("validate", issue, "nope")) == "invalid-contract"
    late = contract_body(gates="AC-1 | required | Live check | queue | passes | post-merge run link")
    assert refusal(world.assistant("validate", issue, late)) == "post-merge-evidence"


@pytest.mark.parametrize("field", [2, 3, 4, 5])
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
def test_validate_refuses_required_workflow_owned_criteria(world: World, field: int, workflow: str) -> None:
    issue = world.issue()
    cells = ["AC-1", "required", "Unit tests", "fixtures", "all pass", "test names"]
    cells[field] = workflow
    result = world.assistant("validate", issue, contract_body(gates=" | ".join(cells)))
    assert refusal(result) == "invalid-contract"
    assert "workflow-owned" in result["refusal"]["reason"]
    assert not world.gh.records(issue)


@pytest.mark.parametrize(
    "gate",
    [
        "AC-1 | required | Unit tests | CI configuration fixtures | all pass | test names",
        "AC-1 | required | Review | premerge source | policy implemented | source diff",
        "AC-1 | required | Unit tests | fast gate configuration fixtures | all pass | test names",
        "AC-1 | required | Unit tests | merge result fixtures | merged flag is true | test names",
        "AC-1 | required | Integration tests | merge algorithm fixtures | all pass | test names",
        "AC-1 | advisory | CI | current-head run | fast gate passes | CI run URL",
    ],
)
def test_validate_allows_local_proof_and_ci_source_review(world: World, gate: str) -> None:
    issue = world.issue()
    if "advisory" in gate:
        gate = GATES.splitlines()[0] + "\n" + gate.replace("AC-1", "AC-2")
    assert world.assistant("validate", issue, contract_body(gates=gate))["ok"]


def test_dispatch_refusals(world: World) -> None:
    issue = world.issue()
    assert refusal(world.assistant("dispatch", issue, None)) == "illegal-transition"
    world.gh.issues[issue].lane = "Ready"
    assert refusal(world.assistant("dispatch", issue, None)) == "approval-missing"
    blocker = world.issue()
    blocked = world.issue(blocked_by=(blocker,))
    world.approve(blocked)
    assert refusal(world.assistant("dispatch", blocked, None)) == "blocked-dependency"
    world.approve(issue := world.issue())
    assert world.assistant("dispatch", issue, None)["ok"]
    again = world.assistant("dispatch", issue, None)
    assert again["ok"] and not again["changed"]
    assert refusal(world.assistant("dispatch", issue, "agent-host-session://lead/none")) == "wrong-context"
    world.trees.append(Worktree("/repo.worktrees/bound", "agents/bound"))
    world.objects.config[f"branch.agents/bound.{BINDING_KEY}"] = ["1"]
    assert refusal(world.assistant("dispatch", issue, "agent-host-session://lead/b")) == "owner-conflict"
    del world.objects.config[f"branch.agents/bound.{BINDING_KEY}"]
    assert world.assistant("dispatch", issue, "agent-host-session://lead/b")["ok"]
    assert refusal(world.assistant("dispatch", issue, None)) == "owner-conflict"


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


def test_shelve_refusals(world: World) -> None:
    lead = world.lead()
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "illegal-transition"
    assert lead.deliver()["ok"]
    lead.run("pause", "q", ASSISTANT_LINK)
    world.gh.issues[lead.issue].lane = "Needs input"  # observed lane without the workflow's release
    assert refusal(world.assistant("shelve", lead.issue, None)) == "approval-missing"
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "queue-active"


def test_shelve_refuses_an_unsettled_pause(world: World) -> None:
    lead = world.lead()
    world.gh.issues[lead.issue].lane = "Needs input"
    assert refusal(world.assistant("shelve", lead.issue, "s")) == "unresolved-wait"


def test_withdraw_refuses_reserved_or_owned_work(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert refusal(world.assistant("withdraw", issue, None)) == "approval-missing"
    assert refusal(world.assistant("withdraw", issue, " ")) == "approval-missing"
    assert world.assistant("dispatch", issue, None)["ok"]
    assert refusal(world.assistant("withdraw", issue, "s")) == "owner-conflict"
    world.gh.issues[issue].labels.discard(TAKEN_LABEL)  # the reservation checkpoint alone still refuses
    assert refusal(world.assistant("withdraw", issue, "s")) == "owner-conflict"
    owned = world.issue()
    world.approve(owned)
    world.dispatch(owned)  # receipt recorded, not yet started
    assert refusal(world.assistant("withdraw", owned, "s")) == "owner-conflict"
    labelled = world.issue()
    world.approve(labelled)
    world.gh.issues[labelled].labels.add(TAKEN_LABEL)
    assert refusal(world.assistant("withdraw", labelled, "s")) == "owner-conflict"


@pytest.mark.parametrize("lane", ["Not ready", "Running", "Needs input", "Merging", "Completed"])
def test_withdraw_refuses_every_lane_but_ready(world: World, lane: str) -> None:
    if lane == "Not ready":
        issue = world.issue()
    else:
        lead = world.lead()
        if lane == "Needs input":
            lead.run("pause", "q", ASSISTANT_LINK)
        elif lane == "Merging":
            assert lead.deliver()["ok"]
        elif lane == "Completed":
            lead.prove()
            assert lead.run("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
        issue = lead.issue
    assert world.gh.issues[issue].lane == lane
    assert refusal(world.assistant("withdraw", issue, "s")) == "illegal-transition"


def test_every_command_refuses_the_wrong_context(world: World) -> None:
    lead = world.lead()
    primary = world.assistant_repo
    as_lead = Lead(world, lead.issue, primary, lead.owner)
    for command in ("status", "start", "queue", "complete"):
        args = (lifecycle.revision(world.gh.issues[lead.issue].body),) if command == "complete" else ()
        assert refusal(as_lead.run(command, *args)) == "wrong-context"
    ctx = world.context(lead.repo, lead.issue, "assistant")
    outcome = lifecycle.execute(ctx, "validate", lambda: lifecycle.validate(ctx, None))
    assert refusal(outcome) == "wrong-context"


def test_unreadable_github_is_state_unavailable_with_exit_3(world: World) -> None:
    lead = world.lead()
    world.gh.unavailable_reads.add("comments")
    outcome = lead.run("status")
    assert not outcome["ok"] and outcome["refusal"]["code"] == "state-unavailable"
    assert lifecycle.exit_code(outcome) == 3

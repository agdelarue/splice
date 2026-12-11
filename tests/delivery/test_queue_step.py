"""AC-3: event-sequence tests of the queue step proving Q1-Q6 and every queue special case.

Q1 is asserted by the world fixture after every GitHub write (at most one PR has unfinished queue-app CI).
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

import pytest

from conftest import run_git
from delivery import lifecycle, queue_step
from delivery.github import Freeze, GitRepo, UnavailableError
from delivery.lifecycle import PartialWriteError
from delivery_fakes import (
    DEFAULT_BRANCH,
    OWNER_LOGIN,
    PREMERGE_CONTEXT,
    QUEUE_CONTEXT,
    QUEUE_LABEL,
    SLOT_CONTEXT,
)
from delivery_world import ASSISTANT_LINK, DECIDE, Lead, World, contract_body

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]


def in_ci(world: World) -> set[int]:
    return world.gh.authorized_ci()


def lane(world: World, lead: Lead) -> str | None:
    return world.gh.issues[lead.issue].lane


def queued(world: World, *count: int) -> list[Lead]:
    leads = []
    for index in range(count[0] if count else 2):
        lead = world.lead()
        assert lead.deliver(**{f"src__f{lead.issue}_py": f"{index}\n"})["ok"]
        leads.append(lead)
    return leads


def last_release(world: World, lead: Lead) -> dict[str, Any]:
    return next(r for r in reversed(world.gh.records(lead.issue)) if r["kind"] == "release")


@pytest.mark.parametrize("pull_ref", [False, True], ids=["missing-pull-ref", "normal"])
@pytest.mark.spec("QUEUE-PROMOTE-1")
def test_promotion_fetches_verified_head_branch(world: World, repo: Path, pull_ref: bool) -> None:
    lead = queued(world, 1)[0]
    head = run_git(repo, "rev-parse", "HEAD")
    branch = str(lead.issue)
    run_git(repo, "push", "origin", f"HEAD:refs/heads/{branch}")
    if pull_ref:
        run_git(repo, "push", "origin", f"HEAD:refs/pull/{lead.pr}/head")
    else:
        assert not run_git(repo, "ls-remote", "origin", f"refs/pull/{lead.pr}/head")
    engine = queue_step.QueueStep(world.gh, GitRepo(str(repo)))
    view = engine.view(world.gh.pull(lead.pr))
    view.pull = dataclasses.replace(view.pull, head_sha=head)
    assert engine.update_main(view, head) == head


@pytest.mark.spec("QUEUE-PROMOTE-1", "QUEUE-SETTLE-3")
def test_updated_head_is_fetched_and_verified_without_pull_ref(
    world: World, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = queued(world, 1)[0]
    original = run_git(repo, "rev-parse", "HEAD")
    branch = str(lead.issue)
    run_git(repo, "checkout", "-b", branch)
    (repo / "feature.txt").write_text("feature\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "feature")
    head = run_git(repo, "rev-parse", "HEAD")
    run_git(repo, "push", "origin", f"HEAD:refs/heads/{branch}")
    run_git(repo, "checkout", "main")
    (repo / "base.txt").write_text("base\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "advance base")
    main = run_git(repo, "rev-parse", "HEAD")
    run_git(repo, "push", "origin", f"HEAD:refs/heads/{DEFAULT_BRANCH}")
    engine = queue_step.QueueStep(world.gh, GitRepo(str(repo)))
    view = engine.view(world.gh.pull(lead.pr))
    view.pull = dataclasses.replace(view.pull, head_sha=head)
    stamped: list[str] = []

    def update(number: int, expected: str) -> str:
        assert number == lead.pr and expected == head
        run_git(repo, "checkout", branch)
        run_git(repo, "merge", "--no-ff", "main", "-m", "merge base")
        run_git(repo, "push", "origin", branch)
        return run_git(repo, "rev-parse", "HEAD")

    monkeypatch.setattr(world.gh, "update_branch", update)
    monkeypatch.setattr(world.gh, "main_sha", lambda: main)
    monkeypatch.setattr(engine, "stamp", lambda _view, new: stamped.append(new))
    new = engine.update_main(view, main)
    assert new is not None and new not in {original, main, head}
    assert stamped == [new]
    assert not run_git(repo, "ls-remote", "origin", f"refs/pull/{lead.pr}/head")
    assert run_git(repo, "rev-parse", f"{new}^1") == head
    assert run_git(repo, "rev-parse", f"{new}^2") == main


@pytest.mark.spec("QUEUE-MERGE-2")
def test_merged_head_is_fetched_from_the_pull_ref_without_its_branch(world: World, repo: Path) -> None:
    lead = queued(world, 1)[0]
    head = run_git(repo, "rev-parse", "HEAD")
    run_git(repo, "push", "origin", f"HEAD:refs/pull/{lead.pr}/head")
    assert not run_git(repo, "ls-remote", "origin", f"refs/heads/{lead.issue}")
    engine = queue_step.QueueStep(world.gh, GitRepo(str(repo)))
    pull = dataclasses.replace(world.gh.pull(lead.pr), head_sha=head, state="merged")
    engine.fetch_merged_head(pull)
    assert engine.repo.rev_parse("FETCH_HEAD") == head
    run_git(repo, "commit", "--allow-empty", "-m", "another head")
    with pytest.raises(UnavailableError, match=f"refs/pull/{lead.pr}/head fetched {head}"):
        engine.fetch_merged_head(dataclasses.replace(pull, head_sha=run_git(repo, "rev-parse", "HEAD")))


@pytest.mark.parametrize("branch_state", ["mismatch", "missing"])
@pytest.mark.spec("QUEUE-PROMOTE-1")
def test_unavailable_head_branch_is_retryable(
    world: World, repo: Path, monkeypatch: pytest.MonkeyPatch, branch_state: str
) -> None:
    lead = queued(world, 1)[0]
    main = run_git(repo, "rev-parse", "HEAD")
    if branch_state == "mismatch":
        run_git(repo, "push", "origin", f"HEAD:refs/heads/{lead.issue}")
    engine = queue_step.QueueStep(world.gh, GitRepo(str(repo)))
    view = engine.view(world.gh.pull(lead.pr))
    # The reported PR head must not be accepted just because its object is already local.
    run_git(repo, "commit", "--allow-empty", "-m", "reported head")
    view.pull = dataclasses.replace(view.pull, head_sha=run_git(repo, "rev-parse", "HEAD"))
    ctx = world.context(world.assistant_repo, lead.issue, "assistant")
    ctx.repo = engine.repo
    monkeypatch.setattr(queue_step, "queue_context", lambda *_args: None)
    monkeypatch.setattr(queue_step.QueueStep, "step", lambda self: self.update_main(view, main))
    outcome = queue_step.local_step(ctx)
    assert not outcome["ok"]
    assert outcome["refusal"]["code"] == "state-unavailable"
    assert outcome["refusal"]["retryable"]
    reason = outcome["refusal"]["reason"]
    if branch_state == "mismatch":
        assert main in reason and view.pull.head_sha in reason
    else:
        assert "couldn't find remote ref" in reason
    assert world.gh.pulls[lead.pr].draft and lane(world, lead) == "Merging"


# Q1. One at a time ----------------------------------------------------------------------------------------------


@pytest.mark.spec("CI-LANE-1")
def test_q1_concurrent_arrivals_and_duplicate_steps_promote_one(world: World) -> None:
    first, second, third = queued(world, 3)
    for _ in range(3):
        world.step()
    assert in_ci(world) == {first.pr}
    assert all(world.gh.pulls[lead.pr].draft for lead in (second, third))
    world.gh.finish(first.pr)
    world.step()
    world.step()
    assert in_ci(world) == {second.pr}


@pytest.mark.spec("CI-LANE-1", "QUEUE-SLOT-3")
def test_q1_manual_ready_and_push_events_get_no_ci_and_are_drafted(world: World) -> None:
    first, second = queued(world)
    world.step()
    world.gh.set_draft(second.pr, False)  # a human marks the waiting PR ready
    assert {run.pr for run in world.gh.active_runs()} == {first.pr, second.pr}
    assert in_ci(world) == {first.pr}  # its run has no queue-app authority
    world.step()
    assert world.gh.pulls[second.pr].draft and {run.pr for run in world.gh.active_runs()} == {first.pr}
    assert lane(world, second) == "Working" and last_release(world, second)["refusal"]["code"] == "stamp-invalid"


@pytest.mark.spec("QUEUE-RELEASE-1")
def test_q1_cancellation_lag_holds_the_slot_until_terminal(world: World) -> None:
    first, second = queued(world)
    world.step()
    first.run("pause", "human pause", ASSISTANT_LINK)
    world.gh.cancel_lag = True
    with pytest.raises(PartialWriteError, match="not yet terminal"):
        world.step()
    assert in_ci(world) == {first.pr} and world.gh.pulls[second.pr].draft
    assert world.gh.status_by_sha[world.gh.pulls[first.pr].head_sha][SLOT_CONTEXT].state == "pending"
    world.gh.settle_cancellations()
    world.gh.cancel_lag = False
    world.step()
    assert in_ci(world) == {second.pr} and lane(world, first) == "Input needed"


@pytest.mark.spec("QUEUE-SLOT-1")
def test_q1_conflicting_reservations_are_revoked_then_the_oldest_promoted(world: World) -> None:
    first, second = queued(world)
    world.step()
    # A forged second reservation: slot pending and ready, as a duplicate promotion would leave it.
    head = world.gh.pulls[second.pr].head_sha
    queue_id = next(c.id for c in world.gh.comments_by_issue[second.issue] if '"kind":"queue"' in c.body)
    with world.gh.stepping():
        world.gh.set_status(
            head, SLOT_CONTEXT, "pending", lifecycle.compact({"v": 1, "pr": second.pr, "record": queue_id}), ""
        )
        world.gh.after_write.clear()
        world.gh.set_draft(second.pr, False)
    world.step()
    assert in_ci(world) == {first.pr}
    assert world.gh.pulls[second.pr].draft and lane(world, second) == "Merging"


# Q2. Never waits on a Lead ----------------------------------------------------------------------------------------


@pytest.mark.spec("CI-LANE-5", "QUEUE-ORDER-3")
def test_q2_failed_and_paused_first_pr_never_blocks_the_second(world: World) -> None:
    first, second = queued(world)
    world.step()
    world.gh.finish(first.pr, "failure")
    world.step()  # the first Lead stays offline in rework
    assert lane(world, first) == "Working" and in_ci(world) == {second.pr}
    world.gh.finish(second.pr)
    world.step()
    assert lane(world, second) == "Done" and lane(world, first) == "Working"
    assert not world.gh.in_step  # one step at a time: each released before the next


# Q3. Progress -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("conclusion", "gate", "outcome"),
    [
        ("success", "success", "Done"),
        ("failure", None, "Working"),
        ("cancelled", None, "Working"),
        ("timed_out", None, "Working"),
        ("success", "missing", "Working"),
    ],
)
@pytest.mark.spec("CI-LANE-4", "CI-LANE-5", "QUEUE-SETTLE-2", "QUEUE-MERGE-1")
def test_q3_every_terminal_ci_conclusion_merges_or_releases_then_promotes_next(
    world: World, conclusion: str, gate: str | None, outcome: str
) -> None:
    first, second = queued(world)
    world.step()
    world.gh.finish(first.pr, conclusion, gate=None if gate == "missing" else gate)
    if gate == "missing":
        index = next(i for i, run in enumerate(world.gh.run_list) if run.pr == first.pr)
        world.gh.run_list[index] = dataclasses.replace(world.gh.run_list[index], gate=None)
    world.step()
    assert lane(world, first) == outcome and in_ci(world) == {second.pr}
    if outcome == "Working":
        assert last_release(world, first)["refusal"]["code"] == "ci-not-passed"
        assert QUEUE_LABEL not in world.gh.pulls[first.pr].labels and world.gh.pulls[first.pr].draft


@pytest.mark.spec("CI-LANE-5", "QUEUE-PREMERGE-1")
def test_q3_premerge_revision_refusal_releases_and_promotes_next(world: World) -> None:
    first, second = queued(world)
    world.step()
    world.gh.issues[first.issue].body += "changed while merging\n"
    world.gh.finish(first.pr)
    world.step()
    assert lane(world, first) == "Working" and last_release(world, first)["refusal"]["code"] == "revision-mismatch"
    head = world.gh.pulls[first.pr].head_sha
    assert world.gh.status_by_sha[head][PREMERGE_CONTEXT].state == "failure"
    assert in_ci(world) == {second.pr}


@pytest.mark.spec("CI-LANE-4", "CI-LANE-5", "QUEUE-PROMOTE-1")
def test_q3_promotion_conflict_releases_and_promotes_the_next_candidate(world: World) -> None:
    first, second = queued(world)
    world.gh.advance_main(**{f"src__f{first.issue}_py": "conflicting main edit\n"})
    world.step()
    assert lane(world, first) == "Working" and last_release(world, first)["refusal"]["code"] == "merge-conflict"
    assert in_ci(world) == {second.pr}


def _flow(world: World) -> None:
    first, second = queued(world)
    world.step()
    world.gh.finish(first.pr, "failure")
    world.step()
    world.gh.finish(second.pr)
    world.step()


def _state(world: World) -> dict[str, Any]:
    gh = world.gh
    return {
        "lanes": {n: (i.lane, i.state) for n, i in gh.issues.items()},
        "pulls": {n: (p.draft, p.state, sorted(p.labels)) for n, p in gh.pulls.items()},
        "kinds": {n: [r["kind"] for r in gh.records(n)] for n in gh.issues},
        "main": gh.branches[DEFAULT_BRANCH],
    }


def test_q3_q6_crash_after_every_step_write_recovers_on_the_next_event(world_factory: Callable[[], World]) -> None:
    reference = world_factory()
    _flow(reference)
    expected = _state(reference)
    crash = 0
    while True:
        world = world_factory()
        first, second = queued(world)
        crashed = False
        for finish in (None, (first.pr, "failure"), (second.pr, "success")):
            if finish is not None:
                world.gh.finish(*finish)
            world.gh.crash_after = crash if not crashed else None
            try:
                world.step()
            except (UnavailableError, PartialWriteError):
                crashed = True
                world.gh.crash_after = None
                world.step()  # the scheduled reconciliation or next event
            world.gh.crash_after = None
        if not crashed:
            break
        world.step()
        assert _state(world) == expected, f"crash after workflow write {crash}"
        crash += 1
    assert crash > 5


# Q4. Only proven work enters --------------------------------------------------------------------------------------


@pytest.mark.spec("CI-LANE-2", "QUEUE-SLOT-2")
def test_q4_hand_labelled_unproven_draft_loses_the_label_and_gets_no_run(world: World) -> None:
    lead = world.lead()
    lead.commit(src__u_py="u\n")
    lead.push()
    pr = world.gh.create_pull(lead.repo.current_branch or "", "t", f"Closes #{lead.issue}\n")
    world.gh.add_label(pr.number, QUEUE_LABEL)
    world.step()
    assert QUEUE_LABEL not in world.gh.pulls[pr.number].labels and not world.gh.active_runs()
    assert lane(world, lead) == "Working"


@pytest.mark.spec("CI-LANE-2", "QUEUE-SLOT-2")
@pytest.mark.spec("REC-STAMP-1")
def test_q4_forged_stamp_is_revoked_without_ci(world: World) -> None:
    lead = world.lead()
    lead.commit(src__v_py="v\n")
    lead.push()
    pr = world.gh.create_pull(lead.repo.current_branch or "", "t", f"Closes #{lead.issue}\n")
    world.gh.set_status(
        pr.head_sha, QUEUE_CONTEXT, "success", lifecycle.compact({"v": 1, "issue": lead.issue, "record": 1}), ""
    )
    world.gh.add_label(pr.number, QUEUE_LABEL)
    world.gh.issues[lead.issue].lane = "Merging"
    world.step()
    assert not world.gh.active_runs() and QUEUE_LABEL not in world.gh.pulls[pr.number].labels
    assert world.gh.status_by_sha[pr.head_sha][QUEUE_CONTEXT].state == "failure"


@pytest.mark.parametrize("phase", ["queued", "ci"])
@pytest.mark.spec("QUEUE-MERGE-2")
def test_q4_head_edit_after_queue_revokes_and_releases(world: World, phase: str) -> None:
    first, second = queued(world)
    if phase == "ci":
        world.step()
    first.commit(src__edit_py="unproven\n")
    first.push()
    world.step()
    assert lane(world, first) == "Working" and last_release(world, first)["refusal"]["code"] == "stamp-invalid"
    assert world.gh.pulls[first.pr].state == "open"
    assert first.pr not in in_ci(world) and in_ci(world) == {second.pr}


@pytest.mark.spec("REC-PROOF-3")
def test_q4_clean_main_merge_pushed_by_the_lead_keeps_authorization(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.advance_main(docs__a_md="moved\n")
    lead.repo.merge_main(world.gh.branches[DEFAULT_BRANCH])
    lead.push()
    world.step()
    assert in_ci(world) == {lead.pr} and lane(world, lead) == "Merging"
    head = world.gh.pulls[lead.pr].head_sha
    assert world.gh.status_by_sha[head][QUEUE_CONTEXT].state == "success"


# Q5. Fair order -----------------------------------------------------------------------------------------------------


@pytest.mark.spec("CI-LANE-3", "QUEUE-ORDER-2")
def test_q5_oldest_first_and_rework_keeps_age_but_leaves_the_line(world: World) -> None:
    first, second, third = queued(world, 3)
    world.step()
    world.gh.finish(first.pr, "failure")
    world.step()
    assert in_ci(world) == {second.pr}
    first.commit(src__fix_py="fixed\n")
    first.push()
    first.prove()
    assert first.run("queue")["ok"]
    world.gh.finish(second.pr)
    world.step()
    assert in_ci(world) == {first.pr}  # requeued with its original first-opened age, ahead of the third
    world.gh.finish(first.pr)
    world.step()
    assert in_ci(world) == {third.pr} and not world.gh.in_step


@pytest.mark.spec("CI-LANE-6", "QUEUE-FREEZE-2")
def test_q5_failure_fix_first_and_freeze_holds_ordinary_work(world: World) -> None:
    ordinary, fix = queued(world)
    world.gh.failures.add(fix.issue)
    world.gh.frozen = Freeze(fix.issue, "2026-11-09T00:00:00Z")
    outcome = world.step()
    assert in_ci(world) == {fix.pr}
    world.gh.finish(fix.pr)
    outcome = world.step()
    assert outcome["state"] == "frozen" and not in_ci(world) and lane(world, ordinary) == "Merging"
    world.gh.frozen = None
    world.step()
    assert in_ci(world) == {ordinary.pr}


def test_q5_existing_holder_finishes_during_a_freeze(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    world.gh.frozen = Freeze(999, "2026-11-09T00:00:00Z")
    world.gh.finish(lead.pr)
    world.step()
    assert lane(world, lead) == "Done"


# Q6. Robust to events -----------------------------------------------------------------------------------------------


@pytest.mark.spec("QUEUE-MERGE-1")
def test_q6_replayed_and_dropped_events_neither_duplicate_nor_strand(world: World) -> None:
    first, second = queued(world)
    # Dropped events: nothing ran when PRs were queued; one scheduled step catches up.
    world.step()
    world.gh.finish(first.pr)
    # Replays of the completion event.
    for _ in range(4):
        world.step()
    merges = [entry for entry in world.gh.log if entry[0] == "merge"]
    assert len(merges) == 1 and lane(world, first) == "Done" and in_ci(world) == {second.pr}
    assert [r["kind"] for r in world.gh.records(first.issue)].count("acceptance") == 1


@pytest.mark.parametrize("read", ["statuses", "runs", "comments", "open_pulls", "lanes"])
def test_q6_read_failures_never_free_or_grant_a_slot(world: World, read: str) -> None:
    first, second = queued(world)
    world.step()
    world.gh.finish(first.pr, "failure")
    world.gh.unavailable_reads.add(read)
    with pytest.raises(UnavailableError):
        world.step()
    assert second.pr not in in_ci(world)
    world.gh.unavailable_reads.clear()
    world.step()
    assert in_ci(world) == {second.pr}


# Queue special cases -------------------------------------------------------------------------------------------


def test_evidence_only_issue_completes_without_pr_stamp_or_ci(world: World) -> None:
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.run("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    world.step()
    assert not world.gh.pulls and not world.gh.run_list and lane(world, lead) == "Done"


@pytest.mark.parametrize("phase", ["queued", "ci"])
@pytest.mark.spec("CI-LANE-5", "QUEUE-RELEASE-1")
@pytest.mark.spec("LIFE-PAUSE-2")
def test_pause_while_queued_or_in_ci_releases_then_applies_the_pause(world: World, phase: str) -> None:
    first, second = queued(world)
    target = first if phase == "ci" else second
    world.step()
    assert target.run("pause", "human pause", ASSISTANT_LINK)["pending"] == "release-then-pause"
    assert lane(world, target) == "Merging"
    world.step()
    assert lane(world, target) == "Input needed"
    assert last_release(world, target)["refusal"]["code"] == "pause-requested"
    pull = world.gh.pulls[target.pr]
    assert pull.draft and QUEUE_LABEL not in pull.labels and target.pr not in in_ci(world)
    other = second if target is first else first
    assert in_ci(world) == {other.pr}
    status = target.run("status")
    assert status["consistent"] and status["allowed_commands"] == ["status", "answer", "resume", "report"]


@pytest.mark.spec("QUEUE-MERGE-1")
def test_pause_racing_a_merge_releases_when_recorded_before_merge(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    world.gh.finish(lead.pr)
    lead.run("pause", "late pause", ASSISTANT_LINK)
    world.step()
    assert lane(world, lead) == "Input needed" and world.gh.pulls[lead.pr].state == "open"


def test_pause_after_github_merged_finishes_verified_acceptance(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    world.gh.finish(lead.pr)
    merges = sum(1 for name, _ in world.gh.log if name != "merge")
    del merges
    world.gh.crash_after = 1  # premerge status lands, the merge lands, then the step dies
    with pytest.raises(UnavailableError):
        world.step()
    assert world.gh.pulls[lead.pr].state == "merged" and lane(world, lead) == "Merging"
    outcome = lead.run("pause", "too late", ASSISTANT_LINK)
    assert outcome["ok"]
    world.step()
    assert lane(world, lead) == "Done" and world.gh.issues[lead.issue].state == "closed"
    assert lead.run("status")["state"] == "Done"


def assert_finalized_without_head_branch(world: World, lead: Lead) -> None:
    pull = world.gh.pulls[lead.pr]
    assert pull.state == "merged" and pull.head_ref not in world.gh.branches
    assert lane(world, lead) == "Done" and world.gh.issues[lead.issue].state == "closed"
    (acceptance,) = [r for r in world.gh.records(lead.issue) if r["kind"] == "acceptance"]
    assert acceptance["subject"]["head"] == pull.head_sha
    assert acceptance["integration"].endswith(f"/commit/{pull.merge_commit}")
    assert QUEUE_LABEL not in pull.labels
    assert world.gh.status_by_sha[pull.head_sha][SLOT_CONTEXT].state == "success"
    status = lead.run("status")
    assert status["state"] == "Done" and status["consistent"]


@pytest.mark.spec("QUEUE-MERGE-2")
def test_head_branch_deleted_at_merge_finalizes_to_done(world: World) -> None:
    world.gh.delete_branch_on_merge = True
    (lead,) = queued(world, 1)
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    assert_finalized_without_head_branch(world, lead)


@pytest.mark.spec("QUEUE-MERGE-2")
def test_delivery_stuck_finalizing_with_its_branch_deleted_completes_on_the_next_step(world: World) -> None:
    world.gh.delete_branch_on_merge = True
    (lead,) = queued(world, 1)
    world.step()
    world.gh.finish(lead.pr)
    world.gh.crash_after = 1  # premerge status lands, the merge deletes the head branch, then the step dies
    with pytest.raises(UnavailableError):
        world.step()
    assert world.gh.pulls[lead.pr].state == "merged" and lane(world, lead) == "Merging"
    assert not [r for r in world.gh.records(lead.issue) if r["kind"] == "acceptance"]
    assert lead.run("status")["phase"] == "finalizing"
    world.step()
    assert_finalized_without_head_branch(world, lead)


@pytest.mark.spec("QUEUE-SETTLE-3")
def test_main_moved_after_green_ci_merges_main_and_reruns_ci_without_local_retest(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    tested = world.gh.pulls[lead.pr].head_sha
    world.gh.advance_main(docs__moved_md="main moved\n")
    world.gh.finish(lead.pr)
    world.step()
    head = world.gh.pulls[lead.pr].head_sha
    assert head != tested and in_ci(world) == {lead.pr} and lane(world, lead) == "Merging"
    assert world.gh.status_by_sha[head][QUEUE_CONTEXT].state == "success"
    proofs = [r for r in world.gh.records(lead.issue) if r["kind"] == "proof"]
    assert len(proofs) == 1  # no local re-test
    world.gh.finish(lead.pr)
    world.step()
    assert lane(world, lead) == "Done"


def test_main_moved_with_a_conflict_releases_to_running(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    world.gh.advance_main(**{f"src__f{lead.issue}_py": "conflict\n"})
    world.gh.finish(lead.pr)
    world.step()
    assert lane(world, lead) == "Working" and last_release(world, lead)["refusal"]["code"] == "merge-conflict"


def test_closed_unmerged_pr_is_released_and_unlabelled(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.pulls[lead.pr].state = "closed"
    world.step()
    assert lane(world, lead) == "Working" and QUEUE_LABEL not in world.gh.pulls[lead.pr].labels


def test_in_flight_unstamped_non_draft_pr_is_drafted_and_its_run_cancelled(world: World) -> None:
    """Adopting an in-flight PR from the old queue: no stamp means no CI; assigned work stays Working."""
    lead = world.lead()
    lead.commit(src__old_py="old\n")
    lead.push()
    pr = world.gh.create_pull(lead.repo.current_branch or "", "t", f"Closes #{lead.issue}\n")
    world.gh.add_label(pr.number, QUEUE_LABEL)
    world.gh.set_draft(pr.number, False)
    world.step()
    assert world.gh.pulls[pr.number].draft and not world.gh.active_runs()
    assert QUEUE_LABEL not in world.gh.pulls[pr.number].labels and lane(world, lead) == "Working"
    lead.prove()
    assert lead.run("queue")["refusal"]["code"] == "invalid-pr"
    assert lane(world, lead) == "Working"


def test_the_holders_run_is_the_exact_head_run_the_queue_step_started(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    runs = [run for run in world.gh.run_list if run.pr == lead.pr]
    assert [run.actor for run in runs] == [OWNER_LOGIN] and in_ci(world) == {lead.pr}
    assert runs[0].title == f"#{lead.issue} · PR {lead.pr} · {runs[0].head_sha}/{world.gh.branches[DEFAULT_BRANCH]}"


@pytest.mark.spec("QUEUE-SETTLE-1")
def test_a_run_from_before_the_reservation_is_not_the_holders_run(world: World) -> None:
    """With one account for every actor, only the run created at or after the slot reservation counts."""
    lead = world.lead()
    lead.commit(src__early_py="early\n")
    lead.push()
    world.gh.push(str(lead.issue), lead.repo.head)
    pr = world.gh.create_pull(str(lead.issue), "t", f"Closes #{lead.issue}\n")
    world.gh.set_draft(pr.number, False)  # a manual ready event: an unauthorized run on the same head
    world.step()
    early = [run for run in world.gh.run_list if run.pr == pr.number]
    assert len(early) == 1 and early[0].conclusion == "cancelled" and world.gh.pulls[pr.number].draft
    lead.prove()
    assert lead.run("queue")["ok"]
    world.gh.no_ci.add(pr.number)  # GitHub has not yet created the promoted head's run
    world.step()
    world.step()
    assert lane(world, lead) == "Merging" and not world.gh.pulls[pr.number].draft
    world.gh.no_ci.clear()
    with world.gh.stepping():  # the promotion's delayed ready_for_review run
        world.gh.start_run(world.gh.pulls[pr.number], OWNER_LOGIN)
    world.gh.finish(pr.number)
    world.step()
    assert lane(world, lead) == "Done"


def test_contract_amended_while_needs_input_after_release_requires_new_queue_entry(world: World) -> None:
    (lead,) = queued(world, 1)
    world.step()
    lead.run("pause", "contract gap", ASSISTANT_LINK, None, None, "boundary-expansion", "Widen the scope?")
    world.step()
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.notify()["ok"]
    response = lead.respond("Widen it.", "required")["evidence"][0]
    assert world.assistant("amend", lead.issue, contract_body("Amended."), old, response)["ok"]
    assert lead.run("resume", lifecycle.revision(contract_body("Amended.")), None)["ok"]
    assert lead.run("queue")["refusal"]["code"] == "proof-stale"


@pytest.mark.spec("QUEUE-SETTLE-1")
def test_a_delayed_ci_event_keeps_its_slot_and_is_adopted_without_a_timer(world: World) -> None:
    first, second = queued(world)
    world.gh.no_ci.add(first.pr)
    world.step()
    world.step()
    assert lane(world, first) == "Merging" and not world.gh.pulls[first.pr].draft
    world.gh.tick(24 * 60 * 60)
    world.step()
    assert lane(world, first) == lane(world, second) == "Merging"
    assert not in_ci(world) and world.gh.pulls[second.pr].draft
    world.gh.no_ci.clear()
    with world.gh.stepping():
        world.gh.start_run(world.gh.pulls[first.pr], OWNER_LOGIN)
    world.step()
    assert in_ci(world) == {first.pr}
    world.gh.finish(first.pr)
    world.step()
    assert lane(world, first) == "Done"
    assert in_ci(world) == {second.pr}


def test_a_missing_ci_event_does_not_prevent_pause_release_or_next_promotion(world: World) -> None:
    first, second = queued(world)
    world.gh.no_ci.add(first.pr)
    world.step()
    first.run("pause", "human pause", ASSISTANT_LINK)
    world.step()
    assert lane(world, first) == "Input needed"
    assert last_release(world, first)["refusal"]["code"] == "pause-requested"
    assert in_ci(world) == {second.pr}


def test_q6_release_interrupted_before_applying_the_pause_is_finished(world: World) -> None:
    first, second = queued(world)
    world.step()
    first.run("pause", "human pause", ASSISTANT_LINK)
    original = world.gh.set_lane

    def lose_needs_input(number: int, value: str) -> None:
        if value == "Input needed":
            raise UnavailableError("lane write lost")
        original(number, value)

    world.gh.set_lane = lose_needs_input  # type: ignore[method-assign]
    with pytest.raises(PartialWriteError):
        world.step()
    world.gh.set_lane = original  # type: ignore[method-assign]
    assert lane(world, first) == "Working"
    world.step()
    assert lane(world, first) == "Input needed" and first.run("status")["consistent"]
    assert in_ci(world) == {second.pr}


def test_q6_closed_pr_release_interrupted_after_its_checkpoint_is_finished(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.pulls[lead.pr].state = "closed"
    original = world.gh.set_lane

    def lose_running(number: int, value: str) -> None:
        if value == "Working":
            raise UnavailableError("lane write lost")
        original(number, value)

    world.gh.set_lane = lose_running  # type: ignore[method-assign]
    with pytest.raises(PartialWriteError):
        world.step()
    world.gh.set_lane = original  # type: ignore[method-assign]
    world.step()
    assert lane(world, lead) == "Working" and lead.run("status")["consistent"]


@pytest.mark.spec("QUEUE-SLOT-2")
def test_q4_a_step_during_the_leads_queue_writes_does_not_revoke_it(world: World) -> None:
    lead = world.lead()
    lead.commit(src__race_py="r\n")
    lead.push()
    lead.prove()
    original = world.gh.set_lane

    def step_first(number: int, value: str) -> None:
        if value == "Merging":
            world.step()  # the stamp's status event wakes the queue between the Lead's writes
        original(number, value)

    world.gh.set_lane = step_first  # type: ignore[method-assign]
    assert lead.run("queue")["ok"]
    world.gh.set_lane = original  # type: ignore[method-assign]
    world.step()
    assert in_ci(world) == {lead.pr} and lane(world, lead) == "Merging"


def test_q6_a_pr_queued_after_the_steps_pull_read_is_not_released(world: World) -> None:
    """A concurrent CLI's `queue` lands between this step's PR read and its lane read: the open PR waits."""
    lead = world.lead()
    lead.commit(src__concurrent_py="c\n")
    lead.push()
    lead.prove()
    original = world.gh.lane_issues

    def queue_between_reads(value: str) -> list[int]:
        if not world.gh.pulls:
            assert lead.run("queue")["ok"]
        return original(value)

    world.gh.lane_issues = queue_between_reads  # type: ignore[method-assign]
    world.step()
    world.gh.lane_issues = original  # type: ignore[method-assign]
    assert lane(world, lead) == "Merging" and not [r for r in world.gh.records(lead.issue) if r["kind"] == "release"]
    world.step()
    assert in_ci(world) == {lead.pr}

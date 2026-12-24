"""Public delivery records and private local state: assignment identities, private routes and human input, private
usage detail and the publication check every lifecycle publisher applies (docs/product-specs/factory/public-records.md,
docs/technical-specs/factory/private-state.md)."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import stat
import subprocess
import threading
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from delivery import lifecycle, private_state, publication, queue_step, usage, usage_cli
from delivery.github import Lease, UnavailableError
from delivery.private_state import PrivateState, PrivateStateError
from delivery_fakes import REPO_URL, lead_checkout
from delivery_world import (
    APPROVAL,
    ASSISTANT_LINK,
    CRITERIA,
    LEARNING,
    LOCAL,
    NOTIFICATION,
    RESULTS,
    SESSION,
    SUBJECT,
    Lead,
    World,
    contract_body,
)

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]

ASSIGNMENT = re.compile(r"asg_[0-9a-f]{32}")
REFERENCE = re.compile(r"private:[0-9a-f]{32}")
HOME_PATH = f"{LOCAL.home}/notes/plan.md"


def refusal(outcome: dict[str, Any]) -> str | None:
    return (outcome.get("refusal") or {}).get("code")


def comments(world: World, issue: int) -> str:
    return "\n".join(comment.body for comment in world.gh.comments(issue))


def kinds(world: World, issue: int) -> list[str]:
    return [record["kind"] for record in world.gh.records(issue)]


def public(value: dict[str, Any]) -> list[dict[str, str]]:
    """The publication check's findings on a result outside its private section."""
    return publication.result_findings(value, LOCAL)


def store(world: World) -> PrivateState:
    assert world.private is not None
    return world.private


def paused(world: World, lead: Lead | None = None, reason: str = "Scope question") -> Lead:
    lead = lead or world.lead()
    value = lead.run("pause", reason, None, None, None, "boundary-expansion")
    assert value["ok"], value
    return lead


def done(world: World) -> Lead:
    lead = world.lead()
    assert lead.deliver()["ok"]
    assert lead.cli("watch")["state"] == lifecycle.DONE
    return lead


def rewrite(world: World, issue: int, kind: str, change: Any) -> None:
    """Edit the latest record of `kind` on the fake GitHub, as a test fixture of earlier or foreign records."""
    comments = world.gh.comments_by_issue[issue]
    for index in range(len(comments) - 1, -1, -1):
        record = lifecycle.parse_record(comments[index], issue, world.gh.settings.trusted_authors)
        if record is not None and record.kind == kind:
            data = change(json.loads(json.dumps(record.data)))
            comments[index] = replace(comments[index], body=lifecycle.format_record(data))
            return
    raise AssertionError(f"no {kind} record")


# Assignment identity -------------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-ASSIGN-1", "PSTATE-ID-1")
def test_start_names_the_owner_by_a_random_assignment_id(world: World) -> None:
    lead = world.lead()
    (start,) = [record for record in world.gh.records(lead.issue) if record["kind"] == "acknowledgement"]
    owner = start["owner"]
    assert ASSIGNMENT.fullmatch(owner) and start["acknowledgement"]["binding"] == {
        "branch": lead.repo.current_branch,
        "assignment": owner,
    }
    text = json.dumps(start)
    assert lead.repo.top not in text and lead.repo.gitdir not in text and LOCAL.hostname not in text
    assert "issue" not in owner and str(os.getpid()) not in owner and not publication.findings(start, LOCAL)
    # The private assignment names this exact worktree; nothing about it is derived from the worktree.
    assert store(world).assignments(lead.issue, lead.repo.gitdir, lead.repo.current_branch or "") == [owner]


@pytest.mark.spec("PRIV-ASSIGN-1")
def test_the_same_worktree_name_on_two_workstations_yields_unrelated_assignments(world_factory: Any) -> None:
    owners = []
    for _ in range(2):
        other: World = world_factory()
        lead = other.lead()
        owners.append(str(lifecycle.observe(other.gh, lead.issue).owner))
        assert lead.repo.top not in comments(other, lead.issue)
    assert owners[0] != owners[1] and all(ASSIGNMENT.fullmatch(owner) for owner in owners)
    assert not set(owners[0][4:]) & {"/"} and "issue" not in "".join(owners)


@pytest.mark.spec("PSTATE-ID-1")
def test_identifiers_are_fresh_for_the_same_inputs(tmp_path: Path) -> None:
    state = PrivateState(tmp_path / "private", inside=lambda _path: False)
    route = "agent-host-session://assistant"
    references = {state.reference(41, "assistant", route) for _ in range(2)}
    assignments = {state.assignment(41, f"{REPO_URL}/issues/41#issuecomment-{n}", "/g", "b") for n in (1, 2)}
    leases = {private_state.new_lease() for _ in range(2)}
    assert len(references) == len(assignments) == len(leases) == 2
    assert all(REFERENCE.fullmatch(ref) for ref in references) and all(ASSIGNMENT.fullmatch(a) for a in assignments)
    assert all(re.fullmatch(r"lease_[0-9a-f]{32}", lease) for lease in leases)


@pytest.mark.spec("PRIV-ASSIGN-2", "PRIV-PUB-6")
def test_a_worktree_of_another_clone_with_the_same_branch_is_refused(world: World, tmp_path: Path) -> None:
    lead = world.lead()
    elsewhere = lifecycle.Context(**{**lead.ctx.__dict__, "private": PrivateState(tmp_path / "other")})
    value = lifecycle.execute(elsewhere, "proof", lambda: lifecycle.proof(elsewhere, RESULTS))
    owner = lifecycle.observe(world.gh, lead.issue).owner
    assert refusal(value) == "wrong-context" and value["expected_assignment"] == owner
    assert f"#{lead.issue}" in value["refusal"]["reason"] and public(value) == []
    assert lead.repo.top not in json.dumps(value) and "proof" not in kinds(world, lead.issue)


@pytest.mark.spec("PRIV-ASSIGN-2", "PSTATE-STORE-3")
def test_another_worktree_of_the_same_clone_is_refused(world: World) -> None:
    lead = world.lead()
    other = lead_checkout(world.objects, lead.issue, lead.repo.head, "agents/other", bind=True)
    other.trees = [*lead.repo.trees, replace(lead.repo.trees[-1], path=other.top, branch="agents/other")]
    second = world.context(other, lead.issue, "lead")
    assert refusal(lifecycle.execute(second, "queue", lambda: lifecycle.queue(second))) == "wrong-context"
    # The recorded branch name in a worktree whose Git directory differs is still another worktree.
    same_name = replace(lead.repo, gitdir=lead.repo.gitdir + "-copy", top=lead.repo.top + "-copy")
    same_name.trees = [*lead.repo.trees, replace(lead.repo.trees[-1], path=same_name.top)]
    ctx = world.context(same_name, lead.issue, "lead")
    assert refusal(lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, RESULTS))) == "wrong-context"


@pytest.mark.spec("PRIV-ASSIGN-2", "PSTATE-STORE-7", "PRIV-LOCAL-6")
def test_fresh_clone_can_inspect_but_not_watch(world: World, tmp_path: Path) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.private = PrivateState(tmp_path / "fresh")
    mark = len(world.gh.log)
    stopped = lead.cli("watch")
    assert refusal(stopped) == "wrong-context" and "queue_step" not in stopped
    refused = lead.cli("queue")
    assert refusal(refused) == "wrong-context" and "queue_step" not in refused
    status = lead.cli("status")
    assert status["state"] == "Merging" and status["allowed_commands"] == ["status"]
    assert "worktree ownership" in status["unavailable_aids"]
    assert not world.private.directory.exists() and not world.gh.log[mark:]


@pytest.mark.spec("QUEUE-WATCH-3", "PRIV-COMPAT-2", "PSTATE-STORE-7")
def test_legacy_watch_requires_exact_context_and_confirmed_absence(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = world.lead()
    top, branch = lead.repo.top, lead.repo.current_branch
    rewrite(
        world,
        lead.issue,
        "acknowledgement",
        lambda d: {
            **d,
            "owner": f"{top}#{branch}",
            "acknowledgement": {**d["acknowledgement"], "binding": {"branch": branch, "worktree": top}},
        },
    )
    assert lead.deliver()["ok"]
    other = world.lead()
    world.private = PrivateState(tmp_path / "legacy", inside=lambda _: False)
    mark = len(world.gh.log)
    with monkeypatch.context() as patch:
        patch.setattr(lead.repo, "trees", other.repo.trees)
        patch.setattr(lead.repo, "top", other.repo.top)
        assert refusal(lead.cli("watch")) == "wrong-context"
    with monkeypatch.context() as patch:
        original = type(tmp_path).lstat

        def inaccessible(path: Path) -> os.stat_result:
            if path == tmp_path / "legacy":
                raise PermissionError("cannot inspect store")
            return original(path)

        patch.setattr(type(tmp_path), "lstat", inaccessible)
        assert refusal(lead.cli("watch")) == "private-state-unavailable"
    assert not world.gh.log[mark:] and not world.private.directory.exists()
    ctx = lead.ctx
    ctx.queue_lock = None
    monkeypatch.setattr(queue_step, "github_lease", lambda *_args, **_kw: world.locked())
    result = queue_step.run_command(ctx, "watch", lambda: queue_step.watch(ctx, sleep=world.sleep, clock=world.clock))
    assert result["state"] == "Done" and world.private_files()["leases.json"]["leases"]


@pytest.mark.spec("PSTATE-STORE-3")
def test_a_branch_switched_in_the_recorded_worktree_is_refused(world: World) -> None:
    lead = world.lead()
    world.objects.config["branch.agents/switched.splice-issue"] = [str(lead.issue)]
    lead.repo.current_branch = "agents/switched"
    assert refusal(lead.run("proof", RESULTS)) == "wrong-context"


@pytest.mark.spec("PRIV-ASSIGN-3")
def test_a_start_whose_lane_readback_was_lost_finishes_under_the_same_assignment(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    original = world.gh.set_lane

    def lost(number: int, lane: str) -> None:
        original(number, lane)
        monkeypatch.setattr(world.gh, "set_lane", original)
        raise UnavailableError("lane readback lost")

    monkeypatch.setattr(world.gh, "set_lane", lost)
    first = lead.run("start")
    assert refusal(first) == "state-unavailable"
    owner = lifecycle.observe(world.gh, issue).owner
    again = lead.run("start")
    assert again["ok"] and again["state"] == "Working"
    assert kinds(world, issue).count("acknowledgement") == 1 and lifecycle.observe(world.gh, issue).owner == owner


@pytest.mark.spec("PRIV-ASSIGN-3", "PSTATE-STORE-2")
def test_a_start_whose_checkpoint_failed_writes_it_with_the_private_assignment(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    issue = world.issue()
    world.approve(issue)
    lead = world.dispatch(issue)
    original = world.gh.comment

    def failing(number: int, body: str) -> Any:
        monkeypatch.setattr(world.gh, "comment", original)
        raise UnavailableError("comment write failed")

    monkeypatch.setattr(world.gh, "comment", failing)
    assert refusal(lead.run("start")) == "state-unavailable"
    assert "acknowledgement" not in kinds(world, issue)
    (written,) = store(world).assignments(issue, lead.repo.gitdir, lead.repo.current_branch or "")
    assert lead.run("start")["ok"]
    assert lifecycle.observe(world.gh, issue).owner == written


@pytest.mark.spec("PRIV-ASSIGN-4")
def test_a_lead_whose_private_state_was_deleted_is_not_adopted(world: World) -> None:
    lead = world.lead()
    shutil.rmtree(store(world).directory)
    value = lead.run("proof", RESULTS)
    assert refusal(value) == "wrong-context" and "shelves it and dispatches it again" in value["refusal"]["reason"]
    assert "proof" not in kinds(world, lead.issue)


@pytest.mark.spec("PRIV-ASSIGN-5")
def test_reassignment_draws_a_new_identity_and_the_earlier_lead_stays_inert(world: World) -> None:
    earlier = paused(world)
    first = lifecycle.observe(world.gh, earlier.issue).owner
    assert world.assistant("shelve", earlier.issue, "Reassign it")["ok"]
    world.approve(earlier.issue)
    later = world.dispatch(earlier.issue, branch="agents/second")
    assert later.run("start")["ok"]
    second = lifecycle.observe(world.gh, earlier.issue).owner
    assert second != first and ASSIGNMENT.fullmatch(str(second))
    assert refusal(earlier.run("proof", RESULTS)) == "wrong-context"
    assert lifecycle.observe(world.gh, earlier.issue).owner == second


# The queue lease ------------------------------------------------------------------------------------------------------


class LeaseRef:
    """refs/splice/queue-lease with compare-and-swap, shared by two workstations."""

    def __init__(self) -> None:
        self.current: Lease | None = None
        self.holders: list[str] = []
        self.guard = threading.Lock()
        self.commits = 0

    def lease(self) -> Lease | None:
        return self.current

    def swap_lease(self, before: str | None, holder: str | None, expires: float = 0) -> str | None:
        with self.guard:
            if (self.current.sha if self.current else None) != before:
                return None
            if holder is None:
                self.current = None
                return before
            self.commits += 1
            self.holders.append(holder)
            self.current = Lease(f"{self.commits:040x}", holder, expires)
            return self.current.sha


@pytest.mark.spec("PRIV-ASSIGN-6", "QUEUE-STEP-1")
def test_each_queue_step_holds_the_lease_under_its_own_private_lease_id(
    world_factory: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One account on two workstations: each step names only its own fresh lease ID, recorded privately."""
    ref, seen = LeaseRef(), []
    real = queue_step.github_lease

    def lease(gh: Any, holder: str, **kwargs: Any) -> Any:
        seen.append(holder)
        return real(ref, holder, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(queue_step, "github_lease", lease)
    for _ in range(2):
        other: World = world_factory()
        ctx = other.context(other.assistant_repo, 1, "assistant")
        ctx.queue_lock = None
        for _step in range(2):
            assert queue_step.local_step(ctx)["ok"]
        assert all(store(other).owns_lease(holder) for holder in seen[-2:])
    assert len(set(seen)) == 4 and all(re.fullmatch(r"lease_[0-9a-f]{32}", holder) for holder in seen)
    assert ref.holders == seen and ref.current is None
    assert not {LOCAL.hostname, LOCAL.user, str(os.getpid())} & {part for h in seen for part in re.split(r"[@:]", h)}


@pytest.mark.spec("QUEUE-WATCH-4", "PRIV-ASSIGN-6", "PSTATE-STORE-2", "QUEUE-WATCH-3")
def test_watch_verifies_each_lease_without_optional_aids(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = world.lead(), world.lead()
    assert first.deliver()["ok"] and second.deliver()["ok"]
    assert world.step()["ok"]
    private = store(world)
    (private.directory / "references.json").unlink()
    assert not (private.directory / "usage.json").exists()
    attempts: list[str] = []
    identities: list[str] = []
    read = private._read
    marks: list[int] = []

    def readback(name: str, *, required: bool = False) -> dict[str, Any]:
        data = read(name, required=required)
        if required and name == "leases.json":
            identities.append(data["leases"][-1])
            if len(identities) == 2:
                marks.append(len(world.gh.log))
                return {}
        return data

    def lock(_gh: Any, lease: str, **_kw: Any) -> Any:
        attempts.append(lease)
        assert attempts == identities
        return world.locked()

    monkeypatch.setattr(private, "_read", readback)
    monkeypatch.setattr(queue_step, "github_lease", lock)
    ctx = second.ctx
    ctx.queue_lock = None
    result = queue_step.run_command(ctx, "watch", lambda: queue_step.watch(ctx, sleep=world.sleep, clock=world.clock))
    assert refusal(result) == "private-state-unavailable" and result["queue_steps"] == 2
    assert len(set(identities)) == 2 and attempts == identities[:1]
    assert not world.gh.log[marks[0] :]
    assert all(world.gh.issues[lead.issue].lane == "Merging" for lead in (first, second))


@pytest.mark.spec("PRIV-ASSIGN-6", "QUEUE-LEASE-2")
def test_a_step_never_renews_or_releases_another_workstations_lease(tmp_path: Path) -> None:
    ref, clock = LeaseRef(), [1000.0]
    mine, theirs = (
        PrivateState(tmp_path / "a", inside=lambda _p: False),
        PrivateState(tmp_path / "b", inside=lambda _p: False),
    )
    first, second = private_state.new_lease(), private_state.new_lease()
    mine.remember_lease(first)
    theirs.remember_lease(second)

    def tick(seconds: float) -> None:
        clock[0] += seconds

    with queue_step.github_lease(ref, first, now=lambda: clock[0], sleep=tick, owns=mine.owns_lease):  # type: ignore[arg-type]
        with pytest.raises(UnavailableError) as raised:
            with queue_step.github_lease(ref, second, now=lambda: clock[0], sleep=tick, owns=theirs.owns_lease):  # type: ignore[arg-type]
                pytest.fail("a live lease of another workstation is never taken")
        assert f"held by {first} (not taken by this clone)" in str(raised.value)
        assert ref.current is not None and ref.current.holder == first
    assert ref.current is None and second not in ref.holders


class Expired:
    """A lease ref whose final observation is fixed: an expired lease, or none, that no swap ever takes."""

    def __init__(self, current: Lease | None) -> None:
        self.current = current

    def lease(self) -> Lease | None:
        return self.current

    def swap_lease(self, before: str | None, holder: str | None, expires: float = 0) -> str | None:
        return None


@pytest.mark.spec("PRIV-ASSIGN-7")
@pytest.mark.parametrize("observed", ["own-expired", "none"])
def test_lease_timeouts_report_lease_ids_without_workstation_details(tmp_path: Path, observed: str) -> None:
    state = PrivateState(tmp_path / "private", inside=lambda _p: False)
    old = private_state.new_lease()
    state.remember_lease(old)
    ref = Expired(Lease("a" * 40, old, 5) if observed == "own-expired" else None)
    clock = [1000.0]

    def tick(seconds: float) -> None:
        clock[0] += seconds

    with pytest.raises(UnavailableError) as raised:
        with queue_step.github_lease(
            ref, private_state.new_lease(), now=lambda: clock[0], sleep=tick, owns=state.owns_lease
        ):  # type: ignore[arg-type]
            pytest.fail("never acquired")
    reason = str(raised.value)
    assert (
        "acquisition is unconfirmed" in reason and "no live holder was observed" in reason and "held by" not in reason
    )
    if observed == "own-expired":
        assert f"last observed lease {old} (taken by this clone), observed expiry 5" in reason
    else:
        assert "no lease was observed" in reason and "taken by" not in reason
    assert not publication.findings({"reason": reason}, LOCAL)


# Private local state --------------------------------------------------------------------------------------------------


@pytest.mark.spec("PSTATE-STORE-1", "PRIV-SETUP-2")
def test_private_state_is_created_owner_only_and_refused_when_others_can_read_it(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue)["ok"]
    directory = store(world).directory
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in directory.iterdir())
    directory.chmod(0o755)
    before = len(world.gh.records(issue))
    value = world.assistant("dispatch", issue)
    assert refusal(value) == "private-state-unavailable" and len(world.gh.records(issue)) == before


@pytest.mark.spec("PSTATE-STORE-1", "PRIV-SETUP-2")
def test_a_store_location_git_would_track_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "work"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    inside = PrivateState(repo / "private")
    with pytest.raises(PrivateStateError, match="inside a working tree"):
        inside.reference(1, "assistant", "agent-host-session://x")
    assert not (repo / "private").exists()
    common = PrivateState.for_common_dir(str(repo / ".git"))
    assert REFERENCE.fullmatch(common.reference(1, "assistant", "agent-host-session://x"))
    assert common.directory == (repo / ".git" / "splice" / "private").resolve()


@pytest.mark.spec("PSTATE-STORE-2", "PRIV-ROUTE-1")
@pytest.mark.parametrize("failure", ["write", "readback"])
def test_no_reservation_is_written_without_its_private_route(
    world: World, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    issue = world.issue()
    world.approve(issue)
    if failure == "write":

        def fail(*_args: Any) -> None:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(os, "replace", fail)
    else:
        real = PrivateState._read
        monkeypatch.setattr(
            PrivateState, "_read", lambda self, name, **kw: {} if name == "references.json" else real(self, name, **kw)
        )
    value = world.assistant("dispatch", issue)
    assert refusal(value) == "private-state-unavailable" and "dispatch" not in kinds(world, issue)
    assert public(value) == []


@pytest.mark.spec("PSTATE-ID-2", "PRIV-ROUTE-6")
@pytest.mark.parametrize("foreign", ["issue", "kind"])
def test_a_reference_resolves_only_for_its_issue_and_kind(world: World, foreign: str) -> None:
    """An Assistant route reference of another issue, or this issue's Lead route cited as its Assistant, resolves to
    nothing and attests no notification; the decision rests on this issue's public records alone."""
    lead = paused(world)
    if foreign == "issue":
        stray = store(world).reference(lead.issue - 1, "assistant", ASSISTANT_LINK)
    else:
        stray = str(lifecycle.observe(world.gh, lead.issue).lead_chat)
    assert store(world).route(stray, lead.issue, "assistant") is None
    comments_ = world.gh.comments_by_issue[lead.issue]
    for index, comment in enumerate(comments_):
        record = lifecycle.parse_record(comment, lead.issue, world.gh.settings.trusted_authors)
        if record is not None and record.kind == "dispatch" and record.data["dispatch"]["phase"] == "reservation":
            data = {**record.data, "dispatch": {**record.data["dispatch"], "assistant": stray}}
            comments_[index] = replace(comment, body=lifecycle.format_record(data))
    reported = lead.notify()
    assert refusal(reported) == "invalid-report" and "report" not in kinds(world, lead.issue)
    assert lifecycle.observe(world.gh, lead.issue).issue.lane == "Input needed"


@pytest.mark.spec("PRIV-ROUTE-6", "PSTATE-ID-2")
def test_a_resume_rests_on_public_records_when_an_earlier_answer_reference_is_lost(world: World) -> None:
    """An answer an earlier release recorded by a private reference that no longer resolves (or was reduced away):
    resume is judged from the public answer and amendment records alone, inferring nothing from the reference."""
    lead = paused(world)
    assert lead.notify()["ok"] and lead.respond()["ok"]
    lost = "private:" + "a" * 32

    def earlier(data: dict[str, Any]) -> dict[str, Any]:
        answer = {key: value for key, value in data["answer"].items() if key != "summary"}
        return {**data, "answer": {**answer, "source": lost}}

    rewrite(world, lead.issue, "answer", earlier)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    resumed = lead.run("resume", revision, {"summary": "Anything else.", "amendment": "none"})
    assert resumed["ok"] and resumed["state"] == "Working"
    resume = world.gh.records(lead.issue)[-1]["answer"]
    assert resume["source"] == "session" and resume["summary"].startswith("Resumes on the human answer recorded at")


# Private routes and human input ---------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-ROUTE-1", "LIFE-DISPATCH-1", "LIFE-DISPATCH-4", "REC-FORMAT-4")
def test_chat_routes_stay_in_private_local_state(world: World) -> None:
    lead = world.lead()
    reservation, chat = [r["dispatch"] for r in world.gh.records(lead.issue) if r["kind"] == "dispatch"]
    assert REFERENCE.fullmatch(reservation["assistant"]) and reservation["token"].startswith("sha256:")
    assert REFERENCE.fullmatch(chat["lead"]) and chat["lead"] != reservation["assistant"]
    assert store(world).route(chat["lead"], lead.issue, "lead") == lead.owner
    text = comments(world, lead.issue)
    assert ASSISTANT_LINK not in text and lead.owner not in text and "agent-host-session" not in text


@pytest.mark.spec("PRIV-ROUTE-2", "CONTRACT-REVIEW-2", "GATE-DELEG-1")
def test_human_decisions_publish_their_decision_summary_and_keep_no_reply(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    reply = "Yes, ship it as written!"
    summary = "The human approved the validated revision for delivery."
    # The human's words or chat link are never a source; a session decision needs its summary.
    for source in ("agent-host-session://human/approve-reply", reply):
        outcome = world.assistant("approve", issue, revision, source, "human", None, None, summary)
        assert refusal(outcome) == "approval-missing"
    assert refusal(lifecycle.execute(*approve_without_summary(world, issue, revision))) == "approval-missing"
    assert world.assistant("approve", issue, revision, "session", "human", None, None, summary)["ok"]
    assert world.assistant("dispatch", issue)["ok"]
    approval, go = [r for r in world.gh.records(issue) if r["kind"] in {"approval", "dispatch"}]
    assert approval["approval"] == {
        "revision": revision,
        "decision": "approved",
        "authority": "human",
        "source": "session",
        "summary": summary,
        "delegation": None,
    }
    assert "agent-host-session" not in comments(world, issue) and reply not in comments(world, issue)
    assert reply not in json.dumps(world.private_files()) and "human-reply" not in json.dumps(world.private_files())
    # A delegated approval states the delegation's scope, never the message's words or link (GATE-DELEG-1).
    delegated = world.issue()
    scope = "technical choices inside contracts under #40"
    revision = lifecycle.revision(world.gh.issues[delegated].body)
    assert world.assistant("approve", delegated, revision, APPROVAL, "delegated-assistant", scope)["ok"]
    record = world.gh.records(delegated)[-1]["approval"]
    assert (record["authority"], record["delegation"]) == ("delegated-assistant", scope)
    grant = "agent-host-session://human/delegation"
    other = world.issue()
    revision = lifecycle.revision(world.gh.issues[other].body)
    refused = world.assistant("approve", other, revision, APPROVAL, "delegated-assistant", grant)
    assert refusal(refused) == "unsafe-content" and "agent-host-session" not in comments(world, other)


def approve_without_summary(world: World, issue: int, revision: str) -> tuple[Any, ...]:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return ctx, "approve", lambda: lifecycle.approve(ctx, revision, "session", "human", None)


@pytest.mark.spec("PRIV-ROUTE-2", "CONTRACT-REVIEW-3", "CONTRACT-REVIEW-4")
def test_a_hold_or_a_shelving_is_recorded_by_its_decision_summary(world: World) -> None:
    lead = paused(world)
    hold = "The human held this proposal for later; it stays unapproved."
    assert world.assistant("shelve", lead.issue, hold)["ok"]
    assert world.gh.records(lead.issue)[-1]["shelve"]["source"] == hold
    assert world.gh.issues[lead.issue].lane == lifecycle.DRAFT
    other = paused(world)
    link = "agent-host-session://human/hold-this-for-later"
    assert refusal(world.assistant("shelve", other.issue, link)) == "unsafe-content"
    assert "agent-host-session" not in comments(world, other.issue)


@pytest.mark.spec("PRIV-ROUTE-3", "CLI-INPUT-1", "LIFE-PAUSE-1", "REC-FORMAT-5", "PRIV-LOCAL-1")
def test_a_pause_publishes_its_case_and_reason_and_keeps_no_question(world: World) -> None:
    lead = paused(world, reason="Needs the human to decide whether to expand the scope")
    pause = world.gh.records(lead.issue)[-1]
    assert pause["intervention"] == {"case": "boundary-expansion", "notification_required": True}
    assert pause["reason"] == "Needs the human to decide whether to expand the scope"
    assert "question" not in json.dumps(world.private_files())
    unsafe = lead.run("pause", f"Blocked by {HOME_PATH}", None, None, None, "boundary-expansion")
    assert refusal(unsafe) == "unsafe-content" and {"field": "reason", "category": "local-path"} in unsafe["findings"]


@pytest.mark.spec("PRIV-ROUTE-4", "LEAD-EDGE-8", "CONTRACT-APPROVE-7", "LIFE-PAUSE-8", "CLI-INPUT-3", "REC-INPUT-2")
def test_an_answer_publishes_its_effect_and_the_amendment_cites_the_answer_record(world: World) -> None:
    lead = paused(world)
    previous = lifecycle.revision(world.gh.issues[lead.issue].body)
    new_body = contract_body(criteria=CRITERIA.replace("Fixtures pass", "Fixtures pass twice"))
    decided = "The human expanded the scope to the excluded service."
    revision = lead.amended(new_body, decided)
    response = lifecycle.observe(world.gh, lead.issue).response(lifecycle.observe(world.gh, lead.issue).pause)  # type: ignore[arg-type]
    assert response is not None and (response.source, response.target) == ("Input needed", "Input needed")
    answer = response.data["answer"]
    assert answer == {
        "revision": previous,
        "source": "session",
        "summary": decided,
        "event": answer["event"],
        "amendment": "required",
    }
    assert lead.owner not in comments(world, lead.issue)
    assert decided not in json.dumps(world.private_files())
    amendment = world.gh.records(lead.issue)[-1]
    assert amendment["kind"] == "amendment" and amendment["approval"]["new"] == response.url
    assert amendment["previous_contract"] == previous and amendment["affected"] == ["AC-1"]
    assert lead.run("resume", revision)["ok"]


@pytest.mark.spec("PRIV-ROUTE-4", "LIFE-PAUSE-5", "REC-INPUT-3", "REC-FORMAT-6", "LEAD-EDGE-9")
def test_a_clarifying_answer_and_its_resume_carry_no_quote(world: World) -> None:
    lead = paused(world)
    assert lead.notify()["ok"]
    clarified = "The human clarified that the scope stays as written."
    assert lead.respond(clarified, "none")["ok"]
    response = world.gh.records(lead.issue)[-1]
    assert response["answer"]["amendment"] == "none" and response["answer"]["summary"] == clarified
    # An answer stating no summary, or quoting the human, is refused.
    assert refusal(lead.run("answer", {"quote": "keep it", "amendment": "none"})) == "answer-missing"
    resumed = lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body))
    assert resumed["ok"]
    resume = world.gh.records(lead.issue)[-1]
    observed = lifecycle.observe(world.gh, lead.issue)
    assert resume["answer"]["response"] == observed.records[-2].url
    assert (resume["answer"]["source"], resume["answer"]["summary"]) == ("session", clarified)
    assert "quote" not in resume["answer"]


@pytest.mark.spec("PRIV-ROUTE-5")
def test_a_form_answer_from_the_named_human_is_no_sign_off(world: World) -> None:
    lead = world.lead(contract_body(criteria=CRITERIA + "\n| AC-2 | The sample is approved | human: @alice | review |"))
    unit = {"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": [f"{REPO_URL}/actions/runs/1"]}
    signed = {"id": "AC-2", "verdict": "pass", "subject": "The sample is approved", "evidence": ["session"]}
    refused = lead.run("proof", {"criteria": [unit, signed]})
    assert refusal(refused) == "invalid-plan" and "comment by @alice" in refused["refusal"]["reason"]
    # Asked in the Lead's own form, Alice's answer records nothing without her own issue comment.
    assert lead.run("pause", "Human review of AC-2 by @alice", None, None, "AC-2")["ok"]
    assert lead.notify()["ok"]
    assert refusal(lead.respond("Alice approved the sample in my chat.", "none")) == "answer-missing"
    assert "answer" not in kinds(world, lead.issue)


@pytest.mark.spec("PRIV-ROUTE-6")
def test_an_approval_given_only_in_chat_authorizes_nothing(world: World) -> None:
    issue = world.issue(lane="Approved")
    value = world.assistant("dispatch", issue)
    assert refusal(value) == "approval-missing" and "dispatch" not in kinds(world, issue)


@pytest.mark.spec("PRIV-ROUTE-7", "REC-INPUT-1", "LIFE-PAUSE-4", "CLI-INPUT-2")
def test_a_pause_report_attests_the_sent_notification_by_the_assistant_route(world: World) -> None:
    lead = paused(world)
    reported = lead.notify()
    assert reported["ok"] and "pause-unreported" not in reported["flags"]
    report = world.gh.records(lead.issue)[-1]["report"]
    assert report["notification"] == {"sent": True} and REFERENCE.fullmatch(report["assistant"])
    assert world.resolved(report["assistant"], lead.issue, "assistant") == ASSISTANT_LINK
    assert NOTIFICATION not in comments(world, lead.issue) and NOTIFICATION not in json.dumps(world.private_files())
    assert set(report["content"]) == {"issue", "lead_chat", "summary"} and public(reported) == []
    # Without the issue's Assistant route in this clone, no notification is attested.
    other = paused(world)
    references = json.loads(store(world).directory.joinpath("references.json").read_text())
    store(world).directory.joinpath("references.json").write_text(
        json.dumps({key: value for key, value in references.items() if value["issue"] != other.issue})
    )
    assert refusal(other.notify()) == "invalid-report"


@pytest.mark.spec("PRIV-ROUTE-8", "LIFE-CLOSE-5", "PRIV-PUB-8", "PRIV-LOCAL-3")
def test_the_archive_targets_exactly_the_recorded_route_or_none(world: World) -> None:
    lead = done(world)
    assert lead.close()["ok"]
    status = world.assistant("status", lead.issue)
    reference = status["final_action"]["archive_chat"]
    assert status["private"]["references"] == {reference: lead.owner} and public(status) == []
    store(world).directory.joinpath("references.json").unlink()
    lost = world.assistant("status", lead.issue)
    title = world.gh.issues[lead.issue].title
    assert lost["final_action"] == {
        "archive_by_human": {
            "issue": lifecycle.observe(world.gh, lead.issue).issue.url,
            "chat_name": f"Done #{lead.issue} {title}",
            "reason": "The Lead chat route is not in this clone's private local state; ask the human to archive it",
        }
    }
    assert "private" not in lost


@pytest.mark.spec("PRIV-ROUTE-8")
def test_a_superseded_leads_route_is_never_archived(world: World) -> None:
    earlier = paused(world)
    assert world.assistant("shelve", earlier.issue, "Reassign it")["ok"]
    world.approve(earlier.issue)
    later = world.dispatch(earlier.issue, branch="agents/second", owner="agent-host-session://lead/second")
    assert later.run("start")["ok"] and later.deliver()["ok"] and later.cli("watch")["state"] == lifecycle.DONE
    assert later.close()["ok"]
    current = lifecycle.observe(world.gh, earlier.issue).lead_chat
    references = json.loads(store(world).directory.joinpath("references.json").read_text())
    del references[str(current)]
    store(world).directory.joinpath("references.json").write_text(json.dumps(references))
    status = world.assistant("status", earlier.issue)
    assert "archive_chat" not in status["final_action"] and earlier.owner not in json.dumps(status)


# The publication check ------------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-PUB-1", "PUBCHECK-2")
def test_a_nested_proof_field_failing_the_check_names_only_its_path(world: World) -> None:
    lead = world.lead(contract_body(criteria=CRITERIA + "\n| AC-2 | Docs | hard: unit tests | run link |"))
    results = {
        "criteria": [
            {"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": [f"{REPO_URL}/actions/runs/1"]},
            {"id": "AC-2", "verdict": "pass", "subject": "Docs", "evidence": [HOME_PATH]},
        ]
    }
    value = lead.run("proof", results)
    assert refusal(value) == "unsafe-content"
    assert {finding["field"] for finding in value["findings"]} == {"criteria[1].evidence[0]"}
    assert {"field": "criteria[1].evidence[0]", "category": "local-path"} in value["findings"]
    assert LOCAL.home not in json.dumps(value) and "proof" not in kinds(world, lead.issue)
    routed = {"criteria": [{**results["criteria"][0], "evidence": ["agent-host-session://lead/elsewhere"]}]}
    value = lead.run("proof", routed)
    assert value["findings"] == [{"field": "criteria[0].evidence[0]", "category": "chat-route"}]


@pytest.mark.spec("PRIV-PUB-1", "PUBCHECK-1", "LIFE-CLOSE-3")
@pytest.mark.parametrize("unsafe", ["learnings", "report"])
def test_close_checks_every_record_before_the_first_write(world: World, unsafe: str) -> None:
    lead = done(world)
    entries = [{**LEARNING, "evidence": HOME_PATH}] if unsafe == "learnings" else [LEARNING]
    summary = "Delivered; see agent-host-session://lead/x" if unsafe == "report" else "Delivered."
    mark = len(world.gh.log)
    value = lead.close(entries, summary)
    assert refusal(value) == "unsafe-content"
    field = "learnings.entries[0].evidence" if unsafe == "learnings" else "report.content.summary"
    assert {"field": field, "category": "local-path" if unsafe == "learnings" else "chat-route"} in value["findings"]
    assert [name for name, _detail in world.gh.log[mark:] if name == "comment"] == []
    assert not {"learnings", "usage"} & set(kinds(world, lead.issue))


@pytest.mark.spec("PRIV-PUB-2")
def test_a_report_body_with_a_chat_route_is_refused_without_echo(world: World) -> None:
    lead = paused(world)
    route = "agent-host-session://lead/secret-chat"
    value = lead.run("report", f"Waiting; my chat is {route}", NOTIFICATION)
    assert refusal(value) == "unsafe-content" and value["findings"] == [
        {"field": "report.content", "category": "chat-route"}
    ]
    assert route not in json.dumps(value) and "report" not in kinds(world, lead.issue)


@pytest.mark.spec("PRIV-PUB-3")
def test_a_signed_contract_body_is_never_masked_to_pass(world: World) -> None:
    unsafe = contract_body(references="Agreed in agent-host-session://human/chat")
    ctx = world.context(world.assistant_repo, 0, "assistant")
    filed = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Unsafe", unsafe))
    assert refusal(filed) == "unsafe-content" and filed["findings"] == [{"field": "body", "category": "chat-route"}]
    issue = world.issue()
    body = world.gh.issues[issue].body
    amended = world.assistant("amend", issue, unsafe, lifecycle.revision(body), APPROVAL)
    assert refusal(amended) == "unsafe-content" and world.gh.issues[issue].body == body


@pytest.mark.spec("PRIV-PUB-4")
def test_a_retried_close_checks_its_new_content_and_reuses_what_was_written(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = done(world)
    original = world.gh.comment
    calls = []

    def second_fails(number: int, body: str) -> Any:
        calls.append(body)
        if len(calls) == 2:
            raise UnavailableError("usage write failed")
        return original(number, body)

    monkeypatch.setattr(world.gh, "comment", second_fails)
    assert refusal(lead.close([LEARNING], "Delivered.")) == "state-unavailable"
    monkeypatch.setattr(world.gh, "comment", original)
    learnings = [r for r in world.gh.records(lead.issue) if r["kind"] == "learnings"]
    assert len(learnings) == 1
    retry = lead.close([LEARNING], f"Delivered from {LOCAL.clone}/kit")
    assert refusal(retry) == "unsafe-content"
    assert [r for r in world.gh.records(lead.issue) if r["kind"] == "learnings"] == learnings
    assert "usage" not in kinds(world, lead.issue)


@pytest.mark.spec("PRIV-PUB-5", "PUBCHECK-3")
def test_useful_citations_pass(world: World) -> None:
    passing = [
        f"{REPO_URL}/actions/runs/7",
        f"{REPO_URL}/issues/41#issuecomment-9",
        "https://github.com/agdelarue/splice/blob/main/README.md",
        "docs/product-specs/factory/lifecycle.md",
        "kit/.github/skills/splice-cli/scripts/splice.py",
        "LIFE-START-1: 21 passed in #41, refusal wrong-context",
        "asg_" + "0" * 32,
        "lease_" + "1" * 32,
        "private:" + "2" * 32,
        "legacy:7823",
        "withheld:chat-route",
        "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>",
        "50/50 split, and/or",
        "agent-host-session://withheld/" + "3" * 32,
    ]
    assert publication.findings(passing, LOCAL) == []
    lead = world.lead()
    evidence = [f"{REPO_URL}/actions/runs/1", "docs/product-specs/factory/lifecycle.md", "LIFE-START-1", "21 passed"]
    assert lead.run("proof", {"criteria": [{**RESULTS["criteria"][0], "evidence": evidence}]})["ok"]


@pytest.mark.spec("PRIV-PUB-5", "PUBCHECK-3", "PRIV-OUT-1")
def test_technical_paths_links_and_usage_pass_and_a_home_path_fails(world: World) -> None:
    technical = ["/usr/bin/python3", "/tmp/check.log", "/home/runner/work/app/app/report.xml"]
    assert publication.findings({"evidence": technical}, LOCAL) == []
    assert publication.findings({"evidence": ["see /home/alice/notes.txt"]}, LOCAL) == [
        {"field": "evidence[0]", "category": "local-path"}
    ]
    assert publication.findings(["https://docs.python.org/3/library/json.html"], LOCAL) == []
    measured = {
        "usage": {
            "model": "model-a",
            "models_used": {"model-a": 80.5, "model-b": 12.25},
            "model_calls": 40,
            "tokens": {"input": 900_000, "cached_input": 800_000, "output": 20_000},
            "active_min": 35.25,
            "elapsed_min": 120.0,
        }
    }
    assert publication.findings(measured, LOCAL) == []
    assert "usage-detail" not in publication.CATEGORIES
    lead = world.lead()
    evidence = [f"{REPO_URL}/actions/runs/1", "/usr/bin/python3", "/tmp/check.log"]
    assert lead.run("proof", {"criteria": [{**RESULTS["criteria"][0], "evidence": evidence}]})["ok"]


@pytest.mark.spec("PUBCHECK-2")
@pytest.mark.parametrize(
    ("value", "category"),
    [
        ("/home/alice/notes/plan.md", "local-path"),
        ("/Users/bob/notes", "local-path"),
        ("/root/.config/x", "local-path"),
        ("~/notes", "local-path"),
        ("file:///tmp/x", "local-path"),
        (r"C:\Users\me", "local-path"),
        ("agent-host-session://a", "chat-route"),
        ("vscode://open", "chat-route"),
        (f"seen on {LOCAL.hostname} today", "local-identity"),
        (f"{LOCAL.user}@laptop", "local-identity"),
        ("https://user:pw@example.test/x", "credential"),
        ("ghp_" + "a" * 36, "credential"),
        ("mail jane.doe@example.com", "private-contact"),
        ("\x1b[31mred", "terminal-control"),
    ],
)
def test_each_engine_category_is_refused_by_field_and_category(value: str, category: str) -> None:
    found = publication.findings({"evidence": [value]}, LOCAL)
    assert {"field": "evidence[0]", "category": category} in found
    assert value not in json.dumps(found)


@pytest.mark.spec("PRIV-PUB-6")
def test_lifecycle_results_pass_the_publication_check(world: World) -> None:
    lead = paused(world)
    results = [lead.cli("status"), lead.notify(), lead.cli("status"), world.assistant("status", lead.issue)]
    assert all(public(value) == [] for value in results)
    assert results[2]["private"]["references"]  # the chat routes reach only the local caller


@pytest.mark.spec("PRIV-PUB-6")
def test_an_unsafe_result_is_never_printed(capsys: pytest.CaptureFixture[str]) -> None:
    value = lifecycle.result("status", 7, evidence=[HOME_PATH], private={"references": {"x": HOME_PATH}})
    assert lifecycle.emit(value, LOCAL) == 2
    printed = json.loads(capsys.readouterr().out)
    assert printed["refusal"]["code"] == "unsafe-content"
    assert {"field": "evidence[0]", "category": "local-path"} in printed["findings"]
    assert LOCAL.home not in json.dumps(printed)


# Private usage detail -------------------------------------------------------------------------------------------------


@pytest.mark.spec(
    "PRIV-USAGE-1", "BUDGET-USAGE-1", "BUDGET-USAGE-2", "BUDGET-USAGE-3", "BUDGET-USAGE-11", "PRIV-LOCAL-1"
)
def test_closure_publishes_every_usage_measurement_and_keeps_none_privately(profiled: World) -> None:
    world = profiled
    lead = done(world)
    world.session = replace(SESSION, model="observed-model", models_used={"a": 60.25, "b": 60.25})
    assert lead.close()["ok"]
    assert kinds(world, lead.issue)[-3:] == ["learnings", "usage", "report"]
    record = world.gh.records(lead.issue)[-2]["usage"]
    assert set(record) == {"event", *usage.USAGE_FIELDS} and record["schema"] == 1
    assert (record["credits_used"], record["coverage"]) == (SESSION.credits_used, "complete")
    assert record["model"] == "observed-model" and record["models_used"] == {"a": 60.25, "b": 60.25}
    assert record["tokens"] == SESSION.tokens and record["tokens"]["cached_input"] == 800_000
    assert record["model_calls"] == SESSION.model_calls and record["active_min"] == SESSION.active_min
    assert "effort" not in record
    assert store(world).usage(record["event"]) is None
    assert "observed-model" not in json.dumps(world.private_files())


@pytest.mark.spec("PRIV-USAGE-2")
def test_earlier_public_spend_counts_whatever_this_clone_holds(profiled: World) -> None:
    world = profiled
    lead = paused(world)
    rewrite(
        world,
        lead.issue,
        "pause",
        lambda data: {
            **data,
            "owner": "asg_" + "9" * 32,
            "intervention": {**data["intervention"], "case": "budget-beyond-delegation"},
            "budget": {"spent": 600, "session_spent": 600, "budget": 500, "completion_pct": 50, "remaining_credits": 1},
        },
    )
    world.session = replace(SESSION, credits_used=50.0)
    observed = lifecycle.observe(world.gh, lead.issue)
    assert lifecycle.earlier_spend(observed, observed.owner) == 600
    state = lifecycle.budget_state(lead.ctx, observed)
    assert state is not None and state["spent"] == 650


@pytest.mark.spec("PRIV-USAGE-2")
def test_public_spend_reaching_the_budget_refuses_proof_without_private_detail(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    shutil.rmtree(store(world).directory, ignore_errors=True)
    world.private = PrivateState(store(world).directory, inside=lambda _p: False)
    # Re-record this Lead's private assignment only: no usage detail exists in this clone.
    observed = lifecycle.observe(world.gh, lead.issue)
    reservation = observed.reservation
    assert reservation is not None
    owner = world.private.assignment(lead.issue, reservation.url, lead.repo.gitdir, lead.repo.current_branch or "")
    rewrite(
        world,
        lead.issue,
        "acknowledgement",
        lambda data: {
            **data,
            "owner": owner,
            "acknowledgement": {
                **data["acknowledgement"],
                "binding": {**data["acknowledgement"]["binding"], "assignment": owner},
            },
        },
    )
    world.gh.comment(
        lead.issue,
        lifecycle.format_record(
            lifecycle.new_record(
                "pause",
                issue=lead.issue,
                actor="lead",
                owner="asg_" + "8" * 32,
                contract=observed.revision,
                source="Working",
                target="Working",
                operation=world.new_id(),
                reason="Budget",
                next_actor=str(observed.assistant_for()),
                budget={
                    "spent": 500,
                    "session_spent": 500,
                    "budget": 500,
                    "completion_pct": 90,
                    "remaining_credits": 9,
                },
            )
        ),
    )
    world.session = replace(SESSION, credits_used=0.0)
    assert refusal(lead.run("proof", RESULTS)) == "budget-reached"


@pytest.mark.spec("PRIV-USAGE-3")
def test_unavailable_spend_is_never_counted_as_zero(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    observed = lifecycle.observe(world.gh, lead.issue)
    for kind, extra in (
        (
            "pause",
            {
                "reason": "Budget",
                "next_actor": str(observed.assistant_for()),
                "budget": {
                    "spent": 300,
                    "session_spent": 300,
                    "budget": 500,
                    "completion_pct": 40,
                    "remaining_credits": 9,
                },
            },
        ),
        (
            "usage",
            {
                "usage": {
                    "event": f"{REPO_URL}/issues/{lead.issue}#issuecomment-1",
                    "schema": 2,
                    "issue": lead.issue,
                    "contract": observed.revision,
                    "tier": "standard",
                    "budget_credits": 500,
                    "credits_used": None,
                    "rework_cycles": 0,
                    "budget_pauses": 1,
                    "coverage": "partial",
                }
            },
        ),
    ):
        lanes = ("Working", "Working") if kind == "pause" else ("Done", "Done")
        world.gh.comment(
            lead.issue,
            lifecycle.format_record(
                lifecycle.new_record(
                    kind,
                    issue=lead.issue,
                    actor="lead",
                    owner="asg_" + "7" * 32,
                    contract=observed.revision,
                    source=lanes[0],
                    target=lanes[1],
                    operation=world.new_id(),
                    **extra,
                )
            ),
        )
    state = lead.run("status")["budget"]
    assert (
        state["earlier_spent"] == 300
        and state["coverage"] == "partial"
        and state["spent"] == SESSION.credits_used + 300
    )
    world.session = replace(SESSION, credits_used=None, models_used=None, gaps=("session log not located",))
    fresh = world.lead()
    state = fresh.run("status")["budget"]
    assert state["spent"] is None and state["coverage"] == "partial" and "remaining" not in state


@pytest.mark.spec("PRIV-USAGE-3")
def test_tokens_missing_for_a_sub_agent_are_null_not_the_main_sessions_alone(tmp_path: Path) -> None:
    def call(agent: str | None, tokens: bool) -> dict[str, Any]:
        data: dict[str, Any] = {"model": "m", "aiCreditsStatus": "complete", "copilotUsage": {"totalNanoAiu": 10**9}}
        if tokens:
            data |= {"inputTokens": 10, "cacheReadTokens": 5, "outputTokens": 2}
        return {"type": "session.usage_record", "agentId": agent, "data": {"usage": data}}

    events = [
        {"type": "session.start", "data": {"selectedModel": "m"}},
        {"type": "subagent.started", "agentId": "helper"},
        call(None, True),
        call("helper", False),
    ]
    log = tmp_path / "events.jsonl"
    log.write_text("\n".join(json.dumps(event) for event in events) + "\n")
    session = usage.read_session(log)
    assert session.credits_used == 2.0 and session.models_used == {"m": 2.0}
    assert session.tokens is None and session.coverage == "partial"


@pytest.mark.spec("PRIV-USAGE-4", "BUDGET-USAGE-6")
@pytest.mark.parametrize("visibility", [True, None, False])
def test_every_measurement_is_mirrored_whatever_the_projects_visibility(
    profiled: World, visibility: bool | None
) -> None:
    world = profiled
    world.gh.project_is_public = visibility
    lead = done(world)
    value = lead.close()
    assert value["ok"] and value["skipped_project_fields"] == []
    fields = world.gh.fields[lead.issue]
    assert (fields["Model"], fields["Models used"], fields["Model calls"]) == (
        SESSION.model,
        f"{SESSION.model}: {SESSION.credits_used}",
        float(SESSION.model_calls or 0),
    )
    tokens = SESSION.tokens or {}
    assert (fields["Input tokens"], fields["Cached-input tokens"], fields["Output tokens"]) == (
        float(tokens["input"]),
        float(tokens["cached_input"]),
        float(tokens["output"]),
    )
    assert fields["Agent-min"] == SESSION.active_min and fields["Elapsed min"] is not None


def closed_usage(world: World) -> dict[str, Any]:
    lead = done(world)
    assert lead.close()["ok"]
    return next(r["usage"] for r in world.gh.records(lead.issue) if r["kind"] == "usage")


@pytest.mark.spec("PRIV-USAGE-5", "PRIV-LOCAL-4", "BUDGET-EXPORT-1")
def test_the_export_reads_public_records_alone_so_every_clone_exports_the_same_rows(
    profiled: World, tmp_path: Path
) -> None:
    world = profiled
    first, second = closed_usage(world), closed_usage(world)
    # Another clone, with no private local state at all, exports the same measurements.
    shutil.rmtree(store(world).directory)
    rows = list(csv.DictReader(io.StringIO(usage.csv_rows([first, second]))))
    for row in rows:
        assert row["model"] == SESSION.model and row["active_min"] == str(SESSION.active_min)
        assert json.loads(row["tokens"]) == SESSION.tokens and row["model_calls"] == str(SESSION.model_calls)
    # A legacy record publishing Budget accounting only leaves the other measurements empty, never 0, even in the
    # clone holding its detail.
    legacy = {key: first[key] for key in ("event", *usage.PUBLIC_FIELDS)} | {"schema": 2}
    holder = PrivateState(tmp_path / "holder", inside=lambda _p: False)
    holder.record_usage(legacy["event"], {"issue": legacy["issue"], "model": "held-model"})
    (row,) = csv.DictReader(io.StringIO(usage.csv_rows([legacy])))
    assert row["credits_used"] == str(first["credits_used"]) and row["tier"] == first["tier"]
    assert row["model"] == row["tokens"] == row["active_min"] == row["model_calls"] == ""
    assert "usage_cli" in usage_cli.__name__ and not hasattr(usage_cli, "private_details")


@pytest.mark.spec("BUDGET-EXPORT-1")
def test_the_export_shows_an_extended_budget_and_its_extension(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=600.0, models_used={SESSION.model: 600.0})
    request = {"summary": "The Assistant extended the Budget under the delegation.", "event": "Budget request"}
    covered = {"limit": 900, "authority": "delegated-assistant", "delegation": "Budget extensions under #40"}
    assert lead.run("answer", lifecycle.answer_body({**request, "budget": covered}))["ok"]
    assert lead.deliver()["ok"] and lead.cli("watch")["state"] == lifecycle.DONE
    assert lead.close()["ok"]

    class Source:
        def repository_comments(self, _since: str | None) -> list[tuple[int, Any]]:
            return [(lead.issue, comment) for comment in world.gh.comments(lead.issue)]

    (row,) = csv.DictReader(
        io.StringIO(usage.csv_rows(usage_cli.usage_records(Source(), world.gh.settings.trusted_authors)))
    )
    assert row["budget_credits"] == "900" and json.loads(row["budget_extensions"]) == [900]
    assert world.gh.fields[lead.issue]["Budget extensions"] == "900"


# Records and their card -----------------------------------------------------------------------------------------------


@pytest.mark.spec("REC-CARD-1", "REC-FORMAT-1", "REC-FORMAT-3", "PRIV-COMPAT-1", "PRIV-USAGE-6")
def test_the_card_shows_references_and_withholds_an_earlier_releases_private_values(world: World) -> None:
    lead = done(world)
    assert lead.close()["ok"]
    path_owner = f"{lead.repo.top}#{lead.repo.current_branch}"
    for kind, change in (
        (
            "acknowledgement",
            lambda d: {
                **d,
                "owner": path_owner,
                "acknowledgement": {
                    **d["acknowledgement"],
                    "binding": {"branch": d["acknowledgement"]["binding"]["branch"], "worktree": lead.repo.top},
                },
            },
        ),
        (
            "usage",
            lambda d: {
                **d,
                "usage": {
                    **d["usage"],
                    "schema": 1,
                    "model": "m",
                    "models_used": {"m": 1},
                    "model_calls": 1,
                    "tokens": {"input": 1, "cached_input": 0, "output": 1},
                    "active_min": 1,
                    "elapsed_min": 1,
                },
            },
        ),
    ):
        rewrite(world, lead.issue, kind, change)
    ctx = world.context(world.assistant_repo, lead.issue, "assistant")
    card = lifecycle.execute(ctx, "card", lambda: lifecycle.card(ctx))
    text = card["review_card"]
    assert lead.repo.top not in text and '"worktree":"withheld:local-path"' in text
    # Usage measurements an earlier release published appear as recorded (PRIV-COMPAT-1, PRIV-USAGE-6).
    assert '"owner":"withheld:local-path"' in text and '"model":"m"' in text and '"model_calls":1' in text
    reservation = lifecycle.observe(world.gh, lead.issue).reservation
    assert reservation is not None and reservation.data["dispatch"]["assistant"] in text
    assert "agent-host-session" not in text and public(card) == []


@pytest.mark.spec("REC-FORMAT-2", "REC-FORMAT-3", "REC-FORMAT-7")
def test_new_and_earlier_record_shapes_are_both_well_formed(world: World) -> None:
    lead = world.lead()
    start = lifecycle.observe(world.gh, lead.issue).start
    assert start is not None
    data = start.data
    earlier = {
        **data,
        "owner": "/w#agents/x",
        "acknowledgement": {**data["acknowledgement"], "binding": {"branch": "agents/x", "worktree": "/w"}},
    }
    assert lifecycle.check_record(earlier, lead.issue)
    with pytest.raises(ValueError):
        lifecycle.check_record(
            {
                **data,
                "acknowledgement": {**data["acknowledgement"], "binding": {"branch": "b", "assignment": "not-random"}},
            },
            lead.issue,
        )
    # Readers name an earlier path owner by its start checkpoint and never show the path.
    records = lifecycle.legacy_owners([replace(start, data=earlier)])
    assert records[0].data["owner"] == f"legacy:{start.id}" and records[0].raw_owner == "/w#agents/x"
    assert lifecycle.shown_owner("/w#agents/x") == "withheld:local-path"
    with pytest.raises(ValueError):
        lifecycle.check_record({**data, "owner": None}, lead.issue)
    # A legacy schema-2 usage record holds only Budget accounting; it is written by the Lead in Done.
    event = f"{REPO_URL}/issues/{lead.issue}#issuecomment-1"
    public_usage = {
        "event": event,
        "schema": 2,
        "issue": lead.issue,
        "contract": data["contract"],
        "tier": "standard",
        "budget_credits": 500,
        "credits_used": 1.0,
        "rework_cycles": 0,
        "budget_pauses": 0,
        "coverage": "partial",
    }
    closure = {**data, "kind": "usage", "from": "Done", "to": "Done", "usage": public_usage}
    del closure["acknowledgement"]
    assert lifecycle.check_record(closure, lead.issue)
    for wrong in (
        {"usage": {**public_usage, "model": "m"}},
        {"actor": "assistant"},
        {"usage": {**public_usage, "coverage": "most"}},
    ):
        with pytest.raises(ValueError):
            lifecycle.check_record({**closure, **wrong}, lead.issue)


@pytest.mark.spec("PRIV-PUB-7", "PRIV-PUB-8")
@pytest.mark.parametrize("skill", ["splice-delivery-lead/SKILL.md", "splice-factory-assistant/SKILL.md"])
def test_both_roles_review_authored_public_text_for_what_the_engine_cannot_see(skill: str) -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "kit/.github"
    text = " ".join((root / "skills" / skill).read_text(encoding="utf-8").split())
    for phrase in (
        "Review every public text you author",
        "and every earlier text it copies for what the CLI's publication check cannot recognize: private contacts, "
        "unrelated project references, raw logs, quoted human questions or replies and chat links of unfamiliar form.",
        "Cite a same-repository source, a short summary or a decision summary instead",
        # Usage measurements are publishable: only the protected material above is removed.
        "Usage measurements (models, credits, calls, tokens, minutes) are publishable.",
        "A result's `private` section is for you only: never copy it into a public record.",
    ):
        assert phrase in text, phrase
    if skill.startswith("splice-delivery-lead"):
        assert "state a human decision and cite its answer record, never quote it" in text
    instructions = " ".join((root / "instructions/splice.instructions.md").read_text(encoding="utf-8").split())
    assert "never copy a result's `private` section into a public record" in instructions
    assert "detailed usage" not in text and "Usage measurements are public." in instructions


@pytest.mark.spec("PRIV-LOCAL-1")
def test_every_serialized_output_from_filing_to_closure_keeps_private_markers_private(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-6: every result and every comment, through unsafe nested input, a partial failure, its retry and an earlier
    record, holds none of the synthetic private markers outside a result's private section."""
    quote = "SECRET-QUOTE expand it"
    ctx = world.context(world.assistant_repo, 0, "assistant")
    outputs = [lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Synthetic", contract_body()))]
    issue = ctx.issue
    revision = lifecycle.revision(world.gh.issues[issue].body)
    outputs.append(
        world.assistant("approve", issue, revision, "agent-host-session://human/SECRET-REPLY", "human", None)
    )
    outputs.append(world.assistant("approve", issue, revision, APPROVAL, "human", None))
    lead = world.dispatch(issue)
    outputs += [
        lead.cli("start"),
        lead.run("proof", {"criteria": [{**RESULTS["criteria"][0], "evidence": [HOME_PATH]}]}),
    ]
    outputs.append(lead.run("pause", "Scope question", None, None, None, "boundary-expansion"))
    original = world.gh.comment
    monkeypatch.setattr(world.gh, "comment", lambda *_a: (_ for _ in ()).throw(UnavailableError("write failed")))
    outputs.append(lead.run("report", "Notified the Assistant.", "message://SECRET-NOTE"))
    monkeypatch.setattr(world.gh, "comment", original)
    outputs.append(lead.run("report", "Notified the Assistant.", "message://SECRET-NOTE"))
    outputs += [lead.cli("status"), world.assistant("status", issue)]
    outputs.append(lead.run("answer", {"quote": quote, "source": lead.owner, "amendment": "none"}))
    outputs.append(lead.run("answer", {"summary": "The human kept the scope.", "amendment": "none"}))
    outputs.append(lead.cli("resume", lifecycle.revision(world.gh.issues[issue].body)))
    assert lead.deliver()["ok"]
    outputs += [lead.cli("watch"), lead.close([LEARNING], "Delivered."), lead.cli("status")]
    outputs += [
        world.assistant("status", issue),
        lifecycle.execute(ctx, "card", lambda: lifecycle.card(world.context(world.assistant_repo, issue, "assistant"))),
    ]
    rewrite(world, issue, "acknowledgement", lambda d: d)  # an unchanged earlier comment stays readable
    markers = (
        "SECRET-",
        "agent-host-session",
        lead.repo.top,
        lead.repo.gitdir,
        LOCAL.home,
    )
    for value in outputs:
        visible = json.dumps({key: item for key, item in value.items() if key != "private"})
        assert not [marker for marker in markers if marker in visible], value
        assert public(value) == []
    text = comments(world, issue)
    assert not [marker for marker in markers if marker in text]
    assert any(value.get("private") for value in outputs)  # private values reached only the local caller
    # No conversation copy is kept locally either (PRIV-LOCAL-1).
    assert "SECRET-" not in json.dumps(world.private_files())
    assert set(world.private_files()) == {"assignments.json", "references.json"}


@pytest.mark.spec("PRIV-ROUTE-6", "PRIV-LOCAL-4")
def test_an_answer_rests_on_public_records_when_the_lead_chat_route_is_lost(world: World) -> None:
    lead = paused(world)
    assert lead.notify()["ok"]
    references = json.loads(store(world).directory.joinpath("references.json").read_text())
    del references[str(lifecycle.observe(world.gh, lead.issue).lead_chat)]
    store(world).directory.joinpath("references.json").write_text(json.dumps(references))
    assert lead.respond()["ok"] and "answer" in kinds(world, lead.issue)
    assert lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]


def test_a_pause_report_under_an_earlier_reservation_records_the_withheld_assistant(world: World) -> None:
    lead = world.lead()
    rewrite(world, lead.issue, "dispatch", lambda d: d)  # the Lead-chat record stays as written
    reservation = lifecycle.observe(world.gh, lead.issue).reservation
    assert reservation is not None
    comments_ = world.gh.comments_by_issue[lead.issue]
    for index, comment in enumerate(comments_):
        if comment.url == reservation.url:
            data = {**reservation.data, "dispatch": {**reservation.data["dispatch"], "assistant": ASSISTANT_LINK}}
            comments_[index] = replace(comment, body=lifecycle.format_record(data))
    paused(world, lead)
    reported = lead.notify()
    assert reported["ok"], reported
    assert world.gh.records(lead.issue)[-1]["report"]["assistant"] == "withheld:chat-route"
    assert "pause-unreported" not in reported["flags"]

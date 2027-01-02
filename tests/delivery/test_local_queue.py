"""AC-2 and AC-3 for the local CLI queue.

AC-2: every mutating role CLI command runs exactly one queue step before its action and `status` never steps or
writes; `watch` advances until merged or released within bounded waits. AC-3: Q1-Q6 with several local CLI
processes contending for the host lock, a CLI process killed while holding the lock between writes, and adoption
of an already-stamped Merging PR.
"""

from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import pickle
import signal
import subprocess
import sys
import threading
import time
from contextlib import AbstractContextManager
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from conftest import SCRIPTS, cli_module
from delivery import lifecycle, queue_step
from delivery.github import UPDATE_REFS, ZERO_SHA, Freeze, GhClient, Lease, UnavailableError
from delivery_fakes import BINDING_KEY, DEFAULT_BRANCH, LOCK_NAME, QUEUE_CONTEXT, SETTINGS
from delivery_world import (
    APPROVAL,
    ASSISTANT_LINK,
    RESULTS,
    Lead,
    World,
    contract_body,
    make_world,
    one_at_a_time,
)

if TYPE_CHECKING:
    from types import ModuleType

    from delivery_fakes import FakeGitHub

pytest_plugins = ["delivery_fixtures"]
# The import path a child process needs: the kit scripts (the engine) and this directory (the fakes).
CHILD_PATH = os.pathsep.join((str(SCRIPTS), str(Path(__file__).resolve().parent)))
# Bounds a child process that should finish within a second or two; a hung child fails the test instead of CI.
CHILD_SECONDS = 30


def lane(world: World, lead: Lead) -> str | None:
    return world.gh.issues[lead.issue].lane


def in_ci(world: World) -> set[int]:
    return world.gh.authorized_ci()


def queued(world: World, count: int = 2) -> list[Lead]:
    """Leads whose proven PRs were queued with no step run yet, oldest first."""
    leads = []
    for index in range(count):
        lead = world.lead()
        assert lead.deliver(**{f"src__f{lead.issue}_py": f"{index}\n"})["ok"]
        leads.append(lead)
    return leads


def assistant_command(world: World, issue: int) -> dict[str, Any]:
    """Any mutating Assistant command, as `splice.py assistant` runs it: one queue step, then the action."""
    ctx = world.context(world.assistant_repo, issue, "assistant")
    revision = lifecycle.revision(world.gh.issues[issue].body)
    return queue_step.run_command(
        ctx, "approve", lambda: lifecycle.approve(ctx, revision, APPROVAL, "human", None, None, "Approved in chat.")
    )


def load_cli(relative: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"cli_{Path(relative).stem}", cli_module(relative))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# AC-2: one queue step before every mutating command; status never steps ---------------------------------------

LEAD_COMMANDS = [
    ("start", "start", ["--token", "t"]),
    ("proof", "proof", ["--results", "{plan}"]),
    ("queue", "queue", []),
    (
        "pause",
        "pause",
        ["--reason", "r", "--next-actor", ASSISTANT_LINK, "--case", "cannot-converge"],
    ),
    ("resume", "resume", ["--contract", "sha256:" + "0" * 64]),
    ("complete", "complete", ["--contract", "sha256:" + "0" * 64]),
    ("report", "report", ["--body", "{plan}"]),
]
ASSISTANT_COMMANDS = [
    ("approve", "approve", ["--contract", "sha256:" + "0" * 64, "--source", APPROVAL]),
    ("dispatch", "dispatch", ["--assistant", ASSISTANT_LINK]),
    ("amend", "amend", ["--body", "{plan}", "--contract", "c", "--approval", APPROVAL]),
    ("shelve", "shelve", ["--source", APPROVAL]),
    ("ack", "ack", ["--source", "Lead chat deleted"]),
]


def spy(monkeypatch: pytest.MonkeyPatch, ctx: lifecycle.Context, function: str, command: str) -> list[str]:
    events: list[str] = []

    def step(_ctx: lifecycle.Context) -> dict[str, Any]:
        events.append("step")
        return {"schema": 1, "ok": True, "command": "queue-step", "state": "idle", "actions": []}

    def action(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        events.append(command)
        return lifecycle.result(command, ctx.issue)

    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", step)
    monkeypatch.setattr(lifecycle, function, action)
    return events


@pytest.mark.parametrize(("command", "function", "argv"), LEAD_COMMANDS)
@pytest.mark.spec("CI-LANE-8")
@pytest.mark.spec("CLI-RESULT-4")
def test_every_mutating_lead_command_runs_exactly_one_queue_step_before_its_action(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    command: str,
    function: str,
    argv: list[str],
) -> None:
    lead = world.lead()
    events = spy(monkeypatch, lead.ctx, function, command)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(RESULTS))
    cli = load_cli("lead.py")
    assert cli.main(["--issue", str(lead.issue), command, *(arg.format(plan=plan) for arg in argv)]) == 0
    assert events == ["step", command]
    assert json.loads(capsys.readouterr().out)["queue_step"]["command"] == "queue-step"


def test_proof_refusal_names_expected_json_file_input(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lead = world.lead()
    cli = load_cli("lead.py")
    events = spy(monkeypatch, lead.ctx, "proof", "proof")
    read_text = Path.read_text

    def fail_read_text(path: Path, *args: Any, **kwargs: Any) -> str:
        if path == Path("inline JSON"):
            raise OSError("File name too long")
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fail_read_text)
    code = cli.main(["--issue", str(lead.issue), "proof", "--results", "inline JSON"])
    result = json.loads(capsys.readouterr().out)
    assert code == 2 and result["refusal"]["code"] == "invalid-plan"
    assert result["refusal"]["reason"] == "inline JSON is not readable JSON: File name too long"
    assert events == ["step"]


@pytest.mark.parametrize(("command", "function", "argv"), ASSISTANT_COMMANDS)
@pytest.mark.spec("CI-LANE-8")
@pytest.mark.spec("CLI-RESULT-4")
def test_every_mutating_assistant_command_runs_exactly_one_queue_step_before_its_action(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    command: str,
    function: str,
    argv: list[str],
) -> None:
    issue = world.issue()
    events = spy(monkeypatch, world.context(world.assistant_repo, issue, "assistant"), function, command)
    body = tmp_path / "plan.json"
    body.write_text(contract_body())
    cli = load_cli("assistant.py")
    assert cli.main(["--issue", str(issue), command, *(arg.format(plan=body) for arg in argv)]) == 0
    assert events == ["step", command]
    assert json.loads(capsys.readouterr().out)["queue_step"]["command"] == "queue-step"


@pytest.mark.parametrize("role", ["lead", "assistant", "status.py"])
@pytest.mark.spec("CLI-RESULT-5")
def test_status_never_runs_a_queue_step_or_writes(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], role: str
) -> None:
    lead = world.lead()
    lead.deliver()
    ctx = lead.ctx if role != "assistant" else world.context(world.assistant_repo, lead.issue, "assistant")
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(lifecycle, "Context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: pytest.fail("status ran a queue step"))
    mark = len(world.gh.log)
    if role == "status.py":
        cli = load_cli("status.py")
        code = cli.main(["--issue", str(lead.issue), "--role", "lead"])
    else:
        script = "lead.py" if role == "lead" else "assistant.py"
        code = load_cli(script).main(["--issue", str(lead.issue), "status"])
    value = json.loads(capsys.readouterr().out)
    assert code == 0 and value["state"] == "Merging" and "queue_step" not in value
    assert len(world.gh.log) == mark


@pytest.mark.parametrize("delegated", [False, True])
def test_assistant_cli_repairs_ready_approval_without_a_lane_write(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], delegated: bool
) -> None:
    issue = world.issue(lane="Approved")
    ctx = world.context(world.assistant_repo, issue, "assistant")
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: {"ok": True, "state": "idle"})
    cli = load_cli("assistant.py")
    args = [
        "--issue",
        str(issue),
        "approve",
        "--contract",
        lifecycle.revision(world.gh.issues[issue].body),
        "--source",
        APPROVAL,
        "--summary",
        "The human approved this revision in chat.",
    ]
    if delegated:
        args += ["--authority", "delegated-assistant", "--delegation", "contracts under #40"]
    mark = len(world.gh.log)
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["state"] == "Approved"
    assert [name for name, _ in world.gh.log[mark:]] == ["comment", "add_label"]
    record = world.gh.records(issue)[-1]
    assert record["from"] == record["to"] == "Approved"
    assert record["approval"]["source"] == APPROVAL
    assert record["approval"]["summary"] == "The human approved this revision in chat."
    assert record["approval"]["authority"] == ("delegated-assistant" if delegated else "human")
    assert record["approval"]["revision"] == lifecycle.revision(world.gh.issues[issue].body)
    assert cli.main(args) == 0
    assert not json.loads(capsys.readouterr().out)["changed"]
    assert len(world.gh.records(issue)) == 1


def test_real_commands_step_first_and_status_never_advances(world: World) -> None:
    first, second = queued(world)
    assert first.cli("status")["phase"] == "queued" and not in_ci(world)
    paused = second.cli("pause", "human pause", ASSISTANT_LINK)  # its step promoted the first PR before the pause
    assert paused["queue_step"]["state"] == "ci" and in_ci(world) == {first.pr}
    assert paused["pending"] == "release-then-pause" and lane(world, second) == "Merging"


@pytest.mark.spec("CLI-CONTEXT-2", "LIFE-START-4")
def test_a_refused_role_context_runs_no_queue_step(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lead = world.lead()
    world.objects.config[f"branch.{lead.repo.current_branch}.{BINDING_KEY}"] = ["999"]
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: pytest.fail("a refused context ran a queue step"))
    value = lead.cli("pause", "r", ASSISTANT_LINK)
    assert value["refusal"]["code"] == "wrong-context" and "queue_step" not in value


@pytest.mark.spec("QUEUE-STEP-2")
def test_a_refused_queue_step_is_reported_and_never_blocks_the_action(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = world.lead()

    def refused(*_args: object) -> None:
        raise lifecycle.RefusalError("wrong-context", "origin is not this repository")

    monkeypatch.setattr(queue_step, "queue_context", refused)
    value = lead.cli("pause", "human pause", ASSISTANT_LINK)
    assert value["ok"] and value["state"] == "Input needed"
    assert value["queue_step"]["refusal"]["code"] == "wrong-context"


@pytest.mark.spec("CLI-RESULT-4")
def test_an_unavailable_queue_step_is_reported_and_never_blocks_the_action(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.unavailable_reads.add("lanes")
    value = lead.cli("pause", "human pause", ASSISTANT_LINK)
    assert value["ok"] and value["pending"] == "release-then-pause"
    assert value["queue_step"]["refusal"] == {
        "code": "state-unavailable",
        "reason": "injected unavailable read: lanes",
        "retryable": True,
    }


# AC-2: watch ------------------------------------------------------------------------------------------------------


@pytest.mark.spec("QUEUE-WATCH-1")
def test_watch_advances_its_pr_until_merged(world: World) -> None:
    lead = world.lead()
    lead.commit(src__watched_py="w\n")
    lead.push()
    assert lead.cli("proof", RESULTS)["ok"]
    assert lead.cli("queue")["state"] == "Merging"
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Done" and done["queue_steps"] <= 3
    assert world.gh.pulls[lead.pr].state == "merged" and world.gh.issues[lead.issue].state == "closed"


@pytest.mark.spec("REC-TRUST-2", "QUEUE-WATCH-3", "QUEUE-STEP-2")
def test_watch_under_an_untrusted_login_refuses_untrusted_author(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.login = "drive-by"
    mark = len(world.gh.log)
    refused = lead.cli("watch")
    assert not refused["ok"] and refused["refusal"]["code"] == "untrusted-author"
    assert refused["queue_step"]["refusal"]["code"] == "wrong-context"
    assert not world.gh.log[mark:]
    assert "drive-by" in refused["refusal"]["reason"] and world.gh.issues[lead.issue].lane == "Merging"


def test_watch_returns_when_its_pr_is_released(world: World) -> None:
    world.on_poll = lambda gh: gh.finish_active("failure")
    (lead,) = queued(world, 1)
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Working"
    release = next(r for r in reversed(world.gh.records(lead.issue)) if r["kind"] == "release")
    assert release["refusal"]["code"] == "ci-not-passed"


def test_watch_behind_another_pr_advances_the_holder_first(world: World) -> None:
    """Q2/Q5: the waiting Lead's own watch settles the older holder, then its own PR, in first-opened order."""
    first, second = queued(world)
    done = second.cli("watch")
    assert done["state"] == "Done" and lane(world, first) == "Done"
    merged = [detail[0] for name, detail in world.gh.log if name == "merge"]
    assert merged == [first.pr, second.pr]


@pytest.mark.spec("QUEUE-WATCH-1")
def test_watch_waits_on_the_holders_run_with_bounded_polls(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    polls: list[int] = []
    step_polls: list[int] = []
    real_step = queue_step.local_step

    def counted_step(ctx: lifecycle.Context) -> dict[str, Any]:
        step_polls.append(len(polls))
        return real_step(ctx)

    def slow_ci(gh: FakeGitHub) -> None:
        polls.append(gh.clock)
        if len(polls) == 25:
            gh.finish_active()

    monkeypatch.setattr(queue_step, "local_step", counted_step)
    world.on_poll = slow_ci
    (lead,) = queued(world, 1)
    done = lead.cli("watch")
    assert done["state"] == "Done"
    window = queue_step.WAIT_SECONDS // queue_step.POLL_SECONDS
    # The promoting step has no run yet (one poll); then each wait ends after at most `window` polls.
    assert step_polls == [0, 1, 1 + window, 1 + 2 * window, 25]
    assert all(later - earlier >= queue_step.POLL_SECONDS for earlier, later in zip(polls, polls[1:], strict=False))


def test_watch_refuses_outside_merging(world: World) -> None:
    lead = world.lead()
    assert lead.cli("watch")["refusal"]["code"] == "illegal-transition"


@pytest.mark.spec("QUEUE-WATCH-1")
def test_watch_stops_after_repeated_failed_steps(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.unavailable_reads.add("viewer")
    done = lead.cli("watch")
    assert not done["ok"] and done["refusal"]["code"] == "state-unavailable"
    assert done["queue_steps"] == queue_step.FAILED_STEPS and lifecycle.exit_code(done) == 3


def test_watch_stops_at_once_when_the_step_is_refused(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.login = "someone-else"
    done = lead.cli("watch")
    assert done["refusal"]["code"] == "untrusted-author" and done["queue_steps"] == 1


@pytest.mark.spec("QUEUE-WATCH-1", "QUEUE-FREEZE-2")
def test_watch_returns_when_a_merge_freeze_holds_its_pr(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.frozen = Freeze(999, "2026-11-09T00:00:00Z")
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Merging" and done["queue_step"]["state"] == "frozen"


# AC-3: Q2/Q3 progress through any role's command, and adoption ---------------------------------------------------


@pytest.mark.spec("CI-LANE-8")
def test_any_role_command_advances_the_queue_while_the_failed_lead_is_offline(world: World) -> None:
    first, second = queued(world)
    other = world.issue()
    assert assistant_command(world, other)["queue_step"]["state"] == "ci" and in_ci(world) == {first.pr}
    world.gh.finish(first.pr, "failure")
    assert assistant_command(world, other)["ok"]
    assert lane(world, first) == "Working" and in_ci(world) == {second.pr}
    world.gh.finish(second.pr)
    assert second.cli("status")["state"] == "Merging"  # status never advances
    assistant_command(world, other)
    assert lane(world, second) == "Done" and lane(world, first) == "Working"


def test_an_already_stamped_merging_pr_is_adopted_without_restamping(world: World) -> None:
    """A PR stamped before the local queue existed (no step ever ran) is promoted with its original stamp."""
    (lead,) = queued(world, 1)
    head = world.gh.pulls[lead.pr].head_sha
    stamp = world.gh.status_by_sha[head][QUEUE_CONTEXT]
    stamps = sum(1 for name, detail in world.gh.log if name == "status" and detail[1] == QUEUE_CONTEXT)
    assistant_command(world, world.issue())
    assert in_ci(world) == {lead.pr} and world.gh.status_by_sha[head][QUEUE_CONTEXT] == stamp
    assert sum(1 for name, detail in world.gh.log if name == "status" and detail[1] == QUEUE_CONTEXT) == stamps
    world.gh.finish(lead.pr)
    assistant_command(world, world.issue())
    assert lane(world, lead) == "Done"


# AC-3: the queue lease on GitHub (K3) ------------------------------------------------------------------------------


class LeaseRef:
    """refs/splice/queue-lease with GitHub updateRefs' compare-and-swap: a swap from a stale `before` fails."""

    def __init__(self) -> None:
        self.current: Lease | None = None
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
            self.current = Lease(f"{self.commits:040x}", holder, expires)
            return self.current.sha


class LeaseReadback:
    """Atomic synthetic ref behind the real client's swap and the queue's acquisition."""

    holder = "me@host:1:unique"

    def __init__(self, monkeypatch: pytest.MonkeyPatch, mode: str, initial: Lease | None = None) -> None:
        self.current = initial
        self.previous: Lease | None = None
        self.mode = mode
        self.reads = 0
        self.after_swap = False
        self.commits: dict[str, Lease] = {}
        self.updates: list[dict[str, str]] = []
        self.client = GhClient(SETTINGS, _node_id="R_synthetic")
        monkeypatch.setattr(self.client, "lease", self.read)
        monkeypatch.setattr(self.client, "main_sha", lambda: "main")
        monkeypatch.setattr(self.client, "commit_tree", lambda _sha: "tree")
        monkeypatch.setattr(self.client, "api", self.api)
        monkeypatch.setattr(self.client, "graphql", self.update)

    def api(self, path: str, data: dict[str, Any]) -> dict[str, str]:
        assert path == f"repos/{SETTINGS.repository}/git/commits"
        message = json.loads(data["message"])
        sha = f"{len(self.commits) + 1:040x}"
        self.commits[sha] = Lease(sha, message["holder"], message["expires"])
        return {"sha": sha}

    def update(self, query: str, **variables: Any) -> dict[str, Any]:
        assert query == UPDATE_REFS
        (update,) = variables["updates"]
        self.updates.append(update)
        after = update["afterOid"]
        if self.mode == "unconfirmed":
            raise UnavailableError("synthetic unconfirmed update")
        if self.mode == "lost" and after != ZERO_SHA:
            self.current = Lease("f" * 40, self.holder + "-foreign", 10000)
        assert update["name"] == "refs/splice/queue-lease"
        if update["beforeOid"] != (self.current.sha if self.current else ZERO_SHA):
            raise UnavailableError("synthetic CAS loss")
        self.previous = self.current
        self.current = self.commits[after] if after != ZERO_SHA else None
        self.after_swap = after != ZERO_SHA
        return {}

    def read(self) -> Lease | None:
        self.reads += 1
        if self.after_swap:
            self.after_swap = False
            if self.mode == "read-error":
                raise UnavailableError("synthetic readback error")
            if self.mode == "stale":
                return self.previous
        return self.current


@pytest.fixture(params=["absent", "expired", "foreign", "lost"])
def lease_timeout(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest, world: World
) -> tuple[str, LeaseReadback, dict[str, Any], float]:
    mode = request.param
    initial = None
    if mode == "expired":
        initial = Lease("a" * 40, "dead@host", 0)
    elif mode == "foreign":
        initial = Lease("a" * 40, LeaseReadback.holder + "-foreign", 10000)
    ref = LeaseReadback(monkeypatch, "unconfirmed" if mode in {"absent", "expired"} else mode, initial)
    clock = [1000.0]

    def tick(seconds: float) -> None:
        clock[0] += seconds

    def lock() -> AbstractContextManager[None]:
        return queue_step.github_lease(ref.client, ref.holder, now=lambda: clock[0], sleep=tick)

    ctx = world.context(world.assistant_repo, world.issue(), "assistant")
    ctx.queue_lock = lock
    outcome = queue_step.local_step(ctx)
    return mode, ref, outcome, clock[0]


def test_lease_timeout_keeps_retryability_and_request_counts(
    lease_timeout: tuple[str, LeaseReadback, dict[str, Any], float],
) -> None:
    mode, ref, outcome, elapsed = lease_timeout
    assert not outcome["ok"]
    assert outcome["refusal"]["code"] == "state-unavailable"
    assert outcome["refusal"]["retryable"] is True
    assert elapsed == 1000 + queue_step.LEASE_WAIT_SECONDS
    assert ref.reads == {"absent": 75, "expired": 75, "foreign": 25, "lost": 27}[mode]
    assert len(ref.updates) == {"absent": 25, "expired": 25, "foreign": 0, "lost": 1}[mode]
    assert len(ref.commits) == len(ref.updates)
    assert all(update["afterOid"] != ZERO_SHA for update in ref.updates)
    if mode == "absent":
        assert ref.current is None
    else:
        assert ref.current is not None
    if ref.current is not None:
        assert ref.current.holder != ref.holder


@pytest.mark.spec("QUEUE-LEASE-4")
def test_lease_timeout_reports_only_the_final_observation(
    lease_timeout: tuple[str, LeaseReadback, dict[str, Any], float],
) -> None:
    mode, ref, outcome, _elapsed = lease_timeout
    reason = outcome["refusal"]["reason"]
    assert reason.endswith("the next command retries the queue step")
    if mode in {"foreign", "lost"}:
        assert ref.current is not None
        assert f"held by {ref.current.holder}" in reason
        assert "observed expiry 10000 (epoch seconds)" in reason
    else:
        assert "acquisition is unconfirmed" in reason
        assert "no live holder was observed" in reason
        assert "held by" not in reason
        assert "another queue step" not in reason
        if mode == "expired":
            assert "last observed lease dead@host (not taken by this clone)" in reason
            assert "observed expiry 0 (epoch seconds)" in reason
        else:
            assert "no lease was observed" in reason


@pytest.mark.spec("QUEUE-LEASE-1", "QUEUE-LEASE-2", "QUEUE-STEP-1")
@pytest.mark.parametrize("expired", [False, True], ids=["absent", "expired"])
def test_stale_readback_then_own_holder_acquires_and_releases(monkeypatch: pytest.MonkeyPatch, expired: bool) -> None:
    initial = Lease("a" * 40, "dead@host", 0) if expired else None
    ref = LeaseReadback(monkeypatch, "stale", initial)
    clock = [1000.0]

    def tick(seconds: float) -> None:
        clock[0] += seconds

    with queue_step.github_lease(ref.client, ref.holder, now=lambda: clock[0], sleep=tick):
        assert ref.current is not None and ref.current.holder == ref.holder
        assert ref.reads == 3  # initial read, stale swap readback, one confirmation
        assert clock[0] == 1000
        assert len(ref.updates) == 1
        assert ref.updates[0]["beforeOid"] == (initial.sha if initial else ZERO_SHA)
    assert ref.current is None
    assert [update["afterOid"] for update in ref.updates] == [f"{1:040x}", ZERO_SHA]


@pytest.mark.spec("QUEUE-LEASE-1", "QUEUE-LEASE-2")
@pytest.mark.parametrize("mode", ["lost", "foreign"])
def test_unconfirmed_or_foreign_holder_is_never_released(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    initial = Lease("a" * 40, LeaseReadback.holder + "-foreign", 10000) if mode == "foreign" else None
    ref, clock = LeaseReadback(monkeypatch, mode, initial), [1000.0]

    def tick(seconds: float) -> None:
        clock[0] += seconds

    with pytest.raises(UnavailableError, match="held by me@host:1:unique-foreign"):
        with queue_step.github_lease(ref.client, ref.holder, now=lambda: clock[0], sleep=tick):
            pytest.fail("another invocation's holder must not acquire")
    assert ref.current is not None and ref.current.holder == ref.holder + "-foreign"
    assert all(update["afterOid"] != ZERO_SHA for update in ref.updates)
    assert len(ref.updates) == (1 if mode == "lost" else 0)
    assert clock[0] == 1000 + queue_step.LEASE_WAIT_SECONDS
    assert ref.reads == (27 if mode == "lost" else 25)


@pytest.mark.spec("QUEUE-LEASE-2", "QUEUE-STEP-1")
def test_error_reading_committed_swap_never_releases_unproven_ownership(monkeypatch: pytest.MonkeyPatch) -> None:
    ref = LeaseReadback(monkeypatch, "read-error")
    with pytest.raises(UnavailableError, match="synthetic readback error"):
        with queue_step.github_lease(ref.client, ref.holder):
            pytest.fail("unreadable ownership must not enter the step")
    assert ref.current is not None and ref.current.holder == ref.holder
    assert len(ref.updates) == 1 and ref.updates[0]["afterOid"] != ZERO_SHA


@pytest.mark.spec("QUEUE-LEASE-2", "QUEUE-STEP-1")
@pytest.mark.parametrize("exit_path", ["early", "body-error", "thread-error"])
def test_proven_lease_is_released_on_every_exit(monkeypatch: pytest.MonkeyPatch, exit_path: str) -> None:
    ref = LeaseReadback(monkeypatch, "normal")

    def fail_start(_thread: threading.Thread) -> None:
        raise RuntimeError("thread start failed")

    if exit_path == "thread-error":
        monkeypatch.setattr(threading.Thread, "start", fail_start)

    def step() -> None:
        with queue_step.github_lease(ref.client, ref.holder):
            if exit_path == "body-error":
                raise RuntimeError("queue work failed")
            return

    if exit_path == "early":
        step()
    else:
        with pytest.raises(RuntimeError, match="thread start failed|queue work failed"):
            step()
    assert ref.current is None
    assert len(ref.updates) == 2 and ref.updates[-1]["afterOid"] == ZERO_SHA


@pytest.mark.spec("QUEUE-STEP-1")
def test_the_queue_lease_serializes_contending_steps() -> None:
    ref, spans, threads = LeaseRef(), [], []

    def step(name: str) -> None:
        with queue_step.github_lease(ref, name, sleep=lambda _seconds: time.sleep(0.005)):  # type: ignore[arg-type]
            start = time.monotonic()
            time.sleep(0.02)
            spans.append((start, time.monotonic()))

    for index in range(4):
        threads.append(threading.Thread(target=step, args=(f"holder-{index}",)))
        threads[-1].start()
    for thread in threads:
        thread.join(timeout=CHILD_SECONDS)
    spans.sort()
    assert len(spans) == 4 and ref.current is None
    assert all(earlier[1] <= later[0] for earlier, later in zip(spans, spans[1:], strict=False))


@pytest.mark.spec("QUEUE-STEP-1", "QUEUE-LEASE-1")
def test_a_dead_holders_lease_expires_and_a_live_one_makes_the_step_unavailable() -> None:
    ref, clock = LeaseRef(), [1000.0]
    ref.swap_lease(None, "dead@host-a", clock[0] - 1)

    def tick(seconds: float) -> None:
        clock[0] += seconds

    with queue_step.github_lease(ref, "alive@host-b", now=lambda: clock[0], sleep=tick):  # type: ignore[arg-type]
        assert ref.current is not None and ref.current.holder == "alive@host-b"
        assert ref.current.expires == clock[0] + queue_step.LEASE_SECONDS
        started = clock[0]
        with pytest.raises(UnavailableError, match="held by alive@host-b"):
            with queue_step.github_lease(ref, "late@host-c", now=lambda: clock[0], sleep=tick):  # type: ignore[arg-type]
                pass
        assert clock[0] - started >= queue_step.LEASE_WAIT_SECONDS
    assert ref.current is None


@pytest.mark.spec("QUEUE-LEASE-3")
def test_a_held_lease_is_renewed_while_the_step_runs_and_a_lost_one_is_not_retaken() -> None:
    ref, clock = LeaseRef(), [1000.0]
    with queue_step.github_lease(ref, "slow@host", now=lambda: clock[0], renew_every=0.01):  # type: ignore[arg-type]
        first = ref.current
        assert first is not None
        clock[0] += queue_step.LEASE_SECONDS - 1  # the step outlives most of a lease
        deadline = time.monotonic() + 5
        while ref.current is first and time.monotonic() < deadline:
            time.sleep(0.01)
        assert ref.current is not None and ref.current.expires == clock[0] + queue_step.LEASE_SECONDS
        assert ref.commits > 1 and ref.current.holder == "slow@host"
        ref.current = Lease("f" * 40, "taker@other", clock[0] + 99)  # taken over meanwhile
        time.sleep(0.05)
        assert ref.current.holder == "taker@other"  # the heartbeat stopped renewing
    assert ref.current is not None and ref.current.holder == "taker@other"  # release never frees another lease


@pytest.mark.spec("QUEUE-STEP-1", "QUEUE-LEASE-2")
def test_of_two_takers_of_an_expired_lease_exactly_one_wins_and_release_never_frees_another_lease() -> None:
    ref = LeaseRef()
    expired = ref.swap_lease(None, "dead", 0)
    assert ref.swap_lease(None, "a", 10) is None  # creating over an existing lease fails
    first, second = ref.swap_lease(expired, "a", 10), ref.swap_lease(expired, "b", 10)
    assert first is not None and second is None and ref.current is not None and ref.current.holder == "a"
    ref.swap_lease(expired, None)  # a stale release (the dead holder's) leaves a's lease
    assert ref.current is not None and ref.current.holder == "a"


CRASHING_STEP = """
import os, pickle, signal, sys
sys.path[:0] = sys.argv[1].split(os.pathsep)
from delivery.queue_step import QueueStep
from delivery_fakes import file_lock, primary_checkout

with open(sys.argv[3], "rb") as source:
    objects, gh = pickle.load(source)
limit, writes = int(sys.argv[4]), []

def save():
    hooks, gh.after_write = gh.after_write, []
    with open(sys.argv[3], "wb") as target:
        pickle.dump((objects, gh), target)
    gh.after_write = hooks

def crash(github):
    assert len(github.authorized_ci()) <= 1, "Q1 violated"
    writes.append(1)
    if len(writes) > limit:
        save()
        os.kill(os.getpid(), signal.SIGKILL)

gh.after_write = [crash]
with file_lock(sys.argv[2]), gh.stepping():
    repo = primary_checkout(objects)
    repo.remote_branches, repo.remote_pulls = gh.branches, gh.pulls
    QueueStep(gh, repo, now=gh.tick).step()
save()
"""


def settled(lock_dir: Path) -> World:
    """Two queued PRs, the first in CI and green: the next step merges it and promotes the second."""
    world = make_world(lock_dir)
    queued(world)
    world.step()
    world.gh.finish_active()
    return world


def snapshot(world: World) -> dict[str, Any]:
    gh = world.gh
    return {
        "lanes": {n: (i.lane, i.state) for n, i in gh.issues.items()},
        "pulls": {n: (p.draft, p.state, sorted(p.labels)) for n, p in gh.pulls.items()},
        "kinds": {n: [r["kind"] for r in gh.records(n)] for n in gh.issues},
        "main": gh.branches[DEFAULT_BRANCH],
        "ci": gh.authorized_ci(),
    }


def test_a_cli_killed_while_holding_the_lock_between_writes_is_recovered_by_the_next_command(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    reference = settled(tmp_path_factory.mktemp("reference"))
    reference.step()
    reference.step()
    expected = snapshot(reference)
    crash = 0
    while True:
        lock_dir = tmp_path_factory.mktemp(f"crash-{crash}")
        world = settled(lock_dir)
        state = lock_dir / "state.pickle"
        world.gh.after_write = []
        state.write_bytes(pickle.dumps((world.objects, world.gh)))
        child = subprocess.run(
            [sys.executable, "-c", CRASHING_STEP, CHILD_PATH, str(lock_dir), str(state), str(crash)],
            capture_output=True,
            text=True,
            timeout=CHILD_SECONDS,
            check=False,
        )
        assert child.returncode in {0, -signal.SIGKILL}, child.stderr
        with (lock_dir / LOCK_NAME).open("a") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # the OS freed the killed holder's lock
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        objects, gh = pickle.loads(state.read_bytes())
        gh.in_step = False  # the killed process's step ended with it
        gh.after_write = [one_at_a_time]
        recovered = World(objects, gh, lock_dir)
        recovered.ids = world.ids
        for _ in range(2):
            recovered.step()  # the next role commands' steps
        assert snapshot(recovered) == expected, f"killed after write {crash}"
        if child.returncode == 0:
            break
        crash += 1
    assert crash > 5


# AC-3: several CLIs at once --------------------------------------------------------------------------------------


class Atomic:
    """The shared in-memory GitHub with each API call atomic, as GitHub serializes individual requests."""

    def __init__(self, gh: FakeGitHub) -> None:
        self._gh = gh
        self._lock = threading.RLock()

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._gh, name)
        if not callable(value) or name == "stepping":
            return value

        def call(*args: Any, **kwargs: Any) -> Any:
            try:
                with self._lock:
                    return value(*args, **kwargs)
            finally:
                time.sleep(0.0005)  # yield to the other CLIs so their commands and steps interleave

        return call


def test_concurrent_lead_clis_contending_for_the_lock_keep_q1_to_q6(world: World) -> None:
    """Four Leads in separate threads prove, queue and watch at once; every step takes the real host lock.

    The fake asserts Q1 after every write and that no two steps overlap; all work completes exactly once.
    """
    leads = [world.lead() for _ in range(4)]
    fake = world.gh
    world.gh = Atomic(fake)  # type: ignore[assignment]
    errors: list[BaseException] = []
    outcomes: dict[int, dict[str, Any]] = {}

    def deliver(lead: Lead) -> None:
        try:
            lead.commit(**{f"src__c{lead.issue}_py": "c\n"})
            lead.push()
            assert lead.cli("proof", RESULTS)["ok"]
            queued = lead.cli("queue")
            assert queued["ok"], queued
            outcomes[lead.issue] = lead.cli("watch")
        except BaseException as error:  # noqa: BLE001 - reported by the main thread
            errors.append(error)

    threads = [threading.Thread(target=deliver, args=(lead,)) for lead in leads]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=CHILD_SECONDS)
    assert not any(thread.is_alive() for thread in threads)
    assert errors == []
    assert all(outcome["state"] == "Done" for outcome in outcomes.values()) and len(outcomes) == 4
    merges = [detail[0] for name, detail in fake.log if name == "merge"]
    assert sorted(merges) == sorted(lead.pr for lead in leads)
    for lead in leads:
        assert [r["kind"] for r in fake.records(lead.issue)].count("acceptance") == 1
    assert not fake.active_runs()

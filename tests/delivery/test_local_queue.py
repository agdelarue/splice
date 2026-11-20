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
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from conftest import SCRIPTS
from delivery import lifecycle, queue_step
from delivery.github import Freeze, Worktree
from delivery_fakes import BINDING_KEY, DEFAULT_BRANCH, QUEUE_CONTEXT, lead_checkout
from delivery_world import (
    APPROVAL,
    ASSISTANT_LINK,
    PLAN,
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


def assistant_validate(world: World, issue: int) -> dict[str, Any]:
    """Any Assistant command, as assistant.py runs it: one queue step, then the action."""
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return queue_step.run_command(ctx, "validate", lambda: lifecycle.validate(ctx, None))


def load_cli(relative: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"cli_{Path(relative).stem}", SCRIPTS / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# AC-2: one queue step before every mutating command; status never steps ---------------------------------------

LEAD_COMMANDS = [
    ("start", "start", []),
    ("proof-plan", "proof_plan", ["--plan", "{plan}"]),
    ("proof-plan", "proof_plan", ["--results", "{plan}"]),
    ("queue", "queue", []),
    ("pause", "pause", ["--reason", "r", "--next-actor", ASSISTANT_LINK]),
    ("resume", "resume", ["--contract", "sha256:" + "0" * 64]),
    ("complete", "complete", ["--contract", "sha256:" + "0" * 64]),
    ("report", "report", ["--message", ASSISTANT_LINK + "?message=m"]),
]
ASSISTANT_COMMANDS = [
    ("validate", "validate", []),
    ("approve", "approve", ["--contract", "sha256:" + "0" * 64, "--source", APPROVAL]),
    ("dispatch", "dispatch", []),
    ("amend", "amend", ["--body", "{plan}", "--contract", "c", "--approval", APPROVAL]),
    ("shelve", "shelve", ["--source", APPROVAL]),
    ("withdraw", "withdraw", ["--source", APPROVAL]),
    ("ack", "ack", ["--source", "Lead chat deleted"]),
]


def spy(monkeypatch: pytest.MonkeyPatch, ctx: lifecycle.Context, function: str, command: str) -> list[str]:
    events: list[str] = []

    def step(_ctx: lifecycle.Context) -> dict[str, Any]:
        events.append("step")
        return {"schema": 1, "ok": True, "command": "queue-step", "state": "idle", "actions": []}

    def action(*_args: Any) -> dict[str, Any]:
        events.append(command)
        return lifecycle.result(command, ctx.issue)

    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", step)
    monkeypatch.setattr(lifecycle, function, action)
    return events


@pytest.mark.parametrize(("command", "function", "argv"), LEAD_COMMANDS)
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
    plan.write_text(json.dumps(PLAN))
    cli = load_cli("lead.py")
    assert cli.main(["--issue", str(lead.issue), command, *(arg.format(plan=plan) for arg in argv)]) == 0
    assert events == ["step", command]
    assert json.loads(capsys.readouterr().out)["queue_step"]["command"] == "queue-step"


@pytest.mark.parametrize(("command", "function", "argv"), ASSISTANT_COMMANDS)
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
    issue = world.issue(lane="Ready")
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
    ]
    if delegated:
        args += ["--authority", "delegated-assistant", "--delegation", APPROVAL]
    mark = len(world.gh.log)
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["state"] == "Ready"
    assert [name for name, _ in world.gh.log[mark:]] == ["comment", "add_label"]
    record = world.gh.records(issue)[-1]
    assert record["from"] == record["to"] == "Ready"
    assert record["approval"]["source"] == APPROVAL
    assert record["approval"]["authority"] == ("delegated-assistant" if delegated else "human")
    assert record["approval"]["revision"] == lifecycle.revision(world.gh.issues[issue].body)
    assert cli.main(args) == 0
    assert not json.loads(capsys.readouterr().out)["changed"]
    assert len(world.gh.records(issue)) == 1


def pending_dispatch(world: World) -> Lead:
    issue = world.issue()
    world.approve(issue)
    assert world.assistant("dispatch", issue, None)["ok"]
    repo = lead_checkout(world.objects, issue, world.gh.branches[DEFAULT_BRANCH])
    world.trees.append(Worktree(repo.top, repo.current_branch))
    repo.trees = list(world.trees)
    world.objects.config.pop(f"branch.{repo.current_branch}.{BINDING_KEY}", None)
    return Lead(world, issue, repo, f"agent-host-session://lead/{issue}")


@pytest.mark.parametrize("role", ["lead", "status.py"])
def test_immediate_status_waits_for_dispatch_binding_then_succeeds(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], role: str
) -> None:
    lead = pending_dispatch(world)
    elapsed = 0.0

    def sleep(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds
        if elapsed == 23:
            assert world.assistant("dispatch", lead.issue, lead.owner)["ok"]

    monkeypatch.setattr(lifecycle.time, "monotonic", lambda: elapsed)
    monkeypatch.setattr(lifecycle.time, "sleep", sleep)
    ctx = lead.ctx
    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: pytest.fail("status ran a queue step"))
    if role == "lead":
        cli = load_cli("lead.py")
        args = ["--issue", str(lead.issue), "status"]
    else:
        context_type = lifecycle.Context
        monkeypatch.setattr(
            lifecycle, "Context", lambda *args, **kwargs: context_type(*args, **kwargs) if kwargs else ctx
        )
        cli = load_cli("status.py")
        args = ["--issue", str(lead.issue), "--role", "lead"]
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["consistent"] and result["state"] == "Ready"
    assert result["allowed_commands"] == ["status", "start"]
    assert elapsed == 23 < lifecycle.DISPATCH_WAIT_SECONDS
    assert world.gh.records(lead.issue)[-1]["kind"] == "dispatch"
    assert lead.run("start")["ok"]


def test_status_readiness_wait_expires_at_the_exact_bound_without_writes(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = pending_dispatch(world)
    elapsed = 0.0

    def sleep(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds

    monkeypatch.setattr(lifecycle.time, "monotonic", lambda: elapsed)
    monkeypatch.setattr(lifecycle.time, "sleep", sleep)
    mark = len(world.gh.log)
    result = lead.cli("status")
    assert result["refusal"]["code"] == "wrong-context"
    assert "still pending" in result["refusal"]["reason"]
    assert elapsed == lifecycle.DISPATCH_WAIT_SECONDS == 46
    assert len(world.gh.log) == mark and not result["changed"]


def test_status_waits_between_receipt_checkpoint_and_binding_readback(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = pending_dispatch(world)
    assert world.assistant("dispatch", lead.issue, lead.owner)["ok"]
    world.objects.config.pop(f"branch.{lead.repo.current_branch}.{BINDING_KEY}")
    elapsed = 0.0

    def sleep(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds
        assert world.assistant("dispatch", lead.issue, lead.owner)["ok"]

    monkeypatch.setattr(lifecycle.time, "monotonic", lambda: elapsed)
    monkeypatch.setattr(lifecycle.time, "sleep", sleep)
    mark = len(world.gh.log)
    assert lead.cli("status")["ok"]
    assert elapsed == lifecycle.DISPATCH_POLL_SECONDS
    assert len(world.gh.log) == mark


@pytest.mark.parametrize("problem", ["different", "multiple", "old", "unapproved", "revision", "origin", "receipt"])
def test_status_never_waits_for_an_unrelated_or_invalid_dispatch(
    world: World, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    lead = pending_dispatch(world)
    key = f"branch.{lead.repo.current_branch}.{BINDING_KEY}"
    if problem == "different":
        world.objects.config[key] = ["999"]
    elif problem == "multiple":
        world.objects.config[key] = [str(lead.issue), str(lead.issue)]
    elif problem == "old":
        lead.repo.top = "/repo"
    elif problem == "unapproved":
        world.gh.comments_by_issue[lead.issue] = [
            c for c in world.gh.comments(lead.issue) if '"kind":"approval"' not in c.body
        ]
    elif problem == "revision":
        world.gh.issues[lead.issue].body += "changed\n"
    elif problem == "origin":
        lead.repo.remote = "https://github.com/elsewhere/elsewhere"
    else:
        assert world.assistant("dispatch", lead.issue, lead.owner)["ok"]
        world.objects.config.pop(key)
        lead.repo.current_branch = "agents/unrelated"
    monkeypatch.setattr(lifecycle.time, "sleep", lambda _seconds: pytest.fail("invalid dispatch waited"))
    assert lead.cli("status")["refusal"]["code"] == "wrong-context"


def test_start_never_waits_for_or_writes_its_own_dispatch_binding(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = pending_dispatch(world)
    monkeypatch.setattr(lifecycle.time, "sleep", lambda _seconds: pytest.fail("start waited"))
    mark = len(world.gh.log)
    assert lead.cli("start")["refusal"]["code"] == "wrong-context"
    assert len(world.gh.log) == mark


def test_real_commands_step_first_and_status_never_advances(world: World) -> None:
    first, second = queued(world)
    assert first.cli("status")["phase"] == "queued" and not in_ci(world)
    paused = second.cli("pause", "human pause", ASSISTANT_LINK)  # its step promoted the first PR before the pause
    assert paused["queue_step"]["state"] == "ci" and in_ci(world) == {first.pr}
    assert paused["pending"] == "release-then-pause" and lane(world, second) == "Merging"


def test_a_refused_role_context_runs_no_queue_step(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lead = world.lead()
    world.objects.config[f"branch.{lead.repo.current_branch}.{BINDING_KEY}"] = ["999"]
    monkeypatch.setattr(queue_step, "local_step", lambda _ctx: pytest.fail("a refused context ran a queue step"))
    value = lead.cli("pause", "r", ASSISTANT_LINK)
    assert value["refusal"]["code"] == "wrong-context" and "queue_step" not in value


def test_a_refused_queue_step_is_reported_and_never_blocks_the_action(world: World) -> None:
    lead = world.lead()
    world.gh.login = "someone-else"
    value = lead.cli("pause", "human pause", ASSISTANT_LINK)
    assert value["ok"] and value["state"] == "Needs input"
    assert value["queue_step"]["refusal"]["code"] == "wrong-context"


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


def test_watch_advances_its_pr_until_merged(world: World) -> None:
    lead = world.lead()
    lead.commit(src__watched_py="w\n")
    lead.push()
    assert lead.cli("proof-plan", PLAN, None)["ok"]
    assert lead.cli("proof-plan", None, RESULTS)["ok"]
    assert lead.cli("queue")["state"] == "Merging"
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Completed" and done["queue_steps"] <= 3
    assert world.gh.pulls[lead.pr].state == "merged" and world.gh.issues[lead.issue].state == "closed"


def test_watch_returns_when_its_pr_is_released(world: World) -> None:
    world.on_poll = lambda gh: gh.finish_active("failure")
    (lead,) = queued(world, 1)
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Running"
    release = next(r for r in reversed(world.gh.records(lead.issue)) if r["kind"] == "release")
    assert release["refusal"]["code"] == "ci-not-passed"


def test_watch_behind_another_pr_advances_the_holder_first(world: World) -> None:
    """Q2/Q5: the waiting Lead's own watch settles the older holder, then its own PR, in first-opened order."""
    first, second = queued(world)
    done = second.cli("watch")
    assert done["state"] == "Completed" and lane(world, first) == "Completed"
    merged = [detail[0] for name, detail in world.gh.log if name == "merge"]
    assert merged == [first.pr, second.pr]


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
    assert done["state"] == "Completed"
    window = queue_step.WAIT_SECONDS // queue_step.POLL_SECONDS
    # The promoting step has no run yet (one poll); then each wait ends after at most `window` polls.
    assert step_polls == [0, 1, 1 + window, 1 + 2 * window, 25]
    assert all(later - earlier >= queue_step.POLL_SECONDS for earlier, later in zip(polls, polls[1:], strict=False))


def test_watch_refuses_outside_merging(world: World) -> None:
    lead = world.lead()
    assert lead.cli("watch")["refusal"]["code"] == "illegal-transition"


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
    assert done["refusal"]["code"] == "wrong-context" and done["queue_steps"] == 1


def test_watch_returns_when_a_merge_freeze_holds_its_pr(world: World) -> None:
    (lead,) = queued(world, 1)
    world.gh.frozen = Freeze(999, "2026-11-09T00:00:00Z")
    done = lead.cli("watch")
    assert done["ok"] and done["state"] == "Merging" and done["queue_step"]["state"] == "frozen"


# AC-3: Q2/Q3 progress through any role's command, and adoption ---------------------------------------------------


def test_any_role_command_advances_the_queue_while_the_failed_lead_is_offline(world: World) -> None:
    first, second = queued(world)
    other = world.issue()
    assert assistant_validate(world, other)["queue_step"]["state"] == "ci" and in_ci(world) == {first.pr}
    world.gh.finish(first.pr, "failure")
    assert assistant_validate(world, other)["ok"]
    assert lane(world, first) == "Running" and in_ci(world) == {second.pr}
    world.gh.finish(second.pr)
    assert second.cli("status")["state"] == "Merging"  # status never advances
    assistant_validate(world, other)
    assert lane(world, second) == "Completed" and lane(world, first) == "Running"


def test_an_already_stamped_merging_pr_is_adopted_without_restamping(world: World) -> None:
    """A PR stamped before the local queue existed (no step ever ran) is promoted with its original stamp."""
    (lead,) = queued(world, 1)
    head = world.gh.pulls[lead.pr].head_sha
    stamp = world.gh.status_by_sha[head][QUEUE_CONTEXT]
    stamps = sum(1 for name, detail in world.gh.log if name == "status" and detail[1] == QUEUE_CONTEXT)
    assistant_validate(world, world.issue())
    assert in_ci(world) == {lead.pr} and world.gh.status_by_sha[head][QUEUE_CONTEXT] == stamp
    assert sum(1 for name, detail in world.gh.log if name == "status" and detail[1] == QUEUE_CONTEXT) == stamps
    world.gh.finish(lead.pr)
    assistant_validate(world, world.issue())
    assert lane(world, lead) == "Completed"


# AC-3: the host lock across processes ----------------------------------------------------------------------------

HOLDER = """
import os, sys, time
sys.path[:0] = sys.argv[1].split(os.pathsep)
from delivery.queue_step import host_lock
with host_lock(sys.argv[2]):
    with open(sys.argv[3], "a") as log:
        log.write(f"{os.getpid()} enter {time.monotonic()}\\n")
    print("held", flush=True)
    time.sleep(float(sys.argv[4]))
    with open(sys.argv[3], "a") as log:
        log.write(f"{os.getpid()} exit {time.monotonic()}\\n")
"""


def holder(lock_dir: Path, log: Path, seconds: float) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-c", HOLDER, CHILD_PATH, str(lock_dir), str(log), str(seconds)],
        stdout=subprocess.PIPE,
        text=True,
    )


def test_the_host_lock_serializes_contending_processes(tmp_path: Path) -> None:
    log = tmp_path / "log"
    children = [holder(tmp_path, log, 0.2) for _ in range(4)]
    for child in children:
        assert child.wait(timeout=CHILD_SECONDS) == 0
    events: dict[str, dict[str, float]] = {}
    for line in log.read_text().splitlines():
        pid, kind, moment = line.split()
        events.setdefault(pid, {})[kind] = float(moment)
    spans = sorted((times["enter"], times["exit"]) for times in events.values())
    assert len(spans) == 4
    assert all(earlier[1] <= later[0] for earlier, later in zip(spans, spans[1:], strict=False))


def test_the_os_releases_the_lock_of_a_killed_holder(tmp_path: Path) -> None:
    child = holder(tmp_path, tmp_path / "log", CHILD_SECONDS)
    assert child.stdout is not None and child.stdout.readline().strip() == "held"
    with (tmp_path / queue_step.LOCK_NAME).open("a") as handle:
        with pytest.raises(BlockingIOError):
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        child.send_signal(signal.SIGKILL)
        assert child.wait(timeout=CHILD_SECONDS) == -signal.SIGKILL
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


CRASHING_STEP = """
import os, pickle, signal, sys
sys.path[:0] = sys.argv[1].split(os.pathsep)
from delivery.queue_step import QueueStep, host_lock
from delivery_fakes import primary_checkout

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
with host_lock(sys.argv[2]), gh.stepping():
    QueueStep(gh, primary_checkout(objects), now=gh.tick).step()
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
        with (lock_dir / queue_step.LOCK_NAME).open("a") as handle:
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
            assert lead.cli("proof-plan", PLAN, None)["ok"]
            assert lead.cli("proof-plan", None, RESULTS)["ok"]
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
    assert all(outcome["state"] == "Completed" for outcome in outcomes.values()) and len(outcomes) == 4
    merges = [detail[0] for name, detail in fake.log if name == "merge"]
    assert sorted(merges) == sorted(lead.pr for lead in leads)
    for lead in leads:
        assert [r["kind"] for r in fake.records(lead.issue)].count("acceptance") == 1
    assert not fake.active_runs()

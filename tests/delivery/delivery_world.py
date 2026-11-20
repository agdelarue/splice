"""A delivery world over the in-memory GitHub: an Assistant in the primary checkout, Leads in linked worktrees and
the local queue step under a real host lock, with Q1 checked after every side effect.

Test modules load the `world` and `world_factory` fixtures with `pytest_plugins = ["delivery_fixtures"]`; a nested
conftest.py would shadow the suite's root `conftest` module."""

from __future__ import annotations

import itertools
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from delivery import lifecycle, queue_step
from delivery.github import Worktree
from delivery.queue_step import QueueStep, host_lock
from delivery_fakes import DEFAULT_BRANCH, FakeGitHub, FakeRepo, Objects, lead_checkout, primary_checkout

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

GATES = "AC-1 | required | Unit tests | fixtures | all pass | run link\nAC-2 | advisory | Review | diff | ok | note"


def contract_body(work: str = "Synthetic delivery.", gates: str = GATES) -> str:
    sections = (
        ("Work", work),
        ("Boundaries", "Synthetic fixtures only."),
        ("Verifiable outcome", "AC-1: fixtures pass."),
        ("Gates", gates),
        ("References and dependencies", "None."),
        ("PR target", DEFAULT_BRANCH),
        ("Native execution policy", "Native defaults."),
        ("Escalation", "Project Assistant."),
    )
    return "\n\n".join(f"### {label}\n{value}" for label, value in sections) + "\n"


PLAN = {
    "criteria": [
        {
            "id": "AC-1",
            "evaluator": "Unit tests",
            "subject": "fixtures",
            "pass_rule": "all pass",
            "evidence_required": "run link",
        }
    ],
    "commands": [{"command": "python3 -m pytest", "deadline": "10 min", "deadline_source": "last run took 4 min"}],
}
RESULTS = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": "own diff", "evidence": ["log://unit"]}]}
ASSISTANT_LINK = "agent-host-session://assistant"
APPROVAL = "agent-host-session://human/approval"


@dataclass
class Lead:
    world: World
    issue: int
    repo: FakeRepo
    owner: str

    @property
    def ctx(self) -> lifecycle.Context:
        return self.world.context(self.repo, self.issue, "lead")

    def run(self, command: str, *args: Any) -> dict[str, Any]:
        functions: dict[str, Callable[..., dict[str, Any]]] = {
            "status": lifecycle.status,
            "start": lifecycle.start,
            "proof-plan": lifecycle.proof_plan,
            "queue": lifecycle.queue,
            "pause": lifecycle.pause,
            "resume": lifecycle.resume,
            "complete": lifecycle.complete,
            "report": lifecycle.report,
        }
        ctx = self.ctx
        return lifecycle.execute(ctx, command, lambda: functions[command](ctx, *args))

    def cli(self, command: str, *args: Any) -> dict[str, Any]:
        """The command as lead.py runs it: one queue step first (watch runs its own), status read-only."""
        functions: dict[str, Callable[..., dict[str, Any]]] = {
            "status": lifecycle.status,
            "start": lifecycle.start,
            "proof-plan": lifecycle.proof_plan,
            "queue": lifecycle.queue,
            "pause": lifecycle.pause,
            "resume": lifecycle.resume,
            "complete": lifecycle.complete,
            "report": lifecycle.report,
        }
        ctx = self.ctx
        if command == "watch":
            return queue_step.run_command(
                ctx, command, lambda: queue_step.watch(ctx, sleep=self.world.sleep, clock=self.world.clock)
            )
        return queue_step.run_command(ctx, command, lambda: functions[command](ctx, *args))

    def commit(self, **files: str) -> str:
        return self.repo.edit(**files)

    def push(self) -> None:
        self.world.gh.push(self.repo.current_branch or "", self.repo.head)
        if str(self.issue) in self.world.gh.branches:
            self.world.gh.push(str(self.issue), self.repo.head)

    def prove(self, results: dict[str, Any] | None = None) -> None:
        assert self.run("proof-plan", PLAN, None)["ok"]
        assert self.run("proof-plan", None, results or RESULTS)["ok"]

    def deliver(self, **files: str) -> dict[str, Any]:
        """Implement, push, prove and queue."""
        self.commit(**(files or {f"src/issue_{self.issue}.py": "x = 1\n"}))
        self.push()
        self.prove()
        return self.run("queue")

    @property
    def pr(self) -> int:
        return next(p.number for p in self.world.gh.pulls.values() if self.issue in p.closing)


@dataclass
class World:
    objects: Objects
    gh: FakeGitHub
    lock_dir: Path
    ids: itertools.count[int] = field(default_factory=itertools.count)
    steps: list[dict[str, Any]] = field(default_factory=list)
    # Called on every watch poll; by default hosted CI finishes the running fast gate green.
    on_poll: Callable[[FakeGitHub], None] = field(default=lambda gh: gh.finish_active())

    def new_id(self) -> str:
        return str(uuid.UUID(int=next(self.ids) + 1))

    @contextmanager
    def locked(self) -> Iterator[None]:
        with host_lock(str(self.lock_dir)), self.gh.stepping():
            yield

    def clock(self) -> float:
        return float(self.gh.clock)

    def sleep(self, seconds: float) -> None:
        self.gh.tick(int(seconds))
        self.on_poll(self.gh)

    def context(self, repo: FakeRepo, issue: int, role: str) -> lifecycle.Context:
        repo.on_push = self.gh.push
        return lifecycle.Context(
            self.gh, repo, issue, role, now=self.gh.tick, new_id=self.new_id, queue_lock=self.locked
        )

    @property
    def assistant_repo(self) -> FakeRepo:
        return primary_checkout(self.objects, self.trees)

    trees: list[Worktree] = field(default_factory=lambda: [Worktree("/repo", DEFAULT_BRANCH)])

    def assistant(self, command: str, issue: int, *args: Any) -> dict[str, Any]:
        functions: dict[str, Callable[..., dict[str, Any]]] = {
            "status": lifecycle.status,
            "validate": lifecycle.validate,
            "approve": lifecycle.approve,
            "dispatch": lifecycle.dispatch,
            "amend": lifecycle.amend,
            "shelve": lifecycle.shelve,
            "withdraw": lifecycle.withdraw,
            "ack": lifecycle.ack,
        }
        ctx = self.context(self.assistant_repo, issue, "assistant")
        if command == "dispatch":
            owner, refresh = (*args, False)[:2]
            return lifecycle.execute(ctx, command, lambda: lifecycle.dispatch(ctx, owner, refresh, ASSISTANT_LINK))
        return lifecycle.execute(ctx, command, lambda: functions[command](ctx, *args))

    def issue(self, body: str | None = None, **extra: Any) -> int:
        return self.gh.add_issue(f"Synthetic issue {self.gh.number + 1}", body or contract_body(), **extra)

    def approve(self, issue: int) -> None:
        revision = lifecycle.revision(self.gh.issues[issue].body)
        assert self.assistant("validate", issue, None)["ok"]
        assert self.assistant("approve", issue, revision, APPROVAL, "human", None)["ok"]

    def dispatch(self, issue: int, branch: str | None = None, owner: str | None = None) -> Lead:
        assert self.assistant("dispatch", issue, None)["ok"]
        repo = lead_checkout(self.objects, issue, self.gh.branches[DEFAULT_BRANCH], branch)
        self.trees.append(Worktree(repo.top, repo.current_branch))
        repo.trees = list(self.trees)
        owner = owner or f"agent-host-session://lead/{issue}"
        assert self.assistant("dispatch", issue, owner)["ok"]
        self.gh.branches[repo.current_branch or ""] = repo.head
        return Lead(self, issue, repo, owner)

    def lead(self, body: str | None = None, **extra: Any) -> Lead:
        """An approved, dispatched and started Lead."""
        issue = self.issue(body, **extra)
        self.approve(issue)
        lead = self.dispatch(issue)
        assert lead.run("start")["ok"]
        return lead

    def step(self) -> dict[str, Any]:
        """One queue step, as any role CLI command runs it, from the primary checkout."""
        with self.locked():
            outcome = QueueStep(self.gh, self.assistant_repo, new_id=self.new_id, now=self.gh.tick).step()
        self.steps.append(outcome)
        return outcome


def one_at_a_time(gh: FakeGitHub) -> None:
    assert len(gh.authorized_ci()) <= 1, f"Q1 violated: authorized CI on {sorted(gh.authorized_ci())}"


def make_world(lock_dir: Path) -> World:
    objects = Objects()
    main = objects.commit((), {"README.md": "sample\n"})
    gh = FakeGitHub(objects, main)
    gh.after_write.append(one_at_a_time)
    return World(objects, gh, lock_dir)

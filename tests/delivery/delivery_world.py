"""A delivery world over the in-memory GitHub: an Assistant in the primary checkout, Leads in linked worktrees and
the local queue step under a real host lock, with Q1 checked after every side effect.

Test modules load the `world` and `world_factory` fixtures with `pytest_plugins = ["delivery_fixtures"]`; a nested
conftest.py would shadow the suite's root `conftest` module."""

from __future__ import annotations

import itertools
import json
import uuid
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from delivery import lifecycle, queue_step
from delivery.contract import WorkContract, parse_contract
from delivery.github import Comment, Settings, Worktree
from delivery.private_state import PrivateState
from delivery.publication import Locals
from delivery.queue_step import QueueStep
from delivery.usage import SessionUsage
from delivery_fakes import (
    DEFAULT_BRANCH,
    OWNER_LOGIN,
    REPO_URL,
    FakeGitHub,
    FakeIssue,
    FakePull,
    FakeRepo,
    Objects,
    file_lock,
    lead_checkout,
    primary_checkout,
    sample_config,
    sample_settings,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

# Legacy work-form gates, for contracts approved before the contract form.
GATES = "AC-1 | required | Unit tests | fixtures | all pass | run link\nAC-2 | advisory | Review | diff | ok | note"
# The default contract's criterion; its statement is the proof subject.
SUBJECT = "Fixtures pass; no specified behavior changes"
CRITERIA = (
    f"| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n| AC-1 | {SUBJECT} | hard: unit tests | run link |"
)
DECISION = "The additional human review passes"
DISPOSITION = "Confirm the exact disposition and verify nothing remains"
DISCARD_CRITERIA = (
    "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
    f"| AC-1 | {DECISION} | human: @{OWNER_LOGIN} | acceptance comment |\n"
    f"| AC-2 | {DISPOSITION} | hard: disposition | review and clean checkout |"
)
SHAPE_CRITERIA = (
    "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
    f"| AC-1 | The final spec diff on the proven head is accepted | human: @{OWNER_LOGIN} | acceptance comment |"
)
BOUNDARIES = (
    "**Decided:**\n- None\n\n**In scope:**\n- Synthetic fixtures only.\n\n**Out of scope:**\n- Everything else."
)
MODEL = "example-model-medium"
# The execution profiles a profiled world configures; the default world has none.
PROFILES = {
    "tiers": {
        "low": {"model": "example-model-low", "effort": None, "budget": {"minimum": 25, "maximum": 200}, "use": "x"},
        "medium": {"model": MODEL, "effort": None, "budget": {"minimum": 150, "maximum": 800}, "use": "y"},
        "high": {"model": "example-model-high", "effort": "high", "budget": {"minimum": 250, "maximum": 3500}},
    }
}
# A profiled contract's Tier and Budget; a hitl-decide needs Tier high.
PROFILE = "medium, 500"
HIGH = "high, 500"
LEGACY_PROFILE = (("Tier", "medium"), ("Model", MODEL), ("Budget (AI credits)", "500"))
SESSION = SessionUsage(
    model=MODEL,
    models_used={MODEL: 120.5},
    credits_used=120.5,
    model_calls=40,
    tokens={"input": 900_000, "cached_input": 800_000, "output": 20_000},
    active_min=35.25,
)


def contract_body(
    goal: str = "Synthetic delivery.",
    kind: str = "afk-deliver",
    criteria: str | None = None,
    profile: str | None = None,
    boundaries: str = BOUNDARIES,
    references: str = "None.",
) -> str:
    """A contract-form body, with a separate named review for the no-PR exploration fixture."""
    if kind == "hitl-explore" and boundaries == BOUNDARIES:
        boundaries += '\nExploration: {"topic":"review","limits":"Synthetic","endings":["keep-nothing"]}'
    if criteria is None:
        criteria = {"hitl-explore": DISCARD_CRITERIA, "hitl-spec": SHAPE_CRITERIA}.get(kind, CRITERIA)
    if profile is None:
        # Every contract declares Tier and Budget; `hitl-` Kinds are Tier high.
        profile = HIGH if kind.startswith("hitl-") else PROFILE
    sections = (
        ("Goal", goal),
        ("Kind", kind),
        ("Boundaries", boundaries),
        ("Acceptance criteria", criteria),
        ("References", references),
        *((("Tier and Budget", profile),) if profile else ()),
    )
    return "\n\n".join(f"### {label}\n{value}" for label, value in sections) + "\n"


def legacy_validation(body: str, default_branch: str | None = None, **_: Any) -> WorkContract:
    """What validation accepted before the contract form: the legacy work form."""
    return parse_contract(body, default_branch)


def legacy_body(
    work: str = "Synthetic delivery.",
    gates: str = GATES,
    outcome: str = "pull-request",
    profile: tuple[tuple[str, str], ...] = (),
    typed: tuple[tuple[str, str], ...] | None = None,
    mode: str | None = "AFK",
) -> str:
    """A legacy work-form body (`mode` None omits the Mode), as contracts approved before the contract form carry;
    `typed` replaces the Spec relation and its payload (by
    default `no-spec` with reason `refactor` for a pull-request Outcome, `none` with a question for an evidence
    Outcome)."""
    if typed is None:
        typed = (
            (("Spec relation", "none"), ("Questions to answer", "Does the synthetic fixture hold?"))
            if outcome == "evidence"
            else (("Spec relation", "no-spec"), ("No-spec reason", "refactor"))
        )
    sections = (
        ("Work", work),
        ("Outcome", outcome),
        *typed,
        ("Boundaries", "Synthetic fixtures only."),
        ("Verifiable outcome", "AC-1: fixtures pass."),
        ("Gates", gates),
        ("PR target", DEFAULT_BRANCH),
        *profile,
        *((("Mode", mode),) if mode is not None else ()),
        # Last, so tests that append text to the body change a free-text section.
        ("References and dependencies", "None."),
    )
    return "\n\n".join(f"### {label}\n{value}" for label, value in sections) + "\n"


# A keep-nothing exploration with a separate named human gate.
DISCARD = contract_body(kind="hitl-explore")
# Proof evidence a public record may carry: a run of this repository.
RUN_EVIDENCE = f"{REPO_URL}/actions/runs/1"
RESULTS = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": [RUN_EVIDENCE]}]}
LEGACY_RESULTS = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": "fixtures", "evidence": [RUN_EVIDENCE]}]}
ASSISTANT_LINK = "agent-host-session://assistant"
# The decision summary a Lead records for the human's answer, never their words.
ANSWER = {"summary": "The human decided to proceed with the own diff."}
# The human's words an earlier release quoted in its answer records.
LEGACY_QUOTE = "Proceed with the own diff."
# The reference of the notification message a Lead sent its Assistant before opening its native form.
NOTIFICATION = "message://lead-to-assistant/1"
# A decision the human gave in the Assistant's own chat, recorded by its decision summary.
APPROVAL = "session"
APPROVAL_SUMMARY = "The human approved this exact revision in chat."
# The synthetic workstation the publication check guards in these tests.
LOCAL = Locals(home="/home/tester", clone="/home/tester/clone", hostname="ws-test-01", user="tester")
LEARNING = {
    "category": "slow-or-flaky",
    "what": "The unit suite waited on a stub",
    "evidence": "python3 -m pytest tests/unit",
    "cost": "4 min",
    "fix": "Fake the stub",
    "fix_owner": "tests/delivery/delivery_world.py",
}


def _pause(
    ctx: lifecycle.Context,
    reason: str | None,
    next_actor: str | None,
    budget: dict[str, Any] | None = None,
    review: str | None = None,
    case: str | None = None,
) -> dict[str, Any]:
    """`pause` as plumbing: the case follows the extension given (otherwise `cannot-converge`). Tests of pause's own
    guards call `lifecycle.pause` directly."""
    if case is None:
        case = "budget-beyond-delegation" if budget is not None else "human-signoff" if review else "cannot-converge"
    return lifecycle.pause(ctx, reason, next_actor, budget, review, case)


def _approve(
    ctx: lifecycle.Context,
    contract: str | None,
    source: str | None,
    authority: str,
    delegation: str | None,
    reason: str | None = None,
    summary: str | None = None,
) -> dict[str, Any]:
    """`approve` as plumbing: a `session` approval states the default decision summary unless one is given."""
    if source == lifecycle.SESSION and summary is None:
        summary = APPROVAL_SUMMARY
    return lifecycle.approve(ctx, contract, source, authority, delegation, reason, summary)


def _resume(ctx: lifecycle.Context, contract: str | None, answer: dict[str, Any] | None = None) -> dict[str, Any]:
    """`resume` as plumbing: a test resuming with an answer gets the direct-human sequence first, as a Lead runs it
    (the notification report, then the human's answer from its own chat), unless already recorded. Tests of the
    ordering guards call `lifecycle.report`, `lifecycle.answer` and `lifecycle.resume` directly."""
    observed = lifecycle.observe(ctx.gh, ctx.issue)
    pause = observed.pause
    if answer is not None and pause is not None and not lifecycle.legacy(pause):
        if observed.notification(pause) is None:
            lifecycle.report(ctx, "Notified the Assistant before the form.", NOTIFICATION)
            observed = lifecycle.observe(ctx.gh, ctx.issue)
        if observed.response(pause) is None:
            evidence = []
            if "review" in pause.data:
                login = pause.data["review"]["login"]
                evidence = [c.url for c in ctx.gh.comments(ctx.issue) if c.author == login and c.id > pause.id]
            amended = observed.acknowledged != observed.revision or "budget" in pause.data
            lifecycle.answer(
                ctx,
                {
                    "summary": answer["summary"],
                    "amendment": "required" if amended else "none",
                    **({"evidence": evidence} if evidence else {}),
                },
            )
    return lifecycle.resume(ctx, contract)


def lead_route(ctx: lifecycle.Context) -> str:
    """The Lead chat route the Assistant recorded privately with `dispatch --lead`."""
    observed = lifecycle.observe(ctx.gh, ctx.issue)
    route = ctx.store.route(observed.lead_chat, ctx.issue, "lead")
    assert route is not None
    return route


LEAD_COMMANDS: dict[str, Callable[..., dict[str, Any]]] = {
    "status": lifecycle.status,
    "card": lifecycle.card,
    "start": lifecycle.start,
    "proof": lifecycle.proof,
    "queue": lifecycle.queue,
    "pause": _pause,
    # The answer file as `answer --answer FILE` reads it.
    "answer": lambda ctx, body: lifecycle.answer(ctx, lifecycle.answer_body(body)),
    "resume": _resume,
    "complete": lifecycle.complete,
    "report": lifecycle.report,
    "close": lifecycle.close,
}


@dataclass
class Lead:
    world: World
    issue: int
    repo: FakeRepo
    # The Lead chat link the Assistant records with `dispatch --lead`.
    owner: str
    token: str = ""

    @property
    def identity(self) -> str:
        """The owner on this Lead's checkpoints: the assignment ID its start recorded."""
        return str(lifecycle.observe(self.world.gh, self.issue).owner)

    @property
    def ctx(self) -> lifecycle.Context:
        return self.world.context(self.repo, self.issue, "lead")

    def run(self, command: str, *args: Any) -> dict[str, Any]:
        ctx = self.ctx
        args = (self.token,) if command == "start" and not args else args
        return lifecycle.execute(ctx, command, lambda: LEAD_COMMANDS[command](ctx, *args))

    def cli(self, command: str, *args: Any) -> dict[str, Any]:
        """The command as `splice.py lead` runs it: one queue step first (watch runs its own), status read-only."""
        ctx = self.ctx
        args = (self.token,) if command == "start" and not args else args
        if command == "watch":
            return queue_step.run_command(
                ctx, command, lambda: queue_step.watch(ctx, sleep=self.world.sleep, clock=self.world.clock)
            )
        return queue_step.run_command(ctx, command, lambda: LEAD_COMMANDS[command](ctx, *args))

    def close(self, entries: list[dict[str, str]] | None = None, summary: str = "Delivered.") -> dict[str, Any]:
        """Close a completed delivery: learnings (by default an explicit "no learnings"), usage and the report."""
        return self.cli("close", {"entries": entries or []}, {"summary": summary})

    def notify(self) -> dict[str, Any]:
        """Record the pause report attesting the notification already sent to the Assistant."""
        return self.run("report", "Notified the Assistant before the form.", NOTIFICATION)

    def respond(
        self, summary: str = "The human decided to go ahead.", amendment: str = "none", **extra: Any
    ) -> dict[str, Any]:
        """Record the decision summary of the human's answer from this Lead's own native form."""
        return self.run("answer", {"summary": summary, "amendment": amendment, **extra})

    def amended(self, body: str, summary: str = "The human decided to change the contract.") -> str:
        """While paused: the human's contract-changing answer from this Lead's form (after the notification report),
        then the Assistant's amendment citing that recorded answer. Returns the new revision."""
        observed = lifecycle.observe(self.world.gh, self.issue)
        pause = observed.pause
        assert pause is not None
        if observed.notification(pause) is None:
            assert self.notify()["ok"]
        if lifecycle.observe(self.world.gh, self.issue).response(pause) is None:
            assert self.respond(summary, "required")["ok"]
        response = lifecycle.observe(self.world.gh, self.issue).response(pause)
        assert response is not None
        old = lifecycle.revision(self.world.gh.issues[self.issue].body)
        amended = self.world.assistant("amend", self.issue, body, old, response.url)
        assert amended["ok"], amended
        return lifecycle.revision(body)

    def commit(self, **files: str) -> str:
        return self.repo.edit(**files)

    def push(self) -> None:
        self.world.gh.push(self.repo.current_branch or "", self.repo.head)
        if str(self.issue) in self.world.gh.branches:
            self.world.gh.push(str(self.issue), self.repo.head)

    def prove(self, results: dict[str, Any] | None = None) -> None:
        outcome = self.run("proof", results or RESULTS)
        assert outcome["ok"], outcome

    def discard_results(self, *evidence: str) -> dict[str, Any]:
        report = self.run("status")["proof_template"]
        review = report["exploration"]
        review["confirmation"].update(authority="human", summary="The person confirmed no work should be kept.")
        review["walkthrough"] = "No edits, decisions or failed checks remain."
        report["criteria"][1].update(verdict="pass", evidence=["Clean checkout and disposition reviewed"])
        if evidence:
            report["criteria"][0].update(verdict="pass", evidence=list(evidence))
        return report

    def prove_discard(self) -> str:
        """Confirm the ending, then obtain the separate human review from the named account."""
        revision = lifecycle.revision(self.world.gh.issues[self.issue].body)
        self.prove(self.discard_results())
        waiting = self.run("pause", "Human review of AC-1", ASSISTANT_LINK, None, "AC-1")
        assert waiting["ok"], waiting
        record = self.world.gh.comment(self.issue, "Independent check accepted.").url
        resumed = self.run("resume", revision, ANSWER)
        assert resumed["ok"], resumed
        self.prove(self.discard_results(record))
        return record

    def complete(self) -> dict[str, Any]:
        self.prove_discard()
        return self.run("complete", lifecycle.revision(self.world.gh.issues[self.issue].body))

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
    # What every Lead's session log reads as.
    session: SessionUsage = SESSION
    available: set[str] = field(default_factory=lambda: {row["model"] for row in PROFILES["tiers"].values()})
    # How the Lead's worktree's SPLICE differs from its pinned release (`lead proof` and `lead queue` refuse on any).
    splice_core: list[str] = field(default_factory=list)
    # The clone's private local state, shared by the Assistant and every Lead worktree, in a disposable directory.
    private: PrivateState | None = None

    def new_id(self) -> str:
        return str(uuid.UUID(int=next(self.ids) + 1))

    def resolved(self, reference: object, issue: int, kind: str) -> Any:
        """What a private reference stands for in this clone's private local state, or None."""
        assert self.private is not None
        return self.private.resolve(reference, issue, kind)

    def private_files(self) -> dict[str, Any]:
        """Every file of this clone's private local state, by name: what tests check holds no conversation copy."""
        assert self.private is not None
        directory = self.private.directory
        if not directory.exists():
            return {}
        return {path.name: json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))}

    @contextmanager
    def locked(self) -> Iterator[None]:
        with file_lock(str(self.lock_dir)), self.gh.stepping():
            yield

    def clock(self) -> float:
        return float(self.gh.clock)

    def sleep(self, seconds: float) -> None:
        self.gh.tick(int(seconds))
        self.on_poll(self.gh)

    def context(self, repo: FakeRepo, issue: int, role: str) -> lifecycle.Context:
        repo.on_push = self.gh.push
        repo.remote_branches, repo.remote_pulls = self.gh.branches, self.gh.pulls
        return lifecycle.Context(
            self.gh,
            repo,
            issue,
            role,
            now=self.gh.tick,
            new_id=self.new_id,
            queue_lock=self.locked,
            splice_core=lambda: list(self.splice_core),
            usage=(lambda: self.session) if role == "lead" else None,
            new_token=lambda: f"token-{next(self.ids)}",
            verify_model=self.available.__contains__,
            clock=self.clock,
            sleep=lambda seconds: self.gh.tick(int(seconds)) and None,
            private=self.private,
            local=LOCAL,
        )

    @property
    def assistant_repo(self) -> FakeRepo:
        repo = primary_checkout(self.objects, self.trees)
        repo.remote_branches, repo.remote_pulls = self.gh.branches, self.gh.pulls
        return repo

    trees: list[Worktree] = field(default_factory=lambda: [Worktree("/repo", DEFAULT_BRANCH)])

    def assistant(self, command: str, issue: int, *args: Any) -> dict[str, Any]:
        functions: dict[str, Callable[..., dict[str, Any]]] = {
            "status": lifecycle.status,
            "validate": lifecycle.validate,
            "approve": _approve,
            "dispatch": lifecycle.dispatch,
            "amend": lifecycle.amend,
            "shelve": lifecycle.shelve,
            "ack": lifecycle.ack,
        }
        ctx = self.context(self.assistant_repo, issue, "assistant")
        if command == "dispatch":
            # No argument (or None) reserves for ASSISTANT_LINK; a link records the created Lead chat.
            lead = args[0] if args else None
            assistant = None if lead else ASSISTANT_LINK
            return lifecycle.execute(ctx, command, lambda: lifecycle.dispatch(ctx, assistant, lead))
        return lifecycle.execute(ctx, command, lambda: functions[command](ctx, *args))

    def issue(self, body: str | None = None, **extra: Any) -> int:
        default = contract_body()
        return self.gh.add_issue(f"Synthetic issue {self.gh.number + 1}", body or default, **extra)

    def approve(self, issue: int, *, legacy: bool = False) -> None:
        """Validate and approve the current body. `legacy`: approve a legacy work-form body as an earlier kit version
        did, so it runs as a contract approved before the contract form."""
        revision = lifecycle.revision(self.gh.issues[issue].body)
        with patch.object(lifecycle, "validate_contract", legacy_validation) if legacy else nullcontext():
            assert self.assistant("validate", issue, None)["ok"]
            assert self.assistant("approve", issue, revision, APPROVAL, "human", None)["ok"]

    def dispatch(self, issue: int, branch: str | None = None, owner: str | None = None) -> Lead:
        """Reserve with a token, create the Lead in a fresh linked worktree and record its chat link."""
        reserved = self.assistant("dispatch", issue)
        assert reserved["ok"], reserved
        repo = lead_checkout(self.objects, issue, self.gh.branches[DEFAULT_BRANCH], branch)
        self.trees.append(Worktree(repo.top, repo.current_branch))
        repo.trees = list(self.trees)
        owner = owner or f"agent-host-session://lead/{issue}"
        assert self.assistant("dispatch", issue, owner)["ok"]
        self.gh.branches[repo.current_branch or ""] = repo.head
        return Lead(self, issue, repo, owner, reserved["token"])

    def lead(self, body: str | None = None, *, legacy: bool = False, **extra: Any) -> Lead:
        """An approved, dispatched and started Lead (`legacy`: on a contract approved in the legacy work form)."""
        issue = self.issue(body, **extra)
        self.approve(issue, legacy=legacy)
        lead = self.dispatch(issue)
        started = lead.run("start")
        assert started["ok"], started
        return lead

    def step(self) -> dict[str, Any]:
        """One queue step, as any role CLI command runs it, from the primary checkout."""
        with self.locked():
            outcome = QueueStep(self.gh, self.assistant_repo, new_id=self.new_id, now=self.gh.tick).step()
        self.steps.append(outcome)
        return outcome


def legacy_pause_answered(world: World, lead: Lead, source: str) -> str:
    """A pause toward the Assistant and its answer from `source`, as an earlier release wrote them (no intervention,
    no event), while the Lead stays Working; returns the pause's link."""
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    common = {"issue": lead.issue, "actor": "lead", "owner": lead.identity, "contract": revision}
    pause = lifecycle.new_record(
        "pause",
        **common,
        source="Working",
        target="Input needed",
        operation=world.new_id(),
        reason="question",
        next_actor=lifecycle.observe(world.gh, lead.issue).assistant_for(),
    )
    url = world.gh.comment(lead.issue, lifecycle.format_record(pause)).url
    answer = lifecycle.new_record(
        "answer",
        **common,
        source="Input needed",
        target="Working",
        operation=world.new_id(),
        evidence=[url],
        answer={"revision": revision, "source": source, "quote": LEGACY_QUOTE},
        affected=[],
    )
    world.gh.comment(lead.issue, lifecycle.format_record(answer))
    return url


def one_at_a_time(gh: FakeGitHub) -> None:
    assert len(gh.authorized_ci()) <= 1, f"Q1 violated: authorized CI on {sorted(gh.authorized_ci())}"


def profiled_settings() -> Settings:
    """Settings of a repository that configures execution profiles."""
    return sample_settings(sample_config(executionProfiles=PROFILES))


def make_world(lock_dir: Path, settings: Settings | None = None) -> World:
    objects = Objects()
    main = objects.commit((), {"README.md": "sample\n"})
    gh = FakeGitHub(objects, main, settings)
    gh.after_write.append(one_at_a_time)
    return World(objects, gh, lock_dir, private=PrivateState(lock_dir / "private", inside=lambda _path: False))


# Delivery histories SPLICE 0.36.0's own engine wrote over its own fakes (tests/fixtures/release-0.36.0/generate.py).
PREVIOUS_RELEASE = Path(__file__).resolve().parents[1] / "fixtures/release-0.36.0/records.json"


def previous_release(lock_dir: Path, scenario: str) -> tuple[World, Lead]:
    """A profiled world continuing a scenario where 0.36.0 left it, with the Lead in its recorded worktree and an
    empty private local state: 0.36.0 kept nothing private."""
    data = json.loads(PREVIOUS_RELEASE.read_text())
    assert data["release"] == "0.36.0"
    state = data["scenarios"][scenario]
    world = make_world(lock_dir, profiled_settings())
    gh, objects = world.gh, world.objects
    objects.commits.update({sha: (tuple(parents), files) for sha, (parents, files) in state["commits"].items()})
    objects.config.update(state["config"])
    gh.branches = dict(state["branches"])
    gh.issues = {i["number"]: FakeIssue(**{**i, "labels": set(i["labels"])}) for i in state["issues"]}
    gh.pulls = {p["number"]: FakePull(**{**p, "labels": set(p["labels"])}) for p in state["pulls"]}
    gh.comments_by_issue = {int(n): [Comment(**c) for c in items] for n, items in state["comments"].items()}
    gh.fields = {int(n): values for n, values in state["fields"].items()}
    gh.number, gh.comment_id, gh.clock = state["number"], state["comment_id"], state["clock"]
    issue = int(state["issue"])
    repo = lead_checkout(objects, issue, gh.branches.get(f"agents/issue-{issue}", gh.branches[DEFAULT_BRANCH]))
    world.trees.append(Worktree(repo.top, repo.current_branch))
    repo.trees = list(world.trees)
    return world, Lead(world, issue, repo, state["lead_chat"])

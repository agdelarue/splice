"""In-memory GitHub and Git for delivery-lifecycle tests: issues, checkpoints, lanes, PRs, statuses and CI runs.

The fake models the GitHub behaviours the queue relies on: ready-for-review starts a PR CI run for the exact head
(draft events start none), a push to a non-draft PR starts a run and cancels older ones of that PR, cancellation can
lag, merges auto-close closing issues. Every actor is the human's own account, as with the local CLI queue; runs
started while a queue step holds the lock are recorded as the queue's authorized runs. Every write is logged; tests
can crash after any write and check invariants after every side effect.
"""

from __future__ import annotations

import copy
import fcntl
import hashlib
import re
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from delivery import common as splice_common
from delivery.github import (
    LANES,
    Comment,
    Freeze,
    Issue,
    Job,
    MergeConflictError,
    Pull,
    Run,
    Runner,
    Settings,
    Status,
    UnavailableError,
    Worktree,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

REPOSITORY = "example-owner/example-repo"
REPO_URL = f"https://github.com/{REPOSITORY}"
OWNER_LOGIN = "example-owner"
# Not "main", so every default-branch read and write is proven to come from configuration.
DEFAULT_BRANCH = "trunk"


def sample_config(**overrides: Any) -> dict[str, Any]:
    """The kit's default configuration with a resolved delivery Project, as the setup project step records it."""
    config = copy.deepcopy(splice_common.DEFAULTS)
    config["defaultBranch"] = DEFAULT_BRANCH
    config["project"] = {
        "owner": OWNER_LOGIN,
        "number": 1,
        "id": "PVT_project",
        "url": f"https://github.com/users/{OWNER_LOGIN}/projects/1",
        "statusField": {
            "id": "PVTSSF_status",
            "options": {lane: f"option-{index}" for index, lane in enumerate(LANES)},
        },
    }
    config.update(overrides)
    return config


def sample_settings(config: dict[str, Any] | None = None) -> Settings:
    return Settings.from_config(config or sample_config(), REPOSITORY)


SETTINGS = sample_settings()
QUEUE_CONTEXT, SLOT_CONTEXT, PREMERGE_CONTEXT = SETTINGS.queue_context, SETTINGS.slot_context, SETTINGS.premerge_context
QUEUE_LABEL, READY_LABEL, TAKEN_LABEL = SETTINGS.queue_label, SETTINGS.ready_label, SETTINGS.taken_label
BINDING_KEY = SETTINGS.binding_key


class Objects:
    """A tiny commit graph: each commit maps paths to contents; merges are honest three-way merges."""

    def __init__(self) -> None:
        self.commits: dict[str, tuple[tuple[str, ...], dict[str, str]]] = {}
        self.config: dict[str, list[str]] = {}

    def commit(self, parents: tuple[str, ...], files: dict[str, str]) -> str:
        digest = hashlib.sha1(repr((parents, sorted(files.items()))).encode()).hexdigest()
        self.commits[digest] = (parents, dict(files))
        return digest

    def files(self, sha: str) -> dict[str, str]:
        return dict(self.commits[sha][1])

    def ancestors(self, sha: str) -> list[str]:
        seen: list[str] = []
        queue = [sha]
        while queue:
            current = queue.pop(0)
            if current in seen:
                continue
            seen.append(current)
            queue.extend(self.commits[current][0])
        return seen

    def merge_base(self, first: str, second: str) -> str | None:
        mine = set(self.ancestors(first))
        return next((sha for sha in self.ancestors(second) if sha in mine), None)

    def merged(self, first: str, second: str) -> dict[str, str] | None:
        base = self.merge_base(first, second)
        base_files = self.files(base) if base else {}
        ours, theirs = self.files(first), self.files(second)
        result: dict[str, str] = {}
        for path in set(base_files) | set(ours) | set(theirs):
            old, a, b = base_files.get(path), ours.get(path), theirs.get(path)
            if a == b:
                value = a
            elif a == old:
                value = b
            elif b == old:
                value = a
            else:
                return None
            if value is not None:
                result[path] = value
        return result

    def tree(self, files: dict[str, str]) -> str:
        return hashlib.sha1(repr(sorted(files.items())).encode()).hexdigest()


@dataclass
class FakeRepo:
    """One checkout (primary or linked worktree) over shared objects and common config."""

    objects: Objects
    top: str
    gitdir: str
    common: str = "/repo/.git"
    trees: list[Worktree] = field(default_factory=list)
    current_branch: str | None = None
    head: str = ""
    is_dirty: bool = False
    remote: str = f"{REPO_URL}.git"
    fetched: list[tuple[str, ...]] = field(default_factory=list)
    remote_branches: dict[str, str] = field(default_factory=dict)
    # GitHub's `refs/pull/<number>/head`, kept after merge: the PR's last head.
    remote_pulls: dict[int, Any] = field(default_factory=dict)
    fetched_head: str = ""
    on_push: Callable[[str, str], None] | None = None

    def toplevel(self) -> str:
        return self.top

    def git_dir(self) -> str:
        return self.gitdir

    def common_dir(self) -> str:
        return self.common

    def worktrees(self) -> list[Worktree]:
        return list(self.trees)

    def branch(self) -> str | None:
        return self.current_branch

    def config_values(self, key: str) -> list[str]:
        return list(self.objects.config.get(key, []))

    def set_config(self, key: str, value: str, *, cwd: str | None = None) -> None:
        del cwd
        self.objects.config[key] = [value]

    def remote_url(self) -> str:
        return self.remote

    def dirty(self) -> bool:
        return self.is_dirty

    def ignored(self, paths: tuple[str, ...]) -> bool:
        return False

    def rev_parse(self, ref: str) -> str:
        if ref == "FETCH_HEAD":
            return self.fetched_head
        return self.head if ref == "HEAD" else ref

    def fetch(self, *refs: str) -> None:
        self.fetched.append(refs)
        for ref in refs:
            if ref.startswith("refs/heads/"):
                branch = ref.removeprefix("refs/heads/")
                if branch not in self.remote_branches:
                    raise UnavailableError(f"couldn't find remote ref {ref}")
                self.fetched_head = self.remote_branches[branch]
            elif (match := re.fullmatch(r"refs/pull/([0-9]+)/head", ref)) is not None:
                if int(match[1]) not in self.remote_pulls:
                    raise UnavailableError(f"couldn't find remote ref {ref}")
                self.fetched_head = self.remote_pulls[int(match[1])].head_sha

    def fast_forward(self, commit: str) -> None:
        self.head = self.rev_parse(commit)

    def push(self, branch: str) -> None:
        assert self.on_push is not None
        self.on_push(branch, self.head)

    def merge_base(self, first: str, second: str) -> str | None:
        return self.objects.merge_base(self.rev_parse(first), self.rev_parse(second))

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return ancestor in self.objects.ancestors(descendant)

    def parents(self, sha: str) -> tuple[str, ...]:
        return self.objects.commits[sha][0]

    def publication_commits(self, base: str, head: str) -> list[str]:
        previous = set(self.objects.ancestors(base))
        return [sha for sha in reversed(self.objects.ancestors(head)) if sha not in previous]

    def commit_message(self, sha: str) -> str:
        return "Synthetic publication"

    def blob(self, sha: str, path: str) -> bytes:
        return self.objects.files(sha)[path].encode()

    def last_change(self, sha: str, path: str) -> str:
        while self.parents(sha):
            parent = self.parents(sha)[0]
            if self.files(sha, (path,)) != self.files(parent, (path,)):
                break
            sha = parent
        return sha

    def tree(self, sha: str) -> str:
        return self.objects.tree(self.objects.files(sha))

    def merge_tree(self, first: str, second: str) -> str | None:
        files = self.objects.merged(first, second)
        return None if files is None else self.objects.tree(files)

    def changed_paths(self, base: str, tip: str | None) -> list[str]:
        old, new = self.objects.files(base), self.objects.files(tip or self.head)
        return sorted(path for path in set(old) | set(new) if old.get(path) != new.get(path))

    def diff_digest(self, base: str, tip: str) -> str:
        old, new = self.objects.files(base), self.objects.files(tip)
        changes = sorted((p, old.get(p), new.get(p)) for p in set(old) | set(new) if old.get(p) != new.get(p))
        return "sha256:" + hashlib.sha256(repr(changes).encode()).hexdigest()

    def files(self, sha: str, paths: tuple[str, ...] = ()) -> dict[str, str]:
        content = self.objects.files(self.rev_parse(sha))
        if not paths:
            return content
        return {p: v for p, v in content.items() if any(p == q or p.startswith(q.rstrip("/") + "/") for q in paths)}

    # Test helpers: commit in this worktree, and merge the default branch into it like `git merge origin/trunk`.
    def edit(self, **files: str) -> str:
        content = self.objects.files(self.head)
        content.update({path.replace("__", "/"): value for path, value in files.items()})
        self.head = self.objects.commit((self.head,), content)
        return self.head

    def merge_main(self, main: str) -> str:
        files = self.objects.merged(self.head, main)
        assert files is not None, "conflicting main merge"
        self.head = self.objects.commit((self.head, main), files)
        return self.head


@dataclass
class FakeIssue:
    number: int
    title: str
    body: str
    state: str = "open"
    labels: set[str] = field(default_factory=set)
    lane: str | None = None
    blocked_by: tuple[int, ...] = ()
    reason: str | None = None
    has_item: bool = True
    sub_issues: tuple[int, ...] = ()
    milestone: str | None = None


@dataclass
class FakePull:
    number: int
    head_ref: str
    head_sha: str
    title: str
    body: str
    created_at: str
    draft: bool = True
    state: str = "open"
    labels: set[str] = field(default_factory=set)
    closing: tuple[int, ...] = ()
    merge_commit: str | None = None
    base_ref: str = DEFAULT_BRANCH


class FakeGitHub:
    """Implements the engine's GitHub protocol in memory."""

    def __init__(self, objects: Objects, main: str, settings: Settings | None = None) -> None:
        self.settings = settings or sample_settings()
        self.objects = objects
        self.branches: dict[str, str] = {DEFAULT_BRANCH: main}
        self.issues: dict[int, FakeIssue] = {}
        self.pulls: dict[int, FakePull] = {}
        self.comments_by_issue: dict[int, list[Comment]] = {}
        self.status_by_sha: dict[str, dict[str, Status]] = {}
        self.run_list: list[Run] = []
        # The workflow file PR CI runs start under: another file simulates a rename transition or another workflow.
        self.ci_path = self.settings.pr_workflow.path
        self.failures: set[int] = set()
        self.frozen: Freeze | None = None
        self.number = 400
        self.comment_id = 1000
        self.run_id = 9000
        self.clock = 0
        self.author = OWNER_LOGIN
        self.login = OWNER_LOGIN
        self.in_step = False
        self.queue_runs: set[int] = set()
        self.cancel_lag = False
        # GitHub's "Automatically delete head branches": a merge deletes the PR's head branch.
        self.delete_branch_on_merge = False
        self.lagging: set[int] = set()
        self.log: list[tuple[str, Any]] = []
        self.crash_after: int | None = None
        self.unavailable_reads: set[str] = set()
        self.after_write: list[Callable[[FakeGitHub], None]] = []
        self.no_ci: set[int] = set()  # PRs for which GitHub creates no run (skip marker, dropped event)
        self.job_list: dict[tuple[int, int], list[Job]] = {}  # (run, attempt) -> jobs; none recorded by default
        self.runner_list: list[Runner] = []  # registered self-hosted runners; none by default
        self.fields: dict[int, dict[str, str | float]] = {}  # issue -> Project field values other than Status
        # The configured Project's custom field names; None means every field a usage record mirrors exists.
        self.project_field_names: set[str] | None = None
        # The delivery Project's visibility: private by default; None makes it unreadable.
        self.project_is_public: bool | None = False

    # Helpers ------------------------------------------------------------------------------------------------

    def tick(self, seconds: int = 1) -> str:
        self.clock += seconds
        moment = datetime(2026, 11, 9, tzinfo=UTC) + timedelta(seconds=self.clock)
        return moment.isoformat().replace("+00:00", "Z")

    def next_number(self) -> int:
        self.number += 1
        return self.number

    @contextmanager
    def acting(self, author: str) -> Iterator[None]:
        previous, self.author = self.author, author
        try:
            yield
        finally:
            self.author = previous

    @contextmanager
    def stepping(self) -> Iterator[None]:
        """A queue step holding the host lock: the runs it starts are the queue's authorized runs."""
        assert not self.in_step, "two queue steps overlapped"
        self.in_step = True
        try:
            yield
        finally:
            self.in_step = False

    def wrote(self, name: str, detail: Any) -> None:
        self.log.append((name, detail))
        for check in self.after_write:
            check(self)
        if self.crash_after is not None:
            self.crash_after -= 1
            if self.crash_after < 0:
                self.crash_after = None
                raise UnavailableError(f"injected crash after {name}")

    def read(self, name: str) -> None:
        if name in self.unavailable_reads:
            raise UnavailableError(f"injected unavailable read: {name}")

    def add_issue(self, title: str, body: str, *, lane: str | None = "Draft", **extra: Any) -> int:
        number = self.next_number()
        self.issues[number] = FakeIssue(number, title, body, lane=lane, **extra)
        self.comments_by_issue[number] = []
        return number

    def push(self, branch: str, sha: str) -> None:
        """A user push: a non-draft PR on this branch starts an (unauthorized) run and cancels its older runs."""
        self.branches[branch] = sha
        for pull in self.pulls.values():
            if pull.head_ref == branch and pull.state == "open":
                pull.head_sha = sha
                if not pull.draft:
                    self.start_run(pull, self.author)
        self.wrote("push", (branch, sha))

    def start_run(self, pull: FakePull, actor: str) -> Run | None:
        if pull.number in self.no_ci:
            return None
        for index, run in enumerate(self.run_list):
            if run.pr == pull.number and run.status != "completed":
                self.run_list[index] = replace(run, status="completed", conclusion="cancelled")
        self.run_id += 1
        run = Run(
            id=self.run_id,
            url=f"{REPO_URL}/actions/runs/{self.run_id}",
            head_sha=pull.head_sha,
            status="in_progress",
            conclusion=None,
            actor=actor,
            event="pull_request",
            path=self.ci_path,
            title=f"#{pull.head_ref} · PR {pull.number} · {pull.head_sha}/{self.branches[DEFAULT_BRANCH]}",
            pr=pull.number,
            created_at=self.tick(),
        )
        self.run_list.append(run)
        if self.in_step:
            self.queue_runs.add(run.id)
        return run

    def finish(self, pr: int, conclusion: str = "success", *, gate: str | None = None) -> Run:
        """Complete the PR's latest unfinished run."""
        index = max(i for i, run in enumerate(self.run_list) if run.pr == pr and run.status != "completed")
        run = replace(
            self.run_list[index],
            status="completed",
            conclusion=conclusion,
            gate=gate if gate is not None else ("success" if conclusion == "success" else "failure"),
        )
        self.run_list[index] = run
        return run

    def host_outage(self, pr: int, *labels: str, claimed: bool = False) -> Run:
        """GitHub cancels the PR's latest unfinished run after its jobs waited unclaimed (or, `claimed`, after a
        runner had taken one of them); a GitHub-hosted job succeeded."""
        index = max(i for i, run in enumerate(self.run_list) if run.pr == pr and run.status != "completed")
        run = replace(self.run_list[index], status="completed", conclusion="cancelled", gate="cancelled")
        self.run_list[index] = run
        scope = Job("scope", "completed", "success", "GitHub Actions 1", frozenset({"ubuntu-latest"}), run.created_at)
        tests = Job("test", "completed", "cancelled", "runner-1" if claimed else "", frozenset(labels), run.created_at)
        self.job_list[(run.id, run.attempt)] = [scope, tests]
        return run

    def runner_back(self, run_id: int) -> None:
        """The host returns: a runner claims the rerun's waiting jobs."""
        index = next(i for i, run in enumerate(self.run_list) if run.id == run_id)
        run = self.run_list[index] = replace(self.run_list[index], status="in_progress")
        key = (run.id, run.attempt)
        self.job_list[key] = [replace(job, status="in_progress", runner="runner-1") for job in self.job_list[key]]
        self.runner_list = [replace(runner, online=True) for runner in self.runner_list]

    def settle_cancellations(self) -> None:
        for index, run in enumerate(self.run_list):
            if run.id in self.lagging:
                self.run_list[index] = replace(run, status="completed", conclusion="cancelled")
        self.lagging.clear()

    def advance_main(self, **files: str) -> str:
        main = self.branches[DEFAULT_BRANCH]
        content = self.objects.files(main)
        content.update({path.replace("__", "/"): value for path, value in files.items()})
        self.branches[DEFAULT_BRANCH] = self.objects.commit((main,), content)
        return self.branches[DEFAULT_BRANCH]

    def pull_paths(self, pull: FakePull) -> list[str]:
        base = self.objects.merge_base(self.branches[DEFAULT_BRANCH], pull.head_sha)
        old = self.objects.files(base) if base else {}
        new = self.objects.files(pull.head_sha)
        return sorted(p for p in set(old) | set(new) if old.get(p) != new.get(p))

    def records(self, issue: int) -> list[dict[str, Any]]:
        import json

        return [
            json.loads(comment.body.split("```json\n", 1)[1].rsplit("\n```", 1)[0])
            for comment in self.comments_by_issue[issue]
            if comment.body.startswith("<!-- splice-delivery:v1 -->")
        ]

    def authorized_ci(self) -> set[int]:
        return {run.pr for run in self.run_list if run.status != "completed" and run.id in self.queue_runs and run.pr}

    def finish_active(self, conclusion: str = "success") -> None:
        """Complete every unfinished PR CI run, as hosted CI eventually does."""
        for pr in {run.pr for run in self.run_list if run.status != "completed" and run.pr}:
            self.finish(pr, conclusion)

    # Reads --------------------------------------------------------------------------------------------------

    def viewer(self) -> str:
        self.read("viewer")
        return self.login

    def issue(self, number: int) -> Issue:
        self.read("issue")
        item = self.issues[number]
        return Issue(
            item.number,
            f"{REPO_URL}/issues/{number}",
            item.title,
            item.body,
            item.state,
            frozenset(item.labels),
            item.lane,
            tuple(n for n in item.blocked_by if self.issues.get(n, FakeIssue(0, "", "")).state == "open"),
            item.reason,
            item.has_item,
            tuple((n, self.issues[n].state, self.issues[n].reason) for n in item.sub_issues),
            item.milestone,
        )

    def open_issue_bodies(self) -> list[tuple[int, str]]:
        self.read("open_issue_bodies")
        return [(item.number, item.body) for item in self.issues.values() if item.state == "open"]

    def comments(self, number: int) -> list[Comment]:
        self.read("comments")
        return list(self.comments_by_issue[number])

    def _pull(self, item: FakePull) -> Pull:
        return Pull(
            item.number,
            f"{REPO_URL}/pull/{item.number}",
            item.state,
            item.draft,
            item.head_ref,
            item.head_sha,
            item.base_ref,
            item.created_at,
            frozenset(item.labels),
            item.closing,
            item.body,
            item.merge_commit,
        )

    def open_pulls(self) -> list[Pull]:
        self.read("open_pulls")
        return [self._pull(item) for item in self.pulls.values() if item.state == "open"]

    def pull(self, number: int) -> Pull:
        self.read("pull")
        return self._pull(self.pulls[number])

    def branch_pulls(self, branch: str) -> list[Pull]:
        return [self._pull(item) for item in self.pulls.values() if item.head_ref == branch]

    def pull_files(self, number: int) -> list[str]:
        return self.pull_paths(self.pulls[number])

    def pull_commits(self, number: int) -> set[str]:
        self.read("pull_commits")
        pull = self.pull(number)
        base = self.objects.commits[pull.merge_commit][0][0] if pull.merge_commit else self.main_sha()
        return set(self.objects.ancestors(pull.head_sha)) - set(self.objects.ancestors(base))

    def integrated_pull(self, sha: str) -> Pull | None:
        return next((self.pull(pr.number) for pr in self.pulls.values() if pr.merge_commit == sha), None)

    def statuses(self, sha: str) -> dict[str, Status]:
        self.read("statuses")
        return dict(self.status_by_sha.get(sha, {}))

    def runs(self, sha: str) -> list[Run]:
        self.read("runs")
        return [run for run in self.run_list if run.head_sha == sha]

    def run(self, run_id: int) -> Run:
        self.read("runs")
        return next(run for run in self.run_list if run.id == run_id)

    def active_runs(self) -> list[Run]:
        self.read("runs")
        return [run for run in self.run_list if run.status != "completed"]

    def jobs(self, run_id: int, attempt: int) -> list[Job]:
        self.read("jobs")
        return list(self.job_list.get((run_id, attempt), []))

    def runners(self) -> list[Runner]:
        self.read("runners")
        return list(self.runner_list)

    def runner_failures(self) -> list[tuple[int, str]]:
        self.read("issues")
        label = self.settings.runner_failure_label
        return sorted(
            (number, item.body) for number, item in self.issues.items() if item.state == "open" and label in item.labels
        )

    def main_sha(self) -> str:
        return self.branches[DEFAULT_BRANCH]

    def branch_head(self, branch: str) -> str | None:
        return self.branches.get(branch)

    def commit_tree(self, sha: str) -> str:
        return self.objects.tree(self.objects.files(sha))

    def lane_issues(self, lane: str) -> list[int]:
        self.read("lanes")
        return [number for number, item in self.issues.items() if item.lane == lane]

    def failure_issues(self) -> set[int]:
        return {n for n in self.failures if self.issues.get(n) is None or self.issues[n].state == "open"}

    def freeze(self) -> Freeze | None:
        return self.frozen

    # Writes -------------------------------------------------------------------------------------------------

    def comment(self, number: int, body: str) -> Comment:
        self.comment_id += 1
        comment = Comment(
            self.comment_id,
            f"{REPO_URL}/issues/{number}#issuecomment-{self.comment_id}",
            body,
            self.author,
            self.tick(),
        )
        self.comments_by_issue[number].append(comment)
        self.wrote("comment", (number, self.comment_id))
        return comment

    def edit_body(self, number: int, body: str) -> None:
        self.issues[number].body = body
        self.wrote("edit_body", number)

    def set_lane(self, number: int, lane: str) -> None:
        self.issues[number].lane = lane
        self.wrote("lane", (number, lane))

    def add_to_project(self, number: int) -> None:
        self.issues[number].has_item = True
        self.wrote("add_to_project", number)

    def add_label(self, number: int, label: str) -> None:
        target = self.pulls.get(number) or self.issues[number]
        target.labels.add(label)
        self.wrote("add_label", (number, label))

    def remove_label(self, number: int, label: str) -> None:
        target = self.pulls.get(number) or self.issues[number]
        target.labels.discard(label)
        self.wrote("remove_label", (number, label))

    def set_status(self, sha: str, context: str, state: str, description: str, target_url: str) -> None:
        self.status_by_sha.setdefault(sha, {})[context] = Status(
            context, state, description, target_url, self.author, self.tick()
        )
        self.wrote("status", (sha, context, state))

    def create_pull(self, branch: str, title: str, body: str) -> Pull:
        number = self.next_number()
        closing = tuple(int(n) for n in re.findall(r"(?im)^closes #(\d+)", body))
        self.pulls[number] = FakePull(number, branch, self.branches[branch], title, body, self.tick(), closing=closing)
        self.wrote("create_pull", number)
        return self.pull(number)

    def set_draft(self, number: int, draft: bool) -> None:
        pull = self.pulls[number]
        was = pull.draft
        pull.draft = draft
        if was and not draft:
            self.start_run(pull, self.author)
        self.wrote("draft" if draft else "ready", number)

    def cancel_run(self, run_id: int) -> None:
        for index, run in enumerate(self.run_list):
            if run.id == run_id and run.status != "completed":
                if self.cancel_lag:
                    self.lagging.add(run_id)
                else:
                    self.run_list[index] = replace(run, status="completed", conclusion="cancelled")
        self.wrote("cancel", run_id)

    def rerun(self, run_id: int) -> None:
        """Every job of the completed run again as its next attempt, queued until a runner claims it."""
        index = next(i for i, run in enumerate(self.run_list) if run.id == run_id)
        run = self.run_list[index]
        if run.status != "completed":
            raise UnavailableError("the run is still in progress")
        attempt = run.attempt + 1
        self.run_list[index] = replace(run, status="queued", conclusion=None, gate=None, attempt=attempt)
        self.job_list[(run_id, attempt)] = [
            replace(job, status="queued", conclusion=None, runner="", created_at=self.tick())
            for job in self.job_list.get((run_id, run.attempt), [])
        ]
        self.wrote("rerun", (run_id, attempt))

    def create_issue(self, title: str, body: str, label: str | None = None) -> int:
        number = self.add_issue(title, body, lane=None, labels={label} if label else set(), has_item=False)
        self.wrote("create_issue", number)
        return number

    def update_branch(self, number: int, expected_head: str) -> str:
        pull = self.pulls[number]
        if pull.head_sha != expected_head:
            raise UnavailableError("head moved")
        files = self.objects.merged(pull.head_sha, self.branches[DEFAULT_BRANCH])
        if files is None:
            raise MergeConflictError("merge conflict")
        new = self.objects.commit((pull.head_sha, self.branches[DEFAULT_BRANCH]), files)
        self.branches[pull.head_ref] = new
        pull.head_sha = new
        if not pull.draft:
            self.start_run(pull, self.author)
        self.wrote("update_branch", (number, new))
        return new

    def merge(self, number: int, head: str) -> str:
        pull = self.pulls[number]
        if pull.head_sha != head or pull.draft or pull.state != "open":
            raise UnavailableError("not mergeable")
        files = self.objects.merged(head, self.branches[DEFAULT_BRANCH])
        assert files is not None
        main = self.objects.commit((self.branches[DEFAULT_BRANCH],), files)
        self.branches[DEFAULT_BRANCH] = main
        pull.state, pull.merge_commit = "merged", main
        if self.delete_branch_on_merge:
            self.branches.pop(pull.head_ref, None)
        for issue in pull.closing:
            self.issues[issue].state = "closed"
            self.issues[issue].reason = "completed"
        self.wrote("merge", (number, main))
        return main

    def close_issue(self, number: int) -> None:
        self.issues[number].state = "closed"
        self.issues[number].reason = "completed"
        self.wrote("close", number)

    def project_fields(self, number: int) -> dict[str, str | float | None]:
        self.read("project_fields")
        return dict(self.fields.get(number, {}))

    def project_field_types(self) -> list[dict[str, Any]]:
        from delivery.github_setup import profile_fields

        self.read("project_field_types")
        tiers = self.settings.tiers
        profiles = {"tiers": {name: {} for name in tiers}} if tiers else None
        wanted = profile_fields({"executionProfiles": profiles})
        names = self.project_field_names
        return [
            {"name": f["name"], "dataType": f["dataType"], "options": [{"name": o} for o in f.get("options", [])]}
            for f in wanted
            if names is None or f["name"] in names
        ]

    def project_public(self) -> bool:
        self.read("project_public")
        if self.project_is_public is None:
            raise UnavailableError("The delivery Project's visibility is unreadable")
        return self.project_is_public

    def set_project_fields(self, number: int, values: dict[str, str | float | None]) -> list[str]:
        current = self.fields.setdefault(number, {})
        skipped = []
        for name, value in values.items():
            if self.project_field_names is not None and name not in self.project_field_names:
                skipped.append(name)
            elif value is None:
                current.pop(name, None)
            else:
                current[name] = float(value) if isinstance(value, int | float) else value
        self.wrote("project_fields", (number, dict(values)))
        return skipped


def lead_checkout(
    objects: Objects, issue: int, head: str, branch: str | None = None, *, bind: bool = False
) -> FakeRepo:
    """A linked worktree for the issue; dispatch binds it unless `bind` pre-binds it."""
    branch = branch or f"agents/issue-{issue}"
    top = f"/repo.worktrees/{branch.rsplit('/', 1)[-1]}"
    if bind:
        objects.config[f"branch.{branch}.{BINDING_KEY}"] = [str(issue)]
    return FakeRepo(
        objects,
        top=top,
        gitdir=f"/repo/.git/worktrees/{branch.rsplit('/', 1)[-1]}",
        trees=[Worktree("/repo", DEFAULT_BRANCH), Worktree(top, branch)],
        current_branch=branch,
        head=head,
    )


def primary_checkout(objects: Objects, trees: list[Worktree] | None = None) -> FakeRepo:
    return FakeRepo(
        objects,
        top="/repo",
        gitdir="/repo/.git",
        trees=trees or [Worktree("/repo", DEFAULT_BRANCH)],
        current_branch=DEFAULT_BRANCH,
    )


# A host-wide file lock serializing simulated role processes in these tests (the engine's own guard is the queue lease
# on GitHub, which the world replaces with this lock).
LOCK_NAME = "test-queue.lock"


@contextmanager
def file_lock(directory: str) -> Iterator[None]:
    with (Path(directory) / LOCK_NAME).open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

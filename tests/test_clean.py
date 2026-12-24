from __future__ import annotations

import copy
import fcntl
import json
import os
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import pytest

from conftest import VERSION, run_git
from delivery import clean as splice_clean
from delivery import lifecycle
from delivery.clean import LOCK_NAME, GhClient, Issue, PullRequest, Sweep, done_reason
from delivery.common import DEFAULTS

REPO = "octo/app"


def issue(number: int = 7, state: str = "CLOSED", lane: str | None = "Done", reason: str = "DONE") -> Issue:
    return Issue(number, state, reason, lane, lane is not None, REPO)


class FakeGitHub:
    def __init__(self, pulls: dict[str, list[PullRequest]] | None = None, issues: dict[int, Issue] | None = None):
        self.pulls = pulls or {}
        self.known = issues or {}
        self.contained: set[tuple[str, str]] = set()
        self.pending: set[int] = set()
        self.trusted: list[frozenset[str]] = []

    def protected_patterns(self) -> tuple[str, ...]:
        return ("main",)

    def merged_pulls(self, branches: Sequence[str]) -> dict[str, list[PullRequest]]:
        return {branch: self.pulls.get(branch, []) for branch in branches}

    def issues(self, numbers: Iterable[int]) -> dict[int, Issue]:
        return {number: self.known[number] for number in numbers if number in self.known}

    def contains(self, ancestor: str, descendant: str) -> bool:
        return (ancestor, descendant) in self.contained

    def closure_pending(self, number: int, trusted: frozenset[str]) -> bool:
        self.trusted.append(trusted)
        return number in self.pending


def worktree(repo: Path, branch: str = "agents/issue-7", *, push: bool = True) -> tuple[Path, str]:
    path = repo.parent / branch.replace("/", "-")
    run_git(repo, "worktree", "add", "-b", branch, str(path))
    (path / "change.txt").write_text("work\n")
    run_git(path, "add", ".")
    run_git(path, "commit", "-m", "work")
    if push:
        run_git(path, "push", "-u", "origin", branch)
    return path, run_git(path, "rev-parse", "HEAD")


def sweep(repo: Path, github: FakeGitHub, **kwargs: Any) -> tuple[int, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    code = Sweep(
        repo,
        github,
        config=kwargs.pop("config", None) or copy.deepcopy(DEFAULTS),
        processes=lambda _path: [],
        emit=records.append,
        repository=REPO,
        **kwargs,
    ).run()
    return code, records


def by_branch(records: list[dict[str, Any]], branch: str) -> dict[str, Any]:
    return next(record for record in records if record.get("branch") == f"refs/heads/{branch}")


def branches(repo: Path) -> set[str]:
    return set(run_git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split())


def remote_branches(repo: Path) -> str:
    return run_git(repo, "ls-remote", "--heads", "origin")


@pytest.mark.spec("CLEAN-DONE-1")
def test_done_rules() -> None:
    assert done_reason(issue()) is None
    assert done_reason(issue(lane=None)) is None
    assert done_reason(issue(lane="Working", reason="NOT_PLANNED")) is None
    assert "open" in done_reason(issue(state="OPEN"))
    assert "Merging" in done_reason(issue(lane="Merging"))


@pytest.mark.spec("CLEAN-RUN-1", "CLEAN-RUN-5", "CLEAN-MAP-2", "CLEAN-REMOVE-1", "CLEAN-RETIRE-1")
@pytest.mark.spec("LIFE-CLEAN-3", "CLI-TOOL-3")
def test_preview_is_read_only_then_apply_removes_merged_delivery(repo: Path) -> None:
    path, tip = worktree(repo)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    code, records = sweep(repo, github)
    assert code == 0
    assert by_branch(records, "agents/issue-7")["result"] == "would-remove"
    assert by_branch(records, "main")["reason"] == "primary checkout"
    assert path.is_dir() and "agents/issue-7" in branches(repo)
    assert records[-1]["retire-lead-chats"][0]["issues"] == [7]

    code, records = sweep(repo, github, apply=True)
    assert code == 0
    assert by_branch(records, "agents/issue-7")["result"] == "removed"
    assert not path.exists()
    assert "agents/issue-7" not in branches(repo)
    assert "agents/issue-7" not in remote_branches(repo)


@pytest.mark.parametrize(
    ("state", "lane", "reason"),
    [("OPEN", None, "open"), ("CLOSED", "Merging", "Project lane is Merging")],
)
@pytest.mark.spec("CLEAN-DONE-1")
def test_unfinished_issues_are_retained(repo: Path, state: str, lane: str | None, reason: str) -> None:
    path, tip = worktree(repo)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(state=state, lane=lane),))]})
    _, records = sweep(repo, github, apply=True)
    assert reason in by_branch(records, "agents/issue-7")["reason"]
    assert path.is_dir()


@pytest.mark.spec("CLEAN-SAFE-1", "CLEAN-MAP-4")
def test_dirty_worktree_and_moved_tip_are_retained(repo: Path) -> None:
    path, tip = worktree(repo)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    (path / "scratch.txt").write_text("unsaved\n")
    _, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["reason"] == "worktree has uncommitted or untracked changes"
    (path / "scratch.txt").unlink()
    moved = FakeGitHub({"agents/issue-7": [PullRequest(5, "f" * 40, (issue(),))]})
    _, records = sweep(repo, moved, apply=True)
    assert by_branch(records, "agents/issue-7")["reason"] == "local branch tip differs from the merged PR head"
    assert path.is_dir()


@pytest.mark.spec("CLEAN-SAFE-2")
def test_remote_ahead_of_merged_head_is_retained(repo: Path) -> None:
    path, tip = worktree(repo)
    (path / "more.txt").write_text("later\n")
    run_git(path, "add", ".")
    run_git(path, "commit", "-m", "later")
    run_git(path, "push")
    run_git(path, "reset", "--hard", tip)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    _, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["reason"] == "remote branch tip differs from the merged PR head"


@pytest.mark.spec("CLEAN-MAP-3", "CLEAN-REMOVE-1")
def test_bound_evidence_only_branch_is_removed_with_its_config(repo: Path) -> None:
    path, _ = worktree(repo, push=False)
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub(issues={7: issue()})
    _, records = sweep(repo, github, apply=True)
    record = by_branch(records, "agents/issue-7")
    assert record["result"] == "removed" and record["config"] == "branch.agents/issue-7"
    assert not path.exists()
    assert run_git(repo, "config", "--local", "--list").count("agents/issue-7") == 0


@pytest.mark.spec("CLEAN-MAP-3")
def test_unbound_branch_without_merged_pr_is_unmapped(repo: Path) -> None:
    path, _ = worktree(repo)
    _, records = sweep(repo, FakeGitHub(), apply=True)
    assert by_branch(records, "agents/issue-7")["result"] == "unmapped"
    assert path.is_dir()


@pytest.mark.spec("CLEAN-MAP-4")
def test_binding_conflicting_with_merged_pr_is_retained(repo: Path) -> None:
    path, tip = worktree(repo)
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "8")
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]}, {8: issue(8)})
    _, records = sweep(repo, github, apply=True)
    assert "conflicts" in by_branch(records, "agents/issue-7")["reason"]
    assert path.is_dir()


@pytest.mark.spec("CLEAN-REMOVE-3")
def test_orphan_agent_config_is_removed_but_other_config_kept(repo: Path) -> None:
    run_git(repo, "config", "branch.agents/gone.splice-issue", "3")
    run_git(repo, "config", "branch.feature/gone.splice-issue", "4")
    _, records = sweep(repo, FakeGitHub(), apply=True)
    assert {"config": "branch.agents/gone", "issues": [3], "result": "removed"} in records
    config = run_git(repo, "config", "--local", "--list")
    assert "branch.agents/gone" not in config and "branch.feature/gone" in config


@pytest.mark.spec("CLEAN-RUN-4")
def test_issue_filter_limits_output_and_actions(repo: Path) -> None:
    path, tip = worktree(repo)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    _, records = sweep(repo, github, apply=True, issue=99)
    assert all(record.get("branch") is None for record in records)
    assert path.is_dir()


@pytest.mark.spec("CLEAN-RUN-2")
def test_concurrent_apply_is_skipped(repo: Path) -> None:
    common = Path(run_git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    handle = os.open(common / LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        code, records = sweep(repo, FakeGitHub(), apply=True)
    finally:
        os.close(handle)
    assert code == 0 and records == [{"result": "skipped", "reason": "another delivery sweep is running"}]


@pytest.mark.spec("CLEAN-RUN-3")
def test_github_unavailable_fails_before_any_action(repo: Path) -> None:
    from delivery.clean import SweepError

    class Down(FakeGitHub):
        def protected_patterns(self) -> tuple[str, ...]:
            raise SweepError("offline")

    path, _ = worktree(repo)
    code, records = sweep(repo, Down(), apply=True)
    assert code == 1 and records[0]["result"] == "failed"
    assert path.is_dir()


@pytest.mark.spec("CONFIG-FILE-3")
def test_sweep_from_subdirectory_uses_repository_config_and_fails_closed_without_it(repo: Path) -> None:
    from delivery.common import BlockedError

    (repo / "sub").mkdir()
    with pytest.raises(BlockedError, match="config.json is missing"):
        Sweep(repo / "sub", FakeGitHub(), repository=REPO)
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(
        json.dumps({"schemaVersion": 1, "spliceVersion": VERSION, "project": {"id": "PVT_x"}}) + "\n"
    )
    assert Sweep(repo / "sub", FakeGitHub(), repository=REPO).config["project"]["id"] == "PVT_x"


@pytest.mark.spec("CLEAN-MAP-3", "CLEAN-REMOVE-1")
def test_bound_branch_queued_as_issue_number_removes_remote_issue_branch(repo: Path) -> None:
    path, tip = worktree(repo, push=False)
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"7": [PullRequest(5, tip, (issue(),))]}, {7: issue()})
    code, records = sweep(repo, github, apply=True)
    record = by_branch(records, "agents/issue-7")
    assert code == 0 and record["result"] == "removed" and record["remote"] == "origin/7" and record["pr"] == 5
    assert not path.exists()
    assert "refs/heads/7" not in remote_branches(repo)
    assert "agents/issue-7" not in branches(repo)


@pytest.mark.spec("CLEAN-SAFE-2")
def test_bound_issue_branch_with_newer_remote_commit_is_retained(repo: Path) -> None:
    path, tip = worktree(repo, push=False)
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    (path / "late.txt").write_text("late\n")
    run_git(path, "add", ".")
    run_git(path, "commit", "-m", "late")
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    run_git(path, "reset", "--hard", tip)
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"7": [PullRequest(5, tip, (issue(),))]}, {7: issue()})
    _, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["reason"] == "remote branch tip differs from the merged PR head"
    assert path.is_dir()


def test_merged_pr_head_ahead_of_local_tip_after_default_branch_merge_is_removed(repo: Path) -> None:
    path, tip = worktree(repo, push=False)
    run_git(repo, "commit", "--allow-empty", "-m", "main moved")
    run_git(repo, "push", "origin", "main")
    run_git(path, "fetch", "origin", "main")
    run_git(path, "merge", "--no-edit", "origin/main")
    merged_head = run_git(path, "rev-parse", "HEAD")
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    run_git(path, "reset", "--hard", tip)
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"7": [PullRequest(5, merged_head, (issue(),))]}, {7: issue()})
    github.contained.add((tip, merged_head))
    _, records = sweep(repo, github, apply=True)
    record = by_branch(records, "agents/issue-7")
    assert record["result"] == "removed" and record["pr"] == 5 and record["remote"] == "origin/7"
    assert "refs/heads/7" not in remote_branches(repo)
    assert not path.exists() and "agents/issue-7" not in branches(repo)


def test_merged_delivery_whose_head_branch_github_deleted_is_removed(repo: Path) -> None:
    path, tip = worktree(repo, push=False)
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    run_git(path, "push", "origin", ":refs/heads/7")  # GitHub deleted the head branch at merge
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"7": [PullRequest(5, tip, (issue(),))]}, {7: issue()})
    code, records = sweep(repo, github, apply=True)
    record = by_branch(records, "agents/issue-7")
    assert code == 0 and record["result"] == "removed" and record["pr"] == 5 and record["remote"] is None
    assert not path.exists() and "agents/issue-7" not in branches(repo)


@pytest.mark.spec("CLEAN-MAP-4")
def test_local_commits_not_in_the_merged_pr_are_retained(repo: Path) -> None:
    path, tip = worktree(repo, push=False)
    run_git(path, "push", "origin", "HEAD:refs/heads/7")
    (path / "unpushed.txt").write_text("local only\n")
    run_git(path, "add", ".")
    run_git(path, "commit", "-m", "local only")
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"7": [PullRequest(5, tip, (issue(),))]}, {7: issue()})
    _, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["reason"] == "local branch tip differs from the merged PR head"
    assert path.is_dir()


@pytest.mark.spec("CLEAN-DONE-2")
@pytest.mark.spec("LIFE-CLEAN-2")
def test_a_done_target_is_retained_until_its_lead_closes_or_the_assistant_acks(repo: Path) -> None:
    path, tip = worktree(repo)
    run_git(repo, "config", "branch.agents/issue-7.splice-issue", "7")
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    github.pending = {7}
    _, records = sweep(repo, github, apply=True)
    record = by_branch(records, "agents/issue-7")
    assert record["result"] == "skipped" and record["reason"].startswith("closure-pending: #7")
    assert path.is_dir() and run_git(repo, "config", "branch.agents/issue-7.splice-issue") == "7"
    assert records[-1]["retire-lead-chats"] == [] and github.trusted == [frozenset({"octo"})]
    github.pending = set()
    _, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["result"] == "removed" and not path.exists()


REVISION = "sha256:" + "0" * 64
LEAD = "agent-host-session://lead/7"
ASSISTANT = "agent-host-session://assistant"


def comment(number: int, data: dict[str, Any], author: str = "octo") -> dict[str, Any]:
    return {
        "id": number,
        "html_url": f"https://github.com/{REPO}/issues/7#issuecomment-{number}",
        "body": lifecycle.format_record(data),
        "user": {"login": author},
        "created_at": "2026-11-09T00:00:00Z",
    }


def delivered(*settled: str) -> list[dict[str, Any]]:
    """A dispatch reservation, an acceptance and optional settling records, as the engine writes them: `close`'s
    completion report or the Assistant's `ack`, by a trusted or untrusted author."""

    operations = iter(range(1, 10))

    def record(kind: str, actor: str, source: str, target: str, **fields: Any) -> dict[str, Any]:
        return lifecycle.new_record(
            kind,
            issue=7,
            actor=actor,
            owner=LEAD,
            contract=REVISION,
            source=source,
            target=target,
            operation=f"00000000-0000-0000-0000-{next(operations):012d}",
            **fields,
        )

    reservation = {"phase": "reservation", "revision": REVISION, "assistant": ASSISTANT, "token": REVISION}
    acceptance = record("acceptance", "lead", "Working", "Done", criteria=[], ci=None, premerge=None, integration=None)
    comments = [
        comment(
            1, record("dispatch", "assistant", "Approved", "Approved", dispatch={**reservation, "supersedes": None})
        ),
        comment(2, acceptance),
    ]
    event = comments[1]["html_url"]
    for kind in settled:
        author = "someone" if kind.startswith("untrusted") else "octo"
        if kind.endswith("ack"):
            data = record("ack", "assistant", "Done", "Done", ack={"event": event, "source": "chat deleted"})
        else:
            content = {"summary": "Delivered."}
            report = {"event": event, "flag": "completion-unreported", "assistant": ASSISTANT, "content": content}
            data = record("report", "lead", "Done", "Done", report=report)
        comments.append(comment(3, data, author))
    return comments


@pytest.mark.parametrize(
    ("settled", "held"),
    [
        ((), True),
        (("report",), False),
        (("ack",), False),
        (("untrusted-report",), True),
        (("untrusted-ack",), True),
    ],
)
@pytest.mark.spec("CLEAN-DONE-2")
def test_client_holds_a_completion_until_close_or_ack_with_the_engines_records(
    monkeypatch: pytest.MonkeyPatch, settled: tuple[str, ...], held: bool
) -> None:
    comments = delivered(*settled)
    monkeypatch.setattr(splice_clean.Gh, "comments", lambda _self, number: comments if number == 7 else [])
    assert GhClient(REPO, None).closure_pending(7, frozenset({"octo"})) is held


def cleanup_config(command: str) -> dict[str, Any]:
    config = copy.deepcopy(DEFAULTS)
    config["cleanup"] = {"command": command}
    return config


@pytest.mark.spec("CLEAN-CMD-1", "CLEAN-RUN-1")
@pytest.mark.spec("LIFE-CLEAN-3")
def test_the_project_cleanup_command_runs_for_each_done_issue_before_removal(repo: Path) -> None:
    path, tip = worktree(repo)
    calls = repo.parent / "calls"
    script = repo.parent / "teardown.sh"
    script.write_text(f'echo "$1|$2|$3|$SPLICE_ISSUE|$PWD" >> "{calls}"; test -d "$2"\n')
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    command = f"sh {script}"
    code, records = sweep(repo, github, config=cleanup_config(command))
    preview = by_branch(records, "agents/issue-7")
    assert code == 0 and preview["result"] == "would-remove" and not calls.exists()
    assert preview["private"]["cleanup"] == [f"{command} 7 {path} agents/issue-7"] and "cleanup" not in preview
    code, records = sweep(repo, github, apply=True, config=cleanup_config(command))
    assert code == 0 and by_branch(records, "agents/issue-7")["result"] == "removed"
    # It ran from the primary checkout while the worktree still existed, then the worktree was removed.
    assert calls.read_text() == f"7|{path}|agents/issue-7|7|{repo.resolve()}\n" and not path.exists()


@pytest.mark.spec("CLEAN-CMD-2", "CLEAN-RUN-5")
@pytest.mark.spec("LIFE-CLEAN-4")
def test_a_failing_cleanup_command_keeps_the_target_and_reports_it(repo: Path) -> None:
    path, tip = worktree(repo)
    github = FakeGitHub({"agents/issue-7": [PullRequest(5, tip, (issue(),))]})
    code, records = sweep(repo, github, apply=True, config=cleanup_config("echo 'stack busy' >&2; exit 4 #"))
    kept = by_branch(records, "agents/issue-7")
    assert code == 1 and kept["result"] == "kept"
    assert kept["reason"] == "cleanup command failed for #7 (exit 4): stack busy"
    assert path.is_dir() and "agents/issue-7" in branches(repo) and "agents/issue-7" in remote_branches(repo)


@pytest.mark.spec("PSTATE-STORE-5", "PRIV-LOCAL-3", "PRIV-USAGE-9")
@pytest.mark.parametrize("retained", ["skipped", "partial"])
def test_a_removed_targets_bindings_expire_and_held_usage_and_kept_targets_stay(
    repo: Path, monkeypatch: pytest.MonkeyPatch, retained: str
) -> None:
    from delivery.private_state import PrivateState

    removed, removed_tip = worktree(repo)
    kept, kept_tip = worktree(repo, "agents/issue-8")
    if retained == "skipped":
        (kept / "scratch.txt").write_text("unsaved\n")
    else:
        remove = Sweep._remove

        def interrupted(self: Sweep, branch: str, *args: Any, **kwargs: Any) -> list[str]:
            if branch == "agents/issue-8":
                return ["branch removal interrupted"]
            return remove(self, branch, *args, **kwargs)

        monkeypatch.setattr(Sweep, "_remove", interrupted)
    store = PrivateState.for_common_dir(run_git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    event = f"https://github.com/{REPO}/issues/7#issuecomment-1"
    for number, path in ((7, removed), (8, kept)):
        store.assignment(number, f"https://github.com/{REPO}/issues/{number}#issuecomment-2", str(path), "b")
        store.reference(number, "lead", {"route": f"agent-host-session://lead/{number}", "reservation": "r"})
    store.record_usage(event, {"issue": 7, "model": "held-model"})
    github = FakeGitHub(
        {
            "agents/issue-7": [PullRequest(5, removed_tip, (issue(),))],
            "agents/issue-8": [PullRequest(6, kept_tip, (issue(8),))],
        },
        issues={7: issue(), 8: issue(8)},
    )
    _code, records = sweep(repo, github, apply=True)
    assert by_branch(records, "agents/issue-7")["result"] == "removed"
    assert by_branch(records, "agents/issue-8")["result"] == retained and kept.is_dir()
    fresh = PrivateState(store.directory)
    issues = {
        name: {entry["issue"] for entry in json.loads((fresh.directory / name).read_text()).values()}
        for name in ("assignments.json", "references.json")
    }
    assert issues == {"assignments.json": {8}, "references.json": {8}}
    # Preview-only usage detail outlives the sweep of its delivery's worktree.
    assert fresh.usage(event) == {"issue": 7, "model": "held-model"}

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

import sdlc_ci as ci
from sdlc_common import DEFAULTS, BlockedError

SHA = "a" * 40
CONFIG = ci.CiConfig(copy.deepcopy(DEFAULTS))


def pr(number: int, *, draft: bool = True, queued: bool = True, created: str | None = None) -> dict[str, Any]:
    labels = [{"name": "queued-for-ci"}] if queued else []
    return {
        "number": number,
        "isDraft": draft,
        "createdAt": created or f"2026-11-0{number}T00:00:00Z",
        "labels": {"nodes": labels, "pageInfo": {"hasNextPage": False}},
    }


def page(pulls: list[dict[str, Any]], cursor: str | None = None) -> dict[str, Any]:
    info = {"hasNextPage": cursor is not None, "endCursor": cursor}
    return {"repository": {"pullRequests": {"nodes": pulls, "pageInfo": info}}}


class ListGitHub:
    repo, owner, name = "octo/app", "octo", "app"

    def __init__(self, pages: list[dict[str, Any]]) -> None:
        self.pages = list(pages)
        self.variables: list[dict[str, Any]] = []

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.variables.append(variables)
        return copy.deepcopy(self.pages.pop(0) if len(self.pages) > 1 else self.pages[0])


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    monkeypatch.setattr(ci.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(ci.time, "sleep", sleep)
    return now


@pytest.mark.parametrize(
    ("pulls", "blocker"),
    [
        ([pr(2)], None),
        ([pr(1), pr(2)], 1),
        ([pr(1), pr(2), pr(3, draft=False, queued=False)], 3),
        ([pr(1, queued=False), pr(2)], None),
        ([pr(3, draft=False), pr(1, draft=False), pr(2)], 1),
    ],
)
def test_holder_first_then_oldest_labeled_draft(pulls: list[dict[str, Any]], blocker: int | None) -> None:
    github = ListGitHub([page(pulls)])
    assert ci.queue_blocker(github, CONFIG, 2) == blocker
    assert github.variables[0]["base"] == "main"


def test_queue_reads_every_page_before_granting(clock: list[float]) -> None:
    github = ListGitHub([page([pr(2)], cursor="c1"), page([pr(1)])])
    assert ci.queue_blocker(github, CONFIG, 2) == 1


@pytest.mark.parametrize(
    "pulls",
    [[], [pr(2, draft=False)], [pr(2, queued=False)]],
)
def test_ineligible_target_blocks(pulls: list[dict[str, Any]]) -> None:
    with pytest.raises(BlockedError, match="open draft"):
        ci.queue_blocker(ListGitHub([page(pulls)]), CONFIG, 2)


def test_incomplete_labels_or_stuck_pagination_block() -> None:
    truncated = pr(2)
    truncated["labels"]["pageInfo"]["hasNextPage"] = True
    with pytest.raises(BlockedError, match="label"):
        ci.queue_blocker(ListGitHub([page([truncated])]), CONFIG, 2)
    stuck = ListGitHub([page([pr(2)], cursor="c1")])
    with pytest.raises(BlockedError, match="pagination"):
        ci.queue_blocker(stuck, CONFIG, 2)


def test_wait_turn_reports_changes_and_needs_two_agreeing_reads(
    clock: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    reads = [page([pr(1, draft=False), pr(2)])] * 2 + [page([pr(1), pr(2)])] * 2 + [page([pr(2)]), page([pr(2)])]
    assert ci.wait_turn(ListGitHub(reads), CONFIG, 2) == {"state": "turn", "pr": 2}
    assert capsys.readouterr().out.splitlines() == ["waiting for PR #1"]


def test_a_single_free_read_does_not_grant(clock: list[float]) -> None:
    reads = [page([pr(2)]), page([pr(1, draft=False), pr(2)]), page([pr(2)]), page([pr(2)])]
    github = ListGitHub(reads)
    ci.wait_turn(github, CONFIG, 2)
    assert len(github.variables) == 4


def run(run_id: int, status: str = "completed") -> dict[str, Any]:
    return {
        "id": run_id,
        "status": status,
        "path": ".github/workflows/ci.yml",
        "display_title": f"CI 2 {SHA} {'b' * 40}",
    }


class QueueGitHub:
    """Successive reads for queued PR #2; the last value of each sequence repeats."""

    repo, owner, name = "octo/app", "octo", "app"

    def __init__(self, heads: list[str], queues: list[Any], runs: list[list[dict[str, Any]]]) -> None:
        self.heads, self.queues, self.runs = list(heads), list(queues), list(runs)
        self.transitions: list[bool] = []
        self.cancelled: list[str] = []

    @staticmethod
    def _next(values: list[Any]) -> Any:
        value = values.pop(0) if len(values) > 1 else values[0]
        if isinstance(value, Exception):
            raise value
        return copy.deepcopy(value)

    def graphql(self, query: str, **_variables: Any) -> dict[str, Any]:
        if "headRefOid" in query:
            item = {"number": 2, "createdAt": pr(2)["createdAt"], "headRefOid": self._next(self.heads)}
            return {"repository": {"pullRequest": item}}
        return page(self._next(self.queues))

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        if path.endswith("/cancel"):
            self.cancelled.append(path)
            return {}
        assert path == f"repos/octo/app/actions/runs?event=pull_request&head_sha={SHA}&per_page=100"
        return {"workflow_runs": self._next(self.runs)}

    def set_draft(self, number: int, draft: bool) -> None:
        assert number == 2
        self.transitions.append(draft)


FREE = [pr(2)]
READY = [pr(2, draft=False)]


def test_mark_ready_waits_for_head_and_finished_draft_run(clock: list[float]) -> None:
    github = QueueGitHub(["c" * 40, SHA], [FREE, FREE, READY], [[run(10, "in_progress")], [run(10)]])
    assert ci.mark_ready(github, CONFIG, 2, SHA) == {"state": "ready", "pr": 2, "head": SHA}
    assert github.transitions == [False]


def test_mark_ready_fails_clearly_when_head_never_settles(clock: list[float]) -> None:
    github = QueueGitHub(["c" * 40], [FREE], [[]])
    with pytest.raises(BlockedError, match="not marked ready"):
        ci.mark_ready(github, CONFIG, 2, SHA)
    assert github.transitions == []


def test_mark_ready_reports_lost_turn_and_stays_draft(clock: list[float]) -> None:
    github = QueueGitHub([SHA], [[pr(1), pr(2)]], [[run(10)]])
    assert ci.mark_ready(github, CONFIG, 2, SHA)["state"] == "waiting"
    assert github.transitions == []


def test_mark_ready_rejects_head_moved_during_turn_check(clock: list[float]) -> None:
    github = QueueGitHub([SHA, "d" * 40], [FREE], [[run(10)]])
    with pytest.raises(BlockedError, match="moved"):
        ci.mark_ready(github, CONFIG, 2, SHA)
    assert github.transitions == []


def test_mark_ready_yields_to_older_non_draft_and_cancels_its_run(clock: list[float]) -> None:
    older = pr(1, draft=False, queued=False)
    github = QueueGitHub(
        [SHA], [FREE, FREE, [older, pr(2, draft=False)]], [[run(10)], [run(10)], [run(10), run(11, "queued")]]
    )
    result = ci.mark_ready(github, CONFIG, 2, SHA)
    assert result == {"state": "yielded", "pr": 2, "blocker": 1, "cancelled": [11]}
    assert github.transitions == [False, True]
    assert github.cancelled == ["repos/octo/app/actions/runs/11/cancel"]


def test_mark_ready_keeps_turn_over_younger_non_draft(clock: list[float]) -> None:
    younger = pr(3, draft=False, queued=False)
    github = QueueGitHub([SHA], [FREE, FREE, [pr(2, draft=False), younger]], [[run(10)]])
    assert ci.mark_ready(github, CONFIG, 2, SHA)["state"] == "ready"


def test_failure_after_ready_releases_the_turn(clock: list[float]) -> None:
    github = QueueGitHub([SHA], [FREE, FREE, BlockedError("GitHub down")], [[run(10)], [run(10)], [run(10), run(11)]])
    with pytest.raises(BlockedError, match="returned to draft"):
        ci.mark_ready(github, CONFIG, 2, SHA)
    assert github.transitions == [False, True]


def test_set_draft_uses_native_ready_and_blocks_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    from sdlc_common import Gh

    calls: list[list[str]] = []

    def fake_run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 1 if "--undo" in args else 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    Gh("octo/app").set_draft(5, False)
    with pytest.raises(BlockedError, match="unconfirmed"):
        Gh("octo/app").set_draft(5, True)
    assert calls == [
        ["gh", "pr", "ready", "5", "--repo", "octo/app"],
        ["gh", "pr", "ready", "5", "--repo", "octo/app", "--undo"],
    ]


def test_mark_ready_cli_exit_codes(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(ci, "load_config", lambda **_kwargs: copy.deepcopy(DEFAULTS))
    monkeypatch.setattr(ci, "repository", lambda: "octo/app")
    monkeypatch.setattr(ci, "mark_ready", lambda *_args: {"state": "yielded", "pr": 2, "blocker": 1})
    assert ci.main(["mark-ready", "--pr", "2", "--ref", SHA]) == 3
    monkeypatch.setattr(ci, "mark_ready", lambda *_args: {"state": "ready", "pr": 2, "head": SHA})
    assert ci.main(["mark-ready", "--pr", "2", "--ref", SHA]) == 0
    assert ci.main(["wait-turn"]) == 2
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["blocked"].startswith("wait-turn requires")


class NightlyGitHub:
    repo, owner, name = "octo/app", "octo", "app"

    def __init__(self, open_issues: list[dict[str, Any]], labels: list[str]) -> None:
        self.open_issues, self.labels = open_issues, labels
        self.posted: list[tuple[str, Any]] = []

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        if data is not None:
            self.posted.append((path, data))
            return {"html_url": "https://example.test/issues/9"}
        if "/attempts/2/jobs" in path:
            jobs = [{"name": "Tests", "conclusion": "failure"}, {"name": "Lint", "conclusion": "success"}]
            return {"jobs": jobs}
        if "/issues?labels=nightly-ci-failure" in path:
            return self.open_issues
        if path.startswith("repos/octo/app/labels"):
            return [{"name": name} for name in self.labels]
        raise AssertionError(path)


def test_nightly_failure_comments_on_the_open_triage_issue() -> None:
    github = NightlyGitHub([{"number": 7, "html_url": "u7"}, {"number": 8, "pull_request": {}}], [])
    result = ci.nightly_failure(github, CONFIG, SHA, 42, 2)
    assert result == {"state": "commented", "issue": "u7", "failedJobs": ["Tests"]}
    assert github.posted[0][0] == "repos/octo/app/issues/7/comments"


def test_nightly_failure_creates_the_labeled_issue_when_none_is_open() -> None:
    github = NightlyGitHub([], [])
    assert ci.nightly_failure(github, CONFIG, SHA, 42, 2)["state"] == "created"
    (label_path, label), (issue_path, issue) = github.posted
    assert label_path == "repos/octo/app/labels" and label["name"] == "nightly-ci-failure"
    assert issue_path == "repos/octo/app/issues"
    assert issue["labels"] == ["nightly-ci-failure", "bug", "agent-intake"]
    assert "actions/runs/42 (attempt 2)" in issue["body"] and SHA in issue["body"]


def test_nightly_failure_requires_an_exact_commit() -> None:
    with pytest.raises(BlockedError):
        ci.nightly_failure(NightlyGitHub([], []), CONFIG, "main", 42, 1)

from __future__ import annotations

import copy
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

import sdlc_ci
from conftest import TEMPLATE, run_git
from sdlc_ci import (
    CONTRACT_HEADINGS,
    CiConfig,
    aggregate,
    bless,
    bless_candidate,
    changed_paths,
    exact_suites,
    full_candidate,
    full_failure,
    full_failure_freeze,
    path_area,
    preview_tag,
    select_suites,
)
from sdlc_common import DEFAULTS, BlockedError

HEAD, BASE, OLD = "a" * 40, "b" * 40, "c" * 40
REPO = "octo/app"
RUNS = f"repos/{REPO}/actions/runs"
WORKFLOW_RUNS = f"repos/{REPO}/actions/workflows/full-ci.yml/runs"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
WORKFLOWS = TEMPLATE / ".github/workflows"


def config(**ci: Any) -> CiConfig:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update(ci)
    return CiConfig(data)


class FakeGh:
    """Routes `gh api` paths to canned responses; any unmapped read fails the test."""

    repo = REPO
    owner, name = "octo", "app"

    def __init__(self, routes: dict[str, Any] | None = None, tags: list[dict[str, Any]] | None = None) -> None:
        self.routes: dict[str, Any] = routes or {}
        self.tags = tags or []
        self.calls: list[str] = []
        self.posted: list[tuple[str, Any]] = []
        self.fail_posts: set[str] = set()
        self.pending_tags: dict[str, dict[str, Any]] = {}

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        self.calls.append(path)
        if data is not None:
            return self._write(path, data)
        page = 1
        match = re.search(r"[?&]per_page=100&page=(\d+)$", path)
        if match:
            page = int(match[1])
            path = path[: match.start()]
        for key, value in self.routes.items():
            if path == key or (key.endswith("*") and path.startswith(key[:-1])):
                response = value(page) if callable(value) else value
                if isinstance(response, Exception):
                    raise response
                if match and not callable(value) and page > 1:
                    return {k: [] for k in response} if isinstance(response, dict) else []
                return copy.deepcopy(response)
        raise AssertionError(f"unmapped read {path}")

    def _write(self, path: str, data: Any) -> Any:
        if any(path.endswith(suffix) for suffix in self.fail_posts):
            raise BlockedError(f"GitHub {path} failed (exit 1): HTTP 403")
        self.posted.append((path, data))
        if path.endswith("/git/tags"):
            sha = f"tag-{len(self.pending_tags)}"
            self.pending_tags[sha] = data
            return {"sha": sha}
        if path.endswith("/git/refs"):
            tag = self.pending_tags[data["sha"]]
            self.tags.append(annotated(tag["tag"], tag["object"], tag["message"]))
            return {"ref": data["ref"]}
        if path.endswith("/issues"):
            return {"number": 42, "html_url": f"https://github.com/{REPO}/issues/42"}
        if path.endswith("/releases"):
            return {"html_url": f"https://github.com/{REPO}/releases/tag/{data['tag_name']}"}
        return {"html_url": "https://example.test/written"}

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.calls.append("graphql")
        if isinstance(self.tags, Exception):
            raise self.tags
        assert variables["owner"] == "octo" and variables["name"] == "app"
        page = {"nodes": copy.deepcopy(self.tags), "pageInfo": {"hasNextPage": False, "endCursor": None}}
        return {"repository": {"refs": page}}

    def writes(self, suffix: str) -> list[Any]:
        return [data for path, data in self.posted if path.endswith(suffix)]


def annotated(name: str, sha: str, message: str = "") -> dict[str, Any]:
    return {
        "name": name,
        "target": {"__typename": "Tag", "oid": "t", "message": message, "target": {"__typename": "Commit", "oid": sha}},
    }


def lightweight(name: str, sha: str) -> dict[str, Any]:
    return {"name": name, "target": {"__typename": "Commit", "oid": sha}}


def preview(name: str, sha: str, run: int = 5) -> dict[str, Any]:
    return annotated(
        name, sha, f"Preview {name}\n\nCommit: {sha}\nFull CI run: https://github.com/{REPO}/actions/runs/{run}\n"
    )


def release(name: str, sha: str, bump: str | None = "minor") -> dict[str, Any]:
    return annotated(name, sha, f"Release {name}\n\n" + (f"Next version bump: {bump}\n" if bump else ""))


def full_run(
    run_id: int,
    sha: str = HEAD,
    *,
    event: str = "push",
    status: str = "completed",
    conclusion: str | None = "success",
    title: str | None = None,
    attempt: int = 1,
    updated: str = "2026-01-01T10:00:00Z",
) -> dict[str, Any]:
    return {
        "id": run_id,
        "path": ".github/workflows/full-ci.yml",
        "repository": {"full_name": REPO},
        "head_branch": "main",
        "head_sha": sha,
        "event": event,
        "status": status,
        "conclusion": conclusion,
        "display_title": title or f"Full CI {sha}",
        "run_attempt": attempt,
        "updated_at": updated,
    }


def validated(at: str = "2026-01-01T06:00:00Z", conclusion: str | None = "success") -> dict[str, Any]:
    return {
        "jobs": [
            {"name": "select", "conclusion": "success", "completed_at": at},
            {"name": "validate / CI scope", "conclusion": conclusion},
            {"name": "validate / Tests", "conclusion": conclusion},
            {"name": "validate / CI gate", "conclusion": conclusion},
        ]
    }


SKIPPED = {
    "jobs": [
        {"name": "select", "conclusion": "success", "completed_at": "2026-01-01T11:30:00Z"},
        {"name": "validate", "conclusion": "skipped"},
    ]
}


# Scope and gate.


@pytest.mark.parametrize(
    ("path", "area"),
    [
        (".github/workflows/ci.yml", "full"),
        (".github/agentic-sdlc/config.json", "full"),
        ("docs/guide.md", "docs"),
        ("README.md", "docs"),
        ("src/deep/notes.md", "docs"),
        ("src/app.py", None),
        ("../escape", None),
        ("/abs/path", None),
    ],
)
def test_paths_map_to_first_matching_area(path: str, area: str | None) -> None:
    assert path_area(path, config()) == area


def test_docs_only_selects_no_suites_and_unmapped_workflow_or_classifier_select_all() -> None:
    ci = config(suites={"lint": ["lint"], "tests": ["test"]}, areas={"docs": [], "full": ["*"]})
    assert select_suites(["docs/a.md"], ci)["suites"] == []
    assert select_suites(["src/app.py"], ci)["suites"] == ["lint", "tests"]
    assert select_suites([], ci)["suites"] == ["lint", "tests"]
    assert select_suites([".github/workflows/ci.yml", "docs/a.md"], ci)["suites"] == ["lint", "tests"]
    assert select_suites([".github/agentic-sdlc/scripts/sdlc_ci.py"], ci)["suites"] == ["lint", "tests"]


def test_full_only_suites_never_run_on_prs_but_every_exact_run_selects_them() -> None:
    ci = config(suites={"tests": ["test"], "scale": ["scale"]}, fullOnlySuites=["scale"])
    assert select_suites(["src/app.py"], ci)["suites"] == ["tests"]
    assert select_suites([".github/workflows/ci.yml"], ci)["suites"] == ["tests"]
    assert exact_suites("", ci) == ["tests", "scale"]
    assert exact_suites("scale", ci) == ["scale"]
    assert exact_suites("scale,tests", ci) == ["tests", "scale"]
    with pytest.raises(BlockedError, match="full-only"):
        config(suites={"tests": ["test"], "scale": ["scale"]}, fullOnlySuites=["scale"], areas={"x": ["scale"]})


@pytest.mark.parametrize("value", ["nope", "tests,tests", "tests,"])
def test_targeted_suites_must_be_distinct_known_names(value: str) -> None:
    with pytest.raises(BlockedError, match="distinct"):
        exact_suites(value, config(suites={"tests": ["test"]}))


@pytest.mark.parametrize(
    "ci",
    [
        {"suites": {}},
        {"suites": {"tests": []}},
        {"areaRules": [{"area": "nope", "paths": ["x/"]}]},
        {"areas": {"docs": ["missing"]}},
        {"fullOnlySuites": ["missing"]},
        {"fullRunIntervalHours": 0},
        {"fullRunIntervalHours": True},
        {"fullRunIntervalHours": "4"},
    ],
)
def test_invalid_configuration_is_refused(ci: dict[str, Any]) -> None:
    with pytest.raises(BlockedError):
        config(**ci)


def test_renames_contribute_both_paths_and_bad_diffs_block() -> None:
    assert changed_paths("R100\0old.md\0src/new.py\0M\0a.txt\0") == ["old.md", "src/new.py", "a.txt"]
    for raw in ("M\0a.txt", "Z\0a.txt\0", "R100\0only\0"):
        with pytest.raises(BlockedError):
            changed_paths(raw)


def needs(suites: list[str], **results: str) -> dict[str, Any]:
    base: dict[str, Any] = {"scope": {"result": "success", "outputs": {"suites": json.dumps(suites)}}}
    base["test"] = {"result": results.get("test", "skipped")}
    return base


def test_gate_requires_selected_jobs_and_accepts_unselected_skips() -> None:
    ci = config()
    aggregate(needs([]), ci)
    aggregate(needs(["checks"], test="success"), ci)
    for result in ("failure", "cancelled", "skipped"):
        with pytest.raises(BlockedError, match="test"):
            aggregate(needs(["checks"], test=result), ci)


def test_gate_refuses_missing_scope_or_unwired_jobs() -> None:
    ci = config()
    with pytest.raises(BlockedError, match="Scope output"):
        aggregate({"scope": {"result": "success", "outputs": {}}, "test": {"result": "success"}}, ci)
    with pytest.raises(BlockedError, match="does not depend"):
        aggregate({"scope": needs([])["scope"]}, ci)
    failed_scope = needs([])
    failed_scope["scope"]["result"] = "failure"
    with pytest.raises(BlockedError, match="scope"):
        aggregate(failed_scope, ci)


@pytest.fixture
def kit(repo: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The sample repository with an installed config, as the working directory, outside GitHub Actions."""
    directory = repo / ".github/agentic-sdlc"
    directory.mkdir(parents=True)
    (directory / "config.json").write_text(
        json.dumps(
            {"schemaVersion": 1, "ci": {"suites": {"checks": ["test"], "scale": ["load"]}, "fullOnlySuites": ["scale"]}}
        )
    )
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    run_git(repo, "push", "-q", "origin", "main")
    monkeypatch.chdir(repo)
    for name in ("GITHUB_STEP_SUMMARY", "GITHUB_EVENT_PATH", "GITHUB_EVENT_NAME", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    return repo


def outputs(tmp_path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in (tmp_path / "out").read_text().splitlines())


def commit_file(repo: Path, path: str, message: str) -> str:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(message + "\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


def test_scope_cli_pr_runs_only_pr_suites(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = run_git(kit, "rev-parse", "HEAD")
    head = commit_file(kit, "src/app.py", "code")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    assert sdlc_ci.main(["scope"]) == 0
    values = outputs(tmp_path)
    assert values["mode"] == "full" and values["suites"] == '["checks"]' and values["candidate"] == head
    assert values["base"] == base and values["targeted"] == "false"
    assert sdlc_ci.main(["scope", "--suites", "scale"]) == 2


def test_scope_cli_docs_pr_selects_no_suites(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = run_git(kit, "rev-parse", "HEAD")
    head = commit_file(kit, "docs/a.md", "docs")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    assert sdlc_ci.main(["scope"]) == 0
    assert outputs(tmp_path)["mode"] == "docs" and outputs(tmp_path)["suites"] == "[]"


def test_scope_cli_exact_commit_selects_every_suite_or_a_targeted_subset(kit: Path, tmp_path: Path) -> None:
    head = run_git(kit, "rev-parse", "HEAD")
    assert sdlc_ci.main(["scope", "--ref", head]) == 0
    values = outputs(tmp_path)
    assert values["mode"] == "exact" and values["suites"] == '["checks", "scale"]' and values["targeted"] == "false"
    assert values["candidate"] == head and values["base"] == ""
    (tmp_path / "out").unlink()
    assert sdlc_ci.main(["scope", "--ref", head, "--suites", "scale"]) == 0
    assert outputs(tmp_path)["suites"] == '["scale"]' and outputs(tmp_path)["targeted"] == "true"


def test_scope_cli_refuses_an_exact_commit_off_the_default_branch(kit: Path) -> None:
    unpushed = commit_file(kit, "src/app.py", "local only")
    assert sdlc_ci.main(["scope", "--ref", unpushed]) == 2


# Full-run selection.


def candidate_gh(runs: list[dict[str, Any]], jobs: dict[int, Any], status: str = "identical") -> FakeGh:
    routes: dict[str, Any] = {
        f"repos/{REPO}/compare/{HEAD}...main": {"status": status},
        f"repos/{REPO}/commits/{HEAD}": {"commit": {"committer": {"date": "2026-01-01T11:00:00Z"}}},
        f"{WORKFLOW_RUNS}?branch=main&created=*": {"workflow_runs": runs},
    }
    for run_id, value in jobs.items():
        routes[f"{RUNS}/{run_id}/jobs?filter=latest"] = value
    return FakeGh(routes)


def select(gh: FakeGh, event_name: str = "push", event: dict[str, Any] | None = None, **ci: Any) -> dict[str, str]:
    push = {"ref": "refs/heads/main", "after": HEAD}
    return full_candidate(gh, config(**ci), HEAD, 99, event_name, push if event is None else event, now=NOW)


def test_full_candidate_selects_an_untested_head_after_the_interval() -> None:
    gh = candidate_gh([full_run(3, OLD)], {3: validated("2026-01-01T07:59:00Z")})
    assert select(gh) == {"candidate": HEAD, "suites": ""}
    assert select(gh, "schedule", {}) == {"candidate": HEAD, "suites": ""}
    # The history window reaches back from the earlier of the commit and the interval start by the lookback.
    assert any("created=%3E%3D2025-12-31T08%3A00%3A00Z" in call for call in gh.calls)


def test_full_candidate_skips_within_the_interval_without_waiting() -> None:
    gh = candidate_gh([full_run(3, OLD, status="in_progress", conclusion=None)], {3: validated("2026-01-01T08:01:00Z")})
    result = select(gh)
    assert result["candidate"] == "" and "within the interval" in result["reason"]
    assert select(gh, fullRunIntervalHours=3)["candidate"] == HEAD


@pytest.mark.parametrize("conclusion", ["success", "failure"])
def test_full_candidate_skips_a_head_a_full_run_already_tested(conclusion: str) -> None:
    gh = candidate_gh(
        [full_run(3, conclusion=conclusion, updated="2026-01-01T02:00:00Z")],
        {3: validated("2026-01-01T01:00:00Z", conclusion)},
    )
    result = select(gh)
    assert result["candidate"] == "" and "already tested" in result["reason"]


def test_full_candidate_ignores_this_run_cancelled_targeted_and_skipping_runs() -> None:
    runs = [
        full_run(99),
        full_run(4, conclusion="cancelled"),
        full_run(5, event="workflow_dispatch", title=f"Targeted CI {HEAD}"),
        full_run(6, updated="2026-01-01T11:31:00Z"),
        {**full_run(7), "path": ".github/workflows/other.yml"},
    ]
    gh = candidate_gh(runs, {6: SKIPPED})
    assert select(gh) == {"candidate": HEAD, "suites": ""}
    assert not any(re.search(r"/runs/(99|4|5|7)/", call) for call in gh.calls)


def test_full_candidate_counts_untargeted_dispatches_as_validations() -> None:
    gh = candidate_gh([full_run(3, OLD, event="workflow_dispatch")], {3: validated("2026-01-01T09:00:00Z")})
    assert select(gh)["candidate"] == ""


def test_full_candidate_leaves_a_superseded_head_to_the_newer_run() -> None:
    gh = candidate_gh([], {}, status="ahead")
    assert select(gh)["candidate"] == ""
    with pytest.raises(BlockedError, match="not reachable"):
        select(candidate_gh([], {}, status="diverged"))


def test_full_candidate_dispatch_validates_the_exact_commit_and_suites() -> None:
    gh = candidate_gh([], {}, status="ahead")
    assert select(gh, "workflow_dispatch", {"inputs": {"ref": HEAD, "suites": ""}}) == {"candidate": HEAD, "suites": ""}
    assert select(gh, "workflow_dispatch", {"inputs": {"suites": "checks"}}) == {"candidate": HEAD, "suites": "checks"}
    with pytest.raises(BlockedError, match="distinct"):
        select(gh, "workflow_dispatch", {"inputs": {"suites": "nope"}})


@pytest.mark.parametrize(
    ("event_name", "event"),
    [
        ("push", {"ref": "refs/heads/other", "after": HEAD}),
        ("push", {"ref": "refs/heads/main", "after": OLD}),
        ("pull_request", {}),
    ],
)
def test_full_candidate_rejects_unknown_events_and_push_subjects(event_name: str, event: dict[str, Any]) -> None:
    with pytest.raises(BlockedError):
        select(candidate_gh([], {}), event_name, event)


def test_full_candidate_cli_writes_outputs(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gh = candidate_gh([], {})
    monkeypatch.setattr(sdlc_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(sdlc_ci, "repository", lambda: REPO)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"ref": "refs/heads/main", "after": HEAD}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert sdlc_ci.main(["full-candidate", "--ref", HEAD, "--run", "99"]) == 0
    assert outputs(tmp_path) == {"candidate": HEAD, "suites": ""}
    assert sdlc_ci.main(["full-candidate", "--ref", HEAD]) == 2


# Merge freeze.


def freeze_gh(runs: list[dict[str, Any]], jobs: dict[int, Any] | None = None) -> FakeGh:
    def history(page: int) -> dict[str, Any]:
        return {"workflow_runs": runs[(page - 1) * 100 : page * 100]}

    routes: dict[str, Any] = {f"{WORKFLOW_RUNS}?branch=main&status=completed": history}
    for run in runs:
        routes[f"{RUNS}/{run['id']}/jobs?filter=latest"] = (jobs or {}).get(run["id"], validated())
    return FakeGh(routes)


ISSUE = {"number": 9, "createdAt": "2026-01-01T00:05:00Z"}


def cycle(run_id: int, conclusion: str = "failure", **fields: Any) -> dict[str, Any]:
    return full_run(
        run_id, event="schedule", conclusion=conclusion, updated=f"2026-01-01T{run_id:02d}:00:00Z", **fields
    )


@pytest.mark.parametrize(
    ("conclusions", "frozen"),
    [
        ([], False),
        (["failure"], False),
        (["failure", "failure"], True),
        (["failure", "success", "failure"], False),
        (["success", "failure", "failure"], False),
        (["failure", "cancelled", "failure"], True),
        (["failure", "skipped", "failure"], True),
    ],
)
def test_freeze_requires_the_two_latest_automatic_runs_to_fail(conclusions: list[str], frozen: bool) -> None:
    runs = [cycle(len(conclusions) - index, conclusion) for index, conclusion in enumerate(conclusions)]
    assert full_failure_freeze(freeze_gh(runs), [ISSUE], config()) == (ISSUE if frozen else None)


@pytest.mark.parametrize(
    ("opened", "frozen"),
    [("2026-01-01T03:59:59Z", True), ("2026-01-01T04:00:00Z", False), ("2026-01-01T05:00:00Z", False)],
)
def test_freeze_requires_the_latest_failure_after_the_issue(opened: str, frozen: bool) -> None:
    issue = {"number": 9, "createdAt": opened}
    later = {"number": 12, "createdAt": "2026-01-01T06:00:00Z"}
    result = full_failure_freeze(freeze_gh([cycle(4), cycle(2)]), [issue, later], config())
    assert result == (issue if frozen else None)


def test_freeze_returns_the_oldest_issue_filed_before_the_latest_failure() -> None:
    older = {"number": 3, "createdAt": "2025-12-31T00:00:00Z"}
    result = full_failure_freeze(freeze_gh([cycle(4), cycle(2)]), [older, ISSUE], config())
    assert result == {"number": 3, "createdAt": "2025-12-31T00:00:00Z"}


def test_freeze_counts_push_runs_and_ignores_dispatched_runs() -> None:
    push = {**cycle(3), "event": "push"}
    dispatched = {**cycle(2), "event": "workflow_dispatch"}
    gh = freeze_gh([push, dispatched, cycle(1)])
    assert full_failure_freeze(gh, [ISSUE], config()) == ISSUE
    assert not any("/runs/2/" in call for call in gh.calls)
    assert full_failure_freeze(freeze_gh([push, {**dispatched, "conclusion": "success"}]), [ISSUE], config()) is None


def test_freeze_reads_no_history_without_an_open_failure_issue() -> None:
    gh = freeze_gh([cycle(2), cycle(1)])
    assert full_failure_freeze(gh, [], config()) is None
    assert gh.calls == []


def test_freeze_ignores_successful_runs_that_validated_nothing_and_paginates() -> None:
    runs = [cycle(5, "skipped", title=f"Full CI {HEAD}") for _ in range(100)]
    runs = [{**run, "id": 1000 + index} for index, run in enumerate(runs)]
    runs += [cycle(4, "success"), cycle(3), cycle(2)]
    gh = freeze_gh(runs, {4: SKIPPED})
    assert full_failure_freeze(gh, [ISSUE], config()) == ISSUE
    assert sum("status=completed" in call for call in gh.calls) == 2


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"event": "pull_request"}, "Unexpected full run subject"),
        ({"head_branch": "other"}, "Unexpected full run subject"),
        ({"status": "in_progress"}, "Unexpected full run subject"),
        ({"conclusion": None}, "Unknown full run conclusion"),
        ({"updated_at": "yesterday"}, "unreadable"),
    ],
)
def test_freeze_blocks_on_invalid_run_readback(override: dict[str, Any], message: str) -> None:
    gh = freeze_gh([{**cycle(2), **override}, cycle(1)])
    with pytest.raises(BlockedError, match=message):
        full_failure_freeze(gh, [ISSUE], config())


def test_freeze_blocks_on_duplicate_missing_or_unreadable_history() -> None:
    with pytest.raises(BlockedError, match="Duplicate"):
        full_failure_freeze(freeze_gh([cycle(1), cycle(1)]), [ISSUE], config())
    broken = FakeGh({f"{WORKFLOW_RUNS}?branch=main&status=completed": {"total_count": 0}})
    with pytest.raises(BlockedError, match="unreadable"):
        full_failure_freeze(broken, [ISSUE], config())
    failing = FakeGh({f"{WORKFLOW_RUNS}?branch=main&status=completed": BlockedError("GitHub runs failed")})
    with pytest.raises(BlockedError, match="GitHub runs failed"):
        full_failure_freeze(failing, [ISSUE], config())


# Previews.


def preview_gh(tags: list[dict[str, Any]] | None = None, run: dict[str, Any] | None = None, jobs: Any = None) -> FakeGh:
    tagging = {
        "jobs": [
            *validated()["jobs"],
            {"name": "tag-preview", "conclusion": None},
        ]
    }
    return FakeGh(
        {
            f"{RUNS}/7": run or full_run(7, status="in_progress", conclusion=None),
            f"{RUNS}/7/attempts/1/jobs": tagging if jobs is None else jobs,
            f"repos/{REPO}/compare/{HEAD}...main": {"status": "ahead"},
        },
        tags,
    )


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ([], "v0.1.0-preview.1"),
        ([preview("v0.1.0-preview.1", OLD), preview("v0.1.0-preview.2", BASE)], "v0.1.0-preview.3"),
        ([release("v0.1.0", OLD), preview("v0.1.0-preview.1", OLD)], "v0.2.0-preview.1"),
        ([release("v0.1.0", OLD, "major")], "v1.0.0-preview.1"),
        ([release("v1.2.0", OLD, "patch"), release("v0.9.0", BASE, "major")], "v1.2.1-preview.1"),
        ([lightweight("v2.0.0", OLD), lightweight("other", BASE)], "v2.1.0-preview.1"),
    ],
)
def test_preview_tag_names_the_next_version_after_the_newest_release(tags: list[dict[str, Any]], expected: str) -> None:
    gh = preview_gh(tags)
    assert preview_tag(gh, config(), HEAD, HEAD, 7, 1) == {"state": "created", "tag": expected, "commit": HEAD}
    (written,) = gh.writes("/git/tags")
    assert written["object"] == HEAD and written["type"] == "commit"
    assert f"Full CI run: https://github.com/{REPO}/actions/runs/7\nAttempt: 1" in written["message"]
    assert gh.writes("/git/refs") == [{"ref": f"refs/tags/{expected}", "sha": "tag-0"}]


def test_preview_tag_is_idempotent_per_commit() -> None:
    gh = preview_gh([preview("v0.1.0-preview.1", HEAD)])
    assert preview_tag(gh, config(), HEAD, HEAD, 7, 1)["state"] == "exists"
    assert gh.posted == []


def test_preview_tag_requires_the_exact_validated_commit_before_any_read() -> None:
    gh = preview_gh()
    with pytest.raises(BlockedError, match="exact validated"):
        preview_tag(gh, config(), HEAD, BASE, 7, 1)
    assert gh.calls == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("display_title", f"Targeted CI {HEAD}"),
        ("conclusion", "failure"),
        ("run_attempt", 2),
        ("path", ".github/workflows/ci.yml"),
        ("head_branch", "feature"),
        ("event", "pull_request"),
        ("repository", {"full_name": "fork/app"}),
    ],
)
def test_preview_tag_rejects_targeted_failed_or_foreign_runs_before_writing(field: str, value: Any) -> None:
    gh = preview_gh(run={**full_run(7, status="in_progress", conclusion=None), field: value})
    with pytest.raises(BlockedError, match="untargeted full run"):
        preview_tag(gh, config(), HEAD, HEAD, 7, 1)
    assert gh.posted == []


@pytest.mark.parametrize(
    ("jobs", "match"),
    [
        ({"jobs": validated(conclusion="failure")["jobs"][:-1]}, "CI gate"),
        (validated(conclusion="failure"), "CI gate"),
        (
            {"jobs": [*validated()["jobs"], {"name": "validate / Extra", "conclusion": "cancelled"}]},
            "failed or cancelled",
        ),
    ],
)
def test_preview_tag_requires_a_green_validation_attempt(jobs: dict[str, Any], match: str) -> None:
    gh = preview_gh(jobs=jobs)
    with pytest.raises(BlockedError, match=match):
        preview_tag(gh, config(), HEAD, HEAD, 7, 1)
    assert gh.posted == []


def test_preview_tag_refuses_an_unconfirmed_tag() -> None:
    gh = preview_gh()
    gh.pending_tags = {}

    def broken(path: str, data: Any) -> Any:
        gh.posted.append((path, data))
        return {"sha": "tag-0"}

    gh._write = broken  # type: ignore[method-assign]
    with pytest.raises(BlockedError, match="readback"):
        preview_tag(gh, config(), HEAD, HEAD, 7, 1)


# Bless.


def bless_gh(
    tags: list[dict[str, Any]],
    runs: dict[int, dict[str, Any]] | None = None,
    jobs: dict[int, Any] | None = None,
    releases: list[dict[str, Any]] | None = None,
) -> FakeGh:
    routes: dict[str, Any] = {
        f"repos/{REPO}/compare/*": {"status": "ahead"},
        f"repos/{REPO}/releases": releases or [],
    }
    for run_id, run in (runs or {5: full_run(5)}).items():
        routes[f"{RUNS}/{run_id}"] = run
        routes[f"{RUNS}/{run_id}/jobs?filter=latest"] = (jobs or {}).get(run_id, validated())
    return FakeGh(routes, tags)


@pytest.mark.parametrize("bump", ["minor", "major", "patch"])
def test_bless_tags_the_preview_commit_and_publishes_the_release(bump: str) -> None:
    gh = bless_gh([preview("v0.1.0-preview.2", HEAD)])
    result = bless(gh, config(), "v0.1.0-preview.2", bump, 11)
    assert result["state"] == "blessed" and result["version"] == "v0.1.0" and result["commit"] == HEAD
    (tag,) = gh.writes("/git/tags")
    assert tag["tag"] == "v0.1.0" and tag["object"] == HEAD
    assert f"Next version bump: {bump}\n" in tag["message"] and "Preview: v0.1.0-preview.2" in tag["message"]
    assert "actions/runs/11" in tag["message"]
    assert gh.writes("/releases") == [{"tag_name": "v0.1.0", "name": "v0.1.0", "generate_release_notes": True}]
    assert not any("/jobs" in path or "/rerun" in path for path, _ in gh.posted)


def test_bless_candidate_outputs_the_commit_and_version_without_writing() -> None:
    gh = bless_gh([preview("v0.1.0-preview.2", HEAD)])
    assert bless_candidate(gh, config(), "v0.1.0-preview.2") == {"candidate": HEAD, "version": "v0.1.0"}
    assert gh.posted == []


def test_bless_resumes_without_moving_an_existing_release_tag() -> None:
    url = f"https://github.com/{REPO}/releases/tag/v0.1.0"
    gh = bless_gh(
        [preview("v0.1.0-preview.2", HEAD), release("v0.1.0", HEAD)], releases=[{"tag_name": "v0.1.0", "html_url": url}]
    )
    assert bless(gh, config(), "v0.1.0-preview.2", "minor", 11)["url"] == url
    assert gh.posted == []
    moved = bless_gh([preview("v0.1.0-preview.2", HEAD), release("v0.1.0", OLD)])
    with pytest.raises(BlockedError, match="another commit"):
        bless(moved, config(), "v0.1.0-preview.2", "minor", 11)
    assert moved.posted == []


@pytest.mark.parametrize("name", ["v0.1.0", "latest", "v0.1.0-preview.0", "v0.1.0-rc.1"])
def test_bless_refuses_a_non_preview_input_before_any_read(name: str) -> None:
    gh = bless_gh([])
    with pytest.raises(BlockedError, match="preview tag named"):
        bless(gh, config(), name, "minor", 11)
    assert gh.calls == []


def test_bless_rejects_an_unknown_bump_before_any_read() -> None:
    gh = bless_gh([])
    with pytest.raises(BlockedError, match="bump"):
        bless(gh, config(), "v0.1.0-preview.1", "huge", 11)
    assert gh.calls == []


@pytest.mark.parametrize(
    ("tags", "match"),
    [
        ([], "not an existing"),
        ([lightweight("v0.1.0-preview.1", HEAD)], "not an existing"),
        ([annotated("v0.1.0-preview.1", HEAD, "Preview")], "records no full CI run"),
        ([preview("v0.2.0-preview.1", HEAD)], "next version v0.1.0"),
    ],
)
def test_bless_refuses_missing_unrecorded_or_out_of_sequence_previews(tags: list[dict[str, Any]], match: str) -> None:
    with pytest.raises(BlockedError, match=match):
        bless(bless_gh(tags), config(), tags[0]["name"] if tags else "v0.1.0-preview.1", "minor", 11)


@pytest.mark.parametrize(
    ("run", "jobs"),
    [
        (full_run(5, conclusion="failure"), validated()),
        (full_run(5, title=f"Targeted CI {HEAD}", event="workflow_dispatch"), validated()),
        (full_run(5, status="in_progress", conclusion=None), validated()),
        (full_run(5), {"jobs": [*validated()["jobs"], {"name": "validate / Load", "conclusion": "skipped"}]}),
        (full_run(5), {"jobs": [{"name": "validate / CI gate", "conclusion": "success"}]}),
    ],
)
def test_bless_refusal_names_the_newest_qualifying_preview(run: dict[str, Any], jobs: dict[str, Any]) -> None:
    tags = [
        preview("v0.1.0-preview.1", OLD, 3),
        preview("v0.1.0-preview.2", BASE, 4),
        preview("v0.1.0-preview.3", HEAD, 5),
    ]
    runs = {3: full_run(3, OLD), 4: full_run(4, BASE, conclusion="failure"), 5: {**run, "head_sha": HEAD}}
    gh = bless_gh(tags, runs, {5: jobs})
    with pytest.raises(
        BlockedError, match=r"preview.3 cannot be blessed.*newest preview that qualifies is v0\.1\.0-preview\.1"
    ):
        bless(gh, config(), "v0.1.0-preview.3", "minor", 11)
    assert gh.posted == []
    lonely = bless_gh([tags[2]], {5: runs[5]}, {5: jobs})
    with pytest.raises(BlockedError, match="no preview qualifies yet"):
        bless(lonely, config(), "v0.1.0-preview.3", "minor", 11)


# Full-run failures.


def contract_sections(body: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current = None
    for line in body.splitlines():
        heading = re.fullmatch(r"(#{1,6}) (.+)", line)
        if heading:
            assert len(heading[1]) == 3, line
            current = heading[2]
            assert current not in sections
            sections[current] = []
        elif current:
            sections[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def gate_rows(text: str) -> list[list[str]]:
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in text.splitlines() if "|" in line]
    return [row for row in rows if row[0].casefold() != "criterion" and not set("".join(row)) <= set("-: ")]


def assert_valid_contract(body: str, branch: str) -> None:
    sections = contract_sections(body)
    assert list(sections) == list(CONTRACT_HEADINGS)
    assert all(sections.values())
    assert sections["PR target"] == branch
    rows = gate_rows(sections["Gates"])
    assert rows and all(len(row) == 6 for row in rows)
    assert all(row[1] in {"required", "advisory"} for row in rows)
    for row in rows:
        if row[1] == "required":
            assert not re.search(r"\bCI\b|premerge|merged?\b|full run", " ".join(row[2:5]), re.I), row


def failure_gh(
    repo: Path,
    *,
    issues: list[dict[str, Any]] | None = None,
    tags: Any = None,
    jobs: Any = None,
    run: dict[str, Any] | None = None,
) -> tuple[FakeGh, str, str]:
    base = run_git(repo, "rev-parse", "HEAD")
    commit_file(repo, "src/app.py", "code")
    head = commit_file(repo, "docs/a.md", "docs")
    failed_jobs = {
        "jobs": [
            {"name": "select", "conclusion": "success"},
            {"name": "validate / Tests", "conclusion": "failure"},
            {"name": "validate / Load ### Gates | @someone", "conclusion": "timed_out"},
            {"name": "validate / CI gate", "conclusion": "failure"},
            {"name": "tag-preview", "conclusion": "skipped"},
        ]
    }
    gh = FakeGh(
        {
            f"{RUNS}/7": run or full_run(7, head, event="schedule", conclusion="failure"),
            f"{RUNS}/7/attempts/1/jobs": failed_jobs if jobs is None else jobs,
            f"repos/{REPO}/commits/*": [],
            f"repos/{REPO}/issues?labels=ci-full-failure&state=open&sort=created&direction=asc": issues or [],
            f"repos/{REPO}/labels": [{"name": "agent-intake"}],
        },
        [preview("v0.1.0-preview.1", base)] if tags is None else tags,
    )
    return gh, base, head


def test_full_failure_creates_a_valid_escaped_contract(kit: Path) -> None:
    gh, base, head = failure_gh(kit)
    result = full_failure(gh, CiConfig(sdlc_ci.load_config(kit)), head, 7, 1)
    assert result == {"state": "created", "issue": f"https://github.com/{REPO}/issues/42"}
    (issue,) = gh.writes("/issues")
    assert issue["title"] == "[CI] Full CI failed on main"
    assert issue["labels"] == ["ci-full-failure", "agent-intake"]
    body = issue["body"]
    assert_valid_contract(body, "main")
    assert f"https://github.com/{REPO}/actions/runs/7" in body and "(attempt 1)" in body
    assert f"`{head}`" in body and f"`{base}..{head}` (2 first-parent commits)" in body
    assert "`v0.1.0-preview.1`" in body
    assert "- validate / Tests" in body and "@someone" not in body and "&#64;someone" in body
    assert (
        "validate / CI gate" in body
        and "select" not in contract_sections(body)["Work"].split("**Failed jobs:**")[1].split("**Candidate")[0]
    )
    candidates = contract_sections(body)["Work"].split("**Candidate commits**")[1]
    assert re.search(r"`[0-9a-f]{40}` \(no associated pull request\); suites: checks", candidates)
    assert f"`{head}` (no associated pull request); suites: none" in candidates
    assert gh.writes("/labels") == [
        {"name": "ci-full-failure", "color": "b60205", "description": "Failed full CI run to fix"}
    ]
    # No lane, approval or Ready: the Project Assistant approves and dispatches the contract.
    assert [path for path, _ in gh.posted] == [f"repos/{REPO}/labels", f"repos/{REPO}/issues"]
    assert "graphql" not in gh.calls[gh.calls.index(f"repos/{REPO}/labels") :]


def test_full_failure_links_candidates_to_their_merged_pull_requests(kit: Path) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes = {
        f"repos/{REPO}/commits/{head}/pulls": [{"number": 31, "merge_commit_sha": head, "base": {"ref": "main"}}],
        **gh.routes,
    }
    full_failure(gh, config(), head, 7, 1)
    assert f"`{head}` (#31); suites: none" in gh.writes("/issues")[0]["body"]


def test_full_failure_comments_on_the_open_failure_issue(kit: Path) -> None:
    open_issue = {"number": 8, "html_url": "https://github.com/octo/app/issues/8"}
    newer = {"number": 10, "html_url": "https://github.com/octo/app/issues/10"}
    pull = {"number": 11, "pull_request": {}, "html_url": "x"}
    gh, base, head = failure_gh(kit, issues=[pull, open_issue, newer])
    assert full_failure(gh, config(), head, 7, 1) == {"state": "commented", "issue": open_issue["html_url"]}
    assert gh.writes("/issues") == [] and gh.writes("/labels") == []
    (comment,) = gh.writes("/issues/8/comments")
    assert "Full CI failed again." in comment["body"] and f"`{base}..{head}`" in comment["body"]
    assert "- validate / Tests" in comment["body"] and "suites: checks" in comment["body"]


def test_full_failure_before_any_preview_ranges_over_the_failed_commit(kit: Path) -> None:
    gh, _, head = failure_gh(kit, tags=[])
    full_failure(gh, config(), head, 7, 1)
    body = gh.writes("/issues")[0]["body"]
    parent = run_git(kit, "rev-parse", "HEAD^")
    assert f"`{parent}..{head}` (1 first-parent commits)" in body and "No preview exists yet" in body


def test_full_failure_reports_without_unreadable_evidence(kit: Path) -> None:
    gh, _, head = failure_gh(kit, tags=BlockedError("tags unreadable"), jobs=BlockedError("jobs unreadable"))
    result = full_failure(gh, config(), head, 7, 1)
    assert result["state"] == "created"
    assert "tags unreadable" in result["evidence"] and "jobs unreadable" in result["evidence"]
    body = gh.writes("/issues")[0]["body"]
    assert_valid_contract(body, "main")
    assert "Failed jobs unavailable" in body and "range: unknown" in body


def test_full_failure_reports_when_candidates_cannot_be_read(kit: Path) -> None:
    gh, _, head = failure_gh(kit, tags=[preview("v0.1.0-preview.1", "d" * 40)])
    result = full_failure(gh, config(), head, 7, 1)
    assert "candidate commits" in result["evidence"]
    assert "Candidates unavailable" in gh.writes("/issues")[0]["body"]


@pytest.mark.parametrize(
    "override",
    [
        {"conclusion": "success"},
        {"conclusion": "cancelled"},
        {"status": "in_progress", "conclusion": None},
        {"run_attempt": 2},
    ],
)
def test_full_failure_ignores_other_conclusions_and_stale_attempts(kit: Path, override: dict[str, Any]) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes[f"{RUNS}/7"] = {**gh.routes[f"{RUNS}/7"], **override}
    assert full_failure(gh, config(), head, 7, 1)["state"] == "ignored"
    assert gh.posted == []


@pytest.mark.parametrize(
    "override",
    [
        {"event": "workflow_dispatch"},
        {"head_branch": "feature"},
        {"head_sha": OLD},
        {"path": ".github/workflows/ci.yml"},
        {"repository": {"full_name": "fork/app"}},
    ],
)
def test_full_failure_rejects_wrong_subjects(kit: Path, override: dict[str, Any]) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes[f"{RUNS}/7"] = {**gh.routes[f"{RUNS}/7"], **override}
    with pytest.raises(BlockedError, match="automatic main full run"):
        full_failure(gh, config(), head, 7, 1)
    assert gh.posted == []


def test_full_failure_cli_that_cannot_file_fails_visibly(
    kit: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    gh, _, head = failure_gh(kit)
    gh.fail_posts = {"/issues"}
    monkeypatch.setattr(sdlc_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(sdlc_ci, "repository", lambda: REPO)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert sdlc_ci.main(["full-failure", "--ref", head, "--run", "7", "--attempt", "1"]) == 2
    out = capsys.readouterr().out
    assert "::error title=Full CI run 7 failed and was not reported::" in out and "HTTP 403" in out
    assert "Full CI run 7 failed and was not reported" in summary.read_text()


def test_full_failure_cli_warns_when_evidence_is_missing(
    kit: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh, _, head = failure_gh(kit, tags=BlockedError("tags unreadable"))
    monkeypatch.setattr(sdlc_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(sdlc_ci, "repository", lambda: REPO)
    assert sdlc_ci.main(["full-failure", "--ref", head, "--run", "7", "--attempt", "1"]) == 0
    assert "::warning title=Full CI failure reported without full evidence::" in capsys.readouterr().out


def test_failure_template_is_a_valid_contract_for_any_default_branch() -> None:
    template = (TEMPLATE / ".github/agentic-sdlc/full-ci-failure.md").read_text()
    assert template.endswith("\n") and not template.endswith("\n\n")
    assert "{{" not in template
    values = {
        name: "x"
        for name in ("run_id", "run_url", "attempt", "head", "baseline", "range", "failures", "candidates", "label")
    }
    assert_valid_contract(template.format(default_branch="trunk", **values), "trunk")


# Workflow templates.


def workflow(name: str) -> dict[str, Any]:
    text = (WORKFLOWS / name).read_text().replace("{{DEFAULT_BRANCH}}", "main")
    text = text.replace("{{TEST_SETUP}}\n", "").replace("{{TEST_COMMAND}}", "make test")
    data = yaml.safe_load(text)
    data["on"] = data.pop(True)
    return dict(data)


def test_template_workflows_are_the_full_ci_set() -> None:
    assert sorted(path.name for path in WORKFLOWS.glob("*.yml")) == [
        "bless.yml",
        "ci.yml",
        "full-ci-failure.yml",
        "full-ci.yml",
    ]


def test_template_workflow_gate_depends_on_every_configured_job() -> None:
    text = (WORKFLOWS / "ci.yml").read_text()
    data = json.loads(
        (TEMPLATE / ".github/agentic-sdlc/config.json")
        .read_text()
        .replace("{{DEFAULT_BRANCH}}", "main")
        .replace("{{TRUSTED_AUTHORS}}", "")
    )
    ci = CiConfig({**DEFAULTS, **data})
    gate = workflow("ci.yml")["jobs"]["gate"]
    assert ci.all_jobs <= set(gate["needs"])
    assert ci.all_jobs <= set(workflow("ci.yml")["jobs"])
    assert gate["name"] == ci.gate_job and gate["if"].startswith("always() && ")
    assert "!github.event.pull_request.draft" in gate["if"]
    pr = "github.event.pull_request"
    subject = f"{pr}.head.ref, {pr}.number, {pr}.head.sha, {pr}.base.sha"
    assert f"format('#{{0}} · PR {{1}} · {{2}}/{{3}}', {subject})" in text
    assert "format('Exact CI {0}', inputs.ref)" in text


def test_template_ci_is_a_draft_gated_pr_fast_gate_and_an_exact_commit_call() -> None:
    data = workflow("ci.yml")
    assert data["name"] == "CI"
    assert data["on"]["pull_request"] == {
        "branches": ["main"],
        "types": ["opened", "synchronize", "reopened", "ready_for_review"],
    }
    call = data["on"]["workflow_call"]
    assert call["inputs"]["ref"]["required"] is True and call["inputs"]["suites"]["required"] is False
    assert call["outputs"]["validated_commit"]["value"] == "${{ jobs.gate.outputs.candidate }}"
    assert data["jobs"]["scope"]["if"] == "github.event_name != 'pull_request' || !github.event.pull_request.draft"
    assert all(job["runs-on"] == "ubuntu-latest" for job in data["jobs"].values())


def test_template_full_ci_selects_validates_and_tags_only_untargeted_successes() -> None:
    data = workflow("full-ci.yml")
    assert data["name"] == "Full CI"
    assert data["run-name"] == "${{ inputs.suites && 'Targeted CI' || 'Full CI' }} ${{ inputs.ref || github.sha }}"
    assert data["on"]["push"] == {"branches": ["main"]} and data["on"]["schedule"] == [{"cron": "41 * * * *"}]
    assert set(data["on"]["workflow_dispatch"]["inputs"]) == {"ref", "suites"}
    assert "workflow_dispatch" in data["concurrency"]["group"] and data["concurrency"]["cancel-in-progress"] is False
    jobs = data["jobs"]
    assert jobs["validate"]["uses"] == "./.github/workflows/ci.yml" and jobs["validate"]["needs"] == "select"
    assert jobs["validate"]["with"]["suites"] == "${{ needs.select.outputs.suites }}"
    assert jobs["tag-preview"]["if"] == "needs.validate.result == 'success' && needs.select.outputs.suites == ''"
    assert (
        "full-candidate" in jobs["select"]["steps"][-1]["run"]
        and "preview-tag" in jobs["tag-preview"]["steps"][-1]["run"]
    )
    assert "timeout-minutes" in jobs["select"] and jobs["select"]["timeout-minutes"] <= 10


def test_template_tag_writing_steps_prefer_the_release_token() -> None:
    for name, job in (("full-ci.yml", "tag-preview"), ("bless.yml", "bless")):
        step = workflow(name)["jobs"][job]["steps"][-1]
        assert step["env"]["GH_TOKEN"] == "${{ secrets.AGENTIC_SDLC_RELEASE_TOKEN || github.token }}"
        assert "workflows" in (WORKFLOWS / name).read_text()


def test_template_failure_reporter_follows_failed_automatic_full_runs() -> None:
    data = workflow("full-ci-failure.yml")
    assert data["on"]["workflow_run"] == {
        "workflows": [workflow("full-ci.yml")["name"]],
        "types": ["completed"],
        "branches": ["main"],
    }
    job = data["jobs"]["report"]
    assert "conclusion == 'failure'" in job["if"] and '["schedule", "push"]' in job["if"]
    assert job["permissions"]["issues"] == "write" and job["permissions"]["actions"] == "read"
    assert "full-failure" in job["steps"][-1]["run"]


def test_template_bless_selects_then_blesses_a_preview() -> None:
    data = workflow("bless.yml")
    inputs = data["on"]["workflow_dispatch"]["inputs"]
    assert inputs["preview"]["required"] is True and inputs["bump"]["options"] == ["minor", "major", "patch"]
    assert "bless-candidate" in data["jobs"]["select"]["steps"][-1]["run"]
    assert data["jobs"]["bless"]["needs"] == "select"
    assert "sdlc_ci.py bless --tag" in data["jobs"]["bless"]["steps"][-1]["run"]


def test_template_scripts_exist_where_workflows_call_them() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        for script in re.findall(r"python3 (\S+\.py)", path.read_text()):
            assert (TEMPLATE / script).is_file(), script
        for command in re.findall(r"sdlc_ci\.py ([a-z-]+)", path.read_text()):
            assert command in {
                "scope",
                "aggregate",
                "full-candidate",
                "preview-tag",
                "bless-candidate",
                "bless",
                "full-failure",
            }


def test_full_title_matches_the_full_workflow_run_name() -> None:
    assert sdlc_ci.FULL_TITLE.fullmatch(f"Full CI {HEAD}") and not sdlc_ci.FULL_TITLE.fullmatch(f"Targeted CI {HEAD}")
    assert DEFAULTS["ci"]["fullWorkflow"] == ".github/workflows/full-ci.yml"

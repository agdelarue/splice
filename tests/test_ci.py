from __future__ import annotations

import base64
import copy
import io
import json
import re
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import ROOT, TEMPLATE, VERSION, run_git
from delivery import ci as splice_ci
from delivery import contract
from delivery.ci import (
    CiConfig,
    aggregate,
    changed_paths,
    exact_suites,
    full_candidate,
    full_failure,
    full_failure_freeze,
    path_area,
    preview_tag,
    promote,
    promote_candidate,
    select_suites,
    tag_readback,
)
from delivery.common import DEFAULTS, BlockedError

HEAD, BASE, OLD = "a" * 40, "b" * 40, "c" * 40
REPO = "octo/app"
RUNS = f"repos/{REPO}/actions/runs"
FULL_PATH = ".github/workflows/preview-release.yml"
# A simulated rename of the Preview Release file, and another workflow whose default-branch runs look like full runs.
OLD_FULL, NEW_FULL = ".github/workflows/retired-full.yml", ".github/workflows/renamed-full.yml"
OTHER_WORKFLOW = ".github/workflows/preview-release-check.yml"
NOT_FOUND = "gh: Not Found (HTTP 404)"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
WORKFLOWS = TEMPLATE / ".github/workflows"
REUSABLE = ROOT / "kit/.github/workflows"
SPLICE_REPOSITORY = "agdelarue/splice"


PROFILES = {
    "tiers": {
        "low": {"model": "model-l", "effort": None, "budget": {"minimum": 25, "maximum": 200}},
        "medium": {"model": "model-m", "effort": "high", "budget": {"minimum": 200, "maximum": 800}},
    }
}


def config(executionProfiles: dict[str, Any] | None = None, **ci: Any) -> CiConfig:  # noqa: N803
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update(ci)
    data["executionProfiles"] = executionProfiles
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
        # Tag readbacks that answer 404 before a written tag becomes readable.
        self.lag = 0

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        self.calls.append(path)
        if data is not None:
            return self._write(path, data)
        if path.startswith((f"repos/{REPO}/git/ref/tags/", f"repos/{REPO}/git/tags/")):
            return self._tag_read(path)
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
        if "/contents/kit/.github/skills/splice-cli/interface-changes.json?" in path:
            # A repository recording no interface mappings, as GitHub answers for a missing file.
            raise BlockedError(f"GitHub {path} failed (exit 1): {NOT_FOUND}")
        raise AssertionError(f"unmapped read {path}")

    def download(self, path: str) -> bytes:
        self.calls.append(path)
        return bytes(self.routes[path])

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
            self.tags.append(annotated(tag["tag"], tag["object"], tag["message"], oid=data["sha"]))
            return {"ref": data["ref"]}
        if path.endswith("/issues"):
            return {"number": 42, "html_url": f"https://github.com/{REPO}/issues/42"}
        if path.endswith("/releases"):
            return {"html_url": f"https://github.com/{REPO}/releases/tag/{data['tag_name']}"}
        return {"html_url": "https://example.test/written"}

    def _tag_read(self, path: str) -> Any:
        name = path.removeprefix(f"repos/{REPO}/git/ref/tags/")
        found = [node for node in self.tags if node["name"] == name]
        if path.startswith(f"repos/{REPO}/git/tags/"):
            found = [node for node in self.tags if node["target"]["oid"] == path.rsplit("/", 1)[1]]
        if self.lag or not found:
            self.lag = max(0, self.lag - 1)
            raise BlockedError(f"GitHub {path} failed (exit 1): {NOT_FOUND}")
        target = found[0]["target"]
        if path.startswith(f"repos/{REPO}/git/tags/"):
            return {"tag": found[0]["name"], "object": {"type": "commit", "sha": target["target"]["oid"]}}
        return {"object": {"type": "tag" if target["__typename"] == "Tag" else "commit", "sha": target["oid"]}}

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.calls.append("graphql")
        if isinstance(self.tags, Exception):
            raise self.tags
        assert variables["owner"] == "octo" and variables["name"] == "app"
        page = {"nodes": copy.deepcopy(self.tags), "pageInfo": {"hasNextPage": False, "endCursor": None}}
        return {"repository": {"refs": page}}

    def writes(self, suffix: str) -> list[Any]:
        return [data for path, data in self.posted if path.endswith(suffix)]


def annotated(name: str, sha: str, message: str = "", oid: str = "t") -> dict[str, Any]:
    return {
        "name": name,
        "target": {"__typename": "Tag", "oid": oid, "message": message, "target": {"__typename": "Commit", "oid": sha}},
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
        "path": FULL_PATH,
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
            {"name": splice_ci.SELECT_JOB, "conclusion": "success", "completed_at": at},
            {"name": "validate / CI scope", "conclusion": conclusion},
            {"name": "validate / Tests", "conclusion": conclusion},
            {"name": "validate / gate / CI gate", "conclusion": conclusion},
        ]
    }


SKIPPED = {
    "jobs": [
        {"name": splice_ci.SELECT_JOB, "conclusion": "success", "completed_at": "2026-01-01T11:30:00Z"},
        {"name": "validate", "conclusion": "skipped"},
    ]
}


# Scope and gate.


@pytest.mark.parametrize(
    ("path", "area"),
    [
        (".github/workflows/pr-merge.yml", "full"),
        (".splice/config.json", "full"),
        ("docs/guide.md", "docs"),
        ("README.md", "docs"),
        ("src/deep/notes.md", "docs"),
        ("src/app.py", None),
        ("../escape", None),
        ("/abs/path", None),
    ],
)
@pytest.mark.spec("PLAN-SELECT-1")
@pytest.mark.spec("CONFIG-AREA-3")
def test_paths_map_to_first_matching_area(path: str, area: str | None) -> None:
    assert path_area(path, config()) == area


@pytest.mark.spec("PLAN-SELECT-1", "PLAN-SELECT-3")
def test_docs_only_selects_no_suites_and_unmapped_workflow_or_classifier_select_all() -> None:
    ci = config(suites={"lint": ["lint"], "tests": ["test"]}, areas={"docs": [], "full": ["*"]})
    assert select_suites(["docs/a.md"], ci)["suites"] == []
    assert select_suites(["src/app.py"], ci)["suites"] == ["lint", "tests"]
    assert select_suites([], ci)["suites"] == ["lint", "tests"]
    assert select_suites([".github/workflows/pr-merge.yml", "docs/a.md"], ci)["suites"] == ["lint", "tests"]
    assert select_suites([".github/splice/scripts/splice_ci.py"], ci)["suites"] == ["lint", "tests"]


@pytest.mark.spec("CI-GATE-1", "CI-FULL-2")
@pytest.mark.spec("CONFIG-SUITE-5")
def test_full_only_suites_never_run_on_prs_but_every_exact_run_selects_them() -> None:
    ci = config(suites={"tests": ["test"], "scale": ["scale"]}, fullOnlySuites=["scale"])
    assert select_suites(["src/app.py"], ci)["suites"] == ["tests"]
    assert select_suites([".github/workflows/pr-merge.yml"], ci)["suites"] == ["tests"]
    assert exact_suites("", ci) == ["tests", "scale"]
    assert exact_suites("scale", ci) == ["scale"]
    assert exact_suites("scale,tests", ci) == ["tests", "scale"]
    # An area may name a full-only suite: the PR stage still never selects it.
    scoped = config(
        suites={"tests": ["test"], "scale": ["scale"]},
        fullOnlySuites=["scale"],
        areas={"x": ["scale"]},
        areaRules=[{"area": "x", "paths": ["load/"]}],
    )
    assert select_suites(["load/a.py"], scoped)["suites"] == [] and select_suites(["load/a.py"], scoped)[
        "selected"
    ] == ["scale"]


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
@pytest.mark.spec("CONFIG-AREA-1", "CONFIG-AREA-2", "CONFIG-SUITE-6", "CONFIG-CI-2")
def test_invalid_configuration_is_refused(ci: dict[str, Any]) -> None:
    with pytest.raises(BlockedError):
        config(**ci)


@pytest.mark.spec("CI-GATE-1")
def test_renames_contribute_both_paths_and_bad_diffs_block() -> None:
    assert changed_paths("R100\0old.md\0src/new.py\0M\0a.txt\0") == ["old.md", "src/new.py", "a.txt"]
    for raw in ("M\0a.txt", "Z\0a.txt\0", "R100\0only\0"):
        with pytest.raises(BlockedError):
            changed_paths(raw)


def needs(suites: list[str], **results: str) -> dict[str, Any]:
    base: dict[str, Any] = {"scope": {"result": "success", "outputs": {"suites": json.dumps(suites)}}}
    base["test"] = {"result": results.get("test", "skipped")}
    return base


@pytest.mark.spec("CI-GATE-3")
def test_gate_requires_selected_jobs_and_accepts_unselected_skips() -> None:
    ci = config()
    aggregate(needs([]), ci)
    aggregate(needs(["checks"], test="success"), ci)
    for result in ("failure", "cancelled", "skipped"):
        with pytest.raises(BlockedError, match="test"):
            aggregate(needs(["checks"], test=result), ci)


@pytest.mark.spec("CI-GATE-3", "CI-GATE-4", "WF-GATE-2")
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
    directory = repo / ".splice"
    directory.mkdir(parents=True)
    (directory / "config.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "spliceVersion": VERSION,
                "ci": {"suites": {"checks": ["test"], "scale": ["load"]}, "fullOnlySuites": ["scale"]},
            }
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


@pytest.mark.spec("CI-GATE-1", "WF-SCOPE-1", "WF-SCOPE-3")
def test_scope_cli_pr_runs_only_pr_suites(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = run_git(kit, "rev-parse", "HEAD")
    head = commit_file(kit, "src/app.py", "code")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    assert splice_ci.main(["scope"]) == 0
    values = outputs(tmp_path)
    assert values["mode"] == "full" and values["suites"] == '["checks"]' and values["candidate"] == head
    assert values["base"] == base and values["targeted"] == "false"
    assert splice_ci.main(["scope", "--suites", "scale"]) == 2


@pytest.mark.spec("PLAN-SCOPE-1", "PLAN-SCOPE-2", "WF-SCOPE-4")
def test_scope_exposes_the_projects_command_output_for_the_same_selection(
    kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = run_git(kit, "rev-parse", "HEAD")
    head = commit_file(kit, "src/app.py", "code")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    seen = tmp_path / "seen.json"
    script = tmp_path / "lanes.py"
    script.write_text('import json, sys\ns = json.load(sys.stdin)\nprint(json.dumps({"lanes": len(s["suites"])}))\n')
    command = f"tee {seen} | python3 {script}"
    config = kit / ".splice/config.json"
    data = json.loads(config.read_text())
    config.write_text(json.dumps({**data, "ci": {**data["ci"], "scopeCommand": command}}))
    assert splice_ci.main(["scope"]) == 0
    assert outputs(tmp_path)["project"] == '{"lanes":1}'
    given = json.loads(seen.read_text())
    assert given["paths"] == ["src/app.py"] and given["areas"] == {"src/app.py": "unmapped"}
    assert given["suites"] == ["checks"] and given["mode"] == "full" and given["targeted"] is False
    config.write_text(json.dumps({**data, "ci": {**data["ci"], "scopeCommand": "echo not-json"}}))
    (tmp_path / "out").unlink()
    assert splice_ci.main(["scope"]) == 2


@pytest.mark.spec("WF-SCOPE-1")
def test_scope_cli_docs_pr_selects_no_suites(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = run_git(kit, "rev-parse", "HEAD")
    head = commit_file(kit, "docs/a.md", "docs")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    assert splice_ci.main(["scope"]) == 0
    assert outputs(tmp_path)["mode"] == "docs" and outputs(tmp_path)["suites"] == "[]"


@pytest.mark.spec("CI-FULL-2", "WF-SCOPE-2")
def test_scope_cli_exact_commit_selects_every_suite_or_a_targeted_subset(kit: Path, tmp_path: Path) -> None:
    head = run_git(kit, "rev-parse", "HEAD")
    assert splice_ci.main(["scope", "--ref", head]) == 0
    values = outputs(tmp_path)
    assert values["mode"] == "exact" and values["suites"] == '["checks", "scale"]' and values["targeted"] == "false"
    assert values["candidate"] == head and values["base"] == ""
    (tmp_path / "out").unlink()
    assert splice_ci.main(["scope", "--ref", head, "--suites", "scale"]) == 0
    assert outputs(tmp_path)["suites"] == '["scale"]' and outputs(tmp_path)["targeted"] == "true"


@pytest.mark.spec("WF-SCOPE-3")
def test_scope_cli_refuses_an_exact_commit_off_the_default_branch(kit: Path) -> None:
    unpushed = commit_file(kit, "src/app.py", "local only")
    assert splice_ci.main(["scope", "--ref", unpushed]) == 2


# Full-run selection.


def candidate_gh(runs: list[dict[str, Any]], jobs: dict[int, Any], status: str = "identical") -> FakeGh:
    routes: dict[str, Any] = {
        f"repos/{REPO}/compare/{HEAD}...main": {"status": status},
        f"repos/{REPO}/commits/{HEAD}": {"commit": {"committer": {"date": "2026-01-01T11:00:00Z"}}},
        f"{RUNS}?branch=main&created=*": {"workflow_runs": runs},
    }
    for run_id, value in jobs.items():
        routes[f"{RUNS}/{run_id}/jobs?filter=latest"] = value
    return FakeGh(routes)


def select(gh: FakeGh, event_name: str = "push", event: dict[str, Any] | None = None, **ci: Any) -> dict[str, str]:
    push = {"ref": "refs/heads/main", "after": HEAD}
    return full_candidate(gh, config(**ci), HEAD, 99, event_name, push if event is None else event, now=NOW)


@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1")
def test_full_candidate_selects_an_untested_head_after_the_interval() -> None:
    gh = candidate_gh([full_run(3, OLD)], {3: validated("2026-01-01T07:59:00Z")})
    assert select(gh) == {"candidate": HEAD, "suites": ""}
    assert select(gh, "schedule", {}) == {"candidate": HEAD, "suites": ""}
    # The history window reaches back from the earlier of the commit and the interval start by the lookback.
    assert any("created=%3E%3D2025-12-31T08%3A00%3A00Z" in call for call in gh.calls)


@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1")
def test_full_candidate_skips_within_the_interval_without_waiting() -> None:
    gh = candidate_gh([full_run(3, OLD, status="in_progress", conclusion=None)], {3: validated("2026-01-01T08:01:00Z")})
    result = select(gh)
    assert result["candidate"] == "" and "within the interval" in result["reason"]
    assert select(gh, fullRunIntervalHours=3)["candidate"] == HEAD


@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1", "WF-CALLER-5")
@pytest.mark.parametrize("event_name", ["push", "schedule"])
@pytest.mark.parametrize(
    ("version", "plugin", "selected"),
    [
        ("1.0.0", "1.0.0", True),
        ("0.25.0", "0.25.0", False),
        ("0.24.0", "0.24.0", False),
        ("1.0.0", "0.26.0", False),
        ("1.0", "1.0", False),
    ],
)
def test_full_candidate_release_version_bypasses_only_the_interval(
    event_name: str, version: str, plugin: str, selected: bool
) -> None:
    files = [{"path": "plugin.json", "key": "version"}, {"path": "marketplace.json", "key": "plugins.0.version"}]
    gh = candidate_gh([full_run(3, OLD)], {3: validated("2026-01-01T11:00:00Z")})
    gh.tags = [release("v0.25.0", OLD)]
    for path, data in (
        ("plugin.json", {"version": plugin}),
        ("marketplace.json", {"plugins": [{"version": version}]}),
    ):
        gh.routes[f"repos/{REPO}/contents/{path}?ref={HEAD}"] = {
            "content": base64.b64encode(json.dumps(data).encode()).decode()
        }
    result = select(gh, event_name, {} if event_name == "schedule" else None, versionFiles=files)
    assert result["candidate"] == (HEAD if selected else "")
    assert gh.posted == []
    if not selected:
        assert "within the interval" in result["reason"]
        assert "not a release commit" in result["reason"]


@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1", "WF-CALLER-5")
@pytest.mark.parametrize("state", ["tested", "superseded"])
def test_full_candidate_release_version_does_not_repeat_or_validate_a_superseded_head(state: str) -> None:
    gh = candidate_gh(
        [full_run(3)],
        {3: validated("2026-01-01T11:00:00Z")},
        status="ahead" if state == "superseded" else "identical",
    )
    gh.tags = [release("v0.25.0", OLD)]
    result = select(gh, versionFiles=[{"path": "plugin.json", "key": "version"}])
    assert result["candidate"] == ""
    assert ("already tested" if state == "tested" else "no longer") in result["reason"]
    assert not any("/contents/" in path for path in gh.calls)


@pytest.mark.parametrize("conclusion", ["success", "failure"])
@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1")
def test_full_candidate_skips_a_head_a_full_run_already_tested(conclusion: str) -> None:
    gh = candidate_gh(
        [full_run(3, conclusion=conclusion, updated="2026-01-01T02:00:00Z")],
        {3: validated("2026-01-01T01:00:00Z", conclusion)},
    )
    result = select(gh)
    assert result["candidate"] == "" and "already tested" in result["reason"]


@pytest.mark.spec("QUEUE-FULL-3")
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


def renamed() -> dict[str, Any]:
    """A Preview Release file renamed from OLD_FULL to NEW_FULL, the old file still recognized."""
    return {"fullWorkflow": NEW_FULL, "fullWorkflowAliases": [OLD_FULL]}


@pytest.mark.parametrize(
    ("path", "tested"), [(OLD_FULL, True), (f"{NEW_FULL}@refs/heads/main", True), (OTHER_WORKFLOW, False)]
)
def test_full_candidate_history_spans_a_rename_and_skips_another_workflow(path: str, tested: bool) -> None:
    run = {**full_run(3, updated="2026-01-01T02:00:00Z"), "path": path}
    gh = candidate_gh([run], {3: validated("2026-01-01T01:00:00Z")})
    assert select(gh, **renamed())["candidate"] == ("" if tested else HEAD)
    # Read repository-wide: a configured file not yet on the default branch is never asked for by name.
    assert not any("/actions/workflows/" in call for call in gh.calls)
    assert tested or not any("/runs/3/" in call for call in gh.calls)


@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-1")
def test_full_candidate_leaves_a_superseded_head_to_the_newer_run() -> None:
    gh = candidate_gh([], {}, status="ahead")
    assert select(gh)["candidate"] == ""
    with pytest.raises(BlockedError, match="not reachable"):
        select(candidate_gh([], {}, status="diverged"))


@pytest.mark.spec("QUEUE-FULL-1")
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


@pytest.mark.spec("WF-SELECT-1")
def test_full_candidate_cli_writes_outputs(kit: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gh = candidate_gh([], {})
    monkeypatch.setattr(splice_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"ref": "refs/heads/main", "after": HEAD}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert splice_ci.main(["full-candidate", "--ref", HEAD, "--run", "99"]) == 0
    assert outputs(tmp_path) == {"candidate": HEAD, "suites": ""}
    assert gh.posted == []
    assert splice_ci.main(["full-candidate", "--ref", HEAD]) == 2


def run_select_cli(gh: FakeGh, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, run_id: str = "99") -> int:
    monkeypatch.setattr(splice_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"ref": "refs/heads/main", "after": HEAD}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_RUN_ID", run_id)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    return splice_ci.main(["full-candidate", "--ref", HEAD, "--run", "99"])


def nothing_to_test_gh(reason: str) -> FakeGh:
    """Selection with nothing to test, under the real clock the command line reads."""
    recent = f"{datetime.now(UTC) - timedelta(minutes=5):%Y-%m-%dT%H:%M:%SZ}"
    if reason == "superseded":
        gh = candidate_gh([], {}, status="ahead")
    elif reason == "tested":
        gh = candidate_gh([full_run(3, updated=recent)], {3: validated(recent)})
    else:
        gh = candidate_gh([full_run(3, OLD, status="in_progress", conclusion=None)], {3: validated(recent)})
    gh.routes[f"repos/{REPO}/commits/{HEAD}"] = {"commit": {"committer": {"date": recent}}}
    return gh


@pytest.mark.parametrize(
    ("reason", "explained"),
    [("superseded", "no longer the main head"), ("tested", "already tested"), ("interval", "within the interval")],
)
@pytest.mark.spec("CI-FULL-1", "QUEUE-FULL-2", "WF-SELECT-1")
def test_full_candidate_cli_cancels_its_own_run_when_nothing_is_tested(
    kit: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reason: str,
    explained: str,
) -> None:
    gh = nothing_to_test_gh(reason)
    assert run_select_cli(gh, tmp_path, monkeypatch) == 0
    assert outputs(tmp_path) == {"candidate": "", "suites": ""}
    assert gh.posted == [(f"{RUNS}/99/cancel", {})]
    out = capsys.readouterr().out
    assert "::warning title=Full CI cancelled; nothing tested::" in out and explained in out
    assert json.loads(out.splitlines()[-1])["state"] == "cancelled"
    assert explained in (tmp_path / "summary.md").read_text()


@pytest.mark.parametrize(("run_id", "refused"), [("98", "only run 99 itself"), ("99", "HTTP 403")])
@pytest.mark.spec("QUEUE-FULL-2")
def test_full_candidate_cli_that_cannot_cancel_warns_without_failing(
    kit: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    run_id: str,
    refused: str,
) -> None:
    gh = candidate_gh([], {}, status="ahead")
    gh.fail_posts = {"/cancel"}
    assert run_select_cli(gh, tmp_path, monkeypatch, run_id) == 0
    assert outputs(tmp_path) == {"candidate": "", "suites": ""} and gh.posted == []
    assert (f"{RUNS}/99/cancel" in gh.calls) == (run_id == "99")
    out = capsys.readouterr().out
    assert "::warning title=Full CI tested nothing and was not cancelled::" in out and refused in out
    assert json.loads(out.splitlines()[-1])["state"] == "not-cancelled"


# Merge freeze.


def freeze_gh(runs: list[dict[str, Any]], jobs: dict[int, Any] | None = None) -> FakeGh:
    def history(page: int) -> dict[str, Any]:
        return {"workflow_runs": runs[(page - 1) * 100 : page * 100]}

    routes: dict[str, Any] = {f"{RUNS}?branch=main&status=completed": history}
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
@pytest.mark.spec("CI-LANE-6", "QUEUE-FREEZE-1")
def test_freeze_requires_the_two_latest_automatic_runs_to_fail(conclusions: list[str], frozen: bool) -> None:
    runs = [cycle(len(conclusions) - index, conclusion) for index, conclusion in enumerate(conclusions)]
    assert full_failure_freeze(freeze_gh(runs), [ISSUE], config()) == (ISSUE if frozen else None)


@pytest.mark.parametrize(
    ("opened", "frozen"),
    [("2026-01-01T03:59:59Z", True), ("2026-01-01T04:00:00Z", False), ("2026-01-01T05:00:00Z", False)],
)
@pytest.mark.spec("CI-LANE-6", "QUEUE-FREEZE-1")
def test_freeze_requires_the_latest_failure_after_the_issue(opened: str, frozen: bool) -> None:
    issue = {"number": 9, "createdAt": opened}
    later = {"number": 12, "createdAt": "2026-01-01T06:00:00Z"}
    result = full_failure_freeze(freeze_gh([cycle(4), cycle(2)]), [issue, later], config())
    assert result == (issue if frozen else None)


def test_freeze_returns_the_oldest_issue_filed_before_the_latest_failure() -> None:
    older = {"number": 3, "createdAt": "2025-12-31T00:00:00Z"}
    result = full_failure_freeze(freeze_gh([cycle(4), cycle(2)]), [older, ISSUE], config())
    assert result == {"number": 3, "createdAt": "2025-12-31T00:00:00Z"}


@pytest.mark.spec("QUEUE-FREEZE-1")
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


@pytest.mark.spec("QUEUE-FREEZE-1", "QUEUE-FULL-3")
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
    broken = FakeGh({f"{RUNS}?branch=main&status=completed": {"total_count": 0}})
    with pytest.raises(BlockedError, match="unreadable"):
        full_failure_freeze(broken, [ISSUE], config())
    failing = FakeGh({f"{RUNS}?branch=main&status=completed": BlockedError("GitHub runs failed")})
    with pytest.raises(BlockedError, match="GitHub runs failed"):
        full_failure_freeze(failing, [ISSUE], config())


def test_freeze_spans_a_rename_and_never_reads_another_workflow() -> None:
    runs = [
        {**cycle(5, "success"), "path": OTHER_WORKFLOW},
        {**cycle(4), "path": NEW_FULL},
        {**cycle(3), "path": OTHER_WORKFLOW, "event": "workflow_run"},
        {**cycle(2), "path": f"{OLD_FULL}@refs/heads/main"},
        {**cycle(1, "success"), "path": OLD_FULL},
    ]
    gh = freeze_gh(runs)
    assert full_failure_freeze(gh, [ISSUE], config(**renamed())) == ISSUE
    assert gh.calls[0] == f"{RUNS}?branch=main&status=completed&per_page=100&page=1"
    assert not any(re.search(r"/runs/(3|5)/", call) for call in gh.calls)
    # One failure on each side of the rename is no cycle once the new file's newest run succeeds.
    newer = freeze_gh([{**cycle(6, "success"), "path": NEW_FULL}, *runs])
    assert full_failure_freeze(newer, [ISSUE], config(**renamed())) is None


def test_freeze_ignores_runs_under_a_file_no_longer_recognized() -> None:
    retired = [{**cycle(2), "path": OLD_FULL}, {**cycle(1), "path": OLD_FULL}]
    assert full_failure_freeze(freeze_gh(retired), [ISSUE], config()) is None
    assert full_failure_freeze(freeze_gh([cycle(4), cycle(3), *retired]), [ISSUE], config()) == ISSUE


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
@pytest.mark.spec("CI-FULL-3", "QUEUE-PREVIEW-1")
def test_preview_tag_names_the_next_version_after_the_newest_release(tags: list[dict[str, Any]], expected: str) -> None:
    gh = preview_gh(tags)
    assert preview_tag(gh, config(), HEAD, HEAD, 7, 1) == {"state": "created", "tag": expected, "commit": HEAD}
    (written,) = gh.writes("/git/tags")
    assert written["object"] == HEAD and written["type"] == "commit"
    assert f"Full CI run: https://github.com/{REPO}/actions/runs/7\nAttempt: 1" in written["message"]
    assert gh.writes("/git/refs") == [{"ref": f"refs/tags/{expected}", "sha": "tag-0"}]


@pytest.mark.spec("CI-FULL-3", "QUEUE-PREVIEW-1")
def test_preview_tag_is_idempotent_per_commit() -> None:
    gh = preview_gh([preview("v0.1.0-preview.1", HEAD)])
    assert preview_tag(gh, config(), HEAD, HEAD, 7, 1)["state"] == "exists"
    assert gh.posted == []


@pytest.mark.spec("WF-TAG-1")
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
        ("path", ".github/workflows/pr-merge.yml"),
        ("head_branch", "feature"),
        ("event", "pull_request"),
        ("repository", {"full_name": "fork/app"}),
    ],
)
@pytest.mark.spec("CI-FULL-4")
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
@pytest.mark.spec("QUEUE-PREVIEW-1", "QUEUE-FULL-3")
def test_preview_tag_requires_a_green_validation_attempt(jobs: dict[str, Any], match: str) -> None:
    gh = preview_gh(jobs=jobs)
    with pytest.raises(BlockedError, match=match):
        preview_tag(gh, config(), HEAD, HEAD, 7, 1)
    assert gh.posted == []


@pytest.mark.parametrize(("path", "accepted"), [(OLD_FULL, True), (NEW_FULL, True), (OTHER_WORKFLOW, False)])
def test_preview_tag_verifies_its_own_run_under_any_recognized_file(path: str, accepted: bool) -> None:
    gh = preview_gh(run={**full_run(7, status="in_progress", conclusion=None), "path": path})
    if accepted:
        assert preview_tag(gh, config(**renamed()), HEAD, HEAD, 7, 1)["state"] == "created"
    else:
        with pytest.raises(BlockedError, match="untargeted full run"):
            preview_tag(gh, config(**renamed()), HEAD, HEAD, 7, 1)
        assert gh.posted == []


class FakeClock:
    """Monotonic time that only `time.sleep` advances, recording each sleep."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []
        monkeypatch.setattr(splice_ci.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(splice_ci.time, "sleep", self.sleep)

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_preview_tag_accepts_a_correct_tag_that_becomes_readable_late(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(monkeypatch)
    gh = preview_gh()
    gh.lag = 3
    assert preview_tag(gh, config(), HEAD, HEAD, 7, 1)["state"] == "created"
    assert clock.sleeps == [splice_ci.TAG_READBACK_POLL_SECONDS] * 3
    assert [path.rsplit("/", 2)[-2:] for path, _ in gh.posted] == [["git", "tags"], ["git", "refs"]]
    assert "graphql" not in gh.calls[gh.calls.index(f"repos/{REPO}/git/refs") :]


def test_preview_tag_refuses_a_tag_that_never_becomes_readable(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(monkeypatch)
    gh = preview_gh()
    gh.pending_tags = {}

    def unreadable(path: str, data: Any) -> Any:
        gh.posted.append((path, data))
        return {"sha": "tag-0"}

    gh._write = unreadable  # type: ignore[method-assign]
    with pytest.raises(BlockedError, match="not readable after 60 seconds; it is not confirmed"):
        preview_tag(gh, config(), HEAD, HEAD, 7, 1)
    assert clock.now == splice_ci.TAG_READBACK_SECONDS and len(gh.posted) == 2


class TagReader(FakeGh):
    """Answers tag ref and tag object reads in order; each answer is a response or a raised error."""

    def __init__(self, answers: list[Any]) -> None:
        super().__init__()
        self.answers = answers

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        assert data is None and method is None
        self.calls.append(path)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


NOT_YET = BlockedError(f"GitHub ref failed (exit 1): {NOT_FOUND}")
CREATED_REF = {"object": {"type": "tag", "sha": "tag-0"}}


@pytest.mark.parametrize(
    ("answers", "match"),
    [
        ([{"object": {"type": "commit", "sha": HEAD}}], f"names commit {HEAD}, not the created annotated tag"),
        ([{"object": {"type": "tag", "sha": "tag-9"}}], "names tag tag-9, not the created annotated tag"),
        (
            [CREATED_REF, {"tag": "v0.1.0-preview.1", "object": {"type": "commit", "sha": OLD}}],
            f"is v0.1.0-preview.1 at commit {OLD}, not v0.1.0-preview.1 at {HEAD}",
        ),
        ([CREATED_REF, {"tag": "v0.1.0-preview.2", "object": {"type": "commit", "sha": HEAD}}], "is v0.1.0-preview.2"),
        (
            [NOT_YET, NOT_YET, CREATED_REF, {"tag": "v0.1.0-preview.1", "object": {"type": "tree", "sha": HEAD}}],
            f"is v0.1.0-preview.1 at tree {HEAD}",
        ),
        ([NOT_YET, BlockedError("GitHub ref failed (exit 1): gh: Forbidden (HTTP 403)")], "HTTP 403"),
    ],
    ids=["lightweight", "other-tag-object", "wrong-commit", "wrong-name", "late-but-wrong", "other-error"],
)
def test_tag_readback_blocks_a_visible_mismatch_or_other_error_without_waiting_on_it(
    answers: list[Any], match: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = FakeClock(monkeypatch)
    late = sum(answer is NOT_YET for answer in answers)
    with pytest.raises(BlockedError, match=re.escape(match)):
        tag_readback(TagReader(answers), "v0.1.0-preview.1", "tag-0", HEAD)
    assert clock.sleeps == [splice_ci.TAG_READBACK_POLL_SECONDS] * late


def test_tag_readback_reads_the_single_ref_and_its_tag_object(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeClock(monkeypatch)
    release = {"tag": "v1.0.0", "object": {"type": "commit", "sha": HEAD}}
    reader = TagReader([NOT_YET, CREATED_REF, NOT_YET, CREATED_REF, release])
    tag_readback(reader, "v1.0.0", "tag-0", HEAD)
    ref, tag = f"repos/{REPO}/git/ref/tags/v1.0.0", f"repos/{REPO}/git/tags/tag-0"
    assert reader.calls == [ref, ref, tag, ref, tag]


# Promote.


def promote_gh(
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
@pytest.mark.spec("CI-BLESS-2", "QUEUE-BLESS-1")
def test_promote_tags_the_preview_commit_and_publishes_the_release(bump: str) -> None:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)])
    result = promote(gh, config(), "v0.1.0-preview.2", bump, 11)
    assert result["state"] == "promoted" and result["version"] == "v0.1.0" and result["commit"] == HEAD
    (tag,) = gh.writes("/git/tags")
    assert tag["tag"] == "v0.1.0" and tag["object"] == HEAD
    assert f"Next version bump: {bump}\n" in tag["message"] and "Preview: v0.1.0-preview.2" in tag["message"]
    assert "actions/runs/11" in tag["message"]
    assert gh.writes("/releases") == [
        {"tag_name": "v0.1.0", "name": "v0.1.0", "generate_release_notes": False, "body": ""}
    ]
    assert not any("/jobs" in path or "/rerun" in path for path, _ in gh.posted)


def test_promote_qualifies_a_preview_tagged_before_splice_ran_from_reusable_workflows() -> None:
    earlier = {
        "jobs": [{**job, "name": job["name"].replace("gate / CI gate", "CI gate")} for job in validated()["jobs"]]
    }
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)], jobs={5: earlier})
    assert promote_candidate(gh, config(), "v0.1.0-preview.2") == {"candidate": HEAD, "version": "v0.1.0"}


def test_promote_candidate_outputs_the_commit_and_version_without_writing() -> None:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)])
    assert promote_candidate(gh, config(), "v0.1.0-preview.2") == {"candidate": HEAD, "version": "v0.1.0"}
    assert gh.posted == []


@pytest.mark.spec("CI-BLESS-2")
@pytest.mark.spec("CLI-TOOL-7", "CI-PROMOTE-1", "WF-PROMOTE-2")
def test_canonical_ci_actions_verify_and_publish_without_legacy_aliases(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)])
    monkeypatch.setattr(splice_ci, "load_config", lambda **_kwargs: DEFAULTS)
    monkeypatch.setattr(splice_ci, "Gh", lambda _repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    for action in ("bless-candidate", "bless"):
        with pytest.raises(SystemExit) as refused:
            splice_ci.main([action, "--tag", "v0.1.0-preview.2", "--run", "11"])
        assert refused.value.code == 2
        assert "invalid choice" in capsys.readouterr().err
    assert gh.posted == []
    assert splice_ci.main(["promote-candidate", "--tag", "v0.1.0-preview.2"]) == 0
    assert json.loads(capsys.readouterr().out) == {"candidate": HEAD, "version": "v0.1.0"}
    assert output.read_text() == f"candidate={HEAD}\nversion=v0.1.0\n"
    assert gh.posted == []
    assert splice_ci.main(["promote", "--tag", "v0.1.0-preview.2", "--bump", "patch", "--run", "11"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "state": "promoted",
        "version": "v0.1.0",
        "commit": HEAD,
        "preview": "v0.1.0-preview.2",
        "url": f"https://github.com/{REPO}/releases/tag/v0.1.0",
    }
    (tag,) = gh.writes("/git/tags")
    assert "Next version bump: patch" in tag["message"] and "Promote run:" in tag["message"]
    assert not any("/jobs" in path or "/rerun" in path for path, _data in gh.posted)


@pytest.mark.spec("CLI-TOOL-1", "CLI-TOOL-7", "CI-PROMOTE-1", "WF-PROMOTE-2")
def test_canonical_verification_refuses_with_promotion_wording(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)], {5: full_run(5, conclusion="failure")})
    monkeypatch.setattr(splice_ci, "load_config", lambda **_kwargs: DEFAULTS)
    monkeypatch.setattr(splice_ci, "Gh", lambda _repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    assert splice_ci.main(["promote-candidate", "--tag", "v0.1.0-preview.2"]) == 2
    annotation, result = capsys.readouterr().out.splitlines()
    assert annotation.startswith("::error title=Preview cannot be promoted::")
    assert "cannot be promoted" in json.loads(result)["blocked"]
    assert gh.posted == []


def test_promote_resumes_without_moving_an_existing_release_tag() -> None:
    url = f"https://github.com/{REPO}/releases/tag/v0.1.0"
    gh = promote_gh(
        [preview("v0.1.0-preview.2", HEAD), release("v0.1.0", HEAD)], releases=[{"tag_name": "v0.1.0", "html_url": url}]
    )
    assert promote(gh, config(), "v0.1.0-preview.2", "minor", 11)["url"] == url
    assert gh.posted == []
    moved = promote_gh([preview("v0.1.0-preview.2", HEAD), release("v0.1.0", OLD)])
    with pytest.raises(BlockedError, match="another commit"):
        promote(moved, config(), "v0.1.0-preview.2", "minor", 11)
    assert moved.posted == []


@pytest.mark.parametrize("name", ["v0.1.0", "latest", "v0.1.0-preview.0", "v0.1.0-rc.1"])
def test_promote_refuses_a_non_preview_input_before_any_read(name: str) -> None:
    gh = promote_gh([])
    with pytest.raises(BlockedError, match="preview tag named"):
        promote(gh, config(), name, "minor", 11)
    assert gh.calls == []


def test_promote_rejects_an_unknown_bump_before_any_read() -> None:
    gh = promote_gh([])
    with pytest.raises(BlockedError, match="bump"):
        promote(gh, config(), "v0.1.0-preview.1", "huge", 11)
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
def test_promote_refuses_missing_unrecorded_or_out_of_sequence_previews(tags: list[dict[str, Any]], match: str) -> None:
    with pytest.raises(BlockedError, match=match):
        promote(promote_gh(tags), config(), tags[0]["name"] if tags else "v0.1.0-preview.1", "minor", 11)


@pytest.mark.parametrize(
    ("run", "jobs"),
    [
        (full_run(5, conclusion="failure"), validated()),
        (full_run(5, title=f"Targeted CI {HEAD}", event="workflow_dispatch"), validated()),
        (full_run(5, status="in_progress", conclusion=None), validated()),
        (full_run(5), {"jobs": [*validated()["jobs"], {"name": "validate / Load", "conclusion": "cancelled"}]}),
        (full_run(5), {"jobs": [{"name": "validate / gate / CI gate", "conclusion": "success"}]}),
    ],
)
@pytest.mark.spec("CI-BLESS-1", "QUEUE-BLESS-1")
def test_promote_refusal_names_the_newest_qualifying_preview(run: dict[str, Any], jobs: dict[str, Any]) -> None:
    tags = [
        preview("v0.1.0-preview.1", OLD, 3),
        preview("v0.1.0-preview.2", BASE, 4),
        preview("v0.1.0-preview.3", HEAD, 5),
    ]
    runs = {3: full_run(3, OLD), 4: full_run(4, BASE, conclusion="failure"), 5: {**run, "head_sha": HEAD}}
    gh = promote_gh(tags, runs, {5: jobs})
    with pytest.raises(
        BlockedError, match=r"preview.3 cannot be promoted.*newest preview that qualifies is v0\.1\.0-preview\.1"
    ):
        promote(gh, config(), "v0.1.0-preview.3", "minor", 11)
    assert gh.posted == []
    lonely = promote_gh([tags[2]], {5: runs[5]}, {5: jobs})
    with pytest.raises(BlockedError, match="no preview qualifies yet"):
        promote(lonely, config(), "v0.1.0-preview.3", "minor", 11)


@pytest.mark.parametrize(("path", "qualifies"), [(OLD_FULL, True), (NEW_FULL, True), (OTHER_WORKFLOW, False)])
def test_promote_qualifies_a_preview_made_under_any_recognized_file(path: str, qualifies: bool) -> None:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)], {5: {**full_run(5), "path": path}})
    if qualifies:
        assert promote_candidate(gh, config(**renamed()), "v0.1.0-preview.2") == {
            "candidate": HEAD,
            "version": "v0.1.0",
        }
    else:
        with pytest.raises(BlockedError, match="no preview qualifies yet"):
            promote_candidate(gh, config(**renamed()), "v0.1.0-preview.2")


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


def criteria_rows(text: str) -> list[list[str]]:
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in text.splitlines() if "|" in line]
    return [row for row in rows if row[0].casefold() != "ac" and not set("".join(row)) <= set("-: ")]


def assert_valid_contract(body: str, branch: str) -> None:
    """The Factory Assistant's own validation accepts the contract, an afk-fix in the contract form; no criterion
    names a workflow gate or late proof."""
    parsed = contract.validate_contract(body, branch, research_root=None)
    assert contract.post_merge_criteria(parsed) == () and contract.workflow_owned_criteria(parsed, branch) == ()
    sections = contract_sections(body)
    assert contract.classification(parsed).summary == {"kind": "afk-fix"}
    assert contract.contract_mode(parsed, None) == "AFK"
    labels = [label for _, label in contract.FORM_SECTIONS]
    assert list(sections) == (labels if "Tier and Budget" in sections else labels[:-1])
    assert all(sections.values())
    rows = criteria_rows(sections["Acceptance criteria"])
    assert rows and all(len(row) == 4 for row in rows)
    for row in rows:
        assert not re.search(r"\bCI\b|premerge|merged?\b|full run", " ".join(row[2:]), re.I), row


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
            {"name": splice_ci.SELECT_JOB, "conclusion": "success"},
            {"name": "validate / Tests", "conclusion": "failure"},
            {"name": "validate / Load ### Gates | @someone", "conclusion": "timed_out"},
            {"name": "validate / gate / CI gate", "conclusion": "failure"},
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


@pytest.mark.spec("CI-FAIL-1")
def test_full_failure_creates_a_valid_escaped_contract(kit: Path) -> None:
    gh, base, head = failure_gh(kit)
    result = full_failure(gh, CiConfig(splice_ci.load_config(kit)), head, 7, 1)
    assert result == {"state": "created", "issue": f"https://github.com/{REPO}/issues/42", "number": 42}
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
        "validate / gate / CI gate" in body
        and "select"
        not in contract_sections(body)["Goal"].split("**Failed jobs and tests:**")[1].split("**Candidate")[0]
    )
    candidates = contract_sections(body)["Goal"].split("**Candidate commits**")[1]
    assert re.search(r"`[0-9a-f]{40}` \(no associated pull request\); suites: checks", candidates)
    assert f"`{head}` (no associated pull request); suites: none" in candidates
    assert gh.writes("/labels") == [
        {"name": "ci-full-failure", "color": "b60205", "description": "Failed full CI run to fix"}
    ]
    # No lane, approval or Approved: the Factory Assistant approves and dispatches the contract.
    assert [path for path, _ in gh.posted] == [f"repos/{REPO}/labels", f"repos/{REPO}/issues"]
    assert "graphql" not in gh.calls[gh.calls.index(f"repos/{REPO}/labels") :]


@pytest.mark.parametrize(
    ("profiles", "expected"),
    [
        (None, "standard, 800"),
        (PROFILES, "standard, 800"),
        ({"tiers": {"high": {"model": "model-h", "budget": {"minimum": 1, "maximum": 2000}}}}, "critical, 2000"),
    ],
)
def test_full_failure_declares_the_configured_execution_profile(
    kit: Path, profiles: dict[str, Any] | None, expected: str | None
) -> None:
    gh, _, head = failure_gh(kit)
    assert full_failure(gh, config(executionProfiles=profiles), head, 7, 1)["state"] == "created"
    sections = contract_sections(gh.writes("/issues")[0]["body"])
    assert sections.get("Tier and Budget") == expected


def test_full_failure_refuses_a_profile_without_a_budget(kit: Path) -> None:
    gh, _, head = failure_gh(kit)
    with pytest.raises(BlockedError, match="budget range"):
        full_failure(gh, config(executionProfiles={"tiers": {"medium": {"model": "m"}}}), head, 7, 1)
    assert gh.posted == []


def test_full_failure_links_candidates_to_their_merged_pull_requests(kit: Path) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes = {
        f"repos/{REPO}/commits/{head}/pulls": [{"number": 31, "merge_commit_sha": head, "base": {"ref": "main"}}],
        **gh.routes,
    }
    full_failure(gh, config(), head, 7, 1)
    assert f"`{head}` (#31); suites: none" in gh.writes("/issues")[0]["body"]


@pytest.mark.spec("CI-FAIL-1")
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


def junit_zip(*cases: tuple[str, str, bool]) -> bytes:
    rows = "".join(
        f'<testcase file="{file}" name="{name}">' + ("<failure>boom</failure>" if failed else "") + "</testcase>"
        for file, name, failed in cases
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("results/junit.xml", f"<testsuites><testsuite>{rows}</testsuite></testsuites>")
    return buffer.getvalue()


@pytest.mark.spec("CI-FAIL-2", "CI-FAIL-3")
def test_full_failure_lists_failing_tests_and_narrows_candidates_to_their_suites(
    kit: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = {**full_run(7, "0" * 40, event="schedule", conclusion="failure"), "run_started_at": "2026-01-01T10:00:00Z"}
    gh, base, head = failure_gh(kit)
    gh.routes[f"{RUNS}/7"] = {**run, "head_sha": head}
    gh.routes[f"{RUNS}/7/artifacts"] = {
        "artifacts": [
            {"id": 1, "name": "test-results-1", "created_at": "2026-01-01T10:05:00Z", "expired": False},
            {"id": 2, "name": "test-results-0", "created_at": "2026-01-01T09:00:00Z", "expired": True},
            {"id": 3, "name": "coverage", "created_at": "2026-01-01T10:05:00Z", "expired": False},
        ]
    }
    gh.routes[f"repos/{REPO}/actions/artifacts/1/zip"] = junit_zip(
        ("tests/test_app.py", "test_fails", True), ("tests/test_app.py", "test_passes", False)
    )
    gh.routes[f"{RUNS}/7/artifacts"]["artifacts"].append(
        {"id": 4, "name": "lint-results", "created_at": "2026-01-01T10:05:00Z", "expired": False}
    )
    suites = {
        "checks": {"jobs": ["test"], "stages": ["pr", "full"], "junit": {"test": ["test-results-*"]}},
        # A job that did not fail: its reports are never read.
        "lint": {"jobs": ["lint"], "stages": ["pr", "full"], "junit": {"lint": ["lint-results"]}},
    }
    workflows = kit / ".github/workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    (workflows / "pr-merge.yml").write_text("jobs:\n  test:\n    name: Tests\n  lint:\n    name: Lint\n")
    monkeypatch.chdir(kit)
    assert full_failure(gh, config(suites=suites), head, 7, 1)["state"] == "created"
    goal = contract_sections(gh.writes("/issues")[0]["body"])["Goal"]
    assert "- Test (checks, job test): tests/test\\_app\\.py: test\\_fails" in goal and "test\\_passes" not in goal
    candidates = goal.split("**Candidate commits**")[1]
    # Only the commit whose diff selects the failing suite remains; the docs-only commit selects none.
    assert candidates.count("- `") == 1 and f"`{run_git(kit, 'rev-parse', 'HEAD^')}`" in candidates
    assert f"repos/{REPO}/actions/artifacts/2/zip" not in gh.calls
    assert f"repos/{REPO}/actions/artifacts/4/zip" not in gh.calls


def test_a_junit_report_with_a_dtd_is_refused() -> None:
    with pytest.raises(BlockedError, match="DTD"):
        splice_ci.junit_cases(b'<!DOCTYPE a [<!ENTITY e "x">]><testsuite/>', "checks", "test")


@pytest.mark.parametrize(
    ("minutes", "wording"),
    [(None, "unless a local, obvious fix-forward is ready"), (30, "within 30 minutes of identification")],
)
@pytest.mark.spec("CI-FAIL-5")
def test_the_revert_deadline_is_project_configurable(kit: Path, minutes: int | None, wording: str) -> None:
    gh, _, head = failure_gh(kit)
    assert full_failure(gh, config(revertAfterMinutes=minutes), head, 7, 1)["state"] == "created"
    assert wording in contract_sections(gh.writes("/issues")[0]["body"])["Boundaries"]
    with pytest.raises(BlockedError, match="revertAfterMinutes"):
        config(revertAfterMinutes=0)


@pytest.mark.spec("CI-FAIL-1")
def test_full_failure_files_one_contract_per_newest_preview(kit: Path) -> None:
    """A failure since the same newest preview comments on its contract; a newer preview gets its own contract.
    A contract filed before the key existed is reused."""
    older = {"number": 8, "html_url": "u8", "body": splice_ci.FAILURE_KEY.format(preview="v0.0.9-preview.4")}
    gh, _, head = failure_gh(kit, issues=[older])
    assert full_failure(gh, config(), head, 7, 1)["state"] == "created"
    body = gh.writes("/issues")[0]["body"]
    assert body.startswith(splice_ci.FAILURE_KEY.format(preview="v0.1.0-preview.1") + "\n### Goal")
    listed = f"repos/{REPO}/issues?labels=ci-full-failure&state=open&sort=created&direction=asc"
    gh.routes[listed] = [older, {"number": 9, "html_url": "u9", "body": body}]
    assert full_failure(gh, config(), head, 7, 1) == {"state": "commented", "issue": "u9"}
    gh.routes[listed] = [{"number": 5, "html_url": "u5", "body": "### Goal\n\nRestore."}]
    assert full_failure(gh, config(), head, 7, 1) == {"state": "commented", "issue": "u5"}


def test_full_failure_before_any_preview_ranges_over_the_failed_commit(kit: Path) -> None:
    gh, _, head = failure_gh(kit, tags=[])
    full_failure(gh, config(), head, 7, 1)
    body = gh.writes("/issues")[0]["body"]
    parent = run_git(kit, "rev-parse", "HEAD^")
    assert f"`{parent}..{head}` (1 first-parent commits)" in body and "No preview exists yet" in body


@pytest.mark.spec("CI-FAIL-4")
def test_full_failure_reports_without_unreadable_evidence(kit: Path) -> None:
    gh, _, head = failure_gh(kit, tags=BlockedError("tags unreadable"), jobs=BlockedError("jobs unreadable"))
    result = full_failure(gh, config(), head, 7, 1)
    assert result["state"] == "created"
    assert "tags unreadable" in result["evidence"] and "jobs unreadable" in result["evidence"]
    body = gh.writes("/issues")[0]["body"]
    assert_valid_contract(body, "main")
    assert "Failed jobs unavailable" in body and "range: unknown" in body


@pytest.mark.spec("CI-FAIL-4")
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
@pytest.mark.spec("CI-FULL-4")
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
        {"path": ".github/workflows/pr-merge.yml"},
        {"repository": {"full_name": "fork/app"}},
    ],
)
def test_full_failure_rejects_wrong_subjects(kit: Path, override: dict[str, Any]) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes[f"{RUNS}/7"] = {**gh.routes[f"{RUNS}/7"], **override}
    with pytest.raises(BlockedError, match="automatic main full run"):
        full_failure(gh, config(), head, 7, 1)
    assert gh.posted == []


@pytest.mark.parametrize(("path", "accepted"), [(OLD_FULL, True), (NEW_FULL, True), (OTHER_WORKFLOW, False)])
def test_full_failure_reports_a_run_under_any_recognized_file(kit: Path, path: str, accepted: bool) -> None:
    gh, _, head = failure_gh(kit)
    gh.routes[f"{RUNS}/7"] = {**gh.routes[f"{RUNS}/7"], "path": path}
    if accepted:
        assert full_failure(gh, config(**renamed()), head, 7, 1)["state"] == "created"
    else:
        with pytest.raises(BlockedError, match="automatic main full run"):
            full_failure(gh, config(**renamed()), head, 7, 1)
        assert gh.posted == []


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [
        ("| hard: the previously failing tests, run locally |", "| hard: CI gate |", "workflow gates: AC-2"),
        ("pass on the fix head", "pass after the merge", "AC-2"),
        ("### Boundaries\n", "### Notes\n", "not a valid contract"),
    ],
)
def test_full_failure_files_no_contract_its_validation_would_refuse(
    kit: Path, tmp_path: Path, old: str, new: str, match: str
) -> None:
    text = splice_ci.FAILURE_TEMPLATE.read_text()
    assert old in text
    template = tmp_path / "full-ci-failure.md"
    template.write_text(text.replace(old, new))
    gh, _, head = failure_gh(kit)
    with pytest.raises(BlockedError, match=match):
        full_failure(gh, config(), head, 7, 1, template)
    assert gh.posted == []


@pytest.mark.spec("CLI-TOOL-1")
def test_full_failure_cli_that_cannot_file_fails_visibly(
    kit: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    gh, _, head = failure_gh(kit)
    gh.fail_posts = {"/issues"}
    monkeypatch.setattr(splice_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert splice_ci.main(["full-failure", "--ref", head, "--run", "7", "--attempt", "1"]) == 2
    out = capsys.readouterr().out
    assert "::error title=Full CI run 7 failed and was not reported::" in out and "HTTP 403" in out
    assert "Full CI run 7 failed and was not reported" in summary.read_text()


def test_full_failure_cli_warns_when_evidence_is_missing(
    kit: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh, _, head = failure_gh(kit, tags=BlockedError("tags unreadable"))
    monkeypatch.setattr(splice_ci, "Gh", lambda repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    assert splice_ci.main(["full-failure", "--ref", head, "--run", "7", "--attempt", "1"]) == 0
    assert "::warning title=Full CI failure reported without full evidence::" in capsys.readouterr().out


@pytest.mark.parametrize("branch", ["main", "trunk"])
@pytest.mark.parametrize("profiles", [None, PROFILES])
def test_rendered_failure_template_passes_contract_validation(branch: str, profiles: dict[str, Any] | None) -> None:
    template = splice_ci.FAILURE_TEMPLATE.read_text()
    assert template.endswith("\n") and not template.endswith("\n\n")
    assert "{{" not in template
    body = template.format(
        default_branch=branch,
        run_id=7,
        run_url=f"https://github.com/{REPO}/actions/runs/7",
        attempt=1,
        head=HEAD,
        baseline="The newest preview is `v0.1.0-preview.2` at `" + BASE + "`.",
        range=f"`{BASE}..{HEAD}` (2 first-parent commits)",
        failures="- validate / Tests",
        candidates=f"- `{OLD}` (#31); suites: checks",
        label="ci-full-failure",
        execution_profile=splice_ci.failure_profile(config(executionProfiles=profiles)),
        revert_rule=splice_ci.revert_rule(config()),
    )
    assert_valid_contract(body, branch)
    assert "### Tier and Budget" in body
    parsed = contract.validate_contract(body, branch, research_root=None)
    if profiles is not None:
        known = contract.tiers(profiles)
        assert contract.execution_profile(parsed, known) == contract.ExecutionProfile("standard", "model-m", 800)
    assert contract.required_criteria(parsed) == ("AC-1", "AC-2", "AC-3")
    assert f"Factory Assistant checks the next automatic full run on `{branch}`" in body


# Workflow templates.


def workflow(name: str) -> dict[str, Any]:
    text = (WORKFLOWS / name).read_text().replace("{{DEFAULT_BRANCH}}", "main")
    text = text.replace("{{TEST_SETUP}}\n", "").replace("{{TEST_COMMAND}}", "make test")
    text = text.replace("{{SPLICE_REPOSITORY}}", SPLICE_REPOSITORY).replace("{{SPLICE_VERSION}}", VERSION)
    text = text.replace("{{RUNS_ON}}", '"ubuntu-latest"').replace("{{RUNS_ON_JOB}}", '"ubuntu-latest"')
    data = yaml.safe_load(text)
    data["on"] = data.pop(True)
    return dict(data)


def reusable(name: str) -> dict[str, Any]:
    """One of SPLICE's reusable workflows, installed in a repository and called locally by its seeded workflows."""
    data = yaml.safe_load((REUSABLE / name).read_text())
    data["on"] = data.pop(True)
    return dict(data)


def called(job: dict[str, Any]) -> str:
    """The SPLICE reusable workflow a seeded job calls, checking it is the installed one: no repository, no tag."""
    assert re.fullmatch(r"\./\.github/workflows/splice-[\w-]+\.yml", job["uses"]), job["uses"]
    return str(job["uses"]).rsplit("/", 1)[1]


PERMISSION_RANK = {"none": 0, "read": 1, "write": 2}


def test_seeded_workflows_call_splice_only_through_existing_reusable_workflows_with_matching_contracts() -> None:
    seen = set()
    for path in WORKFLOWS.glob("*.yml"):
        data = workflow(path.name)
        top = data.get("permissions", {})
        for job in data["jobs"].values():
            if not str(job.get("uses", "")).startswith("./.github/workflows/splice-"):
                assert "splice" not in json.dumps(job.get("steps", [])).lower(), path.name
                continue
            name = called(job)
            seen.add(name)
            target = reusable(name)
            call = target["on"]["workflow_call"] or {}
            inputs = call.get("inputs", {})
            assert set(job.get("with", {})) <= set(inputs), (path.name, name)
            required = {key for key, spec in inputs.items() if spec.get("required")}
            assert required <= set(job.get("with", {})), (path.name, name)
            assert set(job.get("secrets", {})) <= set(call.get("secrets", {})), (path.name, name)
            # A called workflow never gets more than its caller job grants.
            granted = job.get("permissions", top)
            for scope, level in target.get("permissions", {}).items():
                assert PERMISSION_RANK[granted.get(scope, "none")] >= PERMISSION_RANK[level], (path.name, scope)
    assert seen == {path.name for path in REUSABLE.glob("splice-*.yml")}


@pytest.mark.spec("WF-RUN-1")
def test_every_reusable_job_runs_on_the_callers_runner() -> None:
    for path in REUSABLE.glob("splice-*.yml"):
        data = reusable(path.name)
        assert data["on"]["workflow_call"]["inputs"]["runs-on"]["default"] == "ubuntu-latest", path.name
        for job in data["jobs"].values():
            assert job["runs-on"] == (
                "${{ startsWith(inputs.runs-on, '[') && fromJSON(inputs.runs-on) || inputs.runs-on }}"
            ), path.name


@pytest.mark.spec("WF-RUN-2")
def test_reusable_workflows_run_the_installed_splice_of_the_checked_out_commit() -> None:
    commands = {
        "ci": {
            "scope",
            "aggregate",
            "full-candidate",
            "preview-tag",
            "promote-candidate",
            "promote",
            "full-failure",
            "failure-ready",
            "kit-check",
            "release-ready",
        },
        "specs": set(),
        "learnings": set(),
        "dependencies": set(),
    }
    for path in REUSABLE.glob("splice-*.yml"):
        for job in reusable(path.name)["jobs"].values():
            runs = [step for step in job["steps"] if "run" in step]
            if not any("splice.py" in step["run"] for step in runs):
                continue
            # One checkout, the calling repository's, without persisted credentials: SPLICE's repository is never
            # checked out or fetched.
            checkouts = [step["with"] for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@")]
            assert [c.get("path") for c in checkouts] == ["repo"], path.name
            assert all(c.get("persist-credentials") is False and "repository" not in c for c in checkouts), path.name
            assert job["defaults"]["run"]["working-directory"] == "repo"
            for step in runs:
                assert "workflow_sha" not in step["run"] and "workflow_repository" not in step["run"]
                assert not re.search(r"git (?:clone|fetch|remote)|curl|wget|gh api", step["run"]), step
                for command, action in re.findall(
                    r"python3 (?:\.\./base/)?\.github/skills/splice-cli/scripts/splice\.py ([a-z-]+) ?([a-z-]*)",
                    step["run"],
                ):
                    assert command in commands and (not commands[command] or action in commands[command]), step
                for line in step["run"].splitlines():
                    if line.strip().startswith(("python3", "PYTHONDONTWRITEBYTECODE=1 python3")) and "-c" not in line:
                        assert ".github/skills/splice-cli/scripts/splice.py" in line, line
        text = path.read_text()
        assert "job.workflow_" not in text and "splice/kit/" not in text, path.name


@pytest.mark.spec("CI-PROMOTE-1", "WF-PROMOTE-1", "WF-PROMOTE-3")
def test_template_delivery_workflows_have_their_files_and_display_names() -> None:
    names = {
        "pr-merge.yml": "PR Merge",
        "preview-release.yml": "Preview Release",
        "preview-release-check.yml": "Preview Release Check",
        "preview-release-manual-promote.yml": "Preview Release Manual Promote",
        "preview-release-promote.yml": "Preview Release Comment Promote",
    }
    assert {name: workflow(name)["name"] for name in names} == names
    retired = {"ci.yml", "full-ci.yml", "full-ci-failure.yml", "bless.yml"}
    assert not retired & {path.name for path in WORKFLOWS.glob("*.yml")}
    assert not (WORKFLOWS / "preview-release-bless.yml").exists()
    assert not (REUSABLE / "splice-bless.yml").exists()
    pr_merge, preview_release = splice_ci.workflows(DEFAULTS)
    assert (TEMPLATE / pr_merge.path).is_file() and (TEMPLATE / preview_release.path).is_file()


@pytest.mark.spec("CI-GATE-2", "WF-GATE-1", "WF-CALLER-2")
def test_template_workflow_gate_depends_on_every_configured_job() -> None:
    text = (WORKFLOWS / "pr-merge.yml").read_text()
    data = json.loads(
        (TEMPLATE / ".splice/config.json")
        .read_text()
        .replace("{{DEFAULT_BRANCH}}", "main")
        .replace("{{TRUSTED_AUTHORS}}", "")
        .replace("{{EXECUTION_PROFILES}}", "null")
        .replace("{{SPLICE_VERSION}}", VERSION)
        .replace("{{RUNS_ON_CONFIG}}", '"ubuntu-latest"')
        .replace("{{CHECKS_SUITE}}", '{"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}')
    )
    ci = CiConfig({**DEFAULTS, **data})
    assert ci.pr_merge.path == ".github/workflows/pr-merge.yml"
    assert ci.preview_release.path == ".github/workflows/preview-release.yml"
    assert (TEMPLATE / ci.pr_merge.path).is_file() and (TEMPLATE / ci.preview_release.path).is_file()
    gate = workflow("pr-merge.yml")["jobs"]["gate"]
    assert ci.all_jobs <= set(gate["needs"])
    # The spec check runs for docs and for any unmapped change, spec-marked tests included; other Markdown runs none.
    assert select_suites(["docs/product-specs/a.md"], ci)["suites"] == ["specs"]
    assert select_suites(["tests/test_a.py"], ci)["suites"] == ["checks", "specs"]
    assert select_suites(["README.md"], ci)["suites"] == []
    assert ci.all_jobs <= set(workflow("pr-merge.yml")["jobs"])
    # GitHub names a called job `<caller job> / <called job>`: the check the ruleset requires.
    assert called(gate) == "splice-gate.yml" and gate["with"]["needs"] == "${{ toJSON(needs) }}"
    assert ci.gate_job == "gate / " + reusable("splice-gate.yml")["jobs"]["gate"]["name"]
    assert gate["if"].startswith("always() && ") and "!github.event.pull_request.draft" in gate["if"]
    pr = "github.event.pull_request"
    subject = f"{pr}.head.ref, {pr}.number, {pr}.head.sha, {pr}.base.sha"
    assert f"format('#{{0}} · PR {{1}} · {{2}}/{{3}}', {subject})" in text
    assert "format('Exact CI {0}', inputs.ref)" in text


@pytest.mark.spec("CI-GATE-5", "WF-CALLER-3", "WF-CALLER-4")
def test_template_ci_is_a_draft_gated_pr_fast_gate_and_an_exact_commit_call() -> None:
    data = workflow("pr-merge.yml")
    assert data["name"] == "PR Merge"
    assert data["on"]["pull_request"] == {
        "branches": ["main"],
        "types": ["opened", "synchronize", "reopened", "ready_for_review"],
    }
    call = data["on"]["workflow_call"]
    assert call["inputs"]["ref"]["required"] is True and call["inputs"]["suites"]["required"] is False
    assert call["outputs"]["validated_commit"]["value"] == "${{ jobs.gate.outputs.candidate }}"
    jobs = data["jobs"]
    assert jobs["scope"]["if"] == "github.event_name != 'pull_request' || !github.event.pull_request.draft"
    assert called(jobs["scope"]) == "splice-scope.yml"
    assert jobs["scope"]["with"] == {
        "runs-on": "ubuntu-latest",
        "ref": "${{ inputs.ref }}",
        "suites": "${{ inputs.suites }}",
    }
    # Project jobs run when scope selected their suite, on the exact commit.
    assert jobs["test"]["if"] == "contains(fromJSON(needs.scope.outputs.suites), 'checks')"
    assert jobs["test"]["steps"][0]["with"]["ref"] == "${{ inputs.ref || github.sha }}"
    assert called(jobs["specs"]) == "splice-specs.yml" and jobs["specs"]["with"]["base"] == (
        "${{ needs.scope.outputs.base }}"
    )
    assert set(reusable("splice-scope.yml")["on"]["workflow_call"]["outputs"]) >= {"suites", "base", "candidate"}


@pytest.mark.spec("CI-FULL-4", "WF-CALLER-1", "WF-CALLER-5", "WF-CALLER-6", "WF-CALLER-8")
def test_template_full_ci_selects_validates_and_tags_only_untargeted_successes() -> None:
    data = workflow("preview-release.yml")
    assert data["name"] == "Preview Release"
    assert data["run-name"] == "${{ inputs.suites && 'Targeted CI' || 'Full CI' }} ${{ inputs.ref || github.sha }}"
    assert data["on"]["push"] == {"branches": ["main"]} and data["on"]["schedule"] == [{"cron": "41 * * * *"}]
    assert set(data["on"]["workflow_dispatch"]["inputs"]) == {"ref", "suites"}
    assert "workflow_dispatch" in data["concurrency"]["group"] and data["concurrency"]["cancel-in-progress"] is False
    jobs = data["jobs"]
    assert jobs["validate"]["uses"] == "./.github/workflows/pr-merge.yml" and jobs["validate"]["needs"] == "select"
    assert jobs["validate"]["with"]["suites"] == "${{ needs.select.outputs.suites }}"
    assert jobs["tag-preview"]["if"] == "needs.validate.result == 'success' && needs.select.outputs.suites == ''"
    assert (
        called(jobs["select"]) == "splice-full-select.yml" and called(jobs["tag-preview"]) == "splice-preview-tag.yml"
    )
    for job in ("select", "tag-preview"):
        assert jobs[job]["uses"] == f"./.github/workflows/{called(jobs[job])}"
        assert jobs[job]["with"]["runs-on"] == "ubuntu-latest"
    assert "full-candidate" in reusable("splice-full-select.yml")["jobs"]["select"]["steps"][-1]["run"]
    assert "preview-tag" in reusable("splice-preview-tag.yml")["jobs"]["tag"]["steps"][-1]["run"]
    assert reusable("splice-full-select.yml")["jobs"]["select"]["timeout-minutes"] <= 10
    # Selection reads the interval from the select job's run, named `<caller job> / <called job>`.
    assert splice_ci.SELECT_JOB == "select / " + reusable("splice-full-select.yml")["jobs"]["select"]["name"]
    assert splice_ci.VALIDATE_PREFIX == "validate / " and "validate" in jobs
    # A run with nothing to test cancels itself; the job needs no more than that.
    assert jobs["select"]["permissions"] == {"contents": "read", "actions": "write"}
    assert data["permissions"] == {"contents": "read", "actions": "read"}
    assert workflow("preview-release-manual-promote.yml")["jobs"]["promote"]["if"] == "github.ref == 'refs/heads/main'"


@pytest.mark.spec("WF-TAG-1")
def test_template_tag_writing_steps_prefer_the_release_token() -> None:
    for name, job, target, inner in (
        ("preview-release.yml", "tag-preview", "splice-preview-tag.yml", "tag"),
        ("preview-release-manual-promote.yml", "promote", "splice-release-promote.yml", "promote"),
    ):
        assert workflow(name)["jobs"][job]["secrets"] == {"release_token": "${{ secrets.SPLICE_RELEASE_TOKEN }}"}
        step = reusable(target)["jobs"][inner]["steps"][-1]
        assert step["env"]["GH_TOKEN"] == "${{ secrets.release_token || github.token }}"
        assert "workflows" in (WORKFLOWS / name).read_text()


@pytest.mark.spec("CI-FAIL-6", "WF-FAIL-1", "WF-CALLER-7")
def test_template_failure_reporter_follows_failed_automatic_full_runs() -> None:
    data = workflow("preview-release-check.yml")
    assert data["on"]["workflow_run"] == {
        "workflows": ["Preview Release"],
        "types": ["completed"],
        "branches": ["main"],
    }
    job = data["jobs"]["report"]
    assert "conclusion == 'failure'" in job["if"] and '["schedule", "push"]' in job["if"]
    assert job["permissions"]["issues"] == "write" and job["permissions"]["actions"] == "read"
    assert called(job) == "splice-full-failure.yml"
    steps = reusable("splice-full-failure.yml")["jobs"]["report"]["steps"]
    assert "ci full-failure" in steps[-2]["run"] and "ci failure-ready" in steps[-1]["run"]
    # Only with the optional project token does the reporter set its contract Approved.
    assert steps[-1]["if"] == "steps.report.outputs.issue != '' && env.PROJECT_TOKEN != ''"
    assert job["secrets"] == {"project_token": "${{ secrets.SPLICE_PROJECT_TOKEN }}"}


@pytest.mark.spec("WF-BLESS-1")
def test_template_promote_selects_then_promotes_a_preview() -> None:
    data = workflow("preview-release-manual-promote.yml")
    inputs = data["on"]["workflow_dispatch"]["inputs"]
    assert inputs["preview"]["required"] is True and inputs["bump"]["options"] == ["minor", "major", "patch"]
    assert called(data["jobs"]["promote"]) == "splice-release-promote.yml"
    jobs = reusable("splice-release-promote.yml")["jobs"]
    assert "promote-candidate" in jobs["select"]["steps"][-1]["run"]
    assert jobs["promote"]["needs"] == "select"
    assert "splice.py ci promote --tag" in jobs["promote"]["steps"][-1]["run"]


def test_full_title_matches_the_full_workflow_run_name() -> None:
    assert splice_ci.FULL_TITLE.fullmatch(f"Full CI {HEAD}")
    assert not splice_ci.FULL_TITLE.fullmatch(f"Targeted CI {HEAD}")
    assert DEFAULTS["ci"]["fullWorkflow"] == FULL_PATH

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest

from conftest import TEMPLATE
from sdlc_ci import CiConfig, aggregate, changed_paths, path_area, premerge, publish_release, select_suites
from sdlc_common import DEFAULTS, BlockedError

HEAD, BASE, MAIN = "a" * 40, "b" * 40, "c" * 40


def config(**ci: Any) -> CiConfig:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update(ci)
    return CiConfig(data)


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


def test_docs_only_selects_no_suites_and_unmapped_selects_all() -> None:
    ci = config(suites={"lint": ["lint"], "tests": ["test"]}, areas={"docs": [], "full": ["*"]})
    assert select_suites(["docs/a.md"], ci)["suites"] == []
    assert select_suites(["src/app.py"], ci)["suites"] == ["lint", "tests"]
    assert select_suites([], ci)["suites"] == ["lint", "tests"]
    assert select_suites([".github/workflows/ci.yml", "docs/a.md"], ci)["suites"] == ["lint", "tests"]


def test_release_only_suites_never_run_on_prs() -> None:
    ci = config(suites={"tests": ["test"], "scale": ["scale"]}, releaseOnlySuites=["scale"])
    assert select_suites(["src/app.py"], ci)["suites"] == ["tests"]
    with pytest.raises(BlockedError, match="release-only"):
        config(suites={"tests": ["test"], "scale": ["scale"]}, releaseOnlySuites=["scale"], areas={"x": ["scale"]})


@pytest.mark.parametrize(
    "ci",
    [
        {"suites": {}},
        {"suites": {"tests": []}},
        {"areaRules": [{"area": "nope", "paths": ["x/"]}]},
        {"areas": {"docs": ["missing"]}},
        {"releaseOnlySuites": ["missing"]},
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


class FakeGh:
    repo = "octo/app"
    owner, name = "octo", "app"

    def __init__(self, **overrides: Any) -> None:
        self.pr = {
            "state": "open",
            "draft": False,
            "base": {"ref": "main", "repo": {"full_name": "octo/app"}},
            "head": {"ref": "agents/7", "sha": HEAD, "repo": {"full_name": "octo/app"}},
        }
        self.run = {
            "event": "pull_request",
            "path": ".github/workflows/ci.yml",
            "head_branch": "agents/7",
            "head_sha": HEAD,
            "display_title": f"CI 9 {HEAD} {MAIN}",
            "status": "completed",
            "conclusion": "success",
        }
        self.jobs = {"total_count": 2, "jobs": [{"name": "CI gate", "conclusion": "success"}, {"name": "Tests"}]}
        self.main = MAIN
        self.posted: list[tuple[str, Any]] = []
        self.tags: list[dict[str, Any]] = []
        self.releases: list[dict[str, Any]] = []
        self.comparison = "ahead"
        for key, value in overrides.items():
            setattr(self, key, value)

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        if data is not None:
            self.posted.append((path, data))
            return {"html_url": "https://example.test/release"}
        if path.endswith("/pulls/9"):
            return self.pr
        if path.endswith("/actions/runs/1"):
            return self.run
        if "/jobs" in path:
            return self.jobs
        if path.endswith("/git/ref/heads/main"):
            return {"object": {"sha": self.main}}
        if "/compare/" in path:
            return {"status": self.comparison}
        if "/matching-refs/" in path:
            return self.tags
        if "/releases" in path:
            return self.releases
        raise AssertionError(path)


def test_premerge_accepts_current_head_tested_against_current_main() -> None:
    assert premerge(FakeGh(), config(), 9, 1) == {"candidate": HEAD, "testedBase": MAIN}


@pytest.mark.parametrize(
    "defect",
    ["main-moved", "draft", "failed", "gate-missing", "other-workflow", "fork", "head-moved", "title"],
)
def test_premerge_refuses_stale_or_foreign_evidence(defect: str) -> None:
    gh = FakeGh()
    if defect == "main-moved":
        gh.main = "d" * 40
    elif defect == "draft":
        gh.pr["draft"] = True
    elif defect == "failed":
        gh.run["conclusion"] = "failure"
    elif defect == "gate-missing":
        gh.jobs = {"total_count": 1, "jobs": [{"name": "Tests", "conclusion": "success"}]}
    elif defect == "other-workflow":
        gh.run["path"] = ".github/workflows/other.yml"
    elif defect == "fork":
        gh.pr["head"]["repo"] = {"full_name": "someone/app"}
    elif defect == "head-moved":
        gh.pr["head"]["sha"] = "e" * 40
    else:
        gh.run["display_title"] = "CI 9 whatever"
    with pytest.raises(BlockedError):
        premerge(gh, config(), 9, 1)


def test_publish_requires_exact_validated_commit_and_never_moves_tags() -> None:
    gh = FakeGh()
    with pytest.raises(BlockedError):
        publish_release(gh, config(), HEAD, BASE, "v1.0.0")
    assert gh.posted == []
    wrong = FakeGh(tags=[{"ref": "refs/tags/v1.0.0", "object": {"type": "commit", "sha": BASE}}])
    with pytest.raises(BlockedError, match="does not point"):
        publish_release(wrong, config(), HEAD, HEAD, "v1.0.0")
    with pytest.raises(BlockedError, match="not reachable"):
        publish_release(FakeGh(comparison="diverged"), config(), HEAD, HEAD, "v1.0.0")
    ok = FakeGh()
    assert publish_release(ok, config(), HEAD, HEAD, "v1.0.0")["state"] == "published"
    assert [path.rsplit("/", 2)[-2:] for path, _ in ok.posted] == [["git", "refs"], ["app", "releases"]]


def test_template_workflow_gate_depends_on_every_configured_job() -> None:
    workflow = (TEMPLATE / ".github/workflows/ci.yml").read_text()
    data = json.loads((TEMPLATE / ".github/agentic-sdlc/config.json").read_text().replace("{{DEFAULT_BRANCH}}", "main"))
    ci = CiConfig({**DEFAULTS, **data})
    gate = workflow.split("\n  gate:\n", 1)[1]
    gate_needs = set(re.search(r"needs: \[([^\]]*)\]", gate)[1].replace(" ", "").split(","))
    assert ci.all_jobs <= gate_needs
    jobs = set(re.findall(r"(?m)^  ([a-z][a-z0-9_-]*):$", workflow))
    assert ci.all_jobs <= jobs
    assert "name: CI gate" in gate and "if: always()" in gate
    assert 'run-name: "CI ${{ github.event.pull_request.number' in workflow


def test_template_scripts_exist_where_workflows_call_them() -> None:
    for workflow in (TEMPLATE / ".github/workflows").glob("*.yml"):
        for script in re.findall(r"python3 (\S+\.py)", workflow.read_text()):
            assert (TEMPLATE / script).is_file(), script


def test_scope_cli_writes_outputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    import sdlc_ci
    from conftest import run_git

    kit = repo / ".github/agentic-sdlc"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1}))
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    base = run_git(repo, "rev-parse", "HEAD")
    (repo / "docs").mkdir()
    (repo / "docs/a.md").write_text("x\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "docs")
    head = run_git(repo, "rev-parse", "HEAD")
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"ref": "main", "sha": base}, "head": {"sha": head}}}))
    output = tmp_path / "out"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert sdlc_ci.main(["scope"]) == 0
    values = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert values["mode"] == "docs" and values["suites"] == "[]" and values["candidate"] == head

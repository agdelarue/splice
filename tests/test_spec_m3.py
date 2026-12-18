"""Requirement proofs the existing suites leave implicit: test-plan validation and narrowing, the reusable workflows'
contracts with their seeded callers, and the cleanup sweep's targets, protections, process listing and partial
removal."""

from __future__ import annotations

import copy
import os
import subprocess
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import ROOT, TEMPLATE, VERSION, run_git
from delivery import plan
from delivery.ci import CiConfig
from delivery.clean import Issue, PullRequest, Sweep
from delivery.common import DEFAULTS, BlockedError

REPO = "octo/app"
REUSABLE = ROOT / "kit/.github/workflows"
CALLERS = TEMPLATE / ".github/workflows"


def plan_config(suites: dict[str, Any], areas: dict[str, list[str]] | None = None) -> CiConfig:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update({"suites": suites, "areas": areas or {}, "areaRules": []})
    data["spliceVersion"] = VERSION
    return CiConfig(data)


# Test plan.


@pytest.mark.spec("PLAN-SUITE-2")
@pytest.mark.parametrize("key", ["skippable", "exemptWhenTargeted", "junit"])
def test_a_suite_naming_jobs_outside_its_own_is_refused(key: str) -> None:
    listed: Any = {"other": ["results"]} if key == "junit" else ["other"]
    with pytest.raises(BlockedError, match=f"ci.suites.unit.{key}"):
        plan_config({"unit": {"jobs": ["unit"], "stages": ["pr", "full"], key: listed}})


@pytest.mark.spec("PLAN-NARROW-2")
def test_a_narrow_command_printing_nothing_requires_no_local_command(tmp_path: Path) -> None:
    suites = {
        "unit": {"jobs": ["unit"], "stages": ["local", "pr"], "local": "make unit"},
        "browser": {
            "jobs": ["vm"],
            "stages": ["local", "pr"],
            "local": "npx playwright test {files}",
            "narrow": "true",
        },
        "smoke": {"stages": ["local"], "local": "unused", "narrow": "cat >/dev/null"},
    }
    ci = plan_config(suites)
    commands = plan.local_commands(ci, str(tmp_path), ["docs/guide.txt"], "b" * 40, "c" * 40, 7)
    assert commands == [{"suite": "unit", "command": "make unit"}]


# Reusable workflows and their seeded callers.


def load(path: Path) -> dict[str, Any]:
    text = path.read_text()
    for key, value in {
        "{{SPLICE_REPOSITORY}}": "agdelarue/splice",
        "{{SPLICE_VERSION}}": VERSION,
        "{{DEFAULT_BRANCH}}": "main",
        "{{RUNS_ON}}": '"ubuntu-latest"',
        "{{RUNS_ON_JOB}}": '"ubuntu-latest"',
        "{{TEST_SETUP}}\n": "",
        "{{TEST_COMMAND}}": "make test",
    }.items():
        text = text.replace(key, value)
    data = yaml.safe_load(text)
    data["on"] = data.pop(True)
    return dict(data)


PERMISSIONS = {
    "splice-scope.yml": ("pr-merge.yml", "scope", {"contents": "read"}),
    "splice-specs.yml": ("pr-merge.yml", "specs", {"contents": "read"}),
    "splice-gate.yml": ("pr-merge.yml", "gate", {"contents": "read"}),
    "splice-full-select.yml": ("preview-release.yml", "select", {"contents": "read", "actions": "write"}),
    "splice-preview-tag.yml": ("preview-release.yml", "tag-preview", {"contents": "write", "actions": "read"}),
    "splice-full-failure.yml": (
        "preview-release-check.yml",
        "report",
        {"contents": "read", "actions": "read", "issues": "write", "pull-requests": "read"},
    ),
    "splice-release-promote.yml": (
        "preview-release-manual-promote.yml",
        "promote",
        {"contents": "write", "actions": "read"},
    ),
    "splice-release-ready.yml": (
        "preview-release-check.yml",
        "notify",
        {"contents": "read", "actions": "read", "issues": "write"},
    ),
    "splice-promote.yml": (
        "preview-release-promote.yml",
        "promote",
        {"contents": "write", "actions": "read", "issues": "write"},
    ),
    "splice-learnings.yml": ("learnings-digest.yml", "digest", {"contents": "read", "issues": "write"}),
    "splice-dependency-dashboard.yml": (
        "dependency-dashboard.yml",
        "dashboard",
        {"contents": "read", "issues": "write", "pull-requests": "read"},
    ),
}


@pytest.mark.spec("WF-RUN-3", "WF-CALLER-1")
def test_each_reusable_workflow_and_its_caller_job_hold_exactly_the_declared_permissions() -> None:
    assert set(PERMISSIONS) == {path.name for path in REUSABLE.glob("splice-*.yml")}
    for name, (caller, job, permissions) in PERMISSIONS.items():
        assert load(REUSABLE / name)["permissions"] == permissions, name
        workflow = load(CALLERS / caller)
        call = workflow["jobs"][job]
        assert call["uses"] == f"./.github/workflows/{name}"
        assert call["with"]["runs-on"] == "ubuntu-latest"
        assert call.get("permissions", workflow["permissions"]) == permissions, (caller, job)


@pytest.mark.spec("WF-RUN-2")
def test_every_splice_job_checks_out_only_the_calling_repository_without_persisted_credentials() -> None:
    for path in REUSABLE.glob("splice-*.yml"):
        for job in load(path)["jobs"].values():
            if not any("splice.py" in step.get("run", "") for step in job["steps"]):
                continue
            checkouts = {
                step["with"]["path"]: step["with"]
                for step in job["steps"]
                if step.get("uses", "").startswith("actions/checkout@")
            }
            assert set(checkouts) == {"repo"}, path.name
            assert checkouts["repo"]["persist-credentials"] is False and "repository" not in checkouts["repo"]
            assert job["defaults"]["run"]["working-directory"] == "repo"


@pytest.mark.spec("WF-GATE-1", "WF-SPECS-1")
def test_the_gate_and_spec_check_jobs_run_their_commands_on_the_callers_inputs() -> None:
    gate = load(REUSABLE / "splice-gate.yml")["jobs"]["gate"]
    assert gate["name"] == "CI gate"
    assert gate["outputs"]["candidate"] == "${{ fromJSON(inputs.needs).scope.outputs.candidate }}"
    step = gate["steps"][-1]
    assert step["env"]["CI_NEEDS"] == "${{ inputs.needs }}" and step["run"].endswith("splice.py ci aggregate")
    specs = load(REUSABLE / "splice-specs.yml")["jobs"]["specs"]
    assert specs["name"] == "Spec check"
    repo = specs["steps"][0]["with"]
    assert repo["ref"] == "${{ inputs.ref || github.sha }}" and repo["fetch-depth"] == 0
    step = specs["steps"][-1]
    assert step["env"]["SPEC_BASE"] == "${{ inputs.base }}" and step["run"].endswith('specs --base "$SPEC_BASE"')


@pytest.mark.spec("WF-FAIL-1", "WF-BLESS-1")
def test_the_report_and_promote_jobs_read_what_they_need_before_writing() -> None:
    report = load(REUSABLE / "splice-full-failure.yml")["jobs"]["report"]
    checkout = report["steps"][0]["with"]
    assert checkout["ref"] == "${{ github.event.repository.default_branch }}" and checkout["fetch-depth"] == 0
    filing, ready = report["steps"][-2:]
    assert (
        filing["env"]["GH_TOKEN"] == "${{ github.token }}"
        and ready["env"]["GH_TOKEN"] == "${{ secrets.project_token }}"
    )
    promote = load(REUSABLE / "splice-release-promote.yml")
    assert promote["on"]["workflow_call"]["inputs"]["bump"]["default"] == "minor"
    verify, publish = promote["jobs"]["select"], promote["jobs"]["promote"]
    assert verify["name"] == "Verify" and verify["permissions"] == {"contents": "read", "actions": "read"}
    assert publish["name"] == "Promote" and publish["needs"] == "select"
    assert publish["steps"][-1]["env"]["GH_TOKEN"] == "${{ secrets.release_token || github.token }}"


@pytest.mark.spec("WF-NOTIFY-1")
def test_report_only_workflows_cannot_write_branches_or_pull_requests() -> None:
    for name in ("splice-learnings.yml", "splice-dependency-dashboard.yml"):
        data = load(REUSABLE / name)
        grants = [data["permissions"], *(job.get("permissions", {}) for job in data["jobs"].values())]
        assert all(grant.get("contents") == "read" for grant in grants if "contents" in grant), name
        assert all(grant.get("pull-requests", "read") == "read" for grant in grants), name
        assert data["permissions"]["issues"] == "write"
    step = load(REUSABLE / "splice-learnings.yml")["jobs"]["digest"]["steps"][-1]
    assert step["env"]["DRY_RUN"] == "${{ inputs.dry_run && '--dry-run' || '' }}" and "$DRY_RUN" in step["run"]


@pytest.mark.spec("WF-CALLER-6", "WF-CALLER-8")
def test_full_runs_share_one_automatic_group_and_promote_runs_only_from_the_default_branch() -> None:
    concurrency = load(CALLERS / "preview-release.yml")["concurrency"]
    assert concurrency == {
        "group": "${{ github.event_name == 'workflow_dispatch' && format('full-ci-dispatch-{0}', github.run_id)"
        " || 'full-ci-automatic' }}",
        "cancel-in-progress": False,
    }
    assert (
        load(CALLERS / "preview-release-manual-promote.yml")["jobs"]["promote"]["if"]
        == "github.ref == 'refs/heads/main'"
    )


# Cleanup sweep.


class FakeGitHub:
    def __init__(self, pulls: dict[str, list[PullRequest]] | None = None, protected: Sequence[str] = ("main",)):
        self.pulls = pulls or {}
        self.protected = tuple(protected)

    def protected_patterns(self) -> tuple[str, ...]:
        return self.protected

    def merged_pulls(self, branches: Sequence[str]) -> dict[str, list[PullRequest]]:
        return {branch: self.pulls.get(branch, []) for branch in branches}

    def issues(self, numbers: Iterable[int]) -> dict[int, Issue]:
        return {}

    def contains(self, ancestor: str, descendant: str) -> bool:
        return False

    def closure_pending(self, number: int, trusted: frozenset[str]) -> bool:
        return False


def done(number: int = 41) -> Issue:
    return Issue(number, "CLOSED", "DONE", "Done", True, REPO)


def sweep(repo: Path, github: FakeGitHub, **kwargs: Any) -> tuple[int, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    code = Sweep(repo, github, config=copy.deepcopy(DEFAULTS), emit=records.append, repository=REPO, **kwargs).run()
    return code, records


def line(records: list[dict[str, Any]], branch: str) -> dict[str, Any]:
    return next(record for record in records if record.get("branch") == f"refs/heads/{branch}")


def delivered(repo: Path, branch: str = "agents/41-fix", files: dict[str, str] | None = None) -> tuple[Path, str]:
    path = repo.parent / branch.replace("/", "-")
    run_git(repo, "worktree", "add", "-b", branch, str(path))
    for name, text in (files or {"change.txt": "work\n"}).items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    run_git(path, "add", ".")
    run_git(path, "commit", "-m", "work")
    run_git(path, "push", "-u", "origin", branch)
    return path, run_git(path, "rev-parse", "HEAD")


@pytest.mark.spec("CLEAN-MAP-1", "CLEAN-MAP-2")
def test_branches_without_a_worktree_are_targets_and_protected_ones_are_skipped(repo: Path) -> None:
    for branch in ("agents/41-fix", "release-2", "stable"):
        run_git(repo, "branch", branch)
    _, records = sweep(repo, FakeGitHub(protected=("main", "stable")), apply=True)
    unbound = line(records, "agents/41-fix")
    assert (
        "worktree" not in unbound and "worktree" not in unbound.get("private", {}) and unbound["result"] == "unmapped"
    )
    for branch in ("release-2", "stable"):
        assert line(records, branch) == {
            "branch": f"refs/heads/{branch}",
            "result": "skipped",
            "reason": "protected branch",
        }
    assert {"agents/41-fix", "release-2", "stable"} <= set(run_git(repo, "branch", "--format=%(refname:short)").split())


@pytest.mark.spec("CLEAN-SAFE-3", "PRIV-PUB-8")
def test_processes_inside_a_done_worktree_are_listed_and_left_running(repo: Path) -> None:
    path, tip = delivered(repo)
    shell = subprocess.Popen(["sleep", "60"], cwd=path)
    try:
        _, records = sweep(repo, FakeGitHub({"agents/41-fix": [PullRequest(5, tip, (done(),))]}))
        target = line(records, "agents/41-fix")
        # Worktree paths and process diagnostics are private output for the local caller (PRIV-PUB-8).
        assert target["result"] == "would-remove" and target["private"]["processes"] == [shell.pid]
        assert "processes" not in target and "worktree" not in target
        assert shell.poll() is None
    finally:
        shell.kill()
        shell.wait()


@pytest.mark.skipif(os.geteuid() == 0, reason="permissions do not stop root from removing the worktree")
@pytest.mark.spec("CLEAN-REMOVE-2")
def test_a_worktree_git_refuses_to_remove_leaves_a_partial_target_found_again(repo: Path) -> None:
    path, tip = delivered(repo, files={"locked/kept.txt": "work\n"})
    github = FakeGitHub({"agents/41-fix": [PullRequest(5, tip, (done(),))]})
    (path / "locked").chmod(0o555)
    try:
        code, records = sweep(repo, github, apply=True, processes=lambda _path: [])
    finally:
        (path / "locked").chmod(0o755)
    target = line(records, "agents/41-fix")
    assert code == 1 and target["result"] == "partial"
    assert target["reason"].startswith(f"worktree {path}: ") and target["reason"].endswith("; refs/heads/agents/41-fix")
    assert "agents/41-fix" in run_git(repo, "branch", "--format=%(refname:short)").split()
    assert "agents/41-fix" not in run_git(repo, "ls-remote", "--heads", "origin")
    assert records[-1]["retire-lead-chats"] == []

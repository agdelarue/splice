"""SPLICE's own repository and its release path: promote needs the version already declared, version-file settings,
the canary gate, and the self-hosting rules (pinned factory, own checks, releases only through promote)."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_ci import HEAD, OLD, REPO, config, preview, promote_gh

from conftest import ROOT
from delivery import install, plan, wiring
from delivery.ci import CiConfig, aggregate, declared_version
from delivery.common import BlockedError, merged_config

WORKFLOWS = ROOT / ".github/workflows"
VERSION_FILES = [
    {"path": "plugin.json", "key": "version"},
    {"path": ".github/plugin/marketplace.json", "key": "plugins.0.version"},
]


def contents(data: Any) -> dict[str, str]:
    return {"content": base64.b64encode(json.dumps(data).encode()).decode()}


def versioned(version: str) -> dict[str, Any]:
    gh = promote_gh([preview("v0.1.0-preview.2", HEAD)])
    gh.routes[f"repos/{REPO}/contents/plugin.json?ref={HEAD}"] = contents({"version": version})
    gh.routes[f"repos/{REPO}/contents/.github/plugin/marketplace.json?ref={HEAD}"] = contents(
        {"plugins": [{"name": "splice", "version": version}]}
    )
    return {"gh": gh}


def own_config() -> CiConfig:
    return CiConfig(merged_config(json.loads((ROOT / ".splice/config.json").read_text())))


@pytest.mark.spec("CI-VERSION-1")
def test_promote_refuses_a_preview_whose_commit_does_not_hold_the_release_version() -> None:
    from delivery.ci import promote

    gh = versioned("0.0.9")["gh"]
    with pytest.raises(BlockedError, match=r"plugin.json version is '0.0.9', not '0.1.0'"):
        promote(gh, config(versionFiles=VERSION_FILES), "v0.1.0-preview.2", "minor", 11)
    assert gh.posted == []
    gh = versioned("0.1.0")["gh"]
    result = promote(gh, config(versionFiles=VERSION_FILES), "v0.1.0-preview.2", "minor", 11)
    assert result["version"] == "v0.1.0" and [tag["tag"] for tag in gh.writes("/git/tags")] == ["v0.1.0"]


@pytest.mark.spec("CONFIG-VERSION-1")
@pytest.mark.parametrize(
    "files", [{"path": "plugin.json"}, [{"path": "plugin.json"}], [{"path": "", "key": "version"}], ["plugin.json"]]
)
def test_version_files_must_name_a_path_and_a_key(files: object) -> None:
    with pytest.raises(BlockedError, match=r'\{"path": "<JSON file>", "key": "<dotted key>"\}'):
        config(versionFiles=files)


@pytest.mark.spec("CONFIG-VERSION-2")
def test_a_dotted_key_follows_objects_by_name_and_lists_by_index() -> None:
    gh = versioned("0.3.0")["gh"]
    assert declared_version(gh, HEAD, ".github/plugin/marketplace.json", "plugins.0.version") == "0.3.0"
    assert declared_version(gh, HEAD, ".github/plugin/marketplace.json", "plugins.1.version") is None
    assert declared_version(gh, HEAD, "plugin.json", "version.major") is None


@pytest.mark.spec("WF-CANARY-1")
def test_a_canary_gate_counts_itself_as_running() -> None:
    ci = own_config()
    needs = {job: {"result": "success", "outputs": {}} for job in ("check", "specs", "canary-scope", "canary-specs")}
    needs["scope"] = {"result": "success", "outputs": {"suites": json.dumps(["check", "specs", "canary"])}}
    with pytest.raises(BlockedError, match="does not depend on configured jobs: canary-gate"):
        aggregate(needs, ci)
    aggregate(needs, ci, "canary-gate")
    with pytest.raises(BlockedError, match="did not succeed: canary-specs"):
        aggregate({**needs, "canary-specs": {"result": "failure"}}, ci, "canary-gate")


@pytest.mark.spec("WF-CANARY-2", "CI-SELF-2")
def test_splice_own_pr_workflow_is_wired_with_its_canary() -> None:
    ci, text = own_config(), (WORKFLOWS / "pr-merge.yml").read_text()
    for check in (wiring.gate_needs, wiring.scope_control, wiring.candidate_checkout):
        passed, detail = check(ci, text)
        assert passed, detail
    jobs = wiring.jobs(text)
    for job, reusable in (("canary-scope", "scope"), ("canary-specs", "specs"), ("canary-gate", "gate")):
        assert f"uses: ./.github/workflows/splice-{reusable}.yml" in "\n".join(jobs[job])
    assert "job: canary-gate" in "\n".join(jobs["canary-gate"])
    assert "make check" in "\n".join(jobs["check"])


@pytest.mark.spec("CI-SELF-2")
def test_splice_own_plan_runs_check_everywhere_and_the_canary_for_engine_paths() -> None:
    ci = own_config()
    samples = [
        "kit/.github/skills/splice-cli/scripts/splice.py",
        ".github/workflows/x.yml",
        "research/x/README.md",
        "tests/a.py",
    ]
    shown = {
        s["path"]: s["pr"]["suites"]
        for s in plan.explain(ci, [{"path": p, "sample": "given"} for p in samples])["samples"]
    }
    assert (
        shown["kit/.github/skills/splice-cli/scripts/splice.py"]
        == shown[".github/workflows/x.yml"]
        == ["check", "specs", "canary"]
    )
    assert shown["research/x/README.md"] == ["check"] and shown["tests/a.py"] == ["check", "specs"]
    assert ci.plan["check"].local == "make check" and "local" in ci.plan["check"].stages
    targets = re.search(r"(?m)^check: (.+)$", (ROOT / "Makefile").read_text())
    assert targets is not None and targets[1].split() == ["lint", "workflows", "test", "specs"]


def splice_calls() -> list[tuple[str, str]]:
    return [
        (path.name, match[1])
        for path in sorted(WORKFLOWS.glob("*.yml"))
        if not path.name.startswith("splice-")
        for match in re.finditer(r"agdelarue/splice/\.github/workflows/splice-[\w-]+\.yml@(\S+)", path.read_text())
    ]


@pytest.mark.spec("CI-SELF-1")
def test_splice_factory_calls_only_its_pinned_release() -> None:
    pin = json.loads((ROOT / ".splice/config.json").read_text())["spliceVersion"]
    calls = splice_calls()
    assert calls and {ref for _, ref in calls} == {f"v{pin}"}
    for path in WORKFLOWS.glob("*.yml"):
        if path.name.startswith("splice-"):
            continue
        local = re.findall(r"uses:\s*\./\.github/workflows/(splice-\S+)", path.read_text())
        # Only the PR workflow's canary calls SPLICE's own workflows locally; everything else calls the pinned tag.
        assert not local or path.name == "pr-merge.yml", path.name


@pytest.mark.spec("CI-SELF-3")
def test_splice_releases_only_through_promote() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text()
        assert "gh release create" not in text and "releases" not in re.sub(r"(?m)^\s*#.*$", "", text), path.name
    assert not (WORKFLOWS / "tag-release.yml").exists()
    promote = (WORKFLOWS / "preview-release-manual-promote.yml").read_text()
    unchanged, renames = install.promotion_workflow(promote, "agdelarue/splice")
    assert unchanged == promote and not renames
    assert not (WORKFLOWS / "preview-release-bless.yml").exists()
    assert "workflow_dispatch" in promote and "splice-release-promote.yml@" in promote
    assert own_config().version_files == (
        ("kit/.github/skills/splice-cli/version.json", "version"),
        ("installer/plugin.json", "version"),
        (".github/plugin/marketplace.json", "metadata.version"),
        (".github/plugin/marketplace.json", "plugins.0.version"),
    )


@pytest.mark.spec("CI-SELF-4")
def test_an_upgrade_moves_splice_own_pin_and_every_tag_together_and_keeps_the_canary_local() -> None:
    config_text = (ROOT / ".splice/config.json").read_text()
    moved_pin = json.loads(install.with_pin(config_text, "9.9.9", "e" * 40))
    assert (moved_pin["spliceVersion"], moved_pin["spliceCommit"]) == ("9.9.9", "e" * 40)
    for path in WORKFLOWS.glob("*.yml"):
        if path.name.startswith("splice-"):
            continue
        moved = install.with_tags(path.read_text(), "agdelarue/splice", "9.9.9")
        assert set(re.findall(r"agdelarue/splice/\.github/workflows/splice-[\w-]+\.yml@(\S+)", moved)) <= {"v9.9.9"}
        assert re.findall(r"uses:\s*\./\.github/workflows/\S+", moved) == re.findall(
            r"uses:\s*\./\.github/workflows/\S+", path.read_text()
        )
    note = (ROOT / ".github/copilot-instructions.md").read_text().split("<!-- splice:end -->", 1)[-1]
    note = " ".join(note.split())
    assert "an ordinary upgrade contract (`splice.py upgrade`)" in note
    assert "rolling back is an upgrade to the older release" in note


def test_splice_own_execution_profiles_map_each_tier() -> None:
    tiers = json.loads((ROOT / ".splice/config.json").read_text())["executionProfiles"]["tiers"]
    assert {name: tier["model"] for name, tier in tiers.items()} == {
        "routine": "gpt-6-luna",
        "standard": "gpt-6.1-sol",
        "critical": "claude-opus-5.5",
    }
    assert all("effort" not in tier for tier in tiers.values())
    assert [tuple(tier["budget"].values()) for tier in tiers.values()] == [(25, 200), (150, 800), (250, 3500)]


@pytest.mark.spec("PIN-SELF-1")
def test_splice_own_source_is_exempt_from_the_pin_and_no_other_checkout_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from delivery import common

    running = common.splice_version()
    monkeypatch.setattr(common, "SKILL_ROOT", tmp_path / "source/.github/skills/splice-cli")
    old = {"schemaVersion": 1, "spliceVersion": "0.0.1"}
    project = tmp_path / "project"
    (project / ".splice").mkdir(parents=True)
    (project / ".splice/config.json").write_text(json.dumps(old))
    with pytest.raises(common.VersionSkewError):
        common.load_config(project, required=True)
    source = tmp_path / "source"
    (source / ".splice").mkdir(parents=True)
    (source / ".splice/config.json").write_text(json.dumps(old))
    manifest = source / "kit/.github/skills/splice-cli/version.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"name": "splice", "version": "0.0.2"}))
    with pytest.raises(common.VersionSkewError):
        common.load_config(source, required=True)
    manifest.write_text(json.dumps({"name": "splice", "version": running}))
    with pytest.raises(common.VersionSkewError):
        common.load_config(source, required=True)
    monkeypatch.setattr(common, "SKILL_ROOT", manifest.parent)
    assert common.load_config(source, required=True)["spliceVersion"] == "0.0.1"


def declared(sha: str, version: str, tags: list[dict[str, Any]]) -> Any:
    gh = promote_gh(tags)
    gh.routes[f"repos/{REPO}/contents/plugin.json?ref={sha}"] = contents({"version": version})
    gh.routes[f"repos/{REPO}/contents/.github/plugin/marketplace.json?ref={sha}"] = contents(
        {"plugins": [{"version": version}]}
    )
    return gh


@pytest.mark.spec("CI-VERSION-2")
def test_previews_take_the_declared_version_or_tag_nothing() -> None:
    from test_ci import release

    from delivery.ci import release_target, version_tags

    def target(version: str, ci: CiConfig | None = None, plugin: str | None = None) -> tuple[int, int, int]:
        gh = declared(HEAD, version, [release("v0.25.0", OLD)])
        if plugin is not None:
            gh.routes[f"repos/{REPO}/contents/plugin.json?ref={HEAD}"] = contents({"version": plugin})
        return release_target(gh, ci or config(versionFiles=VERSION_FILES), HEAD, version_tags(gh))

    assert target("1.0.0") == (1, 0, 0)
    for version, reason in (("0.25.0", "not newer than the release v0.25.0"), ("1.0", "do not declare one X.Y.Z")):
        with pytest.raises(BlockedError, match=reason):
            target(version)
    with pytest.raises(BlockedError, match="do not declare one"):
        target("0.25.0", plugin="0.26.0")
    assert target("9.9.9", config()) == (0, 26, 0)


@pytest.mark.spec("CI-VERSION-2")
def test_a_green_full_run_without_a_version_bump_tags_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from test_ci import release

    from delivery import ci as ci_module

    tags = [release("v0.25.0", OLD)]
    gh = declared(HEAD, "0.25.0", tags)
    monkeypatch.setattr(ci_module, "full_validation_jobs", lambda *_args: None)
    monkeypatch.setattr(ci_module, "main_ancestor", lambda *_args: None)
    result = ci_module.preview_tag(gh, config(versionFiles=VERSION_FILES), HEAD, HEAD, 5, 1)
    assert result["state"] == "skipped" and "bump the version" in result["reason"] and gh.posted == []
    gh = declared(HEAD, "1.0.0", tags)
    result = ci_module.preview_tag(gh, config(versionFiles=VERSION_FILES), HEAD, HEAD, 5, 1)
    assert result["tag"] == "v1.0.0-preview.1"


@pytest.mark.spec("CI-VERSION-3")
def test_promote_accepts_a_newer_declared_version_and_refuses_an_older_one() -> None:
    from test_ci import release

    from delivery.ci import promote

    tags = [release("v0.24.0", OLD), preview("v1.0.0-preview.1", HEAD)]
    result = promote(declared(HEAD, "1.0.0", tags), config(versionFiles=VERSION_FILES), "v1.0.0-preview.1", "minor", 11)
    assert result["version"] == "v1.0.0"
    tags = [release("v0.25.0", OLD), preview("v0.24.0-preview.2", HEAD)]
    with pytest.raises(BlockedError, match="not newer than the release v0.25.0"):
        promote(declared(HEAD, "0.24.0", tags), config(versionFiles=VERSION_FILES), "v0.24.0-preview.2", "minor", 11)


@pytest.mark.spec("WF-DASH-1", "WF-DASH-2")
def test_the_dashboard_runs_renovate_with_the_callers_app_token_or_the_job_token() -> None:
    import yaml

    reusable = yaml.safe_load((WORKFLOWS / "splice-dependency-dashboard.yml").read_text())
    secrets = reusable[True]["workflow_call"]["secrets"]
    assert set(secrets) == {"renovate_token", "renovate_app_id", "renovate_app_private_key"}
    assert not any(secret["required"] for secret in secrets.values())
    job = reusable["jobs"]["dashboard"]
    mint = next(step for step in job["steps"] if step.get("id") == "app")
    assert mint["uses"].startswith("actions/create-github-app-token@") and mint["if"] == "env.MINT_APP_TOKEN == 'true'"
    assert "secrets.renovate_app_id != ''" in job["env"]["MINT_APP_TOKEN"]
    run = next(step for step in job["steps"] if "renovate@" in str(step.get("run")))
    assert run["env"]["RENOVATE_TOKEN"] == "${{ steps.app.outputs.token || secrets.renovate_token || github.token }}"
    template = (ROOT / "kit/templates/.github/workflows/dependency-dashboard.yml").read_text()
    caller = yaml.safe_load(
        template.replace("{{SPLICE_REPOSITORY}}", "o/s").replace("{{SPLICE_VERSION}}", "1").replace("{{RUNS_ON}}", "x")
    )
    assert caller["jobs"]["dashboard"]["secrets"] == {
        "renovate_app_id": "${{ secrets.SPLICE_RENOVATE_APP_ID }}",
        "renovate_app_private_key": "${{ secrets.SPLICE_RENOVATE_APP_PRIVATE_KEY }}",
        "renovate_token": "${{ secrets.SPLICE_RENOVATE_TOKEN }}",
    }

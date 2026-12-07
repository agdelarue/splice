"""SPLICE's own repository and its release path: bless needs the version already declared, version-file settings,
the canary gate, and the self-hosting rules (pinned factory, own checks, releases only through bless)."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_ci import HEAD, REPO, bless_gh, config, preview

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
    gh = bless_gh([preview("v0.1.0-preview.2", HEAD)])
    gh.routes[f"repos/{REPO}/contents/plugin.json?ref={HEAD}"] = contents({"version": version})
    gh.routes[f"repos/{REPO}/contents/.github/plugin/marketplace.json?ref={HEAD}"] = contents(
        {"plugins": [{"name": "splice", "version": version}]}
    )
    return {"gh": gh}


def own_config() -> CiConfig:
    return CiConfig(merged_config(json.loads((ROOT / ".github/splice/config.json").read_text())))


@pytest.mark.spec("CI-VERSION-1")
def test_bless_refuses_a_preview_whose_commit_does_not_hold_the_release_version() -> None:
    from delivery.ci import bless

    gh = versioned("0.0.9")["gh"]
    with pytest.raises(BlockedError, match=r"plugin.json version is '0.0.9', not '0.1.0'"):
        bless(gh, config(versionFiles=VERSION_FILES), "v0.1.0-preview.2", "minor", 11)
    assert gh.posted == []
    gh = versioned("0.1.0")["gh"]
    result = bless(gh, config(versionFiles=VERSION_FILES), "v0.1.0-preview.2", "minor", 11)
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
    samples = ["skills/splice-cli/scripts/splice.py", ".github/workflows/x.yml", "research/x/README.md", "tests/a.py"]
    shown = {
        s["path"]: s["pr"]["suites"]
        for s in plan.explain(ci, [{"path": p, "sample": "given"} for p in samples])["samples"]
    }
    assert (
        shown["skills/splice-cli/scripts/splice.py"] == shown[".github/workflows/x.yml"] == ["check", "specs", "canary"]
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
    pin = json.loads((ROOT / ".github/splice/config.json").read_text())["spliceVersion"]
    calls = splice_calls()
    assert calls and {ref for _, ref in calls} == {f"v{pin}"}
    for path in WORKFLOWS.glob("*.yml"):
        if path.name.startswith("splice-"):
            continue
        local = re.findall(r"uses:\s*\./\.github/workflows/(splice-\S+)", path.read_text())
        # Only the PR workflow's canary calls SPLICE's own workflows locally; everything else calls the pinned tag.
        assert not local or path.name == "pr-merge.yml", path.name


@pytest.mark.spec("CI-SELF-3")
def test_splice_releases_only_through_bless() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text()
        assert "gh release create" not in text and "releases" not in re.sub(r"(?m)^\s*#.*$", "", text), path.name
    assert not (WORKFLOWS / "tag-release.yml").exists()
    bless = (WORKFLOWS / "preview-release-bless.yml").read_text()
    assert "workflow_dispatch" in bless and "splice-bless.yml@" in bless
    assert own_config().version_files == tuple((item["path"], item["key"]) for item in VERSION_FILES)


@pytest.mark.spec("CI-SELF-4")
def test_an_upgrade_moves_splice_own_pin_and_every_tag_together_and_keeps_the_canary_local() -> None:
    config_text = (ROOT / ".github/splice/config.json").read_text()
    assert json.loads(install.with_pin(config_text, "9.9.9"))["spliceVersion"] == "9.9.9"
    for path in WORKFLOWS.glob("*.yml"):
        if path.name.startswith("splice-"):
            continue
        moved = install.with_tags(path.read_text(), "agdelarue/splice", "9.9.9")
        assert set(re.findall(r"agdelarue/splice/\.github/workflows/splice-[\w-]+\.yml@(\S+)", moved)) <= {"v9.9.9"}
        assert re.findall(r"uses:\s*\./\.github/workflows/\S+", moved) == re.findall(
            r"uses:\s*\./\.github/workflows/\S+", path.read_text()
        )
    note = (ROOT / ".github/copilot-instructions.md").read_text().split("<!-- splice:end -->", 1)[1]
    assert "ordinary\n  upgrade contract" in note and "rolling back reverts the pin" in note


def test_splice_own_execution_profiles_map_each_tier() -> None:
    tiers = json.loads((ROOT / ".github/splice/config.json").read_text())["executionProfiles"]["tiers"]
    assert {name: (tier["model"], tier["effort"]) for name, tier in tiers.items()} == {
        "low": ("gpt-6-luna", None),
        "medium": ("gpt-6.1-sol", None),
        "high": ("claude-opus-5.5", "high"),
    }
    assert [tuple(tier["budget"].values()) for tier in tiers.values()] == [(25, 200), (150, 800), (250, 3500)]


@pytest.mark.spec("PIN-SELF-1")
def test_splice_own_source_is_exempt_from_the_pin_and_no_other_checkout_is(tmp_path: Path) -> None:
    from delivery import common

    running = common.plugin_version()
    old = {"schemaVersion": 1, "spliceVersion": "0.0.1"}
    project = tmp_path / "project"
    (project / ".github/splice").mkdir(parents=True)
    (project / ".github/splice/config.json").write_text(json.dumps(old))
    with pytest.raises(common.VersionSkewError):
        common.load_config(project, required=True)
    source = tmp_path / "source"
    (source / ".github/splice").mkdir(parents=True)
    (source / "skills/splice-cli/scripts").mkdir(parents=True)
    (source / ".github/splice/config.json").write_text(json.dumps(old))
    (source / "skills/splice-cli/scripts/splice.py").write_text("")
    (source / "plugin.json").write_text(json.dumps({"version": "0.0.2"}))
    with pytest.raises(common.VersionSkewError):
        common.load_config(source, required=True)
    (source / "plugin.json").write_text(json.dumps({"version": running}))
    assert common.load_config(source, required=True)["spliceVersion"] == "0.0.1"

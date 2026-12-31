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

from conftest import KIT, ROOT, TEMPLATE, VERSION, approved, run_git
from delivery import contract, install, plan, wiring
from delivery.ci import CiConfig, aggregate, declared_version
from delivery.common import BlockedError, merged_config

WORKFLOWS = ROOT / ".github/workflows"
REUSABLE = KIT / ".github/workflows"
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


@pytest.mark.spec("WF-CANARY-3", "CI-SELF-2")
def test_splice_own_pr_workflow_is_wired_with_a_canary_running_the_prs_kit_code() -> None:
    import yaml

    ci, text = own_config(), (WORKFLOWS / "pr-merge.yml").read_text()
    for check in (wiring.gate_needs, wiring.scope_control, wiring.candidate_checkout):
        passed, detail = check(ci, text)
        assert passed, detail
    jobs = yaml.safe_load(text)["jobs"]
    kit = "python3 kit/.github/skills/splice-cli/scripts/splice.py"
    for job, command in (
        ("canary-scope", "ci scope"),
        ("canary-specs", "specs --base"),
        ("canary-gate", "ci aggregate"),
    ):
        assert "uses" not in jobs[job], job
        runs = [step["run"] for step in jobs[job]["steps"] if "run" in step]
        assert len(runs) == 1 and runs[0].startswith(f"{kit} {command}"), job
        checkout = jobs[job]["steps"][0]
        assert checkout["uses"].startswith("actions/checkout@") and checkout["with"]["ref"] == (
            "${{ inputs.ref || github.sha }}"
        )
    gate = jobs["canary-gate"]["steps"][-1]["env"]
    assert gate == {"CI_NEEDS": "${{ toJSON(needs) }}", "CI_SELF": "canary-gate"}
    assert jobs["canary-specs"]["steps"][-1]["env"]["SPEC_BASE"] == "${{ needs.canary-scope.outputs.base }}"
    assert "make check" in str(jobs["check"])
    # The check suite lints the kit's reusable workflows with the repository's own.
    lint = re.search(r"(?m)^workflows:\n(\t.+\n)+", (ROOT / "Makefile").read_text())
    assert lint is not None and ".github/workflows/*.yml kit/.github/workflows/*.yml" in lint[0]


@pytest.mark.spec("WF-CANARY-2")
def test_local_calls_of_splices_workflows_pass_the_candidate_themselves() -> None:
    text = (TEMPLATE / ".github/workflows/pr-merge.yml").read_text()
    text = text.replace("{{TEST_SETUP}}\n", "").replace("{{TEST_COMMAND}}", "make test")
    for key, value in {
        "DEFAULT_BRANCH": "main",
        "RUNS_ON": '"ubuntu-latest"',
        "RUNS_ON_JOB": '"ubuntu-latest"',
    }.items():
        text = text.replace("{{" + key + "}}", value)
    jobs = wiring.jobs(text)
    for job, reusable in (("scope", "scope"), ("specs", "specs"), ("gate", "gate")):
        assert f"uses: ./.github/workflows/splice-{reusable}.yml" in "\n".join(jobs[job])
    ci = CiConfig(merged_config({"ci": {"suites": {"checks": {"jobs": ["test"], "stages": ["pr", "full"]}}}}))
    passed, detail = wiring.candidate_checkout(ci, text)
    assert passed, detail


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


@pytest.mark.spec("CI-SELF-1")
def test_splice_factory_runs_only_its_pinned_release() -> None:
    from delivery.kit import splice_calls

    pin = json.loads((ROOT / ".splice/config.json").read_text())["spliceVersion"]
    calls = [
        (path.name, match)
        for path in sorted(WORKFLOWS.glob("*.yml"))
        if not path.name.startswith("splice-")
        for match in splice_calls(path.read_text())
    ]
    assert calls and any(match["file"] == "splice-gate.yml" for _, match in calls)
    for name, match in calls:
        # The pinned release: its installed reusable workflow, or (a release before SPLICE installed its workflows)
        # SPLICE's at the pin's tag. Never the kit under development, which GitHub cannot call.
        if match["repo"] is None:
            assert match["ref"] is None and (WORKFLOWS / match["file"]).is_file(), (name, match[0])
        else:
            assert (match["repo"], match["ref"]) == ("agdelarue/splice", f"v{pin}"), (name, match[0])
    for path in WORKFLOWS.glob("*.yml"):
        assert not re.search(r"(?m)^\s*(?:-\s+)?uses:\s*\S*kit/\.github/workflows", path.read_text()), path.name


@pytest.mark.spec("CI-SELF-3")
def test_splice_releases_only_through_promote() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text()
        assert "gh release create" not in text and "releases" not in re.sub(r"(?m)^\s*#.*$", "", text), path.name
    assert not (WORKFLOWS / "tag-release.yml").exists()
    promote = (WORKFLOWS / "preview-release-manual-promote.yml").read_text()
    unchanged, renames = install.promotion_workflow(promote)
    assert unchanged == promote and not renames
    assert not (WORKFLOWS / "preview-release-bless.yml").exists()
    assert "workflow_dispatch" in promote and "/splice-release-promote.yml" in promote
    assert own_config().version_files == (
        ("kit/.github/skills/splice-cli/version.json", "version"),
        ("installer/plugin.json", "version"),
        (".github/plugin/marketplace.json", "metadata.version"),
        (".github/plugin/marketplace.json", "plugins.0.version"),
    )


@pytest.mark.spec("CI-SELF-4", "PIN-SELF-2", "PIN-SELF-3", "PIN-INSTALL-5")
def test_an_upgrade_installs_splices_own_workflows_from_the_kit_and_makes_its_calls_local(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """SPLICE's own factory upgraded by this kit: the root's SPLICE files, reusable workflows included, become the
    kit's, the pin moves, every remote call becomes local and nothing else in its workflows changes."""
    from delivery.kit import kit_files, owned_files, splice_calls

    # The reusable workflows' source is the kit, every one of them a reusable workflow.
    sources = sorted(path.name for path in REUSABLE.glob("splice-*.yml"))
    assert sources and all("workflow_call" in (REUSABLE / name).read_text() for name in sources)
    (repo / ".github/workflows").mkdir(parents=True)
    own = {path.name: path.read_text() for path in WORKFLOWS.glob("*.yml") if not path.name.startswith("splice-")}
    own = {
        name: re.sub(
            r"uses: \./(\.github/workflows/splice-[\w-]+\.yml)",
            r"uses: agdelarue/splice/\1@v0.33.0",
            text,
        )
        for name, text in own.items()
    }
    for name, text in own.items():
        (repo / ".github/workflows" / name).write_text(text)
    (repo / ".splice").mkdir()
    previous = json.loads((ROOT / ".splice/config.json").read_text())
    previous.update(spliceVersion="0.33.0", spliceCommit="d" * 40)
    (repo / ".splice/config.json").write_text(json.dumps(previous) + "\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "SPLICE's factory")
    # The configuration names SPLICE's real Project: its Tier migration on GitHub is not this test's subject.
    monkeypatch.setattr(install, "migrate_project_tiers", lambda *_args, **_kwargs: None)
    assert install.install_main(["--target", str(repo), "--commit", "e" * 40]) != 0
    assert "compatible outgoing queue" in capsys.readouterr().out
    assert run_git(repo, "status", "--porcelain") == ""
    # A compatible outgoing preview can localize the same remote calls while moving to the release.
    previous.update(spliceVersion=f"{VERSION}-preview.1")
    (repo / ".splice/config.json").write_text(json.dumps(previous) + "\n")
    run_git(repo, "commit", "-qam", "Factory with cutover checks")
    assert install.install_main(["--target", str(repo), "--commit", "e" * 40]) == 0
    preview = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    rewrites = {(r["path"], w["job"]) for r in preview for w in r.get("rewrites", [])}
    assert (".github/workflows/pr-merge.yml", "gate") in rewrites and run_git(repo, "status", "--porcelain") == ""
    assert approved(install.install_main, ["--target", str(repo), "--commit", "e" * 40, "--apply"]) == 0
    capsys.readouterr()
    assert owned_files(repo) == kit_files(KIT)
    for name in sources:
        assert (repo / ".github/workflows" / name).read_bytes() == (REUSABLE / name).read_bytes()
    config = json.loads((repo / ".splice/config.json").read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == (VERSION, "e" * 40)
    for name, text in own.items():
        moved = (repo / ".github/workflows" / name).read_text()
        assert all(match["repo"] is None and match["ref"] is None for match in splice_calls(moved)), name
        before = [line for line in text.splitlines() if "agdelarue/splice/.github/workflows/" not in line]
        after = [line for line in moved.splitlines() if "uses: ./.github/workflows/splice-" not in line]
        assert before == after, name
    assert (
        "python3 kit/.github/skills/splice-cli/scripts/splice.py ci aggregate"
        in (repo / ".github/workflows/pr-merge.yml").read_text()
    )
    note = (ROOT / ".github/copilot-instructions.md").read_text().split("<!-- splice:end -->", 1)[-1]
    note = " ".join(note.split())
    assert "an ordinary upgrade contract (`splice.py upgrade`)" in note
    assert "rolling back is an upgrade to the older release" in note


def test_splice_own_execution_profiles_map_each_tier() -> None:
    tiers = json.loads((ROOT / ".splice/config.json").read_text())["executionProfiles"]["tiers"]
    configured = contract.tiers({"tiers": tiers})
    assert configured and configured.keys() == contract.DEFAULT_TIERS.keys()
    assert all(tier.model and tier.budget_range for tier in configured.values())
    assert all("effort" not in tier for tier in tiers.values())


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

    reusable = yaml.safe_load((REUSABLE / "splice-dependency-dashboard.yml").read_text())
    secrets = reusable[True]["workflow_call"]["secrets"]
    assert set(secrets) == {"renovate_token", "renovate_app_id", "renovate_app_private_key", "project_token"}
    assert not any(secret["required"] for secret in secrets.values())
    job = reusable["jobs"]["dashboard"]
    mint = next(step for step in job["steps"] if step.get("id") == "app")
    assert mint["uses"].startswith("actions/create-github-app-token@") and mint["if"] == "env.MINT_APP_TOKEN == 'true'"
    assert "secrets.renovate_app_id != ''" in job["env"]["MINT_APP_TOKEN"]
    run = next(step for step in job["steps"] if "renovate@" in str(step.get("run")))
    assert run["env"]["RENOVATE_TOKEN"] == "${{ steps.app.outputs.token || secrets.renovate_token || github.token }}"
    template = (ROOT / "kit/.github/skills/splice-cli/templates/.github/workflows/dependency-dashboard.yml").read_text()
    caller = yaml.safe_load(
        template.replace("{{SPLICE_REPOSITORY}}", "o/s").replace("{{SPLICE_VERSION}}", "1").replace("{{RUNS_ON}}", "x")
    )
    assert caller["jobs"]["dashboard"]["secrets"] == {
        "renovate_app_id": "${{ secrets.SPLICE_RENOVATE_APP_ID }}",
        "renovate_app_private_key": "${{ secrets.SPLICE_RENOVATE_APP_PRIVATE_KEY }}",
        "renovate_token": "${{ secrets.SPLICE_RENOVATE_TOKEN }}",
        "project_token": "${{ secrets.SPLICE_PROJECT_TOKEN }}",
    }

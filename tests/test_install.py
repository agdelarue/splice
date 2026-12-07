from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import pytest
import yaml

from conftest import ENTRY, TEMPLATE, VERSION, run_git
from delivery import common as splice_common
from delivery import install

SPLICE = install.plugin_repository()
CALL = re.compile(rf"uses: {re.escape(SPLICE)}/\.github/workflows/(splice-[\w-]+\.yml)@(\S+)")


def run(repo: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> list[dict]:
    assert install.install_main(["--target", str(repo), *extra]) == 0
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def calls(repo: Path) -> set[tuple[str, str, str]]:
    """(workflow, SPLICE reusable workflow, ref) for every call of SPLICE's reusable workflows in the repository."""
    return {
        (path.name, reusable, ref)
        for path in (repo / ".github/workflows").glob("*.yml")
        for reusable, ref in CALL.findall(path.read_text())
    }


@pytest.mark.spec("INSTALL-START-1")
@pytest.mark.spec("CLI-TOOL-3")
def test_preview_writes_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = run_git(repo, "status", "--porcelain")
    records = run(repo, capsys)
    assert run_git(repo, "status", "--porcelain") == before
    assert {r["action"] for r in records if "path" in r} == {"create"}
    assert records[-1]["summary"].startswith("preview")


@pytest.mark.spec("WF-CALLER-1")
@pytest.mark.spec("INSTALL-FILES-1")
def test_apply_seeds_the_pin_and_thin_workflows_only_and_is_idempotent(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    records = run(repo, capsys, "--apply")
    assert records[-1]["tests"] == "make" and records[-1]["spliceVersion"] == VERSION
    kit = repo / ".github/splice"
    assert sorted(path.name for path in kit.iterdir()) == ["config.json"]
    config = json.loads((kit / "config.json").read_text())
    assert config["spliceVersion"] == VERSION and config["defaultBranch"] == "main"
    assert config["ci"]["gateJob"] == "gate / CI gate"
    ci = (repo / ".github/workflows/pr-merge.yml").read_text()
    assert "branches: [main]" in ci and 'run: "make test"' in ci and "{{" not in ci.replace("${{", "")
    assert ".github/splice/scripts" not in "".join(p.read_text() for p in (repo / ".github/workflows").glob("*"))
    used = calls(repo)
    assert {ref for _, _, ref in used} == {f"v{VERSION}"}
    assert {reusable for _, reusable, _ in used} == {
        path.name for path in install.PLUGIN_ROOT.glob(".github/workflows/splice-*.yml")
    }
    assert "id: kind" in (repo / ".github/ISSUE_TEMPLATE/contract.yml").read_text()
    assert "never authority" in (repo / "research/README.md").read_text()
    settings = json.loads((repo / ".github/copilot/settings.json").read_text())
    assert settings["enabledPlugins"] == {"splice@splice": True}
    assert "<!-- splice:begin" in (repo / ".github/copilot-instructions.md").read_text()

    again = run(repo, capsys, "--apply")
    assert {r["action"] for r in again if "path" in r} <= {"unchanged", "keep"}


@pytest.mark.spec("DEP-SPLICE-1")
@pytest.mark.spec("INSTALL-FILES-3", "INSTALL-FILES-7", "PIN-INSTALL-2", "PIN-LAYOUT-4")
def test_upgrade_moves_the_pin_and_every_splice_tag_and_removes_the_copied_kit(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    config = repo / ".github/splice/config.json"
    config.write_text(config.read_text().replace(f'"spliceVersion": "{VERSION}"', '"spliceVersion": "0.0.1"'))
    workflows = repo / ".github/workflows"
    for path in workflows.glob("*.yml"):
        path.write_text(path.read_text().replace(f"@v{VERSION}", "@v0.0.1"))
    own = workflows / "deploy.yml"
    own.write_text("name: Deploy\njobs:\n  ship:\n    uses: octo/other/.github/workflows/x.yml@v0.0.1\n")
    legacy = repo / ".github/splice/scripts/delivery"
    legacy.mkdir(parents=True)
    (legacy / "lifecycle.py").write_text("old\n")
    (repo / ".github/splice/VERSION").write_text("0.0.1\n")
    (workflows / "learnings-digest.yml").write_text(
        "name: Learnings Digest\njobs:\n  digest:\n    steps:\n      - run: python3 .github/splice/scripts/x.py\n"
    )
    records = run(repo, capsys, "--apply")
    pin = next(r for r in records if r.get("path") == ".github/splice/config.json")
    assert pin["kind"] == "pin" and pin["applied"] and "was 0.0.1" in pin["note"]
    assert json.loads(config.read_text())["spliceVersion"] == VERSION
    assert {ref for _, _, ref in calls(repo)} == {f"v{VERSION}"}
    assert own.read_text().endswith("x.yml@v0.0.1\n")
    removed = {r["path"] for r in records if r.get("action") == "remove" and r["applied"]}
    assert removed == {".github/splice/scripts", ".github/splice/VERSION"}
    assert sorted(path.name for path in (repo / ".github/splice").iterdir()) == ["config.json"]
    digest = next(r for r in records if r.get("path") == ".github/workflows/learnings-digest.yml")
    assert digest["action"] == "keep" and ".github/splice/scripts/" in digest["note"]


@pytest.mark.spec("PIN-INSTALL-2")
def test_upgrade_pins_an_unpinned_configuration_keeping_it_as_written(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{\n  "schemaVersion": 1,\n  "branchPrefix": "work/"\n}\n')
    run(repo, capsys, "--apply")
    text = (kit / "config.json").read_text()
    assert text == f'{{\n  "spliceVersion": "{VERSION}",\n  "schemaVersion": 1,\n  "branchPrefix": "work/"\n}}\n'


@pytest.mark.spec("INSTALL-FILES-4", "PIN-INSTALL-3")
def test_install_refuses_a_repository_pinning_a_newer_splice(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "spliceVersion": "99.0.0"}\n')
    assert install.install_main(["--target", str(repo), "--apply"]) == 2
    assert "update your SPLICE plugin to 99.0.0" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.parametrize(
    ("pinned", "ci", "advice"),
    [
        ("0.0.1", False, "run it through splice.py, which runs the pinned release"),
        ("99.0.0", False, "update your SPLICE plugin to 99.0.0"),
        (None, False, "pins no SPLICE version"),
        ("0.0.1", True, "call SPLICE's workflows at the tag v0.0.1 or bump the pin"),
    ],
)
@pytest.mark.spec("PIN-RUN-5", "PIN-RUN-6", "PIN-CI-1")
@pytest.mark.spec("CLI-CONTEXT-4")
def test_every_command_refuses_a_version_skew_naming_who_updates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pinned: str | None, ci: bool, advice: str
) -> None:
    kit = tmp_path / ".github/splice"
    kit.mkdir(parents=True)
    config = {"schemaVersion": 1, **({"spliceVersion": pinned} if pinned else {})}
    (kit / "config.json").write_text(json.dumps(config))
    monkeypatch.setenv("GITHUB_ACTIONS", "true" if ci else "false")
    with pytest.raises(splice_common.VersionSkewError, match=re.escape(advice)):
        splice_common.load_config(tmp_path, required=True)
    (kit / "config.json").write_text(json.dumps({**config, "spliceVersion": VERSION}))
    assert splice_common.load_config(tmp_path, required=True)["spliceVersion"] == VERSION
    # A newer installed plugin runs the pinned release through splice.py; an older one must update.
    monkeypatch.setenv(splice_common.INSTALLED_VERSION, "99.0.0")
    assert splice_common.load_config(tmp_path, required=True)["spliceVersion"] == VERSION
    if not ci:
        monkeypatch.setenv(splice_common.INSTALLED_VERSION, "0.0.1")
        with pytest.raises(splice_common.VersionSkewError, match=f"update your SPLICE plugin to {VERSION}"):
            splice_common.load_config(tmp_path, required=True)


@pytest.mark.spec("INSTALL-FILES-2", "INSTALL-FILES-6", "PIN-LAYOUT-1", "PIN-LAYOUT-3")
def test_existing_files_are_kept_and_instructions_block_upserted(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr-merge.yml").write_text("name: Existing\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\nBe kind.\n")
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml")
    assert ci["action"] == "keep" and "splice-scope.yml" in ci["note"]
    assert (workflows / "pr-merge.yml").read_text() == "name: Existing\n"
    text = (repo / ".github/copilot-instructions.md").read_text()
    assert text.startswith("# House rules\n\nBe kind.\n\n<!-- splice:begin")
    assert text.endswith("<!-- splice:end -->\n")
    # A changed managed block is replaced in place, keeping surrounding content.
    edited = text.replace("## SPLICE Delivery", "## Old heading") + "\nAfter.\n"
    (repo / ".github/copilot-instructions.md").write_text(edited)
    run(repo, capsys, "--apply")
    final = (repo / ".github/copilot-instructions.md").read_text()
    assert "## SPLICE Delivery" in final and "Old heading" not in final and final.endswith("\nAfter.\n")


@pytest.mark.spec("INSTALL-FILES-6", "PIN-LAYOUT-3")
def test_unbalanced_block_is_refused() -> None:
    with pytest.raises(install.InstallError):
        install.upsert_block("<!-- splice:begin x -->\nno end\n", "block")


@pytest.mark.parametrize(
    ("files", "kind", "command"),
    [
        ({"package.json": '{"scripts": {"test": "vitest"}}', "pnpm-lock.yaml": ""}, "pnpm", "pnpm test"),
        ({"package.json": '{"scripts": {"test": "jest"}}', "package-lock.json": "{}"}, "npm", "npm test"),
        ({"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}'}, "none", None),
        ({"uv.lock": ""}, "uv", "uv run pytest"),
        ({"go.mod": "module x\n"}, "go", "go test ./..."),
        ({"Cargo.toml": ""}, "cargo", "cargo test --all-targets"),
        ({}, "none", None),
    ],
)
@pytest.mark.spec("INSTALL-TOOL-3")
def test_test_command_detection(tmp_path: Path, files: dict[str, str], kind: str, command: str | None) -> None:
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    detected, _, cmd = install.detect_tests(tmp_path)
    assert detected == kind
    if command:
        assert cmd == command
    else:
        assert cmd.endswith("exit 1")


@pytest.mark.spec("PIN-INSTALL-4")
def test_targets_are_a_checkout_root_the_primary_or_a_linked_worktree(repo: Path) -> None:
    linked = repo.parent / "linked"
    run_git(repo, "worktree", "add", "-b", "agents/x", str(linked))
    assert install.check_target(linked) == linked.resolve()
    (repo / "sub").mkdir()
    with pytest.raises(install.InstallError, match="repository root"):
        install.check_target(repo / "sub")


@pytest.mark.spec("INSTALL-HOOK-1", "INSTALL-HOOK-2", "PIN-HOOK-1", "PIN-HOOK-2")
def test_doctor_writes_this_clones_hook_chaining_an_existing_one_and_follows_the_plugin(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text("#!/bin/sh\necho mine\n")
    run(repo, capsys, "--apply")
    first = doctor_checks(repo, capsys, monkeypatch)["git-hook"]
    assert first["ok"] is True and str(first["detail"]).startswith("written") and str(ENTRY) in str(first["detail"])
    assert (hooks / "post-checkout.legacy").read_text() == "#!/bin/sh\necho mine\n"
    assert (hooks / "post-checkout").read_text() == install.hook_wrapper(ENTRY)
    assert os.access(hooks / "post-checkout", os.X_OK)
    assert str(doctor_checks(repo, capsys, monkeypatch)["git-hook"]["detail"]).startswith("current")
    moved = repo.parent / "plugin-1.2.3/skills/splice-cli/scripts/splice.py"
    monkeypatch.setattr(install, "ENTRY", moved)
    assert str(doctor_checks(repo, capsys, monkeypatch)["git-hook"]["detail"]).startswith("refreshed")
    assert f"entry='{moved}'" in (hooks / "post-checkout").read_text()
    assert (hooks / "post-checkout.legacy").read_text() == "#!/bin/sh\necho mine\n"
    assert not run_git(repo, "status", "--porcelain", "--ignored", ".git")


@pytest.mark.spec("INSTALL-HOOK-2", "PIN-HOOK-2")
def test_doctor_will_not_overwrite_an_unchained_hook(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text("#!/bin/sh\necho mine\n")
    (hooks / "post-checkout.legacy").write_text("#!/bin/sh\necho older\n")
    run(repo, capsys, "--apply")
    check = doctor_checks(repo, capsys, monkeypatch)["git-hook"]
    assert check["ok"] is False and "chain them by hand" in str(check["detail"])
    assert (hooks / "post-checkout").read_text() == "#!/bin/sh\necho mine\n"


def checkout(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "checkout", *args], cwd=cwd, capture_output=True, text=True, check=False)


def hook(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """The installed hook run as Git runs it, for its exact exit status (Git reports any failure as 1)."""
    wrapper = repo / ".git/hooks/post-checkout"
    return subprocess.run([str(wrapper), *args], cwd=repo, capture_output=True, text=True, check=False)


@pytest.mark.spec("INSTALL-HOOK-2", "INSTALL-HOOK-3", "INSTALL-REMOVE-1", "PIN-HOOK-2")
def test_hook_keeps_the_legacy_hooks_status_and_runs_without_the_plugin(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hooks = repo / ".git/hooks"
    seen = repo.parent / "legacy-seen"
    (hooks / "post-checkout").write_text(f'#!/bin/sh\nprintf "%s %s %s\\n" "$1" "$2" "$3" >> "{seen}"\nexit 3\n')
    (hooks / "post-checkout").chmod(0o755)
    monkeypatch.setattr(install, "ENTRY", repo.parent / "gone/splice.py")
    run(repo, capsys, "--apply")
    doctor_checks(repo, capsys, monkeypatch)
    head = run_git(repo, "rev-parse", "HEAD")
    assert checkout(repo, "-b", "plain").returncode != 0
    assert seen.read_text() == f"{head} {head} 1\n"
    assert hook(repo, "x", "y", "0").returncode == 3
    assert seen.read_text().splitlines()[-1] == "x y 0"
    (hooks / "post-checkout.legacy").unlink()
    assert hook(repo, "0" * 40, head, "1").returncode == 0


@pytest.mark.spec("INSTALL-HOOK-3", "PIN-HOOK-3")
@pytest.mark.spec("LIFE-CLEAN-1")
def test_hook_runs_the_plugins_sweep_only_on_worktree_creation(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "splice")
    doctor_checks(repo, capsys, monkeypatch)
    log = repo / ".git/splice-clean.log"
    run_git(repo, "checkout", "-b", "plain")
    run_git(repo, "checkout", "main")
    assert not log.exists()
    run_git(repo, "worktree", "add", "-b", "agents/issue-1", str(repo.parent / "wt1"))
    for _ in range(100):
        if log.exists() and "delivery sweep" in log.read_text():
            break
        time.sleep(0.05)
    assert "delivery sweep (worktree created)" in log.read_text()


def test_template_inventory_is_complete() -> None:
    for path in install.SEEDED:
        assert (TEMPLATE / path).is_file(), path


@pytest.mark.parametrize("command", [None, 'echo "a: b" && exit 1', "pytest -k 'x or y' # comment", "*glob"])
@pytest.mark.spec("INSTALL-TOOL-3")
def test_rendered_yaml_templates_parse_for_any_command(
    repo: Path, capsys: pytest.CaptureFixture[str], command: str | None
) -> None:
    extra = ("--test-command", command) if command else ()
    run(repo, capsys, "--apply", *extra)
    workflow = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    step = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert step == (command or 'echo "Set the test command in .github/workflows/pr-merge.yml (job: test)" && exit 1')
    for path in (*(repo / ".github/workflows").glob("*.yml"), repo / ".github/ISSUE_TEMPLATE/contract.yml"):
        assert yaml.safe_load(path.read_text())


def test_upgrade_flags_superseded_splice_workflows_but_not_a_projects_own(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "nightly.yml").write_text("name: Nightly\njobs: {x: {run: python3 .github/splice/scripts/a.py}}\n")
    (workflows / "ci.yml").write_text("name: Their CI\n")
    records = run(repo, capsys, "--apply")
    superseded = next(r for r in records if r.get("path") == ".github/workflows/nightly.yml")
    assert superseded["action"] == "keep" and "preview-release.yml" in superseded["note"]
    assert (workflows / "nightly.yml").exists()
    assert not any(r.get("path") == ".github/workflows/ci.yml" for r in records)
    assert (workflows / "pr-merge.yml").is_file() and (workflows / "ci.yml").read_text() == "name: Their CI\n"


@pytest.mark.spec("INSTALL-FILES-2")
def test_upgrade_flags_an_incompatible_pr_workflow_and_missing_trusted_authors(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    old_ci = (
        'run-name: "CI ${{ github.event.pull_request.number }}"\n'
        "jobs:\n  gate:\n    run: python3 .github/splice/scripts/splice_ci.py aggregate\n"
    )
    (workflows / "pr-merge.yml").write_text(old_ci)
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "ci": {"gateJob": "CI gate"}}\n')
    records = run(repo, capsys)
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml")
    for missing in ("splice-scope.yml", "splice-gate.yml", "run-name", "suites", ".github/splice/scripts/"):
        assert missing in ci["note"], missing
    config = next(r for r in records if r.get("path") == ".github/splice/config.json")
    assert "trustedAuthors" in config["note"]


@pytest.mark.spec("INSTALL-DOCTOR-7")
def test_template_workflows_are_compatible() -> None:
    config = json.loads((TEMPLATE / ".github/splice/config.json").read_text().split('"defaultBranch"')[0] + '"x": 1}')
    config = {"ci": {"gateJob": "gate / CI gate"}, **config}
    assert install.ci_problems((TEMPLATE / ".github/workflows/pr-merge.yml").read_text(), config) == []
    assert (
        "ci.gateJob 'CI gate'"
        in install.ci_problems(
            (TEMPLATE / ".github/workflows/pr-merge.yml").read_text(), {"ci": {"gateJob": "CI gate"}}
        )[0]
    )
    full = (TEMPLATE / ".github/workflows/preview-release.yml").read_text()
    assert install.full_problems(full) == []
    # A Preview Release that does not grant its select job `actions: write` cannot cancel a run with nothing to test.
    assert "actions: write" in install.full_problems(full.replace("actions: write", "actions: read"))[0]


@pytest.mark.spec("DEP-DASH-1", "DEP-DASH-5")
def test_dependency_upkeep_ships_with_every_install_and_tracks_the_splice_pin(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    renovate = json.loads((repo / ".github/renovate.json").read_text())
    assert renovate["dependencyDashboardApproval"] is True
    (splice,) = renovate["customManagers"]
    assert splice["depNameTemplate"] == SPLICE
    match = re.search(
        splice["matchStrings"][0].replace("(?<", "(?P<"), (repo / ".github/splice/config.json").read_text()
    )
    assert match and match["currentValue"] == VERSION
    workflow = yaml.safe_load((repo / ".github/workflows/dependency-dashboard.yml").read_text())
    assert workflow["jobs"]["dashboard"]["permissions"] == {
        "contents": "read",
        "issues": "write",
        "pull-requests": "read",
    }


# GitHub setup.


def setup_config(tmp_path: Path, **values: object) -> Path:
    kit = tmp_path / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": VERSION, **values}))
    return tmp_path


@pytest.mark.spec("INSTALL-START-2")
def test_labels_create_the_learnings_digest_labels_under_configured_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from delivery import github_setup

    target = setup_config(tmp_path, labels={"learningsCollected": "triaged"})
    created: list[str] = []

    def gh(*args: str, **_kwargs: object) -> object:
        if args[:2] == ("label", "create"):
            created.append(args[2])
        return [{"name": "agent-intake"}] if args[:2] == ("label", "list") else {}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", gh)
    assert github_setup.labels(target, apply=True) == 0
    assert {"learnings-digest", "triaged"} <= set(created) and "learnings-collected" not in created
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert {"label": "learnings-digest", "action": "create", "applied": True} in lines


PROFILES = {"tiers": {"low": {"model": "m-l"}, "medium": {"model": "m-m"}}}


@pytest.mark.spec("BUDGET-USAGE-10")
def test_profile_fields_plan_creates_missing_fields_and_reports_mismatches() -> None:
    from delivery import github_setup

    default = github_setup.profile_fields({"executionProfiles": None})
    assert len(default) == len(github_setup.PROFILE_FIELDS) and default[0]["options"] == ["low", "medium", "high"]
    wanted = github_setup.profile_fields({"executionProfiles": PROFILES})
    assert [(field["name"], field["dataType"]) for field in wanted] == list(github_setup.PROFILE_FIELDS)
    assert wanted[0]["options"] == ["low", "medium"] and wanted[-1]["options"] == ["Complete", "Partial"]
    existing = [
        {"name": "Status", "dataType": "SINGLE_SELECT", "options": [{"name": "Ready"}]},
        {"name": "Tier", "dataType": "SINGLE_SELECT", "options": [{"name": "low"}]},
        {"name": "Model", "dataType": "TEXT", "options": []},
        {"name": "Budget", "dataType": "TEXT", "options": []},
    ]
    plan = {item["name"]: item for item in github_setup.plan_fields(wanted, existing)}
    assert plan["Tier"]["action"] == "mismatch" and "medium" in plan["Tier"]["note"]
    assert plan["Model"]["action"] == "unchanged"
    assert plan["Budget"]["action"] == "mismatch" and "TEXT" in plan["Budget"]["note"]
    assert {name for name, item in plan.items() if item["action"] == "create"} == {
        "Effort",
        "AI credits used",
        "Agent-min",
        "Elapsed min",
        "Resource coverage",
    }
    with pytest.raises(github_setup.SetupError):
        github_setup.profile_fields({"executionProfiles": {"tiers": {}}})


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize("profiles", [None, PROFILES])
@pytest.mark.spec("INSTALL-START-1", "INSTALL-START-2")
@pytest.mark.spec("BUDGET-USAGE-10", "CLI-TOOL-3")
def test_project_creates_usage_fields_with_apply_with_or_without_profiles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    apply: bool,
    profiles: dict[str, object] | None,
) -> None:
    from delivery import github_setup

    target = setup_config(tmp_path, project={"number": 4, "url": "u"}, executionProfiles=profiles)
    created: list[dict[str, object]] = []
    lanes = [{"id": f"o{i}", "name": lane} for i, (lane, _, _) in enumerate(github_setup.LANES)]
    fields = [{"id": "F1", "name": "Model", "dataType": "TEXT"}, {"id": "F2", "name": "Title", "dataType": "TITLE"}]

    def graphql(query: str, **variables: object) -> dict[str, object]:
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
        if "createProjectV2Field" in query:
            created.append(variables)
            return {"createProjectV2Field": {"projectV2Field": {"id": "new"}}}
        if query.lstrip().startswith("mutation"):
            return {}
        project = {
            "id": "P_4",
            "number": 4,
            "url": "u",
            "field": {"id": "F", "options": lanes},
            "fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}},
        }
        return {"user": {"projectV2": project}}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kw: {"node_id": "R_1"})
    monkeypatch.setattr(github_setup, "graphql", graphql)
    assert github_setup.project(target, apply=apply, number=None, title="t", replace=False) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    planned = {line["field"]: line["action"] for line in lines if "field" in line}
    assert planned["Model"] == "unchanged" and len(planned) == len(github_setup.PROFILE_FIELDS)
    expected = [name for name, _ in github_setup.PROFILE_FIELDS if name != "Model"]
    assert [variables["name"] for variables in created] == (expected if apply else [])
    if apply:
        tier = next(variables for variables in created if variables["name"] == "Tier")
        tiers = ["low", "medium"] if profiles else ["low", "medium", "high"]
        assert tier["type"] == "SINGLE_SELECT" and [o["name"] for o in tier["options"]] == tiers
        budget = next(variables for variables in created if variables["name"] == "Budget")
        assert budget["type"] == "NUMBER" and budget["options"] is None


@pytest.mark.spec("BUDGET-PROFILE-1")
def test_execution_profiles_render_tiers_with_budget_ranges(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply", "--execution-profiles", "low=fast-1,medium=main-2,high=deep-3")
    tiers = json.loads((repo / ".github/splice/config.json").read_text())["executionProfiles"]["tiers"]
    models = {name: tier["model"] for name, tier in tiers.items()}
    assert models == {"low": "fast-1", "medium": "main-2", "high": "deep-3"}
    assert tiers["high"]["effort"] == "high" and tiers["medium"]["budget"] == {"minimum": 150, "maximum": 800}


@pytest.mark.spec("BUDGET-PROFILE-1")
def test_execution_profiles_default_off_and_reject_incomplete_specs(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    assert json.loads((repo / ".github/splice/config.json").read_text())["executionProfiles"] is None
    assert install.install_main(["--target", str(repo), "--execution-profiles", "low=a,medium=b"]) == 2
    assert "needs a model for high" in capsys.readouterr().out


def doctor_checks(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> dict[str, dict[str, object]]:
    real = subprocess.run

    def gh_offline(command: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[0] == "gh":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", gh_offline)
    install.doctor(repo)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    return {record["check"]: record for record in records if "check" in record}


@pytest.mark.spec("INSTALL-DOCTOR-2")
def test_doctor_on_a_bare_repository_reports_only_that_splice_is_missing(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert set(checks) == {"installed", "gh-auth"}
    assert checks["installed"]["ok"] is False


@pytest.mark.parametrize(
    ("pinned", "ok", "advice"),
    [
        ("0.0.1", True, "your plugin " + VERSION + " runs it through splice.py"),
        ("99.0.0", False, "update your SPLICE plugin"),
    ],
)
@pytest.mark.spec("INSTALL-DOCTOR-3", "PIN-DOCTOR-2")
def test_doctor_says_which_side_of_a_version_skew_to_update(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, pinned: str, ok: bool, advice: str
) -> None:
    run(repo, capsys, "--apply")
    config = repo / ".github/splice/config.json"
    config.write_text(config.read_text().replace(f'"spliceVersion": "{VERSION}"', f'"spliceVersion": "{pinned}"'))
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"]["ok"] is ok and advice in str(checks["version-pin"]["detail"])
    assert checks["workflow-tags"]["ok"] is False and f"not at the pin v{pinned}" in str(
        checks["workflow-tags"]["detail"]
    )


@pytest.mark.spec("INSTALL-DOCTOR-4", "PIN-DOCTOR-1")
def test_doctor_requires_every_splice_workflow_tag_to_equal_the_pin(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"]["ok"] is True and checks["workflow-tags"]["ok"] is True
    assert checks["legacy-kit"]["ok"] is True
    bless = repo / ".github/workflows/preview-release-bless.yml"
    bless.write_text(bless.read_text().replace(f"splice-bless.yml@v{VERSION}", "splice-bless.yml@main"))
    tags = doctor_checks(repo, capsys, monkeypatch)["workflow-tags"]
    assert tags["ok"] is False and "preview-release-bless.yml calls splice-bless.yml@main" in str(tags["detail"])


@pytest.mark.spec("INSTALL-DOCTOR-6", "PIN-LAYOUT-4")
def test_doctor_flags_splice_code_copied_into_the_repository(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    (repo / ".github/splice/scripts").mkdir()
    legacy = doctor_checks(repo, capsys, monkeypatch)["legacy-kit"]
    assert legacy["ok"] is False and ".github/splice/scripts" in str(legacy["detail"])


@pytest.mark.parametrize(
    ("workflow", "check", "other"),
    [
        (install.PR_MERGE, "pr-workflow", "preview-release-workflow"),
        (install.PREVIEW_RELEASE, "preview-release-workflow", "pr-workflow"),
    ],
)
@pytest.mark.spec("INSTALL-DOCTOR-7")
def test_doctor_names_each_workflow_check_after_the_workflow_it_verifies(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    workflow: Path | str,
    check: str,
    other: str,
) -> None:
    run(repo, capsys, "--apply")
    (repo / workflow).unlink()
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks[check]["ok"] is False and "the whole workflow" in str(checks[check]["detail"])
    assert checks[other]["ok"] is True


@pytest.mark.spec("SPEC-ADOPT-5")
def test_spec_indexes_are_seeded_once_under_the_configured_root(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config = json.loads((repo / ".github/splice/config.json").read_text())
    assert config["specs"] == {"root": "docs", "domain": "origin"}
    assert config["ci"]["suites"]["specs"] == {"jobs": ["specs"], "stages": ["pr", "full"]}
    for path in install.SPEC_INDEXES:
        assert "domain: origin\n" in (repo / path).read_text()
    assert doctor_checks(repo, capsys, monkeypatch)["specs"]["ok"] is True
    (repo / "docs/README.md").write_text("# Ours\n")
    records = run(repo, capsys, "--apply")
    assert next(r for r in records if r.get("path") == "docs/README.md")["action"] == "keep"
    assert (repo / "docs/README.md").read_text() == "# Ours\n"
    (repo / "docs/technical-specs/README.md").unlink()
    specs = doctor_checks(repo, capsys, monkeypatch)["specs"]
    assert specs["ok"] is False and "docs/technical-specs/README.md" in str(specs["detail"])

    config["specs"] = {"root": "spec", "domain": "acme"}
    (repo / ".github/splice/config.json").write_text(json.dumps(config))
    run(repo, capsys, "--apply")
    assert "domain: acme\n" in (repo / "spec/product-specs/README.md").read_text()


@pytest.mark.spec("SPEC-ADOPT-5")
def test_upgrade_seeds_the_contract_form_and_flags_the_superseded_work_form(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    old = repo / ".github/ISSUE_TEMPLATE/work.yml"
    old.parent.mkdir(parents=True)
    old.write_text("name: Work contract\n")
    (repo / "docs").mkdir()
    (repo / "docs/README.md").write_text("# Our docs\n")
    records = run(repo, capsys, "--apply")
    kept = next(r for r in records if r.get("path") == str(old.relative_to(repo)))
    assert kept["action"] == "keep" and "superseded by .github/ISSUE_TEMPLATE/contract.yml" in kept["note"]
    assert (repo / install.CONTRACT_FORM).is_file() and old.is_file()
    readme = next(r for r in records if r.get("path") == "docs/README.md")
    assert readme["action"] == "keep" and "not a spec index yet" in readme["note"]
    assert (repo / "docs/product-specs/README.md").is_file()
    assert doctor_checks(repo, capsys, monkeypatch)["contract-form"]["ok"] is True


@pytest.mark.spec("INSTALL-FILES-5", "INSTALL-DOCTOR-12", "PIN-LAYOUT-2")
def test_the_contract_form_is_splice_core_restored_by_install_and_checked_by_doctor(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lifecycle CLIs depend on the form's format: install writes it, every upgrade replaces a local edit, and
    doctor flags an edited or missing form."""
    run(repo, capsys, "--apply")
    form = repo / install.CONTRACT_FORM
    core = (TEMPLATE / install.CONTRACT_FORM).read_text()
    assert form.read_text() == core and doctor_checks(repo, capsys, monkeypatch)["contract-form"]["ok"] is True
    form.write_text(core + "      # Never paste raw reports.\n")
    edited = doctor_checks(repo, capsys, monkeypatch)["contract-form"]
    assert edited["ok"] is False and "differs from SPLICE" in str(edited["detail"])
    restored = next(r for r in run(repo, capsys, "--apply") if r.get("path") == str(install.CONTRACT_FORM))
    assert restored["kind"] == "core" and restored["action"] == "update" and "SPLICE core" in restored["note"]
    assert form.read_text() == core
    form.unlink()
    missing = doctor_checks(repo, capsys, monkeypatch)["contract-form"]
    assert missing["ok"] is False and "is missing" in str(missing["detail"])


def test_research_off_seeds_no_research_readme(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"research": None}))
    run(repo, capsys, "--apply")
    assert not (repo / "research").exists()


@pytest.mark.spec("INSTALL-DOCTOR-8")
def test_setup_seeds_a_test_plan_and_doctor_checks_it(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config_path = repo / ".github/splice/config.json"
    config = json.loads(config_path.read_text())
    assert config["ci"]["suites"]["checks"] == {"jobs": ["test"], "stages": ["pr", "full"]}
    checks = doctor_checks(repo, capsys, monkeypatch)
    plan = checks["test-plan"]
    assert plan["ok"] is False and "no suite runs locally" in str(plan["detail"])
    # The seeded workflow is wired: the gate needs every suite job, scope controls each, each tests the candidate.
    wired = ("gate-needs", "scope-control", "candidate-checkout", "plan-references")
    assert all(checks[name]["ok"] for name in wired), [checks[name] for name in wired]
    assert "required-check" not in checks  # read through gh, which is offline here
    config["ci"]["suites"]["checks"] = {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}
    config_path.write_text(json.dumps(config))
    plan = doctor_checks(repo, capsys, monkeypatch)["test-plan"]
    assert plan["ok"] is True and plan["detail"] == "local: checks; pr: checks, specs; full: checks, specs"
    workflow = repo / ".github/workflows/pr-merge.yml"
    workflow.write_text(workflow.read_text().replace("needs: [scope, test, specs]", "needs: [scope, test, specs, e2e]"))
    config["ci"]["suites"]["checks"]["narrow"] = "tools/pick-tests"
    config_path.write_text(json.dumps(config))
    detail = str(doctor_checks(repo, capsys, monkeypatch)["test-plan"]["detail"])
    assert "gate jobs in no suite: e2e" in detail and "`tools/pick-tests` not found" in detail
    del config["ci"]["suites"]
    config_path.write_text(json.dumps(config))
    plan = doctor_checks(repo, capsys, monkeypatch)["test-plan"]
    assert plan["ok"] is False and str(plan["detail"]).startswith("ci.suites is missing")


@pytest.mark.spec("INSTALL-DOCTOR-11", "CONFIG-TIER-3")
def test_doctor_requires_a_high_tier_when_execution_profiles_set_tiers(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["tiers"]["ok"] is True
    config_path = repo / ".github/splice/config.json"
    config = json.loads(config_path.read_text())
    config["executionProfiles"] = {"tiers": {"low": {"model": "m", "budget": [1, 2]}}}
    config_path.write_text(json.dumps(config))
    tiers = doctor_checks(repo, capsys, monkeypatch)["tiers"]
    assert tiers["ok"] is False and "no `high`" in str(tiers["detail"])


def test_a_detected_test_command_also_runs_locally(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    run(repo, capsys, "--apply")
    suites = json.loads((repo / ".github/splice/config.json").read_text())["ci"]["suites"]
    assert suites["checks"] == {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}


@pytest.mark.spec("INSTALL-DOCTOR-9")
def test_doctor_checks_the_named_cleanup_command_exists(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["cleanup"] == {
        "check": "cleanup",
        "ok": True,
        "detail": "no project cleanup command (optional)",
    }
    config_path = repo / ".github/splice/config.json"
    config = json.loads(config_path.read_text())
    config["cleanup"] = {"command": "tools/teardown-stack --force"}
    config_path.write_text(json.dumps(config))
    missing = doctor_checks(repo, capsys, monkeypatch)["cleanup"]
    assert missing["ok"] is False and "`tools/teardown-stack` not found" in str(missing["detail"])
    (repo / "tools").mkdir()
    (repo / "tools/teardown-stack").write_text("#!/bin/sh\n")
    assert doctor_checks(repo, capsys, monkeypatch)["cleanup"]["ok"] is True


@pytest.mark.spec("CI-RUN-1", "WF-CALLER-1")
@pytest.mark.spec("INSTALL-DOCTOR-5")
def test_a_configured_runner_reaches_every_splice_call_and_doctor_checks_it(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    labels = ["self-hosted", "ci-linux"]
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "ci": {"runsOn": labels}}))
    run(repo, capsys, "--apply")
    pr_merge = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    assert pr_merge["jobs"]["scope"]["with"]["runs-on"] == json.dumps(labels)
    assert pr_merge["jobs"]["test"]["runs-on"] == labels
    assert doctor_checks(repo, capsys, monkeypatch)["workflow-runners"]["ok"] is True
    bless = repo / ".github/workflows/preview-release-bless.yml"
    bless.write_text(bless.read_text().replace(f"runs-on: '{json.dumps(labels)}'", "runs-on: ubuntu-latest"))
    check = doctor_checks(repo, capsys, monkeypatch)["workflow-runners"]
    assert check["ok"] is False and "preview-release-bless.yml job bless runs on ubuntu-latest" in str(check["detail"])


@pytest.mark.spec("INSTALL-DOCTOR-16")
def test_doctor_usage_fields_reports_missing_and_mistyped_project_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    from delivery import github_setup

    fields = [
        {"name": "Tier", "dataType": "SINGLE_SELECT", "options": [{"name": "low"}, {"name": "medium"}]},
        {"name": "Budget", "dataType": "TEXT"},
    ]
    monkeypatch.setattr(
        github_setup,
        "graphql",
        lambda _query, **_vars: {"node": {"fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}}}},
    )
    assert github_setup.usage_field_status({})[0] is False
    ok, detail = github_setup.usage_field_status({"project": {"id": "P_1"}, "executionProfiles": None})
    assert not ok and "Tier lacks options high" in detail and "Budget is TEXT, not NUMBER" in detail
    assert "Model is missing" in detail

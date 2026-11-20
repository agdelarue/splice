from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
import yaml

import install
from conftest import TEMPLATE, run_git


def run(repo: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> list[dict]:
    assert install.main(["files", "--target", str(repo), *extra]) == 0
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_preview_writes_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = run_git(repo, "status", "--porcelain")
    records = run(repo, capsys)
    assert run_git(repo, "status", "--porcelain") == before
    assert {r["action"] for r in records if "path" in r} == {"create"}
    assert records[-1]["summary"].startswith("preview")


def test_apply_installs_rendered_kit_and_is_idempotent(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    records = run(repo, capsys, "--apply")
    assert records[-1]["tests"] == "make"
    kit = repo / ".github/agentic-sdlc"
    assert os.access(kit / "scripts/sdlc_ci.py", os.X_OK)
    assert os.access(kit / "hooks/post-checkout", os.X_OK)
    assert (kit / "VERSION").read_text().strip() == json.loads((install.PLUGIN_ROOT / "plugin.json").read_text())[
        "version"
    ]
    ci = (repo / ".github/workflows/pr-merge.yml").read_text()
    assert "branches: [main]" in ci and 'run: "make test"' in ci and "{{" not in ci.replace("${{", "")
    config = json.loads((kit / "config.json").read_text())
    assert config["defaultBranch"] == "main"
    work = (repo / ".github/ISSUE_TEMPLATE/work.yml").read_text()
    assert "value: main" in work
    settings = json.loads((repo / ".github/copilot/settings.json").read_text())
    assert settings["enabledPlugins"] == {"agentic-sdlc@agentic-sdlc": True}
    assert "<!-- agentic-sdlc:begin" in (repo / ".github/copilot-instructions.md").read_text()

    again = run(repo, capsys, "--apply")
    assert {r["action"] for r in again if "path" in r} <= {"unchanged", "keep"}


def test_existing_files_are_kept_and_instructions_block_upserted(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr-merge.yml").write_text("name: Existing\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\nBe kind.\n")
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml")
    assert ci["action"] == "keep" and "the agentic-sdlc CI gate job" in ci["note"]
    assert (workflows / "pr-merge.yml").read_text() == "name: Existing\n"
    text = (repo / ".github/copilot-instructions.md").read_text()
    assert text.startswith("# House rules\n\nBe kind.\n\n<!-- agentic-sdlc:begin")
    assert text.endswith("<!-- agentic-sdlc:end -->\n")
    # A changed managed block is replaced in place, keeping surrounding content.
    edited = text.replace("## Agentic Delivery", "## Old heading") + "\nAfter.\n"
    (repo / ".github/copilot-instructions.md").write_text(edited)
    run(repo, capsys, "--apply")
    final = (repo / ".github/copilot-instructions.md").read_text()
    assert "## Agentic Delivery" in final and "Old heading" not in final and final.endswith("\nAfter.\n")


def test_unbalanced_block_is_refused() -> None:
    with pytest.raises(install.InstallError):
        install.upsert_block("<!-- agentic-sdlc:begin x -->\nno end\n", "block")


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
def test_test_command_detection(tmp_path: Path, files: dict[str, str], kind: str, command: str | None) -> None:
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    detected, _, cmd = install.detect_tests(tmp_path)
    assert detected == kind
    if command:
        assert cmd == command
    else:
        assert cmd.endswith("exit 1")


def test_linked_worktree_and_subdirectory_targets_are_refused(repo: Path) -> None:
    linked = repo.parent / "linked"
    run_git(repo, "worktree", "add", "-b", "agents/x", str(linked))
    with pytest.raises(install.InstallError, match="primary checkout"):
        install.check_target(linked)
    (repo / "sub").mkdir()
    with pytest.raises(install.InstallError, match="repository root"):
        install.check_target(repo / "sub")


def test_git_hook_chains_existing_hook(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text("#!/bin/sh\necho mine\n")
    assert install.main(["git-hook", "--target", str(repo)]) == 0
    assert json.loads(capsys.readouterr().out)["action"] == "chain-existing"
    assert "echo mine" in (hooks / "post-checkout").read_text()
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    capsys.readouterr()
    assert (hooks / "post-checkout.legacy").read_text() == "#!/bin/sh\necho mine\n"
    assert install.HOOK_MARKER in (hooks / "post-checkout").read_text()
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    assert json.loads(capsys.readouterr().out)["action"] == "unchanged"


def test_hook_runs_sweep_only_on_worktree_creation(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    log = repo / ".git/agentic-sdlc-clean.log"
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
    for path in (*install.MANAGED, *install.SEEDED):
        assert (TEMPLATE / path).is_file(), path


@pytest.mark.parametrize("command", [None, 'echo "a: b" && exit 1', "pytest -k 'x or y' # comment", "*glob"])
def test_rendered_yaml_templates_parse_for_any_command(
    repo: Path, capsys: pytest.CaptureFixture[str], command: str | None
) -> None:
    extra = ("--test-command", command) if command else ()
    run(repo, capsys, "--apply", *extra)
    workflow = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    step = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert step == (command or 'echo "Set the test command in .github/workflows/pr-merge.yml (job: test)" && exit 1')
    for path in (
        ".github/workflows/preview-release.yml",
        ".github/workflows/preview-release-check.yml",
        ".github/workflows/preview-release-bless.yml",
        ".github/ISSUE_TEMPLATE/work.yml",
    ):
        assert yaml.safe_load((repo / path).read_text())


def test_upgrade_removes_retired_scripts_and_flags_superseded_workflows(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scripts = repo / ".github/agentic-sdlc/scripts"
    scripts.mkdir(parents=True)
    (scripts / "sdlc_contract.py").write_text("old\n")
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "nightly.yml").write_text("name: Nightly\n")
    records = run(repo, capsys, "--apply")
    retired = next(r for r in records if r.get("path", "").endswith("sdlc_contract.py"))
    assert retired["action"] == "remove" and retired["applied"]
    assert not (scripts / "sdlc_contract.py").exists()
    superseded = next(r for r in records if r.get("path") == ".github/workflows/nightly.yml")
    assert superseded["action"] == "keep" and "preview-release.yml" in superseded["note"]
    assert (workflows / "nightly.yml").exists()


def test_managed_files_cover_the_whole_kit_except_config() -> None:
    names = {str(path) for path in install.MANAGED}
    assert ".github/agentic-sdlc/config.json" not in names
    assert ".github/agentic-sdlc/scripts/sdlc_ci.py" in names
    assert ".github/agentic-sdlc/hooks/post-checkout" in names


def test_upgrade_flags_an_incompatible_ci_workflow_and_missing_trusted_authors(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    old_ci = (
        'run-name: "CI ${{ github.event.pull_request.number }}"\n'
        "jobs:\n  gate:\n    run: python3 x/sdlc_ci.py aggregate\n"
    )
    (workflows / "ci.yml").write_text(old_ci)
    kit = repo / ".github/agentic-sdlc"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "labels": {"nightlyFailure": "nightly-ci-failure"}}\n')
    (kit / "VERSION").write_text("0.4.0\n")
    records = run(repo, capsys)
    ci = next(r for r in records if r.get("path") == ".github/workflows/ci.yml")
    assert "run-name" in ci["note"] and "suites" in ci["note"] and "CI gate job" not in ci["note"]
    assert "pr-merge.yml" in ci["note"]
    config = next(r for r in records if r.get("path") == ".github/agentic-sdlc/config.json")
    assert "trustedAuthors" in config["note"]


def test_template_ci_workflow_is_compatible() -> None:
    assert install.ci_problems((TEMPLATE / ".github/workflows/pr-merge.yml").read_text()) == []


def test_upgrade_keeps_earlier_workflow_names_instead_of_seeding_duplicates(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    for earlier in install.RENAMED.values():
        (repo / earlier).write_text("name: Earlier\n")
    kit = repo / ".github/agentic-sdlc"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.4.0\n")
    records = run(repo, capsys, "--apply")
    for new, earlier in install.RENAMED.items():
        assert not (repo / new).exists()
        record = next(r for r in records if r.get("path") == str(earlier))
        assert record["action"] == "keep" and new.name in record["note"]


def test_fresh_install_seeds_new_workflow_names_beside_unrelated_ones(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: Their CI\n")
    run(repo, capsys, "--apply")
    assert (workflows / "pr-merge.yml").is_file() and (workflows / "ci.yml").read_text() == "name: Their CI\n"


def test_dependency_upkeep_is_opt_in(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply")
    assert not (repo / ".github/renovate.json").exists()
    assert json.loads((repo / ".github/agentic-sdlc/config.json").read_text())["dependencyUpkeep"] == {"enabled": False}
    records = run(repo, capsys, "--apply", "--dependency-upkeep")
    config = next(r for r in records if r.get("path") == ".github/agentic-sdlc/config.json")
    assert "dependencyUpkeep.enabled" in config["note"]
    assert json.loads((repo / ".github/renovate.json").read_text())["dependencyDashboardApproval"] is True
    assert yaml.safe_load((repo / ".github/workflows/dependency-dashboard.yml").read_text())["permissions"] == {
        "contents": "read"
    }


def test_upgrade_links_new_workflows_to_the_kept_earlier_ones(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: CI\n")
    (workflows / "full-ci.yml").write_text("name: Full CI\n")
    kit = repo / ".github/agentic-sdlc"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.4.0\n")
    run(repo, capsys, "--apply")
    check = yaml.safe_load((workflows / "preview-release-check.yml").read_text())
    assert check[True]["workflow_run"]["workflows"] == ["Full CI"]
    assert not (workflows / "preview-release.yml").exists()


def test_upgrade_from_a_nightly_kit_calls_the_kept_pr_workflow(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: CI\n")
    (workflows / "nightly.yml").write_text("name: Nightly\n")
    kit = repo / ".github/agentic-sdlc"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.1.0\n")
    run(repo, capsys, "--apply")
    assert not (workflows / "pr-merge.yml").exists()
    preview = yaml.safe_load((workflows / "preview-release.yml").read_text())
    assert preview["jobs"]["validate"]["uses"] == "./.github/workflows/ci.yml"

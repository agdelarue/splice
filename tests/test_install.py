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
    ci = (repo / ".github/workflows/ci.yml").read_text()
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
    (workflows / "ci.yml").write_text("name: Existing\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\nBe kind.\n")
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/ci.yml")
    assert ci["action"] == "keep" and "no agentic-sdlc gate" in ci["note"]
    assert (workflows / "ci.yml").read_text() == "name: Existing\n"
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
    workflow = yaml.safe_load((repo / ".github/workflows/ci.yml").read_text())
    step = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert step == (command or 'echo "Set the test command in .github/workflows/ci.yml (job: test)" && exit 1')
    for path in (".github/workflows/release.yml", ".github/ISSUE_TEMPLATE/work.yml"):
        assert yaml.safe_load((repo / path).read_text())

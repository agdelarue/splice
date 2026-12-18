from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "kit"
SKILLS = KIT / ".github/skills"
CLI = SKILLS / "splice-cli"
TEMPLATE = CLI / "templates"
SCRIPTS = CLI / "scripts"
ENTRY = SCRIPTS / "splice.py"
VERSION = json.loads((CLI / "version.json").read_text())["version"]

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tools"))


def cli_module(script: str) -> Path:
    """The engine module behind a role command (`lead.py` or `lead`): delivery/lead_cli.py."""
    return SCRIPTS / "delivery" / f"{script.removesuffix('.py')}_cli.py"


def command(script: str) -> list[str]:
    """The `splice.py <command>` argv prefix for a role command named `lead.py` or `lead`."""
    return [str(ENTRY), script.removesuffix(".py")]


def run_git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def preview_of(output: str) -> str | None:
    """The approved-preview digest a setup, install or upgrade preview printed last."""
    found = None
    for line in output.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and str(value.get("preview") or "").startswith("sha256:"):
            found = value["preview"]
    return found


def approved(main: Callable[[list[str]], int], argv: list[str]) -> int:
    """Run `setup`, `install` or `upgrade` with `--apply` as the human approves it: preview, then apply that preview's
    digest. Without `--apply`, or with `--preview` already given, the command runs as is."""
    if "--apply" not in argv or "--preview" in argv:
        return main(argv)
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        code = main([argument for argument in argv if argument != "--apply"])
    digest = preview_of(shown.getvalue())
    if code or digest is None:
        sys.stdout.write(shown.getvalue())
        return code or 1
    return main([*argv, "--preview", digest])


def approved_run(args: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
    """`approved` for a `splice.py setup|install|upgrade ... --apply` subprocess."""
    if "--apply" not in args or "--preview" in args:
        return subprocess.run(args, capture_output=True, text=True, check=False, **options)
    shown = subprocess.run(
        [argument for argument in args if argument != "--apply"], capture_output=True, text=True, check=False, **options
    )
    digest = preview_of(shown.stdout)
    if shown.returncode or digest is None:
        return shown
    return subprocess.run([*args, "--preview", digest], capture_output=True, text=True, check=False, **options)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A primary checkout with one commit on main and a bare origin."""
    origin = tmp_path / "origin.git"
    run_git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    work = tmp_path / "work"
    work.mkdir()
    run_git(work, "init", "-b", "main")
    run_git(work, "config", "user.email", "test@example.com")
    run_git(work, "config", "user.name", "Test")
    run_git(work, "config", "commit.gpgsign", "false")
    (work / "README.md").write_text("# sample\n")
    run_git(work, "add", ".")
    run_git(work, "commit", "-m", "initial")
    run_git(work, "remote", "add", "origin", str(origin))
    run_git(work, "push", "-u", "origin", "main")
    return work


@pytest.fixture(autouse=True)
def offline_splice_source(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never fetch SPLICE from GitHub: releases come from a local source a test sets up, else from none."""
    monkeypatch.setenv("SPLICE_SOURCE", str(tmp_path_factory.getbasetemp() / "no-splice-source"))

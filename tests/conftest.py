from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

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

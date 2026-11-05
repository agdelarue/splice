from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SETUP = ROOT / "skills/sdlc-setup"
TEMPLATE = SETUP / "template"
SCRIPTS = TEMPLATE / ".github/agentic-sdlc/scripts"

for path in (SCRIPTS, SETUP / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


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

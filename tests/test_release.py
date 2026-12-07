"""Pinned execution: splice.py runs the release a checkout pins, so a Lead can deliver a SPLICE upgrade."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ENTRY, VERSION, run_git
from delivery import release
from delivery.common import BlockedError

PINNED = "0.0.9"
REPORTER = """import json, os, sys
print(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                  "installed": os.environ.get("SPLICE_INSTALLED_VERSION"),
                  "entry": os.environ.get("SPLICE_INSTALLED_ENTRY")}))
"""


def splice_release(tmp_path: Path, tag: str, version: str) -> Path:
    """A SPLICE repository whose tag `tag` holds a release `version` whose splice.py reports how it was run."""
    source = tmp_path / f"source-{tag}"
    entry = source / release.ENTRY_PATH
    entry.parent.mkdir(parents=True)
    entry.write_text(REPORTER)
    (source / "plugin.json").write_text(json.dumps({"version": version}))
    run_git(tmp_path, "init", "-q", "-b", "main", str(source))
    run_git(source, "add", ".")
    run_git(source, "-c", "user.email=a@b", "-c", "user.name=n", "commit", "-qm", "release")
    run_git(source, "tag", tag)
    return source


def pin(repo: Path, version: str) -> None:
    kit = repo / ".github/splice"
    kit.mkdir(parents=True, exist_ok=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": version}))


@pytest.fixture
def environment(tmp_path: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_ACTIONS"))}
    return {**env, release.CACHE: str(tmp_path / "cache")}


def splice(cwd: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ENTRY), *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=120, check=False
    )


@pytest.mark.spec("PIN-RUN-1", "PIN-RUN-3", "INSTALL-TEAM-5")
def test_a_newer_plugin_runs_the_checkouts_pinned_release_fetched_once(
    tmp_path: Path, repo: Path, environment: dict[str, str]
) -> None:
    pin(repo, PINNED)
    environment[release.SOURCE] = str(splice_release(tmp_path, f"v{PINNED}", PINNED))
    ran = splice(repo, environment, "lead", "--issue", "7", "status")
    assert ran.returncode == 0, ran.stderr
    report = json.loads(ran.stdout)
    assert report["argv"] == ["lead", "--issue", "7", "status"] and Path(report["cwd"]) == repo
    assert report["installed"] == VERSION and report["entry"] == str(ENTRY)
    assert (tmp_path / "cache" / PINNED / "plugin.json").is_file()
    # The cached release serves later commands without its source.
    environment[release.SOURCE] = str(tmp_path / "gone")
    assert json.loads(splice(repo, environment, "doctor").stdout)["argv"] == ["doctor"]


@pytest.mark.spec("PIN-CI-1", "PIN-INSTALL-1")
def test_install_and_ci_never_hand_over_and_a_matching_pin_runs_here(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.chdir(repo)
    assert release.pinned_release("status", []) is None
    pin(repo, PINNED)
    assert release.pinned_release("status", []) == PINNED
    assert release.pinned_release("install", ["--apply"]) is None
    assert release.pinned_release("doctor", ["--target", str(repo.parent)]) is None
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert release.pinned_release("ci", ["scope"]) is None
    monkeypatch.delenv("GITHUB_ACTIONS")
    for version in (VERSION, "99.0.0"):
        pin(repo, version)
        assert release.pinned_release("lead", []) is None


@pytest.mark.spec("PIN-RUN-5", "INSTALL-TEAM-3")
@pytest.mark.spec("CLI-CONTEXT-4")
def test_an_older_plugin_is_told_to_update_instead_of_handing_over(repo: Path, environment: dict[str, str]) -> None:
    pin(repo, "99.0.0")
    ran = splice(repo, environment, "status", "--issue", "7", "--role", "lead")
    assert ran.returncode == 2
    refusal = json.loads(ran.stdout)["refusal"]
    assert refusal["code"] == "version-skew" and "update your SPLICE plugin to 99.0.0" in refusal["reason"]


@pytest.mark.spec("PIN-RUN-4")
@pytest.mark.spec("CLI-ENTRY-2")
def test_a_tag_not_holding_its_release_is_refused(
    tmp_path: Path, repo: Path, environment: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(release.CACHE, str(tmp_path / "cache"))
    monkeypatch.setenv(release.SOURCE, str(splice_release(tmp_path, f"v{PINNED}", "0.0.8")))
    with pytest.raises(BlockedError, match=f"does not hold release {PINNED}"):
        release.release_entry(PINNED)
    assert not (tmp_path / "cache" / PINNED).exists()
    pin(repo, PINNED)
    environment[release.SOURCE] = str(tmp_path / "missing")
    ran = splice(repo, environment, "clean")
    assert ran.returncode == 3 and f"Cannot fetch SPLICE {PINNED}" in json.loads(ran.stdout)["error"]


@pytest.mark.spec("PIN-INSTALL-1")
def test_install_in_a_worktree_moves_that_checkouts_pin_to_the_plugin(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from delivery import install

    pin(repo, PINNED)
    worktree = repo.parent / "upgrade"
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-qm", "pinned")
    run_git(repo, "worktree", "add", "-q", "-b", "agents/9", str(worktree))
    assert install.install_main(["--target", str(worktree), "--apply"]) == 0
    capsys.readouterr()
    assert release.checkout_pin(worktree) == VERSION and release.checkout_pin(repo) == PINNED

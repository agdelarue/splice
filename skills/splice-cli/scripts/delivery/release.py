"""Pinned execution: every checkout runs the SPLICE release its configuration pins (`spliceVersion`).

When the installed plugin is newer than a checkout's pin, `splice.py` runs the pinned release instead, from a local
cache fetched once from SPLICE's tag `v<pin>`. So the primary checkout and each Lead worktree run their own pin, and a
Lead can deliver a SPLICE upgrade like any other change: its worktree switches release when its branch moves the pin.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from delivery.common import (
    CONFIG_PATH,
    INSTALLED_VERSION,
    PIN_KEY,
    PLUGIN_ROOT,
    BlockedError,
    installed_version,
    plugin_version,
    version_key,
)

ENTRY_PATH = Path("skills/splice-cli/scripts/splice.py")
ENTRY = PLUGIN_ROOT / ENTRY_PATH
# Set when splice.py hands a command to a pinned release: the person's installed entry point (and INSTALLED_VERSION).
INSTALLED_ENTRY = "SPLICE_INSTALLED_ENTRY"
# Where fetched releases live (default `${XDG_CACHE_HOME:-~/.cache}/splice`), and an optional Git source to fetch from
# instead of the SPLICE repository on GitHub.
CACHE = "SPLICE_CACHE"
SOURCE = "SPLICE_SOURCE"
# `install` always runs as the installed plugin: it is the command that moves the pin to that plugin's version.
UNPINNED_COMMANDS = frozenset({"install"})
RELEASE = re.compile(r"\d+\.\d+\.\d+")


def installed_entry() -> Path:
    """The person's installed splice.py, which this clone's hook runs; this release's own unless handed over."""
    value = os.environ.get(INSTALLED_ENTRY)
    return Path(value) if value else ENTRY


def repository() -> str:
    url = str(json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8")).get("repository", ""))
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?", url)
    if match is None:
        raise BlockedError("plugin.json repository must be a https://github.com/owner/repo URL")
    return match[1]


def checkout_pin(directory: Path) -> str | None:
    """The pin of the checkout containing `directory`, or None outside a pinned SPLICE checkout."""
    result = subprocess.run(
        ["git", "-C", str(directory), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        return None
    try:
        config = json.loads((Path(result.stdout.strip()) / CONFIG_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pin = config.get(PIN_KEY) if isinstance(config, dict) else None
    return pin if isinstance(pin, str) and RELEASE.fullmatch(pin) else None


def target_directory(arguments: list[str]) -> Path:
    """The checkout a command works on: its `--target`, else the current directory."""
    for index, argument in enumerate(arguments):
        if argument == "--target" and index + 1 < len(arguments):
            return Path(arguments[index + 1])
        if argument.startswith("--target="):
            return Path(argument.split("=", 1)[1])
    return Path.cwd()


def pinned_release(command: str, arguments: list[str]) -> str | None:
    """The release a command must run instead of this one, or None to run here.

    Only an installed plugin newer than the checkout's pin hands over: an older one runs here and refuses (its
    instructions predate the pinned code), and CI runs SPLICE at the workflow tag, which must equal the pin.
    """
    if command in UNPINNED_COMMANDS or os.environ.get("GITHUB_ACTIONS") == "true":
        return None
    pin = checkout_pin(target_directory(arguments))
    if pin is None or version_key(pin) >= version_key(plugin_version()):
        return None
    return pin


def cache_root() -> Path:
    if os.environ.get(CACHE):
        return Path(os.environ[CACHE])
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "splice"


def release_version(root: Path) -> str | None:
    try:
        return str(json.loads((root / "plugin.json").read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def release_entry(version: str) -> Path:
    """The splice.py of SPLICE `version`, fetched once from its tag into the cache and checked against its manifest."""
    if not RELEASE.fullmatch(version):
        raise BlockedError(f"SPLICE version {version!r} is not a release version")
    root = cache_root() / version
    if (root / ENTRY_PATH).is_file() and release_version(root) == version:
        return root / ENTRY_PATH
    cache_root().mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f".{version}-", dir=cache_root()))
    try:
        clone = scratch / "release"
        source, tag = os.environ.get(SOURCE), f"v{version}"
        if source:
            command = ["git", "clone", "--quiet", "--depth", "1", "--branch", tag, source, str(clone)]
        else:
            command = [
                "gh",
                "repo",
                "clone",
                repository(),
                str(clone),
                "--",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                tag,
            ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
        if result.returncode:
            detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or [""]
            raise BlockedError(f"Cannot fetch SPLICE {version} (tag {tag}): {detail[0]}")
        if release_version(clone) != version or not (clone / ENTRY_PATH).is_file():
            raise BlockedError(f"SPLICE tag {tag} does not hold release {version}")
        shutil.rmtree(clone / ".git", ignore_errors=True)
        try:
            clone.rename(root)
        except OSError:
            # Another command fetched it first; use that copy when it is the same release.
            if release_version(root) != version:
                raise
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return root / ENTRY_PATH


def hand_over(version: str, command: str, arguments: list[str]) -> None:
    """Replace this process with the pinned release running the same command."""
    entry = release_entry(version)
    environment = {**os.environ, INSTALLED_VERSION: installed_version(), INSTALLED_ENTRY: str(installed_entry())}
    os.execve(sys.executable, [sys.executable, str(entry), command, *arguments], environment)

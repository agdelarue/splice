"""SPLICE-owned files: what a release installs into a repository, compared byte for byte.

A release's `kit/.github/` tree is exactly the SPLICE-owned files of a repository pinning it: every skill
(`.github/skills/splice-*`, with all SPLICE code in splice-cli), the Factory Assistant agent, the always-on instructions
and the contract form. Install writes them, upgrade replaces them (deleting stale ones), and doctor and the CI scope job
refuse any difference, so a hand edit or a pin moved without its files fails.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import tarfile
from pathlib import Path

from delivery.common import owned

GITHUB = ".github"
# Folders whose `splice*` entries SPLICE owns (directories for skills, files for the rest).
OWNED_FOLDERS = (".github/skills", ".github/agents", ".github/instructions", ".github/ISSUE_TEMPLATE")


def _ignored(path: Path) -> bool:
    return "__pycache__" in path.parts or path.suffix == ".pyc"


def _walk(base: Path, folder: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    if folder.is_file():
        return {folder.relative_to(base).as_posix(): folder.read_bytes()}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not _ignored(path.relative_to(base)):
            files[path.relative_to(base).as_posix()] = path.read_bytes()
    return files


def kit_files(kit: Path) -> dict[str, bytes]:
    """A kit's SPLICE-owned files, keyed by their repository path (`.github/...`)."""
    files = _walk(kit, kit / GITHUB) if (kit / GITHUB).is_dir() else {}
    stray = sorted(path for path in files if not owned(path))
    if stray:
        raise ValueError(f"the kit holds files outside SPLICE's owned paths: {', '.join(stray)}")
    return files


def owned_files(root: Path) -> dict[str, bytes]:
    """The SPLICE-owned files a checkout holds, keyed by repository path."""
    files: dict[str, bytes] = {}
    for name in OWNED_FOLDERS:
        folder = root / name
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            relative = entry.relative_to(root).as_posix()
            if owned(relative):
                files.update(_walk(root, entry))
    return files


def differences(root: Path, kit: Path) -> list[str]:
    """How a checkout's SPLICE-owned files differ from a kit's: missing, differing and stale paths."""
    wanted, present = kit_files(kit), owned_files(root)
    problems = [f"missing {path}" for path in sorted(set(wanted) - set(present))]
    problems += [f"differs {path}" for path in sorted(set(wanted) & set(present)) if wanted[path] != present[path]]
    problems += [f"stale {path}" for path in sorted(set(present) - set(wanted))]
    return problems


def workflow_tag_problems(root: Path, repository: str, version: object) -> list[str]:
    """Calls of SPLICE's reusable workflows not at the tag v<pinned version>."""
    pattern = re.compile(rf"(?m)^\s*uses:\s*[\"']?{re.escape(repository)}/\.github/workflows/([\w.-]+)@([\w.-]+)")
    folder = root / GITHUB / "workflows"
    calls = [
        (path.name, reusable, ref)
        for path in (sorted(folder.glob("*.y*ml")) if folder.is_dir() else [])
        for reusable, ref in pattern.findall(path.read_text(encoding="utf-8", errors="replace"))
    ]
    return [
        f"tag {name} calls {reusable}@{ref}, not v{version}" for name, reusable, ref in calls if ref != f"v{version}"
    ]


def core_problems(root: Path, kit: Path, commit: str, config: dict[str, object], repository: str) -> list[str]:
    """How a checkout's SPLICE is not exactly the release its pin names, given that release's kit and commit: its
    SPLICE-owned files, the pinned commit and every SPLICE workflow call tag."""
    from delivery.common import COMMIT_KEY, PIN_KEY

    problems = differences(root, kit)
    if config.get(COMMIT_KEY) != commit:
        problems.insert(0, f"the pin records commit {config.get(COMMIT_KEY) or 'none'}, but the release is {commit}")
    return problems + workflow_tag_problems(root, repository, config.get(PIN_KEY))


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=300, check=False)


def _tree_owned_files(root: Path, ref: str) -> dict[str, bytes]:
    """The SPLICE-owned files a Git tree holds, keyed by repository path."""
    listing = _git(root, "ls-tree", "-r", "--name-only", ref, "--", *OWNED_FOLDERS)
    paths = [line for line in listing.stdout.decode().splitlines() if owned(line) and not _ignored(Path(line))]
    if listing.returncode or not paths:
        return {}
    archive = _git(root, "archive", "--format=tar", ref, "--", *paths)
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as bundle:
        for member in bundle.getmembers():
            handle = bundle.extractfile(member) if member.isfile() else None
            if handle is not None:
                files[member.name] = handle.read()
    return files


def local_problems(root: Path) -> list[str]:
    """`lead proof` and `lead queue`'s early form of the CI gate: how this worktree's SPLICE differs from the release
    its pin names. When the pin equals the default branch's, that branch's SPLICE files (which CI verified) are the
    reference, read with git. When the worktree moves the pin (an upgrade), its pin is taken as text and the target
    release decides: fetched at its tag, verified against `spliceCommit`, kept for doctor, and its own
    `install --check` run on the worktree, never the worktree's installed copy or this release's rules. Raises
    BlockedError when the reference cannot be read."""
    from delivery import release
    from delivery.common import COMMIT_KEY, CONFIG_PATH, PIN_KEY, BlockedError, default_config, moves_pin

    try:
        config = json.loads((root / CONFIG_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BlockedError(f"{CONFIG_PATH} is unreadable: {error}") from error
    if not isinstance(config, dict):
        raise BlockedError(f"{CONFIG_PATH} is not a JSON object")
    pin, commit = config.get(PIN_KEY), config.get(COMMIT_KEY)
    default, branch = default_config(root, config)
    if not moves_pin(config, default if default is not None else {}):
        wanted, present = _tree_owned_files(root, f"origin/{branch}"), owned_files(root)
        problems = [f"missing {path}" for path in sorted(set(wanted) - set(present))]
        problems += [f"differs {path}" for path in sorted(set(wanted) & set(present)) if wanted[path] != present[path]]
        problems += [f"stale {path}" for path in sorted(set(present) - set(wanted))]
        return problems + workflow_tag_problems(root, release.repository(), pin)
    if not isinstance(pin, str) or not isinstance(commit, str):
        return [f"{CONFIG_PATH} pins no SPLICE release (spliceVersion and spliceCommit)"]
    with release.release_checkout(pin, commit) as (source, sha):
        release.keep_release(root, source, sha)
        _passed, lines = release.install_check(source, root, sha)
    return release.failing(lines)

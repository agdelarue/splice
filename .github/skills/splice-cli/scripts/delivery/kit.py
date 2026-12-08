"""SPLICE-owned files: what a release installs into a repository, compared byte for byte.

A release's `kit/.github/` tree is exactly the SPLICE-owned files of a repository pinning it: every skill
(`.github/skills/splice-*`, with all SPLICE code in splice-cli), the Factory Assistant agent, the always-on instructions
and the contract form. Install writes them, upgrade replaces them (deleting stale ones), and doctor and the CI scope job
refuse any difference, so a hand edit or a pin moved without its files fails.
"""

from __future__ import annotations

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

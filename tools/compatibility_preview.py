"""Prepare the 0.39.1 compatibility kit in a new directory for a release PR, never an installation."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PREDECESSOR = "e83e78912e5678b48607ee8af45b29f7b91e52ff"
CLI = Path("kit/.github/skills/splice-cli")
VERSION = "0.39.1"
MANIFESTS = (Path("installer/plugin.json"), Path(".github/plugin/marketplace.json"))


def prepare(root: Path, destination: Path) -> None:
    """Use the released forms, skills, templates and decision completion with the dual checker and queue."""
    destination.mkdir()
    archive = subprocess.check_output(["git", "archive", PREDECESSOR, "kit"], cwd=root)
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(destination, filter="data")
    for path in (CLI / "version.json", *MANIFESTS):
        data = json.loads((root / path).read_text())
        if path.name == "marketplace.json":
            data["metadata"]["version"] = data["plugins"][0]["version"] = VERSION
        else:
            data["version"] = VERSION
        (destination / path).parent.mkdir(parents=True, exist_ok=True)
        (destination / path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    for name in ("interface-changes.json", "templates/.splice/config.json"):
        shutil.copyfile(root / CLI / name, destination / CLI / name)
    guide = CLI.parent / "splice-upgrade/SKILL.md"
    shutil.copyfile(root / guide, destination / guide)
    scripts = CLI / "scripts/delivery"
    for name in (
        "adoption",
        "common",
        "contract",
        "exploration",
        "github",
        "install",
        "interfaces",
        "kit",
        "lifecycle",
        "plan",
        "queue_step",
        "specs",
    ):
        path = scripts / f"{name}.py"
        text = (root / path).read_text()
        if name == "lifecycle":
            old = (destination / path).read_text()
            start, end = "def complete(", "def _profile_validation("
            text = (
                text[: text.index(start)]
                + old[old.index("def _decision_record(") : old.index(end)]
                + text[text.index(end) :]
            )
        (destination / path).write_text(text)


def release_files(root: Path) -> dict[Path, bytes]:
    return {
        path.relative_to(root): path.read_bytes()
        for path in [*(root / "kit").rglob("*"), *(root / name for name in MANIFESTS)]
        if path.is_file() and "__pycache__" not in path.parts
    }


def check_pair(root: Path) -> None:
    """Check both products on a compatibility PR. The generated product must reproduce byte for byte."""
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder)
        full = temp / "full"
        subprocess.run(
            ["git", "clone", "-q", "--no-checkout", "--local", "--no-hardlinks", str(root), str(full)], check=True
        )
        subprocess.run(["git", "checkout", "-q", "HEAD", "--", ".", ":!kit"], cwd=full, check=True)
        # The compatibility PR carries the exact source revision it paired with. Only the two release
        # profiles differ: the tests, tools and project under test are those of this PR.
        revision = (root / "tools/compatibility-source").read_text().strip()
        subprocess.run(["git", "merge-base", "--is-ancestor", revision, "HEAD"], cwd=full, check=True)
        subprocess.run(["git", "checkout", revision, "--", "kit", *map(str, MANIFESTS)], cwd=full, check=True)
        generated = temp / "generated"
        prepare(full, generated)
        if release_files(root) != release_files(generated):
            raise ValueError("Compatibility kit differs from the tested pair; regenerate it from its source")
        # Exercise the actual compatibility tree with the released decision and ordinary delivery oracles.
        legacy = temp / "legacy"
        legacy.mkdir()
        archive = subprocess.check_output(["git", "archive", PREDECESSOR, "tests"], cwd=root)
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(legacy, filter="data")
        (legacy / "kit").symlink_to(root / "kit")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "tests/delivery/test_spec_lead_delivery.py",
                "tests/delivery/test_spec_upgrade_window.py",
                "tests/delivery/test_queue_step.py",
            ],
            cwd=legacy,
            check=True,
        )
        subprocess.run([sys.executable, "-m", "pytest"], cwd=full, check=True)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    if sys.argv[1] == "--check-pair":
        check_pair(root)
    else:
        destination = Path(sys.argv[1])
        prepare(root, destination)
        (destination / "tools").mkdir()
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True)
        (destination / "tools/compatibility-source").write_text(revision)

#!/usr/bin/env python3
"""Install SPLICE into this repository: fetch a SPLICE release, verify its commit, run that release's install.

Usage: splice_init.py [--version X.Y.Z] [--target DIR] [--apply] [--no-pr] [--test-command CMD]
                      [--execution-profiles low=MODEL,medium=MODEL,high=MODEL]

Without --apply it previews what the release would write. With --apply it writes only what the factory needs (SPLICE's
own files and .splice/config.json pinning the release) on a new branch and opens the setup PR, merged through the
repository's existing checks; --no-pr writes into the checkout instead (an upgrade Lead migrating an earlier layout).
A repository that already has .splice/ is left alone: SPLICE is installed, and the SPLICE Factory Assistant runs it.
The installer's own version never matters to a repository after this.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
ENTRY = Path("kit/.github/skills/splice-cli/scripts/splice.py")
MANIFEST = Path("kit/.github/skills/splice-cli/version.json")
SETUP_BRANCH = "splice/setup"
# An optional Git source to fetch releases from instead of SPLICE's repository on GitHub (tests, mirrors).
SOURCE = "SPLICE_SOURCE"


class InitError(RuntimeError):
    pass


def run(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    result = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, timeout=300, check=False)
    if check and result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or [""]
        raise InitError(f"{args[0]} {args[1]} failed: {detail[0]}")
    return result.stdout.strip()


def platform_problem() -> str | None:
    system, release = platform.system(), platform.release()
    if system == "Darwin" or (system == "Linux" and not release.endswith("-Microsoft")):
        return None
    return f"SPLICE runs on Linux, macOS and WSL2, not {system} {release}: use WSL2 on Windows"


def repository() -> str:
    url = str(json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8")).get("repository", ""))
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?", url)
    if match is None:
        raise InitError("the installer's plugin.json repository must be a https://github.com/owner/repo URL")
    return match[1]


def source_url(repo: str) -> str:
    if os.environ.get(SOURCE):
        return os.environ[SOURCE]
    token = run("gh", "auth", "token", check=False)
    return f"https://x-access-token:{token}@github.com/{repo}.git" if token else f"https://github.com/{repo}.git"


def latest(repo: str, url: str) -> str:
    """The newest release version: GitHub's latest release, else (a Git source) the highest vX.Y.Z tag."""
    if not os.environ.get(SOURCE):
        tag = run("gh", "release", "view", "--repo", repo, "--json", "tagName", "--jq", ".tagName", check=False)
        if re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            return tag[1:]
    tags = re.findall(r"refs/tags/v(\d+\.\d+\.\d+)$", run("git", "ls-remote", "--tags", url), flags=re.M)
    if not tags:
        raise InitError("SPLICE has no release yet")
    return max(tags, key=lambda version: tuple(int(part) for part in version.split(".")))


def tag_commit(url: str, version: str) -> str:
    lines = run("git", "ls-remote", url, f"refs/tags/v{version}", f"refs/tags/v{version}^{{}}").splitlines()
    refs = {ref: sha for sha, ref in (line.split("\t", 1) for line in lines if "\t" in line)}
    sha = refs.get(f"refs/tags/v{version}^{{}}") or refs.get(f"refs/tags/v{version}")
    if not sha:
        raise InitError(f"SPLICE has no release v{version}")
    return sha


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice_init.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", help="The SPLICE release to install (default: the latest)")
    parser.add_argument("--target", type=Path, default=Path.cwd())
    parser.add_argument("--apply", action="store_true", help="Write the files and open the setup PR")
    parser.add_argument("--no-pr", action="store_true", help="With --apply: write into this checkout, no branch or PR")
    parser.add_argument("--test-command")
    parser.add_argument("--execution-profiles")
    args = parser.parse_args(argv)
    try:
        problem = platform_problem()
        if problem:
            raise InitError(problem)
        root = Path(run("git", "-C", str(args.target), "rev-parse", "--show-toplevel"))
        if (root / ".splice").exists():
            print(
                json.dumps(
                    {
                        "installed": True,
                        "detail": "SPLICE is installed in this repository: use the SPLICE Factory Assistant agent "
                        "(an upgrade or any other change is a contract it files)",
                    }
                )
            )
            return 0
        repo = repository()
        url = source_url(repo)
        version = (args.version or latest(repo, url)).removeprefix("v")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise InitError(f"{version!r} is not a SPLICE release version")
        sha = tag_commit(url, version)
        pr = args.apply and not args.no_pr
        if pr:
            if run("git", "-C", str(root), "status", "--porcelain"):
                raise InitError("the checkout has uncommitted changes: commit or stash them, then rerun")
            run("git", "-C", str(root), "switch", "-c", SETUP_BRANCH)
        scratch = Path(tempfile.mkdtemp(prefix=f"splice-{version}-"))
        try:
            clone = scratch / "release"
            run("git", "clone", "--quiet", "--depth", "1", "--branch", f"v{version}", url, str(clone))
            head = run("git", "-C", str(clone), "rev-parse", "HEAD")
            declared = json.loads((clone / MANIFEST).read_text(encoding="utf-8")).get("version")
            if head != sha or declared != version:
                raise InitError(f"SPLICE's tag v{version} does not hold release {version} at {sha}")
            command = [sys.executable, str(clone / ENTRY), "install", "--target", str(root), "--commit", sha]
            command += ["--apply"] if args.apply else []
            if args.test_command:
                command += ["--test-command", args.test_command]
            if args.execution_profiles:
                command += ["--execution-profiles", args.execution_profiles]
            environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run(command, env=environment, timeout=600, check=False)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        if result.returncode or not pr:
            return result.returncode
        run("git", "-C", str(root), "add", "-A")
        run("git", "-C", str(root), "commit", "--quiet", "-m", f"Install SPLICE {version}")
        run("git", "-C", str(root), "push", "--quiet", "-u", "origin", SETUP_BRANCH)
        body = (
            f"Installs SPLICE {version} (commit {sha}): SPLICE's skills and code under `.github/skills/splice-*`, the "
            "SPLICE Factory Assistant agent, `.github/instructions/splice.instructions.md`, the contract form and "
            "`.splice/config.json` pinning the release.\n\nAfter this merges, open a chat with the SPLICE Factory "
            "Assistant agent: it runs doctor and files the Finalize SPLICE setup contract (workflows, test plan, "
            "GitHub settings), delivered by a Lead like every later change.\n"
        )
        link = run(
            "gh",
            "pr",
            "create",
            "--head",
            SETUP_BRANCH,
            "--title",
            f"Install SPLICE {version}",
            "--body",
            body,
            cwd=root,
        )
        print(json.dumps({"pr": link, "spliceVersion": version, "spliceCommit": sha}))
        return 0
    except (InitError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())

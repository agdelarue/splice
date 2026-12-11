#!/usr/bin/env python3
"""Install SPLICE into this repository: fetch a SPLICE release, verify its commit, run that release's install.

Usage: splice_init.py [--version X.Y.Z] [--target DIR] [--apply] [--no-pr] [--test-command=CMD]
                      [--execution-profiles routine=MODEL,standard=MODEL,critical=MODEL]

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


# The first release installable this way: earlier releases were a user-level plugin with no kit.
FIRST_RELEASE = (0, 28, 0)


def default_branch(root: Path) -> str:
    """The repository's default branch: origin/HEAD, else the remote's HEAD, else GitHub's; never a guess."""
    head = run("git", "-C", str(root), "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
    if head.startswith("origin/"):
        return head.removeprefix("origin/")
    remote = run("git", "-C", str(root), "ls-remote", "--symref", "origin", "HEAD", check=False)
    match = re.search(r"(?m)^ref: refs/heads/(\S+)\s+HEAD$", remote)
    if match:
        return match[1]
    name = run(
        "gh", "repo", "view", "--json", "defaultBranchRef", "--jq", ".defaultBranchRef.name", cwd=root, check=False
    )
    if name:
        return name
    raise InitError("cannot read the repository's default branch: rerun with --default-branch NAME")


def github_steps(
    entry: Path,
    root: Path,
    *,
    apply: bool,
    project_number: int | None,
    configuration: dict[str, object] | None = None,
) -> int:
    """The release's own GitHub setup steps the factory needs before any issue can be read: the agent labels and the
    delivery Project, newly created or reused unchanged for a numbered reinstall (previews unless `apply`)."""
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    steps = [
        [
            "project",
            *(["--number", str(project_number)] if project_number else []),
        ],
        ["labels"],
    ]
    for step in steps:
        command = [sys.executable, str(entry), "github-setup", *step, "--target", str(root)]
        if not apply and configuration is not None:
            command += ["--proposed-config", json.dumps(configuration)]
        result = subprocess.run([*command, *(["--apply"] if apply else [])], env=environment, timeout=600, check=False)
        if result.returncode:
            return result.returncode
    return 0


def restore(root: Path, original: str) -> None:
    """Undo a failed --apply: the checkout was clean, so drop what was written and return to the original branch."""
    run("git", "-C", str(root), "reset", "--quiet", "--hard", check=False)
    run("git", "-C", str(root), "clean", "--quiet", "-fd", check=False)
    run("git", "-C", str(root), "switch", "--quiet", original or "-", check=False)
    run("git", "-C", str(root), "branch", "--quiet", "-D", SETUP_BRANCH, check=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice_init.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", help="The SPLICE release to install (default: the latest)")
    parser.add_argument("--target", type=Path, default=Path.cwd())
    parser.add_argument("--apply", action="store_true", help="Write the files and open the setup PR")
    parser.add_argument("--no-pr", action="store_true", help="With --apply: write into this checkout, no branch or PR")
    parser.add_argument("--test-command")
    parser.add_argument("--execution-profiles")
    parser.add_argument("--default-branch", help="The repository's default branch (default: read from origin)")
    parser.add_argument(
        "--project-number",
        type=int,
        help="Reinstall onto an unchanged Project with SPLICE's six lanes and required fields",
    )
    parser.add_argument("--status-prefix", help="Approved delivery.statusPrefix")
    parser.add_argument("--issue-binding-key", help="Approved branch-binding Git configuration key")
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
        if tuple(int(part) for part in version.split(".")) < FIRST_RELEASE:
            raise InitError(f"SPLICE versions before 0.28.0 can't be installed with /splice-init, not {version}")
        sha = tag_commit(url, version)
        branch = args.default_branch or default_branch(root)
        pr = args.apply and not args.no_pr
        original = run("git", "-C", str(root), "branch", "--show-current")
        if pr:
            if run("git", "-C", str(root), "status", "--porcelain"):
                raise InitError("the checkout has uncommitted changes: commit or stash them, then rerun")
        branched = False
        scratch = Path(tempfile.mkdtemp(prefix=f"splice-{version}-"))
        result = subprocess.CompletedProcess([], 1)
        try:
            clone = scratch / "release"
            run("git", "clone", "--quiet", "--depth", "1", "--branch", f"v{version}", url, str(clone))
            head = run("git", "-C", str(clone), "rev-parse", "HEAD")
            if not (clone / MANIFEST).is_file() or not (clone / ENTRY).is_file():
                raise InitError(f"SPLICE {version} predates /splice-init: install 0.28.0 or later")
            declared = json.loads((clone / MANIFEST).read_text(encoding="utf-8")).get("version")
            if head != sha or declared != version:
                raise InitError(f"SPLICE's tag v{version} does not hold release {version} at {sha}")
            command = [sys.executable, str(clone / ENTRY), "install", "--target", str(root), "--commit", sha]
            command += ["--default-branch", branch, *(["--apply"] if args.apply else [])]
            if args.test_command:
                command += [f"--test-command={args.test_command}"]
            if args.execution_profiles:
                command += ["--execution-profiles", args.execution_profiles]
            for option, value in (
                ("--status-prefix", args.status_prefix),
                ("--issue-binding-key", args.issue_binding_key),
            ):
                if value is not None:
                    command += [f"{option}={value}"]
            environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
            if pr and args.project_number is not None:
                preview = subprocess.run(
                    [arg for arg in command if arg != "--apply"],
                    env=environment,
                    timeout=600,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                if preview.returncode:
                    print(preview.stdout, end="")
                    print(preview.stderr, end="", file=sys.stderr)
                    return preview.returncode
                configuration = next(
                    (
                        json.loads(line)["configuration"]
                        for line in preview.stdout.splitlines()
                        if "configuration" in json.loads(line)
                    ),
                    None,
                )
                if configuration is None:
                    raise InitError("the fetched release supplied no proposed installation configuration")
                code = github_steps(
                    clone / ENTRY, root, apply=False, project_number=args.project_number, configuration=configuration
                )
                if code:
                    return code
            if pr:
                run("git", "-C", str(root), "switch", "-c", SETUP_BRANCH)
                branched = True
            result = subprocess.run(command, env=environment, timeout=600, check=False, capture_output=True, text=True)
            print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)
            if result.returncode == 0 and not args.no_pr:
                lines = [json.loads(line) for line in result.stdout.splitlines()]
                configuration = next((line["configuration"] for line in lines if "configuration" in line), None)
                if not args.apply and configuration is None:
                    raise InitError("the fetched release supplied no proposed installation configuration")
                code = github_steps(
                    clone / ENTRY,
                    root,
                    apply=args.apply,
                    project_number=args.project_number,
                    configuration=configuration,
                )
                result = subprocess.CompletedProcess(command, code)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
            if branched and result.returncode:
                restore(root, original)
        if result.returncode or not pr:
            return result.returncode
        try:
            run("git", "-C", str(root), "add", "-A")
            run("git", "-C", str(root), "commit", "--quiet", "-m", f"Install SPLICE {version}")
            run("git", "-C", str(root), "push", "--quiet", "-u", "origin", SETUP_BRANCH)
            body = (
                f"Installs SPLICE {version} (commit {sha}): SPLICE's skills, code and seed templates under "
                "`.github/skills/splice-*`, its reusable workflows `.github/workflows/splice-*.yml`, the SPLICE "
                "Factory Assistant agent, `.github/instructions/splice.instructions.md`, the contract form "
                "and `.splice/config.json` pinning the release and recording the delivery Project (labels and Project "
                "are set up on GitHub).\n\nAfter this merges, open a chat with the SPLICE Factory Assistant agent: "
                "it runs doctor and files the Finalize SPLICE setup contract (workflows, test plan, "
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
        except InitError:
            run("git", "-C", str(root), "switch", "--quiet", original or "-", check=False)
            raise
        print(json.dumps({"pr": link, "spliceVersion": version, "spliceCommit": sha}))
        return 0
    except (InitError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())

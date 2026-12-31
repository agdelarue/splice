#!/usr/bin/env python3
"""Install SPLICE into this repository in one visible, resumable procedure: check, install, merge and gate.

Usage: splice_init.py [--version X.Y.Z] [--target DIR] [--project-number N] [--test-command=CMD]
                      [--status-prefix=VALUE] [--issue-binding-key=VALUE]
                      [--execution-profiles VALUE | --no-profiles | --cancel-selection]
                      [--confirm-profiles DIGEST] [--cli-update]
                      [--continue] [--approve | --decline]

It prints the numbered summary, then a bold banner per sub-step (1.1 to 4.4) and each result as it happens:
`✓` done, `↷` skipped, `…` waiting, `✗` failed (with its fix and the rerun that resumes there) and `?` a question
with its recommended answer. Exit 0: installed (or already installed); 1: stopped on a failure or a declined
approval; 2: a question waits for the person's answer; 3: the installer agent wires existing CI (step 2.2). The run's
progress is kept in the Git directory (`splice-init.json`, never committed), so rerunning resumes where it stopped
without rolling back completed work. `--continue` resumes in the same chat without the summary.

`--apply --no-pr` only migrates an earlier SPLICE layout in place (an upgrade Lead's worktree).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
PLUGIN_FILES = ("plugin.json", "skills/splice-init/SKILL.md", "skills/splice-init/scripts/splice_init.py")
# A host update can replace files underneath this process. Never re-identify it from the new manifest.
ACTIVE = {name: (PLUGIN_ROOT / name).read_bytes() for name in PLUGIN_FILES}
ENTRY = Path("kit/.github/skills/splice-cli/scripts/splice.py")
MANIFEST = Path("kit/.github/skills/splice-cli/version.json")
INSTALLED = Path(".github/skills/splice-cli/scripts/splice.py")
CONFIG = Path(".splice/config.json")
LEGACY_CONFIG = Path(".github/splice/config.json")
SETUP_BRANCH = "splice/setup"
STATE_FILE = "splice-init.json"
PROPOSAL_FILE = "splice-init-proposal.json"
# An optional Git source to fetch releases from instead of SPLICE's repository on GitHub (tests, mirrors).
SOURCE = "SPLICE_SOURCE"
# The first release installable this way: earlier releases were a user-level plugin with no kit.
FIRST_RELEASE = (0, 28, 0)
# Seconds between reads of the setup PR's checks and review: about 240 reads an hour, well inside GitHub's 5,000
# authenticated REST requests an hour, while a passing check shows within a quarter minute.
POLL_SECONDS = 15
sleep = time.sleep

STEPS = (
    ("1.1", "Earlier install"),
    ("1.2", "Tools"),
    ("1.3", "Repository"),
    ("1.4", "Release"),
    ("2.1", "SPLICE files"),
    ("2.2", "Project files"),
    ("2.3", "Labels"),
    ("2.4", "Project"),
    ("2.5", "Security"),
    ("2.6", "Your approval"),
    ("2.7", "Setup PR"),
    ("3.1", "Checks"),
    ("3.2", "Review"),
    ("3.3", "Merge"),
    ("3.4", "Pull"),
    ("4.1", "Ruleset"),
    ("4.2", "Doctor"),
    ("4.3", "Project setting"),
    ("4.4", "Open the Assistant"),
)
NAMES = dict(STEPS)
ORDER = [step for step, _ in STEPS]
PHASES = (
    ("1 Check", (("1.1", "1.2", "1.3", "1.4"),)),
    ("2 Install", (("2.1", "2.2", "2.3", "2.4"), ("2.5", "2.6", "2.7"))),
    ("3 Merge", (("3.1", "3.2", "3.3", "3.4"),)),
    ("4 Gate", (("4.1", "4.2", "4.3", "4.4"),)),
)
DONE, SKIPPED, WAITING, FAILED, QUESTION = "✓", "↷", "…", "✗", "?"
# Doctor's checks of existing CI wired under SPLICE's scope and gate, verified at 2.2 before the setup PR.
WIRING_CHECKS = (
    "pr-workflow",
    "test-plan",
    "workflow-runners",
    "gate-needs",
    "scope-control",
    "candidate-checkout",
    "plan-references",
)
DEPENDENCY_BOTS = (
    ".github/dependabot.yml",
    ".github/dependabot.yaml",
    "renovate.json",
    "renovate.json5",
    ".github/renovate.json5",
    ".renovaterc",
    ".renovaterc.json",
)
TEST_RUN = re.compile(
    r"(?m)^\s*(?:-\s*)?run:\s*[|>]?-?\s*((?:[\w./-]+\s+)*?(?:pytest|npm test|pnpm test|yarn test|go test|cargo test|"
    r"make test|rspec|jest|vitest|tox|nox|mvn test|gradle test|dotnet test|phpunit|ctest)\b.*)$"
)


class InitError(RuntimeError):
    pass


class Stop(Exception):
    """The run stops here with this exit code, its result already shown."""

    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


# Command output quoted in diagnostics: shown only through the release's publication check, so withheld until the
# release is fetched (PRIV-OUT-3).
QUOTED: set[str] = set()
WITHHELD = "(details withheld until SPLICE's release is fetched)"


def unquoted(text: str) -> str:
    """A diagnostic without the command output it quotes."""
    for quoted in sorted(QUOTED, key=len, reverse=True):
        text = text.replace(quoted, WITHHELD)
    return text


def run(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    try:
        result = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, timeout=600, check=False)
    except FileNotFoundError as error:
        raise InitError(f"{args[0]} is not installed") from error
    if check and result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:] or [""]
        if detail[0]:
            QUOTED.add(detail[0])
        raise InitError(f"{args[0]} {subcommand(args)} failed: {detail[0]}")
    return result.stdout.strip()


def subcommand(args: tuple[str, ...]) -> str:
    """The command's first word after its leading `-c`/`-C` options and their values (a path or helper)."""
    index = 1
    while index < len(args) and args[index] in {"-c", "-C"}:
        index += 2
    return args[index] if index < len(args) else ""


def platform_problem() -> str | None:
    system, release = platform.system(), platform.release()
    if system == "Darwin" or (system == "Linux" and not release.endswith("-Microsoft")):
        return None
    return f"SPLICE runs on Linux, macOS and WSL2, not {system} {release}: use WSL2 on Windows"


def platform_name() -> str:
    if platform.system() == "Darwin":
        return "macOS"
    return "WSL2" if "microsoft" in platform.release().lower() else "Linux"


def repository() -> str:
    url = str(json.loads(ACTIVE["plugin.json"]).get("repository", ""))
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?", url)
    if match is None:
        raise InitError("the installer's plugin.json repository must be a https://github.com/owner/repo URL")
    return match[1]


def source_url(repo: str) -> str:
    """SPLICE's repository as a plain URL: Git authenticates through gh's credential helper (`fetch_auth`), never
    through a credential in the URL, so none is stored, shown or passed on a command line."""
    if os.environ.get(SOURCE):
        return os.environ[SOURCE]
    return f"https://github.com/{repo}.git"


def fetch_auth(url: str) -> tuple[str, ...]:
    if not url.startswith("https://github.com/"):
        return ()
    scope = "credential.https://github.com"
    return ("-c", f"{scope}.helper=", "-c", f"{scope}.helper=!gh auth git-credential")


def latest(repo: str, url: str) -> str:
    """The newest release version: GitHub's latest release, else (a Git source) the highest vX.Y.Z tag."""
    if not os.environ.get(SOURCE):
        tag = published_tag(repo)
        if re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            return tag[1:]
        raise InitError("cannot identify the latest stable SPLICE release")
    tags = re.findall(
        r"refs/tags/v(\d+\.\d+\.\d+)$", run("git", *fetch_auth(url), "ls-remote", "--tags", url), flags=re.M
    )
    if not tags:
        raise InitError("SPLICE has no release yet")
    return max(tags, key=lambda version: tuple(int(part) for part in version.split(".")))


def published_tag(repo: str) -> str:
    return run("gh", "release", "view", "--repo", repo, "--json", "tagName", "--jq", ".tagName")


def published_installer(repo: str) -> tuple[str, dict[str, bytes]]:
    """Only a published stable release, never the marketplace's source HEAD or a target mirror."""
    tag = published_tag(repo)
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise InitError("no published stable installer")
    url = f"https://github.com/{repo}.git"
    sha = tag_commit(url, tag[1:])
    with tempfile.TemporaryDirectory() as temporary:
        run("git", *fetch_auth(url), "clone", "--quiet", "--depth", "1", "--branch", tag, url, temporary)
        if run("git", "-C", temporary, "rev-parse", "HEAD") != sha:
            raise InitError("installer tag moved")
        files = {name: (Path(temporary) / "installer" / name).read_bytes() for name in PLUGIN_FILES}
    manifest = json.loads(files["plugin.json"])
    if manifest["name"] != "splice" or manifest["version"] != tag[1:]:
        raise InitError("invalid published installer")
    return tag[1:], files


def tag_commit(url: str, version: str) -> str:
    lines = run(
        "git", *fetch_auth(url), "ls-remote", url, f"refs/tags/v{version}", f"refs/tags/v{version}^{{}}"
    ).splitlines()
    refs = {ref: sha for sha, ref in (line.split("\t", 1) for line in lines if "\t" in line)}
    sha = refs.get(f"refs/tags/v{version}^{{}}") or refs.get(f"refs/tags/v{version}")
    if not sha:
        raise InitError(f"SPLICE has no release v{version}")
    return sha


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
    raise InitError("cannot read the repository's default branch from origin or GitHub")


def json_lines(text: str) -> list[dict[str, Any]]:
    lines = []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            lines.append(value)
    return lines


def owned(path: str) -> bool:
    return (
        path.startswith(".github/skills/splice-")
        or path.startswith(".github/extensions/splice-exploration/")
        or re.fullmatch(r"\.github/workflows/splice-[\w-]+\.yml", path) is not None
        or path
        in {
            ".github/agents/splice-factory-assistant.agent.md",
            ".github/instructions/splice.instructions.md",
            ".github/ISSUE_TEMPLATE/splice-contract.yml",
        }
    )


def recommend_test_command(root: Path, found: list[str]) -> tuple[str | None, str]:
    """A recommended test command and why: the one existing CI runs, else the runner the test files suggest."""
    folder = root / ".github/workflows"
    for path in sorted(folder.glob("*.y*ml")) if folder.is_dir() else []:
        if path.name.startswith("splice-"):
            continue
        match = TEST_RUN.search(path.read_text(encoding="utf-8", errors="replace"))
        if match:
            return match[1].strip(), f"your CI runs it in .github/workflows/{path.name}"
    suffixes = {Path(name).suffix for name in found} | {
        item.suffix for name in found if (root / name).is_dir() for item in (root / name).rglob("*") if item.is_file()
    }
    if ".py" in suffixes:
        return "python3 -m pytest", "your tests are Python files"
    if suffixes & {".js", ".jsx", ".ts", ".tsx", ".mjs"}:
        return "npx jest", "your tests are JavaScript or TypeScript files"
    if ".rb" in suffixes:
        return "bundle exec rspec", "your tests are Ruby files"
    if ".bats" in suffixes:
        return "bats tests", "your tests are Bats files"
    return None, "no runner could be recognized from the test files"


@dataclass
class Init:
    """One /splice-init run: the checkout, the arguments and the saved progress."""

    root: Path
    args: argparse.Namespace
    state: dict[str, Any]
    clone: Path | None = None
    scratch: list[Path] = field(default_factory=list)
    started: bool = False
    waiting: str = ""

    # Display.

    def emit(self, text: str) -> None:
        if self.waiting:
            # A waiting line is replaced in place on a terminal; elsewhere it stays as its own line.
            print("\r\033[K" if sys.stdout.isatty() else "", end="")
            self.waiting = ""
        print(text, flush=True)

    def summary(self) -> None:
        done = set(self.state.get("done", []))
        rows = ["```text", "=== SPLICE INSTALL · 4 phases · steps 1.1 → 4.4 ==="]
        for phase, groups in PHASES:
            for index, group in enumerate(groups):
                label = phase if index == 0 else ""
                steps = " · ".join(f"{'✓ ' if step in done else ''}{step} {NAMES[step]}" for step in group)
                rows.append(f"{label:<11}{steps}")
        rows.append("```")
        self.emit("\n".join(rows))
        self.started = True

    def banner(self, step: str) -> None:
        if self.started:
            self.emit("")
        self.emit(f"**=== SPLICE INSTALL · STEP {step} / 4.4 · {NAMES[step]} ===**\\")
        self.started = True

    def result(self, mark: str, step: str, detail: str) -> None:
        self.emit(f"{mark} {step} {NAMES[step]}: {self.screened(detail)}")

    def wait(self, step: str, detail: str) -> None:
        """A waiting line, shown again only when what it waits on changes."""
        line = f"{WAITING} {step} {NAMES[step]}: {self.screened(detail)}"
        if line == self.waiting:
            return
        if sys.stdout.isatty():
            print(("\r\033[K" if self.waiting else "") + line, end="", flush=True)
        else:
            print(line, flush=True)
        self.waiting = line

    def fail(self, step: str, problem: str, fix: str) -> Stop:
        self.result(FAILED, step, f"{self.screened(problem)}. Fix: {fix}, then rerun /splice-init to resume at {step}.")
        return Stop(1)

    # Progress.

    def save(self) -> None:
        path = state_path(self.root)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.state, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)

    @property
    def options(self) -> dict[str, Any]:
        return self.state.setdefault("options", {})

    # Commands.

    def git(self, *args: str, check: bool = True) -> str:
        return run("git", "-C", str(self.root), *args, check=check)

    def splice(self, *args: str, entry: Path | None = None) -> tuple[int, str]:
        """The release's splice.py (installed in the checkout unless `entry` names the fetched one): (code, stdout)."""
        command = [sys.executable, str(entry or self.root / INSTALLED), *args]
        result = subprocess.run(
            command,
            cwd=self.root,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            timeout=900,
            check=False,
        )
        return result.returncode, result.stdout

    def commit(self, message: str, paths: list[str]) -> None:
        """Commit exactly the paths this step wrote; anything else in the checkout stays as it is, uncommitted."""
        paths = [path for path in paths if (self.root / path).exists() or self.git("ls-files", "--", path)]
        if not paths:
            return
        self.git("add", "-A", "--", *paths)
        if self.git("diff", "--cached", "--name-only", "--", *paths):
            self.git("commit", "--quiet", "-m", message, "--", *paths)

    def rollback(self, paths: list[str]) -> None:
        """Undo a failed write of exactly these paths: tracked ones return to the last commit, new ones go."""
        if not paths:
            return
        tracked = [path for path in paths if self.git("ls-files", "--", path)]
        if tracked:
            self.git("restore", "--quiet", "--source=HEAD", "--staged", "--worktree", "--", *tracked, check=False)
        self.git("clean", "--quiet", "-fd", "--", *paths, check=False)

    def publication(self) -> Any:
        """The release's shared publication check: the installed checkout's, else the fetched release's; None before
        either exists."""
        for base in (self.root, self.clone):
            if base is None:
                continue
            scripts = base / (INSTALLED if base == self.root else ENTRY).parent
            module = scripts / "delivery/publication.py"
            if module.is_file():
                return load_publication(module)
        return None

    def screened(self, text: str) -> str:
        """A shown detail with any value the publication check refuses replaced by its categories."""
        check = self.publication()
        return str(check.screened(text, check.local_facts(str(self.root)))) if check is not None else unquoted(text)

    def require_clean(self, step: str) -> None:
        """A writing step starts from a clean checkout, so it commits only its own files and undoing a failed write
        never touches the person's changes."""
        dirty = self.git("status", "--porcelain").splitlines()
        if dirty:
            raise self.fail(
                step,
                f"the checkout has {len(dirty)} uncommitted change{'s' if len(dirty) > 1 else ''} outside the "
                "installation",
                "commit or stash them elsewhere so only the installation is committed (they stay yours)",
            )

    def tree(self) -> str:
        """The setup branch's committed content, which approval at 2.6 binds."""
        return self.git("rev-parse", "HEAD^{tree}")

    def on_setup_branch(self) -> None:
        """Switch to the setup branch, creating it from the remote default branch, never from the local checkout, so
        the setup PR holds only the installation."""
        if self.git("branch", "--show-current") == SETUP_BRANCH:
            return
        if self.git("branch", "--list", SETUP_BRANCH):
            self.git("switch", "--quiet", SETUP_BRANCH)
            return
        branch = self.state["defaultBranch"]
        self.git("fetch", "--quiet", "origin", branch)
        self.git("switch", "--quiet", "--no-track", "-c", SETUP_BRANCH, f"origin/{branch}")

    def config(self) -> dict[str, Any]:
        return dict(json.loads((self.root / CONFIG).read_text(encoding="utf-8")))

    def gh_json(self, *args: str) -> Any:
        return json.loads(run("gh", *args, cwd=self.root) or "null")


def state_path(root: Path) -> Path:
    common = run("git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / STATE_FILE


def load_state(root: Path) -> dict[str, Any] | None:
    path = state_path(root)
    if not path.is_file():
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    done = state.get("done") if isinstance(state, dict) else None
    if not done or not isinstance(done, list) or done != ORDER[: len(done)] or "4.4" in done:
        raise InitError("invalid installation progress")
    if not isinstance(state.get("options", {}), dict):
        raise InitError("invalid installation options")
    return state


# Phase 1: Check.


def freshness(init: Init) -> None:
    requested = init.args.version or ""
    retry = "/splice-init" + (f" {requested}" if re.fullmatch(r"v?\d+\.\d+\.\d+", requested) else "")
    try:
        active = json.loads(ACTIVE["plugin.json"])["version"]
        if not isinstance(active, str) or not re.fullmatch(r"\d+\.\d+\.\d+", active):
            raise InitError("invalid active version")
        required, files = published_installer(repository())
    except (InitError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        init.result(
            FAILED,
            "1.1",
            "cannot verify splice; restore GitHub release access or reinstall from the trusted marketplace, "
            f"then repeat {retry}",
        )
        raise Stop(1) from error
    if active == required and files == ACTIVE:
        init.result(DONE, "1.1", f"verified active splice installer {active} against its published release")
        return
    problem = f"splice active {active}, published {required}"
    if tuple(map(int, active.split("."))) >= tuple(map(int, required.split("."))):
        fix = "unexpected build; reinstall splice from the trusted marketplace"
    elif all(
        (PLUGIN_ROOT / name).is_file() and (PLUGIN_ROOT / name).read_bytes() == data for name, data in files.items()
    ):
        fix = "published version installed but not active; restart the host or start a fresh session"
    elif init.args.cli_update:
        try:
            run("copilot", "plugin", "update", "splice")
        except (InitError, OSError, subprocess.SubprocessError):
            fix = "host update failed; check permissions or ask your administrator to update splice"
        else:
            fix = "update returned successfully but activation is unverified; restart Copilot or start a fresh session"
    else:
        fix = "update splice through your host or ask your administrator, then restart the host"
    init.result(FAILED, "1.1", f"{problem}. Fix: {fix}, then repeat {retry}")
    raise Stop(1)


def installed(init: Init, path: Path) -> None:
    config = json.loads(path.read_text(encoding="utf-8"))
    version = config.get("spliceVersion")
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+(?:-preview\.\d+)?", version):
        raise InitError("missing installation pin")
    commit = config.get("spliceCommit")
    if commit is not None and not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise InitError("invalid installation commit")
    init.result(
        DONE,
        "1.1",
        f"SPLICE {version} at {commit or 'legacy pin'} is already installed; nothing changes. "
        "Open the SPLICE Factory Assistant.",
    )
    for name, purpose in (
        ("config", "shared Lead defaults"),
        ("preferences", "personal preferences"),
        ("upgrade", "repository upgrades"),
    ):
        command = f"splice-{name}"
        if (init.root / ".github/skills" / command / "SKILL.md").is_file():
            init.result(DONE, "1.1", f"/{command} for {purpose}")


def verify_progress(init: Init) -> None:
    state = init.state
    done = state["done"]
    if "1.3" in done and (not state.get("defaultBranch") or not state.get("repository")):
        raise InitError("missing repository")
    if (
        "1.3" in done
        and init.gh_json("repo", "view", "--json", "nameWithOwner")["nameWithOwner"] != state["repository"]
    ):
        raise InitError("changed repository")
    if "1.4" in done:
        version = state["version"]
        if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not re.fullmatch(r"[0-9a-f]{40}", state["commit"]):
            raise InitError("invalid saved release")
        if tag_commit(source_url(repository()), version) != state["commit"]:
            raise InitError("moved tag")
        if "profilesConfirmed" in state and state["profilesConfirmed"] != profile_digest(
            init, init.options.get("executionProfiles")
        ):
            raise InitError("changed selection")
    if "2.1" in done:
        if "3.3" not in done and init.git("branch", "--show-current") != SETUP_BRANCH:
            raise InitError("wrong setup checkout")
        config = init.config()
        if (config.get("spliceVersion"), config.get("spliceCommit")) != (state["version"], state["commit"]):
            raise InitError("changed pin")
    elif (init.root / CONFIG).exists() or (init.root / LEGACY_CONFIG).exists():
        raise InitError("unexpected configuration")
    if "2.7" in done and not state.get("pr", {}).get("number"):
        raise InitError("missing setup PR")


def tools(init: Init) -> None:
    step = "1.2"
    problem = platform_problem()
    if problem:
        raise init.fail(step, problem, "run /splice-init on Linux, macOS or WSL2")
    # The person's own Python runs the installer, whatever this repository's tooling requires.
    if sys.version_info < (3, 11):  # noqa: UP036
        raise init.fail(step, f"Python {platform.python_version()} is older than 3.11", "install Python 3.11 or newer")
    try:
        git = re.search(r"(\d+(?:\.\d+)+)", run("git", "--version"))
        gh = re.search(r"(\d+(?:\.\d+)+)", run("gh", "--version"))
    except InitError as error:
        raise init.fail(step, str(error), "install git and the GitHub CLI (gh)") from error
    status = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=60, check=False)
    if status.returncode:
        raise init.fail(step, "gh is not authenticated", "run `gh auth login -s repo,project`")
    line = re.search(r"Token scopes:\s*(.*)", status.stdout + status.stderr)
    scopes = set(re.findall(r"['\"]?([\w:]+)['\"]?", line[1])) if line else set()
    missing = [scope for scope in ("repo", "project") if scope not in scopes]
    if missing:
        named = " and ".join(f"`{scope}`" for scope in missing)
        raise init.fail(step, f"gh lacks the {named} scope", f"run `gh auth refresh -s {','.join(missing)}`")
    init.result(
        DONE,
        step,
        f"{platform_name()}, Python {platform.python_version()}, git {git[1] if git else '?'}, "
        f"gh {gh[1] if gh else '?'} (`repo`, `project` scopes)",
    )


def repository_checks(init: Init) -> None:
    step = "1.3"
    try:
        branch = default_branch(init.root)
    except InitError as error:
        raise init.fail(
            step, str(error), "make sure `origin` is the GitHub repository and `gh` can read it (gh repo view)"
        ) from error
    dirty = init.git("status", "--porcelain").splitlines()
    if dirty:
        raise init.fail(
            step,
            f"the checkout has {len(dirty)} uncommitted change{'s' if len(dirty) > 1 else ''}",
            "commit or stash them so the checkout is clean (they stay yours)",
        )
    try:
        view = init.gh_json("repo", "view", "--json", "nameWithOwner,viewerPermission")
    except (InitError, ValueError) as error:
        raise init.fail(step, f"cannot read the repository on GitHub: {error}", "check `gh repo view`") from error
    if view.get("viewerPermission") != "ADMIN":
        raise init.fail(
            step,
            f"you have {str(view.get('viewerPermission') or 'no').lower()} rights on {view.get('nameWithOwner')}, "
            "not admin",
            "ask an owner for admin rights (installing sets labels, a Project, security settings and the ruleset)",
        )
    init.state.update(defaultBranch=branch, repository=view["nameWithOwner"])
    init.result(DONE, step, f"{view['nameWithOwner']}: default branch {branch} (read from origin), clean, admin rights")


def fetch_release(init: Init, url: str, version: str, sha: str) -> None:
    scratch = Path(tempfile.mkdtemp(prefix=f"splice-{version}-"))
    init.scratch.append(scratch)
    clone = scratch / "release"
    run("git", *fetch_auth(url), "clone", "--quiet", "--depth", "1", "--branch", f"v{version}", url, str(clone))
    head = run("git", "-C", str(clone), "rev-parse", "HEAD")
    if not (clone / MANIFEST).is_file() or not (clone / ENTRY).is_file():
        raise InitError(f"SPLICE {version} predates /splice-init: install 0.28.0 or later")
    declared = json.loads((clone / MANIFEST).read_text(encoding="utf-8")).get("version")
    if head != sha or declared != version:
        raise InitError(f"SPLICE's tag v{version} does not hold release {version} at {sha}")
    init.clone = clone


def release(init: Init) -> None:
    step = "1.4"
    try:
        repo = repository()
        url = source_url(repo)
        version = init.state.get("version") or (init.args.version or latest(repo, url)).removeprefix("v")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise InitError("the version given is not a SPLICE release version X.Y.Z")
        if tuple(int(part) for part in version.split(".")) < FIRST_RELEASE:
            raise InitError(f"SPLICE versions before 0.28.0 can't be installed with /splice-init, not {version}")
        sha = tag_commit(url, version)
        if init.state.get("commit") and init.state["commit"] != sha:
            raise InitError(f"SPLICE's tag v{version} moved from {init.state['commit']} to {sha}")
        fetch_release(init, url, version, sha)
    except InitError as error:
        raise init.fail(step, str(error), "name SPLICE 0.28.0 or a later release, or omit the version") from error
    init.state.update(version=version, commit=sha)
    init.result(DONE, step, f"SPLICE {version}: tag v{version} holds commit {sha[:12]} and declares {version}")


def ensure_release(init: Init) -> Path:
    """The fetched release's splice.py, fetched again (and verified) when a resumed run needs it."""
    if init.clone is None:
        fetch_release(init, source_url(repository()), init.state["version"], init.state["commit"])
    assert init.clone is not None
    return init.clone / ENTRY


# Phase 2: Install.


def install_command(init: Init) -> list[str]:
    command = ["install", "--target", str(init.root), "--commit", init.state["commit"]]
    command += ["--default-branch", init.state["defaultBranch"]]
    for option, key in (
        ("--test-command", "testCommand"),
        ("--status-prefix", "statusPrefix"),
        ("--issue-binding-key", "issueBindingKey"),
        ("--execution-profiles", "executionProfiles"),
    ):
        if init.options.get(key):
            command.append(f"{option}={init.options[key]}")
    return command


def ask_test_command(init: Init, error: str) -> Stop:
    found = [item.strip() for item in error.rsplit(": ", 1)[-1].split(",") if item.strip()]
    command, why = recommend_test_command(init.root, found)
    recommended = (
        f"Recommended: `{command}` ({why})." if command else f"Recommended: the command you run today ({why})."
    )
    init.result(
        QUESTION,
        "2.1",
        f"which command runs your existing tests ({', '.join(found[:5])}{' …' if len(found) > 5 else ''})? "
        f"{recommended}",
    )
    return Stop(2)


def ask_record_keys(init: Init, keys: list[dict[str, Any]]) -> Stop:
    for key in keys:
        candidates = key["candidates"]
        default = {"delivery.statusPrefix": "splice/delivery", "issueBindingKey": "splice-issue"}[key["recordKey"]]
        recommended = default if default in candidates else candidates[0]
        why = "SPLICE's default, already in your history" if recommended == default else "found in your SPLICE history"
        init.result(
            QUESTION,
            "2.1",
            f"which {key['recordKey']} should SPLICE keep? Your SPLICE history uses "
            f"{', '.join(f'`{item}`' for item in candidates)}. Recommended: `{recommended}` ({why}).",
        )
    return Stop(2)


def planned(lines: list[dict[str, Any]]) -> list[str]:
    """The paths a preview says its apply writes."""
    return sorted(
        {str(line["path"]).rstrip("/") for line in lines if line.get("action") in {"create", "update", "remove"}}
    )


def approved_preview(lines: list[dict[str, Any]]) -> list[str]:
    """`--preview DIGEST` binding an apply to the preview just made, when the release reports its digest (earlier
    releases report none)."""
    digest = next((str(line["preview"]) for line in reversed(lines) if "summary" in line and "preview" in line), "")
    return ["--preview", digest] if digest.startswith("sha256:") else []


def preview_install(init: Init, entry: Path, command: list[str]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Step 2.1's preview on the new setup branch: its questions, a numbered Project's check, the preview's binding and
    the paths it writes, before any write."""
    step = "2.1"
    code, out = init.splice(*command, entry=entry)
    lines = json_lines(out)
    error = next((line["error"] for line in lines if "error" in line), None)
    if error and "no inferable test command" in error:
        raise ask_test_command(init, error)
    if error or code:
        raise init.fail(step, error or f"the release's install preview exited {code}", "fix the cause shown")
    keys = [line for line in lines if "recordKey" in line]
    unresolved = [key for key in keys if "question" in key]
    if unresolved:
        raise ask_record_keys(init, unresolved)
    configuration = next((line["configuration"] for line in lines if "configuration" in line), None)
    if (
        configuration is not None
        and "profilesExpected" in init.state
        and configuration.get("executionProfiles") != init.state["profilesExpected"]
    ):
        raise init.fail(
            step, "the release preview changed the confirmed defaults", "restore the verified target and choices"
        )
    number = init.options.get("projectNumber")
    if number is not None:
        if configuration is None:
            raise init.fail(step, "the release supplied no proposed configuration", "omit the Project number")
        code, out = init.splice(
            "github-setup",
            "project",
            "--number",
            str(number),
            "--target",
            str(init.root),
            "--proposed-config",
            json.dumps(configuration),
            entry=entry,
        )
        refusal = next((line["error"] for line in json_lines(out) if "error" in line), None)
        if refusal or code:
            raise init.fail(
                step,
                refusal or f"Project #{number} cannot be checked",
                "omit the Project number so installation creates a new complete SPLICE Project",
            )
    return keys, approved_preview(lines), planned(lines)


def profile_digest(init: Init, selection: str | None) -> str | None:
    if selection is None:
        return None
    return hashlib.sha256(json.dumps([init.state["version"], init.state["commit"], selection]).encode()).hexdigest()


def lead_defaults(init: Init, entry: Path) -> None:
    step = "2.1"
    args = init.args
    if args.cancel_selection:
        init.state.pop("profilesPreview", None)
        init.result(SKIPPED, step, "selection cancelled; no setup files written")
        raise Stop(1)
    if "profilesConfirmed" in init.state:
        if args.execution_profiles is not None or args.no_profiles:
            raise init.fail(step, "shared defaults already confirmed", "resume without replacing the selection")
        return
    guide = entry.parent.parent / "references/tier-guide.md"
    text = guide.read_text(encoding="utf-8") if guide.is_file() else ""
    guided = "Installer protocol: `--execution-profiles` accepts tier-guide JSON." in text
    code, help_text = init.splice("install", "--help", entry=entry)
    if code:
        raise init.fail(step, "cannot verify target options", "restore access to the verified target")
    models = "--execution-profiles" in help_text
    selection = args.execution_profiles
    if args.no_profiles:
        init.state["profilesConfirmed"] = None
        init.state["profilesExpected"] = None
        init.state.pop("profilesPreview", None)
        init.options.pop("executionProfiles", None)
        return
    if not selection:
        if guided and models:
            init.result(
                QUESTION,
                step,
                "choose shared Lead models and AI credit ranges using this release's guide, "
                "continue without profiles, or cancel",
            )
            init.emit(text.rstrip())
        else:
            supported = "models with release-default ranges, " if models else ""
            init.result(
                QUESTION, step, f"this release lacks guided ranges; choose {supported}setup without profiles, or cancel"
            )
        raise Stop(2)
    if not models or (selection.lstrip().startswith("{") and not guided):
        raise init.fail(
            step,
            "requested shared choices unsupported by this target",
            "choose supported models only or explicitly continue without profiles"
            if models
            else "explicitly continue without profiles or cancel",
        )
    if guided and not selection.lstrip().startswith("{"):
        raise init.fail(
            step,
            "the guide needs explicit ranges for all three models",
            "confirm all three models and ranges using the target guide",
        )
    if init.screened(selection) != selection:
        raise init.fail(step, "private values cannot be shared", "choose only public model IDs and ranges")
    command = install_command(init)
    code, out = init.splice(*command, f"--execution-profiles={selection}", entry=entry)
    lines = json_lines(out)
    if code:
        init.state.pop("profilesPreview", None)
        error = next((line["error"] for line in lines if "error" in line), "")
        if "no inferable test command" in error:
            raise ask_test_command(init, error)
        raise init.fail(step, error or "target rejected the selection", "correct the shared choices")
    config = next((line["configuration"] for line in lines if "configuration" in line), {})
    proposed = config.get("executionProfiles")
    if guided and not proposed:
        raise init.fail(step, "target did not preview the selection", "verify target support")
    digest = profile_digest(init, selection)
    if args.confirm_profiles != digest or init.state.get("profilesPreview") != digest:
        init.state["profilesPreview"] = digest
        display = json.dumps(proposed, sort_keys=True) if proposed else selection
        init.result(
            QUESTION,
            step,
            f"confirm shared {CONFIG} executionProfiles for SPLICE {init.state['version']} at "
            f"{init.state['commit']}: {display} (preview {digest}); refresh model access before confirming",
        )
        raise Stop(2)
    init.options["executionProfiles"] = selection
    init.state["profilesConfirmed"] = digest
    init.state["profilesExpected"] = proposed
    init.state.pop("profilesPreview", None)
    init.result(DONE, step, "confirmed shared Lead defaults; setup submission still requires approval at 2.6")


def splice_files(init: Init) -> None:
    step = "2.1"
    try:
        entry = ensure_release(init)
    except InitError as error:
        raise init.fail(step, str(error), "check access to SPLICE's repository") from error
    lead_defaults(init, entry)
    command = install_command(init)
    original = init.git("branch", "--show-current")
    created = not init.git("branch", "--list", SETUP_BRANCH)
    init.require_clean(step)
    try:
        init.on_setup_branch()
    except InitError as error:
        raise init.fail(step, str(error), f"make sure origin/{init.state['defaultBranch']} can be fetched") from error
    try:
        keys, binding, paths = preview_install(init, entry, command)
    except Stop:
        if created:
            # Nothing was written: the checkout returns to its branch, without an empty setup branch.
            init.git("switch", "--quiet", original or init.state["defaultBranch"], check=False)
            init.git("branch", "--quiet", "-D", SETUP_BRANCH, check=False)
        raise
    code, out = init.splice(*command, "--apply", *binding, entry=entry)
    applied = json_lines(out)
    error = next((line["error"] for line in applied if "error" in line), None)
    if error or code:
        # Nothing of this step is kept: what it wrote returns to the last completed step for the rerun; a refused
        # stale preview wrote nothing, and nothing else in the checkout is touched.
        if not any(line.get("refusal") == "preview-stale" for line in applied):
            init.rollback(paths)
        raise init.fail(step, error or f"the release's install exited {code}", "fix the cause shown")
    files = [line for line in applied if line.get("kind") == "splice" and line.get("applied")]
    init.commit(f"Install SPLICE {init.state['version']}: SPLICE files", paths)
    version, sha = init.state["version"], init.state["commit"]
    init.result(
        DONE,
        step,
        f"wrote {len(files)} SPLICE-owned files on {SETUP_BRANCH}: skills, agent, instructions, contract form and "
        "reusable workflows",
    )
    init.result(
        DONE,
        step,
        f"wrote {CONFIG} pinning SPLICE {version} at {sha[:12]}, default branch {init.state['defaultBranch']}",
    )
    for key in keys:
        value = key["proposed"]
        if key["candidates"] == [value]:
            why = "kept from your SPLICE history"
        elif len(key["candidates"]) > 1:
            why = "your answer"
        else:
            why = "SPLICE's default; no SPLICE history"
        init.result(DONE, step, f"{key['recordKey']} `{value}` ({why})")
    suites = (init.config().get("ci") or {}).get("suites") or {}
    local = str((suites.get("checks") or {}).get("local") or "")
    if "splice.py specs" in local:
        init.result(DONE, step, "test plan: no project tests found, so the checks suite runs SPLICE's spec check")
    elif local:
        origin = "your answer" if init.options.get("testCommand") else "inferred from your tooling"
        init.result(DONE, step, f"test plan: the checks suite runs `{local}` ({origin})")


def describe_setup(line: dict[str, Any]) -> str | None:
    path, action, note = line.get("path"), line.get("action"), line.get("note")
    if not path or action is None:
        return None
    if line.get("kind") == "adoption":
        return f"kept {path} alongside SPLICE ({note})"
    if action == "create":
        return f"wrote {path}"
    if action == "update":
        return f"updated {path}" + (f": {note}" if note else "")
    if action == "keep" and line.get("kind") == "config":
        return f"{path}: {note}"
    if action == "keep":
        return f"kept your {path}" + (f"; {note}" if note else "")
    return None


def project_files(init: Init) -> None:
    step = "2.2"
    init.on_setup_branch()
    wiring = init.state.get("wiring")
    if wiring and wiring.get("status") == "pending":
        verify_wiring(init)
        return
    init.require_clean(step)
    # The draft reads only the project's own workflows, not SPLICE's installed reusable ones.
    own = Path(tempfile.mkdtemp(prefix="splice-init-workflows-"))
    init.scratch.append(own)
    (own / ".github/workflows").mkdir(parents=True)
    for path in sorted((init.root / ".github/workflows").glob("*.y*ml")):
        if not owned(f".github/workflows/{path.name}"):
            shutil.copy2(path, own / ".github/workflows" / path.name)
    code, out = init.splice("plan", "--propose", "--target", str(own))
    try:
        proposal = json.loads(out) if code == 0 else {}
    except ValueError:
        proposal = {}
    draft = proposal.get("proposal") or {}
    runner = draft.get("runsOn")
    if runner and runner != (init.config().get("ci") or {}).get("runsOn"):
        config = init.config()
        config.setdefault("ci", {})["runsOn"] = runner
        (init.root / CONFIG).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        init.result(DONE, step, f"kept your CI runner {json.dumps(runner)} as ci.runsOn for SPLICE's jobs")
    test_command = init.options.get("testCommand")
    preview = ["setup", "--target", str(init.root), *([f"--test-command={test_command}"] if test_command else [])]
    binding: list[str] = []
    paths = [str(CONFIG)]
    for apply in (False, True):
        code, out = init.splice(*preview, *(["--apply", *binding] if apply else []))
        lines = json_lines(out)
        if not apply:
            binding, paths = approved_preview(lines), sorted({*paths, *planned(lines)})
        error = next((line["error"] for line in lines if "error" in line), None)
        if error or code:
            if not any(line.get("refusal") == "preview-stale" for line in lines):
                init.rollback(paths)
            raise init.fail(step, error or f"setup exited {code}", "fix the cause shown")
    kept: list[str] = []
    merge_lacks = False
    for line in lines:
        shown = describe_setup(line)
        if shown:
            init.result(DONE, step, shown)
            if shown.startswith("kept"):
                kept.append(shown)
            if (
                line.get("path") == ".github/workflows/pr-merge.yml"
                and line.get("action") == "keep"
                and line.get("note")
            ):
                merge_lacks = True
    for bot in DEPENDENCY_BOTS:
        if (init.root / bot).is_file():
            shown = (
                f"kept your {bot} (dependency bot): SPLICE's dependency dashboard only looks updates up and files "
                "contracts, opening no update pull requests beside it"
            )
            init.result(DONE, step, shown)
            kept.append(shown)
    for note in proposal.get("notes") or []:
        match = re.match(r"^([\w.-]+)/([\w-]+): no recognizable test command", note)
        if match:
            init.result(DONE, step, f"kept job {match[2]} in .github/workflows/{match[1]} as it is: it runs no tests")
    init.state["kept"] = kept
    init.commit(f"Install SPLICE {init.state['version']}: project files", paths)
    suites = draft.get("suites") or {}
    if suites or merge_lacks:
        for name, suite in suites.items():
            init.result(
                DONE,
                step,
                f"found existing CI: job{'s' if len(suite['jobs']) > 1 else ''} {', '.join(suite['jobs'])} → "
                f"suite {name} ({', '.join(suite['stages'])})",
            )
        (state_path(init.root).parent / PROPOSAL_FILE).write_text(json.dumps(proposal, indent=2) + "\n")
        jobs = [job for suite in suites.values() for job in suite["jobs"]]
        init.state["wiring"] = {"status": "pending", "jobs": jobs}
        init.save()
        init.wait(
            step,
            "wiring your existing CI under SPLICE's scope and gate in .github/workflows/pr-merge.yml"
            + (f" (jobs {', '.join(jobs)})" if jobs else ""),
        )
        raise Stop(3)
    init.result(DONE, step, "no existing CI to wire: the seeded workflows run SPLICE's checks")


def verify_wiring(init: Init) -> None:
    step = "2.2"
    wiring = (str(CONFIG), ".github/workflows/")
    changed = init.git("diff", "--name-only", "HEAD").splitlines()
    changed += init.git("ls-files", "--others", "--exclude-standard").splitlines()
    other = [path for path in changed if path != str(CONFIG) and not path.startswith(".github/workflows/")]
    if other:
        raise init.fail(
            step,
            f"{len(other)} uncommitted change{'s' if len(other) > 1 else ''} outside the CI wiring "
            f"({CONFIG} and .github/workflows/)",
            "commit or stash them elsewhere so only the wiring is committed (they stay yours)",
        )
    _code, out = init.splice("doctor", "--target", str(init.root))
    checks = {line["check"]: line for line in json_lines(out) if "check" in line}
    failing = []
    for name in WIRING_CHECKS:
        if name in checks:
            check = checks[name]
            if check.get("ok"):
                init.result(DONE, step, f"{name}: {check.get('detail')}")
            else:
                failing.append(f"{name}: {check.get('detail')}")
    if failing:
        raise init.fail(step, "the CI wiring is incomplete: " + "; ".join(failing), "finish wiring those jobs")
    code, out = init.splice("plan", "--explain")
    try:
        samples = json.loads(out)["samples"] if code == 0 else []
    except (ValueError, KeyError):
        samples = []
    for sample in samples:
        suites = sample["pr"]["suites"]
        init.result(
            DONE,
            step,
            f"a change to {sample['path']} ({sample['sample']}) runs "
            + (", ".join(suites) if suites else "no suite")
            + " in PR CI",
        )
    init.commit(f"Install SPLICE {init.state['version']}: existing CI wired under the gate", list(wiring))
    init.state["wiring"]["status"] = "done"
    init.result(DONE, step, "existing CI wired under SPLICE's scope and gate")


def labels(init: Init) -> None:
    step = "2.3"
    code, out = init.splice("github-setup", "labels", "--target", str(init.root), "--apply")
    lines = json_lines(out)
    error = next((line["error"] for line in lines if "error" in line), None)
    if error or code:
        raise init.fail(step, error or f"labels setup exited {code}", "fix the cause shown")
    counts = {"create": 0, "update": 0, "unchanged": 0}
    for line in lines:
        if "label" not in line:
            continue
        counts[line["action"]] = counts.get(line["action"], 0) + 1
        if line["action"] == "create":
            init.result(DONE, step, f"created {line['label']}")
        elif line["action"] == "update":
            changes = "; ".join(
                f"{key} {value['current']!r} → {value['proposed']!r}" for key, value in line["changes"].items()
            )
            init.result(DONE, step, f"updated {line['label']}: {changes}")
        else:
            init.result(DONE, step, f"{line['label']} already set up")
    init.state.setdefault("github", []).append(
        f"labels ({counts['create']} created, {counts['update']} updated, {counts['unchanged']} unchanged)"
    )


def project(init: Init) -> None:
    step = "2.4"
    init.on_setup_branch()
    init.require_clean(step)
    number = init.options.get("projectNumber")
    command = ["github-setup", "project", "--target", str(init.root)]
    selection = ["--number", str(number)] if number is not None else []
    code, out = init.splice(*command, *selection)
    preview = json_lines(out)
    error = next((line["error"] for line in preview if "error" in line), None)
    if error or code:
        raise init.fail(step, error or f"Project preview exited {code}", "fix the cause shown")
    proposed = next((line for line in preview if line.get("action") == "create" and "project" in line), None)
    if proposed is not None:
        board = any(line.get("view") == "Board" and line.get("action") == "create" for line in preview)
        init.result(
            DONE,
            step,
            f"previewed a new Project {proposed['project']} with the six delivery lanes, usage fields"
            + (" and a Board with Status columns" if board else ""),
        )
    code, out = init.splice(*command, "--apply", *selection)
    lines = json_lines(out)
    error = next((line["error"] for line in lines if "error" in line), None)
    if error or code:
        # A fields or Board failure can follow a successful Project creation. Keep its identity so
        # the release maintains that Project on retry instead of creating a second one.
        if any(line.get("action") == "project recorded" for line in lines):
            init.commit(f"Install SPLICE {init.state['version']}: keep the recorded Project", [str(CONFIG)])
        raise init.fail(step, error or f"Project setup exited {code}", "fix the cause shown")
    for line in lines:
        if "project" in line and "name" in line:
            verb = "created" if line["action"] == "created" else "reused, unchanged,"
            init.result(DONE, step, f"{verb} {line['name']} (#{line['number']}) {line['project']}")
            init.state.setdefault("github", []).append(f"Project {line['name']} (#{line['number']})")
        elif "field" in line:
            done = line["action"] == "create"
            init.result(DONE, step, f"field {line['field']} {'created' if done else 'present'}")
        elif "view" in line and line.get("action") == "created":
            init.result(DONE, step, "created the Board view with Status columns")
        elif "view" in line and line.get("action") == "unchanged":
            init.result(DONE, step, "Board view with Status columns present")
        elif line.get("action") == "project recorded":
            init.result(
                DONE,
                step,
                f"recorded the Project and its lanes Draft, Approved, Working, Input needed, Merging and "
                f"Done in {CONFIG}",
            )
        elif line.get("recommendation") == "auto-add-sub-issues":
            init.state["guidance"] = line["detail"]
    init.result(DONE, step, "other Projects linked to the repository, their cards and records are left untouched")
    init.commit(f"Install SPLICE {init.state['version']}: delivery Project", [str(CONFIG)])


def security(init: Init) -> None:
    step = "2.5"
    code, out = init.splice("github-setup", "alerts", "--target", str(init.root), "--apply")
    lines = json_lines(out)
    error = next((line["error"] for line in lines if "error" in line), None)
    found = next((line for line in lines if "dependabotAlerts" in line), None)
    if error or code or found is None:
        raise init.fail(step, error or f"security setup exited {code}", "fix the cause shown")
    alerts = "enabled Dependabot alerts" if found["dependabotAlerts"]["action"] == "enable" else "alerts already on"
    fixes = (
        "turned automatic security fix pull requests off"
        if found["automatedSecurityFixes"]["action"] == "disable"
        else "automatic security fix pull requests already off"
    )
    init.result(DONE, step, f"{alerts}; {fixes}, so fixes arrive as contracts")
    init.state.setdefault("github", []).append("Dependabot alerts on, automatic security fix pull requests off")


def approval(init: Init) -> None:
    step = "2.6"
    config = init.config()
    profiles = config.get("executionProfiles")
    if init.screened(json.dumps(profiles)) != json.dumps(profiles):
        raise init.fail(step, "private values cannot be shared", "restore the confirmed Lead defaults")
    if "profilesExpected" in init.state and profiles != init.state["profilesExpected"]:
        init.require_clean(step)
        init.state["approvalAsked"] = False
        changed = json.dumps(profiles, sort_keys=True)
        digest = profile_digest(init, changed)
        if init.state.get("profilesPreview") != digest or init.args.confirm_profiles != digest:
            init.state["profilesPreview"] = digest
            init.result(
                QUESTION,
                step,
                f"shared defaults changed: {changed} (preview {digest}); refresh access and confirm the new "
                "selection separately before approving the summary, or restore the original choices",
            )
            raise Stop(2)
        init.state["profilesExpected"] = profiles
        init.state.pop("profilesPreview")
    # An answer counts only once the person has seen this summary, and only for the content it showed: a late change
    # to the setup branch or the checkout shows a new summary instead (PRIV-SETUP-1).
    asked = init.state.get("approvalAsked")
    if asked and init.args.approve and unchanged(init):
        init.result(DONE, step, "approved: the installer opens and merges the setup PR, then requires the gate")
        return
    if asked and init.args.approve:
        init.result(
            QUESTION,
            step,
            "the setup branch or checkout changed after the summary you approved, so nothing is submitted: review "
            "this new summary",
        )
    if asked and init.args.decline:
        init.result(
            SKIPPED,
            step,
            "declined, so no setup PR is opened; the local branch, labels, Project and security settings stay as they "
            "are. Rerun /splice-init to resume at 2.6.",
        )
        raise Stop(1)
    init.require_clean(step)
    branch = init.state["defaultBranch"]
    init.git("fetch", "--quiet", "origin", branch, check=False)
    files = init.git("diff", "--name-only", f"origin/{branch}...HEAD").splitlines()
    splice = [path for path in files if owned(path)]
    project_files = [path for path in files if not owned(path) and path != str(CONFIG)]
    suites = (config.get("ci") or {}).get("suites") or {}
    plan = ", ".join(f"{name} (`{suite['local']}`)" if suite.get("local") else name for name, suite in suites.items())
    gate = (config.get("ci") or {}).get("gateJob") or "gate / CI gate"
    project_number = (config.get("project") or {}).get("number")
    init.result(
        QUESTION,
        step,
        "may the installer open the setup PR, merge it once its checks and any required review pass, and then "
        "require the gate? Recommended: approve.",
    )
    details = [
        f"Setup PR: {len(splice)} SPLICE-owned files of SPLICE {init.state['version']}, {CONFIG} (pin "
        f"{init.state['commit'][:12]}, Project #{project_number}, test plan) and "
        + (", ".join(project_files) if project_files else "no project files"),
        "Kept as they are: " + ("; ".join(init.state.get("kept") or []) or "nothing overlapped"),
        f"Record keys: delivery.statusPrefix `{(config.get('delivery') or {}).get('statusPrefix')}`, "
        f"issueBindingKey `{config.get('issueBindingKey')}`",
        f"Test plan: {plan}",
        "Shared Lead defaults: "
        + (
            json.dumps(config["executionProfiles"]["tiers"], sort_keys=True)
            if config.get("executionProfiles")
            else "no profiles"
        ),
        "Already on GitHub: " + "; ".join(init.state.get("github") or []),
        f"Ruleset (step 4.1, after the merge): require `{gate}` on {branch}, updating an existing default-branch "
        "ruleset rather than adding another",
    ]
    init.emit("\n".join(f"- {init.screened(detail)}" for detail in details))
    init.state["approvalAsked"] = True
    init.state["approvedTree"] = init.tree()
    raise Stop(2)


def unchanged(init: Init) -> bool:
    """Whether the setup branch still holds exactly the content summarized at 2.6, with nothing else staged or
    changed in the checkout."""
    return (
        init.git("branch", "--show-current") == SETUP_BRANCH
        and not init.git("status", "--porcelain")
        and init.tree() == init.state.get("approvedTree")
    )


def pr_body(init: Init) -> str:
    return (
        f"Installs SPLICE {init.state['version']} (commit {init.state['commit']}) with `/splice-init`: SPLICE's "
        "skills, code and seed templates under `.github/skills/splice-*`, the optional-use workspace canvas "
        "under `.github/extensions/splice-exploration/`, its reusable workflows "
        "`.github/workflows/splice-*.yml`, the SPLICE Factory Assistant agent, "
        "`.github/instructions/splice.instructions.md`, the contract form, the project's thin workflows, spec and "
        "research indexes, PR template and Renovate configuration, and `.splice/config.json` pinning the release "
        "and recording the delivery Project and test plan.\n\nThe installer merges this PR once its checks and any "
        "required review pass, then requires SPLICE's gate and runs doctor; no follow-on setup contract is needed.\n"
    )


def load_publication(module: Path) -> Any:
    spec = importlib.util.spec_from_file_location("splice_publication", module)
    if spec is None or spec.loader is None:
        return None
    publication = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = publication
    sys.dont_write_bytecode, previous = True, sys.dont_write_bytecode
    try:
        spec.loader.exec_module(publication)
    finally:
        sys.dont_write_bytecode = previous
        sys.modules.pop(spec.name, None)
    return publication


def publication_problem(init: Init, content: dict[str, str]) -> str | None:
    """The installed release's publication check of what the installer is about to publish (PRIV-OUT-3), naming only
    fields and categories; a release without the check publishes only fixed text and validated identifiers."""
    publication = init.publication()
    if publication is None:
        return None
    found = publication.findings(content, publication.local_facts(str(init.root)))
    if not found:
        return None
    shown = ", ".join(f"{item['field']} ({item['category']})" for item in found)
    return f"the setup PR's text failed SPLICE's publication check: {shown}; nothing was pushed"


def setup_pr(init: Init) -> None:
    step = "2.7"
    init.on_setup_branch()
    if not unchanged(init):
        # Only the approved content is published: a late change needs a new summary and approval.
        init.state["done"] = [done for done in init.state["done"] if done != "2.6"]
        init.state["approvalAsked"] = False
        raise init.fail(
            step,
            "the setup branch or checkout changed after your approval at 2.6, so nothing was pushed",
            "commit or stash changes that are not part of the installation, then rerun to review a new summary",
        )
    title, body = f"Install SPLICE {init.state['version']}", pr_body(init)
    problem = publication_problem(init, {"title": title, "body": body})
    if problem:
        raise init.fail(step, problem, "report this to SPLICE's maintainers")
    try:
        init.git("push", "--quiet", "-u", "origin", SETUP_BRANCH)
        found = init.gh_json("pr", "list", "--head", SETUP_BRANCH, "--state", "open", "--json", "number,url")
        if found:
            number, url, verb = found[0]["number"], found[0]["url"], "reusing the open setup PR"
        else:
            url = run(
                "gh",
                "pr",
                "create",
                "--base",
                init.state["defaultBranch"],
                "--head",
                SETUP_BRANCH,
                "--title",
                title,
                "--body",
                body,
                cwd=init.root,
            ).splitlines()[-1]
            number, verb = int(url.rstrip("/").rsplit("/", 1)[-1]), "opened the setup PR"
    except (InitError, ValueError) as error:
        raise init.fail(step, str(error), "check push access and `gh pr create`") from error
    init.state["pr"] = {"number": number, "url": url, "head": init.git("rev-parse", "HEAD")}
    init.result(DONE, step, f"{verb} {url}")


def pull_request(init: Init) -> dict[str, Any]:
    return dict(
        init.gh_json(
            "pr",
            "view",
            str(init.state["pr"]["number"]),
            "--json",
            "state,reviewDecision,reviewRequests,latestReviews,mergeStateStatus,url",
        )
    )


# Phase 3: Merge.


def checks(init: Init) -> None:
    step = "3.1"
    number = str(init.state["pr"]["number"])
    gate = (init.config().get("ci") or {}).get("gateJob") or "gate / CI gate"
    shown: set[str] = set()
    while True:
        if pull_request(init)["state"] == "MERGED":
            init.result(SKIPPED, step, "the setup PR is already merged")
            return
        listed = subprocess.run(
            ["gh", "pr", "checks", number, "--json", "name,state,bucket,link,workflow"],
            cwd=init.root,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        try:
            found = json.loads(listed.stdout or "[]")
        except ValueError:
            found = []
        pending = []
        for check in found:
            name, bucket = check["name"], check.get("bucket")
            if name in shown:
                continue
            if bucket == "pass":
                init.result(DONE, step, f"{name} passed")
                shown.add(name)
            elif bucket == "skipping":
                init.result(SKIPPED, step, f"{name} skipped by its workflow")
                shown.add(name)
            elif bucket in {"fail", "cancel"}:
                raise init.fail(
                    step,
                    f"{name} {'failed' if bucket == 'fail' else 'was cancelled'} ({check.get('link')})",
                    f"fix it on {SETUP_BRANCH} and push, or rerun the check on GitHub",
                )
            else:
                pending.append(name)
        if gate in shown and not pending:
            return
        waiting = ", ".join(pending) if pending else f"{gate} to start"
        init.wait(step, f"waiting on {waiting}")
        sleep(POLL_SECONDS)


def review(init: Init) -> None:
    step = "3.2"
    while True:
        pull = pull_request(init)
        decision = pull.get("reviewDecision") or ""
        if pull["state"] == "MERGED":
            init.result(SKIPPED, step, "the setup PR is already merged")
            return
        if not decision:
            init.result(SKIPPED, step, "no review is required on this repository")
            return
        if decision == "APPROVED":
            approvers = sorted(
                {
                    review["author"]["login"]
                    for review in pull.get("latestReviews") or []
                    if review["state"] == "APPROVED"
                }
            )
            init.result(DONE, step, "approved" + (f" by {', '.join(approvers)}" if approvers else ""))
            return
        if decision == "CHANGES_REQUESTED":
            raise init.fail(step, "a reviewer requested changes", f"address them on {SETUP_BRANCH}")
        requested = [
            item.get("login") or item.get("name") or item.get("slug") for item in pull.get("reviewRequests") or []
        ]
        whom = ", ".join(name for name in requested if name) or "a reviewer with write access"
        init.wait(step, f"waiting on a required review from {whom} ({pull['url']})")
        sleep(POLL_SECONDS)


def merge(init: Init) -> None:
    step = "3.3"
    number = str(init.state["pr"]["number"])
    head = init.state["pr"].get("head")
    if pull_request(init)["state"] != "MERGED" and not head:
        # A run saved before approvals were bound to the pushed head: approve the current content again.
        init.state["done"] = [done for done in init.state["done"] if done not in {"2.6", "2.7", "3.1", "3.2"}]
        init.state["approvalAsked"] = False
        raise init.fail(
            step,
            "this run's approval is not bound to the setup PR's head, so nothing was merged",
            "rerun to review the summary and approve again",
        )
    if pull_request(init)["state"] != "MERGED":
        if not unchanged(init) or init.git("rev-parse", "HEAD") != head:
            init.state["done"] = ORDER[: ORDER.index("2.6")]
            init.state["approvalAsked"] = False
            raise init.fail(
                step, "setup changed after approval; nothing merged", "review a new summary and approve again"
            )
        allowed = init.gh_json("repo", "view", "--json", "squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed")
        method = next(
            (
                flag
                for flag, key in (
                    ("--squash", "squashMergeAllowed"),
                    ("--merge", "mergeCommitAllowed"),
                    ("--rebase", "rebaseMergeAllowed"),
                )
                if allowed.get(key)
            ),
            "--squash",
        )
        try:
            # Only the pushed, approved head merges; a later push to the setup branch makes the merge refuse.
            run("gh", "pr", "merge", number, method, "--match-head-commit", head, cwd=init.root)
        except InitError as error:
            raise init.fail(step, str(error), "resolve what blocks the merge on GitHub") from error
        if pull_request(init)["state"] != "MERGED":
            raise init.fail(step, "the setup PR is not merged yet", "resolve what blocks the merge on GitHub")
        init.result(DONE, step, f"merged {init.state['pr']['url']} ({method.removeprefix('--')})")
    else:
        init.result(DONE, step, f"{init.state['pr']['url']} is merged")


def pull(init: Init) -> None:
    step = "3.4"
    branch = init.state["defaultBranch"]
    try:
        init.git("fetch", "--quiet", "origin", branch)
        init.git("switch", "--quiet", branch)
        init.git("pull", "--quiet", "--ff-only", "origin", branch)
    except InitError as error:
        raise init.fail(step, str(error), f"make {branch} fast-forward to origin/{branch}") from error
    init.git("branch", "--quiet", "-D", SETUP_BRANCH, check=False)
    head = init.git("rev-parse", "--short=12", "HEAD")
    init.result(DONE, step, f"{branch} is at {head}, holding SPLICE {init.state['version']}")


# Phase 4: Gate.


def ruleset(init: Init) -> None:
    step = "4.1"
    code, out = init.splice("github-setup", "ruleset", "--target", str(init.root), "--apply")
    lines = json_lines(out)
    error = next((line["error"] for line in lines if "error" in line), None)
    if error or code:
        raise init.fail(step, error or f"ruleset setup exited {code}", "fix the cause shown")
    reported = []
    for line in lines:
        if line.get("warning"):
            init.result(SKIPPED, step, f"no ruleset set: {line['detail']}")
        elif line.get("action") == "report":
            what = f"ruleset {line['ruleset']}" if "ruleset" in line else f"{line['protection']} branch protection"
            reported.append(f"{what} requires {', '.join(line['requires'])}: {line['note']}")
        elif "requiredCheck" in line:
            verb = {"create": "created", "update": "updated", "unchanged": "kept"}.get(line["action"], line["action"])
            init.result(DONE, step, f"{verb} ruleset {line['ruleset']}, requiring `{line['requiredCheck']}`")
    if reported:
        raise init.fail(step, "rules SPLICE cannot change: " + "; ".join(reported), "change them as noted")


def doctor(init: Init) -> None:
    step = "4.2"
    _code, out = init.splice("doctor", "--target", str(init.root))
    lines = json_lines(out)
    failing = []
    hooks = Path(init.git("rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    for line in lines:
        if "error" in line:
            failing.append(str(line["error"]))
        elif "check" in line:
            detail = str(line.get("detail"))
            if (
                line["check"] == "git-hook"
                and (hooks / "post-checkout.pre-splice").exists()
                and "preserved" not in detail
            ):
                detail += (
                    f"; your earlier post-checkout hook is kept at {hooks / 'post-checkout.pre-splice'} and runs first"
                )
            if line.get("ok"):
                warning = " (warning)" if line.get("warning") else ""
                init.result(DONE, step, f"{line['check']}{warning}: {detail}")
            else:
                init.result(FAILED, step, f"{line['check']}: {detail}")
                failing.append(line["check"])
        elif line.get("recommendation") == "auto-add-sub-issues":
            init.state["guidance"] = line["detail"]
        elif line.get("recommendation") == "git-attribution" and not line.get("enabled"):
            init.result(DONE, step, f"git-attribution (recommendation): {line.get('detail')}")
        elif line.get("recommendation") == "privacy":
            for kind in ("engine control", "human review", "platform limit"):
                named = [item["safeguard"] for item in line.get("safeguards") or [] if item.get("kind") == kind]
                if named:
                    init.result(DONE, step, f"privacy, {kind}: " + "; ".join(named))
    if failing or not lines:
        raise init.fail(
            step, "doctor found " + (", ".join(failing) if failing else "no checks"), "fix each failing check above"
        )


def project_setting(init: Init) -> None:
    step = "4.3"
    guidance = init.state.get("guidance")
    if guidance:
        init.result(DONE, step, guidance)
    else:
        init.result(SKIPPED, step, '"Auto-add sub-issues to project" is already off in the Project\'s Workflows')


def open_assistant(init: Init) -> None:
    step = "4.4"
    init.result(DONE, step, f"SPLICE {init.state['version']} is installed and every doctor check passes")
    state_path(init.root).unlink(missing_ok=True)
    (state_path(init.root).parent / PROPOSAL_FILE).unlink(missing_ok=True)
    init.emit("")
    init.emit("**=== SPLICE INSTALL · DONE 4.4 / 4.4 ===**\\")
    init.emit("Open a new chat with the SPLICE Factory Assistant agent and ask it for your first change.")


RUNNERS = {
    "1.2": tools,
    "1.3": repository_checks,
    "1.4": release,
    "2.1": splice_files,
    "2.2": project_files,
    "2.3": labels,
    "2.4": project,
    "2.5": security,
    "2.6": approval,
    "2.7": setup_pr,
    "3.1": checks,
    "3.2": review,
    "3.3": merge,
    "3.4": pull,
    "4.1": ruleset,
    "4.2": doctor,
    "4.3": project_setting,
    "4.4": open_assistant,
}


def migrate_layout(root: Path, version: str | None) -> int:
    """`--apply --no-pr`: an upgrade Lead migrating an earlier SPLICE layout installs the release in place."""
    repo = repository()
    url = source_url(repo)
    version = (version or latest(repo, url)).removeprefix("v")
    sha = tag_commit(url, version)
    init = Init(root=root, args=argparse.Namespace(), state={})
    try:
        fetch_release(init, url, version, sha)
        assert init.clone is not None
        command = ["install", "--target", str(root), "--commit", sha, "--default-branch", default_branch(root)]
        code, out = init.splice(*command, "--apply", entry=init.clone / ENTRY)
        print(out, end="")
        return code
    finally:
        for path in init.scratch:
            shutil.rmtree(path, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice_init.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", help="The SPLICE release to install (default: the latest)")
    parser.add_argument("--target", type=Path, default=Path.cwd())
    parser.add_argument("--project-number", type=int, help="Reinstall onto an unchanged SPLICE-shaped Project")
    parser.add_argument("--test-command", help="Your tests' command, when step 2.1 asks for it")
    parser.add_argument("--status-prefix", help="The delivery.statusPrefix to keep, when step 2.1 asks")
    parser.add_argument("--issue-binding-key", help="The issueBindingKey to keep, when step 2.1 asks")
    parser.add_argument("--cli-update", action="store_true", help="Host permits a named Copilot CLI marketplace update")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--execution-profiles", help="Shared tier-guide JSON or an older release's model list")
    profiles.add_argument("--no-profiles", action="store_true", help="Explicitly install without profiles")
    profiles.add_argument("--cancel-selection", action="store_true")
    parser.add_argument("--confirm-profiles", help="Step 2.1 preview digest after host verification and consent")
    parser.add_argument("--continue", dest="resume", action="store_true", help="Resume in the same chat")
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument("--approve", action="store_true", help="The person approved step 2.6's summary")
    decision.add_argument("--decline", action="store_true", help="The person declined step 2.6's summary")
    parser.add_argument("--apply", action="store_true", help="With --no-pr only")
    parser.add_argument("--no-pr", action="store_true", help="With --apply: migrate an earlier layout in place")
    args = parser.parse_args(argv)
    try:
        root = Path(run("git", "-C", str(args.target), "rev-parse", "--show-toplevel"))
    except InitError as error:
        print(json.dumps({"error": f"not a Git repository: {unquoted(str(error))}"}))
        return 1
    if args.apply and args.no_pr:
        try:
            return migrate_layout(root, args.version)
        except (InitError, OSError, ValueError, subprocess.SubprocessError) as error:
            print(json.dumps({"error": unquoted(str(error))}))
            return 2
    init = Init(root=root, args=args, state={"done": []})
    saving = False
    try:
        try:
            state = load_state(root)
            if state:
                init.state = state
        except (InitError, OSError, ValueError):
            init.summary()
            init.banner("1.1")
            raise init.fail("1.1", "unreadable setup progress", "restore the original clone's saved progress") from None
        if not args.resume or state is None:
            init.summary()
            init.banner("1.1")
        try:
            if state is None:
                for path in (root / CONFIG, root / LEGACY_CONFIG):
                    if path.is_file():
                        installed(init, path)
                        return 0
                if init.git("branch", "--list", SETUP_BRANCH) or args.resume:
                    raise InitError("missing progress")
                init.result(DONE, "1.1", "no earlier SPLICE installation")
                freshness(init)
            else:
                original = state.get("version")
                if args.version and original and args.version.removeprefix("v") != original:
                    raise init.fail(
                        "1.1", "different target requested", "resume the original release without a version argument"
                    )
                verify_progress(init)
                args.version = original or args.version or state.get("requested")
                if not args.resume:
                    pending = ORDER[len(state["done"])]
                    init.result(DONE, "1.1", f"resuming the unfinished /splice-init run at {pending}")
                if "2.1" in state["done"] and (
                    args.execution_profiles is not None or args.no_profiles or args.cancel_selection
                ):
                    raise init.fail(
                        "1.1", "shared defaults already applied", "resume without changing the confirmed choices"
                    )
        except (
            InitError,
            ValueError,
            OSError,
            KeyError,
            TypeError,
            AttributeError,
            subprocess.SubprocessError,
        ) as error:
            if not init.started:
                init.banner("1.1")
            raise init.fail(
                "1.1",
                "cannot verify the original setup, pin or tag",
                "restore the original progress, checkout and tag access; do not start over",
            ) from error
        if args.version and re.fullmatch(r"v?\d+\.\d+\.\d+", args.version):
            init.state["requested"] = args.version.removeprefix("v")
        for key, value in (
            ("projectNumber", args.project_number),
            ("testCommand", args.test_command),
            ("statusPrefix", args.status_prefix),
            ("issueBindingKey", args.issue_binding_key),
        ):
            if value is not None:
                init.options[key] = value
        if "1.1" not in init.state["done"]:
            init.state["done"].append("1.1")
        saving = True
        init.save()
        for step in ORDER[1:]:
            if step in init.state["done"]:
                continue
            init.banner(step)
            try:
                RUNNERS[step](init)
            except (InitError, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
                raise init.fail(step, str(error) or type(error).__name__, "fix the cause shown") from error
            if step == "4.4":
                return 0
            init.state["done"].append(step)
            init.save()
        return 0
    except Stop as stop:
        if saving:
            init.save()
        return stop.code
    finally:
        for path in init.scratch:
            shutil.rmtree(path, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

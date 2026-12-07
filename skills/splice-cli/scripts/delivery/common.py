"""Shared helpers for the SPLICE CLIs: configuration, the SPLICE version pin, repository identity and GitHub access."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(".github/splice/config.json")
# The SPLICE plugin root (delivery -> scripts -> splice-cli -> skills -> root); in CI, the checkout of the SPLICE
# repository at the commit of the reusable workflow that runs this code.
PLUGIN_ROOT = Path(__file__).resolve().parents[4]
PIN_KEY = "spliceVersion"
# Set by splice.py when it hands a command to the pinned release: the installed plugin's version.
INSTALLED_VERSION = "SPLICE_INSTALLED_VERSION"
LANES = ("Not ready", "Ready", "Running", "Needs input", "Merging", "Completed")
RECORD_PREFIX = "splice-record"

DEFAULTS: dict[str, Any] = {
    "schemaVersion": 1,
    "defaultBranch": "main",
    "branchPrefix": "agents/",
    "issueBindingKey": "splice-issue",
    "labels": {
        "intake": "agent-intake",
        "ready": "agent-ready",
        "taken": "agent-taken",
        "queued": "queued-for-ci",
        "fullFailure": "ci-full-failure",
        "runnerFailure": "ci-runner-failure",
        "dependencies": "dependencies",
        "security": "security",
        "learningsDigest": "learnings-digest",
        "learningsCollected": "learnings-collected",
    },
    "project": None,
    "delivery": {
        # GitHub logins whose checkpoint comments and statuses the engine trusts. Empty: the repository owner.
        "trustedAuthors": [],
        # Commit status contexts: <prefix>/queue, <prefix>/slot, <prefix>/premerge.
        "statusPrefix": "splice/delivery",
    },
    # Optional execution profiles: each contract names a tier; the tier fixes the Lead's model and a budget range in
    # AI credits. None turns the Tier/Model/Budget contract fields, the model check and budget tracking off. Shape:
    # {"tiers": {"low": {"model": "...", "effort": null, "budget": {"minimum": 25, "maximum": 200}, "use": "..."}}}
    "executionProfiles": None,
    # Product and technical specs (splice.py specs): the docs root holding the constitution, the root index and the
    # product-specs/ and technical-specs/ trees, and the root domain cross-domain documents declare. A null domain
    # is the repository name in kebab-case.
    "specs": {"root": "docs", "domain": None},
    # The sweep (splice.py clean): an optional project command run for each issue of a done delivery before its
    # worktree and branches are removed, as `<command> <issue> <worktree path> <branch>`; a failure keeps the target.
    "cleanup": {"command": None},
    # Research (splice.py specs): one `<root>/<date>-<slug>/` folder per piece of research, never edited. None turns
    # the research rules off.
    "research": "research",
    "ci": {
        "workflow": ".github/workflows/pr-merge.yml",
        "fullWorkflow": ".github/workflows/preview-release.yml",
        # Other files recognized as the same workflow while it is renamed (see Workflow); empty otherwise.
        "workflowAliases": [],
        "fullWorkflowAliases": [],
        # The CI gate's job as GitHub names it: the caller job `gate` running SPLICE's reusable gate job `CI gate`.
        # The runner of SPLICE's reusable workflows and the seeded jobs: a label, or a list of labels for self-hosted
        # runners. Setup renders it into the seeded workflows; doctor checks every SPLICE call passes it.
        "runsOn": "ubuntu-latest",
        "gateJob": "gate / CI gate",
        "alwaysJobs": ["scope"],
        # The test plan: suite -> {"jobs", "stages" (local, pr, full), "local" command, "narrow" command}, or the
        # earlier job list with fullOnlySuites and localCommands; see docs/ci.md, Test plan.
        "suites": {"checks": ["test"]},
        # Suites that run only in full runs on the default branch, never in the PR fast gate.
        "fullOnlySuites": [],
        # A full run validates the default branch head at most once per this many hours.
        "fullRunIntervalHours": 4,
        "areas": {"docs": [], "full": ["*"]},
        "areaRules": [
            {"area": "full", "paths": [".github/workflows/", ".github/splice/"]},
            {"area": "docs", "paths": ["docs/", "*.md", "LICENSE"]},
        ],
    },
}


class BlockedError(RuntimeError):
    """A precondition failed; nothing was changed on the caller's behalf beyond what is reported."""


class VersionSkewError(BlockedError):
    """This release or the installed plugin cannot run the checkout's pinned SPLICE; the message names who updates."""


def plugin_version() -> str:
    """The version of the running SPLICE: its plugin.json."""
    return str(json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"])


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version)[:3])


def installed_version() -> str:
    """The person's installed plugin version: the one that handed this command to the pinned release
    (`SPLICE_INSTALLED_VERSION`, set by splice.py), else this release's own."""
    return os.environ.get(INSTALLED_VERSION) or plugin_version()


def pin_skew(pinned: object, running: str, installed: str | None = None, *, ci: bool = False) -> str | None:
    """Why SPLICE `running`, handed over by the installed plugin `installed`, cannot work on a checkout pinning
    `pinned`, naming who must update; None when it can.

    A checkout runs exactly its pinned release. A newer installed plugin runs it through splice.py; an older one is
    refused, since its instructions predate the pinned code. In CI the workflow tag must equal the pin.
    """
    installed = installed or running
    if ci:
        if pinned == running:
            return None
        return (
            f"this workflow runs SPLICE {running} but {CONFIG_PATH} pins {pinned or 'no version'}: the repository must "
            f"call SPLICE's workflows at the tag v{pinned} or bump the pin, in one change (splice.py doctor checks it)"
        )
    if not isinstance(pinned, str) or not pinned:
        return f"{CONFIG_PATH} pins no SPLICE version: set the repository up with SPLICE {installed} (splice-setup)"
    if version_key(installed) < version_key(pinned) or version_key(running) < version_key(pinned):
        return (
            f"this checkout pins SPLICE {pinned} and your plugin is {installed}: update your SPLICE plugin to {pinned}"
        )
    if running != pinned:
        return (
            f"this checkout pins SPLICE {pinned} and this is SPLICE {running}: run it through splice.py, which runs "
            "the pinned release"
        )
    return None


def splice_source(root: Path) -> bool:
    """Whether the checkout holds SPLICE's source (SPLICE's own repository, or a fork publishing SPLICE), whose `v*`
    tags other repositories call SPLICE's reusable workflows at."""
    manifest = root / "plugin.json"
    try:
        name = json.loads(manifest.read_text(encoding="utf-8")).get("name") if manifest.is_file() else None
    except (OSError, ValueError):
        return False
    return name == "splice" and (root / "skills/splice-cli/scripts/splice.py").is_file()


def own_source(root: Path) -> bool:
    """Whether the checkout is SPLICE's own source at this running version: SPLICE checking its own changes (its
    tests, spec check and canary CI), whose code is newer than the release its factory pins."""
    manifest, entry = root / "plugin.json", root / "skills/splice-cli/scripts/splice.py"
    try:
        declared = json.loads(manifest.read_text(encoding="utf-8")).get("version") if manifest.is_file() else None
    except (OSError, ValueError):
        return False
    return entry.is_file() and declared == plugin_version()


def check_pin(config: dict[str, Any], root: Path | None = None) -> None:
    """Refuse unless this release is the checkout's pin (`spliceVersion`) and the installed plugin is not older.
    SPLICE's own source checked by its own code (`own_source`) is exempt: the pin governs its factory, not its PRs."""
    if root is not None and own_source(root):
        return
    problem = pin_skew(
        config.get(PIN_KEY), plugin_version(), installed_version(), ci=os.environ.get("GITHUB_ACTIONS") == "true"
    )
    if problem:
        raise VersionSkewError(problem)


@dataclass(frozen=True)
class Workflow:
    """A delivery workflow's identity: its current file plus the files a rename still recognizes as the same workflow.

    Renaming a workflow file takes three steps: list the new path in the aliases (announce), rename the file and swap
    the configured path with that alias (rename), then drop the old path once no run under it matters (retire).
    """

    path: str
    aliases: tuple[str, ...] = ()

    @property
    def file(self) -> str:
        return self.path.rsplit("/", 1)[-1]

    @property
    def paths(self) -> frozenset[str]:
        return frozenset((self.path, *self.aliases))

    def owns(self, path: object) -> bool:
        """Whether a run's `path` (optionally suffixed `@ref`) belongs to this workflow."""
        return isinstance(path, str) and path.split("@", 1)[0] in self.paths


def workflows(config: dict[str, Any]) -> tuple[Workflow, Workflow]:
    """The PR merge workflow and the full (preview release) workflow, as configured."""
    ci = config["ci"]
    return (
        Workflow(str(ci["workflow"]), tuple(str(path) for path in ci.get("workflowAliases") or ())),
        Workflow(str(ci["fullWorkflow"]), tuple(str(path) for path in ci.get("fullWorkflowAliases") or ())),
    )


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, check=False, text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise BlockedError(f"git {args[0]} failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def repo_root(cwd: Path | None = None) -> Path:
    return Path(git("rev-parse", "--show-toplevel", cwd=cwd))


# Maps a repository declares whole: its test plan's suites and areas replace the defaults instead of extending them,
# so a project can rename or drop the default `checks` suite.
WHOLE = frozenset({("ci", "suites"), ("ci", "areas")})


def _merge(base: dict[str, Any], override: dict[str, Any], path: tuple[str, ...] = ()) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        here = (*path, key)
        if isinstance(value, dict) and isinstance(merged.get(key), dict) and here not in WHOLE:
            merged[key] = _merge(merged[key], value, here)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def merged_config(data: dict[str, Any]) -> dict[str, Any]:
    """A repository configuration merged over the defaults, without the pin check."""
    return _merge(DEFAULTS, data)


def load_config(root: Path | None = None, *, required: bool = False) -> dict[str, Any]:
    """Return the repository configuration merged over defaults. `required` (every CLI working on a SPLICE
    repository) also refuses a missing configuration and a SPLICE version other than the repository's pin."""
    root = root if root is not None else repo_root()
    path = root / CONFIG_PATH
    if not path.is_file():
        if required:
            raise BlockedError(f"{CONFIG_PATH} is missing; set the repository up with the splice-setup skill")
        return copy.deepcopy(DEFAULTS)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        raise BlockedError(f"{CONFIG_PATH} must be a JSON object with schemaVersion 1")
    if required:
        check_pin(data, root)
    return _merge(DEFAULTS, data)


def origin_repository(url: str) -> str:
    match = re.fullmatch(
        r"(?:git@github\.com:|ssh://git@github\.com/|https://github\.com/)([\w.-]+/[\w.-]+?)(?:\.git)?/?", url.strip()
    )
    if match is None:
        raise BlockedError("An unambiguous GitHub origin repository is required")
    return match[1]


def repository(cwd: Path | None = None) -> str:
    """owner/name from GitHub Actions, otherwise from the origin remote; never from issue or PR text."""
    value = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if value:
        return value
    return origin_repository(git("remote", "get-url", "origin", cwd=cwd))


def commit(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise BlockedError("An exact lowercase 40-character commit SHA is required")
    return value


def record_marker(key: str) -> str:
    if not re.fullmatch(r"[a-z0-9][a-z0-9:._-]*", key):
        raise BlockedError("Record keys use lowercase letters, digits and : . _ -")
    return f"<!-- {RECORD_PREFIX}:{key} -->"


class Gh:
    """Thin authenticated `gh api` wrapper; failures raise instead of returning partial success."""

    def __init__(self, repo: str) -> None:
        self.repo = repo
        self.owner, self.name = repo.split("/", 1)

    def api(self, path: str, data: dict[str, Any] | None = None, *, method: str | None = None) -> Any:
        args = ["gh", "api", path, "--method", method or ("POST" if data is not None else "GET")]
        if data is not None:
            args += ["--input", "-"]
        result = subprocess.run(
            args,
            input=json.dumps(data) if data is not None else None,
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        if result.returncode:
            detail = (result.stderr or result.stdout).strip().splitlines()[:1]
            raise BlockedError(f"GitHub {path} failed (exit {result.returncode}): {' '.join(detail)}")
        response = json.loads(result.stdout) if result.stdout.strip() else {}
        if isinstance(response, dict) and response.get("errors"):
            raise BlockedError(f"GitHub returned errors for {path}: {response['errors']}")
        return response

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        return dict(self.api("graphql", {"query": query, "variables": variables})["data"])

    def download(self, path: str) -> bytes:
        """A binary `gh api` response, such as an artifact archive."""
        result = subprocess.run(["gh", "api", path], capture_output=True, timeout=120, check=False)
        if result.returncode:
            detail = result.stderr.decode(errors="replace").strip().splitlines()[:1]
            raise BlockedError(f"GitHub {path} failed (exit {result.returncode}): {' '.join(detail)}")
        return result.stdout

    def set_draft(self, number: int, draft: bool) -> None:
        """Mark a PR draft or ready for review with the native `gh pr ready` command."""
        args = ["gh", "pr", "ready", str(number), "--repo", self.repo, *(["--undo"] if draft else [])]
        result = subprocess.run(args, text=True, capture_output=True, timeout=60, check=False)
        if result.returncode:
            state = "draft" if draft else "ready"
            raise BlockedError(f"Marking PR #{number} {state} failed (exit {result.returncode}); state is unconfirmed")

    def comments(self, number: int) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        page = 1
        while True:
            batch = self.api(f"repos/{self.repo}/issues/{number}/comments?per_page=100&page={page}")
            found.extend(batch)
            if len(batch) < 100:
                return found
            page += 1

    def _records(self, number: int, key: str) -> list[dict[str, Any]]:
        marker = record_marker(key)
        return [c for c in self.comments(number) if (c.get("body") or "").startswith(marker + "\n")]

    def read_record(self, number: int, key: str) -> dict[str, Any] | None:
        matches = self._records(number, key)
        if len(matches) > 1:
            raise BlockedError(f"Duplicate {key} records on issue #{number}; reconcile them first")
        if not matches:
            return None
        body = matches[0]["body"]
        match = re.search(r"```json\n(.*)\n```", body, flags=re.DOTALL)
        if match is None:
            raise BlockedError(f"Unreadable {key} record on issue #{number}")
        return dict(json.loads(match[1]))

    def record(self, number: int, key: str, value: dict[str, Any]) -> None:
        """Create or replace one keyed JSON record comment on an issue."""
        body = f"{record_marker(key)}\n```json\n{json.dumps(value, sort_keys=True, indent=2)}\n```\n"
        matches = self._records(number, key)
        if len(matches) > 1:
            raise BlockedError(f"Duplicate {key} records on issue #{number}; reconcile them first")
        if matches:
            self.api(f"repos/{self.repo}/issues/comments/{matches[0]['id']}", {"body": body}, method="PATCH")
        else:
            self.api(f"repos/{self.repo}/issues/{number}/comments", {"body": body})
        if self.read_record(number, key) != json.loads(json.dumps(value)):
            raise BlockedError(f"{key} record on issue #{number} was not confirmed by readback")

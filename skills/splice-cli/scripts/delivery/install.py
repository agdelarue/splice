"""Set up, upgrade or check SPLICE in a target Git repository (`splice.py install`, `splice.py doctor`).

SPLICE's code lives in this plugin. The repository holds only its configuration (with the one SPLICE version pin,
`spliceVersion`), seeded project files and thin workflows calling SPLICE's reusable workflows at the pinned tag.
`install` previews unless --apply; an upgrade bumps the pin and every SPLICE workflow tag together, in one change.
`doctor` reports readiness and keeps this clone's post-checkout hook pointing at this plugin."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from delivery import common as splice_common
from delivery import release
from delivery.contract import DEFAULT_TIERS

PLUGIN_ROOT = splice_common.PLUGIN_ROOT
SKILL = PLUGIN_ROOT / "skills/splice-cli"
TEMPLATE = SKILL / "template"
# The one SPLICE entry point: every skill, SPLICE workflow and this clone's hook runs it.
ENTRY = release.ENTRY

KIT = Path(".github/splice")
CONFIG = splice_common.CONFIG_PATH
PIN = splice_common.PIN_KEY
BLOCK_BEGIN = "<!-- splice:begin"
BLOCK_END = "<!-- splice:end -->"
INSTRUCTIONS = Path(".github/copilot-instructions.md")
HOOK_MARKER = "splice-clean-hook"
WORKFLOWS = Path(".github/workflows")
# What earlier SPLICE versions copied into repositories; SPLICE's code now runs only from the plugin and its reusable
# workflows, so upgrades delete these.
LEGACY = (KIT / "scripts", KIT / "hooks", KIT / "VERSION", KIT / "README.md", KIT / "full-ci-failure.md")
LEGACY_SCRIPTS = ".github/splice/scripts/"


def hook_wrapper(entry: Path) -> str:
    """This clone's .git/hooks/post-checkout (never committed): chains post-checkout.legacy, then on linked-worktree
    creation starts the primary checkout's delivery sweep (`splice.py clean --apply`) detached in the background. It
    never fails or delays the checkout. `entry` is this plugin's splice.py; doctor rewrites it when the plugin moves."""
    quoted = "'" + str(entry).replace("'", "'\\''") + "'"
    return f"""#!/bin/sh
# {HOOK_MARKER}: written for this clone by SPLICE's `splice.py doctor`, which keeps the path below current.
entry={quoted}
status=0
legacy="$(dirname "$0")/post-checkout.legacy"
if [ -x "$legacy" ]; then
    "$legacy" "$@"
    status=$?
fi

# Only a branch checkout from the all-zero ref, which is how `git worktree add` creates a worktree.
case "$1" in
    "" | *[!0]*) exit "$status" ;;
esac
[ "$3" = 1 ] || exit "$status"

(
    git_dir=$(git rev-parse --path-format=absolute --git-dir) || exit 0
    common=$(git rev-parse --path-format=absolute --git-common-dir) || exit 0
    [ "$git_dir" != "$common" ] || exit 0
    [ "$(basename "$common")" = .git ] || exit 0
    primary=$(dirname "$common")
    [ -f "$entry" ] || exit 0
    command -v python3 >/dev/null 2>&1 || exit 0
    unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY \\
        GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_PREFIX GIT_CONFIG_PARAMETERS
    log="$common/splice-clean.log"
    if [ -f "$log" ] && [ "$(wc -c <"$log")" -gt 1048576 ]; then
        mv -f "$log" "$log.1"
    fi
    detach=
    if command -v setsid >/dev/null 2>&1; then
        detach=setsid
    fi
    cd "$primary" || exit 0
    # shellcheck disable=SC2016
    nohup $detach sh -c 'printf "== %s delivery sweep (worktree created)\\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
exec python3 "$1" clean --apply' sh "$entry" >>"$log" 2>&1 </dev/null &
) >/dev/null 2>&1 </dev/null

exit "$status"
"""


# The spec indexes setup seeds under the configured docs root (`specs.root`, written here as `docs/`).
SPEC_INDEXES = (
    Path("docs/README.md"),
    Path("docs/product-specs/README.md"),
    Path("docs/technical-specs/README.md"),
)
# The research rules' root README, under the configured research root (`research`, written here as `research/`).
RESEARCH_README = Path("research/README.md")
PR_MERGE = WORKFLOWS / "pr-merge.yml"
PREVIEW_RELEASE = WORKFLOWS / "preview-release.yml"
CONTRACT_FORM = Path(".github/ISSUE_TEMPLATE/contract.yml")
UPKEEP = (WORKFLOWS / "dependency-dashboard.yml", Path(".github/renovate.json"))
# SPLICE core files in the repository: the lifecycle CLIs depend on their exact format, so install and every upgrade
# write them as this version's, and doctor flags any local edit. Project rules belong in the project's instructions.
CORE = (CONTRACT_FORM,)
# Seeded files are written only when absent and are then the repository's; an upgrade only moves the SPLICE pin and
# the tags its workflows call SPLICE at.
SEEDED = (
    CONFIG,
    PR_MERGE,
    PREVIEW_RELEASE,
    WORKFLOWS / "preview-release-check.yml",
    WORKFLOWS / "preview-release-bless.yml",
    WORKFLOWS / "dependency-dashboard.yml",
    Path(".github/renovate.json"),
    WORKFLOWS / "learnings-digest.yml",
    Path(".github/pull_request_template.md"),
    Path(".github/copilot/settings.json"),
    *SPEC_INDEXES,
    RESEARCH_README,
)
# Seeded files earlier versions installed under another name; they are yours, so upgrades only point them out.
SUPERSEDED = {
    WORKFLOWS / "nightly.yml": str(PREVIEW_RELEASE),
    WORKFLOWS / "release.yml": str(WORKFLOWS / "preview-release-bless.yml"),
    WORKFLOWS / "ci.yml": str(PR_MERGE),
    WORKFLOWS / "full-ci.yml": str(PREVIEW_RELEASE),
    WORKFLOWS / "full-ci-failure.yml": str(WORKFLOWS / "preview-release-check.yml"),
    WORKFLOWS / "bless.yml": str(WORKFLOWS / "preview-release-bless.yml"),
    Path(".github/ISSUE_TEMPLATE/work.yml"): str(CONTRACT_FORM),
}
# Starting budget ranges in AI credits per tier; the Assistant sizes each contract's Budget within its tier's range.
TIER_USES = {
    "low": (None, "Wording, guidance and small changes"),
    "medium": (None, "Features and fixes; the usual default"),
    "high": ("high", "Key decisions, hard problems, every hitl- contract and anything you ask to be high"),
}
TIER_DEFAULTS = {name: (effort, *DEFAULT_TIERS[name], use) for name, (effort, use) in TIER_USES.items()}
DEFAULT_LABELS = {
    "intake": "agent-intake",
    "ready": "agent-ready",
    "taken": "agent-taken",
    "queued": "queued-for-ci",
    "fullFailure": "ci-full-failure",
}
# The delivery engine validates the PR CI run name, and the preview release calls the PR merge workflow with `suites`.
CI_RUN_NAME = "format('#{0} · PR {1} · {2}/{3}'"
GATE_NAME = "CI gate"


def splice_calls(text: str, repository: str) -> list[tuple[str, str]]:
    """(reusable workflow file, ref) for each job in a workflow that calls one of SPLICE's reusable workflows."""
    pattern = rf"(?m)^\s*uses:\s*[\"']?{re.escape(repository)}/\.github/workflows/([\w.-]+)@([\w.-]+)"
    return re.findall(pattern, text)


def calling_job(text: str, reusable: str) -> str | None:
    """The id of the job that calls SPLICE's `reusable` workflow, from the job keys preceding its `uses:`."""
    index = text.find(f"/.github/workflows/{reusable}@")
    if index == -1:
        return None
    jobs = re.findall(r"(?m)^  ([\w-]+):\s*$", text[:index])
    return jobs[-1] if jobs else None


def ci_problems(text: str, config: dict[str, Any] | None = None) -> list[str]:
    """What an existing PR merge workflow lacks for this SPLICE version; empty when it is compatible."""
    problems = []
    if "/.github/workflows/splice-scope.yml@" not in text:
        problems.append("the `scope` job calling SPLICE's splice-scope.yml")
    gate = calling_job(text, "splice-gate.yml")
    if gate is None or "toJSON(needs)" not in text:
        problems.append("the gate job calling SPLICE's splice-gate.yml with `needs: ${{ toJSON(needs) }}`")
    elif config is not None:
        configured = str(((config.get("ci") or {}).get("gateJob")) or "")
        if configured != f"{gate} / {GATE_NAME}":
            problems.append(f"ci.gateJob {configured!r} in {CONFIG} naming its gate check {gate} / {GATE_NAME!r}")
    if CI_RUN_NAME not in text:
        problems.append("the run-name `#<issue> · PR <pr> · <head>/<base>` the queue step validates")
    if not re.search(r"(?m)^\s+suites:\s*$", text):
        problems.append("the workflow_call `suites` input full CI passes")
    return problems


def full_problems(text: str) -> list[str]:
    """What an existing Preview Release workflow lacks for this SPLICE version; empty when it is compatible."""
    problems = []
    if "/.github/workflows/splice-full-select.yml@" not in text:
        problems.append("the `select` job calling SPLICE's splice-full-select.yml")
    elif not re.search(r"(?m)^\s+actions:\s*write\s*(#.*)?$", text):
        problems.append(
            "`actions: write` on its select job, so a run with nothing to test cancels itself instead of ending green"
        )
    if "/.github/workflows/splice-preview-tag.yml@" not in text:
        problems.append("the `tag-preview` job calling SPLICE's splice-preview-tag.yml")
    return problems


def core_content(path: Path) -> str:
    """This SPLICE version's content of a core file."""
    return (TEMPLATE / path).read_text(encoding="utf-8")


def core_status(root: Path, path: Path) -> tuple[bool, str]:
    """A core file equals this SPLICE version's: missing or locally edited fails, naming the fix."""
    current = root / path
    if not current.is_file():
        return False, f"{path} is missing: run splice.py install --apply to restore SPLICE core"
    if read(current) != core_content(path):
        return False, (
            f"{path} differs from SPLICE {splice_common.plugin_version()}'s (a local edit, or not yet upgraded): "
            "run splice.py install --apply to restore it; keep project-specific rules in your own instructions"
        )
    return True, f"SPLICE {splice_common.plugin_version()} core"


def legacy_paths(root: Path) -> list[str]:
    """Copies of SPLICE code earlier versions left in the repository, and workflows still running them."""
    found = [str(path) for path in LEGACY if (root / path).exists()]
    found += [str(path.relative_to(root)) for path in workflow_files(root) if LEGACY_SCRIPTS in read(path)]
    return found


def workflow_files(root: Path) -> list[Path]:
    folder = root / WORKFLOWS
    return sorted(path for path in folder.glob("*.y*ml") if path.is_file()) if folder.is_dir() else []


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def research_root(target: Path) -> str | None:
    """The research root: the existing config's `research`, else `research`; None when the rules are off."""
    value = existing_config(target).get("research", "research")
    return str(value).rstrip("/") if value else None


def spec_index(text: str) -> bool:
    """Whether a root index already follows the spec schema (frontmatter declaring `type: index`)."""
    head = text.split("\n---", 1)[0] if text.startswith("---\n") else ""
    return re.search(r"(?m)^type:\s*index\s*$", head) is not None


class InstallError(RuntimeError):
    """The target cannot be installed safely."""


def git(target: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(["git", "-C", str(target), *args], capture_output=True, text=True, timeout=60, check=False)
    if check and result.returncode:
        raise InstallError(f"git {args[0]} failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip() if result.returncode == 0 else ""


def plugin_manifest() -> dict[str, Any]:
    return dict(json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8")))


def plugin_repository() -> str:
    url = str(plugin_manifest().get("repository", ""))
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?", url)
    if match is None:
        raise InstallError("plugin.json repository must be a https://github.com/owner/repo URL")
    return match[1]


def check_target(target: Path) -> Path:
    """The checkout's root: the primary checkout, or a Lead's worktree, where a SPLICE upgrade moves that branch's pin.
    Hooks are shared by every worktree of a clone, so doctor writes the same hook from either."""
    root = Path(git(target, "rev-parse", "--show-toplevel")).resolve()
    if root != target.resolve():
        raise InstallError(f"--target must be the repository root ({root})")
    return root


def default_branch(target: Path) -> str:
    head = git(target, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
    if head.startswith("origin/"):
        return head.removeprefix("origin/")
    return git(target, "branch", "--show-current", check=False) or "main"


def trusted_author() -> str:
    """The authenticated GitHub login as a JSON string list item, or nothing when unavailable."""
    try:
        result = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    login = result.stdout.strip()
    return json.dumps(login) if result.returncode == 0 and re.fullmatch(r"[A-Za-z0-9-]+", login) else ""


def _steps(*lines: str) -> str:
    return "\n".join(f"      {line}" for line in lines)


def detect_tests(target: Path) -> tuple[str, str, str]:
    """(kind, CI setup steps, test command) inferred from the repository's own tooling."""
    package = target / "package.json"
    if package.is_file():
        scripts = json.loads(package.read_text(encoding="utf-8")).get("scripts", {})
        if "test" in scripts and "no test specified" not in scripts["test"]:
            node = ("- uses: actions/setup-node@v4", "  with:", "    node-version: lts/*")
            if (target / "pnpm-lock.yaml").is_file():
                return (
                    "pnpm",
                    _steps("- uses: pnpm/action-setup@v4", *node, "- run: pnpm install --frozen-lockfile"),
                    "pnpm test",
                )
            if (target / "yarn.lock").is_file():
                return "yarn", _steps(*node, "- run: yarn install --frozen-lockfile"), "yarn test"
            install = "npm ci" if (target / "package-lock.json").is_file() else "npm install"
            return "npm", _steps(*node, f"- run: {install}"), "npm test"
    if (target / "uv.lock").is_file():
        return "uv", _steps("- uses: astral-sh/setup-uv@v6", "- run: uv sync --all-extras --dev"), "uv run pytest"
    if (target / "go.mod").is_file():
        return "go", _steps("- uses: actions/setup-go@v5", "  with:", "    go-version-file: go.mod"), "go test ./..."
    if (target / "Cargo.toml").is_file():
        return "cargo", "", "cargo test --all-targets"
    makefile = target / "Makefile"
    if makefile.is_file() and re.search(r"(?m)^test\s*:", makefile.read_text(encoding="utf-8", errors="replace")):
        return "make", "", "make test"
    placeholder = 'echo "Set the test command in .github/workflows/pr-merge.yml (job: test)" && exit 1'
    return "none", "", placeholder


def existing_config(target: Path) -> dict[str, Any]:
    path = target / CONFIG
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def spec_settings(target: Path) -> tuple[str, str]:
    """The docs root and root domain: the existing config's, else `docs` and the repository name in kebab-case."""
    specs = existing_config(target).get("specs") or {}
    root = str(specs.get("root") or "docs").rstrip("/")
    domain = specs.get("domain")
    if not domain:
        url = git(target, "remote", "get-url", "origin", check=False)
        name = re.sub(r"\.git$", "", re.split(r"[/:]", url.rstrip("/"))[-1]) if url else target.name
        domain = "-".join(re.findall(r"[a-z0-9]+", name.lower()))
    return root, domain if re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", str(domain)) else "project"


def render(text: str, values: dict[str, str]) -> str:
    if values.get("TEST_SETUP", "") == "":
        text = text.replace("{{TEST_SETUP}}\n", "")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    leftover = re.findall(r"\{\{[A-Z_]+\}\}", text)
    if leftover:
        raise InstallError(f"Unrendered template placeholders: {sorted(set(leftover))}")
    return text


def upsert_block(existing: str, block: str) -> str:
    begin, end = existing.find(BLOCK_BEGIN), existing.find(BLOCK_END)
    if (begin == -1) != (end == -1) or (begin != -1 and end < begin):
        raise InstallError(f"{INSTRUCTIONS} has an unbalanced splice block; repair it manually")
    if begin == -1:
        if not existing or existing.endswith("\n\n"):
            return existing + block
        return existing + ("\n" if existing.endswith("\n") else "\n\n") + block
    return existing[:begin] + block.rstrip("\n") + existing[end + len(BLOCK_END) :]


def execution_profiles(spec: str | None) -> dict[str, Any] | None:
    """`low=MODEL,medium=MODEL,high=MODEL` as the config's executionProfiles; None leaves profiles off."""
    if not spec:
        return None
    models: dict[str, str] = {}
    for part in spec.split(","):
        tier, _, model = part.partition("=")
        tier, model = tier.strip(), model.strip()
        if tier not in TIER_DEFAULTS or not model or tier in models:
            raise InstallError(f"--execution-profiles takes low=MODEL,medium=MODEL,high=MODEL, not {spec!r}")
        models[tier] = model
    missing = [tier for tier in TIER_DEFAULTS if tier not in models]
    if missing:
        raise InstallError(f"--execution-profiles needs a model for {', '.join(missing)}")
    return {
        "tiers": {
            tier: {"model": models[tier], "effort": effort, "budget": {"minimum": low, "maximum": high}, "use": use}
            for tier, (effort, low, high, use) in TIER_DEFAULTS.items()
        }
    }


def pinned(config_text: str) -> str | None:
    match = re.search(rf'"{PIN}"\s*:\s*"([^"]*)"', config_text)
    return match[1] if match else None


def with_pin(config_text: str, version: str) -> str:
    """The configuration text with `spliceVersion` set to `version`, keeping the rest of the file as written."""
    if pinned(config_text) is not None:
        return re.sub(rf'("{PIN}"\s*:\s*)"[^"]*"', lambda match: f'{match[1]}"{version}"', config_text, count=1)
    return re.sub(r"\{\n?", lambda match: f'{{\n  "{PIN}": "{version}",\n', config_text, count=1)


def with_tags(text: str, repository: str, version: str) -> str:
    """A workflow with every call of SPLICE's reusable workflows moved to the tag v`version`."""
    pattern = rf"({re.escape(repository)}/\.github/workflows/[\w.-]+)@[\w.-]+"
    return re.sub(pattern, lambda match: f"{match[1]}@v{version}", text)


def plan_files(target: Path, values: dict[str, str], *, profiles: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    version, repository = values["SPLICE_VERSION"], values["PLUGIN_REPOSITORY"]
    config_path = target / CONFIG
    if config_path.is_file():
        current_pin = pinned(config_path.read_text(encoding="utf-8"))
        if current_pin and splice_common.version_key(current_pin) > splice_common.version_key(version):
            raise InstallError(
                f"this checkout pins SPLICE {current_pin}, newer than your plugin {version}: update your SPLICE "
                f"plugin to {current_pin}; install never moves the pin back"
            )
    spec_root, _domain = spec_settings(target)
    research = research_root(target)
    for path in SEEDED:
        if path == RESEARCH_README and research is None:
            continue
        content = render((TEMPLATE / path).read_text(encoding="utf-8"), values)
        if path in SPEC_INDEXES:
            shown = Path(spec_root) / path.relative_to("docs")
        elif path == RESEARCH_README:
            shown = Path(str(research)) / "README.md"
        else:
            shown = path
        current = target / shown
        state = "keep" if current.exists() else "create"
        action: dict[str, Any] = {"path": str(shown), "kind": "seeded", "action": state, "content": content}
        notes = []
        text = read(current)
        if state == "keep" and path == CONFIG:
            updated = with_pin(text, version)
            if updated != text:
                action.update(kind="pin", action="update", content=updated)
                notes.append(f"pins SPLICE {version} (was {pinned(text) or 'unpinned'})")
            existing = json.loads(text)
            if not (existing.get("delivery") or {}).get("trustedAuthors"):
                notes.append(
                    "config.json has no delivery.trustedAuthors: add the gh logins that run the lifecycle CLIs "
                    "(otherwise only the repository owner is trusted)"
                )
            if "specs" not in ((existing.get("ci") or {}).get("suites") or {}):
                notes.append(
                    'config.json has no specs suite: add the template\'s "specs" suite, its "specs" area and the '
                    '"docs/" area rule, so docs changes run the Spec check'
                )
            if profiles and not existing.get("executionProfiles"):
                notes.append(
                    "config.json has no executionProfiles: add the rendered block from --execution-profiles "
                    f"({json.dumps(profiles)})"
                )
        if state == "keep" and path in {PR_MERGE, PREVIEW_RELEASE}:
            config = existing_config(target)
            problems = ci_problems(text, config) if path == PR_MERGE else full_problems(text)
            if problems:
                notes.append(f"existing {shown.name} lacks {'; '.join(problems)}: adopt them from the template")
            if path == PR_MERGE and "/.github/workflows/splice-specs.yml@" not in text:
                notes.append("add the template's Spec check job (`specs`, calling splice-specs.yml) and its gate need")
        if state == "keep" and LEGACY_SCRIPTS in text:
            notes.append(
                f"runs {LEGACY_SCRIPTS}, which this upgrade removes: replace those steps with the template's calls of "
                "SPLICE's reusable workflows, in this same change"
            )
        if state == "keep" and path == SPEC_INDEXES[0] and not spec_index(text):
            notes.append(
                f"{shown} is not a spec index yet: the spec check skips index coverage until you convert it "
                "(frontmatter with type: index and the root domain, one line per tree index; see the "
                "splice-spec-authoring skill) when you adopt specs"
            )
        if notes:
            action["note"] = "; ".join(notes)
        actions.append(action)
    for path in CORE:
        content = core_content(path)
        current_text = read(target / path)
        state = "unchanged" if current_text == content else ("update" if (target / path).exists() else "create")
        action = {"path": str(path), "kind": "core", "action": state, "content": content}
        if state == "update":
            action["note"] = (
                f"SPLICE core: replaced with SPLICE {version}'s; keep project-specific rules in your own instructions"
            )
        actions.append(action)
    seeded = {str(action["path"]) for action in actions}
    for path in workflow_files(target):
        relative = str(path.relative_to(target))
        text = read(path)
        updated = with_tags(text, repository, version)
        if updated == text:
            continue
        action = {"path": relative, "kind": "pin", "action": "update", "content": updated}
        action["note"] = f"calls SPLICE's reusable workflows at v{version}"
        replaced = next((item for item in actions if item["path"] == relative), None)
        if replaced is not None and relative in seeded:
            replaced.update(kind="pin", action="update", content=updated)
            replaced["note"] = "; ".join(filter(None, (replaced.get("note"), action["note"])))
        else:
            actions.append(action)
    for path in LEGACY:
        if (target / path).exists():
            note = "SPLICE's code now runs from the plugin and its reusable workflows"
            actions.append({"path": str(path), "kind": "legacy", "action": "remove", "content": "", "note": note})
    for path, successor in SUPERSEDED.items():
        # An earlier SPLICE workflow names SPLICE; a project's own workflow of the same name is not flagged.
        if (target / path).exists() and (path.parent != WORKFLOWS or "splice" in read(target / path).lower()):
            note = f"superseded by {successor}; remove it once you have adopted the new file"
            actions.append({"path": str(path), "kind": "seeded", "action": "keep", "content": "", "note": note})
    block = (TEMPLATE / "copilot-instructions.block.md").read_text(encoding="utf-8")
    current_text = read(target / INSTRUCTIONS)
    updated = upsert_block(current_text, block)
    state = "unchanged" if updated == current_text else ("update" if current_text else "create")
    actions.append({"path": str(INSTRUCTIONS), "kind": "block", "action": state, "content": updated})
    return actions


def apply_files(target: Path, actions: list[dict[str, Any]]) -> None:
    for action in actions:
        path = target / action["path"]
        if action["action"] == "remove":
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
            continue
        if action["action"] not in {"create", "update"}:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(action["content"], encoding="utf-8")


def install(
    target: Path,
    *,
    apply: bool,
    branch: str | None,
    test_command: str | None,
    profiles_spec: str | None = None,
) -> int:
    root = check_target(target)
    profiles = execution_profiles(profiles_spec)
    kind, setup, command = detect_tests(root)
    runner = runner_setting(existing_config(root))
    values = {
        "DEFAULT_BRANCH": branch or default_branch(root),
        "SPEC_DOMAIN": spec_settings(root)[1],
        "TRUSTED_AUTHORS": trusted_author(),
        "PLUGIN_REPOSITORY": plugin_repository(),
        "SPLICE_VERSION": splice_common.plugin_version(),
        "TEST_SETUP": setup,
        # A JSON string is a valid YAML double-quoted scalar, so any command renders safely.
        "TEST_COMMAND": json.dumps(test_command or command),
        "RUNS_ON_CONFIG": json.dumps(runner),
        # A reusable workflow's `runs-on` input is a string: a label, or a JSON list of labels.
        "RUNS_ON": runner_input(runner),
        "RUNS_ON_JOB": json.dumps(runner),
        # The test plan's first suite: the detected (or given) test command also runs locally before proof.
        "CHECKS_SUITE": json.dumps(
            {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": test_command or command}
            if test_command or kind != "none"
            else {"jobs": ["test"], "stages": ["pr", "full"]}
        ),
        "EXECUTION_PROFILES": json.dumps(profiles, indent=2).replace("\n", "\n  ") if profiles else "null",
    }
    actions = plan_files(root, values, profiles=profiles)
    if apply:
        apply_files(root, actions)
    for action in actions:
        shown = {key: value for key, value in action.items() if key != "content"}
        print(json.dumps({**shown, "applied": apply and action["action"] in {"create", "update", "remove"}}))
    print(
        json.dumps(
            {
                "summary": "applied" if apply else "preview (rerun with --apply)",
                "spliceVersion": values["SPLICE_VERSION"],
                "defaultBranch": values["DEFAULT_BRANCH"],
                "tests": kind,
                "testCommand": test_command or command,
            }
        )
    )
    return 0


def runner_setting(config: dict[str, Any]) -> str | list[str]:
    """The configured runner (`ci.runsOn`): a label or a list of labels; ubuntu-latest by default."""
    value = (config.get("ci") or {}).get("runsOn", "ubuntu-latest")
    if isinstance(value, str) and value.strip():
        return value
    if isinstance(value, list) and value and all(isinstance(label, str) and label for label in value):
        return list(value)
    raise InstallError('ci.runsOn must be a runner label or a list of labels, such as ["self-hosted", "linux"]')


def runner_input(runner: str | list[str]) -> str:
    """The `runs-on` input value of a call of SPLICE's reusable workflows, as a YAML scalar."""
    return json.dumps(runner) if isinstance(runner, str) else "'" + json.dumps(runner) + "'"


def runner_problems(root: Path, runner: str | list[str], repository: str) -> list[str]:
    """Calls of SPLICE's reusable workflows whose `runs-on` input is not the configured runner."""
    from delivery import plan

    problems = []
    for path in workflow_files(root):
        text = read(path)
        jobs = plan._blocks(plan._blocks(text.splitlines(), 0).get("jobs", [])[1:], 2)
        for job, body in jobs.items():
            joined = "\n".join(body)
            if f"{repository}/.github/workflows/splice-" not in joined:
                continue
            match = re.search(r"(?m)^ {6}runs-on:\s*(.+?)\s*$", joined)
            raw = match.group(1).strip().strip("'\"") if match else "ubuntu-latest"
            try:
                value: object = json.loads(raw) if raw.startswith("[") else raw
            except ValueError:
                value = raw
            if value != runner:
                problems.append(f"{path.name} job {job} runs on {raw}")
    return problems


def test_plan_status(root: Path, config: dict[str, Any], pr_workflow: str) -> tuple[bool, str]:
    """The test plan (ci.suites with their stages): valid, at least one suite run locally before proof, every job the
    gate depends on in a suite, and every narrowing command present. `splice.py plan --propose` drafts one."""
    from delivery import plan
    from delivery.ci import CiConfig

    if not (config.get("ci") or {}).get("suites"):
        return False, "ci.suites is missing: declare the test plan (splice.py plan --propose drafts one)"
    try:
        ci = CiConfig(splice_common.merged_config(config))
    except (splice_common.BlockedError, KeyError, TypeError, ValueError) as error:
        return False, f"invalid: {error}"
    problems = []
    if not ci.local_suites:
        problems.append("no suite runs locally: give the suites a Lead runs before proof a local stage and command")
    gate = calling_job(pr_workflow, "splice-gate.yml")
    if gate is not None:
        jobs = plan._blocks(plan._blocks(pr_workflow.splitlines(), 0).get("jobs", [])[1:], 2)
        stray = sorted(set(plan._list(jobs.get(gate, []), "needs")) - set(ci.all_jobs))
        if stray:
            problems.append(f"gate jobs in no suite: {', '.join(stray)}")
    problems += plan.narrow_problems(ci, root)
    if problems:
        return False, "; ".join(problems) + " (splice.py plan --propose drafts a plan from your workflows)"
    stages = {stage: [n for n, s in ci.plan.items() if stage in s.stages] for stage in ("local", "pr", "full")}
    return True, "; ".join(f"{stage}: {', '.join(names) or 'none'}" for stage, names in stages.items())


def wiring_checks(root: Path, config: dict[str, Any], pr_workflow: str) -> list[tuple[str, bool, str]]:
    """How the PR Merge workflow wires the test plan: gate-needs, scope-control, candidate-checkout and
    plan-references (see delivery.wiring)."""
    from delivery import wiring
    from delivery.ci import CiConfig

    names = ("gate-needs", "scope-control", "candidate-checkout", "plan-references")
    try:
        ci = CiConfig(splice_common.merged_config(config))
    except (splice_common.BlockedError, KeyError, TypeError, ValueError):
        return [(name, False, "needs a valid test plan first (see test-plan)") for name in names]
    return [
        ("gate-needs", *wiring.gate_needs(ci, pr_workflow)),
        ("scope-control", *wiring.scope_control(ci, pr_workflow)),
        ("candidate-checkout", *wiring.candidate_checkout(ci, pr_workflow)),
        ("plan-references", *wiring.plan_references(ci, pr_workflow, root)),
    ]


def required_check_status(root: Path, config: dict[str, Any]) -> tuple[bool, str]:
    """The default branch requires exactly ci.gateJob, read from its active rulesets and classic protection."""
    from delivery import wiring

    view = wiring.gh_json("repo", "view", "--json", "nameWithOwner", cwd=root)
    if not isinstance(view, dict):
        return False, "the repository is unreadable through gh"
    gate = str((config.get("ci") or {}).get("gateJob") or splice_common.DEFAULTS["ci"]["gateJob"])
    branch = str(config.get("defaultBranch") or splice_common.DEFAULTS["defaultBranch"])
    return wiring.required_check(gate, wiring.required_checks(view["nameWithOwner"], branch, cwd=root))


def cleanup_status(root: Path, config: dict[str, Any]) -> tuple[bool, str]:
    """The optional project cleanup command the sweep runs for each done issue: when named, its program exists."""
    command = (config.get("cleanup") or {}).get("command")
    if command is None:
        return True, "no project cleanup command (optional)"
    if not isinstance(command, str) or not command.strip():
        return False, "cleanup.command must be a shell command or null"
    program = shlex.split(command)[0]
    found = (root / program).exists() if "/" in program else shutil.which(program) is not None
    return (True, f"runs `{command} <issue> <worktree> <branch>`") if found else (False, f"`{program}` not found")


def pin_status(pin: object, installed: str) -> tuple[bool, str]:
    """The version-pin check: the installed plugin against the checkout's pin."""
    if not isinstance(pin, str) or not pin:
        return False, f"{CONFIG} pins no SPLICE version: run splice.py install"
    if splice_common.version_key(installed) < splice_common.version_key(pin):
        return False, f"this repository pins SPLICE {pin} and your plugin is {installed}: update your SPLICE plugin"
    if installed != pin:
        return True, (
            f"this repository runs SPLICE {pin}; your plugin {installed} runs it through splice.py. Upgrading the "
            "repository is a dependency upgrade the Dependency Dashboard lists"
        )
    return True, f"SPLICE {pin}, matching your plugin"


def git_hook(root: Path) -> tuple[bool, str]:
    """Write or refresh this clone's post-checkout hook so it runs this plugin's splice.py; (ok, detail)."""
    hooks = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    hook, legacy = hooks / "post-checkout", hooks / "post-checkout.legacy"
    # The person's installed splice.py, also when a newer plugin handed this doctor to the checkout's pinned release.
    entry = Path(os.environ.get(release.INSTALLED_ENTRY) or ENTRY)
    wanted = hook_wrapper(entry)
    current = read(hook)
    if current == wanted:
        return True, f"current: runs {entry}"
    if hook.exists() and HOOK_MARKER not in current:
        if legacy.exists():
            return False, f"{hook} and {legacy} both exist; chain them by hand, then rerun doctor"
        shutil.move(hook, legacy)
    state = "refreshed" if HOOK_MARKER in current else "written"
    hooks.mkdir(parents=True, exist_ok=True)
    hook.write_text(wanted, encoding="utf-8")
    hook.chmod(0o755)
    return True, f"{state}: runs {entry}"


def doctor(target: Path) -> int:
    """Readiness report for a SPLICE repository; it writes only this clone's (uncommitted) post-checkout hook."""
    root = check_target(target)
    checks: list[tuple[str, bool, str]] = []
    if not (root / CONFIG).is_file():
        auth = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=30, check=False)
        checks.append(("installed", False, f"SPLICE is not set up: no {CONFIG}; run the setup steps"))
        checks.append(
            ("gh-auth", auth.returncode == 0, "authenticated" if auth.returncode == 0 else "run gh auth login")
        )
        for name, passed, detail in checks:
            print(json.dumps({"check": name, "ok": passed, "detail": detail}))
        return 1
    config: dict[str, Any] = {}
    try:
        config = json.loads((root / CONFIG).read_text(encoding="utf-8"))
        checks.append(("config", config.get("schemaVersion") == 1, str(CONFIG)))
    except (OSError, ValueError) as error:
        checks.append(("config", False, f"unreadable: {error}"))
    installed, pin = splice_common.installed_version(), config.get(PIN)
    checks.append(("version-pin", *pin_status(pin, installed)))
    repository = plugin_repository()
    calls = [
        (str(path.relative_to(root)), reusable, ref)
        for path in workflow_files(root)
        for reusable, ref in splice_calls(read(path), repository)
    ]
    off = sorted({f"{path} calls {reusable}@{ref}" for path, reusable, ref in calls if ref != f"v{pin}"})
    if not calls:
        checks.append(("workflow-tags", False, f"no workflow calls SPLICE's reusable workflows ({repository})"))
    else:
        checks.append(
            (
                "workflow-tags",
                not off,
                f"every SPLICE workflow call is at v{pin}"
                if not off
                else f"not at the pin v{pin}: {', '.join(off)}; move the pin and these tags together (splice.py "
                "install --apply)",
            )
        )
    legacy = legacy_paths(root)
    checks.append(
        (
            "legacy-kit",
            not legacy,
            "no SPLICE code copied into the repository"
            if not legacy
            else f"earlier SPLICE copies or workflows running them: {', '.join(legacy)}; splice.py install --apply "
            "removes the copies and names the workflow steps to replace",
        )
    )
    ci = root / str((config.get("ci") or {}).get("workflow") or PR_MERGE)
    problems = ci_problems(read(ci), config) if ci.is_file() else ["the whole workflow"]
    checks.append(("pr-workflow", not problems, "compatible" if not problems else f"lacks {'; '.join(problems)}"))
    full = root / str((config.get("ci") or {}).get("fullWorkflow") or PREVIEW_RELEASE)
    problems = full_problems(read(full)) if full.is_file() else ["the whole workflow"]
    checks.append(
        ("preview-release-workflow", not problems, "compatible" if not problems else f"lacks {'; '.join(problems)}")
    )
    try:
        runner = runner_setting(config)
        stray = runner_problems(root, runner, repository)
        checks.append(
            (
                "workflow-runners",
                not stray,
                f"SPLICE jobs run on {json.dumps(runner)}"
                if not stray
                else f"not the configured runner {json.dumps(runner)} (ci.runsOn): {', '.join(stray)}",
            )
        )
    except InstallError as error:
        checks.append(("workflow-runners", False, str(error)))
    checks.append(("test-plan", *test_plan_status(root, config, read(ci))))
    checks += wiring_checks(root, config, read(ci))
    checks.append(("cleanup", *cleanup_status(root, config)))
    authors = (config.get("delivery") or {}).get("trustedAuthors") or []
    checks.append(
        (
            "trusted-authors",
            bool(authors),
            ", ".join(authors) if authors else "delivery.trustedAuthors is empty: add the gh logins that run the CLIs",
        )
    )
    tiers = (config.get("executionProfiles") or {}).get("tiers") or {}
    if not tiers:
        checks.append(("tiers", True, "default tiers: low, medium, high"))
    elif "high" in tiers:
        checks.append(("tiers", True, ", ".join(tiers)))
    else:
        checks.append(("tiers", False, "executionProfiles.tiers has no `high`: every hitl- contract is Tier high"))
    print(
        json.dumps(
            {
                "recommendation": "execution-profiles",
                "enabled": bool(tiers),
                "detail": ", ".join(f"{name}: {tier.get('model')}" for name, tier in tiers.items())
                if tiers
                else "off: no model per tier (Tier and Budget still apply); rerun install with --execution-profiles",
            }
        )
    )
    missing = [str(path) for path in UPKEEP if not (root / path).is_file()]
    checks.append(
        ("dependency-upkeep", not missing, "dashboard seeded" if not missing else f"missing {', '.join(missing)}")
    )
    spec_root = spec_settings(root)[0]
    gaps = [
        str(Path(spec_root) / path.relative_to("docs"))
        for path in SPEC_INDEXES
        if not (root / spec_root / path.relative_to("docs")).is_file()
    ]
    if "/.github/workflows/splice-specs.yml@" not in read(ci):
        gaps.append(f"the Spec check job in {ci.relative_to(root)}")
    checks.append(("specs", not gaps, "indexes and Spec check present" if not gaps else f"missing {', '.join(gaps)}"))
    checks.append(("contract-form", *core_status(root, CONTRACT_FORM)))
    block = BLOCK_BEGIN in read(root / INSTRUCTIONS)
    checks.append(("instructions", block, "managed block present" if block else "block missing"))
    project = config.get("project")
    has_project = isinstance(project, dict) and bool(project.get("id")) and "statusField" in project
    checks.append(("project", has_project, "configured" if has_project else "not configured (lanes unavailable)"))
    checks.append(("git-hook", *git_hook(root)))
    auth = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=30, check=False)
    checks.append(("gh-auth", auth.returncode == 0, "authenticated" if auth.returncode == 0 else "run gh auth login"))
    if auth.returncode == 0:
        labels = subprocess.run(
            ["gh", "label", "list", "--limit", "200", "--json", "name"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        configured = config.get("labels") or {}
        wanted = {configured.get(key, default) for key, default in DEFAULT_LABELS.items()}
        present = {label["name"] for label in json.loads(labels.stdout or "[]")} if labels.returncode == 0 else set()
        absent = sorted(wanted - present)
        checks.append(("labels", not absent, "present" if not absent else f"missing: {', '.join(absent)}"))
        checks.append(("required-check", *required_check_status(root, config)))
        from delivery.github_setup import usage_field_status

        checks.append(("usage-fields", *usage_field_status(config)))
        if splice_common.splice_source(root):
            from delivery.github_setup import SetupError, release_tag_status, repo_of

            try:
                checks.append(("release-tags", *release_tag_status(root, repo_of(root))))
            except SetupError as error:
                checks.append(("release-tags", False, f"unreadable: {error}"))
    for name, passed, detail in checks:
        print(json.dumps({"check": name, "ok": passed, "detail": detail}))
    return 0 if all(passed for _, passed, _ in checks) else 1


def install_main(argv: list[str] | None = None) -> int:
    """`splice.py install`: set SPLICE up in a repository, or upgrade it to this plugin's version."""
    parser = argparse.ArgumentParser(prog="splice.py install", description=install_main.__doc__)
    parser.add_argument("--target", type=Path, default=Path.cwd())
    parser.add_argument("--apply", action="store_true", help="Write the changes (default: preview)")
    parser.add_argument("--default-branch")
    parser.add_argument("--test-command")
    parser.add_argument(
        "--execution-profiles",
        metavar="low=MODEL,medium=MODEL,high=MODEL",
        help="Recommended: each contract Tier runs on its own model (Tier and Budget apply either way)",
    )
    args = parser.parse_args(argv)
    try:
        return install(
            args.target,
            apply=args.apply,
            branch=args.default_branch,
            test_command=args.test_command,
            profiles_spec=args.execution_profiles,
        )
    except (InstallError, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


def doctor_main(argv: list[str] | None = None) -> int:
    """`splice.py doctor`: one JSON line per readiness check; exit 1 when any fails. Writes only this clone's hook."""
    parser = argparse.ArgumentParser(prog="splice.py doctor", description=doctor_main.__doc__)
    parser.add_argument("--target", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        return doctor(args.target)
    except (InstallError, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2

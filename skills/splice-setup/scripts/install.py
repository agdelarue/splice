#!/usr/bin/env python3
"""Install, upgrade or check the SPLICE repository kit in a target Git repository. Previews unless --apply."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "template"
PLUGIN_ROOT = SKILL.parent.parent
KIT = Path(".github/splice")
BLOCK_BEGIN = "<!-- splice:begin"
BLOCK_END = "<!-- splice:end -->"
HOOK_MARKER = "splice-clean-hook"
TRACKED_HOOK = KIT / "hooks/post-checkout"
# Installed as .git/hooks/post-checkout: runs the primary checkout's tracked hook on every checkout, so kit upgrades
# take effect without reinstalling. Sourcing it keeps this file as $0, so the tracked hook still chains
# post-checkout.legacy from the hooks directory with the same arguments, and its exit status is the hook's.
HOOK_WRAPPER = f"""#!/bin/sh
# {HOOK_MARKER}: runs the primary checkout's tracked {TRACKED_HOOK} (installed by install.py git-hook).
common=$(git rev-parse --path-format=absolute --git-common-dir) || exit 0
script=$(dirname "$common")/{TRACKED_HOOK}
if [ ! -f "$script" ]; then
    printf 'splice: %s is missing; reinstall the kit (install.py files) or remove %s\\n' "$script" "$0" >&2
    legacy=$(dirname "$0")/post-checkout.legacy
    if [ -x "$legacy" ]; then
        exec "$legacy" "$@"
    fi
    exit 0
fi
exec sh -c 'script=$1; shift; . "$script"' "$0" "$script" "$@"
"""

# The spec indexes setup seeds under the configured docs root (`specs.root`, written here as `docs/`).
SPEC_INDEXES = (
    Path("docs/README.md"),
    Path("docs/product-specs/README.md"),
    Path("docs/technical-specs/README.md"),
)
# The research rules' root README, under the configured research root (`research`, written here as `research/`).
RESEARCH_README = Path("research/README.md")
# Managed files are replaced on every apply; seeded files are written only when absent.
SEEDED = (
    KIT / "config.json",
    Path(".github/workflows/pr-merge.yml"),
    Path(".github/workflows/preview-release.yml"),
    Path(".github/workflows/preview-release-check.yml"),
    Path(".github/workflows/preview-release-bless.yml"),
    Path(".github/workflows/dependency-dashboard.yml"),
    Path(".github/renovate.json"),
    Path(".github/workflows/learnings-digest.yml"),
    Path(".github/ISSUE_TEMPLATE/contract.yml"),
    Path(".github/pull_request_template.md"),
    Path(".github/copilot/settings.json"),
    *SPEC_INDEXES,
    RESEARCH_README,
)
# Managed files earlier kit versions installed and this version no longer ships; upgrades delete them.
RETIRED: tuple[Path, ...] = ()
# Seeded files earlier versions installed; they are yours, so upgrades only point them out.
SUPERSEDED = {
    Path(".github/workflows/nightly.yml"): ".github/workflows/preview-release.yml",
    Path(".github/workflows/release.yml"): ".github/workflows/preview-release-bless.yml",
    Path(".github/ISSUE_TEMPLATE/work.yml"): ".github/ISSUE_TEMPLATE/contract.yml",
}
# Seeded workflows earlier kit versions installed under another name. On upgrade, while the earlier file exists, the
# new one is not seeded (both copies would run); the earlier file stays configured until you rename it yourself.
RENAMED = {
    Path(".github/workflows/pr-merge.yml"): Path(".github/workflows/ci.yml"),
    Path(".github/workflows/preview-release.yml"): Path(".github/workflows/full-ci.yml"),
    Path(".github/workflows/preview-release-check.yml"): Path(".github/workflows/full-ci-failure.yml"),
    Path(".github/workflows/preview-release-bless.yml"): Path(".github/workflows/bless.yml"),
}
PR_MERGE = Path(".github/workflows/pr-merge.yml")
# Starting budget ranges in AI credits per tier; the Assistant sizes each contract's Budget within its tier's range.
TIER_DEFAULTS = {
    "low": (None, 25, 200, "Wording, guidance and small changes"),
    "medium": (None, 150, 800, "Features and fixes; the usual default"),
    "high": ("high", 250, 3500, "Key decisions, hard problems and anything you ask to be high"),
}
PREVIEW_RELEASE = Path(".github/workflows/preview-release.yml")
PREVIEW_CHECK = Path(".github/workflows/preview-release-check.yml")
UPKEEP = (Path(".github/workflows/dependency-dashboard.yml"), Path(".github/renovate.json"))


DEFAULT_LABELS = {
    "intake": "agent-intake",
    "ready": "agent-ready",
    "taken": "agent-taken",
    "queued": "queued-for-ci",
    "fullFailure": "ci-full-failure",
}
# The delivery engine validates the PR CI run name, and the preview release calls the PR merge workflow with `suites`.
CI_RUN_NAME = "format('#{0} · PR {1} · {2}/{3}'"


def ci_problems(text: str) -> list[str]:
    """What an existing PR merge workflow lacks for this kit version; empty when it is compatible."""
    problems = []
    if "splice_ci.py aggregate" not in text:
        problems.append("the SPLICE CI gate job")
    if CI_RUN_NAME not in text:
        problems.append("the run-name `#<issue> · PR <pr> · <head>/<base>` the queue step validates")
    if not re.search(r"(?m)^\s+suites:\s*$", text):
        problems.append("the workflow_call `suites` input full CI passes")
    return problems


SPEC_CHECK = "splice_specs.py"
CONTRACT_FORM = Path(".github/ISSUE_TEMPLATE/contract.yml")
FORM_FIELDS = ("goal", "kind", "boundaries", "criteria", "references", "tier_budget")


def form_problems(text: str) -> list[str]:
    """What an existing contract form lacks for this kit version; empty when it is compatible."""
    missing = [field for field in FORM_FIELDS if not re.search(rf"(?m)^\s+id:\s*{field}\s*$", text)]
    return [f"the fields {', '.join(missing)}"] if missing else []


def research_root(target: Path) -> str | None:
    """The research root: the existing config's `research`, else `research`; None when the rules are off."""
    value = existing_config(target).get("research", "research")
    return str(value).rstrip("/") if value else None


def spec_index(text: str) -> bool:
    """Whether a root index already follows the spec schema (frontmatter declaring `type: index`)."""
    head = text.split("\n---", 1)[0] if text.startswith("---\n") else ""
    return re.search(r"(?m)^type:\s*index\s*$", head) is not None


def full_problems(text: str) -> list[str]:
    """What an existing Preview Release workflow lacks for this kit version; empty when it is compatible."""
    if "splice_ci.py full-candidate" in text and not re.search(r"(?m)^\s+actions:\s*write\s*(#.*)?$", text):
        return [
            "`actions: write` on its select job, so a run with nothing to test cancels itself instead of ending green"
        ]
    return []


def managed_files() -> tuple[Path, ...]:
    """Every kit file except the seeded config and local caches (`__pycache__`, dot directories): replaced on each
    apply."""
    root = TEMPLATE / KIT
    return tuple(
        sorted(
            KIT / path.relative_to(root)
            for path in root.rglob("*")
            if path.is_file()
            and not any(part == "__pycache__" or part.startswith(".") for part in path.relative_to(root).parts)
            and path.name != "config.json"
        )
    )


MANAGED = managed_files()
INSTRUCTIONS = Path(".github/copilot-instructions.md")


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
    root = Path(git(target, "rev-parse", "--show-toplevel")).resolve()
    if root != target.resolve():
        raise InstallError(f"--target must be the repository root ({root})")
    if git(target, "rev-parse", "--git-dir") != git(target, "rev-parse", "--git-common-dir"):
        raise InstallError("Install from the primary checkout, not a linked worktree")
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
    path = target / KIT / "config.json"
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


def kept_workflows(target: Path) -> dict[Path, Path]:
    """Each renamed workflow's file on disk after this apply: the earlier name when an upgrade keeps it."""
    upgrading = (target / KIT / "VERSION").exists()
    return {
        new: earlier if upgrading and not (target / new).exists() and (target / earlier).exists() else new
        for new, earlier in RENAMED.items()
    }


def display_name(path: Path) -> str | None:
    if not path.is_file():
        return None
    match = re.search(r"(?m)^name:\s*[\"']?(.+?)[\"']?\s*$", path.read_text(encoding="utf-8"))
    return match[1] if match else None


def link_workflows(path: Path, content: str, target: Path, kept: dict[Path, Path]) -> str:
    """Point a newly seeded workflow at the files an upgrade kept, so the set still calls and triggers each other."""
    pr_merge, preview = kept[PR_MERGE], kept[PREVIEW_RELEASE]
    if path == PREVIEW_RELEASE and pr_merge != PR_MERGE:
        content = content.replace(f"uses: ./{PR_MERGE}", f"uses: ./{pr_merge}")
    if path == PREVIEW_CHECK and preview != PREVIEW_RELEASE:
        name = display_name(target / preview)
        if name:
            content = content.replace('workflows: ["Preview Release"]', f"workflows: [{json.dumps(name)}]")
    return content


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


def plan_files(target: Path, values: dict[str, str], *, profiles: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    version = str(plugin_manifest().get("version", "0.0.0")) + "\n"
    managed = [(path, (TEMPLATE / path).read_text(encoding="utf-8")) for path in MANAGED]
    managed.append((KIT / "VERSION", version))
    for path, content in managed:
        current = target / path
        executable = content.startswith("#!")
        if not current.exists():
            state = "create"
        elif current.read_text(encoding="utf-8") != content:
            state = "update"
        else:
            state = "unchanged"
        actions.append({"path": str(path), "kind": "managed", "action": state, "content": content, "exec": executable})
    kept = kept_workflows(target)
    spec_root, _domain = spec_settings(target)
    research = research_root(target)
    for path in SEEDED:
        if path == RESEARCH_README and research is None:
            continue
        content = link_workflows(path, render((TEMPLATE / path).read_text(encoding="utf-8"), values), target, kept)
        if path in SPEC_INDEXES:
            shown = Path(spec_root) / path.relative_to("docs")
        elif path == RESEARCH_README:
            shown = Path(str(research)) / "README.md"
        else:
            shown = kept.get(path, path)
        renamed = shown != path
        current = target / shown
        state = "keep" if current.exists() else "create"
        action: dict[str, Any] = {"path": str(shown), "kind": "seeded", "action": state, "content": content}
        notes = []
        problems = []
        if state == "keep" and path in {PR_MERGE, PREVIEW_RELEASE}:
            text = current.read_text(encoding="utf-8")
            problems = ci_problems(text) if path == PR_MERGE else full_problems(text)
        if problems:
            notes.append(f"existing {shown.name} lacks {'; '.join(problems)}: copy them from the template")
        if state == "keep" and path == CONTRACT_FORM and form_problems(current.read_text(encoding="utf-8")):
            notes.append(
                f"existing contract.yml lacks {'; '.join(form_problems(current.read_text(encoding='utf-8')))}, so "
                "contracts from it fail validation: copy them from the template"
            )
        if state == "keep" and path == SPEC_INDEXES[0] and not spec_index(current.read_text(encoding="utf-8")):
            notes.append(
                f"{shown} is not a spec index yet: the spec check skips index coverage until you convert it "
                "(frontmatter with type: index and the root domain, one line per tree index; see the "
                "splice-spec-authoring skill) when you adopt specs"
            )
        if state == "keep" and path == PR_MERGE and SPEC_CHECK not in current.read_text(encoding="utf-8"):
            notes.append("add the template's Spec check job (`specs`, running splice_specs.py) and the gate's need")
        if renamed:
            notes.append(
                f"the kit now names this workflow {path.name}; keep {shown.name}, or rename it and its references "
                "together with ci.workflow/ci.fullWorkflow in config.json (see docs/ci.md, Renaming a workflow)"
            )
        if notes:
            action["note"] = "; ".join(notes)
        if state == "keep" and path.name == "config.json":
            existing = json.loads(current.read_text(encoding="utf-8"))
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
            if notes:
                action["note"] = "; ".join(notes)
        actions.append(action)
    for path in RETIRED:
        if (target / path).exists():
            actions.append({"path": str(path), "kind": "retired", "action": "remove", "content": ""})
    for path, successor in SUPERSEDED.items():
        if (target / path).exists():
            note = f"superseded by {successor}; remove it once you have adopted the new file"
            actions.append({"path": str(path), "kind": "seeded", "action": "keep", "content": "", "note": note})
    block = (TEMPLATE / "copilot-instructions.block.md").read_text(encoding="utf-8")
    current_text = (target / INSTRUCTIONS).read_text(encoding="utf-8") if (target / INSTRUCTIONS).exists() else ""
    updated = upsert_block(current_text, block)
    state = "unchanged" if updated == current_text else ("update" if current_text else "create")
    actions.append({"path": str(INSTRUCTIONS), "kind": "block", "action": state, "content": updated})
    return actions


def apply_files(target: Path, actions: list[dict[str, Any]]) -> None:
    for action in actions:
        if action["action"] == "remove":
            (target / action["path"]).unlink()
            continue
        if action["action"] not in {"create", "update"}:
            continue
        path = target / action["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(action["content"], encoding="utf-8")
        if action.get("exec"):
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def files(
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
    values = {
        "DEFAULT_BRANCH": branch or default_branch(root),
        "SPEC_DOMAIN": spec_settings(root)[1],
        "TRUSTED_AUTHORS": trusted_author(),
        "PLUGIN_REPOSITORY": plugin_repository(),
        "TEST_SETUP": setup,
        # A JSON string is a valid YAML double-quoted scalar, so any command renders safely.
        "TEST_COMMAND": json.dumps(test_command or command),
        "EXECUTION_PROFILES": json.dumps(profiles, indent=2).replace("\n", "\n  ") if profiles else "null",
    }
    actions = plan_files(root, values, profiles=profiles)
    if apply:
        apply_files(root, actions)
    for action in actions:
        shown = {key: value for key, value in action.items() if key not in {"content", "exec"}}
        print(json.dumps({**shown, "applied": apply and action["action"] in {"create", "update", "remove"}}))
    print(
        json.dumps(
            {
                "summary": "applied" if apply else "preview (rerun with --apply)",
                "defaultBranch": values["DEFAULT_BRANCH"],
                "tests": kind,
                "testCommand": test_command or command,
            }
        )
    )
    return 0


def git_hook(target: Path, *, apply: bool) -> int:
    root = check_target(target)
    hooks = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    hook, legacy = hooks / "post-checkout", hooks / "post-checkout.legacy"
    if hook.exists() and HOOK_MARKER in hook.read_text(encoding="utf-8", errors="replace"):
        state = "unchanged" if hook.read_text(encoding="utf-8") == HOOK_WRAPPER else "update"
    elif hook.exists():
        if legacy.exists():
            raise InstallError(f"{hook} and {legacy} both exist; chain them manually before installing")
        state = "chain-existing"
    else:
        state = "create"
    if apply and state != "unchanged":
        hooks.mkdir(parents=True, exist_ok=True)
        if state == "chain-existing":
            shutil.move(hook, legacy)
        hook.write_text(HOOK_WRAPPER, encoding="utf-8")
        hook.chmod(0o755)
    record = {"hook": str(hook), "action": state, "applied": apply and state != "unchanged"}
    if not (root / TRACKED_HOOK).is_file():
        record["note"] = (
            f"{TRACKED_HOOK} is not in this checkout yet: the hook only reports that until install.py files"
        )
    print(json.dumps(record))
    return 0


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", version)[:3])


def version_skew(installed: str, plugin: str) -> str:
    """Which side is behind: the repository's SPLICE kit or this person's SPLICE plugin."""
    if not installed:
        return f"no installed version; plugin {plugin}"
    if installed == plugin:
        return f"{installed}, matching the plugin"
    if version_key(installed) < version_key(plugin):
        return f"repository on {installed}, plugin {plugin}: upgrade the repository kit (install.py files)"
    return f"repository on {installed}, plugin {plugin}: update your SPLICE plugin before working in this repository"


def doctor(target: Path) -> int:
    """Read-only readiness report for an installed repository."""
    root = check_target(target)
    checks: list[tuple[str, bool, str]] = []
    if not (root / KIT).is_dir():
        auth = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=30, check=False)
        checks.append(("installed", False, f"SPLICE is not installed: no {KIT}/; run the setup steps"))
        checks.append(
            ("gh-auth", auth.returncode == 0, "authenticated" if auth.returncode == 0 else "run gh auth login")
        )
        for name, passed, detail in checks:
            print(json.dumps({"check": name, "ok": passed, "detail": detail}))
        return 1
    config_path = root / KIT / "config.json"
    config: dict[str, Any] = {}
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        checks.append(("config", config.get("schemaVersion") == 1, str(config_path.relative_to(root))))
    except (OSError, ValueError) as error:
        checks.append(("config", False, f"unreadable: {error}"))
    installed = (
        (root / KIT / "VERSION").read_text(encoding="utf-8").strip() if (root / KIT / "VERSION").exists() else ""
    )
    expected = str(plugin_manifest().get("version"))
    checks.append(("kit-version", installed == expected, version_skew(installed, expected)))
    if installed == expected:
        edited = [
            str(path)
            for path in MANAGED
            if not (root / path).exists()
            or (root / path).read_text(encoding="utf-8") != (TEMPLATE / path).read_text(encoding="utf-8")
        ]
        checks.append(
            (
                "core-intact",
                not edited,
                "SPLICE core files match the installed release"
                if not edited
                else f"SPLICE core edited or missing in this repository: {', '.join(edited)}; restore them with "
                "install.py files --apply and adapt project files instead",
            )
        )
    ci = root / str((config.get("ci") or {}).get("workflow") or PR_MERGE)
    problems = ci_problems(ci.read_text(encoding="utf-8")) if ci.is_file() else ["the whole workflow"]
    checks.append(("pr-workflow", not problems, "compatible" if not problems else f"lacks {'; '.join(problems)}"))
    full = root / str((config.get("ci") or {}).get("fullWorkflow") or PREVIEW_RELEASE)
    problems = full_problems(full.read_text(encoding="utf-8")) if full.is_file() else ["the whole workflow"]
    checks.append(
        ("preview-release-workflow", not problems, "compatible" if not problems else f"lacks {'; '.join(problems)}")
    )
    authors = (config.get("delivery") or {}).get("trustedAuthors") or []
    checks.append(
        (
            "trusted-authors",
            bool(authors),
            ", ".join(authors) if authors else "delivery.trustedAuthors is empty: add the gh logins that run the CLIs",
        )
    )
    tiers = (config.get("executionProfiles") or {}).get("tiers") or {}
    print(
        json.dumps(
            {
                "recommendation": "execution-profiles",
                "enabled": bool(tiers),
                "detail": ", ".join(f"{name}: {tier.get('model')}" for name, tier in tiers.items())
                if tiers
                else "off: contracts carry no tier, model or budget; rerun files with --execution-profiles",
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
    if not (ci.is_file() and SPEC_CHECK in ci.read_text(encoding="utf-8")):
        gaps.append(f"the Spec check job in {ci.relative_to(root)}")
    checks.append(("specs", not gaps, "indexes and Spec check present" if not gaps else f"missing {', '.join(gaps)}"))
    form = root / CONTRACT_FORM
    problems = form_problems(form.read_text(encoding="utf-8")) if form.is_file() else ["the whole form"]
    checks.append(("contract-form", not problems, "compatible" if not problems else f"lacks {'; '.join(problems)}"))
    instructions = root / INSTRUCTIONS
    block = instructions.exists() and BLOCK_BEGIN in instructions.read_text(encoding="utf-8")
    checks.append(("instructions", block, "managed block present" if block else "block missing"))
    project = config.get("project")
    has_project = isinstance(project, dict) and bool(project.get("id")) and "statusField" in project
    checks.append(("project", has_project, "configured" if has_project else "not configured (lanes unavailable)"))
    hook = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks")) / "post-checkout"
    installed_hook = hook.read_text(encoding="utf-8", errors="replace") if hook.exists() else ""
    if installed_hook == HOOK_WRAPPER:
        checks.append(("git-hook", True, f"installed; runs the tracked {TRACKED_HOOK}"))
    elif HOOK_MARKER in installed_hook:
        checks.append(("git-hook", False, "an earlier copied hook: rerun install.py git-hook --apply for the wrapper"))
    else:
        checks.append(("git-hook", False, "not installed (sweep runs only manually)"))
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
        missing = sorted(wanted - present)
        checks.append(("labels", not missing, "present" if not missing else f"missing: {', '.join(missing)}"))
    for name, passed, detail in checks:
        print(json.dumps({"check": name, "ok": passed, "detail": detail}))
    return 0 if all(passed for _, passed, _ in checks) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("files", "git-hook", "doctor"):
        command = sub.add_parser(name)
        command.add_argument("--target", type=Path, default=Path.cwd())
        if name != "doctor":
            command.add_argument("--apply", action="store_true")
        if name == "files":
            command.add_argument("--default-branch")
            command.add_argument("--test-command")
            command.add_argument(
                "--execution-profiles",
                metavar="low=MODEL,medium=MODEL,high=MODEL",
                help="Recommended: contracts declare a tier, its model and an AI-credit budget",
            )
    args = parser.parse_args(argv)
    try:
        if args.command == "files":
            return files(
                args.target,
                apply=args.apply,
                branch=args.default_branch,
                test_command=args.test_command,
                profiles_spec=args.execution_profiles,
            )
        if args.command == "git-hook":
            return git_hook(args.target, apply=args.apply)
        return doctor(args.target)
    except (InstallError, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())

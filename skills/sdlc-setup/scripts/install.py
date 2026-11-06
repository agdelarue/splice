#!/usr/bin/env python3
"""Install, upgrade or check the agentic-sdlc repository kit in a target Git repository. Previews unless --apply."""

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
KIT = Path(".github/agentic-sdlc")
BLOCK_BEGIN = "<!-- agentic-sdlc:begin"
BLOCK_END = "<!-- agentic-sdlc:end -->"
HOOK_MARKER = "agentic-sdlc-clean-hook"

# Managed files are replaced on every apply; seeded files are written only when absent.
MANAGED = (
    KIT / "README.md",
    KIT / "hooks/post-checkout",
    KIT / "scripts/sdlc_common.py",
    KIT / "scripts/sdlc_contract.py",
    KIT / "scripts/sdlc_ci.py",
    KIT / "scripts/sdlc_status.py",
    KIT / "scripts/sdlc_clean.py",
)
SEEDED = (
    KIT / "config.json",
    Path(".github/workflows/ci.yml"),
    Path(".github/workflows/release.yml"),
    Path(".github/workflows/nightly.yml"),
    Path(".github/ISSUE_TEMPLATE/work.yml"),
    Path(".github/pull_request_template.md"),
    Path(".github/copilot/settings.json"),
)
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
    placeholder = 'echo "Set the test command in .github/workflows/ci.yml (job: test)" && exit 1'
    return "none", "", placeholder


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
        raise InstallError(f"{INSTRUCTIONS} has an unbalanced agentic-sdlc block; repair it manually")
    if begin == -1:
        if not existing or existing.endswith("\n\n"):
            return existing + block
        return existing + ("\n" if existing.endswith("\n") else "\n\n") + block
    return existing[:begin] + block.rstrip("\n") + existing[end + len(BLOCK_END) :]


def plan_files(target: Path, values: dict[str, str]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    version = str(plugin_manifest().get("version", "0.0.0")) + "\n"
    managed = [(path, (TEMPLATE / path).read_text(encoding="utf-8")) for path in MANAGED]
    managed.append((KIT / "VERSION", version))
    for path, content in managed:
        current = target / path
        executable = path.suffix in {"", ".py"} and path.name != "sdlc_common.py" and path.name != "VERSION"
        if not current.exists():
            state = "create"
        elif current.read_text(encoding="utf-8") != content:
            state = "update"
        else:
            state = "unchanged"
        actions.append({"path": str(path), "kind": "managed", "action": state, "content": content, "exec": executable})
    for path in SEEDED:
        current = target / path
        content = render((TEMPLATE / path).read_text(encoding="utf-8"), values)
        state = "keep" if current.exists() else "create"
        action: dict[str, Any] = {"path": str(path), "kind": "seeded", "action": state, "content": content}
        if (
            state == "keep"
            and path.name == "ci.yml"
            and "sdlc_ci.py aggregate" not in current.read_text(encoding="utf-8")
        ):
            action["note"] = "existing CI has no agentic-sdlc gate; merge the scope and CI gate jobs from the template"
        actions.append(action)
    block = (TEMPLATE / "copilot-instructions.block.md").read_text(encoding="utf-8")
    current_text = (target / INSTRUCTIONS).read_text(encoding="utf-8") if (target / INSTRUCTIONS).exists() else ""
    updated = upsert_block(current_text, block)
    state = "unchanged" if updated == current_text else ("update" if current_text else "create")
    actions.append({"path": str(INSTRUCTIONS), "kind": "block", "action": state, "content": updated})
    return actions


def apply_files(target: Path, actions: list[dict[str, Any]]) -> None:
    for action in actions:
        if action["action"] not in {"create", "update"}:
            continue
        path = target / action["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(action["content"], encoding="utf-8")
        if action.get("exec"):
            path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def files(target: Path, *, apply: bool, branch: str | None, test_command: str | None) -> int:
    root = check_target(target)
    kind, setup, command = detect_tests(root)
    values = {
        "DEFAULT_BRANCH": branch or default_branch(root),
        "PLUGIN_REPOSITORY": plugin_repository(),
        "TEST_SETUP": setup,
        # A JSON string is a valid YAML double-quoted scalar, so any command renders safely.
        "TEST_COMMAND": json.dumps(test_command or command),
    }
    actions = plan_files(root, values)
    if apply:
        apply_files(root, actions)
    for action in actions:
        shown = {key: value for key, value in action.items() if key not in {"content", "exec"}}
        print(json.dumps({**shown, "applied": apply and action["action"] in {"create", "update"}}))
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
    source = (TEMPLATE / KIT / "hooks/post-checkout").read_text(encoding="utf-8")
    hook, legacy = hooks / "post-checkout", hooks / "post-checkout.legacy"
    if hook.exists() and HOOK_MARKER in hook.read_text(encoding="utf-8", errors="replace"):
        state = "unchanged" if hook.read_text(encoding="utf-8") == source else "update"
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
        hook.write_text(source, encoding="utf-8")
        hook.chmod(0o755)
    print(json.dumps({"hook": str(hook), "action": state, "applied": apply and state != "unchanged"}))
    return 0


def doctor(target: Path) -> int:
    """Read-only readiness report for an installed repository."""
    root = check_target(target)
    checks: list[tuple[str, bool, str]] = []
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
    checks.append(("kit-version", installed == expected, f"installed {installed or 'none'}, plugin {expected}"))
    stale = [
        str(path)
        for path in MANAGED
        if not (root / path).exists()
        or (root / path).read_text(encoding="utf-8") != (TEMPLATE / path).read_text(encoding="utf-8")
    ]
    checks.append(("managed-files", not stale, "current" if not stale else f"differ: {', '.join(stale)}"))
    ci = root / ".github/workflows/ci.yml"
    gate = ci.exists() and "sdlc_ci.py aggregate" in ci.read_text(encoding="utf-8")
    checks.append(("ci-gate", gate, "CI gate job present" if gate else "ci.yml lacks the aggregate gate"))
    instructions = root / INSTRUCTIONS
    block = instructions.exists() and BLOCK_BEGIN in instructions.read_text(encoding="utf-8")
    checks.append(("instructions", block, "managed block present" if block else "block missing"))
    project = config.get("project")
    has_project = isinstance(project, dict) and bool(project.get("id")) and "statusField" in project
    checks.append(("project", has_project, "configured" if has_project else "not configured (lanes unavailable)"))
    hook = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks")) / "post-checkout"
    hooked = hook.exists() and HOOK_MARKER in hook.read_text(encoding="utf-8", errors="replace")
    checks.append(("git-hook", hooked, "installed" if hooked else "not installed (sweep runs only manually)"))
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
        defaults = ("agent-intake", "agent-ready", "agent-taken", "queued-for-ci", "nightly-ci-failure")
        wanted = set((config.get("labels") or dict(enumerate(defaults))).values())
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
    args = parser.parse_args(argv)
    try:
        if args.command == "files":
            return files(args.target, apply=args.apply, branch=args.default_branch, test_command=args.test_command)
        if args.command == "git-hook":
            return git_hook(args.target, apply=args.apply)
        return doctor(args.target)
    except (InstallError, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())

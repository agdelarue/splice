"""/splice-init's visible, resumable procedure over a disposable repository: a local bare origin stands in for GitHub's
Git, a fake `gh` for its pull requests, checks, reviews and merges, and canned results for the release's GitHub setup
steps and doctor, whose own behavior their tests cover. The release's `install`, `setup` and `plan` run for real."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from test_install import release_source

from conftest import ROOT, VERSION, run_git
from delivery import release

INIT = ROOT / "installer/skills/splice-init/scripts/splice_init.py"
GATE = "gate / CI gate"
PASSED = [{"name": "scope / scope", "bucket": "pass"}, {"name": GATE, "bucket": "pass"}]
SUMMARY = """```text
=== SPLICE INSTALL · 4 phases · steps 1.1 → 4.4 ===
1 Check    1.1 Earlier install · 1.2 Tools · 1.3 Repository · 1.4 Release
2 Install  2.1 SPLICE files · 2.2 Project files · 2.3 Labels · 2.4 Project
           2.5 Security · 2.6 Your approval · 2.7 Setup PR
3 Merge    3.1 Checks · 3.2 Review · 3.3 Merge · 3.4 Pull
4 Gate     4.1 Ruleset · 4.2 Doctor · 4.3 Project setting · 4.4 Open the Assistant
```"""
BANNER = re.compile(r"^\*\*=== SPLICE INSTALL · STEP (\d\.\d) / 4\.4 · (.+) ===\*\*\\$")
RESULT = re.compile(r"^([✓↷…✗?]) (\d\.\d) ")

FAKE_GH = r'''#!/usr/bin/env python3
"""A fake gh: answers from (and records into) the JSON state file FAKE_GH_STATE."""
import json, os, subprocess, sys
from pathlib import Path

path = Path(os.environ["FAKE_GH_STATE"])
state = json.loads(path.read_text())
args = sys.argv[1:]
state["calls"].append(args)


def done(value=None, code=0, err=""):
    path.write_text(json.dumps(state))
    if value is not None:
        print(value if isinstance(value, str) else json.dumps(value))
    if err:
        print(err, file=sys.stderr)
    sys.exit(code)


def option(name):
    return args[args.index(name) + 1] if name in args else None


if args[:1] == ["--version"]:
    done("gh version 2.63.0 (2024-11-27)")
if args[:2] == ["auth", "status"]:
    if not state["scopes"]:
        done(code=1, err="You are not logged into any GitHub hosts.")
    done(err="github.com\n  - Token scopes: " + ", ".join(f"'{scope}'" for scope in state["scopes"]))
if args[:2] == ["auth", "token"]:
    done(code=1)
if args[:2] == ["api", "user"]:
    done("octo")
if args[:2] == ["repo", "view"]:
    fields = option("--json")
    if fields == "defaultBranchRef":
        done(state["defaultBranch"] or "", code=0 if state["defaultBranch"] else 1)
    if fields == "nameWithOwner,viewerPermission":
        done({"nameWithOwner": "octo/app", "viewerPermission": state["permission"]})
    if fields.startswith("squashMergeAllowed"):
        done({"squashMergeAllowed": True, "mergeCommitAllowed": True, "rebaseMergeAllowed": True})
    done({"nameWithOwner": "octo/app"})
pr = state["pr"]
if args[:2] == ["pr", "list"]:
    if option("--head") == "splice/setup":
        done([{"number": 1, "url": pr["url"]}] if pr["state"] == "OPEN" else [])
    done([])
if args[:2] == ["pr", "create"]:
    pr.update(state="OPEN", title=option("--title"), body=option("--body"), base=option("--base"))
    done(pr["url"])
if args[:2] == ["pr", "view"]:
    reviews = [{"author": {"login": login}, "state": "APPROVED"} for login in pr["approvedBy"]]
    if pr["reviews"]:
        pr["reviewDecision"] = pr["reviews"].pop(0)
    done({"state": pr["state"], "reviewDecision": pr["reviewDecision"], "url": pr["url"],
          "reviewRequests": [{"login": login} for login in pr["requested"]], "latestReviews": reviews,
          "mergeStateStatus": "CLEAN"})
if args[:2] == ["pr", "checks"]:
    snapshot = state["checks"].pop(0) if len(state["checks"]) > 1 else state["checks"][0]
    done(snapshot, code=0 if snapshot else 1)
if args[:2] == ["pr", "merge"]:
    pushed = subprocess.run(["git", "push", "-q", "origin", "splice/setup:main"], capture_output=True, text=True)
    if pushed.returncode:
        done(code=1, err=pushed.stderr)
    pr.update(state="MERGED", method=args[3])
    done("merged")
done(code=1, err="fake gh: unexpected call " + repr(args))
'''


class GitHub:
    """The fake gh's state: scopes, permission, the remote default branch, and the setup PR's checks and reviews."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        binary = tmp_path / "fake-bin"
        binary.mkdir()
        (binary / "gh").write_text(FAKE_GH.replace("#!/usr/bin/env python3", f"#!{sys.executable}", 1))
        (binary / "gh").chmod(0o755)
        self.path = tmp_path / "fake-gh.json"
        self.path.write_text(
            json.dumps(
                {
                    "calls": [],
                    "scopes": ["gist", "project", "repo"],
                    "permission": "ADMIN",
                    "defaultBranch": "main",
                    "checks": [PASSED],
                    "pr": {
                        "state": None,
                        "url": "https://github.com/octo/app/pull/1",
                        "reviewDecision": "",
                        "reviews": [],
                        "requested": [],
                        "approvedBy": [],
                    },
                }
            )
        )
        monkeypatch.setenv("PATH", f"{binary}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setenv("FAKE_GH_STATE", str(self.path))

    @property
    def state(self) -> dict[str, Any]:
        return dict(json.loads(self.path.read_text()))

    def update(self, **values: Any) -> None:
        state = self.state
        for key, value in values.items():
            if key in state["pr"] and key != "state":
                state["pr"][key] = value
            else:
                state[key] = value
        self.path.write_text(json.dumps(state))


def project_lines(root: Path, args: tuple[str, ...]) -> str:
    """`github-setup project` on a new Project: the preview, or the apply recording it in the configuration."""
    if "--apply" not in args:
        lines = [
            {"project": "SPLICE - app", "action": "create", "owner": "octo", "applied": False},
            {"view": "Board", "layout": "board", "columns": "Status", "action": "create", "applied": False},
        ]
        return "\n".join(json.dumps(line) for line in lines)
    config_path = root / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["project"] = {"owner": "octo", "number": 5, "id": "PVT_5", "url": "https://github.com/users/octo/projects/5"}
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    lines = [
        {
            "project": "https://github.com/users/octo/projects/5",
            "name": "SPLICE - app",
            "number": 5,
            "action": "created",
        },
        {"field": "Agent-min", "action": "create", "applied": True},
        {"config": ".splice/config.json", "action": "project recorded", "applied": True},
        {"view": "Board", "action": "created", "applied": True},
        {
            "recommendation": "auto-add-sub-issues",
            "detail": 'In the Project\'s Workflows settings, turn off "Auto-add sub-issues to project": it creates '
            "cards that aren't contracts, outside the delivery lanes. https://github.com/users/octo/projects/5/workflows/3",
        },
    ]
    return "\n".join(json.dumps(line) for line in lines)


DOCTOR = [
    {"check": "config", "ok": True, "detail": ".splice/config.json"},
    {"check": "git-hook", "ok": True, "detail": "written"},
    {"check": "required-check", "ok": True, "detail": f"the default branch requires exactly {GATE}"},
]
CANNED: dict[str, Callable[[Path, tuple[str, ...]], str]] = {
    "labels": lambda _root, _args: "\n".join(
        json.dumps({"label": name, "action": "create", "applied": True}) for name in ("agent-ready", "agent-taken")
    ),
    "project": project_lines,
    "alerts": lambda _root, _args: json.dumps(
        {
            "dependabotAlerts": {"current": False, "proposed": True, "action": "enable"},
            "automatedSecurityFixes": {"current": True, "proposed": False, "action": "disable"},
            "applied": True,
        }
    ),
    "ruleset": lambda _root, _args: json.dumps(
        {"ruleset": "splice gate", "requiredCheck": GATE, "action": "create", "applied": True}
    ),
}


def installer(
    monkeypatch: pytest.MonkeyPatch, doctor: list[dict[str, Any]] | None = None, *, local_publication: bool = False
) -> ModuleType:
    """The installer script as a module whose release GitHub setup steps and doctor answer from canned results
    (recorded in `module.ran`); everything else is real."""
    spec = importlib.util.spec_from_file_location("splice_init", INIT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "splice_init", module)
    spec.loader.exec_module(module)
    if not local_publication:
        module.published_installer = lambda _repo: (VERSION, module.ACTIVE.copy())
    module.sleep = lambda _seconds: None
    module.ran = []
    real = module.Init.splice

    def splice(self: Any, *args: str, entry: Path | None = None) -> tuple[int, str]:
        module.ran.append(list(args))
        if args[0] == "github-setup" and "--proposed-config" not in args:
            return 0, CANNED[args[1]](self.root, args)
        if args[0] == "doctor" and doctor is not None:
            return 0 if all(line.get("ok", True) for line in doctor) else 1, "\n".join(map(json.dumps, doctor))
        return tuple(real(self, *args, entry=entry))

    monkeypatch.setattr(module.Init, "splice", splice)
    return module


@pytest.fixture
def github(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> GitHub:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    return GitHub(tmp_path, monkeypatch)


@pytest.mark.spec("INSTALL-FRESH-1")
def test_published_installer_reads_the_published_tag_not_source_head_or_target_mirror(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = installer(monkeypatch, local_publication=True)
    for name, data in module.ACTIVE.items():
        path = repo / "installer" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    run_git(repo, "add", "installer")
    run_git(repo, "commit", "-qm", "publish installer")
    run_git(repo, "tag", "v" + VERSION)
    (repo / "installer/plugin.json").write_text("{}")
    run_git(repo, "commit", "-qam", "unpublished build")
    real = module.run

    def source(*args: str, **kwargs: Any) -> str:
        if args[:3] == ("gh", "release", "view"):
            assert args[4] == "example/publisher"
            return "v" + VERSION
        return str(
            real(*(str(repo) if arg == "https://github.com/example/publisher.git" else arg for arg in args), **kwargs)
        )

    module.run = source
    assert module.published_installer("example/publisher") == (VERSION, module.ACTIVE)


@pytest.mark.spec("INSTALL-FRESH-1", "INSTALL-FRESH-2")
@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("offline", "restore GitHub release access"),
        ("newer", "unexpected build"),
        ("unpublished", "unexpected build"),
        ("blocked", "administrator"),
        ("failed", "host update failed"),
        ("updated", "activation is unverified"),
        ("on disk", "installed but not active"),
    ],
)
def test_unverified_installer_never_starts_setup(
    repo: Path,
    github: GitHub,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
    expected: str,
) -> None:
    module = installer(monkeypatch)
    published = module.ACTIVE.copy()
    if case == "offline":

        def offline(_repo: str) -> None:
            raise module.InitError("offline")

        module.published_installer = offline
    else:
        if case == "unpublished":
            module.ACTIVE[module.PLUGIN_FILES[-1]] += b"# unpublished\n"
        else:
            active = "9.9.9" if case == "newer" else "0.28.0"
            module.ACTIVE["plugin.json"] = json.dumps(
                {"version": active, "repository": "https://github.com/agdelarue/splice"}
            ).encode()
        module.published_installer = lambda _repo: (VERSION, published)
    if case != "on disk":
        module.PLUGIN_ROOT = repo
    updates = []
    real = module.run

    def host(*args: str, **kwargs: Any) -> str:
        if args[0] == "copilot":
            updates.append(args)
            if case == "failed":
                raise module.InitError("denied")
            return "installed"
        return str(real(*args, **kwargs))

    module.run = host
    before = run_git(repo, "show-ref")
    request = ["--target", str(repo), "--version", "0.29.0"]
    if case != "blocked":
        request.append("--cli-update")
    assert module.main(request) == 1
    output = capsys.readouterr().out
    assert expected in output and "/splice-init 0.29.0" in output
    assert updates == ([("copilot", "plugin", "update", "splice")] if case in {"updated", "failed"} else [])
    assert not module.state_path(repo).exists() and not module.ran and not github.state["calls"]
    assert not run_git(repo, "status", "--porcelain") and run_git(repo, "show-ref") == before
    if case == "updated":
        # Only the host's newly activated entry point can recheck and continue the original target.
        source, sha = release_source(repo.parent / "older", "0.29.0")
        monkeypatch.setenv(release.SOURCE, str(source))
        fresh = installer(monkeypatch)
        assert fresh.main(request) == 2
        assert "verified active splice" in capsys.readouterr().out
        assert fresh.load_state(repo)["commit"] == sha


def selection(low: int = 10) -> str:
    return json.dumps(
        {
            tier: {"model": f"selected-{tier}", "budget": {"minimum": low, "maximum": 100 + i}}
            for i, tier in enumerate(("routine", "standard", "critical"))
        }
    )


@pytest.mark.spec("INSTALL-FLOW-1", "INSTALL-FLOW-3", "INSTALL-FLOW-5", "INSTALL-INIT-7")
def test_guided_setup_preserves_the_confirmed_target_and_requires_separate_approval(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch, doctor=DOCTOR)
    request = ["--target", str(repo)]
    assert module.main(request) == 2
    assert "Choosing Lead settings" in capsys.readouterr().out
    assert module.main([*request, "--continue", "--cancel-selection"]) == 1
    assert not (repo / ".splice").exists() and not run_git(repo, "branch", "--list", "splice/setup")
    assert module.main([*request, "--execution-profiles", selection(999)]) == 1
    assert "positive minimum" in capsys.readouterr().out
    assert module.main([*request, "--execution-profiles", selection()]) == 2
    digest = module.load_state(repo)["profilesPreview"]
    assert digest in capsys.readouterr().out
    choices = [*request, "--execution-profiles", selection(20)]
    assert module.main([*choices, "--confirm-profiles", digest]) == 2
    assert not (repo / ".splice").exists()
    new = module.load_state(repo)["profilesPreview"]
    assert new != digest
    assert module.main([*choices, "--confirm-profiles", new, "--approve"]) == 2
    output = capsys.readouterr().out
    assert "Shared Lead defaults:" in output and "selected-critical" in output
    assert github.state["pr"]["state"] is None
    config = repo / ".splice/config.json"
    data = json.loads(config.read_text())
    tiers = data["executionProfiles"]["tiers"]
    for name, row in json.loads(selection(20)).items():
        assert tiers[name] == {**row, "use": tiers[name]["use"]}
    module.latest = lambda *_: pytest.fail("never retarget on resume")
    module.published_installer = lambda _: pytest.fail("never update while resuming")
    before = module.state_path(repo).read_bytes()
    assert module.main([*request, "--version", "9.9.9"]) == 1
    assert module.state_path(repo).read_bytes() == before
    # A committed range change invalidates an earlier summary, including on a retry.
    tiers["routine"]["budget"]["minimum"] = 30
    config.write_text(json.dumps(data, indent=2) + "\n")
    run_git(repo, "commit", "-qam", "adjust shared range")
    assert module.main([*request, "--approve"]) == 2
    assert '"minimum": 30' in capsys.readouterr().out and github.state["pr"]["state"] is None
    changed = module.load_state(repo)["profilesPreview"]
    assert module.main([*request, "--confirm-profiles", changed]) == 2
    assert "may the installer open" in capsys.readouterr().out and github.state["pr"]["state"] is None
    assert module.main([*request, "--approve"]) == 0
    assert json.loads(config.read_text()) == data
    assert github.state["pr"]["state"] == "MERGED"
    assert len([args for args in module.ran if "--apply" in args and args[0] == "install"]) == 1


@pytest.mark.spec("INSTALL-FLOW-5", "INSTALL-FRESH-1", "INSTALL-INIT-7")
def test_older_target_refuses_ranges_then_accepts_explicit_no_profiles(
    repo: Path, tmp_path: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def older(kit: Path) -> None:
        (kit / ".github/skills/splice-cli/references/tier-guide.md").unlink()

    source, sha = release_source(tmp_path, "0.29.0", older)
    monkeypatch.setenv(release.SOURCE, str(source))
    module = installer(monkeypatch)
    request = ["--target", str(repo), "--version", "0.29.0"]
    assert module.main([*request, "--execution-profiles", selection()]) == 1
    assert "unsupported by this target" in capsys.readouterr().out
    assert module.ran == [["install", "--help"]] and not (repo / ".splice").exists()
    assert module.main([*request, "--no-profiles"]) == 2
    assert "Shared Lead defaults: no profiles" in capsys.readouterr().out
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["spliceCommit"] == sha and config["executionProfiles"] is None
    run_git(source, "tag", "-f", "v0.29.0", "HEAD^{tree}")
    before = module.state_path(repo).read_bytes()
    assert module.main([*request, "--approve"]) == 1
    assert module.state_path(repo).read_bytes() == before and github.state["pr"]["state"] is None


@pytest.mark.spec("INSTALL-FRESH-1", "INSTALL-INIT-7")
@pytest.mark.parametrize("progress", ["{", "{}", '{"done":["1.1","2.4"]}'])
def test_ambiguous_progress_is_never_overwritten(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, progress: str
) -> None:
    module = installer(monkeypatch)
    module.published_installer = lambda _: pytest.fail("must classify first")
    path = module.state_path(repo)
    path.write_text(progress)
    assert module.main(["--target", str(repo)]) == 1
    assert path.read_text() == progress and not github.state["calls"]


def steps(output: str) -> list[tuple[str, list[str]]]:
    """Each banner's step and the lines directly below it, checking the banner layout as it goes."""
    found: list[tuple[str, list[str]]] = []
    lines = output.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("**=== SPLICE INSTALL · DONE"):
            break
        match = BANNER.match(line)
        if match:
            assert match[2] == dict(STEP_NAMES)[match[1]]
            if found or index:
                assert lines[index - 1] == "", f"no empty line before {line}"
            found.append((match[1], []))
        elif found and line:
            found[-1][1].append(line)
        elif found and not line and not found[-1][1]:
            raise AssertionError(f"an empty line between the {found[-1][0]} banner and its results")
    return found


STEP_NAMES = [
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
]


def results(output: str, step: str) -> list[str]:
    return [line for shown, lines in steps(output) if shown == step for line in lines]


def numbered(output: str) -> None:
    """Every result line carries its marker and the number of the step it is shown under."""
    for step, lines in steps(output):
        for line in lines:
            if line.startswith("- "):
                continue
            match = RESULT.match(line)
            assert match and match[2] == step, line


@pytest.mark.spec(
    "INSTALL-INIT-1",
    "INSTALL-INIT-2",
    "INSTALL-FLOW-1",
    "INSTALL-FLOW-3",
    "INSTALL-FLOW-4",
    "INSTALL-DISPLAY-1",
    "INSTALL-DISPLAY-2",
    "INSTALL-DISPLAY-3",
    "INSTALL-SETUP-2",
    "INSTALL-DOCTOR-18",
    "INSTALL-START-2",
)
def test_a_new_repository_installs_in_one_chat_through_every_numbered_step(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch, doctor=DOCTOR)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    first = capsys.readouterr().out
    assert first.startswith(SUMMARY + "\n\n**=== SPLICE INSTALL · STEP 1.1 / 4.4 · Earlier install ===**\\\n")
    assert [step for step, _ in steps(first)] == [step for step, _ in STEP_NAMES[:10]]
    numbered(first)
    assert re.fullmatch(
        r"✓ 1\.2 Tools: (Linux|macOS|WSL2), Python 3\.\d+\.\d+, git [\d.]+, gh 2\.63\.0 \(`repo`, `project` scopes\)",
        results(first, "1.2")[0],
    )
    assert any(
        line.startswith("✓ 2.2 Project files: wrote .github/workflows/pr-merge.yml") for line in results(first, "2.2")
    )
    assert not [line for line in results(first, "2.2") if "splice-" in line]
    assert "✓ 2.3 Labels: created agent-ready" in results(first, "2.3")
    assert results(first, "2.4")[:2] == [
        "✓ 2.4 Project: previewed a new Project SPLICE - app with the six delivery lanes, usage fields and a Board "
        "with Status columns",
        "✓ 2.4 Project: created SPLICE - app (#5) https://github.com/users/octo/projects/5",
    ]
    approval = results(first, "2.6")
    assert approval[0].startswith("? 2.6 Your approval: ") and "Recommended: approve" in approval[0]
    assert any("Ruleset (step 4.1, after the merge): require `gate / CI gate` on main" in line for line in approval)
    # Up to the approval, everything is local or on GitHub's settings: no PR, no push.
    assert github.state["pr"]["state"] is None and run_git(repo, "ls-remote", "origin", "splice/setup") == ""

    github.update(checks=[[], [PASSED[0]], PASSED])
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 0
    second = capsys.readouterr().out
    assert not second.startswith("```") and [step for step, _ in steps(second)] == [s for s, _ in STEP_NAMES[9:]]
    numbered(second)
    assert results(second, "2.7") == ["✓ 2.7 Setup PR: opened the setup PR https://github.com/octo/app/pull/1"]
    checks = results(second, "3.1")
    assert checks[0].startswith("… 3.1 Checks: waiting on")
    assert "✓ 3.1 Checks: scope / scope passed" in checks and checks[-1] == f"✓ 3.1 Checks: {GATE} passed"
    assert results(second, "3.2") == ["↷ 3.2 Review: no review is required on this repository"]
    assert results(second, "3.3") == ["✓ 3.3 Merge: merged https://github.com/octo/app/pull/1 (squash)"]
    assert "✓ 4.2 Doctor: git-hook: written" in results(second, "4.2")
    assert "Auto-add sub-issues to project" in results(second, "4.3")[0]
    assert second.endswith(
        "\n\n**=== SPLICE INSTALL · DONE 4.4 / 4.4 ===**\\\n"
        "Open a new chat with the SPLICE Factory Assistant agent and ask it for your first change.\n"
    )
    assert "Finalize" not in first + second and "finalize-setup" not in first + second

    # The setup PR merged through the installer: the default branch holds the complete factory.
    assert run_git(repo, "branch", "--show-current") == "main"
    assert run_git(repo, "rev-parse", "HEAD") == run_git(repo, "rev-parse", "origin/main")
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["spliceVersion"] == VERSION and config["project"]["number"] == 5
    assert "checks" in config["ci"]["suites"] and (repo / ".github/workflows/pr-merge.yml").is_file()
    assert (repo / ".github/agents/splice-factory-assistant.agent.md").is_file()
    assert github.state["pr"]["method"] == "--squash"
    assert ["github-setup", "ruleset", "--target", str(repo), "--apply"] in module.ran
    assert not (Path(run_git(repo, "rev-parse", "--absolute-git-dir")) / "splice-init.json").exists()
    # Installed now: a second run changes nothing and points to the Assistant.
    assert module.main(["--target", str(repo)]) == 0
    again = capsys.readouterr().out
    assert [step for step, _ in steps(again)] == ["1.1"] and "SPLICE Factory Assistant" in again
    assert config["spliceCommit"] in again and "/splice-config for shared Lead defaults" in again


@pytest.mark.spec("INSTALL-INIT-3")
def test_an_installed_repository_is_left_alone(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".splice").mkdir()
    (repo / ".splice/config.json").write_text(json.dumps({"spliceVersion": "0.28.0", "spliceCommit": "a" * 40}))
    before = run_git(repo, "status", "--porcelain")
    module = installer(monkeypatch)
    module.published_installer = lambda _: pytest.fail("installed repositories skip freshness")
    assert module.main(["--target", str(repo), "--version", VERSION]) == 0
    shown = results(capsys.readouterr().out, "1.1")
    assert shown == [
        f"✓ 1.1 Earlier install: SPLICE 0.28.0 at {'a' * 40} is already installed; nothing changes. "
        "Open the SPLICE Factory Assistant."
    ]
    assert run_git(repo, "status", "--porcelain") == before and github.state["calls"] == []
    assert not (Path(run_git(repo, "rev-parse", "--absolute-git-dir")) / "splice-init.json").exists()


@pytest.mark.spec("INSTALL-INIT-7")
def test_a_failed_step_resumes_there_without_rollback_or_duplicates(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    canned = CANNED["project"]
    monkeypatch.setitem(CANNED, "project", lambda _root, _args: json.dumps({"error": "createProjectV2: forbidden"}))
    assert module.main(["--target", str(repo), "--no-profiles"]) == 1
    failed = results(capsys.readouterr().out, "2.4")
    assert failed == [
        "✗ 2.4 Project: createProjectV2: forbidden. Fix: fix the cause shown, then rerun /splice-init to resume at 2.4."
    ]
    # The files, branch and labels stay: nothing is rolled back.
    assert run_git(repo, "branch", "--show-current") == "splice/setup" and (repo / ".splice/config.json").is_file()
    assert run_git(repo, "status", "--porcelain") == ""
    monkeypatch.setitem(CANNED, "project", canned)
    assert module.main(["--target", str(repo)]) == 2
    resumed = capsys.readouterr().out
    assert "1 Check    ✓ 1.1 Earlier install · ✓ 1.2 Tools · ✓ 1.3 Repository · ✓ 1.4 Release" in resumed
    assert "2 Install  ✓ 2.1 SPLICE files · ✓ 2.2 Project files · ✓ 2.3 Labels · 2.4 Project" in resumed
    assert results(resumed, "1.1") == ["✓ 1.1 Earlier install: resuming the unfinished /splice-init run at 2.4"]
    assert [step for step, _ in steps(resumed)] == ["1.1", "2.4", "2.5", "2.6"]
    labels = [args for args in module.ran if args[:2] == ["github-setup", "labels"]]
    installs = [args for args in module.ran if args[0] == "install" and "--apply" in args]
    assert len(labels) == 1 and len(installs) == 1


@pytest.mark.spec("INSTALL-INIT-7")
def test_project_retry_preserves_identity_after_a_field_failure(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = installer(monkeypatch)
    created = []

    def setup(root: Path, args: tuple[str, ...]) -> str:
        recorded = json.loads((root / ".splice/config.json").read_text()).get("project") or {}
        if recorded.get("number"):
            assert recorded["number"] == 5
            return json.dumps({"action": "use", "project": recorded["url"], "name": "SPLICE - app", "number": 5})
        if "--apply" not in args:
            return project_lines(root, args)
        created.append(5)
        return project_lines(root, args) + '\n{"error":"field failed"}'

    monkeypatch.setitem(CANNED, "project", setup)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 1
    assert not run_git(repo, "status", "--porcelain")
    assert module.main(["--target", str(repo)]) == 2
    assert created == [5] and "2.5" in module.load_state(repo)["done"]


@pytest.mark.spec("INSTALL-INIT-7")
def test_a_partial_run_with_configuration_is_resumed_not_declared_installed(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    capsys.readouterr()
    assert (repo / ".splice/config.json").is_file()
    assert module.main(["--target", str(repo)]) == 2
    resumed = capsys.readouterr().out
    assert results(resumed, "1.1") == ["✓ 1.1 Earlier install: resuming the unfinished /splice-init run at 2.6"]


@pytest.mark.spec("INSTALL-INIT-8")
def test_the_default_branch_is_read_from_the_remote_never_guessed(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    run_git(repo, "switch", "-q", "-c", "feature")
    assert module.default_branch(repo) == "main"  # no origin/HEAD here: the remote's HEAD names it
    monkeypatch.setattr(
        module, "run", lambda *args, **_kwargs: "/x" if args[1:4] == ("-C", str(repo), "rev-parse") else ""
    )
    with pytest.raises(module.InitError, match="cannot read the repository's default branch"):
        module.default_branch(repo)


@pytest.mark.spec("INSTALL-INIT-8", "INSTALL-INIT-2")
def test_a_checkout_on_another_branch_installs_on_the_remote_default_branch_only(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run_git(repo, "switch", "-q", "-c", "feature")
    (repo / "feature.txt").write_text("unreviewed work\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "feature work")
    assert installer(monkeypatch).main(["--target", str(repo), "--no-profiles"]) == 2
    output = capsys.readouterr().out
    assert "default branch main (read from origin)" in results(output, "1.3")[0]
    assert run_git(repo, "merge-base", "splice/setup", "origin/main") == run_git(repo, "rev-parse", "origin/main")
    changed = run_git(repo, "diff", "--name-only", "origin/main...splice/setup").splitlines()
    assert "feature.txt" not in changed and "feature.txt" not in output
    assert json.loads(run_git(repo, "show", "splice/setup:.splice/config.json"))["defaultBranch"] == "main"


@pytest.mark.spec("INSTALL-INIT-8")
def test_an_unreadable_default_branch_stops_step_1_3_with_its_fix(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run_git(repo, "remote", "set-url", "origin", str(repo.parent / "gone.git"))
    github.update(defaultBranch=None)
    assert installer(monkeypatch).main(["--target", str(repo)]) == 1
    shown = results(capsys.readouterr().out, "1.3")
    assert len(shown) == 1 and shown[0].startswith("✗ 1.3 Repository: cannot read the repository's default branch")
    assert "rerun /splice-init to resume at 1.3" in shown[0] and "?" not in shown[0]


@pytest.mark.spec("INSTALL-INIT-9")
def test_a_missing_project_scope_stops_at_tools_before_anything_else(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    github.update(scopes=["repo"])
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo)]) == 1
    output = capsys.readouterr().out
    assert [step for step, _ in steps(output)] == ["1.1", "1.2"]
    assert results(output, "1.2") == [
        "✗ 1.2 Tools: gh lacks the `project` scope. Fix: run `gh auth refresh -s project`, then rerun /splice-init "
        "to resume at 1.2."
    ]
    assert module.ran == [] and [call[:2] for call in github.state["calls"]] == [["--version"], ["auth", "status"]]


@pytest.mark.spec("INSTALL-INIT-10")
def test_a_dirty_checkout_stops_at_repository_and_stays_as_it_is(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "README.md").write_text("# edited\n")
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo)]) == 1
    shown = results(capsys.readouterr().out, "1.3")
    assert shown == [
        "✗ 1.3 Repository: the checkout has 1 uncommitted change. Fix: commit or stash them so the checkout is clean "
        "(they stay yours), then rerun /splice-init to resume at 1.3."
    ]
    assert (repo / "README.md").read_text() == "# edited\n" and module.ran == []
    github.update(permission="WRITE")
    run_git(repo, "checkout", "README.md")
    assert module.main(["--target", str(repo)]) == 1
    assert "you have write rights on octo/app, not admin" in capsys.readouterr().out


@pytest.mark.spec("INSTALL-FLOW-2", "INSTALL-TOOL-3")
def test_only_an_uninferable_test_command_is_asked_and_overlaps_keep_their_defaults(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "tests").mkdir()
    (repo / "tests/test_app.py").write_text("def test_app():\n    assert True\n")
    (repo / ".github").mkdir()
    (repo / ".github/dependabot.yml").write_text("version: 2\nupdates: []\n")
    (repo / "docs").mkdir()
    (repo / "docs/README.md").write_text("# Our docs\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "project assets")
    run_git(repo, "push", "-q", "origin", "main")
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    asked = capsys.readouterr().out
    assert [step for step, _ in steps(asked)][-1] == "2.1"
    assert results(asked, "2.1") == [
        "? 2.1 SPLICE files: which command runs your existing tests (tests, tests/test_app.py)? Recommended: "
        "`python3 -m pytest` (your tests are Python files)."
    ]
    assert not (repo / ".splice").exists() and run_git(repo, "branch", "--show-current") == "main"
    assert module.main(["--target", str(repo), "--continue", "--test-command=python3 -m pytest"]) == 2
    output = capsys.readouterr().out
    assert [line for line in output.splitlines() if line.startswith("?")] == [results(output, "2.6")[0]]
    assert "✓ 2.1 SPLICE files: test plan: the checks suite runs `python3 -m pytest` (your answer)" in output
    assert "✓ 2.1 SPLICE files: delivery.statusPrefix `splice/delivery` (SPLICE's default; no SPLICE history)" in output
    shown = results(output, "2.2")
    assert any(line.startswith("✓ 2.2 Project files: kept your docs/README.md") for line in shown)
    assert any(
        line.startswith("✓ 2.2 Project files: kept your .github/dependabot.yml (dependency bot)") for line in shown
    )
    assert (repo / ".github/dependabot.yml").read_text() == "version: 2\nupdates: []\n"
    assert (repo / "docs/README.md").read_text() == "# Our docs\n"


@pytest.mark.spec("INSTALL-FLOW-3")
def test_a_declined_approval_submits_nothing_and_keeps_the_work(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    # An approval given before the summary was shown does not count.
    assert module.main(["--target", str(repo), "--approve", "--no-profiles"]) == 2
    assert results(capsys.readouterr().out, "2.6")[0].startswith("? 2.6")
    assert module.main(["--target", str(repo), "--continue", "--decline"]) == 1
    assert results(capsys.readouterr().out, "2.6")[0].startswith("↷ 2.6 Your approval: declined")
    assert github.state["pr"]["state"] is None and run_git(repo, "ls-remote", "origin", "splice/setup") == ""
    assert run_git(repo, "branch", "--show-current") == "splice/setup" and (repo / ".splice/config.json").is_file()
    assert [args[1] for args in module.ran if args[0] == "github-setup"] == ["labels", "project", "project", "alerts"]


@pytest.mark.spec("INSTALL-FLOW-4", "INSTALL-DISPLAY-2")
def test_merge_waits_for_a_required_review_shown_in_place(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch, doctor=DOCTOR)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    capsys.readouterr()
    github.update(reviews=["REVIEW_REQUIRED", "REVIEW_REQUIRED", "REVIEW_REQUIRED", "APPROVED"], requested=["lee"])
    github.update(approvedBy=["lee"])
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 0
    output = capsys.readouterr().out
    assert results(output, "3.2") == [
        "… 3.2 Review: waiting on a required review from lee (https://github.com/octo/app/pull/1)",
        "✓ 3.2 Review: approved by lee",
    ]
    merged = [index for index, call in enumerate(github.state["calls"]) if call[:2] == ["pr", "merge"]]
    approved = max(index for index, call in enumerate(github.state["calls"]) if call[:2] == ["pr", "view"])
    assert len(merged) == 1 and [step for step, _ in steps(output)].index("3.3") > 0
    assert approved > 0


@pytest.mark.spec("INSTALL-FLOW-4")
def test_a_failing_check_stops_before_review_and_merge(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch, doctor=DOCTOR)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    capsys.readouterr()
    github.update(checks=[[PASSED[0], {"name": GATE, "bucket": "fail", "link": "https://ci/1"}]])
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 1
    output = capsys.readouterr().out
    assert results(output, "3.1")[-1] == (
        f"✗ 3.1 Checks: {GATE} failed (https://ci/1). Fix: fix it on splice/setup and push, or rerun the check on "
        "GitHub, then rerun /splice-init to resume at 3.1."
    )
    assert [step for step, _ in steps(output)][-1] == "3.1"
    assert not [call for call in github.state["calls"] if call[:2] == ["pr", "merge"]]


@pytest.mark.spec("INSTALL-DOCTOR-18")
def test_a_failing_doctor_check_stops_at_4_2_without_a_handoff(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    failing = [*DOCTOR, {"check": "labels", "ok": False, "detail": "missing: agent-ready"}]
    module = installer(monkeypatch, doctor=failing)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    capsys.readouterr()
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 1
    output = capsys.readouterr().out
    shown = results(output, "4.2")
    assert "✓ 4.2 Doctor: config: .splice/config.json" in shown
    assert "✗ 4.2 Doctor: labels: missing: agent-ready" in shown
    assert shown[-1].endswith("then rerun /splice-init to resume at 4.2.")
    assert [step for step, _ in steps(output)][-1] == "4.2" and "finalize-setup" not in output


@pytest.mark.spec("INSTALL-PROJECT-3", "INSTALL-PROJECT-2")
def test_a_numbered_project_is_checked_before_anything_is_written(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    real = module.Init.splice

    def refuse(self: Any, *args: str, entry: Path | None = None) -> tuple[int, str]:
        if args[:2] == ("github-setup", "project"):
            assert "--proposed-config" in args and args[args.index("--number") + 1] == "4"
            assert not (self.root / ".splice").exists()
            refusal = "The numbered Project must already have a Board grouped by Status; omit the Project number"
            return 2, json.dumps({"error": refusal})
        return tuple(real(self, *args, entry=entry))

    monkeypatch.setattr(module.Init, "splice", refuse)
    before = run_git(repo, "show-ref")
    assert module.main(["--target", str(repo), "--project-number", "4", "--no-profiles"]) == 1
    shown = results(capsys.readouterr().out, "2.1")
    assert shown[0].startswith("✗ 2.1 SPLICE files: The numbered Project must already have a Board grouped by Status")
    assert "omit the Project number so installation creates a new complete SPLICE Project" in shown[0]
    assert not (repo / ".splice").exists() and run_git(repo, "status", "--porcelain") == ""
    assert run_git(repo, "show-ref") == before and run_git(repo, "branch", "--show-current") == "main"


@pytest.mark.spec("INSTALL-INIT-4")
def test_a_tag_not_holding_its_release_is_refused_before_writes(
    repo: Path, tmp_path: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path / "other", "1.2.3")
    run_git(source, "tag", "v1.2.4")
    monkeypatch.setenv(release.SOURCE, str(source))
    assert installer(monkeypatch).main(["--target", str(repo), "--version", "1.2.4"]) == 1
    shown = results(capsys.readouterr().out, "1.4")
    assert shown[0].startswith("✗ 1.4 Release: SPLICE's tag v1.2.4 does not hold release 1.2.4")
    assert run_git(repo, "status", "--porcelain") == "" and run_git(repo, "branch", "--show-current") == "main"


@pytest.mark.spec("INSTALL-INIT-4")
def test_without_a_named_version_the_latest_release_is_resolved_and_verified(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert installer(monkeypatch).main(["--target", str(repo)]) == 2
    shown = results(capsys.readouterr().out, "1.4")
    assert re.fullmatch(
        rf"✓ 1\.4 Release: SPLICE {re.escape(VERSION)}: tag v{re.escape(VERSION)} holds commit "
        rf"[0-9a-f]{{12}} and declares {re.escape(VERSION)}",
        shown[0],
    )


@pytest.mark.spec("INSTALL-INIT-6")
def test_releases_before_0_28_0_are_refused(
    repo: Path, tmp_path: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path / "old", "0.27.0")
    monkeypatch.setenv(release.SOURCE, str(source))
    assert installer(monkeypatch).main(["--target", str(repo), "--version", "0.27.0"]) == 1
    shown = results(capsys.readouterr().out, "1.4")
    assert shown[0].startswith(
        "✗ 1.4 Release: SPLICE versions before 0.28.0 can't be installed with /splice-init, not 0.27.0."
    )
    assert run_git(repo, "status", "--porcelain") == "" and run_git(repo, "branch", "--show-current") == "main"


EXISTING_CI = """name: CI
on:
  pull_request:
  push:
    branches: [main]
jobs:
  lint:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - run: make lint
  unit:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - run: make unit
  e2e:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - run: make e2e
"""


def wired_job(name: str) -> str:
    return (
        f"  {name}:\n    needs: scope\n    if: contains(fromJSON(needs.scope.outputs.suites), '{name}')\n"
        "    runs-on: ubuntu-22.04\n    steps:\n      - uses: actions/checkout@v4\n        with:\n"
        f"          ref: ${{{{ inputs.ref || github.sha }}}}\n      - run: make {name}\n\n"
    )


@pytest.mark.spec("INSTALL-ADOPT-9", "INSTALL-FLOW-1")
def test_existing_ci_is_wired_under_scope_and_the_gate_inside_the_setup_pr(
    repo: Path, github: GitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".github/workflows").mkdir(parents=True)
    (repo / ".github/workflows/ci.yml").write_text(EXISTING_CI)
    (repo / "Makefile").write_text("test:\n\techo ok\nlint unit e2e:\n\techo $@\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "existing CI")
    run_git(repo, "push", "-q", "origin", "main")
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 3
    output = capsys.readouterr().out
    shown = results(output, "2.2")
    assert '✓ 2.2 Project files: kept your CI runner "ubuntu-22.04" as ci.runsOn for SPLICE\'s jobs' in shown
    for job in ("lint", "unit", "e2e"):
        assert f"✓ 2.2 Project files: found existing CI: job {job} → suite {job} (pr, full)" in shown
    assert shown[-1] == (
        "… 2.2 Project files: wiring your existing CI under SPLICE's scope and gate in .github/workflows/pr-merge.yml "
        "(jobs lint, unit, e2e)"
    )
    proposal = json.loads(
        (Path(run_git(repo, "rev-parse", "--absolute-git-dir")) / "splice-init-proposal.json").read_text()
    )
    assert set(proposal["proposal"]["suites"]) == {"lint", "unit", "e2e"}

    # The installer agent wires the jobs as the skill says, then continues.
    config = json.loads((repo / ".splice/config.json").read_text())
    for name in ("lint", "unit", "e2e"):
        config["ci"]["suites"][name] = {"jobs": [name], "stages": ["local", "pr", "full"], "local": f"make {name}"}
        config["ci"]["areas"]["full"].append(name)
    (repo / ".splice/config.json").write_text(json.dumps(config, indent=2) + "\n")
    merge = (repo / ".github/workflows/pr-merge.yml").read_text()
    merge = merge.replace('  # Suite "specs"', "".join(map(wired_job, ("lint", "unit", "e2e"))) + '  # Suite "specs"')
    merge = merge.replace("needs: [scope, test, specs]", "needs: [scope, test, specs, lint, unit, e2e]")
    (repo / ".github/workflows/pr-merge.yml").write_text(merge)
    (repo / ".github/workflows/ci.yml").write_text(EXISTING_CI.replace("  pull_request:\n", ""))
    assert module.main(["--target", str(repo), "--continue"]) == 2
    output = capsys.readouterr().out
    shown = results(output, "2.2")
    for check in ("pr-workflow", "test-plan", "workflow-runners", "gate-needs", "scope-control", "candidate-checkout"):
        assert any(line.startswith(f"✓ 2.2 Project files: {check}: ") for line in shown), check
    assert any(line.startswith("✓ 2.2 Project files: a change to ") for line in shown)
    assert shown[-1] == "✓ 2.2 Project files: existing CI wired under SPLICE's scope and gate"
    wired = run_git(repo, "log", "--format=%H", "--fixed-strings", "--grep", "existing CI wired under the gate")
    committed = run_git(repo, "show", "--name-only", "--format=%s", wired).splitlines()
    assert committed[0] == f"Install SPLICE {VERSION}: existing CI wired under the gate"
    assert {".github/workflows/pr-merge.yml", ".github/workflows/ci.yml", ".splice/config.json"} <= set(committed)
    assert [step for step, _ in steps(output)][-1] == "2.6"

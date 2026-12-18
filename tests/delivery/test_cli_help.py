"""Role CLI arguments: each help states whether it takes a file path, a revision or a literal value; dispatch reserves
or records the Lead chat; the queue push waits for its hook and leaves the local branch tracking origin/<issue>."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from conftest import cli_module, run_git
from delivery import github

if TYPE_CHECKING:
    import argparse


def load_parser(script: str) -> argparse.ArgumentParser:
    spec = importlib.util.spec_from_file_location(f"cli_help_{Path(script).stem}", cli_module(script))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    parser: argparse.ArgumentParser = module.parser()
    return parser


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (None, ["Literal positive", "File path"]),
        ("start", ["Literal dispatch token", "HEAD at the current remote default-branch commit"]),
        ("proof", ["File path", "proof_template", "verbatim", "evidence is a list"]),
        ("queue", ["File path", "UTF-8", "Lead-authored", "template", "sole closing reference"]),
        (
            "pause",
            [
                "Literal short public reason",
                "Optional literal originating Assistant",
                "Literal direct-human case",
                "Literal question",
                "Flag, no value",
                "Literal estimated",
            ],
        ),
        ("answer", ["File path to JSON", "amendment"]),
        ("resume", ["revision identifier sha256:<digest>", "not a file path", "File path to JSON"]),
        ("complete", ["revision identifier sha256:<digest>", "not a file path"]),
        ("close", ["File path to JSON"]),
        ("report", ["File path to UTF-8", "Literal reference of the notification"]),
    ],
)
@pytest.mark.spec("LIFE-STATUS-6")
def test_lead_argument_help_states_value_kind(
    command: str | None, expected: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    parser = load_parser("lead.py")
    argv = ["--help"] if command is None else ["--issue", "7", command, "--help"]
    with pytest.raises(SystemExit) as exited:
        parser.parse_args(argv)
    assert exited.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    for text in expected:
        assert text in help_text
    if command == "resume":
        parsed = parser.parse_args(["--issue", "7", "resume", "--contract", "sha256:abc", "--answer", "answer.json"])
        assert parsed.answer == Path("answer.json") and parsed.contract == "sha256:abc"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("file", ["Literal issue title", "File path"]),
        ("intake", ["--issue"]),
        ("validate", ["File path"]),
        ("approve", ["revision identifier sha256:<digest>", "not a file path", "Literal"]),
        ("amend", ["File path", "revision identifier sha256:<digest>"]),
        ("dispatch", ["Literal link of this Assistant chat", "Literal exact native link of the created Lead chat"]),
    ],
)
@pytest.mark.spec("LIFE-STATUS-6")
def test_assistant_argument_help_states_value_kind(
    command: str, expected: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        load_parser("assistant.py").parse_args(["--issue", "7", command, "--help"])
    assert exited.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    for text in expected:
        assert text in help_text


def test_dispatch_reserves_or_records_the_lead_chat_and_start_takes_the_token() -> None:
    parser = load_parser("assistant.py")
    args = parser.parse_args(["--issue", "7", "dispatch", "--assistant", "agent-host-session://a"])
    assert args.assistant == "agent-host-session://a" and args.lead is None
    assert parser.parse_args(["--issue", "7", "dispatch", "--lead", "agent-host-session://l"]).lead
    for argv in (["dispatch"], ["dispatch", "--assistant", "a", "--lead", "l"], ["withdraw", "--source", "s"]):
        with pytest.raises(SystemExit) as refused:
            parser.parse_args(["--issue", "7", *argv])
        assert refused.value.code == 2
    lead = load_parser("lead.py")
    assert lead.parse_args(["--issue", "7", "start", "--token", "t"]).token == "t"
    for argv in (["start"], ["proof-plan", "--plan", "p.json"], ["report", "--message", "m"]):
        with pytest.raises(SystemExit):
            lead.parse_args(["--issue", "7", *argv])


def test_other_git_commands_keep_their_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def timed_out(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs["timeout"] == 60
        raise subprocess.TimeoutExpired(args, 60)

    monkeypatch.setattr(github.subprocess, "run", timed_out)
    with pytest.raises(github.UnavailableError, match="git fetch .* did not complete"):
        github.GitRepo("/repo").fetch("trunk")


def test_the_queue_push_leaves_the_local_branch_tracking_the_issue_branch(repo: Path) -> None:
    worktree = repo.parent / "lead"
    run_git(repo, "worktree", "add", "-q", "-b", "agents/x", str(worktree))
    (worktree / "feature.txt").write_text("x\n")
    run_git(worktree, "add", ".")
    run_git(worktree, "commit", "-qm", "feature")
    github.GitRepo(str(worktree)).push("7")
    assert run_git(worktree, "rev-parse", "--abbrev-ref", "agents/x@{upstream}") == "origin/7"
    assert run_git(worktree, "ls-remote", "origin", "refs/heads/7").split()[0] == run_git(worktree, "rev-parse", "HEAD")


def test_a_rejected_push_reports_the_hook_message(repo: Path) -> None:
    hook = repo / ".git/hooks/pre-push"
    hook.write_text("#!/bin/sh\necho 'pre-push hook rejected' >&2\nexit 1\n")
    hook.chmod(0o755)
    (repo / "feature.txt").write_text("x\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-qm", "feature")
    with pytest.raises(github.UnavailableError, match="pre-push hook rejected"):
        github.GitRepo(str(repo)).push("7")


@pytest.mark.parametrize(
    ("environment", "configured", "expected"),
    [
        ({"GIT_SSH_COMMAND": "ssh -i key"}, None, "ssh -i key -o BatchMode=yes"),
        ({}, "ssh -p 2222", "ssh -p 2222 -o BatchMode=yes"),
        ({}, None, "ssh -o BatchMode=yes"),
        ({"GIT_SSH": "/usr/bin/plink"}, None, None),
    ],
)
def test_network_git_commands_never_prompt(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    environment: dict[str, str],
    configured: str | None,
    expected: str | None,
) -> None:
    """Remote git commands get no terminal prompt, no stdin and batch-mode ssh, extending the ssh command git uses."""
    for name in ("GIT_SSH_COMMAND", "GIT_SSH"):
        monkeypatch.delenv(name, raising=False)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    if configured is not None:
        run_git(repo, "config", "core.sshCommand", configured)
    seen: dict[str, dict[str, object]] = {}
    real = subprocess.run

    def spy(args: list[str], **kwargs: object) -> object:
        seen[args[3]] = kwargs
        return real(args, **kwargs)  # type: ignore[call-overload]

    monkeypatch.setattr(github.subprocess, "run", spy)
    assert github._run_git(str(repo), "ls-remote", "origin", "refs/heads/main").returncode == 0
    remote = seen["ls-remote"]
    env = remote["env"]
    assert isinstance(env, dict) and env["GIT_TERMINAL_PROMPT"] == "0" and remote["stdin"] == subprocess.DEVNULL
    assert env.get("GIT_SSH_COMMAND") == expected

"""Spec proofs for the command line, the own-diff digest and the Factory Assistant's budget and model rules."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from conftest import ENTRY, ROOT, VERSION, run_git
from delivery import ci as splice_ci
from delivery import install
from delivery.github import GitRepo

if TYPE_CHECKING:
    from pathlib import Path


def flat(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.spec("CLI-ENTRY-1")
def test_an_unknown_command_prints_the_usage_to_stderr_and_exits_2(repo: Path) -> None:
    ran = subprocess.run(
        [sys.executable, str(ENTRY), "leed", "--issue", "4", "status"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert ran.returncode == 2 and ran.stdout == ""
    assert "unknown command 'leed'" in ran.stderr and "Usage: splice.py <command>" in ran.stderr


@pytest.mark.spec("CLI-TOOL-1")
def test_a_blocked_ci_action_prints_the_reason_and_annotates_the_run(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = {"schemaVersion": 1, "spliceVersion": VERSION, "ci": {"suites": {"checks": ["test"]}}}
    (repo / ".splice").mkdir(parents=True)
    (repo / ".splice/config.json").write_text(json.dumps(config))
    monkeypatch.chdir(repo)
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    assert splice_ci.main(["promote", "--tag", "v1.2.0-preview.3"]) == 2
    out, err = capsys.readouterr()
    annotation, result = out.splitlines()
    assert annotation == "::error title=Promote failed::promote requires --run"
    assert json.loads(result) == {"blocked": "promote requires --run"} and "promote requires --run" in err
    assert splice_ci.main(["scope"]) == 2
    out, err = capsys.readouterr()
    reason = json.loads(out)["blocked"]
    assert reason and "::error" not in out and err == f"BLOCKED: {reason}\n"


def doctor_lines(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> tuple[int, list]:
    """Doctor on an installed repository with `gh` unavailable, as its JSON lines."""
    assert (
        install.install_main(
            [
                "--target",
                str(repo),
                "--commit",
                "c" * 40,
                "--apply",
                "--status-prefix",
                "splice/delivery",
                "--issue-binding-key",
                "splice-issue",
            ]
        )
        == 0
    )
    assert install.setup_main(["--target", str(repo), "--apply"]) == 0
    capsys.readouterr()
    real = subprocess.run

    def gh_offline(command: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[0] == "gh":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", gh_offline)
    code = install.doctor(repo)
    return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.mark.spec("CLI-TOOL-2", "INSTALL-DOCTOR-18")
def test_doctor_prints_one_line_per_check_one_recommendation_and_the_unfinished_setup_and_fails_on_a_failed_check(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, lines = doctor_lines(repo, monkeypatch, capsys)
    checks = [line for line in lines if "check" in line]
    recommendation = next(line for line in lines if "recommendation" in line)
    assert [line for line in lines if "check" not in line] == [recommendation, lines[-1]]
    failing = {line["check"] for line in checks if not line["ok"]}
    assert set(lines[-1]) == {"finalize-setup"} and set(lines[-1]["finalize-setup"]) == failing & set(
        install.FINALIZE_CHECKS
    )
    assert all(set(line) == {"check", "ok", "detail"} for line in checks)
    assert any(line["check"] == "gh-auth" and line["ok"] is False for line in checks)
    assert code == 1


@pytest.mark.spec("BUDGET-PROFILE-4")
def test_doctor_recommends_execution_profiles_when_they_are_off(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _code, lines = doctor_lines(repo, monkeypatch, capsys)
    (recommendation,) = [line for line in lines if "recommendation" in line]
    assert recommendation["recommendation"] == "execution-profiles" and recommendation["enabled"] is False
    assert "Tier and Budget still apply" in recommendation["detail"]


ASSISTANT_RULES = ROOT / "kit/.github/skills/splice-factory-assistant/references/dispatch.md"


@pytest.mark.spec("BUDGET-PAUSE-3")
def test_the_assistant_extends_budgets_only_under_a_delegation_and_otherwise_points_to_the_lead() -> None:
    text = flat(ASSISTANT_RULES.read_text(encoding="utf-8"))
    row = next(line for line in text.split("| A Lead needs more Budget")[1:])
    assert "Only within an existing scoped delegation covering budgets and that limit: authorize the extension" in row
    assert "tell the human in your next reply" in row and "with no pause or form" in row
    assert "Otherwise the extend-or-stop decision is the human's, in the Lead's own direct-human form" in row
    assert "point to the waiting Lead, never re-ask it" in row


@pytest.mark.spec("BUDGET-PROFILE-5")
def test_the_assistant_never_changes_the_tier_to_model_mapping_without_the_human() -> None:
    text = flat(ASSISTANT_RULES.read_text(encoding="utf-8"))
    assert "Never change the Tier-to-model mapping (`executionProfiles`) without the human." in text


def git(root: Path, *args: str) -> str:
    return run_git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", *args)


@pytest.mark.spec("REC-PROOF-1")
def test_the_own_diff_digest_is_the_raw_entries_then_the_binary_patch_without_renames(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "moved.txt").write_text("line\n" * 20)
    (root / "data.bin").write_bytes(bytes(range(256)))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "switch", "-qc", "work")
    git(root, "mv", "moved.txt", "renamed.txt")
    (root / "data.bin").write_bytes(bytes(range(255, -1, -1)))
    (root / "b.py").write_text("b\n")
    (root / ".gitattributes").write_text("*.txt diff=shout\n")
    git(root, "config", "diff.shout.textconv", "tr a-z A-Z")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "own")
    tip = git(root, "rev-parse", "HEAD")
    git(root, "switch", "-q", "main")
    (root / "later.md").write_text("later\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "main moves on")
    main = git(root, "rev-parse", "HEAD")
    repo = GitRepo(str(root))
    base = repo.merge_base(main, tip)
    assert base == git(root, "rev-parse", "HEAD~1")

    def out(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, check=True).stdout

    plain = ("diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--full-index")
    raw = [entry for entry in out(*plain, "--raw", "-z", base, tip).split(b"\0:") if entry]
    entries = sorted(entry.strip(b"\0").lstrip(b":") for entry in raw)
    assert len(entries) == 5
    patch = out(*plain, "--binary", base, tip)
    assert b"rename from" not in patch and b"LINE" not in patch and b"GIT binary patch" in patch
    expected = hashlib.sha256(b"raw\0" + b"\0".join(entries) + b"\0patch\0" + patch).hexdigest()
    assert repo.diff_digest(base, tip) == f"sha256:{expected}"


@pytest.mark.spec("CONFIG-PLAN-1")
def test_a_declared_test_plan_replaces_the_default_suites_and_areas_whole() -> None:
    from delivery.common import merged_config

    plan = {
        "suites": {"check": {"jobs": ["check"], "stages": ["pr"]}, "specs": {"jobs": ["specs"], "stages": ["pr"]}},
        "areas": {"docs": [], "full": ["*"]},
    }
    merged = merged_config({"ci": plan, "labels": {"queued": "in-ci"}})
    assert set(merged["ci"]["suites"]) == {"check", "specs"} and set(merged["ci"]["areas"]) == {"docs", "full"}
    assert merged["labels"]["queued"] == "in-ci" and merged["labels"]["ready"] == "agent-ready"

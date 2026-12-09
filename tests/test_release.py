"""One SPLICE per repository (K1), fetching releases (install and upgrade only), the CI kit check and platforms."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_install import COMMIT, CONFIG, SPLICE, release_source

from conftest import CLI, ENTRY, KIT, ROOT, VERSION, run_git
from delivery import ci, common, install, release
from delivery.common import BlockedError
from delivery.kit import kit_files, owned_files

PIN_PATH = ".splice/config.json"


def installed(repo: Path, commit: str = COMMIT, *, push: bool = True) -> None:
    """SPLICE installed from this kit and merged on origin/main."""
    assert (
        install.install_main(
            [
                "--target",
                str(repo),
                "--commit",
                commit,
                "--apply",
                "--status-prefix",
                "splice/delivery",
                "--issue-binding-key",
                "splice-issue",
            ]
        )
        == 0
    )
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Install SPLICE")
    if push:
        run_git(repo, "push", "-q", "origin", "main")


@pytest.fixture
def quiet(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> pytest.CaptureFixture[str]:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv(common.DISPATCHED, raising=False)
    return capsys


def splice(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    environment = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    return subprocess.run(
        [sys.executable, str(ENTRY), *args],
        cwd=cwd,
        env={**environment, **(env or {})},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


@pytest.mark.spec("PIN-RUN-1", "PIN-RUN-3")
def test_a_newer_checkout_runs_the_default_branchs_splice_extracted_once_per_tree(
    repo: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    assert release.dispatch("status", ["--target", str(repo)]) is None  # equal: runs here
    monkeypatch.setattr(release, "splice_version", lambda: "99.0.0")  # an upgrade Lead's newer checkout
    entry = release.dispatch("status", ["--target", str(repo)])
    tree = run_git(repo, "rev-parse", "origin/main:.github/skills/splice-cli")
    assert entry == repo / ".git/splice/engines" / tree / release.ENTRY_PATH
    assert json.loads((entry.parents[1] / "version.json").read_text())["version"] == VERSION
    stamp = entry.stat().st_mtime_ns
    assert release.dispatch("lead", ["--target", str(repo)]) == entry and entry.stat().st_mtime_ns == stamp
    seen: list[list[str]] = []
    monkeypatch.setattr(release.os, "execve", lambda _exe, argv, env: seen.append([*argv, env[common.DISPATCHED]]))
    release.hand_over(entry, "lead", ["--issue", "7", "status"])
    assert seen == [[sys.executable, str(entry), "lead", "--issue", "7", "status", "1"]]
    monkeypatch.setenv(common.DISPATCHED, "1")
    assert release.dispatch("status", ["--target", str(repo)]) is None  # the handed-over engine runs itself


@pytest.mark.spec("PIN-RUN-2")
def test_the_checkout_is_the_commands_target_else_the_current_directory(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    monkeypatch.setattr(release, "splice_version", lambda: "99.0.0")
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(outside)
    assert release.dispatch("doctor", []) is None  # not a checkout: runs here
    assert release.dispatch("doctor", ["--target", str(repo)]) is not None
    assert release.dispatch("doctor", [f"--target={repo}"]) is not None
    monkeypatch.chdir(repo)
    assert release.dispatch("status", []) is not None


@pytest.mark.spec("PIN-RUN-1", "INSTALL-UPGRADE-2", "PIN-SELF-1")
def test_an_installed_factory_engine_is_not_exempt_because_its_source_kit_has_the_same_version(
    repo: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    shutil.copytree(KIT, repo / "kit")
    monkeypatch.setattr(common, "SKILL_ROOT", repo / ".github/skills/splice-cli")
    monkeypatch.setattr(release, "splice_version", lambda: "99.0.0")
    source_manifest = repo / "kit/.github/skills/splice-cli/version.json"
    source_manifest.write_text(source_manifest.read_text().replace(VERSION, "99.0.0"))
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")
    assert release.dispatch("lead", ["--target", str(repo), "--issue", "9", "status"]) is not None
    monkeypatch.setattr(common, "SKILL_ROOT", repo / "kit/.github/skills/splice-cli")
    assert release.dispatch("specs", ["--target", str(repo)]) is None
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(common, "SKILL_ROOT", CLI)  # canary code in a sibling SPLICE source checkout
    common.check_pin({"spliceVersion": VERSION}, repo)


@pytest.mark.spec("PIN-RUN-5", "INSTALL-TEAM-3")
@pytest.mark.spec("CLI-CONTEXT-4")
def test_an_older_checkout_refuses_until_pulled(repo: Path, quiet: pytest.CaptureFixture[str]) -> None:
    installed(repo)
    config = json.loads((repo / PIN_PATH).read_text())
    (repo / PIN_PATH).write_text(json.dumps({**config, "spliceVersion": "99.0.0"}))
    run_git(repo, "commit", "-qam", "Upgrade SPLICE")
    run_git(repo, "push", "-q", "origin", "main")
    run_git(repo, "reset", "-q", "--hard", "HEAD~1")  # this checkout has not pulled the upgrade
    ran = splice(repo, "status", "--issue", "7", "--role", "lead")
    assert ran.returncode == 3, ran.stderr
    assert "but main pins 99.0.0: pull main and start a new chat" in json.loads(ran.stdout)["error"]


@pytest.mark.spec("PIN-CI-1", "PIN-INSTALL-1")
def test_ci_and_install_never_hand_over(
    repo: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    monkeypatch.setattr(release, "splice_version", lambda: "99.0.0")
    assert release.dispatch("install", ["--target", str(repo)]) is None
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert release.dispatch("ci", ["scope"]) is None


@pytest.mark.spec("PIN-RUN-7")
def test_splice_writes_no_bytecode_beside_its_committed_code(tmp_path: Path) -> None:
    copy = tmp_path / "splice-cli"
    shutil.copytree(CLI, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    ran = subprocess.run(
        [sys.executable, str(copy / "scripts/splice.py"), "usage", "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env={key: value for key, value in os.environ.items() if key != "PYTHONDONTWRITEBYTECODE"},
    )
    assert ran.returncode == 0, ran.stderr
    assert not list(copy.rglob("__pycache__")) and not list(copy.rglob("*.pyc"))


@pytest.mark.spec("PIN-RUN-4", "INSTALL-INIT-4")
def test_a_fetched_release_must_be_its_tags_commit_and_hold_its_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    with release.release_checkout(VERSION, sha) as (tree, commit):
        assert commit == sha and (tree / "kit" / release.ENTRY_PATH).is_file()
        folder = tree
    assert not folder.exists()  # removed afterwards: no cache
    with pytest.raises(BlockedError, match=f"points to {sha}, not the pinned commit"):
        with release.release_checkout(VERSION, "d" * 40):
            pass
    wrong, _ = release_source(tmp_path / "wrong", "1.2.3")
    run_git(wrong, "tag", "v1.2.4")
    monkeypatch.setenv(release.SOURCE, str(wrong))
    with pytest.raises(BlockedError, match="tag v1.2.4 does not hold release 1.2.4"):
        with release.release_checkout("1.2.4"):
            pass
    with pytest.raises(BlockedError, match="no release tag v9.9.9"):
        with release.release_checkout("9.9.9"):
            pass


def newer_kit(kit: Path) -> None:
    """Release 99.0.0's kit: one skill changed, one reference gone, a new skill."""
    lead = kit / ".github/skills/splice-delivery-lead/SKILL.md"
    lead.write_text(lead.read_text() + "\nA rule of 99.0.0.\n")
    (kit / ".github/skills/splice-delivery-lead/references/runtime.md").unlink()
    (kit / ".github/skills/splice-next").mkdir()
    (kit / ".github/skills/splice-next/SKILL.md").write_text("---\nname: splice-next\n---\n")


@pytest.mark.spec("INSTALL-UPGRADE-2", "INSTALL-FILES-3", "INSTALL-FILES-4", "PIN-INSTALL-3", "PIN-DOCTOR-2")
def test_upgrade_runs_the_target_releases_install_moving_files_pin_commit_and_tags_together(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    assert install.setup_main(["--target", str(repo), "--apply"]) == 0
    source, sha = release_source(tmp_path, "99.0.0", newer_kit)
    monkeypatch.setenv(release.SOURCE, str(source))
    before = run_git(repo, "status", "--porcelain")
    assert install.upgrade_main(["99.0.0", "--target", str(repo)]) == 0
    assert run_git(repo, "status", "--porcelain") == before  # a preview writes nothing
    assert install.upgrade_main(["99.0.0", "--target", str(repo), "--apply"]) == 0
    assert owned_files(repo) == kit_files(source / "kit")
    assert not (repo / ".github/skills/splice-delivery-lead/references/runtime.md").exists()
    config = json.loads((repo / CONFIG).read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == ("99.0.0", sha)
    ok, detail = install.pin_status(repo, config)
    assert not ok and "expected until the upgrade merges" in detail
    workflows = "".join(path.read_text() for path in (repo / ".github/workflows").glob("*.yml"))
    assert f"{SPLICE}/.github/workflows/splice-scope.yml@v99.0.0" in workflows and f"@v{VERSION}" not in workflows


@pytest.mark.spec("INSTALL-UPGRADE-4", "INSTALL-UPGRADE-5", "INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9", "WF-PROMOTE-2")
def test_upgrade_previews_then_migrates_release_names_preserving_project_jobs_and_settings(
    repo: Path, tmp_path: Path, capfd: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import yaml

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv(common.DISPATCHED, raising=False)
    installed(repo)
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    legacy = workflows / "preview-release-bless.yml"
    text = (ROOT / "tests/fixtures/release-0.28.1/workflows/preview-release-bless.yml").read_text()
    for old, new in {
        "{{SPLICE_REPOSITORY}}": SPLICE,
        "{{SPLICE_VERSION}}": VERSION,
        "{{DEFAULT_BRANCH}}": "main",
        "{{RUNS_ON}}": '\'["self-hosted", "linux"]\'',
    }.items():
        text = text.replace(old, new)
    custom = (
        "  announce:\n"
        "    needs:\n      - bless\n"
        "    if: needs.bless.result == 'success' && needs['bless'].result == 'success'\n"
        "    runs-on: ubuntu-latest\n"
        "    env:\n      PROJECT: unchanged\n"
        "    steps:\n      - run: echo project announcement\n"
        "  verify-command:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: python3 .github/skills/splice-cli/scripts/splice.py ci bless-candidate --tag example\n"
    )
    legacy.write_text(text + custom)
    comment = workflows / "preview-release-promote.yml"
    comment.write_text(
        "name: Preview Release Comment\npermissions:\n  contents: read\n"
        "concurrency:\n  group: bless-release\n  cancel-in-progress: false\njobs:\n"
        f"  bless:\n    uses: {SPLICE}/.github/workflows/splice-promote.yml@v{VERSION}\n"
        "    permissions:\n      contents: write\n      actions: read\n      issues: write\n"
        "    with:\n      runs-on: ubuntu-latest\n"
    )
    reference = workflows / "project.yml"
    reference.write_text(
        "on:\n  workflow_run:\n    workflows: [Preview Release Bless]\n"
        "jobs:\n  project:\n    uses: ./.github/workflows/preview-release-bless.yml\n"
        f"  scope:\n    uses: {SPLICE}/.github/workflows/splice-scope.yml@v{VERSION}\n"
    )
    before = {path: path.read_bytes() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts}
    source, sha = release_source(tmp_path, "99.0.0")
    monkeypatch.setenv(release.SOURCE, str(source))
    capfd.readouterr()
    assert install.upgrade_main(["99.0.0", "--target", str(repo)]) == 0
    preview = capfd.readouterr().out
    assert all(path.read_bytes() == data for path, data in before.items())
    assert not (workflows / "preview-release-manual-promote.yml").exists()
    for old, new in (
        ("ci bless-candidate", "ci promote-candidate"),
        ("splice-bless.yml", "splice-release-promote.yml"),
    ):
        assert old.split()[-1] in preview and new.split()[-1] in preview
    assert "Preview Release Manual Promote" in preview and "preview-release-manual-promote.yml" in preview
    assert install.upgrade_main(["99.0.0", "--target", str(repo), "--apply"]) == 0
    capfd.readouterr()
    moved = (workflows / "preview-release-manual-promote.yml").read_text()
    manual = yaml.safe_load(moved)
    original = yaml.safe_load(text + custom)
    expected_release = original["jobs"]["bless"]
    expected_release["uses"] = f"{SPLICE}/.github/workflows/splice-release-promote.yml@v99.0.0"
    assert manual["jobs"]["promote"] == expected_release
    assert manual["jobs"]["announce"]["needs"] == ["promote"]
    assert (
        manual["jobs"]["announce"]["if"] == "needs.promote.result == 'success' && needs['promote'].result == 'success'"
    )
    assert manual["jobs"]["announce"]["steps"] == original["jobs"]["announce"]["steps"]
    assert manual["jobs"]["announce"]["env"] == {"PROJECT": "unchanged"}
    assert manual["permissions"] == original["permissions"]
    assert manual[True] == original[True] and manual["concurrency"]["group"] == "promote-release"
    assert "ci promote-candidate --tag example" in moved and not legacy.exists()
    assert yaml.safe_load(comment.read_text())["name"] == "Preview Release Comment Promote"
    assert "Preview Release Manual Promote" in reference.read_text()
    assert "preview-release-manual-promote.yml" in reference.read_text()
    config = json.loads((repo / CONFIG).read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == ("99.0.0", sha)
    assert owned_files(repo) == kit_files(source / "kit")
    assert install.upgrade_main(["99.0.0", "--target", str(repo)]) == 0
    assert '"renames"' not in capfd.readouterr().out


@pytest.mark.spec("INSTALL-PLATFORM-1", "INSTALL-DOCTOR-17")
def test_splice_runs_on_linux_macos_and_wsl2_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert common.platform_problem("Linux", "6.8.0-48-generic") is None
    assert common.platform_problem("Linux", "5.15.153.1-microsoft-standard-WSL2") is None
    assert common.platform_problem("Darwin", "24.1.0") is None
    assert "WSL 1" in str(common.platform_problem("Linux", "4.4.0-19041-Microsoft"))
    assert "use WSL2 on Windows" in str(common.platform_problem("Windows", "10"))
    import splice as entry

    monkeypatch.setattr(common, "platform_problem", lambda: "SPLICE runs on Linux, macOS and WSL2, not Windows")
    assert entry.main(["status", "--issue", "7", "--role", "lead"]) == 3
    assert "not Windows" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.spec("PIN-CI-2")
def test_the_scope_jobs_kit_check_refuses_files_or_a_commit_other_than_the_called_release(
    repo: Path, quiet: pytest.CaptureFixture[str]
) -> None:
    installed(repo, push=False)
    config = json.loads((repo / CONFIG).read_text())
    assert ci.kit_check(repo, KIT, COMMIT, config) == {"state": "passed", "files": len(kit_files(KIT))}
    with pytest.raises(BlockedError, match=f"the pin records commit {COMMIT}, but the release is"):
        ci.kit_check(repo, KIT, "d" * 40, config)
    form = repo / install.CONTRACT_FORM
    form.write_text(form.read_text() + "# edited\n")
    with pytest.raises(BlockedError, match=f"differs {install.CONTRACT_FORM}.*splice.py upgrade"):
        ci.kit_check(repo, KIT, COMMIT, config)
    scope = (ROOT / ".github/workflows/splice-scope.yml").read_text()
    assert "if: inputs.check-kit" in scope and "ci kit-check --kit ../splice/kit\n" in scope
    assert "job.workflow_sha }}\n" not in scope.split("Check SPLICE's files", 1)[1].split("- name:", 1)[0]


@pytest.mark.spec("PIN-CI-2")
def test_the_kit_check_compares_the_pin_with_the_release_tags_commit_not_the_tag_object(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str]
) -> None:
    source, sha = release_source(tmp_path)  # tagged with an annotated tag, as promote tags releases
    assert run_git(source, "rev-parse", f"v{VERSION}") != sha
    installed(repo, sha, push=False)
    config = json.loads((repo / CONFIG).read_text())
    assert ci.kit_check(repo, source / "kit", None, config)["state"] == "passed"
    with pytest.raises(BlockedError, match=f"but the release is {sha}"):
        ci.kit_check(repo, source / "kit", None, {**config, "spliceCommit": "d" * 40})


# SPLICE's files always equal the release the pin names ---------------------------------------------------------


def upgraded(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    """The repository installed from this kit, set up, merged, then upgraded in place to release 99.0.0."""
    if not (repo / CONFIG).is_file():
        installed(repo)
    assert install.setup_main(["--target", str(repo), "--apply"]) == 0
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    source, sha = release_source(tmp_path, "99.0.0", newer_kit)
    monkeypatch.setenv(release.SOURCE, str(source))
    assert install.upgrade_main(["99.0.0", "--target", str(repo), "--apply"]) == 0
    return source, sha


@pytest.mark.spec("PIN-EQUAL-1")
def test_the_ci_gate_passes_an_upgrade_and_fails_a_tweak_a_bare_pin_bump_and_a_stray_tag(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    source, sha = upgraded(repo, tmp_path, monkeypatch)
    config = json.loads((repo / CONFIG).read_text())
    assert ci.kit_check(repo, source / "kit", None, config)["state"] == "passed"  # the upgrade PR
    lead = repo / ".github/skills/splice-next/SKILL.md"
    lead.write_text(lead.read_text() + "A local tweak.\n")  # an upgrade plus a tweak
    with pytest.raises(BlockedError, match="differs .github/skills/splice-next/SKILL.md"):
        ci.kit_check(repo, source / "kit", None, config)
    run_git(repo, "checkout", "-q", "--", ".")
    run_git(repo, "clean", "-qfd")
    bumped = {**json.loads(run_git(repo, "show", f"HEAD:{CONFIG}")), "spliceVersion": "99.0.0", "spliceCommit": sha}
    (repo / CONFIG).write_text(json.dumps(bumped))  # a pin bump without `upgrade`: the old release's files stay
    with pytest.raises(BlockedError, match="differs .github/skills/splice-delivery-lead/SKILL.md"):
        ci.kit_check(repo, source / "kit", None, bumped)
    with pytest.raises(BlockedError, match=f"tag pr-merge.yml calls splice-scope.yml@v{VERSION}, not v99.0.0"):
        ci.kit_check(repo, source / "kit", None, bumped)


@pytest.mark.spec("PIN-EQUAL-2")
def test_proof_and_queue_compare_locally_with_the_default_branch_or_the_pinned_release(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from delivery import kit

    installed(repo)
    assert kit.local_problems(repo) == []  # same pin as main: compared with main's SPLICE files, offline
    form = repo / install.CONTRACT_FORM
    form.write_text(form.read_text() + "# a local edit\n")
    (repo / ".github/skills/splice-extra").mkdir()
    (repo / ".github/skills/splice-extra/SKILL.md").write_text("x\n")
    assert kit.local_problems(repo) == [
        f"differs {install.CONTRACT_FORM}",
        "stale .github/skills/splice-extra/SKILL.md",
    ]
    run_git(repo, "checkout", "-q", "--", ".")
    run_git(repo, "clean", "-qfd")
    source, _sha = upgraded(repo, tmp_path, monkeypatch)  # the branch moves the pin: compared with that release
    assert kit.local_problems(repo) == []
    lead = repo / ".github/skills/splice-next/SKILL.md"
    lead.write_text(lead.read_text() + "A local tweak.\n")
    assert kit.local_problems(repo) == ["differs .github/skills/splice-next/SKILL.md"]

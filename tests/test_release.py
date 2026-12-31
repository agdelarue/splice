"""One SPLICE per repository (K1), fetching releases (install and upgrade only), the CI kit check and platforms."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest
from test_install import COMMIT, CONFIG, SPLICE, release_source

from conftest import CLI, ENTRY, KIT, ROOT, VERSION, approved, run_git
from delivery import common, install, release
from delivery.common import BlockedError
from delivery.kit import kit_files, owned_files

PIN_PATH = ".splice/config.json"


@pytest.mark.spec("EXI-ISO-3", "EXP-ADOPT-5")
def test_project_discovery_and_release_archives_exclude_spikes(repo: Path, tmp_path: Path) -> None:
    for name in (".gitattributes", "pyproject.toml"):
        shutil.copyfile(ROOT / name, repo / name)
    tests = repo / "tests"
    tests.mkdir()
    (tests / "test_product.py").write_text("def test_product(): pass\n")
    spike = repo / "explorations/spikes/export/format/src"
    spike.mkdir(parents=True)
    (spike / "test_trial.py").write_text("raise AssertionError('collected experiment')\n")
    (spike / "generated.py").write_text("SENTINEL = 'derived trial output'\n")
    with pytest.raises(install.InstallError, match="tests/test_product.py") as error:
        install.detect_tests(repo)
    assert "test_trial.py" not in str(error.value)
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-qm", "Synthetic product and trial")
    for args in ([], ["."]):
        subprocess.run([sys.executable, "-m", "pytest", *args], cwd=repo, check=True, timeout=60)
    archive = tmp_path / "release.tar"
    run_git(repo, "archive", "--output", str(archive), "HEAD")
    with tarfile.open(archive) as bundle:
        assert "tests/test_product.py" in bundle.getnames()
        assert not any(name.startswith("explorations/spikes") for name in bundle.getnames())


def installed(repo: Path, commit: str = COMMIT, *, push: bool = True) -> None:
    """SPLICE installed from this kit and merged on origin/main."""
    assert (
        approved(
            install.install_main,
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
            ],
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
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")  # an upgrade Lead's newer checkout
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
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(outside)
    assert release.dispatch("doctor", []) is None  # not a checkout: runs here
    assert release.dispatch("doctor", ["--target", str(repo)]) is not None
    assert release.dispatch("doctor", [f"--target={repo}"]) is not None
    monkeypatch.chdir(repo)
    assert release.dispatch("status", []) is not None


@pytest.mark.spec("PIN-RUN-1", "PIN-RUN-3", "PREF-3")
def test_preferences_use_default_engine_and_defaults_in_upgrade_checkout(
    repo: Path, quiet: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    installed(repo)
    config = json.loads((repo / PIN_PATH).read_text())
    (repo / PIN_PATH).write_text(json.dumps({**config, "spliceVersion": "99.0.0", "spliceCommit": "b" * 40}))
    manifest = repo / ".github/skills/splice-cli/version.json"
    manifest.write_text(manifest.read_text().replace(VERSION, "99.0.0"))
    environment = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    home = tmp_path / "runtime"
    home.mkdir()
    environment.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"))
    entry = repo / release.ENTRY_PATH
    before = run_git(repo, "status", "--porcelain")
    result = subprocess.run(
        [sys.executable, str(entry), "preferences"], cwd=repo, env=environment, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["private"]["pin"] == [VERSION, config["spliceCommit"]]
    assert run_git(repo, "status", "--porcelain") == before
    assert not list(home.iterdir())


@pytest.mark.spec("PIN-RUN-1", "INSTALL-UPGRADE-2", "PIN-SELF-1")
def test_an_installed_factory_engine_is_not_exempt_because_its_source_kit_has_the_same_version(
    repo: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    shutil.copytree(KIT, repo / "kit")
    monkeypatch.setattr(common, "SKILL_ROOT", repo / ".github/skills/splice-cli")
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")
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
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")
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
    with pytest.raises(BlockedError, match="tag v1.2.4 does not hold version 1.2.4"):
        with release.release_checkout("1.2.4"):
            pass
    with pytest.raises(BlockedError, match="no release tag v9.9.9"):
        with release.release_checkout("9.9.9"):
            pass


def newer_kit(kit: Path) -> None:
    """Release 99.0.0's kit: one skill and one reusable workflow changed, one reference gone, a new skill."""
    lead = kit / ".github/skills/splice-delivery-lead/SKILL.md"
    lead.write_text(lead.read_text() + "\nA rule of 99.0.0.\n")
    gate = kit / ".github/workflows/splice-gate.yml"
    gate.write_text(gate.read_text() + "# The gate of 99.0.0.\n")
    (kit / ".github/skills/splice-delivery-lead/references/runtime.md").unlink()
    (kit / ".github/skills/splice-next").mkdir()
    (kit / ".github/skills/splice-next/SKILL.md").write_text("---\nname: splice-next\n---\n")


@pytest.mark.spec("INSTALL-UPGRADE-2", "INSTALL-FILES-3", "INSTALL-FILES-4", "PIN-INSTALL-3", "PIN-DOCTOR-2")
@pytest.mark.spec("INSTALL-FILES-8", "DEP-SPLICE-1", "CI-SELF-4")
def test_upgrade_runs_the_target_releases_install_moving_files_workflows_pin_and_commit_together(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    source, sha = release_source(tmp_path, "99.0.0", newer_kit)
    monkeypatch.setenv(release.SOURCE, str(source))
    before = run_git(repo, "status", "--porcelain")
    assert install.upgrade_main(["99.0.0", "--target", str(repo)]) == 0
    assert run_git(repo, "status", "--porcelain") == before  # a preview writes nothing
    assert approved(install.upgrade_main, ["99.0.0", "--target", str(repo), "--apply"]) == 0
    assert owned_files(repo) == kit_files(source / "kit")
    assert not (repo / ".github/skills/splice-delivery-lead/references/runtime.md").exists()
    config = json.loads((repo / CONFIG).read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == ("99.0.0", sha)
    ok, detail = install.pin_status(repo, config)
    assert not ok and "expected until the upgrade merges" in detail
    gate = (repo / ".github/workflows/splice-gate.yml").read_text()
    assert gate == (source / "kit/.github/workflows/splice-gate.yml").read_text() and "The gate of 99.0.0" in gate
    callers = "".join(
        path.read_text() for path in (repo / ".github/workflows").glob("*.yml") if not path.name.startswith("splice-")
    )
    assert "uses: ./.github/workflows/splice-scope.yml\n" in callers and SPLICE not in callers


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
    assert approved(install.upgrade_main, ["99.0.0", "--target", str(repo), "--apply"]) == 0
    capfd.readouterr()
    moved = (workflows / "preview-release-manual-promote.yml").read_text()
    manual = yaml.safe_load(moved)
    original = yaml.safe_load(text + custom)
    expected_release = original["jobs"]["bless"]
    expected_release["uses"] = "./.github/workflows/splice-release-promote.yml"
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


def kit_check_step(repo: Path, base: str) -> subprocess.CompletedProcess[str]:
    """The scope job's kit check step, run as Actions runs it: its shell script in the PR's checkout."""
    import yaml

    scope = yaml.safe_load((repo / ".github/workflows/splice-scope.yml").read_text())
    step = next(step for step in scope["jobs"]["scope"]["steps"] if "kit-check" in step.get("run", ""))
    assert step["if"] == "inputs.check-kit && github.event_name == 'pull_request'"
    environment = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    environment.update(GITHUB_ACTIONS="true", CI_BASE=base, SPLICE_SOURCE=str(repo.parent / "unreachable"))
    shutil.rmtree(repo.parent / "base", ignore_errors=True)
    return subprocess.run(
        ["bash", "-eo", "pipefail", "-c", step["run"]],
        cwd=repo,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


@pytest.mark.spec("PIN-CI-2", "INSTALL-LOCAL-3")
def test_the_scope_jobs_kit_check_runs_the_bases_splice_against_the_prs_files(
    repo: Path, quiet: pytest.CaptureFixture[str]
) -> None:
    installed(repo)
    base = run_git(repo, "rev-parse", "HEAD")
    passed = kit_check_step(repo, base)
    assert passed.returncode == 0 and json.loads(passed.stdout)["state"] == "passed", passed.stderr
    # A hand edit of a SPLICE skill.
    lead = repo / ".github/skills/splice-delivery-lead/SKILL.md"
    lead.write_text(lead.read_text() + "A hand edit.\n")
    failed = kit_check_step(repo, base)
    assert failed.returncode and "differs .github/skills/splice-delivery-lead/SKILL.md" in failed.stdout
    run_git(repo, "checkout", "-q", "--", ".")
    # An edited reusable workflow.
    gate = repo / ".github/workflows/splice-gate.yml"
    gate.write_text(gate.read_text().replace("ci aggregate", "ci aggregate || true"))
    failed = kit_check_step(repo, base)
    assert failed.returncode and "differs .github/workflows/splice-gate.yml" in failed.stdout
    run_git(repo, "checkout", "-q", "--", ".")
    # A skill and the installed kit check code edited together: the base's check runs, naming both.
    code = repo / ".github/skills/splice-cli/scripts/delivery/kit.py"
    edited = code.read_text().replace("    if not moves_pin(head, before):", "    if False:")
    assert edited != code.read_text()
    code.write_text(edited)
    lead.write_text(lead.read_text() + "A hand edit.\n")
    failed = kit_check_step(repo, base)
    assert failed.returncode, failed.stdout
    assert "differs .github/skills/splice-cli/scripts/delivery/kit.py" in failed.stdout
    assert "differs .github/skills/splice-delivery-lead/SKILL.md" in failed.stdout
    assert not list((repo / ".github/skills").rglob("__pycache__"))


@pytest.mark.spec("PIN-CI-3", "INSTALL-FLOW-4")
def test_the_scope_jobs_kit_check_passes_the_setup_pull_request_installing_splice(
    repo: Path, quiet: pytest.CaptureFixture[str]
) -> None:
    base = run_git(repo, "rev-parse", "HEAD")
    installed(repo, push=False)
    passed = kit_check_step(repo, base)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert json.loads(passed.stdout.splitlines()[-1]) == {
        "state": "passed",
        "install": VERSION,
        "detail": f"installs SPLICE {VERSION}, its files naming that release",
    }
    # A base already holding SPLICE's files without a readable configuration is still refused.
    run_git(repo, "rm", "-q", "--cached", CONFIG)
    run_git(repo, "commit", "-qm", "SPLICE's files without configuration")
    broken = run_git(repo, "rev-parse", "HEAD")
    failed = kit_check_step(repo, broken)
    assert failed.returncode and f"the base {broken} holds no readable {CONFIG}" in failed.stdout


@pytest.mark.spec("PIN-CI-3", "INSTALL-LOCAL-3")
def test_the_scope_jobs_kit_check_passes_an_upgrade_whose_files_name_its_pin(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    base = run_git(repo, "rev-parse", "HEAD")
    source, sha = release_source(tmp_path, "99.0.0", newer_kit)
    monkeypatch.setenv(release.SOURCE, str(source))
    assert approved(install.upgrade_main, ["99.0.0", "--target", str(repo), "--apply"]) == 0
    upgrade = kit_check_step(repo, base)
    assert upgrade.returncode == 0, upgrade.stdout + upgrade.stderr
    reported = json.loads(upgrade.stdout)
    assert reported["upgrade"] == {"from": VERSION, "to": "99.0.0"} and "upgrade Lead's proof" in reported["detail"]
    # A pin moved by hand, without the release's files.
    run_git(repo, "checkout", "-q", "--", ".")
    run_git(repo, "clean", "-qfd")
    bumped = {**json.loads(run_git(repo, "show", f"HEAD:{CONFIG}")), "spliceVersion": "99.0.0", "spliceCommit": sha}
    (repo / CONFIG).write_text(json.dumps(bumped))
    failed = kit_check_step(repo, base)
    assert failed.returncode and f"the installed SPLICE is {VERSION} but .splice/config.json pins 99.0.0" in (
        failed.stdout
    )
    assert "splice.py upgrade 99.0.0 --apply" in failed.stdout


# SPLICE's files always equal the release the pin names ---------------------------------------------------------


def upgraded(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    """The repository installed from this kit, set up, merged, then upgraded in place to release 99.0.0."""
    if not (repo / CONFIG).is_file():
        installed(repo)
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    source, sha = release_source(tmp_path, "99.0.0", newer_kit)
    monkeypatch.setenv(release.SOURCE, str(source))
    assert approved(install.upgrade_main, ["99.0.0", "--target", str(repo), "--apply"]) == 0
    return source, sha


@pytest.mark.spec("PIN-EQUAL-2")
def test_proof_and_queue_compare_locally_with_the_default_branch_and_require_local_calls(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from delivery import kit

    installed(repo)
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    assert kit.local_problems(repo) == []  # same pin as main: compared with main's SPLICE files, offline
    form = repo / install.CONTRACT_FORM
    form.write_text(form.read_text() + "# a local edit\n")
    (repo / ".github/skills/splice-extra").mkdir()
    (repo / ".github/skills/splice-extra/SKILL.md").write_text("x\n")
    merge = repo / ".github/workflows/pr-merge.yml"
    merge.write_text(
        merge.read_text().replace(
            "uses: ./.github/workflows/splice-gate.yml", f"uses: {SPLICE}/.github/workflows/splice-gate.yml@v{VERSION}"
        )
    )
    assert kit.local_problems(repo) == [
        f"differs {install.CONTRACT_FORM}",
        "stale .github/skills/splice-extra/SKILL.md",
        f"remote call: pr-merge.yml job gate calls {SPLICE}/.github/workflows/splice-gate.yml@v{VERSION}",
    ]


@pytest.mark.spec("PIN-EQUAL-3", "INSTALL-UPGRADE-11", "INSTALL-LOCAL-2")
def test_an_upgrade_lead_verifies_its_files_with_the_release_its_pin_names(
    repo: Path, tmp_path: Path, quiet: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from delivery import kit

    upgraded(repo, tmp_path, monkeypatch)  # the branch moves the pin: judged by that release's own install --check
    assert kit.local_problems(repo) == []
    lead = repo / ".github/skills/splice-next/SKILL.md"
    lead.write_text(lead.read_text() + "A local tweak.\n")
    problems = kit.local_problems(repo)
    assert len(problems) == 1 and problems[0].startswith("splice-files:")
    assert "differs .github/skills/splice-next/SKILL.md" in problems[0]
    # SPLICE's repository unreachable: only this upgrade waits, naming the failed fetch.
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    with pytest.raises(BlockedError, match="Cannot fetch SPLICE 99.0.0: SPLICE's repository is unreachable"):
        kit.local_problems(repo)
    assert install.upgrade_main(["99.0.0", "--target", str(repo)]) == 2
    assert "Cannot fetch SPLICE 99.0.0" in quiet.readouterr().out
    run_git(repo, "checkout", "-q", "--", ".")
    run_git(repo, "clean", "-qfd")
    assert kit.local_problems(repo) == []  # a change keeping main's pin needs nothing from SPLICE's repository


@pytest.mark.spec("PIN-EQUAL-2", "INSTALL-LOCAL-3")
def test_proof_and_queue_refuse_bytecode_committed_into_splices_files(
    repo: Path, quiet: pytest.CaptureFixture[str]
) -> None:
    from delivery import kit

    installed(repo)
    pyc = repo / ".github/skills/splice-cli/scripts/delivery/__pycache__/common.cpython-312.pyc"
    pyc.parent.mkdir()
    pyc.write_bytes(b"bytecode")
    assert kit.local_problems(repo) == []  # untracked, as running the tests leaves it
    run_git(repo, "add", "-f", str(pyc))
    assert kit.local_problems(repo) == [f"bytecode {pyc.relative_to(repo)}"]

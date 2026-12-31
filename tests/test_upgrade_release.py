"""The bridge release: an upgrade judged by the release it installs, and upgrades to preview releases.

Every release here is a local Git source of SPLICE (`SPLICE_SOURCE`) built from this kit, its `version.json` naming the
release version, tagged like SPLICE's repository tags releases (`v<version>`) and preview releases
(`v<version>-preview.<n>`).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import pytest
from test_install import COMMIT, CONFIG, RECORD_KEYS, doctor_checks
from test_release import installed, newer_kit, splice

from conftest import KIT, ROOT, VERSION, approved, preview_of, run_git
from delivery import common, github_setup, install, kit, preferences, release
from delivery.common import BlockedError
from delivery.kit import kit_files, owned_files

NEW = "99.0.0"
PREVIEW = f"{NEW}-preview.2"
GIT = ("-c", "user.name=t", "-c", "user.email=t@t")


@pytest.fixture(autouse=True)
def local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv(common.DISPATCHED, raising=False)


def source(tmp_path: Path, version: str, *tags: str, change: Callable[[Path], None] | None = None) -> tuple[Path, str]:
    """A Git source of SPLICE holding this kit as `version` (after `change(kit)`), with annotated `tags` on its one
    commit; (the source, its commit)."""
    folder = tmp_path / f"source-{version}-{len(list(tmp_path.glob('source-*')))}"
    shutil.copytree(KIT, folder / "kit", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    manifest = folder / "kit/.github/skills/splice-cli/version.json"
    manifest.write_text(manifest.read_text().replace(f'"version": "{VERSION}"', f'"version": "{version}"'))
    if change is not None:
        change(folder / "kit")
    run_git(tmp_path, "init", "-q", "-b", "main", str(folder))
    run_git(folder, "add", "-A")
    run_git(folder, *GIT, "commit", "-qm", f"SPLICE {version}")
    for tag in tags:
        run_git(folder, *GIT, "tag", "-a", tag, "-m", tag)
    return folder, run_git(folder, "rev-parse", "HEAD")


NEW_PATH = ".github/prompts/splice-review.prompt.md"


def owns_workflows(kit_root: Path) -> None:
    """A release that also owns `.github/prompts/splice-*`, which this one does not own, and changes a skill."""
    newer_kit(kit_root)
    scripts = kit_root / ".github/skills/splice-cli/scripts/delivery"
    owned = scripts / "common.py"
    text = owned.read_text()
    assert '    ".github/ISSUE_TEMPLATE/splice-",\n' in text
    owned.write_text(
        text.replace(
            '    ".github/ISSUE_TEMPLATE/splice-",\n',
            '    ".github/ISSUE_TEMPLATE/splice-",\n    ".github/prompts/splice-",\n',
        )
    )
    folders = scripts / "kit.py"
    text = folders.read_text()
    assert '    ".github/ISSUE_TEMPLATE",\n' in text
    folders.write_text(
        text.replace('    ".github/ISSUE_TEMPLATE",\n', '    ".github/ISSUE_TEMPLATE",\n    ".github/prompts",\n')
    )
    (kit_root / ".github/prompts").mkdir()
    (kit_root / NEW_PATH).write_text("Review the change.\n")


def factory(repo: Path, tmp_path: Path) -> Path:
    """A repository on this kit's release, set up and merged, and an upgrade Lead's worktree from its main."""
    installed(repo)
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    worktree = tmp_path / "upgrade-worktree"
    run_git(repo, "worktree", "add", "-q", "-b", "upgrade", str(worktree))
    return worktree


def upgrade(worktree: Path, version: str, *, apply: bool = True) -> int:
    return approved(install.upgrade_main, [version, "--target", str(worktree), *(["--apply"] if apply else [])])


def pin(checkout: Path) -> tuple[str, str]:
    config = json.loads((checkout / CONFIG).read_text())
    return config["spliceVersion"], config["spliceCommit"]


def set_pin(checkout: Path, version: str, commit: str | None = None) -> None:
    config = checkout / CONFIG
    text = re.sub(r'"spliceVersion": "[^"]*"', f'"spliceVersion": "{version}"', config.read_text())
    if commit is not None:
        text = re.sub(r'"spliceCommit": "[^"]*"', f'"spliceCommit": "{commit}"', text)
    config.write_text(text)


class UsageProject:
    def __init__(self) -> None:
        self.fields = [
            {
                **field,
                "id": f"field-{index}",
                "options": [{"id": name, "name": name} for name in field.get("options", [])],
            }
            for index, field in enumerate(github_setup.profile_fields({}))
        ]
        self.values = {"item": {"Budget": 250, "Tier": "standard", "Models used": "test-model"}}
        self.writes: list[str] = []
        self.fail: str | None = None
        self.unreadable = False
        self.bad_readback = False

    def graphql(self, query: str, **variables: object) -> dict:
        from copy import deepcopy

        if self.unreadable:
            raise github_setup.SetupError("synthetic Project unavailable")
        if "createProjectV2Field" in query:
            name = str(variables["name"])
            if name == self.fail:
                raise github_setup.SetupError("synthetic creation failed")
            self.writes.append(name)
            self.fields.append(
                {
                    "id": f"created-{name}",
                    "name": name,
                    "dataType": "TEXT" if self.bad_readback else variables["type"],
                    "options": [{**option, "id": option["name"]} for option in variables.get("options") or []],
                }
            )
            return {"createProjectV2Field": {"projectV2Field": {"id": f"created-{name}"}}}
        assert "fields(first:100)" in query
        return {
            "node": {"id": "PROJECT", "fields": {"nodes": deepcopy(self.fields), "pageInfo": {"hasNextPage": False}}}
        }


@pytest.fixture
def usage_upgrade(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, UsageProject]:
    worktree = factory(repo, tmp_path)
    config_path = worktree / CONFIG
    config = json.loads(config_path.read_text())
    config["project"] = {"id": "PROJECT"}
    config_path.write_text(json.dumps(config) + "\n")
    project = UsageProject()
    monkeypatch.setattr(github_setup, "graphql", project.graphql)
    target, _sha = source(tmp_path, NEW, f"v{NEW}")
    monkeypatch.setenv(release.SOURCE, str(target))
    real_run = subprocess.run

    def target_install(args: list[str], **kwargs: object) -> subprocess.CompletedProcess:
        if len(args) > 2 and args[2] == "install":
            import contextlib
            import io

            current = json.loads(config_path.read_text())
            target_version = json.loads((Path(args[1]).parent.parent / "version.json").read_text())["version"]
            current.update(spliceVersion=target_version, spliceCommit=args[args.index("--commit") + 1])
            actions = [{"path": str(CONFIG), "action": "update", "content": json.dumps(current) + "\n"}]
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown):
                digest = args[args.index("--preview") + 1] if "--preview" in args else None
                refused, inner = install.unapproved(worktree, actions, "--apply" in args, digest, {})
                if not refused:
                    if "--apply" in args:
                        install.apply_files(worktree, actions)
                    install.report(actions, "--apply" in args, {"preview": inner})
            return subprocess.CompletedProcess(args, int(refused), shown.getvalue(), "")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", target_install)
    return worktree, project


@pytest.mark.spec("INSTALL-USAGE-1", "INSTALL-USAGE-2")
def test_upgrade_previews_eight_missing_usage_fields_then_adds_and_reads_them_back(
    usage_upgrade: tuple[Path, UsageProject], capsys: pytest.CaptureFixture[str]
) -> None:
    worktree, project = usage_upgrade
    project.fields = project.fields[:7]
    before = (worktree / CONFIG).read_bytes()
    assert upgrade(worktree, NEW, apply=False) == 0
    output = capsys.readouterr().out
    rows = [json.loads(line) for line in output.splitlines()]
    additions = next(row["usageFields"] for row in rows if "usageFields" in row)
    expected = [name for name, _kind in github_setup.PROFILE_FIELDS[7:]]
    assert [field["name"] for field in additions if field["action"] == "create"] == expected
    assert project.writes == [] and (worktree / CONFIG).read_bytes() == before
    digest = preview_of(output)
    assert install.upgrade_main([NEW, "--target", str(worktree), "--apply", "--preview", str(digest)]) == 0
    assert project.writes == expected
    assert github_setup.usage_field_status({"project": {"id": "PROJECT"}}) == (True, "every usage field is present")
    capsys.readouterr()
    assert upgrade(worktree, NEW, apply=False) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert not any(field["action"] == "create" for row in rows for field in row.get("usageFields", []))


@pytest.mark.spec("INSTALL-USAGE-1", "INSTALL-USAGE-2")
def test_upgrade_uses_the_verified_targets_fields_and_rollback_preserves_everything(
    usage_upgrade: tuple[Path, UsageProject],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from copy import deepcopy

    worktree, project = usage_upgrade
    project.fields[0]["options"].append({"id": "special", "name": "special"})
    before = deepcopy(project.fields), deepcopy(project.values)

    def different_fields(kit_root: Path) -> None:
        path = kit_root / ".github/skills/splice-cli/scripts/delivery/github_setup.py"
        path.write_text(path.read_text().replace('    ("Budget", "NUMBER"),', '    ("Target effort", "NUMBER"),'))

    target, _sha = source(tmp_path, NEW, f"v{NEW}", change=different_fields)
    monkeypatch.setenv(release.SOURCE, str(target))
    assert upgrade(worktree, NEW) == 0
    assert project.writes == ["Target effort"]
    assert project.fields[:-1] == before[0] and project.values == before[1]
    retained = deepcopy(project.fields)
    rollback, _sha = source(
        tmp_path,
        VERSION,
        f"v{VERSION}",
        change=lambda root: (root / ".github/skills/splice-cli/scripts/delivery/github_setup.py").write_text(
            (root / ".github/skills/splice-cli/scripts/delivery/github_setup.py")
            .read_text()
            .replace('    ("Output tokens", "NUMBER"),', "")
        ),
    )
    monkeypatch.setenv(release.SOURCE, str(rollback))
    assert upgrade(worktree, VERSION) == 0
    assert pin(worktree)[0] == VERSION
    assert project.fields == retained and project.values == before[1] and project.writes == ["Target effort"]
    assert "usageFieldsCheck" in capsys.readouterr().out


@pytest.mark.spec("INSTALL-USAGE-3")
@pytest.mark.parametrize("change", ["unapproved", "field", "project", "incompatible", "options", "unreadable"])
def test_upgrade_refuses_unapproved_stale_or_unreadable_project_changes(
    usage_upgrade: tuple[Path, UsageProject], capsys: pytest.CaptureFixture[str], change: str
) -> None:
    worktree, project = usage_upgrade
    project.fields = project.fields[:7]
    assert upgrade(worktree, NEW, apply=False) == 0
    digest = preview_of(capsys.readouterr().out)
    before = (worktree / CONFIG).read_bytes()
    if change == "field":
        project.fields[1]["options"].append({"id": "extra", "name": "extra"})
    elif change == "project":
        config = json.loads(before)
        config["project"]["id"] = "OTHER"
        (worktree / CONFIG).write_text(json.dumps(config) + "\n")
        before = (worktree / CONFIG).read_bytes()
    elif change == "incompatible":
        project.fields[1]["dataType"] = "TEXT"
    elif change == "options":
        project.fields[0]["options"].pop()
    elif change == "unreadable":
        project.unreadable = True
    arguments = [NEW, "--target", str(worktree), "--apply"]
    if change != "unapproved":
        arguments += ["--preview", str(digest)]
    assert install.upgrade_main(arguments) != 0
    assert project.writes == [] and (worktree / CONFIG).read_bytes() == before
    output = capsys.readouterr().out
    if change in {"unapproved", "field"}:
        assert "preview-stale" in output
    else:
        assert "unreadable" in output or "incompatible" in output


@pytest.mark.spec("INSTALL-USAGE-4")
@pytest.mark.parametrize("failure", ["creation", "readback"])
def test_upgrade_reports_partial_additions_and_recovers_without_duplicates(
    usage_upgrade: tuple[Path, UsageProject], capsys: pytest.CaptureFixture[str], failure: str
) -> None:
    worktree, project = usage_upgrade
    project.fields = project.fields[:7]
    assert upgrade(worktree, NEW, apply=False) == 0
    digest = preview_of(capsys.readouterr().out)
    project.fail = "Cached-input tokens" if failure == "creation" else None
    project.bad_readback = failure == "readback"
    arguments = [NEW, "--target", str(worktree), "--apply", "--preview", str(digest)]
    assert install.upgrade_main(arguments) == 3
    output = capsys.readouterr().out
    assert "state-unavailable" in output and "usageFieldsCheck" not in output
    assert project.writes == ["Input tokens"]
    project.fail = None
    project.bad_readback = False
    if failure == "readback":
        assert install.upgrade_main(arguments) == 2
        project.fields[-1]["dataType"] = "NUMBER"
    assert install.upgrade_main(arguments) == 0
    assert project.writes == [name for name, _kind in github_setup.PROFILE_FIELDS[7:]]
    assert github_setup.usage_field_status({"project": {"id": "PROJECT"}})[0] is True


@pytest.mark.spec("INSTALL-USAGE-3")
def test_upgrade_refuses_an_unreadable_target_schema(
    usage_upgrade: tuple[Path, UsageProject],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    worktree, project = usage_upgrade

    def invalid_schema(kit_root: Path) -> None:
        path = kit_root / ".github/skills/splice-cli/scripts/delivery/github_setup.py"
        path.write_text(path.read_text().replace('    ("Budget", "NUMBER"),', '    ("Budget", "DATE"),'))

    target, _sha = source(tmp_path, NEW, f"v{NEW}", change=invalid_schema)
    monkeypatch.setenv(release.SOURCE, str(target))
    before = (worktree / CONFIG).read_bytes()
    assert install.upgrade_main([NEW, "--target", str(worktree), "--apply"]) == 2
    assert project.writes == [] and (worktree / CONFIG).read_bytes() == before
    assert "target usage field schema is invalid" in capsys.readouterr().out


def merge_pin(repo: Path, version: str, commit: str | None = None) -> None:
    """origin/main now pins `version` (and `commit`), with this kit's files."""
    set_pin(repo, version, commit)
    run_git(repo, "commit", "-qam", f"Pin {version}")
    run_git(repo, "push", "-q", "origin", "main")


def no_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("SPLICE was fetched")

    monkeypatch.setattr(release, "release_checkout", refused)
    monkeypatch.setattr(release, "tag_commit", refused)


def kept(repo: Path) -> list[str]:
    folder = repo / ".git/splice/releases"
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


# The repository's one version, with preview releases ---------------------------------------------------------------


@pytest.mark.spec("PIN-RUN-1", "PIN-RUN-3", "INSTALL-UPGRADE-19")
def test_a_worktree_on_a_later_preview_release_runs_the_default_branchs_preview_release(
    repo: Path, tmp_path: Path
) -> None:
    worktree = factory(repo, tmp_path)
    merge_pin(repo, f"{VERSION}-preview.2")
    run_git(worktree, "pull", "-q", "origin", "main")
    set_pin(worktree, f"{VERSION}-preview.3")  # what `upgrade <version>-preview.3 --apply` pins, both naming VERSION
    entry = release.dispatch("lead", ["--target", str(worktree), "--issue", "9", "status"])
    tree = run_git(repo, "rev-parse", "origin/main:.github/skills/splice-cli")
    assert entry == repo / ".git/splice/engines" / tree / release.ENTRY_PATH
    os.environ[common.DISPATCHED] = "1"  # the handed-over engine is the default branch's preview release
    try:
        assert common.running_version(f"{VERSION}-preview.3", f"{VERSION}-preview.2") == f"{VERSION}-preview.2"
        common.load_config(worktree, required=True)
    finally:
        del os.environ[common.DISPATCHED]


@pytest.mark.spec("PIN-RUN-3")
def test_the_extracted_engine_must_hold_the_default_pins_release_version(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    merge_pin(repo, "98.0.0-preview.1")  # main pins a preview release of 98.0.0 but holds this kit's files
    monkeypatch.setattr(common, "splice_version", lambda: NEW)
    with pytest.raises(BlockedError, match="pins SPLICE 98.0.0-preview.1 but holds another version's files"):
        release.dispatch("status", ["--target", str(worktree)])


@pytest.mark.spec("PIN-RUN-5", "INSTALL-UPGRADE-19")
def test_a_checkout_behind_on_a_preview_release_refuses_until_pulled(repo: Path, tmp_path: Path) -> None:
    worktree = factory(repo, tmp_path)
    for default, behind in ((f"{VERSION}-preview.3", f"{VERSION}-preview.2"), (VERSION, f"{VERSION}-preview.2")):
        merge_pin(repo, default)
        set_pin(worktree, behind)
        ran = splice(worktree, "assistant", "--issue", "3", "status")
        assert ran.returncode == 3, ran.stdout + ran.stderr
        assert (
            f"this checkout has SPLICE {behind} but main pins {default}: pull main and start a new chat"
            in (json.loads(ran.stdout)["error"])
        )
    assert common.version_key(f"{VERSION}-preview.2") < common.version_key(f"{VERSION}-preview.10")
    assert common.version_key("1.4.9") < common.version_key("1.5.0-preview.1") < common.version_key("1.5.0")


@pytest.mark.spec("PIN-RUN-6")
def test_a_configuration_without_a_pin_blocks_the_plan(repo: Path) -> None:
    (repo / ".splice").mkdir()
    (repo / CONFIG).write_text('{"schemaVersion": 1}\n')
    ran = splice(repo, "plan")
    assert json.loads(ran.stdout) == {
        "state": "blocked",
        "reason": f"{CONFIG} pins no SPLICE version: install SPLICE with /splice-init",
    }


@pytest.mark.spec("PIN-RUN-7")
def test_a_status_command_leaves_the_checkout_clean(repo: Path) -> None:
    installed(repo)
    ran = splice(repo, "status", "--issue", "7", "--role", "lead")
    assert "__pycache__" not in ran.stdout + ran.stderr
    assert run_git(repo, "status", "--porcelain") == ""
    assert not list((repo / ".github/skills").rglob("__pycache__"))


# Fetching a release or a preview release ---------------------------------------------------------------------------


@pytest.mark.spec("PIN-RUN-4", "INSTALL-UPGRADE-16")
def test_a_preview_release_must_declare_its_release_version(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    stale, _sha = source(tmp_path, "1.4.0", "v1.5.0-preview.1")
    monkeypatch.setenv(release.SOURCE, str(stale))
    before = run_git(worktree, "status", "--porcelain")
    with pytest.raises(BlockedError, match=r"tag v1\.5\.0-preview\.1 does not hold version 1\.5\.0"):
        with release.release_checkout("1.5.0-preview.1"):
            pass
    scratch = set(Path(tempfile.gettempdir()).glob("splice-release-*"))
    assert upgrade(worktree, "1.5.0-preview.1") == 2
    assert run_git(worktree, "status", "--porcelain") == before and pin(worktree)[0] == VERSION
    assert set(Path(tempfile.gettempdir()).glob("splice-release-*")) == scratch  # nothing of the fetch is kept


@pytest.mark.spec("PIN-RUN-4", "PIN-EQUAL-6")
def test_a_moved_tag_fails_the_upgrades_verification_and_keeps_nothing(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree = factory(repo, tmp_path)
    first, sha = source(tmp_path, NEW, f"v{NEW}")
    monkeypatch.setenv(release.SOURCE, str(first))
    assert upgrade(worktree, NEW) == 0
    moved, other = source(tmp_path, NEW, f"v{NEW}", change=newer_kit)  # the tag now points to another commit
    monkeypatch.setenv(release.SOURCE, str(moved))
    with pytest.raises(BlockedError, match=f"tag v{NEW} points to {other}, not the pinned commit {sha}"):
        kit.local_problems(worktree)
    assert kept(repo) == []
    capsys.readouterr()
    check = doctor_checks(worktree, capsys, monkeypatch)["upgrade-release"]
    assert check["ok"] is False and "lead proof" in str(check["detail"])


# Upgrading to a release or a preview release -----------------------------------------------------------------------


@pytest.mark.spec("PIN-INSTALL-3", "INSTALL-UPGRADE-14", "INSTALL-UPGRADE-15", "CI-SELF-5")
def test_upgrade_to_a_preview_release_runs_its_install_pinned_by_its_tag(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    shutil.copytree(KIT, worktree / "kit")  # SPLICE's own repository holds its source beside its factory
    preview, sha = source(tmp_path, NEW, f"v{PREVIEW}", change=owns_workflows)
    monkeypatch.setenv(release.SOURCE, str(preview))
    seen: list[list[str]] = []
    real = subprocess.run

    def recorded(command: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if "install" in command:
            seen.append(command)
        return real(command, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", recorded)
    assert upgrade(worktree, PREVIEW, apply=False) == 0
    assert pin(worktree)[0] == VERSION  # a preview writes nothing
    assert upgrade(worktree, PREVIEW) == 0
    assert seen[-1][2:-2] == ["install", "--target", str(worktree), "--commit", sha, "--version", PREVIEW, "--apply"]
    assert seen[-1][-2] == "--preview" and seen[-1][-1].startswith("sha256:")  # the release's own approved preview
    assert seen[-1][1].endswith("/kit/.github/skills/splice-cli/scripts/splice.py")
    assert pin(worktree) == (PREVIEW, sha)
    shipped = {
        path.relative_to(preview / "kit").as_posix(): path.read_bytes()
        for path in (preview / "kit/.github").rglob("*")
        if path.is_file()
    }
    assert {path: (worktree / path).read_bytes() for path in shipped} == shipped
    assert set(owned_files(worktree)) == set(shipped) - {NEW_PATH}  # a path only the target release owns
    workflows = (worktree / ".github/workflows/pr-merge.yml").read_text()
    assert "uses: ./.github/workflows/splice-scope.yml\n" in workflows and f"@v{PREVIEW}" not in workflows
    # Lifecycle commands there still run the default branch's SPLICE (in a repository other than SPLICE's own).
    shutil.rmtree(worktree / "kit")
    entry = release.dispatch("lead", ["--target", str(worktree), "--issue", "9", "status"])
    assert entry is not None and json.loads((entry.parents[1] / "version.json").read_text())["version"] == VERSION


@pytest.mark.spec("INSTALL-EXP-1", "EXI-PIN-1", "PIN-EXP-2")
def test_unchanged_pin_checks_the_renderer_even_without_a_panel(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(repo)
    renderer = repo / kit.EXPLORATION_PANEL / "board.js"
    assert renderer.read_bytes() == (KIT / kit.EXPLORATION_PANEL / "board.js").read_bytes()
    run_git(repo, "switch", "-c", "renderer")
    renderer.write_text("changed\n")
    run_git(repo, "commit", "-qam", "Change renderer outside an upgrade")
    assert any("board.js" in problem for problem in kit.local_problems(repo))
    assert install.check(repo, commit=COMMIT) != 0
    assert not doctor_checks(repo, capsys, monkeypatch)["splice-files"]["ok"]
    renderer.unlink()
    assert not doctor_checks(repo, capsys, monkeypatch)["splice-files"]["ok"]


@pytest.mark.spec("INSTALL-EXP-2", "EXI-PIN-5", "EXP-ADOPT-4")
def test_reviewed_rollback_removes_only_owned_exploration_files(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    installed(repo)
    old, _ = released(tmp_path, "0.39.0")
    monkeypatch.setenv(release.SOURCE, str(old))
    kept = ["explorations/boards/notice/thinking.md", ".github/extensions/other/extension.mjs", "research/README.md"]
    for path in kept:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("Project material\n")
    capsys.readouterr()
    assert upgrade(repo, "0.39.0", apply=False) == 0
    shown = capsys.readouterr().out
    assert all(path in shown for path in kit.EXPLORATION_FILES)
    assert upgrade(repo, "0.39.0") == 0
    assert not any((repo / path).exists() for path in kit.EXPLORATION_FILES)
    assert all((repo / path).read_text() == "Project material\n" for path in kept)


@pytest.mark.spec("PIN-INSTALL-3")
def test_rollback_installs_the_earlier_release(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    worktree = factory(repo, tmp_path)
    newer, newer_sha = source(tmp_path, NEW, f"v{NEW}", change=newer_kit)
    monkeypatch.setenv(release.SOURCE, str(newer))
    assert upgrade(worktree, NEW) == 0 and pin(worktree) == (NEW, newer_sha)
    earlier, earlier_sha = source(tmp_path, VERSION, f"v{VERSION}")
    monkeypatch.setenv(release.SOURCE, str(earlier))
    assert upgrade(worktree, VERSION) == 0
    assert pin(worktree) == (VERSION, earlier_sha) and owned_files(worktree) == kit_files(earlier / "kit")


@pytest.mark.spec("PIN-INSTALL-7", "INSTALL-UPGRADE-17", "ASSIST-UPGRADE-4", "UPGRADE-GUIDE-2")
@pytest.mark.parametrize("version", ["main", "0123456789abcdef0123456789abcdef01234567", "1.5.0-rc.1", "v1.5.0"])
def test_upgrade_refuses_anything_but_a_release_or_a_preview_release_before_fetching(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], version: str
) -> None:
    worktree = factory(repo, tmp_path)
    no_fetch(monkeypatch)
    before = run_git(worktree, "status", "--porcelain")
    capsys.readouterr()
    assert upgrade(worktree, version) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert "<major>.<minor>.<patch>" in error and "<major>.<minor>.<patch>-preview.<n>" in error
    assert run_git(worktree, "status", "--porcelain") == before


@pytest.mark.spec("PIN-INSTALL-8")
def test_a_preview_releases_install_pins_its_preview_version(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = [
        "--target",
        str(repo),
        "--commit",
        COMMIT,
        "--apply",
        "--status-prefix",
        "p",
        "--issue-binding-key",
        "k",
    ]
    assert approved(install.install_main, [*arguments, "--version", "9.9.9-preview.1"]) == 2
    assert "installs only as" in json.loads(capsys.readouterr().out)["error"]
    assert not (repo / CONFIG).exists() and not (repo / ".github").exists()  # writes nothing
    assert approved(install.install_main, [*arguments, "--version", f"{VERSION}-preview.2"]) == 0
    assert pin(repo) == (f"{VERSION}-preview.2", COMMIT)


@pytest.mark.spec("PIN-INSTALL-6")
def test_a_release_checks_what_it_installs(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    worktree = factory(repo, tmp_path)
    preview, sha = source(tmp_path, NEW, f"v{NEW}", f"v{PREVIEW}", change=owns_workflows)
    monkeypatch.setenv(release.SOURCE, str(preview))
    entry = preview / "kit" / release.ENTRY_PATH

    def check() -> tuple[int, list[dict[str, object]]]:
        ran = subprocess.run(
            [sys.executable, str(entry), "install", "--check", "--target", str(worktree), "--commit", sha],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return ran.returncode, [json.loads(line) for line in ran.stdout.splitlines()]

    for version in (NEW, PREVIEW):
        assert upgrade(worktree, version) == 0
        code, lines = check()
        assert code == 0 and [line["check"] for line in lines] == ["splice-files", "pin", "workflow-calls"]
        assert all(line["ok"] is True for line in lines)
    lead = worktree / ".github/skills/splice-delivery-lead/SKILL.md"
    lead.write_text(lead.read_text() + "A line added by hand.\n")
    before = run_git(worktree, "status", "--porcelain")
    code, lines = check()
    files = next(line for line in lines if line["check"] == "splice-files")
    assert code != 0 and files["ok"] is False and ".github/skills/splice-delivery-lead/SKILL.md" in str(files["detail"])
    assert run_git(worktree, "status", "--porcelain") == before


# An upgrade is judged by its own release ---------------------------------------------------------------------------


@pytest.mark.spec(
    "PIN-EQUAL-7", "PIN-EQUAL-3", "PIN-EQUAL-6", "INSTALL-UPGRADE-11", "INSTALL-UPGRADE-13", "PIN-DOCTOR-4"
)
@pytest.mark.spec("INSTALL-DOCTOR-20", "PIN-DOCTOR-2")
def test_an_upgrade_owning_a_new_path_is_proven_and_doctored_by_its_own_release(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree = factory(repo, tmp_path)
    newer, sha = source(tmp_path, NEW, f"v{NEW}", change=owns_workflows)
    monkeypatch.setenv(release.SOURCE, str(newer))
    assert upgrade(worktree, NEW) == 0
    assert (worktree / NEW_PATH).is_file()
    with pytest.raises(ValueError, match="outside SPLICE's owned paths"):  # this release's own rules would refuse
        kit.differences(worktree, newer / "kit")
    # Before the upgrade's proof, doctor names `lead proof` and fetches nothing.
    capsys.readouterr()
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    checks = doctor_checks(worktree, capsys, monkeypatch)
    assert checks["upgrade-release"]["ok"] is False and "lead proof" in str(checks["upgrade-release"]["detail"])
    monkeypatch.setenv(release.SOURCE, str(newer))
    assert kit.local_problems(worktree) == []  # lead proof: the target release's own checks pass
    assert kept(repo) == [sha]
    assert (repo / ".git/splice/releases" / sha / "kit" / NEW_PATH).is_file()
    # Doctor runs the kept release's own checks, without SPLICE's repository.
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    no_fetch(monkeypatch)
    checks = doctor_checks(worktree, capsys, monkeypatch)
    assert checks["upgrade-release"]["ok"] is True, checks["upgrade-release"]
    assert "splice-files, pin, workflow-calls" in str(checks["upgrade-release"]["detail"])
    assert "workflow-calls" not in checks and "splice-files" not in checks
    assert checks["version-pin"]["ok"] is False
    assert "expected until the upgrade merges" in str(checks["version-pin"]["detail"])
    for name in ("legacy-layout", "pr-workflow", "preview-release-workflow", "gate-needs", "specs"):
        assert checks[name]["ok"] is True, (name, checks[name])


@pytest.mark.spec("PIN-EQUAL-3", "PIN-EQUAL-7", "INSTALL-UPGRADE-11", "INSTALL-UPGRADE-13", "PIN-DOCTOR-4")
def test_an_upgrade_is_refused_for_a_tweak_a_bare_pin_bump_or_an_edited_check(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree = factory(repo, tmp_path)
    newer, sha = source(tmp_path, NEW, f"v{NEW}", change=newer_kit)
    monkeypatch.setenv(release.SOURCE, str(newer))
    # A pin bumped by hand: the pin and version.json say 99.0.0, every other file is still this release's.
    set_pin(worktree, NEW, sha)
    manifest = worktree / ".github/skills/splice-cli/version.json"
    manifest.write_text(manifest.read_text().replace(f'"version": "{VERSION}"', f'"version": "{NEW}"'))
    problems = kit.local_problems(worktree)
    assert problems[0].startswith("splice-files: not SPLICE 99.0.0's files")
    # The thin workflows call the installed reusable workflows, which name no release: only the files fail.
    assert not any(problem.startswith("workflow-calls:") for problem in problems)
    for path in ("differs .github/skills/splice-delivery-lead/SKILL.md", "missing .github/skills/splice-next/SKILL.md"):
        assert path in problems[0]
    run_git(worktree, "checkout", "-q", "--", ".")
    # An upgrade plus a tweak, and the installed check code edited so its own check always passes.
    assert upgrade(worktree, NEW) == 0
    lead = worktree / ".github/skills/splice-delivery-lead/SKILL.md"
    lead.write_text(lead.read_text() + "A tweak.\n")
    entry = worktree / release.ENTRY_PATH
    entry.write_text(
        entry.read_text().replace("def main(", 'if "--check" in sys.argv:\n    sys.exit(0)\n\n\ndef main(')
    )
    problems = kit.local_problems(worktree)
    assert len(problems) == 1
    assert "differs .github/skills/splice-delivery-lead/SKILL.md" in problems[0]
    assert f"differs {release.ENTRY_PATH}" in problems[0]
    capsys.readouterr()
    check = doctor_checks(worktree, capsys, monkeypatch)["upgrade-release"]
    assert check["ok"] is False and f"differs {release.ENTRY_PATH}" in str(check["detail"])


@pytest.mark.spec("PIN-EQUAL-3", "PIN-EQUAL-5", "INSTALL-UPGRADE-13", "INSTALL-UPGRADE-18")
def test_a_preview_release_pin_is_read_as_text_and_judged_by_that_release(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    preview, sha = source(tmp_path, NEW, f"v{PREVIEW}")
    monkeypatch.setenv(release.SOURCE, str(preview))
    assert upgrade(worktree, PREVIEW) == 0
    # Lifecycle commands neither refuse on the pin's form nor run the worktree's copy.
    assert release.dispatch("lead", ["--target", str(worktree), "--issue", "9", "status"]) is not None
    os.environ[common.DISPATCHED] = "1"
    try:
        common.load_config(worktree, required=True)
    finally:
        del os.environ[common.DISPATCHED]
    fetched: list[str] = []
    real = release.tag_commit
    monkeypatch.setattr(release, "tag_commit", lambda version, url: fetched.append(version) or real(version, url))
    assert kit.local_problems(worktree) == [] and fetched == [PREVIEW] and kept(repo) == [sha]
    # A pin moved by hand: only the target release's own check decides. Another preview release of the same commit
    # installs the same files and local calls, so its own check accepts it; another commit is refused by verification.
    set_pin(worktree, f"{NEW}-preview.3", sha)
    run_git(preview, *GIT, "tag", "-a", f"v{NEW}-preview.3", "-m", "same commit")
    assert kit.local_problems(worktree) == []
    set_pin(worktree, f"{NEW}-preview.3", "b" * 40)
    with pytest.raises(BlockedError, match=f"points to {sha}, not the pinned commit"):
        kit.local_problems(worktree)


@pytest.mark.spec("PIN-EQUAL-3", "INSTALL-UPGRADE-20")
def test_the_release_promoted_from_the_pinned_preview_moves_only_the_version(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    promoted, sha = source(tmp_path, NEW, f"v{PREVIEW}")
    monkeypatch.setenv(release.SOURCE, str(promoted))
    assert upgrade(worktree, PREVIEW) == 0
    run_git(worktree, "add", "-A")
    run_git(worktree, "commit", "-qm", f"Upgrade SPLICE to {PREVIEW}")
    run_git(worktree, "push", "-q", "origin", "upgrade:main")  # the preview release upgrade merged
    run_git(promoted, *GIT, "tag", "-a", f"v{NEW}", "-m", "promoted")  # v99.0.0 promoted on the same commit
    files = owned_files(worktree)
    assert upgrade(worktree, NEW) == 0
    assert pin(worktree) == (NEW, sha) and owned_files(worktree) == files
    changed = run_git(worktree, "diff", "--name-only").splitlines()
    assert ".github/skills" not in " ".join(changed) and CONFIG in changed
    fetched: list[tuple[str, str | None]] = []
    real = release.release_checkout
    monkeypatch.setattr(release, "release_checkout", lambda v, c=None, **k: fetched.append((v, c)) or real(v, c, **k))
    assert kit.local_problems(worktree) == [] and fetched == [(NEW, sha)]


@pytest.mark.spec("PIN-EQUAL-3")
def test_an_upgrade_waits_when_its_release_cannot_be_fetched(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from delivery import lifecycle
    from delivery.github import UnavailableError

    worktree = factory(repo, tmp_path)
    newer, _sha = source(tmp_path, NEW, f"v{NEW}")
    monkeypatch.setenv(release.SOURCE, str(newer))
    assert upgrade(worktree, NEW) == 0
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    with pytest.raises(BlockedError, match=f"Cannot fetch SPLICE {NEW}: SPLICE's repository is unreachable"):
        kit.local_problems(worktree)

    class Repo:
        @staticmethod
        def toplevel() -> str:
            return str(worktree)

    class Context:
        splice_core = None
        repo = Repo()

    with pytest.raises(UnavailableError, match=f"Cannot fetch SPLICE {NEW}"):
        lifecycle._require_splice_core(Context())  # type: ignore[arg-type]
    assert kit.local_problems(repo) == []  # no other checkout needs SPLICE's repository


# The pin in CI -----------------------------------------------------------------------------------------------------


@pytest.mark.spec("PIN-CI-3", "INSTALL-UPGRADE-13", "INSTALL-UPGRADE-18")
def test_the_kit_check_leaves_a_pin_moving_head_to_the_upgrades_verification(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worktree = factory(repo, tmp_path)
    base = run_git(repo, "rev-parse", "HEAD")
    for version, tags in ((NEW, (f"v{NEW}",)), (PREVIEW, (f"v{PREVIEW}",))):
        target, _sha = source(tmp_path, NEW, *tags, change=owns_workflows)
        monkeypatch.setenv(release.SOURCE, str(target))
        assert upgrade(worktree, version) == 0
        result = kit.base_check(worktree, base)
        assert result["state"] == "passed" and result["upgrade"] == {"from": VERSION, "to": version}
    manifest = worktree / ".github/skills/splice-cli/version.json"
    manifest.write_text(manifest.read_text().replace(f'"version": "{NEW}"', '"version": "98.0.0"'))
    with pytest.raises(BlockedError, match=f"the installed SPLICE is 98.0.0 but .* pins {PREVIEW}"):
        kit.base_check(worktree, base)
    form = repo / install.CONTRACT_FORM
    form.write_text(form.read_text() + "# edited\n")
    with pytest.raises(BlockedError, match=f"differs {install.CONTRACT_FORM}"):
        kit.base_check(repo, base)  # keeping the pin: compared with the base's files


@pytest.mark.spec("PIN-CI-3")
def test_the_kit_checks_base_is_the_pull_requests_base_commit(repo: Path) -> None:
    installed(repo)
    first = run_git(repo, "rev-list", "--max-parents=0", "HEAD")
    # The PR installing SPLICE moves the pin from none: its files only need to name that release.
    assert kit.base_check(repo, first)["install"] == VERSION
    assert kit.base_check(repo, run_git(repo, "rev-parse", "HEAD"))["state"] == "passed"


@pytest.mark.spec("PIN-CI-4")
def test_actions_accept_a_preview_release_pin_of_the_running_release(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    common.check_pin({"spliceVersion": f"{VERSION}-preview.2"})
    common.check_pin({"spliceVersion": VERSION})
    with pytest.raises(common.VersionSkewError, match=f"the installed SPLICE is {VERSION} but .* pins {NEW}-preview.1"):
        common.check_pin({"spliceVersion": f"{NEW}-preview.1"})


# Doctor's pin checks -----------------------------------------------------------------------------------------------


@pytest.mark.spec("PIN-DOCTOR-2", "INSTALL-DOCTOR-3", "INSTALL-UPGRADE-18")
def test_doctor_passes_a_checkout_keeping_a_preview_release_pin(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    factory(repo, tmp_path)
    preview, sha = source(tmp_path, VERSION, f"v{VERSION}-preview.2")
    monkeypatch.setenv(release.SOURCE, str(preview))
    approved(
        install.install_main, ["--target", str(repo), "--commit", sha, "--apply", "--version", f"{VERSION}-preview.2"]
    )
    run_git(repo, "commit", "-qam", "Pin the preview release")
    run_git(repo, "push", "-q", "origin", "main")
    capsys.readouterr()
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"] == {
        "check": "version-pin",
        "ok": True,
        "detail": f"SPLICE {VERSION}-preview.2 at {sha[:12]}",
    }
    assert checks["splice-files"]["ok"] is True and checks["workflow-calls"]["ok"] is True
    assert "upgrade-release" not in checks
    set_pin(repo, "next")  # keeping no release or preview release
    run_git(repo, "commit", "-qam", "Pin text")
    run_git(repo, "push", "-q", "origin", "main")
    check = doctor_checks(repo, capsys, monkeypatch)["version-pin"]
    assert check["ok"] is False and "no SPLICE release or preview release" in str(check["detail"])


# The bridge release, end to end ------------------------------------------------------------------------------------


def released(tmp_path: Path, version: str) -> tuple[Path, str]:
    """SPLICE `version` as released: its tag's tree from this repository's history, tagged in a local source."""
    tagged = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "-q", "--verify", f"v{version}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert tagged.returncode == 0, f"the end-to-end bridge test needs SPLICE's tag v{version} (fetch tags)"
    folder = tmp_path / f"source-{version}"
    folder.mkdir()
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=tar", f"v{version}", "kit"], capture_output=True, check=True
    )
    subprocess.run(["tar", "-x", "-C", str(folder)], input=archive.stdout, check=True)
    run_git(tmp_path, "init", "-q", "-b", "main", str(folder))
    run_git(folder, "add", "-A")
    run_git(folder, *GIT, "commit", "-qm", f"SPLICE {version}")
    run_git(folder, *GIT, "tag", "-a", f"v{version}", "-m", version)
    return folder, run_git(folder, "rev-parse", "HEAD")


def release_032(tmp_path: Path) -> tuple[Path, str]:
    """SPLICE 0.32.0 as released: its tag's tree from this repository's history, tagged in a local source."""
    tagged = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "-q", "--verify", "v0.32.0^{commit}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert tagged.returncode == 0, "the end-to-end bridge test needs SPLICE's tag v0.32.0 (fetch tags)"
    folder = tmp_path / "source-0.32.0"
    folder.mkdir()
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=tar", "v0.32.0", "kit"], capture_output=True, check=True
    )
    subprocess.run(["tar", "-x", "-C", str(folder)], input=archive.stdout, check=True)
    run_git(tmp_path, "init", "-q", "-b", "main", str(folder))
    run_git(folder, "add", "-A")
    run_git(folder, *GIT, "commit", "-qm", "SPLICE 0.32.0")
    run_git(folder, *GIT, "tag", "-a", "v0.32.0", "-m", "0.32.0")
    return folder, run_git(folder, "rev-parse", "HEAD")


def run_release(code: Path, cwd: Path, *args: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    environment = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    return subprocess.run(
        [sys.executable, str(code / release.ENTRY_PATH), *args],
        cwd=cwd,
        env={**environment, "PYTHONDONTWRITEBYTECODE": "1", **env},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )


@pytest.mark.spec("UPGRADE-GUIDE-1", "UPGRADE-GUIDE-4", "UPGRADE-GUIDE-5")
@pytest.mark.parametrize("profiles", [False, True])
def test_guided_adoption_and_rollback(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profiles: bool
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    offline = tmp_path / "bin"
    offline.mkdir()
    (offline / "gh").symlink_to("/usr/bin/false")
    monkeypatch.setenv("PATH", str(offline) + os.pathsep + os.environ["PATH"])
    personal = preferences.location()
    for group in ("models", "budgets"):
        path = personal / group / "1/settings.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"routine": "private"}\n')

    def snapshot() -> dict[Path, bytes]:
        return {p: p.read_bytes() for p in personal.rglob("*") if p.is_file()}

    original = snapshot()
    previous = "0.37.0-preview.1"
    old, old_sha = released(tmp_path, previous)
    candidate, sha = source(tmp_path, NEW, f"v{NEW}")
    args = ["--execution-profiles", "routine=quick,standard=normal,critical=deep"] if profiles else []
    initial = run_release(
        old / "kit", repo, "install", "--version", previous, "--commit", old_sha, *RECORD_KEYS, *args, "--apply", env={}
    )
    assert initial.returncode == 0, initial.stdout + initial.stderr
    config = json.loads((repo / CONFIG).read_text())
    if profiles:
        config["executionProfiles"]["tiers"]["standard"]["budget"]["maximum"] = 917
    else:
        config.pop("executionProfiles", None)
    (repo / CONFIG).write_text(json.dumps(config, indent=2) + "\n")
    custom = repo / ".github/workflows/custom.yml"
    job = "name: custom\non: push\njobs:\n  report:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo report\n"
    custom.write_text(job)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Prior project")
    run_git(repo, "push", "-q", "origin", "main")
    skills = [Path(f".github/skills/splice-{name}/SKILL.md") for name in ("config", "preferences", "upgrade")]
    assert all(not (repo / skill).exists() for skill in skills)
    assert (repo / ".github/skills/splice-setup/references/upgrade.md").is_file()
    for target, tree, commit in [(NEW, candidate, sha), (previous, old, old_sha)]:
        work = tmp_path / target
        run_git(repo, "worktree", "add", "-q", "-b", target, str(work))
        env = {"SPLICE_SOURCE": str(tree)}
        engine = repo if target == previous else work
        shown = run_release(engine, work, "upgrade", target, env=env)
        digest = preview_of(shown.stdout)
        assert shown.returncode == 0 and digest, shown.stdout + shown.stderr
        assert run_git(work, "status", "--porcelain") == ""
        applied = run_release(engine, work, "upgrade", target, "--apply", "--preview", digest, env=env)
        assert applied.returncode == 0, applied.stdout + applied.stderr
        assert pin(work) == (target, commit)
        assert owned_files(work) == kit_files(tree / "kit")
        assert json.loads((work / CONFIG).read_text()) == {**config, "spliceVersion": target, "spliceCommit": commit}
        assert (work / custom.relative_to(repo)).read_text() == job
        run_git(work, "add", "-A")
        changed = set(run_git(work, "diff", "--cached", "--name-only").splitlines())
        assert {path for path in changed if not common.owned(path)} == {CONFIG}
        assert all((work / skill).exists() == (target == NEW) for skill in skills)
        assert not (work / ".github/skills/splice-init").exists()
        for skill in skills:
            if target == NEW:
                assert "user-invocable: true" in (work / skill).read_text()
        verified = run_release(
            tree / "kit", work, "install", "--check", "--version", target, "--commit", commit, env=env
        )
        assert verified.returncode == 0, verified.stdout + verified.stderr
        assert snapshot() == original
        run_git(work, "commit", "-qm", "Verified target")
        if target == previous:
            skew = run_release(work, work, "plan", env=env)
            assert skew.returncode == 3 and f"main pins {NEW}" in skew.stdout
        plan = run_release(engine, work, "plan", env=env)
        assert plan.returncode == 0, plan.stdout + plan.stderr
        assert json.loads(plan.stdout)["head"] == run_git(work, "rev-parse", "HEAD")
        repeat = run_release(engine, work, "upgrade", target, env=env)
        assert repeat.returncode == 0 and preview_of(repeat.stdout), repeat.stdout + repeat.stderr
        assert not any(
            json.loads(line).get("action") in {"create", "update", "remove"} for line in repeat.stdout.splitlines()
        )
        monkeypatch.setenv(release.SOURCE, str(tree))
        assert kit.local_problems(work) == []
        doctor = run_release(engine, work, "doctor", env=env)
        assert doctor.returncode == 1, doctor.stdout + doctor.stderr
        records = [json.loads(line) for line in doctor.stdout.splitlines()]
        checks = {item["check"]: item["ok"] for item in records if "check" in item}
        assert checks["version-pin"] is False and checks["upgrade-release"] is True
        assert run_git(repo, "status", "--porcelain") == ""
        run_git(work, "push", "-q", "origin", "HEAD:main")
        run_git(repo, "pull", "--ff-only", "origin", "main")
        assert snapshot() == original and run_git(repo, "status", "--porcelain") == ""


@pytest.mark.spec("PIN-EQUAL-7", "PIN-EQUAL-3", "INSTALL-UPGRADE-11", "PIN-DOCTOR-4", "INSTALL-DOCTOR-20")
def test_a_repository_on_0_32_0_upgrades_to_the_bridge_release_and_proves_it(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    old, old_sha = release_032(tmp_path)
    keys = ["--status-prefix", "splice/delivery", "--issue-binding-key", "splice-issue"]
    ran = run_release(
        old / "kit", repo, "install", "--target", str(repo), "--commit", old_sha, "--apply", *keys, env={}
    )
    assert ran.returncode == 0, ran.stdout + ran.stderr
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Install SPLICE 0.32.0")
    run_git(repo, "push", "-q", "origin", "main")
    ran = run_release(repo, repo, "setup", "--apply", env={"SPLICE_SOURCE": str(old)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    bridge, bridge_sha = released(tmp_path, "0.33.0")
    worktree = tmp_path / "upgrade-worktree"
    run_git(repo, "worktree", "add", "-q", "-b", "upgrade", str(worktree))
    # The default branch's SPLICE, 0.32.0, runs the upgrade.
    ran = run_release(worktree, worktree, "upgrade", "0.33.0", "--apply", env={"SPLICE_SOURCE": str(bridge)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert pin(worktree) == ("0.33.0", bridge_sha) and owned_files(worktree) == kit_files(bridge / "kit")
    # 0.32.0's own engine still proves the upgrade to 0.33.0, which changes no owned path or workflow call.
    old_check = subprocess.run(
        [
            sys.executable,
            "-c",
            f"import sys; sys.path.insert(0, {str(repo / release.ENTRY_PATH.parent)!r}); "
            f"from delivery import kit; from pathlib import Path; print(kit.local_problems(Path({str(worktree)!r})))",
        ],
        env={**os.environ, "SPLICE_SOURCE": str(bridge), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert old_check.stdout.strip() == "[]", old_check.stdout + old_check.stderr
    # This change's proof checks: the bridge release's own install --check, then doctor's upgrade-release.
    monkeypatch.setenv(release.SOURCE, str(bridge))
    assert kit.local_problems(worktree) == [] and kept(repo) == [bridge_sha]
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    capsys.readouterr()
    checks = doctor_checks(worktree, capsys, monkeypatch)
    assert checks["upgrade-release"]["ok"] is True, checks["upgrade-release"]
    # A pull request editing a SPLICE-owned file without moving the pin is still refused.
    keeping = tmp_path / "keeping-worktree"
    run_git(repo, "worktree", "add", "-q", "-b", "keeping", str(keeping))
    form = keeping / install.CONTRACT_FORM
    form.write_text(form.read_text() + "# edited\n")
    problems = kit.local_problems(keeping)
    assert problems[0] == f"differs {install.CONTRACT_FORM}"
    # 0.32.0's workflows still call SPLICE remotely: this release's proof asks for local calls too.
    assert problems[1:] and all(problem.startswith("remote call: ") for problem in problems[1:])
    with pytest.raises(BlockedError, match=f"differs {install.CONTRACT_FORM}"):
        kit.base_check(keeping, run_git(repo, "rev-parse", "HEAD"))


@pytest.mark.spec("INSTALL-UPGRADE-14", "INSTALL-UPGRADE-15", "INSTALL-UPGRADE-17", "INSTALL-UPGRADE-20")
@pytest.mark.spec("INSTALL-UPGRADE-18", "PIN-INSTALL-7")
def test_a_repository_upgrades_to_a_preview_release_then_to_the_release_promoted_from_it(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    worktree = factory(repo, tmp_path)
    target, sha = source(tmp_path, NEW, f"v{PREVIEW}", "v98.0.0-rc.1", change=newer_kit)
    run_git(target, *GIT, "branch", "next")
    monkeypatch.setenv(release.SOURCE, str(target))
    for refused in ("next", "main", sha, "98.0.0-rc.1"):
        capsys.readouterr()
        assert upgrade(worktree, refused) == 2
        assert "<major>.<minor>.<patch>-preview.<n>" in json.loads(capsys.readouterr().out)["error"]
    assert run_git(worktree, "status", "--porcelain") == "" and kept(repo) == []
    assert upgrade(worktree, PREVIEW) == 0 and pin(worktree) == (PREVIEW, sha)
    assert kit.local_problems(worktree) == []  # the Lead's proof
    run_git(worktree, "add", "-A")
    run_git(worktree, "commit", "-qm", f"Upgrade SPLICE to {PREVIEW}")
    run_git(worktree, "push", "-q", "origin", "upgrade:main")  # merged
    run_git(repo, "pull", "-q", "origin", "main")
    monkeypatch.setattr(common, "splice_version", lambda: NEW)  # the default branch now runs the preview release
    monkeypatch.setattr(install.splice_common, "splice_version", lambda: NEW)
    capsys.readouterr()
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"]["ok"] is True and checks["splice-files"]["ok"] is True, checks
    run_git(target, *GIT, "tag", "-a", f"v{NEW}", "-m", "promoted")
    files = owned_files(worktree)
    assert upgrade(worktree, NEW) == 0
    assert pin(worktree) == (NEW, sha) and owned_files(worktree) == files
    assert kit.local_problems(worktree) == []

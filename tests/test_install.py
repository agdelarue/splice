from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

import pytest
import yaml

from conftest import KIT, ROOT, TEMPLATE, VERSION, approved, preview_of, run_git
from delivery import common as splice_common
from delivery import github_setup, install, release
from delivery.kit import kit_files, owned_files

SPLICE = install.splice_repository()
# A call of SPLICE's reusable workflows, local or remote: (repository or "", workflow, ref or "").
CALL = re.compile(r"uses: (?:([\w.-]+/[\w.-]+)/|\./)\.github/workflows/(splice-[\w-]+\.yml)(?:@(\S+))?")
COMMIT = "c" * 40
CONFIG = ".splice/config.json"
# install's options; setup takes only --apply and --test-command.
INSTALL_ONLY = ("--execution-profiles", "--default-branch", "--status-prefix", "--issue-binding-key")
RECORD_KEYS = ["--status-prefix", "splice/delivery", "--issue-binding-key", "splice-issue"]


@pytest.mark.spec("EXI-PANEL-1", "EXI-PIN-1", "PIN-EXP-1", "EXI-PIN-4")
def test_exploration_panel_is_required_even_without_canvas_use(tmp_path: Path) -> None:
    kit = tmp_path / "kit"
    shutil.copytree(KIT, kit)
    panel = ".github/extensions/splice-exploration"
    files = kit_files(kit)
    assert json.loads(files[f"{panel}/extension.json"])["canvases"][0]["id"] == "splice-exploration"
    assert ".github/skills/splice-exploration/SKILL.md" in files
    duplicate = kit / ".github/skills/splice-exploration/lifecycle.py"
    duplicate.write_bytes((kit / ".github/skills/splice-cli/scripts/delivery/lifecycle.py").read_bytes())
    with pytest.raises(ValueError, match="lifecycle.py"):
        kit_files(kit)
    duplicate.unlink()
    (kit / panel / "board.js").unlink()
    with pytest.raises(ValueError, match="board.js"):
        kit_files(kit)


@pytest.mark.spec("EXI-PIN-5", "INSTALL-EXP-2")
def test_exploration_install_refuses_unowned_panel(repo: Path) -> None:
    panel = repo / ".github/extensions/splice-exploration"
    panel.mkdir(parents=True)
    entry = panel / "extension.mjs"
    entry.write_text("project content\n")
    assert install.install_main(["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS]) != 0
    assert entry.read_text() == "project content\n"
    assert not (repo / CONFIG).exists()


@pytest.mark.spec("EXI-DOC-3", "EXI-DOC-4", "EXI-PIN-2")
def test_conversion_applies_then_setup_previews_cleanly(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from test_specs import overview_repository

    for path, text in overview_repository().items():
        previous = repo / path.replace("design-specs", "overview-specs")
        previous.parent.mkdir(parents=True, exist_ok=True)
        previous.write_text(text.replace("domain: project", "domain: origin").replace("design-spec", "overview-spec"))
    note = repo / "research/notes.md"
    note.parent.mkdir()
    old_deck = Path("docs/overview-specs") / "deck.md"
    note.write_text(f"[Reports](../{old_deck})\n")
    args = ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS]
    assert install.install_main(args) != 0
    assert "research/notes.md" in capsys.readouterr().out
    assert not (repo / "docs/design-specs").exists()
    note.unlink()
    assert approved(install.install_main, [*args, "--apply"]) == 0
    assert not (repo / "docs/overview-specs").exists()
    assert (repo / "docs/design-specs/deck.md").read_text().startswith("---\ntype: design-spec\n")
    assert install.setup_main(["--target", str(repo)]) == 0
    assert install.install_main(args) == 0


@pytest.mark.spec("EXI-PIN-2", "EXI-DOC-4")
def test_outgoing_queue_without_live_inventory_blocks_even_an_empty_project(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_upgrade_release import released, run_release

    old, sha = released(tmp_path, "0.39.0")
    result = run_release(old / "kit", repo, "install", "--commit", sha, *RECORD_KEYS, "--apply", env={})
    assert result.returncode == 0
    config = json.loads((repo / CONFIG).read_text())
    config["project"] = {"id": "synthetic"}
    (repo / CONFIG).write_text(json.dumps(config, indent=2) + "\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Configured older release")
    run_git(repo, "push", "origin", "main")
    assert not (repo / "docs").exists()
    args = ["--target", str(repo), "--commit", COMMIT]
    assert install.install_main(args) != 0
    assert "compatible outgoing queue" in capsys.readouterr().out
    assert run_git(repo, "status", "--porcelain") == ""
    assert install.install_main([*args, "--check"]) != 0
    assert "compatible outgoing queue" in capsys.readouterr().out


def run(repo: Path, capsys: pytest.CaptureFixture[str], *extra: str, commit: str = COMMIT) -> list[dict]:
    """SPLICE's whole setup from its kit: install (SPLICE's files and the pinned configuration), then, once SPLICE is
    installed, setup (the seeded project files). Both print their JSON lines; install's come first."""
    assert approved(install.install_main, ["--target", str(repo), "--commit", commit, *RECORD_KEYS, *extra]) == 0
    options, skip = [], False
    for argument in extra:
        if skip:
            skip = False
        elif argument in INSTALL_ONLY:
            skip = True
        else:
            options.append(argument)
    if (repo / CONFIG).is_file():
        config = json.loads((repo / CONFIG).read_text())
        if not (config.get("delivery") or {}).get("statusPrefix"):
            options += RECORD_KEYS[:2]
        if not config.get("issueBindingKey"):
            options += RECORD_KEYS[2:]
        assert approved(install.setup_main, ["--target", str(repo), *options]) == 0
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def release_source(tmp_path: Path, version: str = VERSION, change: object = None) -> tuple[Path, str]:
    """A Git source of SPLICE releases holding this kit tagged v<version> (its version.json saying so), after
    `change(kit)`; (the source, the tag's commit)."""
    import shutil

    source = tmp_path / f"splice-source-{version}"
    shutil.copytree(KIT, source / "kit", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    manifest = source / "kit/.github/skills/splice-cli/version.json"
    manifest.write_text(manifest.read_text().replace(f'"version": "{VERSION}"', f'"version": "{version}"'))
    if callable(change):
        change(source / "kit")
    run_git(tmp_path, "init", "-q", "-b", "main", str(source))
    run_git(source, "add", "-A")
    run_git(source, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", f"SPLICE {version}")
    run_git(source, "-c", "user.name=t", "-c", "user.email=t@t", "tag", "-a", f"v{version}", "-m", version)
    return source, run_git(source, "rev-parse", "HEAD")


def calls(repo: Path) -> set[tuple[str, str, str]]:
    """(workflow, SPLICE reusable workflow, repository@ref, empty for a local call) for every call of SPLICE's reusable
    workflows in the repository's own workflows."""
    return {
        (path.name, reusable, f"{repository}@{ref}" if repository or ref else "")
        for path in (repo / ".github/workflows").glob("*.yml")
        if not path.name.startswith("splice-")
        for repository, reusable, ref in CALL.findall(path.read_text())
    }


@pytest.mark.spec("INSTALL-START-1")
@pytest.mark.spec("CLI-TOOL-3")
def test_preview_writes_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = run_git(repo, "status", "--porcelain")
    records = run(repo, capsys)
    assert run_git(repo, "status", "--porcelain") == before
    assert {r["action"] for r in records if "path" in r} <= {"create", "keep"}
    assert all(r["summary"].startswith("preview") for r in records if "summary" in r)


@pytest.mark.spec("WF-CALLER-1", "INSTALL-SETUP-1", "INSTALL-TEAM-1")
@pytest.mark.spec("INSTALL-FILES-1", "INSTALL-FILES-6", "PIN-LAYOUT-3", "PIN-LAYOUT-4", "PIN-INSTALL-1")
def test_apply_writes_splices_files_the_pin_and_thin_workflows_and_is_idempotent(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    records = run(repo, capsys, "--apply")
    assert records[-1]["tests"] == "make" and records[-1]["spliceVersion"] == VERSION
    kit = repo / ".splice"
    assert sorted(path.name for path in kit.iterdir()) == ["config.json"]
    config = json.loads((kit / "config.json").read_text())
    assert (config["spliceVersion"], config["spliceCommit"], config["defaultBranch"]) == (VERSION, COMMIT, "main")
    # SPLICE's files are the kit's, byte for byte; nothing of SPLICE lives anywhere else, and the project's own
    # Copilot instructions and settings are never written.
    assert owned_files(repo) == kit_files(KIT)
    assert (repo / install.INSTRUCTIONS_FILE).read_text().startswith('---\napplyTo: "**"\n---\n')
    assert not (repo / ".github/copilot-instructions.md").exists() and not (repo / ".github/copilot").exists()
    assert config["ci"]["gateJob"] == "gate / CI gate"
    ci = (repo / ".github/workflows/pr-merge.yml").read_text()
    assert "branches: [main]" in ci and 'run: "make test"' in ci and "{{" not in ci.replace("${{", "")
    assert ".github/splice/scripts" not in "".join(p.read_text() for p in (repo / ".github/workflows").glob("*"))
    used = calls(repo)
    assert {remote for _, _, remote in used} == {""}
    assert {reusable for _, reusable, _ in used} == {
        path.name for path in ROOT.glob("kit/.github/workflows/splice-*.yml")
    }
    assert "id: kind" in (repo / install.CONTRACT_FORM).read_text()
    assert "never authority" in (repo / "research/README.md").read_text()

    again = run(repo, capsys, "--apply")
    assert {r["action"] for r in again if "path" in r} <= {"keep"}


@pytest.mark.spec("INSTALL-FILES-9", "INSTALL-SETUP-1", "PIN-LAYOUT-1")
def test_setup_seeds_from_the_templates_installed_in_the_checkout(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply", *RECORD_KEYS]) == 0
    installed = repo / install.TEMPLATES_PATH
    assert (
        kit_files(KIT)[f"{install.TEMPLATES_PATH}/.github/pull_request_template.md"]
        == (installed / ".github/pull_request_template.md").read_bytes()
    )
    # The checkout's own installed copy is what setup reads, never SPLICE's repository.
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    template = installed / ".github/pull_request_template.md"
    template.write_text(template.read_text() + "<!-- seeded from this checkout -->\n")
    assert install.setup_main(["--target", str(repo), *RECORD_KEYS[:4]]) == 0
    seeded = next(
        r
        for r in map(json.loads, capsys.readouterr().out.splitlines())
        if r.get("path", "").endswith("pull_request_template.md")
    )
    assert seeded["action"] == "create" and not (repo / ".github/pull_request_template.md").exists()
    assert approved(install.setup_main, ["--target", str(repo), "--apply", *RECORD_KEYS[:4]]) == 0
    assert (repo / ".github/pull_request_template.md").read_text().endswith("<!-- seeded from this checkout -->\n")
    shutil.rmtree(installed)
    assert install.setup_main(["--target", str(repo)]) == 2
    assert "splice.py upgrade <pin> --apply restores" in capsys.readouterr().out


LEGACY_BLOCK = "<!-- splice:begin (managed by the SPLICE plugin) -->\n## SPLICE Delivery\n<!-- splice:end -->\n"


@pytest.mark.spec("DEP-SPLICE-1")
@pytest.mark.spec("INSTALL-FILES-3", "INSTALL-FILES-7", "PIN-INSTALL-2", "PIN-LAYOUT-4")
def test_install_migrates_an_earlier_layout_moving_pin_commit_and_every_splice_tag(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    legacy = repo / ".github/splice"
    (legacy / "scripts/delivery").mkdir(parents=True)
    (legacy / "scripts/delivery/lifecycle.py").write_text("old\n")
    rules = [{"area": "full", "paths": [".github/workflows/", ".github/splice/"]}]
    old_config = {"schemaVersion": 1, "spliceVersion": "0.0.1", "ci": {"areaRules": rules}}
    (legacy / "config.json").write_text(json.dumps(old_config, indent=2) + "\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\n" + LEGACY_BLOCK + "\nAfter.\n")
    form = repo / ".github/ISSUE_TEMPLATE/contract.yml"
    form.parent.mkdir(parents=True)
    form.write_text("name: SPLICE contract\n")
    settings = repo / ".github/copilot/settings.json"
    settings.parent.mkdir(parents=True)
    plugin = {"extraKnownMarketplaces": {"splice": {}}, "enabledPlugins": {"splice@splice": True}, "model": "x"}
    settings.write_text(json.dumps(plugin))
    renovate = repo / ".github/renovate.json"
    renovate.write_text(json.dumps({"managerFilePatterns": ["/^\\.github/splice/config\\.json$/"]}) + "\n")
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr-merge.yml").write_text(
        f"jobs:\n  scope:\n    uses: {SPLICE}/.github/workflows/splice-scope.yml@v0.0.1\n"
    )
    own = workflows / "deploy.yml"
    own.write_text("name: Deploy\njobs:\n  ship:\n    uses: octo/other/.github/workflows/x.yml@v0.0.1\n")
    (workflows / "learnings-digest.yml").write_text(
        "name: Learnings Digest\njobs:\n  digest:\n    steps:\n      - run: python3 .github/splice/scripts/x.py\n"
    )
    records = run(repo, capsys, "--apply")
    moved = next(r for r in records if r.get("path") == CONFIG and r["kind"] == "migrate")
    assert moved["applied"] and "moved from .github/splice/config.json" in moved["note"]
    config = json.loads((repo / CONFIG).read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == (VERSION, COMMIT)
    assert config["ci"]["areaRules"][0]["paths"] == [".github/workflows/", ".splice/"]
    assert not legacy.exists() and not form.exists()
    assert (repo / ".github/copilot-instructions.md").read_text() == "# House rules\n\nAfter.\n"
    assert json.loads(settings.read_text()) == {"model": "x"}
    settings.write_text(json.dumps({"enabledPlugins": {"splice@splice": True}}))
    run(repo, capsys, "--apply")
    assert not settings.parent.exists()  # nothing else was in it: the folder goes too
    assert json.loads(renovate.read_text()) == {"managerFilePatterns": ["/^\\.splice/config\\.json$/"]}
    assert {remote for _, _, remote in calls(repo)} == {""}
    assert own.read_text().endswith("x.yml@v0.0.1\n")
    digest = next(r for r in records if r.get("path") == ".github/workflows/learnings-digest.yml")
    assert digest["action"] == "keep" and ".github/splice/scripts/" in digest["note"]
    assert owned_files(repo) == kit_files(KIT)


@pytest.mark.spec("PIN-INSTALL-2")
def test_upgrade_pins_an_unpinned_configuration_keeping_it_as_written(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{\n  "schemaVersion": 1,\n  "branchPrefix": "work/"\n}\n')
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply"]) == 0
    text = (kit / "config.json").read_text()
    pin = f'"spliceVersion": "{VERSION}",\n  "spliceCommit": "{COMMIT}"'
    assert text == f'{{\n  {pin},\n  "schemaVersion": 1,\n  "branchPrefix": "work/"\n}}\n'


@pytest.mark.spec("INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9")
@pytest.mark.parametrize("splice_caller", [False, True])
@pytest.mark.parametrize("apply", [False, True])
def test_first_install_leaves_existing_project_workflows_untouched(
    repo: Path, capsys: pytest.CaptureFixture[str], splice_caller: bool, apply: bool
) -> None:
    directory = repo / ".github/workflows"
    directory.mkdir(parents=True)
    workflow = directory / "preview-release.yml"
    text = "# See preview-release-bless.yml\nname: Project Bless\njobs:\n"
    text += (
        f"  release:\n    uses: {SPLICE}/.github/workflows/splice-bless.yml@v0.28.1\n"
        if splice_caller
        else "  release:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo project\n"
    )
    workflow.write_text(text)
    assert (
        approved(
            install.install_main,
            ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS, *(["--apply"] if apply else [])],
        )
        == 0
    )
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert workflow.read_text() == text
    assert not any(record.get("path") == ".github/workflows/preview-release.yml" for record in records)


@pytest.mark.spec("INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9", "PIN-INSTALL-2")
def test_upgrade_only_changes_downstream_selectors_in_non_splice_workflows(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".splice").mkdir()
    (repo / CONFIG).write_text('{"spliceVersion": "0.28.1"}\n')
    directory = repo / ".github/workflows"
    directory.mkdir(parents=True)
    caller = directory / "preview-release-bless.yml"
    caller.write_text(
        f"name: Preview Release Bless\njobs:\n  bless:\n    uses: {SPLICE}/.github/workflows/splice-bless.yml@v0.28.1\n"
    )
    downstream = directory / "project.yml"
    original = (
        "# See preview-release-bless.yml\n"
        "on:\n  workflow_run:\n    workflows: ['Preview Release Bless'] # preview-release-bless.yml\n"
        "    types: [completed]\n"
        "jobs:\n  project:\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: echo preview-release-bless.yml\n"
    )
    downstream.write_text(original)
    unrelated = directory / "unrelated.yaml"
    unrelated.write_text("# See preview-release-bless.yml\nname: Preview Release Bless\njobs: {}\n")
    for apply in [False, True]:
        assert (
            approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, *(["--apply"] if apply else [])])
            == 0
        )
        capsys.readouterr()
        assert downstream.read_text() == (
            original.replace("['Preview Release Bless']", "['Preview Release Manual Promote']") if apply else original
        )
        assert unrelated.read_text() == "# See preview-release-bless.yml\nname: Preview Release Bless\njobs: {}\n"
        if not apply:
            assert caller.exists()
    migrated = directory / "preview-release-manual-promote.yml"
    assert not caller.exists()
    assert "uses: ./.github/workflows/splice-release-promote.yml\n" in migrated.read_text()
    assert json.loads((repo / CONFIG).read_text())["spliceVersion"] == VERSION


@pytest.fixture
def upgrade_configuration(repo: Path) -> None:
    (repo / ".splice").mkdir()
    (repo / CONFIG).write_text('{"spliceVersion": "0.28.1"}\n')


@pytest.mark.usefixtures("upgrade_configuration")
@pytest.mark.spec("INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9", "WF-PROMOTE-2")
@pytest.mark.parametrize("filename", ["preview-release-bless.yml", "project-release.yaml"])
def test_release_migration_preserves_custom_filenames_and_is_idempotent(
    repo: Path, capsys: pytest.CaptureFixture[str], filename: str
) -> None:
    directory = repo / ".github/workflows"
    directory.mkdir(parents=True)
    original = directory / filename
    original.write_text(
        "name: Project Release\njobs:\n  publish:\n    name: Bless project release\n"
        f"    uses: {SPLICE}/.github/workflows/splice-bless.yml@v0.28.1\n"
        "    with:\n      preview: v1.0.0-preview.1\n      bump: patch\n"
        "  project:\n    needs: publish\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: echo bless project data\n"
    )
    assert install.install_main(["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS]) == 0
    capsys.readouterr()
    assert "splice-bless.yml@" in original.read_text()
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS, "--apply"]) == 0
    capsys.readouterr()
    destination = directory / (
        "preview-release-manual-promote.yml" if filename == "preview-release-bless.yml" else filename
    )
    moved = destination.read_text()
    assert "uses: ./.github/workflows/splice-release-promote.yml\n" in moved
    assert "name: Promote project release" in moved and "echo bless project data" in moved
    assert "needs: publish" in moved and "  publish:" in moved
    assert install.install_main(["--target", str(repo), "--commit", COMMIT]) == 0
    assert '"renames"' not in capsys.readouterr().out
    assert destination.read_text() == moved


@pytest.mark.usefixtures("upgrade_configuration")
@pytest.mark.spec("INSTALL-UPGRADE-9")
@pytest.mark.parametrize("collision", ["destination", "job"])
@pytest.mark.parametrize("apply", [False, True])
def test_release_migration_reports_collisions_without_writing_any_files(
    repo: Path, capsys: pytest.CaptureFixture[str], collision: str, apply: bool
) -> None:
    directory = repo / ".github/workflows"
    directory.mkdir(parents=True)
    original = directory / "preview-release-bless.yml"
    text = f"jobs:\n  bless:\n    uses: {SPLICE}/.github/workflows/splice-bless.yml@v0.28.1\n"
    if collision == "destination":
        (directory / "preview-release-manual-promote.yml").write_text("name: Project owned\n")
    else:
        text += "  promote:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo project\n"
    original.write_text(text)
    before = {path: path.read_bytes() for path in directory.iterdir()}
    assert (
        approved(
            install.install_main,
            ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS, *(["--apply"] if apply else [])],
        )
        == 2
    )
    assert "conflicts with existing" in json.loads(capsys.readouterr().out)["error"]
    assert {path: path.read_bytes() for path in directory.iterdir()} == before
    assert (repo / CONFIG).read_text() == '{"spliceVersion": "0.28.1"}\n'
    assert not (repo / ".github/skills").exists()


@pytest.mark.spec("INSTALL-UPGRADE-9")
@pytest.mark.parametrize(
    "needs", ["[bless, bless-check]", "\n      - bless\n      - bless-check", "\n    - bless\n    - bless-check"]
)
def test_release_job_references_match_whole_ids_without_changing_project_jobs(needs: str) -> None:
    text = (
        f"jobs:\n  bless:\n    uses: {SPLICE}/.github/workflows/splice-bless.yml@v0.28.1\n"
        "  bless-check:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo project\n"
        f"  announce:\n    needs: {needs}\n"
        "    if: needs.bless.result == needs.bless-check.result && needs['bless-check'].result == 'success'\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: echo project\n"
    )
    updated, _renames = install.promotion_workflow(text)
    migrated = yaml.safe_load(updated)["jobs"]
    original = yaml.safe_load(text)["jobs"]
    assert migrated["announce"]["needs"] == ["promote", "bless-check"]
    assert migrated["announce"]["if"] == (
        "needs.promote.result == needs.bless-check.result && needs['bless-check'].result == 'success'"
    )
    assert migrated["bless-check"] == original["bless-check"]
    assert "promote-check" not in migrated


@pytest.mark.usefixtures("upgrade_configuration")
@pytest.mark.spec("INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9")
@pytest.mark.parametrize(
    "name", ["Preview Release Comment", "Preview Release Bless", "Project Bless", "Project's Bless"]
)
@pytest.mark.parametrize("style", ["block", "flow-event", "flow-events"])
def test_release_display_name_migrations_follow_downstream_selectors_without_changing_project_steps(
    repo: Path, capsys: pytest.CaptureFixture[str], name: str, style: str
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    caller = workflows / "custom-release.yml"
    quoted_name = name.replace("'", "''")
    caller.write_text(
        f"name: '{quoted_name}' # project comment\njobs:\n  release:\n"
        f"    uses: {SPLICE}/.github/workflows/splice-promote.yml@v0.28.1\n"
    )
    follow = workflows / "downstream.yml"
    selectors = json.dumps([name, name + " Extra"])
    triggers = {
        "block": f"on:\n  workflow_run:\n    workflows: {selectors}\n    types: [completed]\n",
        "flow-event": f"on:\n  workflow_run: {{workflows: {selectors}, types: [completed]}}\n",
        "flow-events": f"on: {{workflow_run: {{workflows: {selectors}, types: [completed]}}}}\n",
    }
    original_text = (
        triggers[style] + "jobs:\n  project:\n    runs-on: ubuntu-latest\n"
        f"    steps:\n      - run: echo {json.dumps(name)}\n"
    )
    follow.write_text(original_text)
    block = workflows / "downstream-block.yml"
    block.write_text(f"on:\n  workflow_run:\n    workflows:\n    - {json.dumps(name)}\n")
    original = yaml.safe_load(follow.read_text())
    assert install.install_main(["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS]) == 0
    preview = capsys.readouterr().out
    assert "downstream.yml" in preview and follow.read_text() == original_text
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS, "--apply"]) == 0
    capsys.readouterr()
    updated = yaml.safe_load(follow.read_text())
    new_name = yaml.safe_load(caller.read_text())["name"]
    assert updated[True]["workflow_run"]["workflows"] == [new_name, name + " Extra"]
    assert yaml.safe_load(block.read_text())[True]["workflow_run"]["workflows"] == [new_name]
    assert updated["jobs"] == original["jobs"]


@pytest.mark.usefixtures("upgrade_configuration")
@pytest.mark.spec("INSTALL-UPGRADE-8", "INSTALL-UPGRADE-9")
@pytest.mark.parametrize(
    "encoded",
    [r"Project\x20Bless", r"Project\u0020Bless", r"Project\U00000020Bless", r"Project\_Bless", r"Project\/Bless"],
)
def test_release_selectors_decode_yaml_escapes_even_in_unrelated_workflow_names(
    repo: Path, capsys: pytest.CaptureFixture[str], encoded: str
) -> None:
    directory = repo / ".github/workflows"
    directory.mkdir(parents=True)
    name = f'name: "{encoded}"\n'
    value = yaml.safe_load(name)["name"]
    assert install.workflow_name(name) == value
    caller = directory / "release.yml"
    caller.write_text(name + f"jobs:\n  release:\n    uses: {SPLICE}/.github/workflows/splice-promote.yml@v0.28.1\n")
    unrelated = directory / "unrelated.yml"
    unrelated.write_text('name: "Unrelated\\x20Workflow"\njobs: {}\n')
    selectors = f"on: {{workflow_run: {{workflows: [{json.dumps(value)}], types: [completed]}}}}\n"
    downstream = directory / "downstream.yml"
    downstream.write_text(selectors)
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS, "--apply"]) == 0
    capsys.readouterr()
    expected = yaml.safe_load(caller.read_text())["name"]
    assert "Bless" not in expected and "Promote" in expected
    assert yaml.safe_load(downstream.read_text())[True]["workflow_run"]["workflows"] == [expected]
    assert unrelated.read_text() == 'name: "Unrelated\\x20Workflow"\njobs: {}\n'


@pytest.mark.spec("INSTALL-UPGRADE-3", "PIN-INSTALL-1")
def test_install_moves_the_pin_back_for_a_rollback_and_runs_only_from_a_release_kit(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "spliceVersion": "99.0.0", "spliceCommit": "x"}\n')
    run(repo, capsys, "--apply")
    assert json.loads((kit / "config.json").read_text())["spliceVersion"] == VERSION
    with pytest.raises(SystemExit):
        approved(install.install_main, ["--target", str(repo), "--apply"])  # the release commit is required
    capsys.readouterr()
    monkeypatch.setattr(install, "KIT_ROOT", tmp_path)
    assert install.install_main(["--target", str(repo), "--commit", COMMIT]) == 2
    assert "runs as a fetched SPLICE release" in json.loads(capsys.readouterr().out)["error"]


def commit_config(repo: Path, config: dict[str, object]) -> None:
    (repo / ".splice").mkdir(exist_ok=True)
    (repo / CONFIG).write_text(json.dumps(config))
    run_git(repo, "add", CONFIG)
    run_git(repo, "commit", "-qm", "pin")
    run_git(repo, "push", "-q", "origin", "main")


@pytest.mark.parametrize(
    ("default", "pinned", "ci", "advice"),
    [
        (None, "0.0.1", False, "run it through splice.py, which runs the default branch's SPLICE"),
        ("99.0.0", VERSION, False, "pull main and start a new chat"),
        (None, None, False, "pins no SPLICE version: install SPLICE with /splice-init"),
        (
            None,
            "0.0.1",
            True,
            f"the installed SPLICE is {VERSION} but .splice/config.json pins 0.0.1: `splice.py "
            "upgrade 0.0.1 --apply` installs that release's files with the pin, in one change",
        ),
    ],
)
@pytest.mark.spec("PIN-RUN-5", "PIN-RUN-6", "PIN-CI-4", "INSTALL-TEAM-3")
@pytest.mark.spec("CLI-CONTEXT-4")
def test_every_command_refuses_another_splice_than_the_default_branchs_pin(
    repo: Path, monkeypatch: pytest.MonkeyPatch, default: str | None, pinned: str | None, ci: bool, advice: str
) -> None:
    if default:
        commit_config(repo, {"schemaVersion": 1, "spliceVersion": default})
    config = {"schemaVersion": 1, **({"spliceVersion": pinned} if pinned else {})}
    (repo / ".splice").mkdir(exist_ok=True)
    (repo / CONFIG).write_text(json.dumps(config))
    monkeypatch.setenv("GITHUB_ACTIONS", "true" if ci else "false")
    with pytest.raises(splice_common.VersionSkewError, match=re.escape(advice)):
        splice_common.load_config(repo, required=True)
    if not default:
        (repo / CONFIG).write_text(json.dumps({**config, "spliceVersion": VERSION}))
        assert splice_common.load_config(repo, required=True)["spliceVersion"] == VERSION


@pytest.mark.spec("INSTALL-FILES-2", "INSTALL-FILES-6", "PIN-LAYOUT-1", "PIN-LAYOUT-3")
def test_existing_files_are_kept_and_the_projects_copilot_instructions_never_touched(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr-merge.yml").write_text("name: Existing\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\nBe kind.\n")
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml")
    assert ci["action"] == "keep" and "splice-scope.yml" in ci["note"]
    assert (workflows / "pr-merge.yml").read_text() == "name: Existing\n"
    assert (repo / ".github/copilot-instructions.md").read_text() == "# House rules\n\nBe kind.\n"
    assert not any(r.get("path") == ".github/copilot-instructions.md" for r in records)


@pytest.mark.spec("INSTALL-FILES-7")
def test_the_earlier_block_is_removed_keeping_the_rest_and_an_unbalanced_one_refused() -> None:
    assert install.without_block("A\n\n" + LEGACY_BLOCK + "\nB\n") == "A\n\nB\n"
    assert install.without_block(LEGACY_BLOCK) == ""
    with pytest.raises(install.InstallError):
        install.without_block("<!-- splice:begin x -->\nno end\n")


@pytest.mark.parametrize(
    ("files", "kind", "command"),
    [
        ({"package.json": '{"scripts": {"test": "vitest"}}', "pnpm-lock.yaml": ""}, "pnpm", "pnpm test"),
        ({"package.json": '{"scripts": {"test": "jest"}}', "package-lock.json": "{}"}, "npm", "npm test"),
        ({"package.json": '{"scripts": {"test": "jest"}}', "yarn.lock": ""}, "yarn", "yarn test"),
        ({"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}'}, "none", None),
        ({"uv.lock": ""}, "uv", "uv run pytest"),
        ({"go.mod": "module x\n"}, "go", "go test ./..."),
        ({"Cargo.toml": ""}, "cargo", "cargo test --all-targets"),
        ({"Makefile": "test:\n\techo ok\n"}, "make", "make test"),
        ({}, "none", None),
    ],
)
@pytest.mark.spec("INSTALL-TOOL-3")
def test_test_command_detection(tmp_path: Path, files: dict[str, str], kind: str, command: str | None) -> None:
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    detected, _, cmd = install.detect_tests(tmp_path)
    assert detected == kind
    if command:
        assert cmd == command
    else:
        assert cmd == 'python3 .github/skills/splice-cli/scripts/splice.py specs --base ""'


@pytest.mark.spec("INSTALL-TOOL-3")
def test_unknown_existing_tests_need_a_command_before_install_writes(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / "tests").mkdir()
    (repo / "tests/check.py").write_text("assert True\n")
    args = ["--target", str(repo), "--commit", COMMIT, *RECORD_KEYS]
    for mode in ([], ["--apply"]):
        assert approved(install.install_main, [*args, *mode]) == 2
        assert "step 2.1 needs their command" in capsys.readouterr().out
        assert not (repo / ".splice").exists()
    run(repo, capsys, "--apply", "--test-command", "python3 tests/check.py")
    config = json.loads((repo / CONFIG).read_text())
    assert config["ci"]["suites"]["checks"]["local"] == "python3 tests/check.py"


@pytest.mark.spec("INSTALL-FILES-2", "INSTALL-FILES-3", "INSTALL-TOOL-3")
@pytest.mark.parametrize("workflow", ["pr-merge.yml", "custom-ci.yml"])
@pytest.mark.parametrize("legacy", [False, True])
def test_existing_custom_test_plan_needs_no_command_question_on_reinstall(
    repo: Path, capsys: pytest.CaptureFixture[str], workflow: str, legacy: bool
) -> None:
    (repo / "tests").mkdir()
    (repo / "tests/check.py").write_text("assert True\n")
    run(repo, capsys, "--apply", "--test-command", "python3 tests/check.py")
    path = repo / ".github/workflows" / workflow
    if workflow != "pr-merge.yml":
        (repo / ".github/workflows/pr-merge.yml").rename(path)
        config = json.loads((repo / CONFIG).read_text())
        config["ci"]["workflow"] = path.relative_to(repo).as_posix()
        (repo / CONFIG).write_text(json.dumps(config) + "\n")
    before = json.loads((repo / CONFIG).read_text())
    workflow_bytes = path.read_bytes()
    if legacy:
        old = repo / install.LEGACY_CONFIG
        old.parent.mkdir(parents=True)
        (repo / CONFIG).rename(old)
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply", *RECORD_KEYS]) == 0
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert not any("question" in record for record in records)
    assert json.loads((repo / CONFIG).read_text()) == before
    assert path.read_bytes() == workflow_bytes


@pytest.mark.spec("INSTALL-TOOL-3")
def test_new_repository_default_check_passes_in_a_shallow_ci_checkout(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "checkout", "-b", "setup")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "setup")
    shallow = repo.parent / "shallow"
    run_git(repo, "clone", "--depth", "1", "--branch", "setup", repo.as_uri(), str(shallow))
    assert run_git(shallow, "rev-parse", "--is-shallow-repository") == "true"
    assert not run_git(shallow, "branch", "-r", "--list", "origin/main")
    config = json.loads((shallow / CONFIG).read_text())
    workflow = yaml.safe_load((shallow / ".github/workflows/pr-merge.yml").read_text())
    command = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert command == config["ci"]["suites"]["checks"]["local"]
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    result = subprocess.run(shlex.split(command), cwd=shallow, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["errors"] == []


@pytest.mark.spec("PIN-INSTALL-4")
def test_targets_are_a_checkout_root_the_primary_or_a_linked_worktree(repo: Path) -> None:
    linked = repo.parent / "linked"
    run_git(repo, "worktree", "add", "-b", "agents/x", str(linked))
    assert install.check_target(linked) == linked.resolve()
    (repo / "sub").mkdir()
    with pytest.raises(install.InstallError, match="repository root"):
        install.check_target(repo / "sub")


@pytest.mark.spec("INSTALL-HOOK-1", "INSTALL-HOOK-2", "PIN-HOOK-1", "PIN-HOOK-2")
def test_doctor_writes_this_clones_hook_chaining_an_existing_one_resolving_splice_when_it_runs(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text("#!/bin/sh\necho mine\n")
    run(repo, capsys, "--apply")
    first = doctor_checks(repo, capsys, monkeypatch)["git-hook"]
    assert first["ok"] is True and first["detail"] == "written"
    assert (hooks / "post-checkout.pre-splice").read_text() == "#!/bin/sh\necho mine\n"
    text = (hooks / "post-checkout").read_text()
    assert text == install.hook_wrapper() and str(repo) not in text and str(ROOT) not in text
    assert 'entry="$primary/.github/skills/splice-cli/scripts/splice.py"' in text
    assert os.access(hooks / "post-checkout", os.X_OK)
    assert doctor_checks(repo, capsys, monkeypatch)["git-hook"]["detail"] == "current"
    (hooks / "post-checkout").write_text(text.replace("splice-clean-hook:", "splice-clean-hook: (older)"))
    assert doctor_checks(repo, capsys, monkeypatch)["git-hook"]["detail"] == "refreshed"
    assert (hooks / "post-checkout.pre-splice").read_text() == "#!/bin/sh\necho mine\n"
    assert not run_git(repo, "status", "--porcelain", "--ignored", ".git")


@pytest.mark.spec("INSTALL-HOOK-2", "PIN-HOOK-2")
@pytest.mark.parametrize("body", ["echo mine", "git worktree prune"])
@pytest.mark.parametrize("dangling", [False, True])
def test_doctor_will_not_overwrite_an_unchained_hook(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, body: str, dangling: bool
) -> None:
    hooks = repo / ".git/hooks"
    original = f"#!/bin/sh\n{body}\n"
    (hooks / "post-checkout").write_text(original)
    chained = hooks / "post-checkout.pre-splice"
    if dangling:
        chained.symlink_to(hooks / "missing")
    else:
        chained.write_text("#!/bin/sh\necho older\n")
    run(repo, capsys, "--apply")
    check = doctor_checks(repo, capsys, monkeypatch)["git-hook"]
    assert check["ok"] is False and "chain them by hand" in str(check["detail"])
    assert (hooks / "post-checkout").read_text() == original
    if dangling:
        assert chained.is_symlink() and chained.readlink() == hooks / "missing"
        assert not (hooks / "missing").exists()
    else:
        assert chained.read_text() == "#!/bin/sh\necho older\n"


@pytest.mark.parametrize(
    "content",
    [
        "git worktree list --porcelain\ngit clean -fd -- build/\n",
        "git worktree list --porcelain; rm -rf build/\n",
        "# git worktree prune is not run here\necho 'git worktree remove is a cleanup command'\n",
    ],
)
@pytest.mark.spec("INSTALL-HOOK-2", "PIN-HOOK-2")
def test_worktree_inspection_and_unrelated_cleanup_are_not_a_sweep(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, content: str
) -> None:
    run(repo, capsys, "--apply")
    hook = repo / ".git/hooks/post-checkout"
    original = "#!/bin/sh\n" + content
    hook.write_text(original)
    assert "Git hooks/post-checkout" not in {asset["path"] for asset in install.competing_assets(repo)}
    assert doctor_checks(repo, capsys, monkeypatch)["git-hook"]["ok"] is True
    assert hook.read_text() == install.hook_wrapper()
    assert hook.with_suffix(".pre-splice").read_text() == original


@pytest.mark.spec("INSTALL-ADOPT-10", "INSTALL-ADOPT-11")
def test_doctor_and_setup_inventory_competing_delivery_assets_without_changing_them(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    files = {
        "tools/other.py": "# Contract lifecycle CLI: dispatch, proof and queue\n"
        "CONFIG = '.delivery/config.json'\nraise RuntimeError('never run')\n",
        "bin/delivery": "#!/usr/bin/env python3\n# Contract lifecycle CLI\nraise RuntimeError('never run')\n",
        "installer/delivery.py": "# Contract lifecycle CLI\nraise RuntimeError('never run')\n",
        ".github/skills/other/SKILL.md": "# Delivery process\nDispatch contracts and collect proof.\n",
        ".github/agents/other.agent.md": "# Delivery lead\nOwn contract proof.\n",
        ".github/ISSUE_TEMPLATE/contract.yml": "name: Project contract\nbody: []\n",
        ".delivery/config.json": '{"issueLabels": ["ready"], "lifecycleStates": ["Working"]}\n',
        ".factory/config.yaml": "delivery:\n  lanes: [Working]\n",
        ".github/instructions/delivery.instructions.md": "# Delivery process\nDispatch contract owners.\n",
        ".git/hooks/post-checkout": "#!/bin/sh\n# Sweep finished worktrees\ngit worktree prune\nexit 97\n",
    }
    unrelated = {
        "tools/build.py": "# Build application\n",
        ".github/skills/build/SKILL.md": "# Build and test the application\n",
        ".github/agents/build.agent.md": "# Compile the application\n",
        ".github/ISSUE_TEMPLATE/bug.yml": "name: Bug report\nbody: []\n",
        ".app/config.json": '{"theme": "dark"}\n',
        ".app/state.json": '{"lifecycle": {"states": ["growing", "flowering"]}}\n',
        ".github/instructions/style.instructions.md": "# Python formatting rules\n",
    }
    for name, content in {**files, **unrelated}.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    before = {name: (repo / name).read_bytes() for name in (*files, *unrelated)}
    assets = install.competing_assets(repo)
    expected = (set(files) - {".delivery/config.json", ".factory/config.yaml", ".git/hooks/post-checkout"}) | {
        ".delivery/",
        ".factory/",
        "Git hooks/post-checkout",
    }
    assert {asset["path"] for asset in assets} == expected
    for asset in assets:
        assert asset["responsibility"]
        assert "preserving default" in asset["guidance"].lower()
        assert "keep" in asset["guidance"]
    for apply in (False, True):
        assert approved(install.setup_main, ["--target", str(repo), *(["--apply"] if apply else [])]) == 0
        records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        inventory = [record for record in records if record.get("kind") == "adoption"]
        assert {record["path"] for record in inventory} == expected
        assert all(record["action"] == "keep" and not record["applied"] for record in inventory)
    assert {name: (repo / name).read_bytes() for name in before} == before
    detail = str(doctor_checks(repo, capsys, monkeypatch)["competing-delivery-assets"]["detail"])
    for location in expected:
        assert location in detail
    assert (repo / ".git/hooks/post-checkout.pre-splice").read_bytes() == before.pop(".git/hooks/post-checkout")
    assert {name: (repo / name).read_bytes() for name in before} == before
    assert not (repo / ".git/hooks/post-checkout.legacy").exists()


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("sweep_kind", ["direct", "python-helper", "extensionless-helper", "directory-removal"])
@pytest.mark.spec("INSTALL-HOOK-4", "INSTALL-HOOK-5", "PIN-HOOK-4", "INSTALL-ADOPT-11")
def test_sweeping_hook_is_chained_by_default_preserving_both_hook_files(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, legacy: bool, sweep_kind: str
) -> None:
    run(repo, capsys, "--apply")
    # A configured hooks path is shared by this disposable clone's worktrees, just like .git/hooks.
    hooks = repo / ".project-hooks"
    hooks.mkdir()
    run_git(repo, "config", "core.hooksPath", str(hooks))
    sweep = "#!/bin/sh\ngit worktree prune\nexit 93\n"
    if sweep_kind == "python-helper":
        (repo / "tools").mkdir()
        (repo / "tools/tidy.py").write_text("import subprocess\nsubprocess.run(['git', 'worktree', 'prune'])\n")
        sweep = "#!/bin/sh\npython3 tools/tidy.py\n"
    elif sweep_kind == "extensionless-helper":
        (repo / "tools").mkdir()
        (repo / "tools/tidy").write_text("#!/bin/sh\ngit worktree prune\n")
        sweep = "#!/bin/sh\n./tools/tidy\n"
    elif sweep_kind == "directory-removal":
        sweep = "#!/bin/sh\ngit worktree list --porcelain | sed -n 's/^worktree //p' | tail -n +2 | xargs rm -rf\n"
    hook, old = hooks / "post-checkout", hooks / "post-checkout.legacy"
    hook.write_text(sweep)
    hook.chmod(0o751)
    if legacy:
        old.write_bytes(b"#!/bin/sh\n# older project hook\nexit 4\n")
        old.chmod(0o750)
    before = {path: (path.read_bytes(), path.stat().st_mode) for path in (hook, old) if path.exists()}
    for apply in (False, True):
        assert approved(install.setup_main, ["--target", str(repo), *(["--apply"] if apply else [])]) == 0
        records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        note = next(record["note"] for record in records if record.get("path") == "Git hooks/post-checkout")
        assert "preserving default" in note and "post-checkout.pre-splice" in note
        assert "No integration question" in note
    check = doctor_checks(repo, capsys, monkeypatch)["git-hook"]
    assert check["ok"] is True
    assert "preserved" in str(check["detail"]) and "running before SPLICE" in str(check["detail"])
    chained = hooks / "post-checkout.pre-splice"
    assert (chained.read_bytes(), chained.stat().st_mode) == before[hook]
    if legacy:
        assert (old.read_bytes(), old.stat().st_mode) == before[old]
    assert hook.read_text() == install.hook_wrapper()
    assert old.exists() is legacy


def checkout(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "checkout", *args], cwd=cwd, capture_output=True, text=True, check=False)


def hook(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """The installed hook run as Git runs it, for its exact exit status (Git reports any failure as 1)."""
    wrapper = repo / ".git/hooks/post-checkout"
    return subprocess.run([str(wrapper), *args], cwd=repo, capture_output=True, text=True, check=False)


@pytest.mark.spec("INSTALL-HOOK-2", "INSTALL-HOOK-3", "PIN-HOOK-2")
def test_hook_keeps_the_legacy_hooks_status(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hooks = repo / ".git/hooks"
    seen = repo.parent / "legacy-seen"
    (hooks / "post-checkout").write_text(f'#!/bin/sh\nprintf "%s %s %s\\n" "$1" "$2" "$3" >> "{seen}"\nexit 3\n')
    (hooks / "post-checkout").chmod(0o755)
    run(repo, capsys, "--apply")
    doctor_checks(repo, capsys, monkeypatch)
    head = run_git(repo, "rev-parse", "HEAD")
    assert checkout(repo, "-b", "plain").returncode != 0
    assert seen.read_text() == f"{head} {head} 1\n"
    assert hook(repo, "x", "y", "0").returncode == 3
    assert seen.read_text().splitlines()[-1] == "x y 0"
    (hooks / "post-checkout.pre-splice").unlink()
    assert hook(repo, "0" * 40, head, "1").returncode == 0


@pytest.mark.spec("INSTALL-HOOK-2", "INSTALL-REMOVE-1")
def test_project_hook_chaining_legacy_finishes_worktree_creation_once(repo: Path) -> None:
    hooks = repo / ".git/hooks"
    script = repo / "project-hook"
    seen = repo / ".git/project-hook-seen"
    script.write_text(
        f'printf "run\\n" >> "{seen}"\n'
        # Stop on re-entry even with the broken wrapper, without exhausting the host's processes.
        f'[ "$(wc -l < "{seen}")" -lt 2 ] || exit 97\n'
        'legacy="$(dirname "$0")/post-checkout.legacy"\n'
        '[ ! -x "$legacy" ] || "$legacy" "$@"\n'
    )
    launcher = hooks / "post-checkout"
    launcher.write_text(f'#!/bin/sh\n. "{script}"\n')
    launcher.chmod(0o755)
    assert install.git_hook(repo) == (True, "written")
    result = subprocess.run(
        ["git", "worktree", "add", "-b", "project-chain", str(repo.parent / "project-chain")],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert seen.read_text() == "run\n"
    assert not (repo / ".git/splice-clean.log").exists()


@pytest.mark.parametrize("current", [False, True])
@pytest.mark.spec("INSTALL-HOOK-6")
def test_doctor_repairs_the_earlier_hook_chain(repo: Path, current: bool) -> None:
    hooks = repo / ".git/hooks"
    wrapper = hooks / "post-checkout"
    text = install.hook_wrapper()
    wrapper.write_text(text if current else text.replace("post-checkout.pre-splice", "post-checkout.legacy"))
    legacy = hooks / "post-checkout.legacy"
    legacy.write_text("#!/bin/sh\nexit 3\n")
    legacy.chmod(0o751)
    mode = legacy.stat().st_mode
    assert install.git_hook(repo) == (True, "refreshed")
    chained = hooks / "post-checkout.pre-splice"
    assert not legacy.exists()
    assert chained.read_text() == "#!/bin/sh\nexit 3\n"
    assert chained.stat().st_mode == mode
    assert wrapper.read_text() == text
    assert hook(repo, "x", "y", "0").returncode == 3
    assert install.git_hook(repo) == (True, "current")


@pytest.mark.spec("INSTALL-HOOK-6")
def test_doctor_keeps_both_chained_files_when_pre_splice_already_exists(repo: Path) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text(install.hook_wrapper())
    for name in ("post-checkout.legacy", "post-checkout.pre-splice"):
        (hooks / name).write_text(f"#!/bin/sh\n# {name}\n")
    before = {path.name: path.read_bytes() for path in hooks.iterdir()}
    assert install.git_hook(repo) == (True, "current")
    assert {path.name: path.read_bytes() for path in hooks.iterdir()} == before


@pytest.mark.spec("INSTALL-HOOK-7")
def test_chained_hook_reentering_splice_stops_after_one_chain(repo: Path) -> None:
    hooks = repo / ".git/hooks"
    seen = repo / ".git/reentry-seen"
    project = hooks / "post-checkout"
    project.write_text(
        f'#!/bin/sh\nprintf "run\\n" >> "{seen}"\n'
        f'[ "$(wc -l < "{seen}")" -lt 2 ] || exit 97\n'
        '"$(dirname "$0")/post-checkout" "$@"\nexit 3\n'
    )
    project.chmod(0o755)
    assert install.git_hook(repo) == (True, "written")
    for _ in range(2):
        seen.unlink(missing_ok=True)
        result = subprocess.run(
            [str(project), "0" * 40, "a" * 40, "1"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert result.returncode == 3
        assert seen.read_text() == "run\n"


@pytest.mark.spec("INSTALL-HOOK-3", "PIN-HOOK-3", "INSTALL-REMOVE-1")
@pytest.mark.spec("LIFE-CLEAN-1")
def test_hook_runs_the_primary_checkouts_sweep_only_on_worktree_creation_and_goes_quiet_without_splice(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "splice")
    doctor_checks(repo, capsys, monkeypatch)
    log = repo / ".git/splice-clean.log"
    run_git(repo, "checkout", "-b", "plain")
    run_git(repo, "checkout", "main")
    assert not log.exists()
    run_git(repo, "worktree", "add", "-b", "agents/issue-1", str(repo.parent / "wt1"))
    for _ in range(100):
        if log.exists() and "delivery sweep" in log.read_text():
            break
        time.sleep(0.05)
    assert "delivery sweep (worktree created)" in log.read_text()
    # Uninstalled: the primary checkout no longer has SPLICE, so the hook starts nothing.
    import shutil

    settled = ""
    while settled != log.read_text():  # the first sweep runs in the background; let it finish
        settled = log.read_text()
        time.sleep(0.5)
    shutil.rmtree(repo / ".github/skills/splice-cli")
    before = log.read_text()
    run_git(repo, "worktree", "add", "-b", "agents/issue-2", str(repo.parent / "wt2"))
    time.sleep(0.5)
    assert log.read_text() == before


def test_template_inventory_is_complete() -> None:
    for path in (*install.SEEDED, install.CONFIG):
        assert (TEMPLATE / path).is_file(), path


@pytest.mark.parametrize("command", [None, 'echo "a: b" && exit 1', "pytest -k 'x or y' # comment", "*glob"])
@pytest.mark.spec("INSTALL-TOOL-3")
def test_rendered_yaml_templates_parse_for_any_command(
    repo: Path, capsys: pytest.CaptureFixture[str], command: str | None
) -> None:
    extra = ("--test-command", command) if command else ()
    run(repo, capsys, "--apply", *extra)
    workflow = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    step = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert step == (command or 'python3 .github/skills/splice-cli/scripts/splice.py specs --base ""')
    for path in (*(repo / ".github/workflows").glob("*.yml"), repo / install.CONTRACT_FORM):
        assert yaml.safe_load(path.read_text())


def test_upgrade_flags_superseded_splice_workflows_but_not_a_projects_own(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "nightly.yml").write_text("name: Nightly\njobs: {x: {run: python3 .github/splice/scripts/a.py}}\n")
    (workflows / "ci.yml").write_text("name: Their CI\n")
    records = run(repo, capsys, "--apply")
    superseded = next(
        r for r in records if r.get("path") == ".github/workflows/nightly.yml" and "superseded" in r["note"]
    )
    assert superseded["action"] == "keep" and "preview-release.yml" in superseded["note"]
    assert (workflows / "nightly.yml").exists()
    assert not any(r.get("path") == ".github/workflows/ci.yml" for r in records)
    assert (workflows / "pr-merge.yml").is_file() and (workflows / "ci.yml").read_text() == "name: Their CI\n"


@pytest.mark.spec("INSTALL-FILES-2")
def test_upgrade_flags_an_incompatible_pr_workflow_and_missing_trusted_authors(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    old_ci = (
        'run-name: "CI ${{ github.event.pull_request.number }}"\n'
        "jobs:\n  gate:\n    run: python3 .github/splice/scripts/splice_ci.py aggregate\n"
    )
    (workflows / "pr-merge.yml").write_text(old_ci)
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "ci": {"gateJob": "CI gate"}}\n')
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml" and r["kind"] == "seeded")
    legacy = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml" and r["kind"] == "migrate")
    assert ".github/splice/scripts/" in legacy["note"]
    for missing in ("splice-scope.yml", "splice-gate.yml", "run-name", "suites"):
        assert missing in ci["note"], missing
    assert any(r.get("path") == CONFIG and "trustedAuthors" in r.get("note", "") for r in records)


@pytest.mark.spec("INSTALL-DOCTOR-7")
def test_template_workflows_are_compatible() -> None:
    config = json.loads((TEMPLATE / ".splice/config.json").read_text().split('"defaultBranch"')[0] + '"x": 1}')
    config = {"ci": {"gateJob": "gate / CI gate"}, **config}
    assert install.ci_problems((TEMPLATE / ".github/workflows/pr-merge.yml").read_text(), config) == []
    assert (
        "ci.gateJob 'CI gate'"
        in install.ci_problems(
            (TEMPLATE / ".github/workflows/pr-merge.yml").read_text(), {"ci": {"gateJob": "CI gate"}}
        )[0]
    )
    full = (TEMPLATE / ".github/workflows/preview-release.yml").read_text()
    assert install.full_problems(full) == []
    # A Preview Release that does not grant its select job `actions: write` cannot cancel a run with nothing to test.
    assert "actions: write" in install.full_problems(full.replace("actions: write", "actions: read"))[0]


@pytest.mark.spec("DEP-DASH-1", "DEP-DASH-5")
def test_dependency_upkeep_ships_with_every_install_and_tracks_the_splice_pin(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    renovate = json.loads((repo / ".github/renovate.json").read_text())
    assert renovate["dependencyDashboardApproval"] is True
    (splice,) = renovate["customManagers"]
    assert splice["depNameTemplate"] == SPLICE
    match = re.search(splice["matchStrings"][0].replace("(?<", "(?P<"), (repo / ".splice/config.json").read_text())
    assert match and match["currentValue"] == VERSION
    workflow = yaml.safe_load((repo / ".github/workflows/dependency-dashboard.yml").read_text())
    assert workflow["jobs"]["dashboard"]["permissions"] == {
        "contents": "read",
        "issues": "write",
        "pull-requests": "read",
    }


# GitHub setup.


def setup_config(tmp_path: Path, **values: object) -> Path:
    kit = tmp_path / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": VERSION, **values}))
    return tmp_path


@pytest.mark.spec("INSTALL-START-2")
def test_labels_create_the_learnings_digest_labels_under_configured_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from delivery import github_setup

    target = setup_config(tmp_path, labels={"learningsCollected": "triaged"})
    created: list[str] = []

    def gh(*args: str, **_kwargs: object) -> object:
        if args[:2] == ("label", "create"):
            created.append(args[2])
        return [[{"name": "agent-intake", "color": "ededed", "description": "old"}]] if "--slurp" in args else {}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", gh)
    assert github_setup.labels(target, apply=True) == 0
    assert {"learnings-digest", "triaged"} <= set(created) and "learnings-collected" not in created
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert any(line["label"] == "learnings-digest" and line["action"] == "create" and line["applied"] for line in lines)


PROFILES = {"tiers": {"routine": {"model": "m-l"}, "standard": {"model": "m-m"}}}


@pytest.mark.spec("BUDGET-USAGE-10")
def test_profile_fields_plan_creates_missing_fields_and_reports_mismatches() -> None:
    from delivery import github_setup

    default = github_setup.profile_fields({"executionProfiles": None})
    assert len(default) == len(github_setup.PROFILE_FIELDS) and default[0]["options"] == [
        "routine",
        "standard",
        "critical",
    ]
    wanted = github_setup.profile_fields({"executionProfiles": PROFILES})
    assert [(field["name"], field["dataType"]) for field in wanted] == list(github_setup.PROFILE_FIELDS)
    assert wanted[0]["options"] == ["routine", "standard"] and wanted[-1]["options"] == ["Complete", "Partial"]
    existing = [
        {"name": "Status", "dataType": "SINGLE_SELECT", "options": [{"name": "Approved"}]},
        {"name": "Tier", "dataType": "SINGLE_SELECT", "options": [{"name": "routine"}]},
        {"name": "Model", "dataType": "TEXT", "options": []},
        {"name": "Budget", "dataType": "TEXT", "options": []},
    ]
    plan = {item["name"]: item for item in github_setup.plan_fields(wanted, existing)}
    assert plan["Tier"]["action"] == "mismatch" and "standard" in plan["Tier"]["note"]
    assert plan["Model"]["action"] == "unchanged"
    assert plan["Budget"]["action"] == "mismatch" and "TEXT" in plan["Budget"]["note"]
    assert {name for name, item in plan.items() if item["action"] == "create"} == {
        "Budget extensions",
        "AI credits used",
        "Models used",
        "Model calls",
        "Input tokens",
        "Cached-input tokens",
        "Output tokens",
        "Agent-min",
        "Elapsed min",
        "Rework cycles",
        "Budget pauses",
        "Resource coverage",
    }
    with pytest.raises(github_setup.SetupError):
        github_setup.profile_fields({"executionProfiles": {"tiers": {}}})


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize("profiles", [None, PROFILES])
@pytest.mark.spec("INSTALL-START-1", "INSTALL-START-2")
@pytest.mark.spec("BUDGET-USAGE-10", "BUDGET-USAGE-12", "CLI-TOOL-3")
def test_project_creates_usage_fields_with_apply_with_or_without_profiles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    apply: bool,
    profiles: dict[str, object] | None,
) -> None:
    from delivery import github_setup

    target = setup_config(tmp_path, project={"number": 4, "url": "u"}, executionProfiles=profiles)
    created: list[dict[str, object]] = []
    lanes = [{"id": f"o{i}", "name": lane} for i, (lane, _, _) in enumerate(github_setup.LANES)]
    fields = [{"id": "F1", "name": "Model", "dataType": "TEXT"}, {"id": "F2", "name": "Title", "dataType": "TITLE"}]

    def graphql(query: str, **variables: object) -> dict[str, object]:
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
        if "createProjectV2Field" in query:
            created.append(variables)
            return {"createProjectV2Field": {"projectV2Field": {"id": "new"}}}
        if query.lstrip().startswith("mutation"):
            return {}
        project = {
            "id": "P_4",
            "number": 4,
            "url": "u",
            "title": "Delivery",
            "field": {"id": "F", "options": lanes},
            "fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}},
        }
        return {"user": {"projectV2": project}}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kw: {"node_id": "R_1"})
    monkeypatch.setattr(github_setup, "graphql", graphql)
    monkeypatch.setattr(github_setup, "has_status_board", lambda *_args: True)
    assert github_setup.project(target, apply=apply, number=None, title="t") == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    planned = {line["field"]: line["action"] for line in lines if "field" in line}
    assert planned["Model"] == "unchanged" and len(planned) == len(github_setup.PROFILE_FIELDS)
    expected = [name for name, _ in github_setup.PROFILE_FIELDS if name != "Model"]
    assert [variables["name"] for variables in created] == (expected if apply else [])
    if apply:
        tier = next(variables for variables in created if variables["name"] == "Tier")
        tiers = ["routine", "standard"] if profiles else ["routine", "standard", "critical"]
        assert tier["type"] == "SINGLE_SELECT" and [o["name"] for o in tier["options"]] == tiers
        budget = next(variables for variables in created if variables["name"] == "Budget")
        assert budget["type"] == "NUMBER" and budget["options"] is None


def test_project_adds_only_missing_usage_fields_and_is_idempotent_on_readback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from copy import deepcopy

    from delivery import github_setup

    target = setup_config(tmp_path, project={"number": 4, "url": "u"}, executionProfiles=None)
    lanes = [{"id": f"o{i}", "name": lane} for i, (lane, _, _) in enumerate(github_setup.LANES)]
    fields = [
        {
            "id": "TIER",
            "name": "Tier",
            "dataType": "SINGLE_SELECT",
            "options": [{"id": tier, "name": tier} for tier in ("routine", "standard", "critical")],
        },
        {"id": "BUDGET", "name": "Budget", "dataType": "NUMBER", "options": []},
        {"id": "CREDITS", "name": "AI credits used", "dataType": "NUMBER", "options": []},
        {"id": "MODEL", "name": "Model", "dataType": "TEXT", "options": []},
        {"id": "AGENT_MIN", "name": "Agent-min", "dataType": "NUMBER", "options": []},
        {"id": "ELAPSED_MIN", "name": "Elapsed min", "dataType": "NUMBER", "options": []},
        {
            "id": "COVERAGE",
            "name": "Resource coverage",
            "dataType": "SINGLE_SELECT",
            "options": [{"id": value, "name": value} for value in github_setup.COVERAGE_OPTIONS],
        },
    ]
    original_fields = deepcopy(fields)
    created: list[dict[str, object]] = []

    def graphql(query: str, **variables: object) -> dict[str, object]:
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
        if "createProjectV2Field" in query:
            created.append(variables)
            options = variables["options"] or []
            fields.append(
                {
                    "id": f"new-{variables['name']}",
                    "name": variables["name"],
                    "dataType": variables["type"],
                    "options": [{"name": option["name"]} for option in options],
                }
            )
            return {"createProjectV2Field": {"projectV2Field": {"id": "new"}}}
        if "node(id:$project)" in query:
            return {"node": {"fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}}}}
        project = {
            "id": "P_4",
            "number": 4,
            "url": "u",
            "title": "Delivery",
            "field": {"id": "F", "options": lanes},
            "fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}},
        }
        return {"user": {"projectV2": project}}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kw: {"node_id": "R_1"})
    monkeypatch.setattr(github_setup, "graphql", graphql)
    monkeypatch.setattr(github_setup, "has_status_board", lambda *_args: True)
    monkeypatch.setattr(github_setup, "auto_add_subissues_guidance", lambda *_args, **_kwargs: None)

    assert github_setup.project(target, apply=True, number=None, title="t") == 0
    expected = {
        "Budget extensions": "TEXT",
        "Models used": "TEXT",
        "Model calls": "NUMBER",
        "Input tokens": "NUMBER",
        "Cached-input tokens": "NUMBER",
        "Output tokens": "NUMBER",
        "Rework cycles": "NUMBER",
        "Budget pauses": "NUMBER",
    }
    assert {field["name"]: field["type"] for field in created} == expected
    assert fields[: len(original_fields)] == original_fields

    config = json.loads((target / ".splice/config.json").read_text())
    assert github_setup.usage_field_status(config) == (True, "every usage field is present")
    capsys.readouterr()

    assert github_setup.project(target, apply=False, number=None, title="t") == 0
    repeated = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert not [item for item in repeated if item.get("action") == "create"]
    assert len(created) == len(expected)


@pytest.mark.spec("BUDGET-PROFILE-1")
def test_execution_profiles_render_tiers_with_budget_ranges(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply", "--execution-profiles", "routine=fast-1,standard=main-2,critical=deep-3")
    tiers = json.loads((repo / ".splice/config.json").read_text())["executionProfiles"]["tiers"]
    models = {name: tier["model"] for name, tier in tiers.items()}
    assert models == {"routine": "fast-1", "standard": "main-2", "critical": "deep-3"}
    assert all("effort" not in tier for tier in tiers.values())
    assert tiers["standard"]["budget"] == {"minimum": 150, "maximum": 800}


@pytest.mark.spec("BUDGET-PROFILE-1")
def test_execution_profiles_default_off_and_reject_incomplete_specs(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    assert json.loads((repo / ".splice/config.json").read_text())["executionProfiles"] is None
    spec = ["--execution-profiles", "routine=a,standard=b"]
    assert install.install_main(["--target", str(repo), "--commit", COMMIT, *spec]) == 2
    assert "needs a model for critical" in capsys.readouterr().out


class TierProject:
    def __init__(self) -> None:
        self.field = {
            "id": "TIER",
            "name": "Tier",
            "dataType": "SINGLE_SELECT",
            "options": [
                {"id": name, "name": name, "color": "BLUE", "description": f"keep {name}"}
                for name in ("low", "medium", "high", "special")
            ],
        }
        self.items = {f"item-{name}": name for name in ("low", "medium", "high", "special")}
        self.effort = {"id": "EFFORT", "name": "Effort", "dataType": "TEXT", "value": "keep"}
        self.writes: list[dict] = []
        self.bad_readback = False

    def graphql(self, query: str, **values: object) -> dict:
        from copy import deepcopy

        if "updateProjectV2ItemFieldValue" in query:
            self.writes.append(values)
            self.items[values["item"]] = values["option"]
            return {
                "updateProjectV2ItemFieldValue": {
                    "projectV2Item": {"id": values["item"], "fieldValueByName": {"optionId": values["option"]}}
                }
            }
        if "updateProjectV2Field(" in query:
            assert values["field"] == "TIER"
            self.writes.append(values)
            self.field["options"] = deepcopy(values["options"])
            remaining = {option["id"] for option in self.field["options"]}
            self.items = {item: option if option in remaining else None for item, option in self.items.items()}
            return {"updateProjectV2Field": {"projectV2Field": {"id": "TIER"}}}
        if "items(first:100" in query:
            options = {option["id"]: option["name"] for option in self.field["options"]}
            # Two pages ensure previews and applies include every selected item.
            entries = list(self.items.items())
            page = entries[:2] if values["cursor"] is None else entries[2:]
            return {
                "node": {
                    "items": {
                        "nodes": [
                            {
                                "id": item,
                                "fieldValueByName": {"optionId": option, "name": options[option]} if option else None,
                            }
                            for item, option in page
                        ],
                        "pageInfo": {"hasNextPage": values["cursor"] is None, "endCursor": "next"},
                    }
                }
            }
        if "query($field:ID!)" in query:
            return {"node": {"options": [] if self.bad_readback else deepcopy(self.field["options"])}}
        if 'field(name:"Tier")' in query:
            return {"node": {"field": deepcopy(self.field)}}
        if "fields(first:100)" in query:
            fields = [
                {
                    **field,
                    "id": field["name"],
                    "options": [{"id": name, "name": name} for name in field.get("options", [])],
                }
                for field in github_setup.profile_fields({})
                if field["name"] != "Tier"
            ]
            return {
                "node": {
                    "id": "PROJECT",
                    "fields": {"nodes": [deepcopy(self.field), *fields], "pageInfo": {"hasNextPage": False}},
                }
            }
        raise AssertionError((query, values))


@pytest.mark.spec("BUDGET-USAGE-13", "BUDGET-USAGE-14", "BUDGET-USAGE-12")
@pytest.mark.parametrize("coalesce", [False, True])
def test_project_tier_migration_previews_and_preserves_every_selection_and_unrelated_option(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], coalesce: bool
) -> None:
    from copy import deepcopy

    project = TierProject()
    if coalesce:
        project.field["options"].append(
            {"id": "canonical", "name": "standard", "color": "RED", "description": "existing"}
        )
    before = deepcopy(project.field)
    items = dict(project.items)
    monkeypatch.setattr(github_setup, "graphql", project.graphql)
    config = {"project": {"id": "PROJECT"}}
    github_setup.migrate_project_tiers(config, apply=False)
    preview = json.loads(capsys.readouterr().out)
    assert preview["action"] == "migrate" and preview["applied"] is False
    assert [(item["from"], item["to"]) for item in preview["selections"]] == [
        ("low", "routine"),
        ("medium", "standard"),
        ("high", "critical"),
    ]
    assert project.field == before and project.items == items and project.writes == []
    github_setup.migrate_project_tiers(config, apply=True)
    assert [option["name"] for option in project.field["options"]] == (
        ["routine", "critical", "special", "standard"] if coalesce else ["routine", "standard", "critical", "special"]
    )
    assert project.items == {**items, **({"item-medium": "canonical"} if coalesce else {})}
    assert project.field["options"][0] == {**before["options"][0], "name": "routine"}
    assert next(option for option in project.field["options"] if option["name"] == "special") == before["options"][3]
    assert project.effort == {"id": "EFFORT", "name": "Effort", "dataType": "TEXT", "value": "keep"}
    capsys.readouterr()
    github_setup.migrate_project_tiers(config, apply=False)
    assert capsys.readouterr().out == ""


def test_project_tier_migration_reports_a_failed_readback(monkeypatch: pytest.MonkeyPatch) -> None:
    project = TierProject()
    project.bad_readback = True
    monkeypatch.setattr(github_setup, "graphql", project.graphql)
    with pytest.raises(github_setup.SetupError, match="options readback mismatch"):
        github_setup.migrate_project_tiers({"project": {"id": "PROJECT"}}, apply=True)


@pytest.mark.spec("INSTALL-UPGRADE-6", "INSTALL-UPGRADE-7")
@pytest.mark.parametrize("command", ["setup", "install", "upgrade", "legacy-upgrade"])
def test_setup_and_upgrade_preview_then_apply_configuration_and_project_tier_migrations(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    from contextlib import nullcontext

    run(repo, capsys, "--apply")
    path = repo / CONFIG
    config = json.loads(path.read_text())
    profiles = {
        "tiers": {
            name: {
                "model": f"chosen-{name}",
                "budget": {"minimum": 7, "maximum": 900},
                "use": f"chosen {name}",
                "effort": {"ignored": True},
            }
            for name in ("low", "medium", "high")
        }
    }
    config.update(executionProfiles=profiles, project={"id": "PROJECT"}, custom={"preserve": [1, 2]})
    before = json.dumps(config, indent=2) + "\n"
    path.write_text(before)
    source_path = path
    if command == "legacy-upgrade":
        source_path = repo / install.LEGACY_CONFIG
        source_path.parent.mkdir(parents=True, exist_ok=True)
        path.rename(source_path)
    project = TierProject()
    monkeypatch.setattr(github_setup, "graphql", project.graphql)
    monkeypatch.setattr(release, "release_checkout", lambda *_args: nullcontext((ROOT, COMMIT)))
    real_run = subprocess.run

    def target_install(args: list[str], **kwargs: object) -> subprocess.CompletedProcess:
        if len(args) > 2 and args[2] == "install":
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown):
                result = install.install_main(args[3:])
            return subprocess.CompletedProcess(args, result, shown.getvalue(), "")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", target_install)
    digest: str | None = None

    def execute(apply: bool) -> int:
        if command == "setup":
            return install.setup(repo, apply=apply, preview=digest)
        if command == "install":
            return install.install(repo, apply=apply, commit=COMMIT, preview=digest)
        return install.upgrade(repo, VERSION, apply=apply, preview=digest)

    assert execute(False) == 0
    output = capsys.readouterr().out
    digest = preview_of(output)
    preview = [json.loads(line) for line in output.splitlines()]
    migration = next(item for item in preview if "tierMigration" in item)
    assert migration["tierMigration"] == {"low": "routine", "medium": "standard", "high": "critical"}
    assert migration["removeStoredEffort"] == ["low", "medium", "high"]
    assert next(item for item in preview if item.get("field") == "Tier")["selections"]
    assert source_path.read_text() == before and project.writes == []
    if command == "legacy-upgrade":
        assert not path.exists()
    assert execute(True) == 0
    updated = json.loads(path.read_text())
    assert updated["executionProfiles"] == {
        "tiers": {
            new: {key: value for key, value in profiles["tiers"][old].items() if key != "effort"}
            for old, new in (("low", "routine"), ("medium", "standard"), ("high", "critical"))
        }
    }
    assert updated["custom"] == config["custom"] and updated["project"] == config["project"]
    assert [option["name"] for option in project.field["options"]] == ["routine", "standard", "critical", "special"]
    assert project.items == {f"item-{name}": name for name in ("low", "medium", "high", "special")}
    capsys.readouterr()
    assert execute(False) == 0
    assert not any(
        "tierMigration" in item or item.get("action") == "migrate"
        for item in (json.loads(line) for line in capsys.readouterr().out.splitlines())
    )


@pytest.mark.spec("INSTALL-DOCTOR-11", "CONFIG-TIER-3", "CONFIG-TIER-6")
def test_doctor_resolves_legacy_high_and_ignores_stored_effort(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    path = repo / CONFIG
    config = json.loads(path.read_text())
    config["executionProfiles"] = {"tiers": {"high": {"model": "chosen", "effort": {"ignored": True}}}}
    text = json.dumps(config)
    path.write_text(text)
    check = doctor_checks(repo, capsys, monkeypatch)["tiers"]
    assert check["ok"] and check["detail"] == "critical"
    assert path.read_text() == text


def doctor_checks(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> dict[str, dict[str, object]]:
    real = subprocess.run

    def gh_offline(command: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[0] == "gh":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", gh_offline)
    if not os.environ.get(release.SOURCE):
        monkeypatch.setenv(release.SOURCE, str(repo.parent / "no-splice-source"))
    install.doctor(repo)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    checks = {record["check"]: record for record in records if "check" in record}
    assert not any("finalize-setup" in record for record in records)
    return checks


@pytest.mark.spec("DEP-DASH-8", "DEP-DASH-9")
@pytest.mark.parametrize(
    ("wired", "secrets", "detail"),
    [
        (True, "present", None),
        (False, "present", "project_token"),
        (True, "missing", "repository secret"),
        (False, "missing", "project_token"),
        (True, "forbidden", "cannot read repository secret names"),
        (True, "malformed", "cannot read repository secret names"),
        (True, "timeout", "cannot read repository secret names"),
    ],
)
def test_doctor_dependency_token_guidance_never_changes_readiness(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    wired: bool,
    secrets: str,
    detail: str | None,
) -> None:
    run(repo, capsys, "--apply")
    real = subprocess.run
    secret_state = "present"
    requested: list[list[str]] = []

    def command(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if args[0] != "gh":
            return real(args, **kwargs)  # type: ignore[call-overload,no-any-return]
        requested.append(args)
        if args[1:3] == ["secret", "list"]:
            assert args == ["gh", "secret", "list", "--json", "name"]
            if secret_state == "timeout":
                raise subprocess.TimeoutExpired(args, 30)
            if secret_state == "forbidden":
                return subprocess.CompletedProcess(args, 1, "", "HTTP 403: Resource not accessible by integration")
            output = {
                "present": '[{"name": "SPLICE_PROJECT_TOKEN"}]',
                "missing": "[]",
                "malformed": "not JSON",
            }[secret_state]
            return subprocess.CompletedProcess(args, 0, output, "")
        return subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(install.subprocess, "run", command)
    monkeypatch.setattr(install, "required_check_status", lambda *_args: (True, "configured"))
    monkeypatch.setattr(install, "contract_intake_status", lambda *_args: (True, "none"))
    monkeypatch.setattr(github_setup, "project_status", lambda *_args: (True, "configured"))
    monkeypatch.setattr(github_setup, "usage_field_status", lambda *_args: (True, "configured"))
    install.git_hook(repo)
    baseline_code = install.doctor(repo)
    baseline = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    path = repo / ".github/workflows/dependency-dashboard.yml"
    if not wired:
        path.write_text(
            path.read_text().replace("      project_token: ${{ secrets.SPLICE_PROJECT_TOKEN }}\n", "")
            + "\n  unrelated:\n    secrets:\n      project_token: ${{ secrets.SPLICE_PROJECT_TOKEN }}\n"
        )
    secret_state = secrets
    assert install.doctor(repo) == baseline_code
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    guidance = [record for record in records if record.get("recommendation") == "dependency-project-token"]
    if detail is None:
        assert not guidance
    else:
        assert len(guidance) == 1
        assert detail in guidance[0]["detail"] and "SPLICE_PROJECT_TOKEN" in guidance[0]["detail"]
        if secrets in {"forbidden", "malformed", "timeout"}:
            assert "missing repository secret" not in guidance[0]["detail"]
    assert [record for record in records if "check" in record] == [record for record in baseline if "check" in record]
    assert any(args[1:3] == ["secret", "list"] for args in requested)


@pytest.mark.spec("INSTALL-ADOPT-5")
def test_doctor_warns_when_the_plan_does_not_support_rules(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    real = subprocess.run
    requested: list[list[str]] = []

    def command(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if args[0] != "gh":
            return real(args, **kwargs)  # type: ignore[call-overload,no-any-return]
        requested.append(args)
        if args[1:3] == ["repo", "view"]:
            return subprocess.CompletedProcess(args, 0, '{"nameWithOwner": "octo/app"}', "")
        if args[1:3] == ["api", "repos/octo/app/rules/branches/main"]:
            return subprocess.CompletedProcess(
                args,
                1,
                "",
                "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)",
            )
        return subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(install.subprocess, "run", command)
    monkeypatch.setattr(github_setup, "project_status", lambda *_args: (True, "configured"))
    monkeypatch.setattr(github_setup, "usage_field_status", lambda *_args: (True, "configured"))
    install.doctor(repo)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    check = next(record for record in records if record.get("check") == "required-check")
    assert check["ok"] is True and check["warning"] is True
    assert "plan" in check["detail"] and "private repository" in check["detail"]
    assert "upgrade" in check["detail"] and "public" in check["detail"]
    assert "GitHub does not enforce" in check["detail"] and "only SPLICE's queue" in check["detail"]
    assert not any("finalize-setup" in record for record in records)
    assert any("repos/octo/app/rules/branches/main" in args for args in requested)


@pytest.mark.spec("INSTALL-DOCTOR-2")
def test_doctor_on_a_bare_repository_reports_only_that_splice_is_missing(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert set(checks) == {"installed", "gh-auth"}
    assert checks["installed"]["ok"] is False and "/splice-init" in str(checks["installed"]["detail"])


@pytest.mark.parametrize(
    ("pinned", "commit", "advice"),
    [
        ("0.0.1", COMMIT, "run it through splice.py, which runs the default branch's SPLICE"),
        ("99.0.0", COMMIT, "pull main and start a new chat"),
        (VERSION, "", "without its release commit (spliceCommit)"),
    ],
)
@pytest.mark.spec("INSTALL-DOCTOR-3", "PIN-DOCTOR-2")
def test_doctor_checks_the_pin_its_commit_and_that_this_splice_is_the_default_branchs(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    pinned: str,
    commit: str,
    advice: str,
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["version-pin"]["ok"] is True
    config = repo / CONFIG
    text = config.read_text().replace(f'"spliceVersion": "{VERSION}"', f'"spliceVersion": "{pinned}"')
    config.write_text(text.replace(f'"spliceCommit": "{COMMIT}"', f'"spliceCommit": "{commit}"'))
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"]["ok"] is False and advice in str(checks["version-pin"]["detail"])
    # The thin workflows call the installed reusable workflows, whatever the pin says.
    assert checks["workflow-calls"]["ok"] is True


@pytest.mark.spec("PIN-DOCTOR-2")
def test_doctor_explains_the_newer_upgrade_worktree_after_handover(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "install pinned SPLICE")
    run_git(repo, "push", "origin", "main")
    worktree = repo.parent / "upgrade"
    run_git(repo, "worktree", "add", "-b", "upgrade", str(worktree))
    config = worktree / CONFIG
    config.write_text(config.read_text().replace(f'"spliceVersion": "{VERSION}"', '"spliceVersion": "99.0.0"'))
    monkeypatch.setenv(splice_common.DISPATCHED, "1")
    pin = doctor_checks(worktree, capsys, monkeypatch)["version-pin"]
    assert pin["ok"] is False
    detail = str(pin["detail"])
    assert "99.0.0" in detail and f"main pins {VERSION}" in detail
    assert "expected until the upgrade merges" in detail
    assert "splice.py" not in detail


@pytest.mark.spec("INSTALL-DOCTOR-4", "PIN-DOCTOR-1")
def test_doctor_requires_every_splice_workflow_call_to_be_the_installed_local_workflow(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["version-pin"]["ok"] is True and checks["workflow-calls"]["ok"] is True
    assert checks["legacy-layout"]["ok"] is True
    full = repo / ".github/workflows/preview-release.yml"
    local = "uses: ./.github/workflows/splice-full-select.yml"
    full.write_text(
        full.read_text().replace(local, "uses: agdelarue/splice/.github/workflows/splice-full-select.yml@v1.4.0")
    )
    calls = doctor_checks(repo, capsys, monkeypatch)
    detail = str(calls["workflow-calls"]["detail"])
    assert calls["workflow-calls"]["ok"] is False
    assert (
        "preview-release.yml job select calls agdelarue/splice/.github/workflows/splice-full-select.yml@v1.4.0"
        in detail
    )
    assert f"splice.py upgrade {VERSION} --apply" in detail
    # A tag alone on a local path names a release too.
    full.write_text(
        full.read_text()
        .replace("agdelarue/splice/.github/workflows/splice-full-select.yml@v1.4.0", local + "@v1.4.0")
        .replace("uses: uses: ", "uses: ")
    )
    assert doctor_checks(repo, capsys, monkeypatch)["workflow-calls"]["ok"] is False
    for path in (repo / ".github/workflows").glob("*.yml"):
        if not path.name.startswith("splice-"):
            path.unlink()
    none = doctor_checks(repo, capsys, monkeypatch)["workflow-calls"]
    assert none["ok"] is False and "no workflow calls SPLICE's installed reusable workflows" in str(none["detail"])


@pytest.mark.spec("INSTALL-DOCTOR-18", "CLI-TOOL-2")
def test_doctor_reports_missing_setup_as_ordinary_failed_checks(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply", *RECORD_KEYS]) == 0
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Install SPLICE")
    run_git(repo, "push", "-q", "origin", "main")
    capsys.readouterr()
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    checks = doctor_checks(repo, capsys, monkeypatch)
    unfinished = {name for name, check in checks.items() if not check["ok"]}
    assert {"workflow-calls", "pr-workflow"} <= set(unfinished)
    assert "splice-files" not in unfinished and "version-pin" not in unfinished
    assert checks["splice-files"]["ok"] is True and checks["version-pin"]["ok"] is True


@pytest.mark.spec("INSTALL-DOCTOR-6", "PIN-LAYOUT-4")
def test_doctor_flags_an_earlier_layout_left_in_the_repository(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    (repo / ".github/splice/scripts").mkdir(parents=True)
    (repo / ".github/copilot-instructions.md").write_text(LEGACY_BLOCK)
    checks = doctor_checks(repo, capsys, monkeypatch)
    legacy = checks["legacy-layout"]
    assert legacy["ok"] is False and ".github/splice/" in str(legacy["detail"])
    assert "the SPLICE block in .github/copilot-instructions.md" in str(legacy["detail"])


@pytest.mark.parametrize(
    ("workflow", "check", "other"),
    [
        (install.PR_MERGE, "pr-workflow", "preview-release-workflow"),
        (install.PREVIEW_RELEASE, "preview-release-workflow", "pr-workflow"),
    ],
)
@pytest.mark.spec("INSTALL-DOCTOR-7")
def test_doctor_names_each_workflow_check_after_the_workflow_it_verifies(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    workflow: Path | str,
    check: str,
    other: str,
) -> None:
    run(repo, capsys, "--apply")
    (repo / workflow).unlink()
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks[check]["ok"] is False and "the whole workflow" in str(checks[check]["detail"])
    assert checks[other]["ok"] is True


@pytest.mark.spec("SPEC-ADOPT-5")
def test_spec_indexes_are_seeded_once_under_the_configured_root(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["specs"] == {"root": "docs", "domain": "origin"}
    assert config["ci"]["suites"]["specs"] == {"jobs": ["specs"], "stages": ["pr", "full"]}
    for path in install.SPEC_INDEXES:
        assert "domain: origin\n" in (repo / path).read_text()
    assert doctor_checks(repo, capsys, monkeypatch)["specs"]["ok"] is True
    (repo / "docs/README.md").write_text("# Ours\n")
    records = run(repo, capsys, "--apply")
    assert next(r for r in records if r.get("path") == "docs/README.md")["action"] == "keep"
    assert (repo / "docs/README.md").read_text() == "# Ours\n"
    (repo / "docs/technical-specs/README.md").unlink()
    specs = doctor_checks(repo, capsys, monkeypatch)["specs"]
    assert specs["ok"] is False and "docs/technical-specs/README.md" in str(specs["detail"])

    config["specs"] = {"root": "spec", "domain": "acme"}
    (repo / ".splice/config.json").write_text(json.dumps(config))
    run(repo, capsys, "--apply")
    assert "domain: acme\n" in (repo / "spec/product-specs/README.md").read_text()


@pytest.mark.spec("INSTALL-OVERVIEW-1", "SPEC-ADOPT-5")
def test_setup_seeds_the_overview_index_once_and_keeps_an_existing_one(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    overview = repo / "docs/design-specs/README.md"
    assert "type: index\n" in overview.read_text() and "domain: origin\n" in overview.read_text()
    assert "- [Design specs](design-specs/README.md): " in (repo / "docs/README.md").read_text()
    assert not (repo / "docs/constitution.md").exists()
    ours = overview.read_text() + "- [App](../../README.md): Entry. Covers: `docs/product-specs/app/a.md`.\n"
    overview.write_text(ours)
    records = run(repo, capsys, "--apply")
    assert next(r for r in records if r.get("path") == "docs/design-specs/README.md")["action"] == "keep"
    assert overview.read_text() == ours


@pytest.mark.spec("SPEC-ADOPT-5")
def test_upgrade_seeds_the_contract_form_and_flags_the_superseded_work_form(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    old = repo / ".github/ISSUE_TEMPLATE/work.yml"
    old.parent.mkdir(parents=True)
    old.write_text("name: Work contract\n")
    (repo / "docs").mkdir()
    (repo / "docs/README.md").write_text("# Our docs\n")
    records = run(repo, capsys, "--apply")
    assert (repo / install.CONTRACT_FORM).is_file() and old.read_text() == "name: Work contract\n"
    readme = next(r for r in records if r.get("path") == "docs/README.md")
    assert readme["action"] == "keep" and "not a spec index yet" in readme["note"]
    assert (repo / "docs/product-specs/README.md").is_file()


@pytest.mark.spec("INSTALL-FILES-1", "INSTALL-FILES-5", "INSTALL-DOCTOR-12", "PIN-LAYOUT-2", "PIN-DOCTOR-3")
def test_doctor_checks_splices_files_equal_the_default_branchs_without_reaching_splice(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The lifecycle CLIs depend on SPLICE's files, the contract form's format included: doctor compares them with the
    default branch's, read with Git, naming each missing, edited or stale file; SPLICE's repository is never read."""
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    run(repo, capsys, "--apply", commit=sha)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "install SPLICE")
    run_git(repo, "push", "-q", "origin", "main")
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    passed = doctor_checks(repo, capsys, monkeypatch)["splice-files"]
    assert passed["ok"] is True, passed
    form = repo / install.CONTRACT_FORM
    form.write_text(form.read_text() + "      # Never paste raw reports.\n")
    (repo / ".github/skills/splice-old").mkdir()
    (repo / ".github/skills/splice-old/SKILL.md").write_text("old\n")
    (repo / install.INSTRUCTIONS_FILE).unlink()
    scope = repo / ".github/workflows/splice-scope.yml"
    scope.write_text(scope.read_text().replace("ci kit-check", "ci scope"))
    detail = str(doctor_checks(repo, capsys, monkeypatch)["splice-files"]["detail"])
    assert f"differs {install.CONTRACT_FORM}" in detail and "stale .github/skills/splice-old/SKILL.md" in detail
    assert f"missing {install.INSTRUCTIONS_FILE}" in detail and f"upgrade {VERSION} --apply" in detail
    assert "differs .github/workflows/splice-scope.yml" in detail
    monkeypatch.setenv(release.SOURCE, str(source))
    restored = run(repo, capsys, "--apply", commit=sha)
    assert {r["path"] for r in restored if r.get("kind") == "splice"} == {
        str(install.CONTRACT_FORM),
        ".github/skills/splice-old/SKILL.md",
        str(install.INSTRUCTIONS_FILE),
        ".github/workflows/splice-scope.yml",
    }
    assert not (repo / ".github/skills/splice-old").exists()
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable"))
    assert doctor_checks(repo, capsys, monkeypatch)["splice-files"]["ok"] is True
    # A worktree moving the pin is an upgrade: only its release's own checks, run from what its Lead's proof kept,
    # judge it, and doctor fetches nothing.
    config = repo / CONFIG
    config.write_text(config.read_text().replace(sha, "d" * 40))
    moved = doctor_checks(repo, capsys, monkeypatch)
    assert "splice-files" not in moved and "workflow-calls" not in moved
    assert moved["upgrade-release"]["ok"] is False and "lead proof" in str(moved["upgrade-release"]["detail"])
    config.write_text(config.read_text().replace("d" * 40, sha))
    # Without the default branch to compare with, the check fails instead of passing unchecked.
    run_git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    unread = doctor_checks(repo, capsys, monkeypatch)["splice-files"]
    assert unread["ok"] is False and "cannot read origin/main" in str(unread["detail"])


def test_research_off_seeds_no_research_readme(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "research": None}))
    run(repo, capsys, "--apply")
    assert not (repo / "research").exists()


@pytest.mark.spec("INSTALL-DOCTOR-8", "INSTALL-TOOL-3")
def test_setup_seeds_a_test_plan_and_doctor_checks_it(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    assert config["ci"]["suites"]["checks"] == {
        "jobs": ["test"],
        "stages": ["local", "pr", "full"],
        "local": 'python3 .github/skills/splice-cli/scripts/splice.py specs --base ""',
    }
    checks = doctor_checks(repo, capsys, monkeypatch)
    plan = checks["test-plan"]
    assert plan["ok"] is True
    # The seeded workflow is wired: the gate needs every suite job, scope controls each, each tests the candidate.
    wired = ("gate-needs", "scope-control", "candidate-checkout", "plan-references")
    assert all(checks[name]["ok"] for name in wired), [checks[name] for name in wired]
    assert "required-check" not in checks  # read through gh, which is offline here
    config["ci"]["suites"]["checks"] = {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}
    config_path.write_text(json.dumps(config))
    plan = doctor_checks(repo, capsys, monkeypatch)["test-plan"]
    assert plan["ok"] is True and plan["detail"] == "local: checks; pr: checks, specs; full: checks, specs"
    workflow = repo / ".github/workflows/pr-merge.yml"
    workflow.write_text(workflow.read_text().replace("needs: [scope, test, specs]", "needs: [scope, test, specs, e2e]"))
    config["ci"]["suites"]["checks"]["narrow"] = "tools/pick-tests"
    config_path.write_text(json.dumps(config))
    detail = str(doctor_checks(repo, capsys, monkeypatch)["test-plan"]["detail"])
    assert "gate jobs in no suite: e2e" in detail and "`tools/pick-tests` not found" in detail
    del config["ci"]["suites"]
    config_path.write_text(json.dumps(config))
    plan = doctor_checks(repo, capsys, monkeypatch)["test-plan"]
    assert plan["ok"] is False and str(plan["detail"]).startswith("ci.suites is missing")


@pytest.mark.spec("INSTALL-DOCTOR-11", "CONFIG-TIER-3")
def test_doctor_requires_a_high_tier_when_execution_profiles_set_tiers(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["tiers"]["ok"] is True
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["executionProfiles"] = {
        "tiers": {"routine": {"model": "m", "budget": {"minimum": 1, "maximum": 2}}, "standard": {"model": "s"}}
    }
    config_path.write_text(json.dumps(config))
    tiers = doctor_checks(repo, capsys, monkeypatch)["tiers"]
    assert tiers["ok"] is False and "no `critical`" in str(tiers["detail"])


def test_a_detected_test_command_also_runs_locally(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    run(repo, capsys, "--apply")
    suites = json.loads((repo / ".splice/config.json").read_text())["ci"]["suites"]
    assert suites["checks"] == {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}


@pytest.mark.spec("INSTALL-DOCTOR-9")
def test_doctor_checks_the_named_cleanup_command_exists(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["cleanup"] == {
        "check": "cleanup",
        "ok": True,
        "detail": "no project cleanup command (optional)",
    }
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["cleanup"] = {"command": "tools/teardown-stack --force"}
    config_path.write_text(json.dumps(config))
    missing = doctor_checks(repo, capsys, monkeypatch)["cleanup"]
    assert missing["ok"] is False and "`tools/teardown-stack` not found" in str(missing["detail"])
    (repo / "tools").mkdir()
    (repo / "tools/teardown-stack").write_text("#!/bin/sh\n")
    assert doctor_checks(repo, capsys, monkeypatch)["cleanup"]["ok"] is True


@pytest.mark.spec("CI-RUN-1", "WF-CALLER-1")
@pytest.mark.spec("INSTALL-DOCTOR-5")
def test_a_configured_runner_reaches_every_splice_call_and_doctor_checks_it(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    labels = ["self-hosted", "ci-linux"]
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "ci": {"runsOn": labels}}))
    run(repo, capsys, "--apply")
    pr_merge = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    assert pr_merge["jobs"]["scope"]["with"]["runs-on"] == json.dumps(labels)
    assert pr_merge["jobs"]["test"]["runs-on"] == labels
    assert doctor_checks(repo, capsys, monkeypatch)["workflow-runners"]["ok"] is True
    promote = repo / ".github/workflows/preview-release-manual-promote.yml"
    promote.write_text(promote.read_text().replace(f"runs-on: '{json.dumps(labels)}'", "runs-on: ubuntu-latest"))
    check = doctor_checks(repo, capsys, monkeypatch)["workflow-runners"]
    assert check["ok"] is False and "preview-release-manual-promote.yml job promote runs on ubuntu-latest" in str(
        check["detail"]
    )


@pytest.mark.spec("INSTALL-DOCTOR-16")
def test_doctor_usage_fields_reports_missing_and_mistyped_project_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    from delivery import github_setup

    fields = [
        {"name": "Tier", "dataType": "SINGLE_SELECT", "options": [{"name": "routine"}, {"name": "standard"}]},
        {"name": "Budget", "dataType": "TEXT"},
    ]
    monkeypatch.setattr(
        github_setup,
        "graphql",
        lambda _query, **_vars: {"node": {"fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}}}},
    )
    assert github_setup.usage_field_status({})[0] is False
    ok, detail = github_setup.usage_field_status({"project": {"id": "P_1"}, "executionProfiles": None})
    assert not ok and "Tier lacks options critical" in detail and "Budget is TEXT, not NUMBER" in detail
    assert "Model is missing" in detail

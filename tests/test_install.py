from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import pytest
import yaml

import install
from conftest import TEMPLATE, run_git


def run(repo: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> list[dict]:
    assert install.main(["files", "--target", str(repo), *extra]) == 0
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_preview_writes_nothing(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = run_git(repo, "status", "--porcelain")
    records = run(repo, capsys)
    assert run_git(repo, "status", "--porcelain") == before
    assert {r["action"] for r in records if "path" in r} == {"create"}
    assert records[-1]["summary"].startswith("preview")


def test_apply_installs_rendered_kit_and_is_idempotent(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    records = run(repo, capsys, "--apply")
    assert records[-1]["tests"] == "make"
    kit = repo / ".github/splice"
    assert os.access(kit / "scripts/splice_ci.py", os.X_OK)
    assert os.access(kit / "hooks/post-checkout", os.X_OK)
    assert (kit / "VERSION").read_text().strip() == json.loads((install.PLUGIN_ROOT / "plugin.json").read_text())[
        "version"
    ]
    ci = (repo / ".github/workflows/pr-merge.yml").read_text()
    assert "branches: [main]" in ci and 'run: "make test"' in ci and "{{" not in ci.replace("${{", "")
    config = json.loads((kit / "config.json").read_text())
    assert config["defaultBranch"] == "main"
    assert "id: kind" in (repo / ".github/ISSUE_TEMPLATE/contract.yml").read_text()
    assert not (repo / ".github/ISSUE_TEMPLATE/work.yml").exists()
    assert "never authority" in (repo / "research/README.md").read_text()
    assert config["research"] == "research"
    settings = json.loads((repo / ".github/copilot/settings.json").read_text())
    assert settings["enabledPlugins"] == {"splice@splice": True}
    assert "<!-- splice:begin" in (repo / ".github/copilot-instructions.md").read_text()

    again = run(repo, capsys, "--apply")
    assert {r["action"] for r in again if "path" in r} <= {"unchanged", "keep"}


def test_existing_files_are_kept_and_instructions_block_upserted(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr-merge.yml").write_text("name: Existing\n")
    (repo / ".github/copilot-instructions.md").write_text("# House rules\n\nBe kind.\n")
    records = run(repo, capsys, "--apply")
    ci = next(r for r in records if r.get("path") == ".github/workflows/pr-merge.yml")
    assert ci["action"] == "keep" and "the SPLICE CI gate job" in ci["note"]
    assert (workflows / "pr-merge.yml").read_text() == "name: Existing\n"
    text = (repo / ".github/copilot-instructions.md").read_text()
    assert text.startswith("# House rules\n\nBe kind.\n\n<!-- splice:begin")
    assert text.endswith("<!-- splice:end -->\n")
    # A changed managed block is replaced in place, keeping surrounding content.
    edited = text.replace("## SPLICE Delivery", "## Old heading") + "\nAfter.\n"
    (repo / ".github/copilot-instructions.md").write_text(edited)
    run(repo, capsys, "--apply")
    final = (repo / ".github/copilot-instructions.md").read_text()
    assert "## SPLICE Delivery" in final and "Old heading" not in final and final.endswith("\nAfter.\n")


def test_unbalanced_block_is_refused() -> None:
    with pytest.raises(install.InstallError):
        install.upsert_block("<!-- splice:begin x -->\nno end\n", "block")


@pytest.mark.parametrize(
    ("files", "kind", "command"),
    [
        ({"package.json": '{"scripts": {"test": "vitest"}}', "pnpm-lock.yaml": ""}, "pnpm", "pnpm test"),
        ({"package.json": '{"scripts": {"test": "jest"}}', "package-lock.json": "{}"}, "npm", "npm test"),
        ({"package.json": '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}'}, "none", None),
        ({"uv.lock": ""}, "uv", "uv run pytest"),
        ({"go.mod": "module x\n"}, "go", "go test ./..."),
        ({"Cargo.toml": ""}, "cargo", "cargo test --all-targets"),
        ({}, "none", None),
    ],
)
def test_test_command_detection(tmp_path: Path, files: dict[str, str], kind: str, command: str | None) -> None:
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    detected, _, cmd = install.detect_tests(tmp_path)
    assert detected == kind
    if command:
        assert cmd == command
    else:
        assert cmd.endswith("exit 1")


def test_linked_worktree_and_subdirectory_targets_are_refused(repo: Path) -> None:
    linked = repo.parent / "linked"
    run_git(repo, "worktree", "add", "-b", "agents/x", str(linked))
    with pytest.raises(install.InstallError, match="primary checkout"):
        install.check_target(linked)
    (repo / "sub").mkdir()
    with pytest.raises(install.InstallError, match="repository root"):
        install.check_target(repo / "sub")


def test_git_hook_chains_existing_hook(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    hooks = repo / ".git/hooks"
    (hooks / "post-checkout").write_text("#!/bin/sh\necho mine\n")
    assert install.main(["git-hook", "--target", str(repo)]) == 0
    assert json.loads(capsys.readouterr().out)["action"] == "chain-existing"
    assert "echo mine" in (hooks / "post-checkout").read_text()
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    capsys.readouterr()
    assert (hooks / "post-checkout.legacy").read_text() == "#!/bin/sh\necho mine\n"
    assert (hooks / "post-checkout").read_text() == install.HOOK_WRAPPER
    assert install.HOOK_MARKER in install.HOOK_WRAPPER
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    assert json.loads(capsys.readouterr().out)["action"] == "unchanged"
    assert (hooks / "post-checkout").read_text() == install.HOOK_WRAPPER
    assert (hooks / "post-checkout.legacy").read_text() == "#!/bin/sh\necho mine\n"


def test_git_hook_replaces_an_earlier_copied_hook_with_the_wrapper(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hook = repo / ".git/hooks/post-checkout"
    hook.write_text((TEMPLATE / install.TRACKED_HOOK).read_text())
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    assert json.loads(capsys.readouterr().out)["action"] == "update"
    assert hook.read_text() == install.HOOK_WRAPPER and os.access(hook, os.X_OK)
    assert not (repo / ".git/hooks/post-checkout.legacy").exists()


def installed_hook(repo: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    """The kit committed in the primary checkout with the wrapper installed; the tracked hook's path."""
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
    capsys.readouterr()
    return repo / install.TRACKED_HOOK


def checkout(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "checkout", *args], cwd=cwd, capture_output=True, text=True, check=False)


def hook(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """The installed hook run as Git runs it, for its exact exit status (Git reports any failure as 1)."""
    wrapper = repo / ".git/hooks/post-checkout"
    return subprocess.run([str(wrapper), *args], cwd=repo, capture_output=True, text=True, check=False)


def test_tracked_hook_edits_take_effect_without_reinstalling(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tracked = installed_hook(repo, capsys)
    wrapper = repo / ".git/hooks/post-checkout"
    before = wrapper.read_bytes()
    seen = repo.parent / "seen"
    tracked.write_text(f'#!/bin/sh\nprintf "%s|%s|%s|%s\\n" "$0" "$1" "$2" "$3" >> "{seen}"\nexit 4\n')
    head = run_git(repo, "rev-parse", "HEAD")
    assert checkout(repo, "-b", "plain").returncode != 0
    assert seen.read_text().endswith(f".git/hooks/post-checkout|{head}|{head}|1\n")
    assert hook(repo, "a", "b c", "0").returncode == 4
    assert seen.read_text().splitlines()[-1] == f"{wrapper}|a|b c|0"
    assert wrapper.read_bytes() == before


def test_missing_tracked_hook_reports_once_and_succeeds(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tracked = installed_hook(repo, capsys)
    tracked.unlink()
    result = checkout(repo, "-b", "plain")
    assert result.returncode == 0
    notices = [line for line in result.stderr.splitlines() if line.startswith("splice:")]
    assert len(notices) == 1 and str(tracked) in notices[0] and "install.py files" in notices[0]
    # An earlier hook still runs, and its status is the checkout's.
    legacy = repo / ".git/hooks/post-checkout.legacy"
    legacy.write_text('#!/bin/sh\necho "legacy $3" >&2\nexit 5\n')
    legacy.chmod(0o755)
    result = hook(repo, "a", "b", "1")
    assert result.returncode == 5 and result.stderr.splitlines()[-1] == "legacy 1"
    assert checkout(repo, "main").returncode != 0


def test_tracked_hook_chains_the_legacy_hook_from_the_hooks_directory(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hooks = repo / ".git/hooks"
    seen = repo.parent / "legacy-seen"
    (hooks / "post-checkout").write_text(f'#!/bin/sh\nprintf "%s %s %s\\n" "$1" "$2" "$3" >> "{seen}"\nexit 3\n')
    (hooks / "post-checkout").chmod(0o755)
    installed_hook(repo, capsys)
    assert (hooks / "post-checkout").read_text() == install.HOOK_WRAPPER
    head = run_git(repo, "rev-parse", "HEAD")
    assert checkout(repo, "-b", "plain").returncode != 0
    assert seen.read_text() == f"{head} {head} 1\n"
    assert hook(repo, "x", "y", "0").returncode == 3
    assert seen.read_text().splitlines()[-1] == "x y 0"


def test_hook_runs_sweep_only_on_worktree_creation(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    assert install.main(["git-hook", "--target", str(repo), "--apply"]) == 0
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


def test_template_inventory_is_complete() -> None:
    for path in (*install.MANAGED, *install.SEEDED):
        assert (TEMPLATE / path).is_file(), path


@pytest.mark.parametrize("command", [None, 'echo "a: b" && exit 1', "pytest -k 'x or y' # comment", "*glob"])
def test_rendered_yaml_templates_parse_for_any_command(
    repo: Path, capsys: pytest.CaptureFixture[str], command: str | None
) -> None:
    extra = ("--test-command", command) if command else ()
    run(repo, capsys, "--apply", *extra)
    workflow = yaml.safe_load((repo / ".github/workflows/pr-merge.yml").read_text())
    step = workflow["jobs"]["test"]["steps"][-1]["run"]
    assert step == (command or 'echo "Set the test command in .github/workflows/pr-merge.yml (job: test)" && exit 1')
    for path in (
        ".github/workflows/preview-release.yml",
        ".github/workflows/preview-release-check.yml",
        ".github/workflows/preview-release-bless.yml",
        ".github/ISSUE_TEMPLATE/contract.yml",
    ):
        assert yaml.safe_load((repo / path).read_text())


def test_upgrade_removes_retired_scripts_and_flags_superseded_workflows(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = repo / ".github/splice/scripts"
    scripts.mkdir(parents=True)
    (scripts / "splice_contract.py").write_text("old\n")
    monkeypatch.setattr(install, "RETIRED", (install.KIT / "scripts/splice_contract.py",))
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "nightly.yml").write_text("name: Nightly\n")
    records = run(repo, capsys, "--apply")
    retired = next(r for r in records if r.get("path", "").endswith("splice_contract.py"))
    assert retired["action"] == "remove" and retired["applied"]
    assert not (scripts / "splice_contract.py").exists()
    superseded = next(r for r in records if r.get("path") == ".github/workflows/nightly.yml")
    assert superseded["action"] == "keep" and "preview-release.yml" in superseded["note"]
    assert (workflows / "nightly.yml").exists()


def test_managed_files_cover_the_whole_kit_except_config() -> None:
    names = {str(path) for path in install.MANAGED}
    assert ".github/splice/config.json" not in names
    assert ".github/splice/scripts/splice_ci.py" in names
    assert ".github/splice/hooks/post-checkout" in names


def test_upgrade_flags_an_incompatible_ci_workflow_and_missing_trusted_authors(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    old_ci = (
        'run-name: "CI ${{ github.event.pull_request.number }}"\n'
        "jobs:\n  gate:\n    run: python3 x/splice_ci.py aggregate\n"
    )
    (workflows / "ci.yml").write_text(old_ci)
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text('{"schemaVersion": 1, "labels": {"nightlyFailure": "nightly-ci-failure"}}\n')
    (kit / "VERSION").write_text("0.4.0\n")
    records = run(repo, capsys)
    ci = next(r for r in records if r.get("path") == ".github/workflows/ci.yml")
    assert "run-name" in ci["note"] and "suites" in ci["note"] and "CI gate job" not in ci["note"]
    assert "pr-merge.yml" in ci["note"]
    config = next(r for r in records if r.get("path") == ".github/splice/config.json")
    assert "trustedAuthors" in config["note"]


def test_template_ci_workflow_is_compatible() -> None:
    assert install.ci_problems((TEMPLATE / ".github/workflows/pr-merge.yml").read_text()) == []
    full = (TEMPLATE / ".github/workflows/preview-release.yml").read_text()
    assert install.full_problems(full) == []
    # A Preview Release kept from an earlier kit cannot cancel a run with nothing to test.
    assert "actions: write" in install.full_problems(full.replace("actions: write", "actions: read"))[0]


def test_upgrade_keeps_earlier_workflow_names_instead_of_seeding_duplicates(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    for earlier in install.RENAMED.values():
        (repo / earlier).write_text("name: Earlier\n")
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.4.0\n")
    records = run(repo, capsys, "--apply")
    for new, earlier in install.RENAMED.items():
        assert not (repo / new).exists()
        record = next(r for r in records if r.get("path") == str(earlier))
        assert record["action"] == "keep" and new.name in record["note"]


def test_fresh_install_seeds_new_workflow_names_beside_unrelated_ones(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: Their CI\n")
    run(repo, capsys, "--apply")
    assert (workflows / "pr-merge.yml").is_file() and (workflows / "ci.yml").read_text() == "name: Their CI\n"


def test_dependency_upkeep_ships_with_every_install_and_tracks_splice(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    renovate = json.loads((repo / ".github/renovate.json").read_text())
    assert renovate["dependencyDashboardApproval"] is True
    (splice,) = renovate["customManagers"]
    assert splice["depNameTemplate"] == install.plugin_repository()
    assert re.match(splice["matchStrings"][0].replace("(?<", "(?P<"), (repo / ".github/splice/VERSION").read_text())
    workflow = yaml.safe_load((repo / ".github/workflows/dependency-dashboard.yml").read_text())
    assert workflow["permissions"] == {"contents": "read", "issues": "write", "pull-requests": "read"}


def test_upgrade_links_new_workflows_to_the_kept_earlier_ones(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: CI\n")
    (workflows / "full-ci.yml").write_text("name: Full CI\n")
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.4.0\n")
    run(repo, capsys, "--apply")
    check = yaml.safe_load((workflows / "preview-release-check.yml").read_text())
    assert check[True]["workflow_run"]["workflows"] == ["Full CI"]
    assert not (workflows / "preview-release.yml").exists()


def test_upgrade_from_a_nightly_kit_calls_the_kept_pr_workflow(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: CI\n")
    (workflows / "nightly.yml").write_text("name: Nightly\n")
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "VERSION").write_text("0.1.0\n")
    run(repo, capsys, "--apply")
    assert not (workflows / "pr-merge.yml").exists()
    preview = yaml.safe_load((workflows / "preview-release.yml").read_text())
    assert preview["jobs"]["validate"]["uses"] == "./.github/workflows/ci.yml"


# GitHub setup.


def setup_config(tmp_path: Path, **values: object) -> Path:
    kit = tmp_path / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, **values}))
    return tmp_path


def test_labels_create_the_learnings_digest_labels_under_configured_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import github_setup

    target = setup_config(tmp_path, labels={"learningsCollected": "triaged"})
    created: list[str] = []

    def gh(*args: str, **_kwargs: object) -> object:
        if args[:2] == ("label", "create"):
            created.append(args[2])
        return [{"name": "agent-intake"}] if args[:2] == ("label", "list") else {}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", gh)
    assert github_setup.labels(target, apply=True) == 0
    assert {"learnings-digest", "triaged"} <= set(created) and "learnings-collected" not in created
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert {"label": "learnings-digest", "action": "create", "applied": True} in lines


PROFILES = {"tiers": {"low": {"model": "m-l"}, "medium": {"model": "m-m"}}}


def test_profile_fields_plan_creates_missing_fields_and_reports_mismatches() -> None:
    import github_setup

    assert github_setup.profile_fields({"executionProfiles": None}) == []
    wanted = github_setup.profile_fields({"executionProfiles": PROFILES})
    assert [(field["name"], field["dataType"]) for field in wanted] == list(github_setup.PROFILE_FIELDS)
    assert wanted[0]["options"] == ["low", "medium"] and wanted[-1]["options"] == ["Complete", "Partial"]
    existing = [
        {"name": "Status", "dataType": "SINGLE_SELECT", "options": [{"name": "Ready"}]},
        {"name": "Tier", "dataType": "SINGLE_SELECT", "options": [{"name": "low"}]},
        {"name": "Model", "dataType": "TEXT", "options": []},
        {"name": "Budget", "dataType": "TEXT", "options": []},
    ]
    plan = {item["name"]: item for item in github_setup.plan_fields(wanted, existing)}
    assert plan["Tier"]["action"] == "mismatch" and "medium" in plan["Tier"]["note"]
    assert plan["Model"]["action"] == "unchanged"
    assert plan["Budget"]["action"] == "mismatch" and "TEXT" in plan["Budget"]["note"]
    assert {name for name, item in plan.items() if item["action"] == "create"} == {
        "Effort",
        "AI credits used",
        "Agent-min",
        "Elapsed min",
        "Resource coverage",
    }
    with pytest.raises(github_setup.SetupError):
        github_setup.profile_fields({"executionProfiles": {"tiers": {}}})


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.parametrize("profiles", [None, PROFILES])
def test_project_creates_profile_fields_only_with_profiles_and_apply(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    apply: bool,
    profiles: dict[str, object] | None,
) -> None:
    import github_setup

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
            "field": {"id": "F", "options": lanes},
            "fields": {"nodes": fields, "pageInfo": {"hasNextPage": False}},
        }
        return {"user": {"projectV2": project}}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kw: {"node_id": "R_1"})
    monkeypatch.setattr(github_setup, "graphql", graphql)
    assert github_setup.project(target, apply=apply, number=None, title="t", replace=False) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    planned = {line["field"]: line["action"] for line in lines if "field" in line}
    if profiles is None:
        assert planned == {} and created == []
        return
    assert planned["Model"] == "unchanged" and len(planned) == len(github_setup.PROFILE_FIELDS)
    expected = [name for name, _ in github_setup.PROFILE_FIELDS if name != "Model"]
    assert [variables["name"] for variables in created] == (expected if apply else [])
    if apply:
        tier = next(variables for variables in created if variables["name"] == "Tier")
        assert tier["type"] == "SINGLE_SELECT" and [o["name"] for o in tier["options"]] == ["low", "medium"]
        budget = next(variables for variables in created if variables["name"] == "Budget")
        assert budget["type"] == "NUMBER" and budget["options"] is None


def test_execution_profiles_render_tiers_with_budget_ranges(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(repo, capsys, "--apply", "--execution-profiles", "low=fast-1,medium=main-2,high=deep-3")
    tiers = json.loads((repo / ".github/splice/config.json").read_text())["executionProfiles"]["tiers"]
    models = {name: tier["model"] for name, tier in tiers.items()}
    assert models == {"low": "fast-1", "medium": "main-2", "high": "deep-3"}
    assert tiers["high"]["effort"] == "high" and tiers["medium"]["budget"] == {"minimum": 150, "maximum": 800}


def test_execution_profiles_default_off_and_reject_incomplete_specs(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(repo, capsys, "--apply")
    assert json.loads((repo / ".github/splice/config.json").read_text())["executionProfiles"] is None
    assert install.main(["files", "--target", str(repo), "--execution-profiles", "low=a,medium=b"]) == 2
    assert "needs a model for high" in capsys.readouterr().out


def doctor_checks(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> dict[str, dict[str, object]]:
    real = subprocess.run

    def gh_offline(command: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[0] == "gh":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", gh_offline)
    install.doctor(repo)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    return {record["check"]: record for record in records if "check" in record}


def test_doctor_on_a_bare_repository_reports_only_that_splice_is_missing(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert set(checks) == {"installed", "gh-auth"}
    assert checks["installed"]["ok"] is False


@pytest.mark.parametrize(
    ("installed", "advice"), [("0.0.1", "upgrade the repository kit"), ("99.0.0", "update your SPLICE plugin")]
)
def test_doctor_says_which_side_of_a_version_skew_to_update(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, installed: str, advice: str
) -> None:
    run(repo, capsys, "--apply")
    (repo / ".github/splice/VERSION").write_text(installed + "\n")
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["kit-version"]["ok"] is False and advice in str(checks["kit-version"]["detail"])
    assert "core-intact" not in checks


def test_doctor_flags_local_edits_to_splice_core(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    assert doctor_checks(repo, capsys, monkeypatch)["core-intact"]["ok"] is True
    lead = repo / ".github/splice/scripts/lead.py"
    lead.write_text(lead.read_text() + "# local tweak\n")
    core = doctor_checks(repo, capsys, monkeypatch)["core-intact"]
    assert core["ok"] is False and "scripts/lead.py" in str(core["detail"])


@pytest.mark.parametrize(
    ("workflow", "check", "other"),
    [
        (install.PR_MERGE, "pr-workflow", "preview-release-workflow"),
        (install.PREVIEW_RELEASE, "preview-release-workflow", "pr-workflow"),
    ],
)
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


def test_spec_indexes_are_seeded_once_under_the_configured_root(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config = json.loads((repo / ".github/splice/config.json").read_text())
    assert config["specs"] == {"root": "docs", "domain": "origin"}
    assert config["ci"]["suites"]["specs"] == ["specs"]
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
    (repo / ".github/splice/config.json").write_text(json.dumps(config))
    run(repo, capsys, "--apply")
    assert "domain: acme\n" in (repo / "spec/product-specs/README.md").read_text()


def test_upgrade_seeds_the_contract_form_and_flags_the_superseded_work_form(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    old = repo / ".github/ISSUE_TEMPLATE/work.yml"
    old.parent.mkdir(parents=True)
    old.write_text("name: Work contract\n")
    (repo / "docs").mkdir()
    (repo / "docs/README.md").write_text("# Our docs\n")
    records = run(repo, capsys, "--apply")
    kept = next(r for r in records if r.get("path") == str(old.relative_to(repo)))
    assert kept["action"] == "keep" and "superseded by .github/ISSUE_TEMPLATE/contract.yml" in kept["note"]
    assert (repo / install.CONTRACT_FORM).is_file() and old.is_file()
    readme = next(r for r in records if r.get("path") == "docs/README.md")
    assert readme["action"] == "keep" and "not a spec index yet" in readme["note"]
    assert (repo / "docs/product-specs/README.md").is_file()
    assert doctor_checks(repo, capsys, monkeypatch)["contract-form"]["ok"] is True


def test_doctor_flags_a_contract_form_without_the_kind(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    form = repo / install.CONTRACT_FORM
    form.parent.mkdir(parents=True)
    form.write_text((TEMPLATE / install.CONTRACT_FORM).read_text().replace("id: kind", "id: style"))
    records = run(repo, capsys, "--apply")
    kept = next(r for r in records if r.get("path") == str(install.CONTRACT_FORM))
    assert kept["action"] == "keep" and "kind" in kept["note"]
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["contract-form"]["ok"] is False and "kind" in str(checks["contract-form"]["detail"])


def test_research_off_seeds_no_research_readme(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kit = repo / ".github/splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"research": None}))
    run(repo, capsys, "--apply")
    assert not (repo / "research").exists()

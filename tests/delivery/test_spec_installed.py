"""End to end over disposable repositories: SPLICE installed by /splice-init runs its PR checks with its installed
reusable workflows while SPLICE's repository is unreachable, and a repository of the previous minor, calling SPLICE's
workflows remotely, ends with only local calls and its own jobs after `upgrade`."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from test_install import RECORD_KEYS, release_source
from test_spec_in_repo import installer

from conftest import ROOT, VERSION, run_git
from delivery import install, release
from delivery.kit import kit_files, owned_files, remote_calls, splice_calls

PREVIOUS = "0.32.0"
PREVIOUS_COMMIT = "01dd9780b2b6687d4aa78614c21ec78501a29ed6"
EXPRESSION = re.compile(r"\$\{\{\s*(.+?)\s*\}\}")


def run_job(checkout: Path, reusable: str, job: str, context: dict[str, str]) -> dict[str, str]:
    """Run the `run:` steps of an installed reusable workflow's job as Actions runs them, in `checkout` (the job's
    `repo` folder): bash with -eo pipefail, each step's env resolved from `context`, the job's outputs collected from
    GITHUB_OUTPUT. A step whose `if:` names `context["false"]` is skipped."""
    workflow = yaml.safe_load((checkout / ".github/workflows" / reusable).read_text())
    output = checkout.parent / f"{reusable}.output"
    output.write_text("")
    for step in workflow["jobs"][job]["steps"]:
        if "run" not in step:
            assert step["uses"].startswith("actions/checkout@") and "repository" not in step["with"]
            continue
        env = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
        env.update(
            GITHUB_ACTIONS="true",
            GITHUB_OUTPUT=str(output),
            GITHUB_STEP_SUMMARY=str(checkout.parent / "summary.md"),
            GITHUB_EVENT_PATH=context["event"],
            GITHUB_REPOSITORY="octo/app",
            # SPLICE's repository is unreachable: any fetch of a release fails.
            SPLICE_SOURCE=str(checkout.parent / "unreachable-splice"),
        )
        for key, value in (step.get("env") or {}).items():
            env[key] = EXPRESSION.sub(lambda match: context[match[1]], str(value))
        result = subprocess.run(
            ["bash", "-eo", "pipefail", "-c", step["run"]],
            cwd=checkout,
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        assert result.returncode == 0, (reusable, step.get("name"), result.stdout, result.stderr)
    return dict(line.split("=", 1) for line in output.read_text().splitlines() if "=" in line)


@pytest.mark.spec("INSTALL-LOCAL-2", "INSTALL-FILES-8", "INSTALL-FILES-9", "INSTALL-LOCAL-1", "WF-RUN-2")
@pytest.mark.spec("INSTALL-SETUP-1", "WF-CALLER-1")
def test_a_repository_installed_by_splice_init_runs_its_pr_checks_with_splice_unreachable(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    module = installer()
    real = module.run
    monkeypatch.setattr(
        module,
        "run",
        lambda *args, cwd=None, check=True: (
            "https://github.com/octo/app/pull/1" if args[0] == "gh" else str(real(*args, cwd=cwd, check=check))
        ),
    )
    assert module.main(["--target", str(repo), "--version", VERSION, "--apply", *RECORD_KEYS]) == 0
    capfd.readouterr()
    # The setup pull request merges: SPLICE, its reusable workflows and seed templates included, is in the repository.
    run_git(repo, "switch", "-q", "main")
    run_git(repo, "merge", "-q", "--ff-only", "splice/setup")
    run_git(repo, "push", "-q", "origin", "main")
    assert owned_files(repo) == kit_files(source / "kit")
    assert (repo / ".github/workflows/splice-scope.yml").is_file()
    assert (repo / install.TEMPLATES_PATH / ".github/workflows/pr-merge.yml").is_file()

    # From now on SPLICE's repository is unreachable. The Finalize setup seeds the thin workflows from the installed
    # templates, calling the installed reusable workflows locally.
    monkeypatch.setenv(release.SOURCE, str(tmp_path / "unreachable-splice"))
    monkeypatch.setattr(install, "trusted_author", lambda: json.dumps("octo"))
    monkeypatch.setattr(install, "migrate_project_tiers", lambda *_args, **_kwargs: None)  # GitHub's Project
    (repo / "Makefile").write_text("test:\n\techo ok\n")
    assert install.setup_main(["--target", str(repo), "--apply", *RECORD_KEYS]) == 0
    capfd.readouterr()
    merge = (repo / ".github/workflows/pr-merge.yml").read_text()
    jobs = yaml.safe_load(merge)["jobs"]
    assert {jobs[job]["uses"] for job in ("scope", "specs", "gate")} == {
        f"./.github/workflows/splice-{name}.yml" for name in ("scope", "specs", "gate")
    }
    assert remote_calls(repo) == [] and "agdelarue/splice" not in merge
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")

    # A pull request changing project code, checked out by Actions as its merge commit.
    run_git(repo, "switch", "-q", "-c", "7")
    (repo / "src.py").write_text("x = 1\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "A project change")
    run_git(repo, "push", "-q", "origin", "7")
    base, head = run_git(repo, "rev-parse", "main"), run_git(repo, "rev-parse", "7")
    runner = tmp_path / "runner"
    checkout = runner / "repo"
    run_git(tmp_path, "clone", "-q", run_git(repo, "remote", "get-url", "origin"), str(checkout))
    run_git(checkout, "fetch", "-q", "origin", "7")
    run_git(checkout, "-c", "user.name=ci", "-c", "user.email=ci@ci", "merge", "-q", "--no-ff", "FETCH_HEAD")
    event = runner / "event.json"
    pull = {"number": 1, "base": {"ref": "main", "sha": base}, "head": {"ref": "7", "sha": head}}
    event.write_text(json.dumps({"pull_request": pull}))
    context = {
        "event": str(event),
        "github.event.pull_request.base.sha": base,
        "inputs.ref": "",
        "inputs.suites": "",
        "inputs.base": base,
        "inputs.job": "",
    }
    scope = run_job(checkout, "splice-scope.yml", "scope", context)
    assert scope["candidate"] == head and scope["base"] == base and json.loads(scope["suites"]) == ["checks", "specs"]
    run_job(checkout, "splice-specs.yml", "specs", context)
    needs = {
        "scope": {"result": "success", "outputs": scope},
        "test": {"result": "success", "outputs": {}},
        "specs": {"result": "success", "outputs": {}},
    }
    run_job(checkout, "splice-gate.yml", "gate", {**context, "inputs.needs": json.dumps(needs)})
    assert not list(checkout.rglob("__pycache__"))
    # A failed check fails the gate the default-branch ruleset requires.
    with pytest.raises(AssertionError, match="did not succeed: test"):
        failed = {**needs, "test": {"result": "failure", "outputs": {}}}
        run_job(checkout, "splice-gate.yml", "gate", {**context, "inputs.needs": json.dumps(failed)})


def previous_minor(repo: Path) -> dict[str, str]:
    """A repository set up by SPLICE 0.32.0: its seeded workflows calling SPLICE remotely at its tag, customized with
    the project's own jobs, permissions, secrets and comments, and 0.32.0's SPLICE files. Returns the workflows."""
    workflows = repo / ".github/workflows"
    workflows.mkdir(parents=True)
    texts = {}
    for path in sorted((ROOT / "tests/fixtures/release-0.32.0/workflows").glob("*.yml")):
        text = path.read_text().replace("{{TEST_SETUP}}\n", "").replace("{{TEST_COMMAND}}", '"make test"')
        for key, value in {
            "SPLICE_REPOSITORY": "agdelarue/splice",
            "SPLICE_VERSION": PREVIOUS,
            "DEFAULT_BRANCH": "main",
            "RUNS_ON": '"ubuntu-latest"',
            "RUNS_ON_JOB": '"ubuntu-latest"',
        }.items():
            text = text.replace("{{" + key + "}}", value)
        texts[path.name] = text
    texts["pr-merge.yml"] += (
        "\n  # The project's own end-to-end suite, with its own secrets.\n"
        "  e2e:\n    needs: scope\n    if: contains(fromJSON(needs.scope.outputs.suites), 'e2e')\n"
        "    runs-on: [self-hosted, gpu]\n    permissions:\n      contents: read\n      id-token: write\n"
        "    steps:\n      - uses: actions/checkout@v4\n        with:\n          ref: ${{ inputs.ref || github.sha }}\n"
        "      - run: make e2e\n        env:\n          TOKEN: ${{ secrets.E2E_TOKEN }}\n"
    )
    for name, text in texts.items():
        (workflows / name).write_text(text)
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=tar", PREVIOUS_COMMIT, "kit/.github"],
        capture_output=True,
        check=True,
    ).stdout
    subprocess.run(["tar", "-x", "--strip-components=1", "-C", str(repo)], input=archive, check=True)
    config = {"schemaVersion": 1, "spliceVersion": PREVIOUS, "spliceCommit": PREVIOUS_COMMIT, "defaultBranch": "main"}
    (repo / ".splice").mkdir()
    (repo / ".splice/config.json").write_text(json.dumps(config, indent=2) + "\n")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", f"SPLICE {PREVIOUS}")
    run_git(repo, "push", "-q", "origin", "main")
    return texts


@pytest.mark.spec("INSTALL-UPGRADE-10", "PIN-INSTALL-5", "PIN-INSTALL-2", "INSTALL-FILES-3", "INSTALL-FILES-8")
def test_a_previous_minor_repository_upgraded_ends_with_only_local_calls_and_its_own_jobs(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    texts = previous_minor(repo)
    assert len(remote_calls(repo)) == 11
    source, sha = release_source(tmp_path, "0.33.0")
    monkeypatch.setenv(release.SOURCE, str(source))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    capfd.readouterr()
    assert install.upgrade_main(["0.33.0", "--target", str(repo)]) == 0
    preview = [json.loads(line) for line in capfd.readouterr().out.splitlines()]
    # The preview names every remote call it would rewrite, by workflow and job, and writes nothing.
    rewrites = {(record["path"], rewrite["job"]) for record in preview for rewrite in record.get("rewrites", [])}
    assert len(rewrites) == 11
    assert (".github/workflows/pr-merge.yml", "gate") in rewrites
    assert (".github/workflows/preview-release.yml", "select") in rewrites
    assert run_git(repo, "status", "--porcelain") == ""
    assert install.upgrade_main(["0.33.0", "--target", str(repo), "--apply"]) == 0
    capfd.readouterr()
    assert remote_calls(repo) == []
    for name, text in texts.items():
        upgraded = (repo / ".github/workflows" / name).read_text()
        assert all(match["repo"] is None for match in splice_calls(upgraded)), name
        # Only the `uses:` lines of SPLICE's calls changed; every other line, the project's jobs included, is kept.
        before = text.splitlines()
        after = upgraded.splitlines()
        assert len(before) == len(after), name
        changed = [(old, new) for old, new in zip(before, after, strict=True) if old != new]
        assert all(
            re.fullmatch(r"\s+uses: agdelarue/splice/\.github/workflows/(splice-[\w-]+\.yml)@v0\.32\.0", old)
            and new == old.split("uses:")[0] + "uses: ./.github/workflows/" + old.rsplit("/", 1)[1].split("@")[0]
            for old, new in changed
        ), (name, changed)
    assert "TOKEN: ${{ secrets.E2E_TOKEN }}" in (repo / ".github/workflows/pr-merge.yml").read_text()
    assert owned_files(repo) == kit_files(source / "kit")
    config = json.loads((repo / ".splice/config.json").read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == ("0.33.0", sha)
    assert install.upgrade_main(["0.33.0", "--target", str(repo)]) == 0
    assert '"rewrites"' not in capfd.readouterr().out


@pytest.mark.spec("PIN-EQUAL-3", "INSTALL-UPGRADE-10", "INSTALL-UPGRADE-11", "INSTALL-FILES-8")
def test_a_repository_on_0_33_0_upgrades_to_installed_workflows_and_0_33_0_proves_it(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    from test_upgrade_release import released, run_release

    bridge, bridge_sha = released(tmp_path, "0.33.0")
    keys = ["--status-prefix", "splice/delivery", "--issue-binding-key", "splice-issue"]
    ran = run_release(
        bridge / "kit", repo, "install", "--target", str(repo), "--commit", bridge_sha, "--apply", *keys, env={}
    )
    assert ran.returncode == 0, ran.stdout + ran.stderr
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Install SPLICE 0.33.0")
    run_git(repo, "push", "-q", "origin", "main")
    ran = run_release(repo, repo, "setup", "--apply", env={"SPLICE_SOURCE": str(bridge)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Finalize SPLICE setup")
    run_git(repo, "push", "-q", "origin", "main")
    assert remote_calls(repo)  # 0.33.0's workflows call SPLICE's repository at its tag
    target, sha = release_source(tmp_path, "0.34.0")
    worktree = tmp_path / "upgrade-worktree"
    run_git(repo, "worktree", "add", "-q", "-b", "upgrade", str(worktree))
    # The default branch's SPLICE, 0.33.0, runs the upgrade to this change.
    ran = run_release(worktree, worktree, "upgrade", "0.34.0", "--apply", env={"SPLICE_SOURCE": str(target)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert owned_files(worktree) == kit_files(target / "kit") and remote_calls(worktree) == []
    assert (worktree / ".github/workflows/splice-scope.yml").is_file()
    # 0.33.0's own lead proof check judges the upgrade with this release's install --check, which passes.
    check = (
        f"import sys; sys.path.insert(0, {str(repo / '.github/skills/splice-cli/scripts')!r}); "
        f"from delivery import kit; from pathlib import Path; print(kit.local_problems(Path({str(worktree)!r})))"
    )
    env = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    proved = subprocess.run(
        [sys.executable, "-c", check],
        env={**env, "SPLICE_SOURCE": str(target), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proved.stdout.strip() == "[]", proved.stdout + proved.stderr
    # A tweak after the upgrade is named by this release's check, run by 0.33.0.
    lead = worktree / ".github/workflows/splice-gate.yml"
    lead.write_text(lead.read_text() + "# a tweak\n")
    proved = subprocess.run(
        [sys.executable, "-c", check],
        env={**env, "SPLICE_SOURCE": str(target), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert "differs .github/workflows/splice-gate.yml" in proved.stdout, proved.stdout + proved.stderr
    assert sha in str(list((repo / ".git/splice/releases").iterdir()))

"""SPLICE installed in each repository: the installer, the queue lease on GitHub, the own-branch queue rule, the
default branch's SPLICE being unavailable, the setup instructions and SPLICE installed in itself."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from test_install import RECORD_KEYS, release_source

from conftest import KIT, ROOT, VERSION, run_git
from delivery import common, release
from delivery import github as delivery_github
from delivery.kit import kit_files, owned_files
from delivery_fakes import SETTINGS

INIT = ROOT / "installer/skills/splice-init/scripts/splice_init.py"


def installer(steps: list[tuple[bool, int | None]] | None = None) -> ModuleType:
    """The installer script as a module; its GitHub setup steps (labels and the Project) are recorded in `steps`,
    the Project recorded in the configuration as the release's `github-setup project --apply` does."""
    spec = importlib.util.spec_from_file_location("splice_init", INIT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def github_steps(
        _entry: Path,
        root: Path,
        *,
        apply: bool,
        project_number: int | None,
        configuration: dict[str, object] | None = None,
    ) -> int:
        (steps if steps is not None else []).append((apply, project_number))
        if apply:
            config = root / ".splice/config.json"
            config.write_text(config.read_text().replace('"project": null', '"project": {"id": "PVT_1", "number": 4}'))
        return 0

    module.github_steps = github_steps
    return module


@pytest.mark.spec("INSTALL-INIT-3")
def test_init_leaves_a_repository_with_splice_alone(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (repo / ".splice").mkdir()
    before = run_git(repo, "status", "--porcelain")
    assert installer().main(["--target", str(repo), "--apply"]) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["installed"] is True and "SPLICE Factory Assistant" in said["detail"]
    assert run_git(repo, "status", "--porcelain") == before and run_git(repo, "branch", "--show-current") == "main"


@pytest.mark.spec("INSTALL-INIT-1")
def test_init_previews_the_latest_releases_install_writing_nothing(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    before, steps = run_git(repo, "status", "--porcelain"), []
    assert installer(steps).main(["--target", str(repo), *RECORD_KEYS]) == 0
    assert steps == [(False, None)]  # the labels and Project steps are previewed too
    lines = [json.loads(line) for line in capfd.readouterr().out.splitlines()]
    assert lines[-1]["summary"].startswith("preview") and lines[-1]["spliceCommit"] == sha
    assert {line["path"] for line in lines if line.get("kind") == "splice"} == set(kit_files(KIT))
    assert run_git(repo, "status", "--porcelain") == before


@pytest.mark.spec("INSTALL-INIT-2")
@pytest.mark.parametrize("project_number", [None, 4])
def test_init_writes_only_splice_and_its_pin_on_the_setup_branch_and_opens_the_setup_pr(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    project_number: int | None,
) -> None:
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    steps: list[tuple[bool, int | None]] = []
    module = installer(steps)
    real, opened = module.run, []

    def run(*args: str, cwd: Path | None = None, check: bool = True) -> str:
        if args[0] == "gh":
            opened.append(args)
            return "https://github.com/octo/app/pull/1"
        return str(real(*args, cwd=cwd, check=check))

    monkeypatch.setattr(module, "run", run)
    assert (
        module.main(
            [
                "--target",
                str(repo),
                "--version",
                VERSION,
                "--apply",
                *(["--project-number", str(project_number)] if project_number is not None else []),
                *RECORD_KEYS,
            ]
        )
        == 0
    )
    assert steps == ([(False, 4), (True, 4)] if project_number is not None else [(True, None)])
    assert json.loads(capfd.readouterr().out.splitlines()[-1]) == {
        "pr": "https://github.com/octo/app/pull/1",
        "spliceVersion": VERSION,
        "spliceCommit": sha,
    }
    assert run_git(repo, "branch", "--show-current") == "splice/setup"
    changed = run_git(repo, "diff", "--name-only", "main", "HEAD").splitlines()
    assert set(changed) == {*kit_files(KIT), ".splice/config.json"} and owned_files(repo) == kit_files(KIT)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert (config["spliceVersion"], config["spliceCommit"]) == (VERSION, sha)
    assert config["project"] == {"id": "PVT_1", "number": 4} and config["defaultBranch"] == "main"
    assert run_git(repo, "ls-remote", "origin", "refs/heads/splice/setup").startswith(
        run_git(repo, "rev-parse", "HEAD")
    )
    (create,) = opened
    assert create[:3] == ("gh", "pr", "create") and f"Install SPLICE {VERSION}" in create


@pytest.mark.spec("INSTALL-PROJECT-3", "CLI-SETUP-7")
def test_init_refuses_an_invalid_numbered_project_before_files_branch_labels_or_push(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    module = installer()
    checked = []

    def refuse_project(_entry: Path, root: Path, **options: Any) -> int:
        assert not options["apply"] and options["project_number"] == 4
        assert options["configuration"]["schemaVersion"] == 1
        assert not (root / ".splice").exists()
        assert run_git(root, "branch", "--show-current") == "main"
        checked.append(True)
        print(json.dumps({"error": "omit the Project number to create a new SPLICE Project"}))
        return 2

    monkeypatch.setattr(module, "github_steps", refuse_project)
    before = run_git(repo, "show-ref")
    assert module.main(["--target", str(repo), "--apply", "--project-number", "4", *RECORD_KEYS]) == 2
    assert checked == [True] and "omit the Project number" in capfd.readouterr().out
    assert not (repo / ".splice").exists() and run_git(repo, "status", "--porcelain") == ""
    assert run_git(repo, "show-ref") == before


@pytest.mark.spec("INSTALL-INIT-4")
def test_init_refuses_a_tag_not_holding_its_release(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path, "1.2.3")
    run_git(source, "tag", "v1.2.4")
    monkeypatch.setenv(release.SOURCE, str(source))
    assert installer().main(["--target", str(repo), "--version", "1.2.4"]) == 2
    assert "does not hold release 1.2.4" in json.loads(capfd.readouterr().out)["error"]
    assert run_git(repo, "status", "--porcelain") == ""


class Api:
    """GhClient's REST and GraphQL calls answered from a lease ref the test controls."""

    def __init__(self, current: str | None, after: str | None = None) -> None:
        self.current, self.after, self.calls = current, after, []  # type: ignore[var-annotated]

    def api(self, path: str, data: Any = None, *, method: str | None = None, missing_ok: bool = False) -> Any:
        self.calls.append((path, data))
        if path.endswith("/git/ref/splice/queue-lease"):
            return {"object": {"sha": self.current}} if self.current else None
        if path.endswith("/git/commits") and data is not None:
            return {"sha": "new" + "0" * 37}
        if "/git/commits/" in path:
            return {"message": json.dumps({"holder": "h", "expires": 5.0}), "tree": {"sha": "tree"}}
        if "/git/ref/heads/" in path:
            return {"object": {"sha": "main"}}
        return {"node_id": "R_1"}

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.calls.append(("graphql", variables))
        self.current = self.after
        return {}


@pytest.mark.spec("QUEUE-LEASE-2")
def test_the_lease_moves_only_from_the_commit_read_through_update_refs_and_reads_the_ref_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = delivery_github.GhClient(SETTINGS)
    old, new = "old" + "0" * 37, "new" + "0" * 37
    api = Api(old, new)
    monkeypatch.setattr(client, "api", api.api)
    monkeypatch.setattr(client, "graphql", api.graphql)
    assert client.swap_lease(old, "me@host", 99.0) == new
    commit = next(data for path, data in api.calls if path.endswith("/git/commits") and data)
    assert commit["parents"] == [old] and json.loads(commit["message"]) == {"holder": "me@host", "expires": 99.0}
    (update,) = [data for path, data in api.calls if path == "graphql"]
    assert update["updates"] == [{"name": "refs/splice/queue-lease", "beforeOid": old, "afterOid": new}]
    lost = Api(old, "theirs" + "0" * 34)  # another holder moved the ref first: the readback says so
    monkeypatch.setattr(client, "api", lost.api)
    monkeypatch.setattr(client, "graphql", lost.graphql)
    assert client.swap_lease(old, "me@host", 99.0) is None
    released = Api(new, None)
    monkeypatch.setattr(client, "api", released.api)
    monkeypatch.setattr(client, "graphql", released.graphql)
    client.swap_lease(new, None)
    (delete,) = [data for path, data in released.calls if path == "graphql"]
    assert delete["updates"] == [{"name": "refs/splice/queue-lease", "beforeOid": new, "afterOid": "0" * 40}]


@pytest.mark.spec("QUEUE-OWN-1")
def test_queue_takes_only_the_leads_own_branch_pr_in_this_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    client = delivery_github.GhClient(SETTINGS)
    asked: list[str] = []
    monkeypatch.setattr(client, "_pages", lambda path, key=None: asked.append(path) or [])
    assert client.branch_pulls("agents/issue-7") == []
    owner = SETTINGS.repository.split("/")[0]
    assert asked == [f"repos/{SETTINGS.repository}/pulls?state=all&head={owner}:agents/issue-7"]


@pytest.mark.spec("CLI-ENTRY-2")
def test_a_default_branch_splice_that_cannot_be_extracted_stops_the_command(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (repo / ".splice").mkdir()
    (repo / ".splice/config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": VERSION}))
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "pin without SPLICE's files")
    run_git(repo, "push", "-q", "origin", "main")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(common, "splice_version", lambda: "99.0.0")
    import splice as entry

    assert entry.main(["lead", "--issue", "7", "status"]) == 3
    said = json.loads(capsys.readouterr().out)
    assert said["command"] == "lead" and "origin/main holds no SPLICE" in said["error"]


def text(path: str) -> str:
    return " ".join((ROOT / path).read_text().split())


@pytest.mark.spec("INSTALL-SETUP-2")
def test_the_first_assistant_chat_files_the_finalize_setup_contract_from_its_template() -> None:
    agent = text("kit/.github/agents/splice-factory-assistant.agent.md")
    assert "if its `finalize-setup` line lists checks and no open contract finalizes setup, file the Finalize" in agent
    template = text("kit/.github/skills/splice-setup/references/finalize-setup.md")
    assert (
        "the Assistant files this contract (adapting only the bracketed parts), validates it and, on the human's go"
        in (template)
    )
    for section in ("## Goal", "## Kind afk-deliver", "## Boundaries", "## Acceptance criteria", "## Tier and Budget"):
        assert section in template


@pytest.mark.spec("INSTALL-REMOVE-2")
def test_the_setup_skill_documents_the_uninstall_order() -> None:
    skill = text("kit/.github/skills/splice-setup/SKILL.md")
    steps = skill.split("## Uninstall", 1)[1]
    order = [
        steps.index(part)
        for part in ("required `gate / CI gate` check: remove it", "Remove the SPLICE jobs", "Remove SPLICE's files")
    ]
    assert order == sorted(order) and "Labels and the delivery Project may stay" in steps
    assert steps.index("restoring `post-checkout.pre-splice`") > order[-1]


@pytest.mark.spec("PIN-SELF-2")
def test_splice_runs_its_factory_from_root_github_and_never_the_kit_under_development() -> None:
    config = json.loads((ROOT / ".splice/config.json").read_text())
    installed = ROOT / ".github/skills/splice-cli/version.json"
    # SPLICE is installed in itself: the factory runs the pinned release from the root .github, while kit/ (the
    # product under development) holds the next version.
    assert json.loads(installed.read_text())["version"] == common.release_version(config["spliceVersion"])
    assert len(config["spliceCommit"]) == 40
    factory = {path.relative_to(ROOT / ".github").as_posix() for path in (ROOT / ".github/skills").iterdir()}
    assert factory == {path.relative_to(KIT / ".github").as_posix() for path in (KIT / ".github/skills").iterdir()}
    assert (ROOT / ".github/agents/splice-factory-assistant.agent.md").is_file()
    assert not (ROOT / "kit/.vscode").exists() and not (ROOT / ".github/skills/kit").exists()
    settings = ROOT / ".vscode/settings.json"
    assert not settings.is_file() or "kit/.github" not in settings.read_text()
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert not [path for path in tracked.splitlines() if path.startswith(".claude/") or path.startswith(".agents/")]
    assert (KIT / ".github/skills/splice-cli/version.json").is_file() and (
        KIT / ".github/skills/splice-cli/templates"
    ).is_dir()


@pytest.mark.spec("INSTALL-INIT-6")
def test_init_refuses_versions_before_the_in_repository_layout(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path, "0.27.0")
    monkeypatch.setenv(release.SOURCE, str(source))
    assert installer().main(["--target", str(repo), "--version", "0.27.0", "--apply"]) == 2
    error = json.loads(capfd.readouterr().out)["error"]
    assert error == "SPLICE versions before 0.28.0 can't be installed with /splice-init, not 0.27.0"
    assert run_git(repo, "branch", "--show-current") == "main"


@pytest.mark.spec("INSTALL-INIT-7")
def test_a_failed_apply_returns_to_the_original_branch_with_nothing_written(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    module = installer()
    module.github_steps = lambda *_args, **_kwargs: 1  # the Project step fails (say, no `project` scope)
    assert module.main(["--target", str(repo), "--apply", *RECORD_KEYS]) == 1
    assert run_git(repo, "branch", "--show-current") == "main" and run_git(repo, "status", "--porcelain") == ""
    assert "splice/setup" not in run_git(repo, "branch", "--list")


@pytest.mark.spec("INSTALL-INIT-8")
def test_init_reads_the_default_branch_from_the_remote_never_guessing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = installer()
    run_git(repo, "switch", "-q", "-c", "feature")
    assert module.default_branch(repo) == "main"  # no origin/HEAD here: the remote's HEAD names it
    monkeypatch.setattr(module, "run", lambda *_args, **_kwargs: "")
    with pytest.raises(module.InitError, match="rerun with --default-branch NAME"):
        module.default_branch(repo)

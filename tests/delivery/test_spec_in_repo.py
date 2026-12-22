"""SPLICE installed in each repository: the installer, the queue lease on GitHub, the own-branch queue rule, the
default branch's SPLICE being unavailable, the setup instructions and SPLICE installed in itself."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from conftest import KIT, ROOT, VERSION, run_git
from delivery import common
from delivery import github as delivery_github
from delivery_fakes import SETTINGS

INIT = ROOT / "installer/skills/splice-init/scripts/splice_init.py"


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


@pytest.mark.spec("ASSIST-DOCTOR-2")
def test_the_first_assistant_chat_files_ordinary_repairs_only_when_needed() -> None:
    agent = text("kit/.github/agents/splice-factory-assistant.agent.md")
    assert "if all checks pass, say nothing about it" in agent
    assert "File it as an ordinary repair contract" in agent
    assert "never file a Finalize SPLICE setup contract after installation" in agent
    assert not (ROOT / "kit/.github/skills/splice-setup/references/finalize-setup.md").exists()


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
    # Check the installed surface independently: the next release can add project skills.
    factory = ROOT / ".github/skills"
    required = {
        "cli",
        "delivery-lead",
        "delivery-workflow",
        "factory-assistant",
        "github-issues",
        "setup",
        "spec-authoring",
    }
    assert {f"splice-{name}" for name in required} <= {p.parent.name for p in factory.glob("splice-*/SKILL.md")}
    for skill in factory.glob("splice-*"):
        assert not skill.is_symlink() and (skill / "SKILL.md").resolve().is_relative_to(factory)
        assert (skill / "SKILL.md").is_file()
    assert (ROOT / ".github/agents/splice-factory-assistant.agent.md").is_file()
    assert not (ROOT / "kit/.vscode").exists() and not (ROOT / ".github/skills/kit").exists()
    settings = ROOT / ".vscode/settings.json"
    assert not settings.is_file() or "kit/.github" not in settings.read_text()
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert not [path for path in tracked.splitlines() if path.startswith(".claude/") or path.startswith(".agents/")]
    assert (KIT / ".github/skills/splice-cli/version.json").is_file() and (
        KIT / ".github/skills/splice-cli/templates"
    ).is_dir()

"""Exercise the installed old and new engines against the same disposable upgrade."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import pickle
import shutil
import subprocess
import sys
import tarfile
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

import pytest


@pytest.mark.spec("PIN-RUN-1", "INSTALL-UPGRADE-2", "INSTALL-LANES-1", "INSTALL-LANES-5", "INSTALL-LANES-7")
@pytest.mark.parametrize("self_hosted", [False, True], ids=["project", "splice-source"])
def test_old_lane_upgrade_proves_queues_merges_then_migrates_only_at_close(
    repo: Path, tmp_path: Path, self_hosted: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from conftest import KIT, ROOT, VERSION, run_git
    from delivery import common, lane_migration, release

    monkeypatch.syspath_prepend(str(ROOT / "tests/delivery"))
    from test_install import release_source
    from test_upgrade_release import released

    from delivery_fakes import sample_config

    # Freeze the real pre-lane-rename engine independently of the installed factory.
    old_cli = tmp_path / "splice-0.29.0"
    archive = tmp_path / "splice-0.29.0.tar"
    run_git(
        ROOT,
        "archive",
        "--format=tar",
        f"--output={archive}",
        "e3d63c66c27c51120589aed838b6bc1cefbf4059:kit/.github/skills/splice-cli",
    )
    with tarfile.open(archive) as source:
        source.extractall(old_cli, filter="data")
    old_version = json.loads((old_cli / "version.json").read_text())["version"]
    assert old_version == "0.29.0"
    shutil.copytree(old_cli, repo / ".github/skills/splice-cli")
    run_git(repo, "branch", "-m", "trunk")
    config = sample_config(spliceVersion=old_version, spliceCommit="c" * 40)
    config["project"]["statusField"]["options"] = {
        lane: str(index) for index, lane in enumerate(lane_migration.UPGRADE_LANES)
    }
    (repo / ".splice").mkdir()
    (repo / common.CONFIG_PATH).write_text(json.dumps(config) + "\n")
    if self_hosted:
        shutil.copytree(KIT, repo / "kit")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Old-lane factory")
    run_git(repo, "push", "-q", "origin", "trunk")
    worktree = tmp_path / "upgrade"
    run_git(repo, "worktree", "add", "-qb", "upgrade", str(worktree))
    source, _sha = release_source(tmp_path)
    environment = {key: value for key, value in os.environ.items() if not key.startswith(("SPLICE_", "GITHUB_"))}
    environment[release.SOURCE] = str(source)
    binary = tmp_path / "bin"
    binary.mkdir()
    gh = binary / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "assert sys.argv[1:] == ['api', 'graphql', '--input', '-'], sys.argv\n"
        "assert 'field(name:\"Tier\")' in json.load(sys.stdin)['query']\n"
        "print(json.dumps({'data': {'node': {'field': None}}}))\n"
    )
    gh.chmod(0o755)
    environment["PATH"] = str(binary) + os.pathsep + environment["PATH"]

    def upgrade(version: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(worktree / release.ENTRY_PATH), "upgrade", version, "--apply"],
            cwd=worktree,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    # Preserve the complete historical lane migration; that engine cannot check new work through cutover.
    refused = upgrade(VERSION)
    assert refused.returncode != 0 and "compatible outgoing queue" in refused.stdout
    assert run_git(worktree, "status", "--porcelain") == ""
    compatible, _ = released(tmp_path, "0.39.0")
    environment[release.SOURCE] = str(compatible)
    upgraded = upgrade("0.39.0")
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    options = json.loads((worktree / common.CONFIG_PATH).read_text())["project"]["statusField"]["options"]
    assert all(options[old] == options[new] for old, new in lane_migration.UPGRADE_LANES.items())
    run_git(worktree, "add", "-A")
    run_git(worktree, "commit", "-qm", "Upgrade")
    state = tmp_path / "synthetic-host.pickle"

    def exercise(stage: str) -> None:
        ran = subprocess.run(
            [sys.executable, str(Path(__file__)), stage, str(worktree), str(state), old_version],
            cwd=worktree,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        assert ran.returncode == 0, ran.stdout + ran.stderr

    exercise("before-merge")
    run_git(repo, "merge", "--ff-only", "upgrade")
    run_git(repo, "push", "-q", "origin", "trunk")
    exercise("close")
    assert run_git(worktree, "status", "--porcelain") == ""


def exercise_engine(stage: str, worktree: Path, state: Path, old_version: str) -> None:
    import delivery_fakes as fakes
    from delivery import common, lead_cli, lifecycle, queue_step, release
    from delivery.github import Issue, Settings, UnavailableError, _lane

    if stage == "before-merge":
        entry = release.dispatch("lead", ["--issue", "1", "status"])
        if entry is not None:
            environment = {**os.environ, common.DISPATCHED: "1", "PYTHONDONTWRITEBYTECODE": "1"}
            os.execve(
                sys.executable,
                [sys.executable, __file__, "old-engine", str(worktree), str(state), old_version, str(entry.parent)],
                environment,
            )
        stage = "old-engine"

    config = json.loads((worktree / common.CONFIG_PATH).read_text())
    settings = Settings.from_config(common.merged_config(config), fakes.REPOSITORY)
    if stage == "old-engine":
        # Exercise the actual reader before the lifecycle: the wrong engine refuses the unmigrated board here.
        node = {"fieldValues": {"nodes": [{"field": {"id": "PVTSSF_status"}, "optionId": "2", "name": "Running"}]}}
        assert _lane(node, "PVTSSF_status", settings.lane_field()[2]) == "Running"
        assert common.splice_version() == old_version
        objects = fakes.Objects()
        main = objects.commit((), {"README.md": "sample\n"})
        gh = fakes.FakeGitHub(objects, main, settings)
        gh.number = 0
        # The old release's Issue predates the optional milestone; retain its actual constructor.
        fakes.Issue = lambda *args: Issue(*args[: len(fields(Issue))])
        body = (
            "## Goal\nSynthetic upgrade.\n\n## Kind\nafk-deliver\n\n## Boundaries\n"
            "**Decided:**\n- Upgrade.\n\n**In scope:**\n- Synthetic files.\n\n**Out of scope:**\n- Live data.\n\n"
            "## Acceptance criteria\n| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
            "| AC1 | No specified behavior changes | hard: tests | result |\n\n"
            "## References\nNone.\n\n## Tier and Budget\nmedium, 500\n"
        )
        issue = gh.add_issue("Upgrade", body, lane="Not ready", labels={settings.upgrade_label})
        primary = fakes.primary_checkout(objects)
        primary.top = str(worktree.parent / "work")
        primary.common = primary.gitdir = str(Path(primary.top) / ".git")
        primary.current_branch = settings.default_branch
        primary.trees = [fakes.Worktree(primary.top, settings.default_branch)]
        gh.branches[settings.default_branch] = main
        assistant = lifecycle.Context(gh, primary, issue, "assistant", now=gh.tick, splice_core=lambda: [])
        assistant.new_token = lambda: "-handoff-regression-token"
        revision = lifecycle.revision(body)
        assert lifecycle.validate(assistant, None)["ok"]
        assert lifecycle.approve(assistant, revision, "synthetic human go", "human", None)["ok"]
        reserved = lifecycle.dispatch(assistant, "agent-host-session://assistant", None)
        assert reserved["ok"], reserved
        lead = fakes.lead_checkout(objects, issue, main)
        lead.top, lead.common = str(worktree), primary.common
        lead.gitdir = str(Path(primary.common) / "worktrees/upgrade")
        lead.trees[1] = fakes.Worktree(lead.top, lead.current_branch)
        lead.trees[0] = primary.trees[0]
        primary.trees = lead.trees
        assert lifecycle.dispatch(assistant, None, "agent-host-session://lead")["ok"]
        lead.on_push = gh.push
        ctx = lifecycle.Context(gh, lead, issue, "lead", now=gh.tick, splice_core=lambda: [])
    else:
        assert release.dispatch("lead", ["--issue", "1", "close"]) is None
        with state.open("rb") as handle:
            gh, lead = pickle.load(handle)
        gh.settings = settings
        ctx = lifecycle.Context(gh, lead, 1, "lead", now=gh.tick, splice_core=lambda: [])
        install_migration_host(gh)

    def step(_ctx: Any) -> dict[str, Any]:
        gh.finish_active()
        with gh.stepping():
            return queue_step.QueueStep(gh, lead, now=gh.tick).step()

    def command(name: str, *args: str) -> dict[str, Any]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = lead_cli.main(["--issue", "1", name, *args])
        result = json.loads(output.getvalue())
        assert code == 0, result
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(lifecycle, "cli_context", lambda *_args: ctx)
        patch.setattr(queue_step, "local_step", step)
        if stage == "old-engine":
            assert command("start", f"--token={reserved['token']}")["state"] == "Running"
            assert command("status")["state"] == "Running"
            lead.edit(upgrade="synthetic\n")
            gh.push(lead.current_branch, lead.head)
            results = state.with_suffix(".json")
            results.write_text(
                json.dumps(
                    {
                        "criteria": [
                            {
                                "id": "AC1",
                                "subject": "No specified behavior changes",
                                "verdict": "pass",
                                "evidence": ["synthetic passing tests"],
                            }
                        ]
                    }
                )
                + "\n"
            )
            assert command("proof", "--results", str(results))["ok"]
            assert command("queue")["state"] == "Merging"
            assert command("status")["state"] == "Merging"
            step(ctx)
            merged = step(ctx)
            status = command("status")
            assert status["state"] == "Completed", (merged, status)
            assert all(record["to"] in common.LANES for record in gh.records(1))
            with state.open("wb") as handle:
                pickle.dump((gh, lead), handle)
        else:
            learnings, report = state.with_suffix(".learnings.json"), state.with_suffix(".report.json")
            learnings.write_text('{"entries": []}\n')
            report.write_text('{"summary": "Synthetic upgrade delivered."}\n')
            args = ["--learnings", str(learnings), "--report", str(report)]
            before = copy.deepcopy((gh.issues, gh.comments_by_issue))
            preview = command("close", *args)
            assert preview["applied"] is False
            assert before == (gh.issues, gh.comments_by_issue)
            closed = command("close", *args, "--confirm", preview["migration"]["confirmation"])
            assert closed["ok"] and closed["state"] == "Done"
            assert all(record["from"] in common.LANES and record["to"] in common.LANES for record in gh.records(1))
            assert command("status")["state"] == "Done"
            assert command("close", *args)["ok"]
            node = {"fieldValues": {"nodes": [{"field": {"id": "PVTSSF_status"}, "optionId": "5", "name": "Done"}]}}
            assert _lane(node, "PVTSSF_status", settings.lane_field()[2]) == "Done"
            node["fieldValues"]["nodes"][0]["name"] = "Completed"
            with pytest.raises(UnavailableError, match="Invalid Status"):
                _lane(node, "PVTSSF_status", settings.lane_field()[2])


def install_migration_host(gh: Any) -> None:
    from test_lane_migration import Board

    from delivery import github_setup, lane_migration

    board = Board(list(lane_migration.UPGRADE_LANES))
    board.project["id"], board.project["field"]["id"], _options = gh.settings.lane_field()
    for card in board.cards:
        card["content"] = None
    for comment in gh.comments(1):
        board.comment(comment.body).update(id=comment.id, html_url=comment.url)

    def graphql(query: str, **variables: Any) -> dict[str, Any]:
        if 'field(name:"Status")' in query:
            return {"node": copy.deepcopy(board.project)}
        result = board.graphql(query, **variables)
        if "updateProjectV2Field" in query:
            gh.issues[1].lane = "Done"
        return result

    def api(*args: str, **kwargs: Any) -> Any:
        if args[1].endswith("/issues/1"):
            return {"labels": [{"name": gh.settings.upgrade_label}]}
        result = board.gh(*args, **kwargs)
        if "--method" in args:
            gh.comments_by_issue[1] = [
                replace(comment, body=next(saved["body"] for saved in board.comments if saved["id"] == comment.id))
                for comment in gh.comments(1)
            ]
        return result

    github_setup.graphql = graphql
    github_setup.gh = api
    lane_migration.repository_records = lambda *_args: copy.deepcopy(board.comments)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    stage, checkout, host, version, *engine = sys.argv[1:]
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "tests/delivery"))
    sys.path.insert(0, engine[0] if engine else str(Path(checkout) / ".github/skills/splice-cli/scripts"))
    exercise_engine(stage, Path(checkout), Path(host), version)

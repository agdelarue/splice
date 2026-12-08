"""Workflow identity in the engine: PR CI runs are listed repository-wide and kept only under a file of the configured
PR workflow (its path or an alias during a rename), so the queue finds a PR's CI before and after a rename and never
adopts another workflow's run."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from delivery.github import GhClient, Settings
from delivery_fakes import REPOSITORY, sample_config
from delivery_world import Lead, World, make_world

if TYPE_CHECKING:
    from pathlib import Path

OLD, NEW = ".github/workflows/retired-pr.yml", ".github/workflows/renamed-pr.yml"
UNRELATED = ".github/workflows/dependency-dashboard.yml"
# Before the renaming PR merges (the new file announced as an alias), and after it (the old file kept as an alias).
STAGES = {"announced": (OLD, [NEW]), "renamed": (NEW, [OLD])}


def settings(stage: str) -> Settings:
    path, aliases = STAGES[stage]
    config = sample_config()
    config["ci"] = dict(config["ci"], workflow=path, workflowAliases=aliases)
    return Settings.from_config(config, REPOSITORY)


def listed(*paths: str) -> list[dict[str, Any]]:
    return [
        {"id": index, "html_url": "u", "head_sha": "a" * 40, "status": "queued", "event": "pull_request", "path": path}
        for index, path in enumerate(paths, 1)
    ]


@pytest.mark.parametrize("stage", sorted(STAGES))
@pytest.mark.spec("CONFIG-CI-1")
def test_pr_ci_runs_are_listed_repository_wide_under_every_recognized_file(
    monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    from delivery.common import DEFAULTS

    assert DEFAULTS["ci"]["areaRules"][0] == {"area": "full", "paths": [".github/", ".splice/"]}
    requests: list[str] = []
    items = listed(OLD, NEW, UNRELATED, ".github/workflows/preview-release.yml", "dynamic/dependabot/update-graph")

    def pages(path: str, key: str | None = None) -> list[dict[str, Any]]:
        requests.append(path)
        return items

    client = GhClient(settings(stage))
    monkeypatch.setattr(client, "_pages", pages)
    assert [run.path for run in client.runs("a" * 40)] == [OLD, NEW]
    assert {run.path for run in client.active_runs()} == {OLD, NEW}
    # Never a per-file endpoint: a file not yet registered on the default branch would 404.
    assert requests[0] == f"repos/{REPOSITORY}/actions/runs?head_sha={'a' * 40}&event=pull_request"
    assert all(request.startswith(f"repos/{REPOSITORY}/actions/runs?") for request in requests)


def renamed_world(tmp_path: Path, stage: str, path: str) -> World:
    world = make_world(tmp_path)
    world.gh.settings = settings(stage)
    world.gh.ci_path = path
    return world


def queued(world: World) -> Lead:
    lead = world.lead()
    assert lead.deliver(**{f"src__f{lead.issue}_py": "1\n"})["ok"]
    return lead


@pytest.mark.parametrize("stage", sorted(STAGES))
@pytest.mark.parametrize("path", [OLD, NEW])
@pytest.mark.spec("CONFIG-CI-1")
def test_queue_merges_a_pr_whose_ci_ran_under_any_recognized_file(tmp_path: Path, stage: str, path: str) -> None:
    world = renamed_world(tmp_path, stage, path)
    lead = queued(world)
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    assert world.gh.issues[lead.issue].lane == "Completed"


@pytest.mark.parametrize("stage", sorted(STAGES))
def test_queue_never_adopts_another_workflows_run_as_pr_ci(tmp_path: Path, stage: str) -> None:
    world = renamed_world(tmp_path, stage, UNRELATED)
    lead, waiting = queued(world), queued(world)
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    # The unrelated run is not the holder's PR CI: the slot stays held, nothing merges and the next PR waits.
    assert world.gh.issues[lead.issue].lane == "Merging" and world.gh.issues[waiting.issue].lane == "Merging"
    assert world.gh.pulls[waiting.pr].draft

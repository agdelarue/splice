"""`lead proof` and `lead queue` refuse a worktree whose SPLICE is not the release its pin names."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from delivery import release
from delivery.queue_step import QueueStep
from delivery_fakes import PREMERGE_CONTEXT
from delivery_world import RESULTS, Lead, World

pytest_plugins = ["delivery_fixtures"]

EDITED = ["differs .github/skills/splice-delivery-lead/SKILL.md"]


@pytest.mark.spec("PIN-EQUAL-2")
def test_proof_refuses_an_edited_splice_file_and_records_nothing(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    world.splice_core = list(EDITED)
    refused = lead.run("proof", RESULTS)
    assert refused["refusal"]["code"] == "splice-core-edited"
    assert EDITED[0] in refused["refusal"]["reason"] and "fix_owner `splice`" in refused["refusal"]["reason"]
    assert "proof" not in [record["kind"] for record in world.gh.records(lead.issue)]
    world.splice_core = []
    assert lead.run("proof", RESULTS)["ok"]


@pytest.mark.spec("PIN-EQUAL-2")
def test_queue_refuses_an_edited_splice_file_before_entering_the_queue(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    assert lead.run("proof", RESULTS)["ok"]
    world.splice_core = list(EDITED)
    refused = lead.run("queue")
    assert refused["refusal"]["code"] == "splice-core-edited" and world.gh.pulls == {}
    world.splice_core = []
    assert lead.run("queue")["ok"]


def merged_or_released(world: World, lead: Lead) -> dict[str, Any]:
    """Run the holder's CI to green and the next queue step; the Lead's latest record."""
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    return world.gh.records(lead.issue)[-1]


@pytest.mark.spec("PIN-EQUAL-1", "INSTALL-LOCAL-3")
def test_premerge_refuses_a_head_keeping_the_pin_whose_splice_files_differ_from_main(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(release, "release_checkout", lambda *_args, **_kwargs: pytest.fail("premerge fetches nothing"))
    edited = world.lead()
    # A hand edit making the PR's CI skip the kit check, which passed CI and a defeated local check.
    assert edited.deliver(**{".github/workflows/splice-scope.yml": "jobs: {}\n", "src/a.py": "a\n"})["ok"]
    released = merged_or_released(world, edited)
    assert released["kind"] == "release" and released["refusal"]["code"] == "splice-core-edited"
    assert "missing .github/workflows/splice-scope.yml" not in released["refusal"]["reason"]
    assert "stale .github/workflows/splice-scope.yml" in released["refusal"]["reason"]
    head = world.gh.pulls[edited.pr].head_sha
    assert world.gh.status_by_sha[head][PREMERGE_CONTEXT].state == "failure"
    assert world.gh.pulls[edited.pr].state == "open" and world.gh.issues[edited.issue].lane == "Working"
    ordinary = world.lead()
    assert ordinary.deliver(**{"src/b.py": "b\n"})["ok"]
    merged_or_released(world, ordinary)
    assert world.gh.pulls[ordinary.pr].state == "merged"


UPGRADE = {
    ".splice/config.json": '{"schemaVersion": 1, "spliceVersion": "9.9.9", "spliceCommit": "' + "e" * 40 + '"}\n',
    ".github/skills/splice-cli/version.json": '{"name": "splice", "version": "9.9.9"}\n',
}


@pytest.mark.spec("PIN-EQUAL-4", "INSTALL-UPGRADE-12", "INSTALL-LOCAL-3")
def test_premerge_merges_only_the_upgrade_head_its_leads_proof_verified(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(release, "release_checkout", lambda *_args, **_kwargs: pytest.fail("premerge fetches nothing"))
    upgrade = world.lead()
    assert upgrade.deliver(**UPGRADE)["ok"]
    world.step()
    world.gh.finish(upgrade.pr)
    engine = QueueStep(world.gh, world.assistant_repo)
    run = next(run for run in world.gh.run_list if run.pr == upgrade.pr)
    # The verified upgrade head is accepted: its SPLICE files are not compared with main's, nothing is fetched.
    assert engine.premerge(engine.view(world.gh.pull(upgrade.pr)), run, world.gh.main_sha()) is None
    # A commit editing a SPLICE skill after the Lead's proof is not covered by it.
    edited = upgrade.commit(**{".github/skills/splice-delivery-lead/SKILL.md": "edited after proof\n"})
    world.gh.pulls[upgrade.pr].head_sha = edited
    title = f"#{upgrade.issue} · PR {upgrade.pr} · {edited}/{world.gh.main_sha()}"
    index = world.gh.run_list.index(run)
    world.gh.run_list[index] = replace(run, head_sha=edited, title=title)
    view = engine.view(world.gh.pull(upgrade.pr))
    assert engine.premerge(view, world.gh.run_list[index], world.gh.main_sha()) == "proof-stale"
    assert world.gh.pulls[upgrade.pr].state == "open"


@pytest.mark.spec("PIN-EQUAL-4", "INSTALL-LOCAL-3")
def test_premerge_refuses_bytecode_committed_into_splices_files_even_by_an_upgrade(world: World) -> None:
    upgrade = world.lead()
    pyc = ".github/skills/splice-cli/scripts/delivery/__pycache__/common.cpython-312.pyc"
    assert upgrade.deliver(**UPGRADE, **{pyc: "bytecode"})["ok"]
    released = merged_or_released(world, upgrade)
    # (The fake repository writes `__` as `/`: the `.pyc` suffix alone marks bytecode.)
    reason = released["refusal"]["reason"]
    assert released["refusal"]["code"] == "splice-core-edited" and "bytecode .github/skills/splice-cli/" in reason
    assert "common.cpython-312.pyc" in reason
    assert world.gh.pulls[upgrade.pr].state == "open"

"""`lead proof` and `lead queue` refuse a worktree whose SPLICE is not the release its pin names."""

from __future__ import annotations

from typing import Any

import pytest

from delivery import release
from delivery.queue_step import QueueStep
from delivery_fakes import DEFAULT_BRANCH, PREMERGE_CONTEXT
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
    ".splice__config.json": '{"schemaVersion": 1, "spliceVersion": "99.0.0", "spliceCommit": "' + "a" * 40 + '"}\n',
    ".github__workflows__splice-scope.yml": "name: SPLICE scope\n",
    ".github__skills__splice-next__SKILL.md": "---\nname: splice-next\n---\n",
}


def no_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    from delivery import release

    def refused(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("premerge fetched SPLICE")

    for name in ("release_checkout", "tag_commit", "install_check", "kept_release"):
        monkeypatch.setattr(release, name, refused)


@pytest.mark.spec("PIN-EQUAL-4", "INSTALL-UPGRADE-12", "INSTALL-UPGRADE-18")
def test_premerge_merges_a_proven_upgrade_owning_a_new_path_without_fetching(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    no_fetch(monkeypatch)
    lead = world.lead()
    assert lead.deliver(**UPGRADE)["ok"]
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    assert world.gh.issues[lead.issue].lane == "Done"


@pytest.mark.spec("PIN-EQUAL-4", "INSTALL-UPGRADE-12")
def test_premerge_refuses_an_upgrade_edited_after_its_proof(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    import dataclasses

    no_fetch(monkeypatch)
    lead = world.lead()
    assert lead.deliver(**UPGRADE)["ok"]
    world.step()
    edited = lead.commit(**{".github__skills__splice-delivery-lead__SKILL.md": "edited after proof\n"})
    main = world.gh.branches[DEFAULT_BRANCH]
    pull = dataclasses.replace(world.gh.pull(lead.pr), head_sha=edited)
    run = next(run for run in reversed(world.gh.run_list) if run.pr == lead.pr)
    run = dataclasses.replace(run, head_sha=edited, title=f"#{lead.issue} · PR {lead.pr} · {edited}/{main}")
    step = QueueStep(world.gh, world.assistant_repo, new_id=world.new_id, now=world.gh.tick)
    assert step.premerge(step.view(pull), run, main) == "proof-stale"
    proven = world.gh.pull(lead.pr)
    run = dataclasses.replace(
        run, head_sha=proven.head_sha, title=f"#{lead.issue} · PR {lead.pr} · {proven.head_sha}/{main}"
    )
    assert step.premerge(step.view(proven), run, main) is None

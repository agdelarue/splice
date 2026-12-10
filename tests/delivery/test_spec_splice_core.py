"""`lead proof` and `lead queue` refuse a worktree whose SPLICE is not the release its pin names."""

from __future__ import annotations

import pytest

from delivery_fakes import DEFAULT_BRANCH
from delivery_world import RESULTS, World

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

    from delivery.queue_step import QueueStep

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

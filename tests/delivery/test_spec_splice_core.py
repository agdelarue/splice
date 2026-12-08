"""`lead proof` and `lead queue` refuse a worktree whose SPLICE is not the release its pin names."""

from __future__ import annotations

import pytest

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

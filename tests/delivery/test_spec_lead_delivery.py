"""Delivery Lead requirements the lifecycle enforces: a `hitl-decide` decision record is accepted only by the named
human's own comment, never the Lead's or a sub-agent's, and proof recorded before a weakened test does not queue."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from delivery import lifecycle
from delivery_fakes import OWNER_LOGIN
from delivery_world import ANSWER, ASSISTANT_LINK, DECIDE, DECISION, RESULTS

if TYPE_CHECKING:
    from delivery_world import World

pytest_plugins = ["delivery_fixtures"]

LEAD_ACCOUNT = "lead-bot"


@pytest.mark.spec("LEAD-HITL-3", "LEAD-HITL-4")
def test_only_the_named_humans_own_comment_accepts_a_decision_record(world: World) -> None:
    lead = world.lead(DECIDE)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.run("pause", "Human review of AC-1", ASSISTANT_LINK, None, "AC-1")["ok"]
    with world.gh.acting(LEAD_ACCOUNT):
        record = world.gh.comment(lead.issue, "## Decision record\n\n1. Keep the fixture synthetic.\n").url
        own = world.gh.comment(lead.issue, "Accepted: the record matches what we agreed.").url
    assert lead.run("resume", revision, ANSWER)["ok"]

    def prove(*evidence: str) -> dict:
        return lead.run(
            "proof", {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": DECISION, "evidence": list(evidence)}]}
        )

    for evidence in ((record,), (record, own), (record, "agent-host-session://review/sub-agent")):
        refused = prove(*evidence)
        assert not refused["ok"] and f"@{OWNER_LOGIN}" in refused["refusal"]["reason"], evidence
    assert "proof" not in [record["kind"] for record in world.gh.records(lead.issue)]  # no refused acceptance counts
    assert lead.run("complete", revision, record)["refusal"]["code"] == "proof-missing"

    accepted = world.gh.comment(lead.issue, "I accept this decision record.").url
    assert prove(record, accepted)["ok"]
    completed = lead.run("complete", revision, record)
    assert completed["ok"], completed
    assert world.gh.issues[lead.issue].lane == lifecycle.COMPLETED


@pytest.mark.spec("LEAD-ORACLE-1")
def test_a_test_weakened_after_proof_makes_that_proof_stale(world: World) -> None:
    lead = world.lead()
    lead.commit(
        src__export_py="def export(rows):\n    return rows\n",
        tests__test_export_py="def test_export():\n    assert export([1, 2]) == [1, 2]\n",
    )
    lead.push()
    lead.prove(RESULTS)
    lead.commit(tests__test_export_py="def test_export():\n    assert True\n")
    lead.push()
    stale = lead.run("queue")
    assert stale["refusal"]["code"] == "proof-stale", stale
    assert world.gh.issues[lead.issue].lane == lifecycle.RUNNING

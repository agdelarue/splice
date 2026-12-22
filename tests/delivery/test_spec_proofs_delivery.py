"""Spec proofs strengthened for the migration review: sign-off across an amendment, usage across rework rounds and on
grouping parents, approved delivered requirements, the queue's tie-break and counting earlier sessions once."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from delivery import lifecycle
from delivery_world import (
    ANSWER,
    ASSISTANT_LINK,
    CRITERIA,
    SESSION,
    SUBJECT,
    World,
    contract_body,
)
from test_specs import PRODUCT, spec

pytest_plugins = ["delivery_fixtures"]

HUMAN_CRITERIA = CRITERIA + "\n| AC-3 | The sample is approved | human: @alice | sample review |"
# Every usage measurement the Project mirrors; `Budget extensions` stays empty without an extension.
USAGE_FIELDS = {
    "Tier",
    "Budget",
    "AI credits used",
    "Models used",
    "Model",
    "Model calls",
    "Input tokens",
    "Cached-input tokens",
    "Output tokens",
    "Agent-min",
    "Elapsed min",
    "Rework cycles",
    "Budget pauses",
    "Resource coverage",
}


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"], outcome
    return str(outcome["refusal"]["code"])


def usages(world: World, issue: int) -> list[dict[str, Any]]:
    return [record["usage"] for record in world.gh.records(issue) if record["kind"] == "usage"]


@pytest.mark.spec("GATE-HUMAN-5")
def test_a_review_pause_on_an_amended_revision_does_not_admit_the_sign_off(world: World) -> None:
    lead = world.lead(body=contract_body(criteria=HUMAN_CRITERIA))
    unit = {"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": ["https://example.test/log/unit"]}

    def prove(link: str) -> dict[str, Any]:
        human = {"id": "AC-3", "verdict": "pass", "subject": "The sample is approved", "evidence": [link]}
        return lead.run("proof", {"criteria": [unit, human]})

    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")["ok"]
    with world.gh.acting("alice"):
        early = world.gh.comment(lead.issue, "Approved.")
    amended = contract_body("Amended work.", criteria=HUMAN_CRITERIA)
    assert lead.notify()["ok"]
    response = lead.respond("Amend the work first.", "required", evidence=[early.url])["evidence"][0]
    assert world.assistant("amend", lead.issue, amended, old, response)["ok"]
    assert lead.run("resume", lifecycle.revision(amended), None)["ok"]
    # @alice's comment is newer than the review pause, but that pause was recorded on the old revision.
    stale = prove(early.url)
    assert refusal(stale) == "invalid-plan"
    assert "no review pause recorded for it on the current contract revision" in stale["refusal"]["reason"]
    assert "--review AC-3" in stale["refusal"]["reason"]
    assert lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")["ok"]
    with world.gh.acting("alice"):
        signed = world.gh.comment(lead.issue, "Approved again.")
    assert lead.run("resume", lifecycle.revision(amended), ANSWER)["ok"]
    assert prove(signed.url)["ok"]


@pytest.mark.spec("BUDGET-USAGE-6")
def test_a_grouping_parent_gets_no_usage_from_its_children(world: World) -> None:
    children = [world.lead(), world.lead()]
    parent = world.issue(sub_issues=tuple(child.issue for child in children))
    credits = (80.0, 130.0)
    for child, spent in zip(children, credits, strict=True):
        assert child.deliver()["ok"]
        assert child.cli("watch")["state"] == "Done"
        world.session = replace(SESSION, credits_used=spent, models_used={SESSION.model: spent})
        assert child.close()["ok"]
    for child, spent in zip(children, credits, strict=True):
        assert world.gh.fields[child.issue]["AI credits used"] == spent
        assert set(world.gh.fields[child.issue]) == USAGE_FIELDS
    assert usages(world, parent) == []
    assert not set(world.gh.fields.get(parent, {})) & USAGE_FIELDS


@pytest.mark.spec("CONTRACT-KIND-3")
def test_validation_refuses_a_delivered_requirement_whose_feature_is_only_proposed(world: World) -> None:
    criteria = (
        "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
        "| AC-1 | RPT-EXAMPLE-1 holds | hard: spec-conformance RPT-EXAMPLE-1 | test output |"
    )
    issue = world.issue(contract_body(criteria=criteria))
    world.gh.advance_main(**{PRODUCT: spec(status="proposed")})
    refused = world.assistant("validate", issue, None)
    assert refusal(refused) == "invalid-contract" and "RPT-EXAMPLE-1" in refused["refusal"]["reason"]
    world.gh.advance_main(**{PRODUCT: spec(status="approved")})
    assert world.assistant("validate", issue, None)["ok"]


@pytest.mark.spec("BUDGET-USAGE-5")
def test_the_usage_record_carries_the_whole_sessions_credits_across_rework_rounds(world: World) -> None:
    lead = world.lead()
    world.session = replace(SESSION, credits_used=100.0, models_used={SESSION.model: 100.0})
    assert lead.run("status")["budget"]["session_spent"] == 100.0
    assert lead.deliver()["ok"]
    world.on_poll = lambda gh: gh.finish_active("failure")
    assert lead.cli("watch")["state"] == "Working"
    # The Lead's one session log keeps counting through the rework round: 160 more credits, 260 in all.
    world.session = replace(SESSION, credits_used=260.0, models_used={SESSION.model: 260.0})
    lead.commit(src__fix_py="fixed\n")
    lead.push()
    lead.prove()
    assert lead.run("queue")["ok"]
    world.on_poll = lambda gh: gh.finish_active()
    assert lead.cli("watch")["state"] == "Done"
    assert lead.close()["ok"]
    (usage,) = usages(world, lead.issue)
    assert (usage["rework_cycles"], usage["budget_pauses"]) == (1, 0)
    # Neither the first round (100), the rework round alone (160) nor a per-round sum (360).
    assert usage["credits_used"] == 260.0 and usage["models_used"] == {SESSION.model: 260.0}


@pytest.mark.spec("QUEUE-ORDER-2")
def test_the_lower_pr_number_breaks_a_first_opened_tie(world: World) -> None:
    leads = [world.lead(), world.lead()]
    for index, lead in enumerate(leads):
        assert lead.deliver(**{f"src__tie{index}_py": f"{index}\n"})["ok"]
    lower, higher = sorted(lead.pr for lead in leads)
    assert not world.gh.authorized_ci()
    pulls = world.gh.pulls
    pulls[higher].created_at = pulls[lower].created_at
    # The higher-numbered PR comes first in GitHub's listing, so only the tie-break can pick the lower one.
    world.gh.pulls = {higher: pulls[higher], **{number: pull for number, pull in pulls.items() if number != higher}}
    world.step()
    assert world.gh.authorized_ci() == {lower}


@pytest.mark.spec("BUDGET-COUNT-1")
def test_an_earlier_sessions_pauses_and_usage_count_once(profiled: World) -> None:
    world = profiled
    first = world.lead()
    world.session = replace(SESSION, credits_used=300.0)
    assert first.run("pause", "Budget check", ASSISTANT_LINK, {"completion_pct": 40, "remaining_credits": 400})["ok"]
    assert first.run("resume", first.amended(contract_body(profile="medium, 800")))["ok"]
    world.session = replace(SESSION, credits_used=450.0)
    assert first.run("pause", "Budget check", ASSISTANT_LINK, {"completion_pct": 60, "remaining_credits": 300})["ok"]
    assert world.assistant("shelve", first.issue, "The human decided to shelve this for now.")["ok"]
    world.approve(first.issue)
    second = world.dispatch(first.issue, "agents/issue-second", "agent-host-session://lead/second")
    assert second.run("start")["ok"]
    world.session = replace(SESSION, credits_used=50.0)
    budget = second.run("status")["budget"]
    assert (budget["earlier_spent"], budget["session_spent"], budget["spent"]) == (450.0, 50.0, 500.0)

    # One session's budget pause (300) and its usage record at closure (420) are the same credits.
    closed = world.lead()
    world.session = replace(SESSION, credits_used=300.0)
    assert closed.run("pause", "Budget check", ASSISTANT_LINK, {"completion_pct": 70, "remaining_credits": 100})["ok"]
    assert closed.run("resume", closed.amended(contract_body(profile="medium, 800")))["ok"]
    assert closed.deliver()["ok"]
    assert closed.cli("watch")["state"] == "Done"
    world.session = replace(SESSION, credits_used=420.0, models_used={SESSION.model: 420.0})
    assert closed.close()["ok"]
    assert usages(world, closed.issue)[0]["credits_used"] == 420.0
    assert lifecycle.earlier_spend(lifecycle.observe(world.gh, closed.issue), None) == 420.0

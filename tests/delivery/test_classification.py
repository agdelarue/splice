"""Typed contract classification: Outcome, Spec relation and payload, enforced by validate, approve, amend and proof."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from delivery import lifecycle
from delivery.contract import ContractError, classification, execution_profile, tiers, validate_contract
from delivery_fakes import DEFAULT_BRANCH
from delivery_world import ANSWER, APPROVAL, ASSISTANT_LINK, GATES, PROFILE, PROFILES, RESULTS, contract_body
from splice_specs import catalog
from test_specs import PRODUCT, python_test, spec

if TYPE_CHECKING:
    from delivery_world import World

pytest_plugins = ["delivery_fixtures"]

REFERENCE = PRODUCT + "#reporting"
DELTA = "```markdown\n" + spec(rid="RPT-NEW-1").split("# Reports\n\n", 1)[1] + "```"
CONFORMANCE = "AC-1 | required | hard: spec-conformance | RPT-EXAMPLE-1 | every scenario passes | test output"
HUMAN = f"AC-1 | required | human: @alice | {REFERENCE} | content approved | approval comment link"


def typed(outcome: str, relation: str, *, gates: str = GATES, **payload: str) -> str:
    labels = {
        "requirement_ids": "Requirement IDs",
        "spec_references": "Spec references",
        "spec_delta": "Spec delta",
        "symptom": "Symptom and reproduction",
        "no_spec_reason": "No-spec reason",
        "questions": "Questions to answer",
    }
    fields = (("Spec relation", relation), *((labels[key], value) for key, value in payload.items()))
    return contract_body(gates=gates, outcome=outcome, typed=fields)


def classify(text: str) -> object:
    return classification(validate_contract(text, DEFAULT_BRANCH), catalog({PRODUCT: spec()}))


VALID = {
    "specifies": typed("pull-request", "specifies", gates=HUMAN, spec_references=REFERENCE),
    "delivers": typed("pull-request", "delivers", gates=CONFORMANCE, requirement_ids="RPT-EXAMPLE-1"),
    "changes": typed("pull-request", "changes", spec_delta=DELTA, requirement_ids="RPT-NEW-1"),
    "fixes": typed("pull-request", "fixes", symptom="Reports stop after a reconnect; reconnect twice to reproduce."),
    "no-spec": typed("pull-request", "no-spec", no_spec_reason="refactor"),
    "none": typed("evidence", "none", questions="Does the export survive a restart?"),
}
INVALID = {
    "specifies": (typed("pull-request", "specifies", gates=HUMAN), "requires: Spec references"),
    "delivers": (typed("pull-request", "delivers", gates=CONFORMANCE), "requires: Requirement IDs"),
    "changes": (
        typed("pull-request", "changes", spec_delta=DELTA, requirement_ids="RPT-OTHER-1"),
        "exactly the requirement IDs in the spec delta",
    ),
    "fixes": (
        typed("pull-request", "fixes", symptom="Reports stop.", requirement_ids="RPT-EXAMPLE-1"),
        "must leave empty: Requirement IDs",
    ),
    "no-spec": (typed("pull-request", "no-spec", no_spec_reason="cleanup"), "Unknown no-spec reason"),
    "none": (typed("evidence", "none"), "requires: Questions to answer"),
}


@pytest.mark.parametrize("relation", sorted(VALID))
def test_each_relation_has_a_valid_and_an_invalid_payload(relation: str) -> None:
    kind = classify(VALID[relation])
    assert kind.relation == relation
    assert kind.outcome == ("evidence" if relation == "none" else "pull-request")
    text, error = INVALID[relation]
    with pytest.raises(ContractError, match=error):
        classify(text)


def test_spec_delta_with_inner_code_blocks_uses_a_longer_outer_fence() -> None:
    inner = DELTA.removeprefix("```markdown\n").removesuffix("```")
    delta = "````markdown\n" + inner + '\n```json\n{"outcome": "reported"}\n```\n````'
    kind = classify(typed("pull-request", "changes", spec_delta=delta, requirement_ids="RPT-NEW-1"))
    assert kind.spec_delta is not None and '```json\n{"outcome": "reported"}\n```' in kind.spec_delta


@pytest.mark.parametrize("relation", [None, "_No response_"])
def test_the_spec_relation_is_a_required_section(relation: str | None) -> None:
    fields = () if relation is None else (("Spec relation", relation),)
    with pytest.raises(ContractError, match="Spec relation"):
        validate_contract(contract_body(typed=fields), DEFAULT_BRANCH)


@pytest.mark.parametrize(("outcome", "relation"), [("evidence", "delivers"), ("pull-request", "none")])
def test_relation_must_match_the_outcome(outcome: str, relation: str) -> None:
    with pytest.raises(ContractError, match="needs Spec relation"):
        validate_contract(typed(outcome, relation, gates=CONFORMANCE, requirement_ids="RPT-EXAMPLE-1"), DEFAULT_BRANCH)


def test_payload_fields_the_relation_must_leave_empty_are_refused() -> None:
    with pytest.raises(ContractError, match="must leave empty: Spec delta"):
        classify(typed("pull-request", "no-spec", no_spec_reason="refactor", spec_delta=DELTA))
    with pytest.raises(ContractError, match="must leave empty: Requirement IDs, Spec delta"):
        payload = {"spec_references": REFERENCE, "requirement_ids": "X-1", "spec_delta": DELTA}
        classify(typed("pull-request", "specifies", gates=HUMAN, **payload))


def test_delivers_ids_must_be_approved_on_the_default_branch_with_a_conformance_gate() -> None:
    value = validate_contract(VALID["delivers"], DEFAULT_BRANCH)
    with pytest.raises(ContractError, match="approved or implemented"):
        classification(value, catalog({PRODUCT: spec(status="proposed")}))
    with pytest.raises(ContractError, match="approved or implemented"):
        classification(value, catalog({PRODUCT: "# Reports\n\n## Reporting\n\n### RPT-EXAMPLE-1: Legacy\n"}))
    with pytest.raises(ContractError, match="unavailable"):
        classification(value)
    for gate in ("AC-1 | required | agentic: spec-conformance | RPT-EXAMPLE-1 | ok | verdict", GATES):
        with pytest.raises(ContractError, match="hard: spec-conformance"):
            classify(typed("pull-request", "delivers", gates=gate, requirement_ids="RPT-EXAMPLE-1"))


def test_specifies_requires_a_required_human_gate_naming_every_reference() -> None:
    assert classify(VALID["specifies"]).relation == "specifies"
    advisory = HUMAN.replace("| required |", "| advisory |") + "\n" + CONFORMANCE
    for gates in (advisory, CONFORMANCE):
        with pytest.raises(ContractError, match="required human: @login gate"):
            classify(typed("pull-request", "specifies", gates=gates, spec_references=REFERENCE))
    with pytest.raises(ContractError, match="naming every subject"):
        references = REFERENCE + "\n" + PRODUCT + "#other"
        classify(typed("pull-request", "specifies", gates=HUMAN, spec_references=references))
    with pytest.raises(ContractError, match="Spec references has invalid entries"):
        classify(typed("pull-request", "specifies", gates=HUMAN, spec_references="specs/reports.md#reporting"))


def test_specifies_needs_tier_high_when_profiles_configure_it() -> None:
    known = tiers(PROFILES)
    assert known is not None
    medium = validate_contract(contract_body(profile=PROFILE), DEFAULT_BRANCH)
    assert execution_profile(medium, known, "no-spec").tier == "medium"
    with pytest.raises(ContractError, match="needs Tier high"):
        execution_profile(medium, known, "specifies")
    without_high = {name: tier for name, tier in known.items() if name != "high"}
    assert execution_profile(medium, without_high, "specifies").tier == "medium"


def test_structure_only_is_a_closed_no_spec_reason() -> None:
    kind = classify(typed("pull-request", "no-spec", no_spec_reason="structure-only"))
    assert (kind.relation, kind.no_spec_reason) == ("no-spec", "structure-only")


def test_validation_reads_the_default_branch_specs_and_never_candidate_specs(world: World) -> None:
    issue = world.issue(VALID["delivers"])
    refused = world.assistant("validate", issue, None)
    assert refused["refusal"]["code"] == "invalid-contract" and "default branch" in refused["refusal"]["reason"]
    world.gh.advance_main(**{PRODUCT: spec()})
    outcome = world.assistant("validate", issue, None)
    assert outcome["ok"], outcome
    assert outcome["validation"]["classification"] == {"outcome": "pull-request", "relation": "delivers"}
    world.gh.advance_main(**{PRODUCT: spec(rid="RPT-OTHER-1")})
    assert "on the default branch" in world.assistant("validate", issue, None)["refusal"]["reason"]


FIXES = (("Spec relation", "fixes"), ("Symptom and reproduction", "Reports stop."))
CHANGES = (("Spec relation", "changes"), ("Requirement IDs", "RPT-NEW-1"), ("Spec delta", DELTA))


def test_classification_change_is_refused_at_approve_unless_amended(world: World) -> None:
    edited = world.issue(contract_body(typed=FIXES))
    world.approve(edited)
    assert world.gh.records(edited)[-1]["classification"] == {"outcome": "pull-request", "relation": "fixes"}
    assert world.assistant("shelve", edited, "agent-host-session://human/shelve")["ok"]
    world.gh.edit_body(edited, contract_body(typed=CHANGES))
    assert world.assistant("validate", edited, None)["ok"]
    digest = lifecycle.revision(world.gh.issues[edited].body)
    refused = world.assistant("approve", edited, digest, APPROVAL, "human", None)
    assert refused["refusal"]["code"] == "classification-change"

    amended = world.issue(contract_body(typed=FIXES))
    world.approve(amended)
    assert world.assistant("shelve", amended, "agent-host-session://human/shelve")["ok"]
    previous = lifecycle.revision(world.gh.issues[amended].body)
    assert world.assistant("amend", amended, contract_body(typed=CHANGES), previous, APPROVAL)["ok"]
    digest = lifecycle.revision(world.gh.issues[amended].body)
    assert world.assistant("approve", amended, digest, APPROVAL, "human", None)["ok"]


def test_fix_needing_a_spec_change_pauses_until_amended_to_changes(world: World) -> None:
    lead = world.lead(contract_body(typed=FIXES))
    paused = lead.run("pause", "No requirement covers the behavior; amend to changes", ASSISTANT_LINK)
    assert paused["state"] == "Needs input"
    previous = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert world.assistant("amend", lead.issue, contract_body(typed=CHANGES), previous, APPROVAL)["ok"]
    assert world.gh.records(lead.issue)[-1]["classification"] == {"outcome": "pull-request", "relation": "changes"}
    current = lifecycle.revision(world.gh.issues[lead.issue].body)
    resumed = lead.run("resume", current, ANSWER)
    assert resumed["ok"] and resumed["state"] == "Running"


def test_fixes_proof_names_restored_requirements_with_marked_regression_tests(world: World) -> None:
    world.gh.advance_main(**{PRODUCT: spec()})
    lead = world.lead(contract_body(typed=FIXES))
    assert lead.run("status")["proof_template"]["requirements"] == []
    lead.commit(**{"src/fix.py": "fixed = True\n"})
    missing = lead.run("proof", RESULTS)
    assert missing["refusal"]["code"] == "fix-requirements-missing"
    unmarked = lead.run("proof", {**RESULTS, "requirements": ["RPT-EXAMPLE-1"]})
    assert "no regression test" in unmarked["refusal"]["reason"]
    unknown = lead.run("proof", {**RESULTS, "requirements": ["RPT-UNKNOWN-1"]})
    assert "not an approved or implemented" in unknown["refusal"]["reason"]
    lead.commit(**{"tests/test_fix.py": python_test("RPT-EXAMPLE-1")})
    assert lead.run("proof", {**RESULTS, "requirements": ["RPT-EXAMPLE-1"]})["ok"]
    assert world.gh.records(lead.issue)[-1]["requirements"] == ["RPT-EXAMPLE-1"]


def test_other_relations_record_no_restored_requirements(world: World) -> None:
    lead = world.lead()
    assert "requirements" not in lead.run("status")["proof_template"]
    lead.prove()
    assert "requirements" not in world.gh.records(lead.issue)[-1]


def test_a_profiled_specifies_contract_needs_tier_high(profiled: World) -> None:
    body = contract_body(
        profile=PROFILE, gates=HUMAN, typed=(("Spec relation", "specifies"), ("Spec references", REFERENCE))
    )
    refused = profiled.assistant("validate", profiled.issue(body), None)
    assert refused["refusal"]["code"] == "invalid-contract" and "Tier high" in refused["refusal"]["reason"]
    high = (("Tier", "high"), ("Model", "example-model-high"), ("Budget (AI credits)", "500"))
    body = contract_body(
        profile=high, gates=HUMAN, typed=(("Spec relation", "specifies"), ("Spec references", REFERENCE))
    )
    assert profiled.assistant("validate", profiled.issue(body), None)["ok"]

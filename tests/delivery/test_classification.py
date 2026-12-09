"""Typed contract classification: the contract-form Kind, enforced by validate, approve, amend, proof, queue and
complete; and the legacy Outcome, Spec relation and payload that contracts approved before the contract form keep."""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING, Any

import pytest

from delivery import lifecycle
from delivery.contract import ContractError, classification, execution_profile, parse_contract, tiers
from delivery.specs import catalog
from delivery_fakes import DEFAULT_BRANCH
from delivery_world import (
    APPROVAL,
    GATES,
    HIGH,
    LEGACY_PROFILE,
    LEGACY_RESULTS,
    PROFILE,
    PROFILES,
    contract_body,
    legacy_body,
)
from test_specs import PRODUCT, python_test, spec

if TYPE_CHECKING:
    from pathlib import Path

    from delivery_world import Lead, World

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
    return legacy_body(gates=gates, outcome=outcome, typed=fields)


def classify(text: str) -> object:
    return classification(parse_contract(text, DEFAULT_BRANCH), catalog({PRODUCT: spec()}))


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
        parse_contract(legacy_body(typed=fields), DEFAULT_BRANCH)


@pytest.mark.parametrize(("outcome", "relation"), [("evidence", "delivers"), ("pull-request", "none")])
def test_relation_must_match_the_outcome(outcome: str, relation: str) -> None:
    with pytest.raises(ContractError, match="needs Spec relation"):
        parse_contract(typed(outcome, relation, gates=CONFORMANCE, requirement_ids="RPT-EXAMPLE-1"), DEFAULT_BRANCH)


def test_payload_fields_the_relation_must_leave_empty_are_refused() -> None:
    with pytest.raises(ContractError, match="must leave empty: Spec delta"):
        classify(typed("pull-request", "no-spec", no_spec_reason="refactor", spec_delta=DELTA))
    with pytest.raises(ContractError, match="must leave empty: Requirement IDs, Spec delta"):
        payload = {"spec_references": REFERENCE, "requirement_ids": "X-1", "spec_delta": DELTA}
        classify(typed("pull-request", "specifies", gates=HUMAN, **payload))


def test_delivers_ids_must_be_approved_on_the_default_branch_with_a_conformance_gate() -> None:
    value = parse_contract(VALID["delivers"], DEFAULT_BRANCH)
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
    medium = parse_contract(legacy_body(profile=LEGACY_PROFILE), DEFAULT_BRANCH)
    assert execution_profile(medium, known, "no-spec").tier == "standard"
    with pytest.raises(ContractError, match="needs Tier critical"):
        execution_profile(medium, known, "specifies")
    without_critical = {name: tier for name, tier in known.items() if name != "critical"}
    assert execution_profile(medium, without_critical, "specifies").tier == "standard"


def test_structure_only_is_a_closed_no_spec_reason() -> None:
    kind = classify(typed("pull-request", "no-spec", no_spec_reason="structure-only"))
    assert (kind.relation, kind.no_spec_reason) == ("no-spec", "structure-only")


HEADER = "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
DELIVER = contract_body(
    criteria=HEADER + "| AC-1 | RPT-EXAMPLE-1 holds | hard: spec-conformance RPT-EXAMPLE-1 | test output |"
)
FIX = "| AC-1 | A regression test fails before the fix and passes after | hard: tests/test_fix.py | test output |"
FIX_SUBJECT = "A regression test fails before the fix and passes after"
FIX_RESULTS = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": FIX_SUBJECT, "evidence": ["log://fix"]}]}


def fix_results(lead: Lead, *ids: str, scenario: str = "accepted event") -> dict[str, Any]:
    base, tip, _ = lifecycle.own_diff(lead.ctx)
    return {
        **FIX_RESULTS,
        "requirements": list(ids),
        "commands": [
            {
                "command": "pytest tests/test_fix.py",
                "head": tip,
                "base": base,
                "passed": 1,
                "failed": 0,
                "scenarios": [{"requirement": rid, "scenario": scenario, "test": "tests/test_fix.py"} for rid in ids],
            }
        ],
    }


@pytest.mark.spec("CONTRACT-KIND-3")
def test_validation_reads_the_default_branch_specs_and_never_candidate_specs(world: World) -> None:
    issue = world.issue(DELIVER)
    refused = world.assistant("validate", issue, None)
    assert refused["refusal"]["code"] == "invalid-contract" and "default branch" in refused["refusal"]["reason"]
    world.gh.advance_main(**{PRODUCT: spec()})
    outcome = world.assistant("validate", issue, None)
    assert outcome["ok"], outcome
    assert outcome["validation"]["classification"] == {"kind": "afk-deliver"}
    world.gh.advance_main(**{PRODUCT: spec(rid="RPT-OTHER-1")})
    assert "on the default branch" in world.assistant("validate", issue, None)["refusal"]["reason"]


@pytest.mark.spec("CONTRACT-FORM-3")
def test_validate_refuses_the_legacy_work_form(world: World) -> None:
    refused = world.assistant("validate", world.issue(legacy_body()), None)
    assert refused["refusal"]["code"] == "invalid-contract" and "contract form" in refused["refusal"]["reason"]


@pytest.mark.spec("CONTRACT-APPROVE-6")
def test_a_kind_change_is_refused_at_approve_unless_amended(world: World) -> None:
    edited = world.issue(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    world.approve(edited)
    assert world.gh.records(edited)[-1]["classification"] == {"kind": "afk-fix"}
    assert world.assistant("shelve", edited, "agent-host-session://human/shelve")["ok"]
    world.gh.edit_body(edited, contract_body(kind="hitl-decide"))
    assert world.assistant("validate", edited, None)["ok"]
    digest = lifecycle.revision(world.gh.issues[edited].body)
    refused = world.assistant("approve", edited, digest, APPROVAL, "human", None)
    assert refused["refusal"]["code"] == "kind-change"

    amended = world.issue(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    world.approve(amended)
    assert world.assistant("shelve", amended, "agent-host-session://human/shelve")["ok"]
    previous = lifecycle.revision(world.gh.issues[amended].body)
    assert world.assistant("amend", amended, contract_body(kind="hitl-decide"), previous, APPROVAL)["ok"]
    digest = lifecycle.revision(world.gh.issues[amended].body)
    assert world.assistant("approve", amended, digest, APPROVAL, "human", None)["ok"]


@pytest.mark.parametrize(("kind", "allowed"), [("afk-deliver", True), ("hitl-decide", False)])
@pytest.mark.spec("CONTRACT-APPROVE-3")
def test_the_assistant_approves_only_traced_kinds_itself(world: World, kind: str, allowed: bool) -> None:
    issue = world.issue(contract_body(kind=kind))
    digest = lifecycle.revision(world.gh.issues[issue].body)
    outcome = world.assistant("approve", issue, digest, "https://example.test/decision", "assistant", None)
    if allowed:
        assert outcome["ok"], outcome
        assert world.gh.records(issue)[-1]["approval"]["authority"] == "assistant"
    else:
        assert outcome["refusal"]["code"] == "approval-missing"


@pytest.mark.spec("CONTRACT-CHANGE-7")
def test_a_fix_proof_names_restored_requirements_with_marked_regression_tests(world: World) -> None:
    world.gh.advance_main(**{PRODUCT: spec()})
    lead = world.lead(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    assert lead.run("status")["proof_template"]["requirements"] == []
    lead.commit(**{"src/fix.py": "fixed = True\n"})
    missing = lead.run("proof", FIX_RESULTS)
    assert missing["refusal"]["code"] == "fix-requirements-missing"
    assert "no-behavior-change" in missing["refusal"]["reason"]
    unmarked = lead.run("proof", {**FIX_RESULTS, "requirements": ["RPT-EXAMPLE-1"]})
    assert "no regression test" in unmarked["refusal"]["reason"]
    unknown = lead.run("proof", {**FIX_RESULTS, "requirements": ["RPT-UNKNOWN-1"]})
    assert "not an approved or implemented" in unknown["refusal"]["reason"]
    lead.commit(**{"tests/test_fix.py": python_test("RPT-EXAMPLE-1")})
    assert lead.run("proof", fix_results(lead, "RPT-EXAMPLE-1"))["ok"]
    assert world.gh.records(lead.issue)[-1]["requirements"] == ["RPT-EXAMPLE-1"]


@pytest.mark.spec("CONTRACT-CHANGE-7")
@pytest.mark.parametrize("restored", [False, True])
def test_a_fix_proves_added_requirements_alone_or_with_restored_ones(world: World, restored: bool) -> None:
    world.gh.advance_main(**{PRODUCT: spec()})
    lead = world.lead(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    ids = ("RPT-EXAMPLE-1", "RPT-NEW-1") if restored else ("RPT-NEW-1",)
    added = "docs/product-specs/export/new.md"
    lead.commit(**{added: spec(rid="RPT-NEW-1", status="implemented"), "tests/test_fix.py": python_test(*ids)})
    results = fix_results(lead, *ids)
    outcome = lead.run("proof", results)
    assert outcome["ok"], outcome
    record = world.gh.records(lead.issue)[-1]
    assert record["requirements"] == list(ids)
    assert record["commands"] == results["commands"]


@pytest.mark.spec("CONTRACT-CHANGE-7")
@pytest.mark.parametrize("passing", [False, True])
def test_added_requirement_proof_checks_a_marked_test_run_in_a_disposable_repository(
    world: World, tmp_path: Path, passing: bool
) -> None:
    lead = world.lead(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    test = python_test("RPT-NEW-1").replace("report(event) == expected", str(passing))
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_fix.py").write_text(test, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\nmarkers =\n    spec(*ids): requirement coverage\n", encoding="utf-8"
    )
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_fix.py"], cwd=tmp_path, capture_output=True, text=True
    )
    assert run.returncode == (0 if passing else 1), run.stdout + run.stderr
    lead.commit(**{PRODUCT: spec(rid="RPT-NEW-1", status="implemented"), "tests/test_fix.py": test})
    results = fix_results(lead, "RPT-NEW-1")
    results["commands"][0].update(passed=int(passing), failed=int(not passing))
    outcome = lead.run("proof", results)
    if passing:
        assert outcome["ok"], outcome
    else:
        assert outcome["refusal"]["code"] == "fix-requirements-missing", outcome


@pytest.mark.spec("CONTRACT-CHANGE-7")
@pytest.mark.parametrize(
    "defect", ["unmarked", "missing-run", "stale-run", "wrong-scenario", "wrong-test", "missing-scenario"]
)
def test_added_requirements_need_current_passing_marked_runs_for_every_scenario(world: World, defect: str) -> None:
    lead = world.lead(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    text = spec(rid="RPT-NEW-1", status="implemented")
    if defect == "missing-scenario":
        text += "\n#### Scenario: rejected event\n\nGiven an invalid event,\nWhen rejected,\nThen no report is made.\n"
    marker = "RPT-OTHER-1" if defect == "unmarked" else "RPT-NEW-1"
    lead.commit(**{PRODUCT: text, "tests/test_fix.py": python_test(marker)})
    results = fix_results(lead, "RPT-NEW-1")
    command = results["commands"][0]
    if defect == "missing-run":
        results["commands"] = []
    elif defect == "stale-run":
        command["head"] = "old-head"
    elif defect == "wrong-scenario":
        command["scenarios"][0]["scenario"] = "not the named scenario"
    elif defect == "wrong-test":
        command["scenarios"][0]["test"] = "tests/test_unrelated.py"
    outcome = lead.run("proof", results)
    assert outcome["refusal"]["code"] == "fix-requirements-missing", outcome
    if defect == "missing-scenario":
        command["scenarios"].append(
            {"requirement": "RPT-NEW-1", "scenario": "rejected event", "test": "tests/test_fix.py"}
        )
        assert lead.run("proof", results)["ok"]


@pytest.mark.spec("CONTRACT-CHANGE-8")
def test_a_tooling_fix_records_no_behavior_change_and_keeps_it(world: World) -> None:
    world.gh.advance_main(**{PRODUCT: spec()})
    lead = world.lead(contract_body(kind="afk-fix", criteria=HEADER + FIX))
    lead.commit(**{"tests/test_flaky.py": "def test_stable() -> None:\n    assert True\n"})
    assert lead.run("proof", {**FIX_RESULTS, "requirements": "no-behavior-change"})["ok"]
    assert world.gh.records(lead.issue)[-1]["requirements"] == "no-behavior-change"
    lead.commit(**{"tests/test_fix.py": python_test("RPT-EXAMPLE-1")})
    refused = lead.run("proof", {**FIX_RESULTS, "requirements": "no-behavior-change"})
    assert refused["refusal"]["code"] == "fix-requirements-missing" and "spec-marked" in refused["refusal"]["reason"]


def test_other_kinds_record_no_restored_requirements(world: World) -> None:
    lead = world.lead()
    assert "requirements" not in lead.run("status")["proof_template"]
    lead.prove()
    assert "requirements" not in world.gh.records(lead.issue)[-1]


@pytest.mark.spec("CONTRACT-CHANGE-1")
def test_a_decide_contract_cannot_queue_a_pr(world: World) -> None:
    lead = world.lead(contract_body(kind="hitl-decide"))
    lead.decide()
    assert lead.run("queue")["refusal"]["code"] == "no-pr-kind"


@pytest.mark.spec("GATE-DECIDE-1", "GATE-DECIDE-2")
def test_a_decide_contract_completes_with_the_frozen_decision_record(world: World) -> None:
    lead = world.lead(contract_body(kind="hitl-decide"))
    record = lead.decide()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.run("complete", revision)["refusal"]["code"] == "decision-record-missing"
    other = world.gh.comment(lead.issue, "An unrelated note.").url
    assert lead.run("complete", revision, other)["refusal"]["code"] == "decision-record-missing"
    done = lead.run("complete", revision, record)
    assert done["ok"], done
    acceptance = world.gh.records(lead.issue)[-1]
    assert acceptance["decision_record"]["url"] == record
    assert acceptance["decision_record"]["text"].startswith("## Decision record")


def test_only_a_decide_contract_completes_with_a_decision_record(world: World) -> None:
    lead = world.lead(legacy_body(outcome="evidence"), legacy=True)
    lead.prove(LEGACY_RESULTS)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.run("complete", revision, "https://example.test/c/1")["refusal"]["code"] == "invalid-plan"
    assert lead.run("complete", revision)["ok"]


@pytest.mark.spec("CONTRACT-TIER-2")
def test_a_profiled_decide_contract_needs_tier_high(profiled: World) -> None:
    refused = profiled.assistant("validate", profiled.issue(contract_body(kind="hitl-decide", profile=PROFILE)), None)
    assert refused["refusal"]["code"] == "invalid-contract" and "Tier critical" in refused["refusal"]["reason"]
    assert profiled.assistant("validate", profiled.issue(contract_body(kind="hitl-decide", profile=HIGH)), None)["ok"]

from __future__ import annotations

import hashlib
import re
from dataclasses import replace

import pytest

from conftest import KIT
from delivery import contract as delivery

# Not "main": the PR target must equal the configured default branch, whatever it is.
BRANCH = "trunk"

GATE = "AC-1 | required | docs-check | pinned artifact | exit 0 | check run URL"
SUBJECT = "pinned artifact"


def body(*, gates: str = GATE, heading: str = "###", outcome: str = "pull-request") -> str:
    values = {
        "work": "Deliver a synthetic documentation artifact.",
        "outcome": outcome,
        "spec_relation": "none" if "evidence" in outcome else "no-spec",
        "boundaries": "Documentation only; no real-data access.",
        "verifiable_outcome": "AC-1: valid artifact at the pinned revision.",
        "gates": gates,
        "references_and_dependencies": "None; explicitly authorized synthetic fixture.",
        "pr_target": BRANCH,
    }
    return "\n\n".join(f"{heading} {label}\n{values[key]}" for key, label in delivery.CONTRACT_FIELDS) + "\n"


def subject(contract: object) -> object:
    return delivery.Subject(contract.revision, "candidate-sha", "base-sha", "test-environment", "oracle-sha")


def passed(contract: object) -> object:
    return delivery.GateResult("AC-1", "docs-check", subject(contract), "passed", ("https://example.test/check/1",))


def test_evidence_only_completion_needs_proof_not_pr_or_ci() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    facts = delivery.CompletionFacts("Delivery Lead", 147, 147, repository_changed=False)
    decision = delivery.evaluate_completion(contract, [passed(contract)], subject(contract), facts)
    assert decision.delivery_ready
    assert facts.pr is None


@pytest.mark.parametrize("verdict", [None, "failed", "inconclusive", "canceled", "timed-out", "skipped"])
@pytest.mark.parametrize("repository_changed", [False, True])
def test_completion_never_waives_missing_or_failed_required_proof(
    verdict: str | None, repository_changed: bool
) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    results = [] if verdict is None else [replace(passed(contract), verdict=verdict)]
    facts = delivery.CompletionFacts(
        "Delivery Lead",
        147,
        147,
        repository_changed,
        pr=202 if repository_changed else None,
        checks_passed=repository_changed,
        merged_to_main=repository_changed,
    )
    assert not delivery.evaluate_completion(contract, results, subject(contract), facts).delivery_ready


@pytest.mark.parametrize("defect", ["stale", "no-source", "wait"])
def test_evidence_only_completion_blocks_unresolved_or_unreadable_proof(defect: str) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    proof = passed(contract)
    facts = delivery.CompletionFacts("Delivery Lead", 147, 147, False, blocked=defect == "wait")
    if defect == "stale":
        proof = replace(proof, subject=replace(subject(contract), candidate="old-reviewed-subject"))
    elif defect == "no-source":
        proof = replace(proof, sources=())
    assert not delivery.evaluate_completion(contract, [proof], subject(contract), facts).delivery_ready


@pytest.mark.parametrize("actor", ["Unassigned actor", "Factory Assistant", "Delivery Lead"])
@pytest.mark.parametrize("closing_issue", [146, 147, 148])
def test_completion_closes_only_assigned_issue_by_its_own_lead(actor: str, closing_issue: int) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    facts = delivery.CompletionFacts(actor, 147, closing_issue, False)
    decision = delivery.evaluate_completion(contract, [passed(contract)], subject(contract), facts)
    assert decision.delivery_ready == (actor == "Delivery Lead" and closing_issue == 147)


@pytest.mark.parametrize("pr", [None, 202])
@pytest.mark.parametrize("checks_passed", [False, True])
@pytest.mark.parametrize("merged_to_main", [False, True])
def test_repository_changes_require_all_pr_integration_gates(
    pr: int | None, checks_passed: bool, merged_to_main: bool
) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    facts = delivery.CompletionFacts(
        "Delivery Lead", 147, 147, True, pr=pr, checks_passed=checks_passed, merged_to_main=merged_to_main
    )
    decision = delivery.evaluate_completion(contract, [passed(contract)], subject(contract), facts)
    assert decision.delivery_ready == (pr is not None and checks_passed and merged_to_main)


@pytest.mark.parametrize("field,value", [("pr", 202), ("checks_passed", True), ("merged_to_main", True)])
def test_evidence_only_path_cannot_mask_existing_pr(field: str, value: object) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    facts = replace(delivery.CompletionFacts("Delivery Lead", 147, 147, False), **{field: value})
    assert not delivery.evaluate_completion(contract, [passed(contract)], subject(contract), facts).delivery_ready


@pytest.mark.parametrize(
    "field,value",
    [("assigned_issue", 0), ("closing_issue", True), ("repository_changed", None), ("blocked", None), ("pr", -1)],
)
def test_completion_rejects_unknown_or_invalid_facts(field: str, value: object) -> None:
    with pytest.raises(delivery.ContractError):
        replace(delivery.CompletionFacts("Delivery Lead", 147, 147, False), **{field: value})


@pytest.mark.parametrize("heading", ["##", "###"])
def test_native_and_programmatic_heading_formats_match(heading: str) -> None:
    text = body(heading=heading)
    contract = delivery.parse_contract(text, BRANCH)
    assert contract.revision == "sha256:" + hashlib.sha256(text.encode()).hexdigest()
    assert contract.fields["pr_target"] == BRANCH
    assert len(contract.gates) == 1
    assert contract.gates[0].required is True


def test_the_contract_form_carries_the_contract_sections_in_order() -> None:
    """The form carries every contract section in order, all required, and the Kind offers exactly the six kinds."""
    text = (KIT / ".github/ISSUE_TEMPLATE/splice-contract.yml").read_text()
    assert tuple(re.findall(r"^    id: (.+)$", text, re.MULTILINE)) == tuple(k for k, _ in delivery.FORM_SECTIONS)
    assert tuple(re.findall(r"^      label: (.+)$", text, re.MULTILINE)) == tuple(
        label for _, label in delivery.FORM_SECTIONS
    )
    assert text.count("required: true") == len(delivery.FORM_SECTIONS)
    kinds = re.findall(r"^        - (.+)$", text.split("id: kind\n", 1)[1].split("- type:", 1)[0], re.MULTILINE)
    assert kinds == list(delivery.KINDS)


BOUNDARIES = "**Decided:**\n- None\n\n**In scope:**\n- docs/\n\n**Out of scope:**\n- Code"
HEADER = "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
KIND_CRITERIA = {
    "afk-research": "| AC-1 | The findings are in research/2026-11-20-export-benchmarks/ | agentic: review | folder |",
    "hitl-explore": "| AC-1 | Confirm either ending | hard: disposition | reviewed change and exclusions |",
    "hitl-spec": "| AC-1 | @alice accepts the final spec diff on the proven head | human: @alice | comment |",
    "afk-spec": "| AC-1 | The spec matches the decision record | agentic: independent review | verdict |",
    "afk-deliver": "| AC-1 | RPT-EXPORT-1 holds | hard: spec-conformance RPT-EXPORT-1 | test output |",
    "afk-fix": "| AC-1 | A regression test fails before the fix and passes after | hard: tests/test_x.py | output |",
}


def form(kind: str = "afk-deliver", criteria: str | None = None, **sections: str) -> str:
    values = {
        "Goal": "Exports stay correct.",
        "Kind": kind,
        "Boundaries": BOUNDARIES
        + (
            '\nExploration: {"topic":"review","limits":"Synthetic","endings":["publish","keep-nothing"]}'
            if kind == "hitl-explore"
            else ""
        ),
        "Acceptance criteria": HEADER + (criteria or KIND_CRITERIA[kind]),
        "References": "None.",
        **sections,
    }
    return "\n\n".join(f"### {label}\n{value}" for label, value in values.items() if value) + "\n"


@pytest.mark.parametrize("kind", delivery.KINDS)
def test_each_kind_validates_with_its_required_criterion(kind: str) -> None:
    contract = delivery.validate_contract(form(kind))
    assert delivery.declared_kind(contract) == kind and contract.form == "contract"
    assert delivery.declared_outcome(contract) == "pull-request"
    assert delivery.contract_mode(contract, None) == ("HITL" if kind.startswith("hitl-") else "AFK")
    assert all(gate.required for gate in contract.gates)


@pytest.mark.parametrize(
    ("kind", "criteria", "reason"),
    [
        ("afk-research", "| AC-1 | Findings written | agentic: review | report |", "research/<date>-<slug>/"),
        ("hitl-explore", "| AC-1 | The design is complete | agentic: review | verdict |", "hard: disposition"),
        (
            "hitl-spec",
            "| AC-1 | The spec reads well | agentic: review | verdict |",
            "hitl-spec needs a criterion judged by human: @login accepting the final spec diff on the proven head",
        ),
        ("hitl-spec", "| AC-1 | @alice accepts the decision record | human: @alice | comment |", "final spec diff"),
        ("afk-spec", "| AC-1 | The code compiles | hard: build | log |", "spec matches its source"),
        ("afk-deliver", "| AC-1 | Export works | hard: tests | output |", "no specified behavior changes"),
        ("afk-fix", "| AC-1 | The bug is gone | hard: tests | output |", "regression test"),
    ],
)
@pytest.mark.spec("CONTRACT-KIND-2")
def test_each_kind_needs_its_criterion(kind: str, criteria: str, reason: str) -> None:
    with pytest.raises(delivery.ContractError, match=re.escape(reason)):
        delivery.validate_contract(form(kind, criteria))


@pytest.mark.spec("CONTRACT-KIND-1", "EXI-KIND-1")
def test_validation_knows_exactly_the_six_kinds_including_spec_shaping() -> None:
    six = "afk-research, hitl-explore, hitl-spec, afk-spec, afk-deliver, afk-fix"
    with pytest.raises(delivery.ContractError, match="Unknown Kind"):
        delivery.validate_contract(form(Kind="hitl-decide"))
    assert delivery.validate_contract(form("hitl-explore")).exploration.endings == ("publish", "keep-nothing")
    with pytest.raises(delivery.ContractError, match=re.escape(f"Unknown Kind 'investigate'; use one of {six}")):
        delivery.validate_contract(form(Kind="investigate"))
    contract = delivery.validate_contract(form("hitl-spec"))
    assert delivery.declared_kind(contract) == "hitl-spec"
    assert delivery.declared_outcome(contract) == "pull-request"
    assert delivery.contract_mode(contract, None) == "HITL"


@pytest.mark.spec("CONTRACT-FORM-3")
def test_the_legacy_work_form_is_refused_but_still_parses() -> None:
    with pytest.raises(delivery.ContractError, match="contract form"):
        delivery.validate_contract(body(), BRANCH)
    assert delivery.parse_contract(body(), BRANCH).form == "legacy"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"Mode": "AFK"}, "the Kind's prefix is the mode"),
        ({"Outcome": "pull-request"}, "legacy work-form section"),
        ({"Kind": "afk-verify"}, "Unknown Kind"),
        ({"Boundaries": "Docs only."}, "Decided, In scope and Out of scope"),
        ({"References": ""}, "Missing contract sections: References"),
    ],
)
@pytest.mark.spec("CONTRACT-FORM-1", "CONTRACT-FORM-2", "CONTRACT-FORM-5", "CONTRACT-KIND-1")
def test_the_contract_form_refuses_malformed_sections(change: dict[str, str], reason: str) -> None:
    with pytest.raises(delivery.ContractError, match=re.escape(reason)):
        delivery.validate_contract(form(**change))


@pytest.mark.parametrize(
    ("criteria", "reason"),
    [
        ("| AC-1 | Export works | review | note |", "Judged by must start with"),
        ("| AC-1 | Names approved | human: product owner | comment |", "human: @login"),
        ("| AC-1 | Export works | hard: tests |", "four nonempty cells"),
        (KIND_CRITERIA["afk-deliver"] + "\n" + KIND_CRITERIA["afk-deliver"], "Duplicate acceptance criterion"),
    ],
)
@pytest.mark.spec("CONTRACT-FORM-6", "GATE-JUDGE-1", "GATE-JUDGE-2")
def test_acceptance_criteria_are_required_and_judged(criteria: str, reason: str) -> None:
    with pytest.raises(delivery.ContractError, match=re.escape(reason)):
        delivery.validate_contract(form("afk-deliver", criteria))


def test_a_criterion_statement_is_its_proof_subject() -> None:
    contract = delivery.validate_contract(form("afk-deliver"))
    assert delivery.conformance_ids(contract.gates) == ("RPT-EXPORT-1",)
    assert (
        delivery.proof_problems(
            contract,
            {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": "RPT-EXPORT-1 holds", "evidence": ["x"]}]},
        )
        == []
    )


def test_a_criterion_naming_ci_or_merge_is_workflow_owned() -> None:
    contract = delivery.validate_contract(
        form("afk-deliver", "| AC-1 | No specified behavior changes | hard: CI | run |")
    )
    assert delivery.workflow_owned_criteria(contract, BRANCH) == ("AC-1",)


@pytest.mark.parametrize("outcome", ["evidence", "pull-request", "`evidence`"])
def test_the_outcome_is_evidence_or_pull_request(outcome: str) -> None:
    contract = delivery.parse_contract(body(outcome=outcome), BRANCH)
    assert delivery.declared_outcome(contract) == outcome.strip("`")


@pytest.mark.parametrize("outcome", ["both", "pull request", "evidence, pull-request"])
def test_an_unknown_outcome_is_not_a_contract(outcome: str) -> None:
    with pytest.raises(delivery.ContractError, match="Unknown Outcome"):
        delivery.parse_contract(body().replace("### Outcome\npull-request", f"### Outcome\n{outcome}"), BRANCH)


PROFILES = {
    "tiers": {
        "routine": {"model": "model-low", "effort": None, "budget": {"minimum": 25, "maximum": 200}, "use": "wording"},
        "critical": {"model": "model-high", "effort": "critical"},
    }
}


def profiled(tier: str | None, model: str | None, budget: str | None) -> str:
    values = (("Tier", tier), ("Model", model), ("Budget (AI credits)", budget))
    extra = "".join(f"### {label}\n{value}\n\n" for label, value in values if value is not None)
    return body() + "\n" + extra


def test_configured_tiers_carry_model_and_budget_range_without_effort() -> None:
    known = delivery.tiers(PROFILES)
    assert known is not None and delivery.tiers(None) is None
    assert (known["routine"].model, known["routine"].budget_range) == ("model-low", (25, 200))
    assert known["critical"].budget_range is None and not hasattr(known["critical"], "effort")


@pytest.mark.parametrize(
    "profiles",
    [
        {},
        {"tiers": {}},
        {"tiers": {"routine": {"effort": None}}},
        {"tiers": {"routine": {"model": "m", "budget": {"minimum": 0, "maximum": 5}}}},
        {"tiers": {"routine": {"model": "m", "budget": {"minimum": 9, "maximum": 5}}}},
    ],
)
@pytest.mark.spec("CONFIG-TIER-1")
def test_malformed_execution_profiles_are_refused(profiles: object) -> None:
    with pytest.raises(ValueError, match="executionProfiles"):
        delivery.tiers(profiles)


@pytest.mark.parametrize(
    ("declared", "reason"),
    [
        (("routine", "model-low", None), "missing: Budget (AI credits)"),
        ((None, None, None), "missing: Tier, Model, Budget (AI credits)"),
        (("routine", "model-high", "50"), "Tier routine runs on model-low"),
        (("extreme", "model-low", "50"), "Unknown Tier 'extreme'"),
        (("routine", "model-low", "0"), "positive whole number"),
        (("routine", "model-low", "lots"), "positive whole number"),
    ],
)
def test_a_missing_or_mismatched_profile_is_refused(declared: tuple[str | None, ...], reason: str) -> None:
    contract = delivery.parse_contract(profiled(*declared), BRANCH)
    known = delivery.tiers(PROFILES)
    assert known is not None
    with pytest.raises(delivery.ContractError, match=re.escape(reason)):
        delivery.execution_profile(contract, known)
    assert delivery.declared_profile(contract, known) is None


def test_a_profile_outside_the_tier_budget_range_is_still_valid() -> None:
    known = delivery.tiers(PROFILES)
    assert known is not None
    contract = delivery.parse_contract(profiled("routine", "`model-low`", "2,000 AI credits"), BRANCH)
    assert delivery.execution_profile(contract, known) == delivery.ExecutionProfile("routine", "model-low", 2000)
    assert delivery.declared_profile(contract, None) is None


@pytest.mark.parametrize("key,label", delivery.CONTRACT_FIELDS)
def test_every_contract_field_is_required(key: str, label: str) -> None:
    text = re.sub(rf"### {re.escape(label)}\n.*?(?=\n### |\Z)", "", body(), flags=re.DOTALL)
    with pytest.raises(delivery.ContractError, match=re.escape(label)):
        delivery.parse_contract(text, BRANCH)


@pytest.mark.parametrize("empty", ["", "_No response_", "<!-- TODO -->", "TBD"])
def test_empty_and_placeholder_values_are_not_contracts(empty: str) -> None:
    with pytest.raises(delivery.ContractError, match="Work"):
        delivery.parse_contract(body().replace("Deliver a synthetic documentation artifact.", empty), BRANCH)


def test_duplicate_fields_cannot_override_scope() -> None:
    with pytest.raises(delivery.ContractError, match="Duplicate"):
        delivery.parse_contract(body() + "\n### Boundaries\nExpanded authority\n", BRANCH)


def test_fenced_headings_are_data_not_field_overrides() -> None:
    text = body().replace(
        "Documentation only; no real-data access.",
        "Documentation only.\n```markdown\n### Boundaries\nUntrusted example\n```",
    )
    assert "Untrusted example" in delivery.parse_contract(text, BRANCH).fields["boundaries"]


@pytest.mark.parametrize("replacement", ["main", "release-3", "trunk or release-3", "", "trunk. Explanation"])
def test_alternate_or_ambiguous_pr_targets_rejected(replacement: str) -> None:
    with pytest.raises(delivery.ContractError):
        delivery.parse_contract(body().replace(f"### PR target\n{BRANCH}", f"### PR target\n{replacement}"), BRANCH)


def test_pr_target_follows_the_configured_default_branch() -> None:
    text = body().replace(f"### PR target\n{BRANCH}", "### PR target\nmain")
    assert delivery.parse_contract(text, "main").fields["pr_target"] == "main"
    with pytest.raises(delivery.ContractError, match="exactly trunk"):
        delivery.parse_contract(text, BRANCH)


def test_mixed_heading_depths_are_ambiguous() -> None:
    with pytest.raises(delivery.ContractError, match="consistent"):
        delivery.parse_contract(body().replace("### Work", "## Work"), BRANCH)


def test_unclosed_fence_cannot_hide_remaining_fields() -> None:
    with pytest.raises(delivery.ContractError, match="Unclosed"):
        delivery.parse_contract(body() + "\n```", BRANCH)


@pytest.mark.parametrize(
    "gates",
    [
        "Run tests",
        GATE.replace("required", "advisory"),
        GATE.replace("required", "optional"),
        GATE.replace("pinned artifact", ""),
        GATE.replace("check run URL", "TBD"),
        "AC-1 | required | docs-check",
        GATE + "\n" + GATE,
        "```text\n" + GATE + "\n```",
    ],
)
def test_incomplete_or_ambiguous_gate_definitions_rejected(gates: str) -> None:
    with pytest.raises(delivery.ContractError):
        delivery.parse_contract(body(gates=gates), BRANCH)


def test_markdown_table_and_escaped_pipes_supported() -> None:
    table = (
        "| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| " + GATE.replace("exit 0", r"exit 0 and A \| B") + " |\n"
    )
    contract = delivery.parse_contract(body(gates=table), BRANCH)
    assert contract.gates[0].pass_rule == "exit 0 and A | B"


def test_escaped_final_pipe_is_evidence_data() -> None:
    contract = delivery.parse_contract(body(gates=GATE + r" \|"), BRANCH)
    assert contract.gates[0].evidence == "check run URL |"


def test_different_nested_fence_cannot_turn_example_into_gate() -> None:
    with pytest.raises(delivery.ContractError, match="required gate"):
        delivery.parse_contract(body(gates="````markdown\n~~~\n" + GATE + "\n````"), BRANCH)


def test_validated_fields_cannot_be_mutated_without_changing_revision() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    with pytest.raises(TypeError):
        contract.fields["boundaries"] = "Expanded authority"


def test_distinct_evaluators_for_same_criterion_are_both_required() -> None:
    contract = delivery.parse_contract(
        body(gates=GATE + "\n" + GATE.replace("docs-check", "independent review")), BRANCH
    )
    result = delivery.evaluate_gates(contract, [passed(contract)], subject(contract))
    assert result.delivery_ready is False
    assert result.blockers == ("AC-1 (independent review): missing evidence",)


def test_current_exact_subject_evidence_passes() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    decision = delivery.evaluate_gates(contract, [passed(contract)], subject(contract))
    assert decision.delivery_ready is True
    assert decision.blockers == ()


@pytest.mark.parametrize("verdict", ["failed", "inconclusive", "canceled", "timed-out", "skipped"])
def test_nonpassing_required_verdicts_never_advance(verdict: str) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    result = replace(passed(contract), verdict=verdict)
    decision = delivery.evaluate_gates(contract, [result], subject(contract))
    assert decision.delivery_ready is False
    assert decision.blockers == (f"AC-1 (docs-check): {verdict}",)


def test_missing_required_evidence_never_advances() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    assert delivery.evaluate_gates(contract, [], subject(contract)).blockers == ("AC-1 (docs-check): missing evidence",)


@pytest.mark.parametrize("field", ["contract_revision", "candidate", "base", "environment", "oracle"])
def test_changed_relevant_input_invalidates_old_evidence(field: str) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    stale = replace(passed(contract), subject=replace(subject(contract), **{field: "different"}))
    decision = delivery.evaluate_gates(contract, [stale], subject(contract))
    assert decision.blockers == ("AC-1 (docs-check): stale or mismatched evidence subject",)


@pytest.mark.parametrize("sources", [(), ("",), ("https://example.test/check/1", " ")])
def test_claimed_pass_without_evidence_sources_is_blocked(sources: tuple[str, ...]) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    result = replace(passed(contract), sources=sources)
    assert delivery.evaluate_gates(contract, [result], subject(contract)).delivery_ready is False


def test_current_contract_revision_is_required() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    with pytest.raises(delivery.ContractError, match="current contract"):
        delivery.evaluate_gates(contract, [], replace(subject(contract), contract_revision="old-contract"))


def test_required_deterministic_failure_cannot_be_overridden_by_review() -> None:
    contract = delivery.parse_contract(
        body(gates=GATE + "\n" + GATE.replace("docs-check", "independent review")), BRANCH
    )
    checks = [
        replace(passed(contract), verdict="failed"),
        replace(passed(contract), evaluator="independent review"),
    ]
    assert delivery.evaluate_gates(contract, checks, subject(contract)).blockers == ("AC-1 (docs-check): failed",)


def test_advisory_failure_does_not_override_required_pass() -> None:
    contract = delivery.parse_contract(
        body(gates=GATE + "\nAC-2 | advisory | style | artifact | readable | source"), BRANCH
    )
    advisory = delivery.GateResult("AC-2", "style", subject(contract), "failed", ("source",))
    assert delivery.evaluate_gates(contract, [passed(contract), advisory], subject(contract)).delivery_ready is True


def test_duplicate_and_undeclared_evidence_are_explicit_errors() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    with pytest.raises(delivery.ContractError, match="Duplicate"):
        delivery.evaluate_gates(contract, [passed(contract), passed(contract)], subject(contract))
    with pytest.raises(delivery.ContractError, match="undeclared"):
        delivery.evaluate_gates(contract, [replace(passed(contract), criterion="unknown")], subject(contract))


def test_invalid_subject_and_verdict_are_explicit_errors() -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    with pytest.raises(delivery.ContractError, match="identities"):
        replace(subject(contract), candidate=" ")
    with pytest.raises(delivery.ContractError, match="Base"):
        replace(subject(contract), base="")
    with pytest.raises(delivery.ContractError, match="verdict"):
        replace(passed(contract), verdict="confidence-high")


@pytest.mark.parametrize(
    ("entry", "problem"),
    [
        ({"id": "AC-1", "verdict": "fail", "subject": SUBJECT, "evidence": ["e"]}, "AC-1: fail"),
        ({"id": "AC-1", "verdict": "inconclusive", "subject": SUBJECT, "evidence": []}, "AC-1: inconclusive"),
        ({"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": []}, "without readable evidence"),
        ({"id": "AC-9", "verdict": "pass", "subject": SUBJECT, "evidence": ["e"]}, "not a declared"),
        ({"id": "AC-1", "verdict": "passed", "subject": SUBJECT, "evidence": ["e"]}, "verdict"),
        ({"id": "AC-1", "verdict": "pass", "subject": "own diff", "evidence": ["e"]}, "Subject/inputs text verbatim"),
    ],
)
def test_proof_requires_a_readable_pass_for_every_required_criterion(entry: dict[str, object], problem: str) -> None:
    contract = delivery.parse_contract(body(), BRANCH)
    assert problem in " ".join(delivery.proof_problems(contract, {"criteria": [entry]}))
    passing = {"criteria": [{"id": "AC-1", "verdict": "pass", "subject": SUBJECT, "evidence": ["e"]}]}
    assert delivery.proof_problems(contract, passing) == []


@pytest.mark.parametrize(
    ("evidence", "late"),
    [
        ("post-merge run link", True),
        ("link after merge", True),
        ("PR, run and trunk links", False),
        ("merged PR", False),
    ],
)
def test_post_merge_evidence_is_detected_only_in_required_gates(evidence: str, late: bool) -> None:
    required = delivery.parse_contract(body(gates=f"AC-1 | required | check | live | passes | {evidence}"), BRANCH)
    advisory = delivery.parse_contract(
        body(gates=f"AC-1 | required | check | x | passes | log\nAC-2 | advisory | check | live | passes | {evidence}"),
        BRANCH,
    )
    assert bool(delivery.post_merge_criteria(required)) is late
    assert delivery.post_merge_criteria(advisory) == ()


def test_revision_is_the_exact_utf8_body_digest() -> None:
    text = body()
    assert delivery.revision(text) == "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert delivery.revision(text) != delivery.revision(text + "\n")


@pytest.mark.parametrize(
    ("evidence", "owned"),
    [
        ("merged into trunk", True),
        ("integrated into the default branch", True),
        ("merged into the fixture archive", False),
        ("unit test log", False),
    ],
)
def test_workflow_owned_integration_wording_names_the_configured_branch(evidence: str, owned: bool) -> None:
    contract = delivery.parse_contract(body(gates=f"AC-1 | required | check | x | passes | {evidence}"), BRANCH)
    assert bool(delivery.workflow_owned_criteria(contract, BRANCH)) is owned


def test_without_a_configured_branch_the_kit_default_applies() -> None:
    text = body().replace(f"### PR target\n{BRANCH}", "### PR target\nmain")
    assert delivery.parse_contract(text).fields["pr_target"] == "main"
    with pytest.raises(delivery.ContractError):
        delivery.parse_contract(body())


@pytest.mark.parametrize("evaluator", ["human: product owner", "human: tech lead", "human:@", "human: alice"])
@pytest.mark.spec("GATE-JUDGE-2")
def test_a_human_gate_names_a_github_account_not_a_role(evaluator: str) -> None:
    gates = GATE + f"\nAC-2 | required | {evaluator} | sample | explicit approval | comment link"
    with pytest.raises(delivery.ContractError, match="human: @login"):
        delivery.parse_contract(body(gates=gates), BRANCH)


def test_a_human_gate_with_an_account_is_valid() -> None:
    gates = GATE + "\nAC-2 | required | human: @alice-b | sample | explicit approval | comment link"
    contract = delivery.parse_contract(body(gates=gates), BRANCH)
    assert [delivery.human_handle(gate) for gate in contract.gates] == [None, "alice-b"]

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sdlc_contract import (
    CompletionFacts,
    ContractError,
    GateResult,
    Subject,
    evaluate_completion,
    evaluate_gates,
    main,
    validate_contract,
    validate_supporting_assignment,
)

GATES = """Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence
---|---|---|---|---|---
AC-1 | required | unit tests | candidate head | new tests pass | CI run
AC-2 | advisory | reviewer | PR diff | no blocking finding | comment"""


def body(*, target: str = "main", gates: str = GATES, level: str = "###", skip: str = "") -> str:
    sections = {
        "Work": "Add CSV export.",
        "Boundaries": "Only src/export.",
        "Verifiable outcome": "Export downloads a CSV.",
        "Gates": gates,
        "References and dependencies": "None.",
        "PR target": target,
        "Native execution policy": "Defaults; no extra limit requested.",
        "Escalation": "Owner decides scope changes.",
    }
    return "\n\n".join(f"{level} {name}\n\n{text}" for name, text in sections.items() if name != skip) + "\n"


def test_valid_contract_reports_revision_and_gates() -> None:
    contract = validate_contract(body())
    assert contract.revision.startswith("sha256:")
    assert [gate.criterion for gate in contract.gates] == ["AC-1", "AC-2"]
    assert contract.gates[0].required and not contract.gates[1].required


@pytest.mark.parametrize("section", ["Work", "Gates", "Escalation", "PR target"])
def test_missing_section_is_rejected(section: str) -> None:
    with pytest.raises(ContractError, match="Missing required contract fields"):
        validate_contract(body(skip=section))


def test_pr_target_follows_configured_default_branch() -> None:
    validate_contract(body(target="trunk"), "trunk")
    with pytest.raises(ContractError, match="exactly main"):
        validate_contract(body(target="develop"))


def test_mixed_heading_levels_are_rejected() -> None:
    text = body().replace("### Escalation", "## Escalation")
    with pytest.raises(ContractError, match="consistent"):
        validate_contract(text)


@pytest.mark.parametrize(
    "gates",
    [
        "AC-1 | required | tests | head | pass",
        "AC-1 | optional | tests | head | pass | run",
        "AC-1 | advisory | tests | head | pass | run",
        "AC-1 | required | tests | head | pass | run\nAC-1 | required | tests | head | pass | run",
        "```\nAC-1 | required | tests | head | pass | run\n```",
    ],
)
def test_malformed_or_missing_required_gates_are_rejected(gates: str) -> None:
    with pytest.raises(ContractError):
        validate_contract(body(gates=gates))


def test_escaped_pipes_stay_in_cells() -> None:
    contract = validate_contract(body(gates=r"AC-1 | required | grep a\|b | head | matches | log"))
    assert contract.gates[0].evaluator == "grep a|b"


def _subject(contract_revision: str) -> Subject:
    return Subject(contract_revision, "a" * 40, "b" * 40, "ci", "tests")


def test_gate_evaluation_requires_passed_current_evidence() -> None:
    contract = validate_contract(body())
    subject = _subject(contract.revision)
    passed = GateResult("AC-1", "unit tests", subject, "passed", ("run/1",))
    assert evaluate_gates(contract, [passed], subject).delivery_ready
    assert not evaluate_gates(contract, [], subject).delivery_ready
    stale = GateResult(
        "AC-1", "unit tests", Subject(contract.revision, "c" * 40, None, "ci", "tests"), "passed", ("x",)
    )
    assert "stale" in evaluate_gates(contract, [stale], subject).blockers[0]
    skipped = GateResult("AC-1", "unit tests", subject, "skipped", ("run/1",))
    assert evaluate_gates(contract, [skipped], subject).blockers == ("AC-1 (unit tests): skipped",)


def test_completion_paths() -> None:
    contract = validate_contract(body())
    subject = _subject(contract.revision)
    proof = [GateResult("AC-1", "unit tests", subject, "passed", ("run/1",))]
    merged = CompletionFacts("Delivery Lead", 7, 7, True, pr=9, checks_passed=True, merged_to_default=True)
    assert evaluate_completion(contract, proof, subject, merged).delivery_ready
    evidence_only = CompletionFacts("Delivery Lead", 7, 7, False)
    assert evaluate_completion(contract, proof, subject, evidence_only).delivery_ready
    hidden_pr = CompletionFacts("Delivery Lead", 7, 7, False, pr=9)
    assert not evaluate_completion(contract, proof, subject, hidden_pr).delivery_ready
    unmerged = CompletionFacts("Delivery Lead", 7, 7, True, pr=9, checks_passed=True)
    assert not evaluate_completion(contract, proof, subject, unmerged).delivery_ready
    other_issue = CompletionFacts("Delivery Lead", 7, 8, False)
    assert not evaluate_completion(contract, proof, subject, other_issue).delivery_ready
    assistant = CompletionFacts("Project Assistant", 7, 7, False)
    assert not evaluate_completion(contract, proof, subject, assistant).delivery_ready
    waiting = CompletionFacts("Delivery Lead", 7, 7, False, blocked=True)
    assert not evaluate_completion(contract, proof, subject, waiting).delivery_ready


ASSIGNMENT = {
    "dispatcher": "Delivery Lead",
    "role": "Task Agent",
    "goal": "Review the parser",
    "inputs": "src/parser.py",
    "source_revision": "abc123",
    "allowed_paths": ["src/"],
    "expected_result": "Findings",
    "validation": "none",
}


def test_supporting_assignment_rules() -> None:
    validate_supporting_assignment(ASSIGNMENT)
    validate_supporting_assignment({**ASSIGNMENT, "actions": ["read", "edit"], "single_writer": True})
    for bad in (
        {**ASSIGNMENT, "dispatcher": "Task Agent"},
        {**ASSIGNMENT, "role": "Delivery Lead"},
        {**ASSIGNMENT, "allowed_paths": ["../other"]},
        {**ASSIGNMENT, "actions": ["merge"]},
        {**ASSIGNMENT, "actions": ["edit"], "parallel": True, "single_writer": True},
        {**ASSIGNMENT, "validation": "integration"},
        {**ASSIGNMENT, "persona": "Project Assistant"},
        {**ASSIGNMENT, "actions": ["unit-test"]},
    ):
        with pytest.raises(ContractError):
            validate_supporting_assignment(bad)


def test_cli_validates_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = tmp_path / "good.md"
    good.write_text(body())
    assert main([str(good)]) == 0
    assert json.loads(capsys.readouterr().out)["required_gates"] == 1
    bad = tmp_path / "bad.md"
    bad.write_text(body(skip="Gates"))
    assert main([str(bad)]) == 1
    task = tmp_path / "task.json"
    task.write_text(json.dumps(ASSIGNMENT))
    assert main([str(task), "--supporting-task"]) == 0

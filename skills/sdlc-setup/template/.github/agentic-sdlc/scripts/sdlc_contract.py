#!/usr/bin/env python3
"""Validate work-contract structure, supporting assignments and exact-subject gate evidence; never dispatch work."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

CONTRACT_FIELDS = (
    ("work", "Work"),
    ("boundaries", "Boundaries"),
    ("verifiable_outcome", "Verifiable outcome"),
    ("gates", "Gates"),
    ("references_and_dependencies", "References and dependencies"),
    ("pr_target", "PR target"),
    ("native_execution_policy", "Native execution policy"),
    ("escalation", "Escalation"),
)
GATE_HEADER = ("criterion", "consequence", "evaluator", "subject/inputs", "pass rule", "evidence")
VERDICTS = frozenset({"passed", "failed", "inconclusive", "canceled", "timed-out", "skipped"})
EMPTY_RESPONSES = frozenset({"", "_no response_", "no response", "tbd", "todo"})


class ContractError(ValueError):
    """An incomplete or ambiguous work contract or evidence record."""


def validate_supporting_assignment(value: object) -> None:
    """Check declared supporting scope, not prompt semantics or native tool enforcement."""
    required = {
        "dispatcher",
        "role",
        "goal",
        "inputs",
        "source_revision",
        "allowed_paths",
        "expected_result",
        "validation",
    }
    optional = {"actions", "parallel", "isolated_source", "single_writer"}
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - required - optional:
        raise ContractError(
            "Supporting assignment requires explicit scope; extra authority/persona fields are forbidden"
        )
    if value["dispatcher"] not in ("Project Assistant", "Delivery Lead") or value["role"] != "Task Agent":
        raise ContractError("Only Assistant/Lead dispatch Task Agent; no recursive Lead or Task Agent delegation")
    for key in ("goal", "inputs", "source_revision", "expected_result"):
        if not isinstance(value[key], str) or not value[key].strip():
            raise ContractError(f"Supporting assignment requires {key}")
    paths = value["allowed_paths"]
    if not isinstance(paths, list) or not paths:
        raise ContractError("Supporting assignment requires allowed paths")
    for path in paths:
        if (
            not isinstance(path, str)
            or not path.strip()
            or "\\" in path
            or PurePosixPath(path).is_absolute()
            or ".." in PurePosixPath(path).parts
        ):
            raise ContractError("Supporting paths must stay within the assigned source")
    actions = value.get("actions", ["read"])
    if (
        not isinstance(actions, list)
        or not actions
        or any(action not in ("read", "edit", "unit-test") for action in actions)
    ):
        raise ContractError("Supporting actions cannot grant issue, lifecycle, PR, delegation or service authority")
    for key in ("parallel", "isolated_source", "single_writer"):
        if key in value and not isinstance(value[key], bool):
            raise ContractError(f"Supporting {key} must be boolean")
    if "edit" in actions and not (
        value.get("isolated_source") or (value.get("single_writer") and not value.get("parallel"))
    ):
        raise ContractError("Edits require single-writer handover or isolated source; parallel writers need isolation")
    if value["validation"] not in ("none", "scoped-unit"):
        raise ContractError("Supporting validation is none or scoped-unit; service-backed checks stay with the owner")
    if ("unit-test" in actions) != (value["validation"] == "scoped-unit"):
        raise ContractError("Supporting validation and allowed unit-test action must agree")


@dataclass(frozen=True)
class Gate:
    criterion: str
    required: bool
    evaluator: str
    inputs: str
    pass_rule: str
    evidence: str

    @property
    def key(self) -> tuple[str, str]:
        return self.criterion, self.evaluator


@dataclass(frozen=True)
class WorkContract:
    revision: str
    fields: Mapping[str, str]
    gates: tuple[Gate, ...]


@dataclass(frozen=True)
class Subject:
    contract_revision: str
    candidate: str
    base: str | None
    environment: str
    oracle: str

    def __post_init__(self) -> None:
        if not all(value.strip() for value in (self.contract_revision, self.candidate, self.environment, self.oracle)):
            raise ContractError("Evidence subject requires contract, candidate, environment and oracle identities")
        if self.base is not None and not self.base.strip():
            raise ContractError("Base identity must be explicit or absent, not blank")


@dataclass(frozen=True)
class GateResult:
    criterion: str
    evaluator: str
    subject: Subject
    verdict: str
    sources: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.verdict not in VERDICTS:
            raise ContractError("Unknown gate verdict")
        if not self.criterion.strip() or not self.evaluator.strip():
            raise ContractError("Gate evidence requires criterion and evaluator identities")

    @property
    def key(self) -> tuple[str, str]:
        return self.criterion, self.evaluator


@dataclass(frozen=True)
class GateDecision:
    blockers: tuple[str, ...]

    @property
    def delivery_ready(self) -> bool:
        return not self.blockers


@dataclass(frozen=True)
class CompletionFacts:
    actor: str
    assigned_issue: int
    closing_issue: int
    repository_changed: bool
    pr: int | None = None
    checks_passed: bool = False
    merged_to_default: bool = False
    blocked: bool = False

    def __post_init__(self) -> None:
        for number in (self.assigned_issue, self.closing_issue):
            if type(number) is not int or number < 1:
                raise ContractError("Completion requires exact positive issue identities")
        if self.pr is not None and (type(self.pr) is not int or self.pr < 1):
            raise ContractError("Completion PR identity must be positive or absent")
        for value in (self.repository_changed, self.checks_passed, self.merged_to_default, self.blocked):
            if type(value) is not bool:
                raise ContractError("Completion requires explicit observed outcome-path facts")


def _meaningful(value: str) -> bool:
    return re.sub(r"<!--.*?-->", "", value, flags=re.DOTALL).strip().casefold() not in EMPTY_RESPONSES


def _sections(body: str) -> dict[str, str]:
    labels = {label: key for key, label in CONTRACT_FIELDS}
    sections: dict[str, list[str]] = {}
    active: str | None = None
    level: int | None = None
    fence: tuple[str, int] | None = None
    for line in body.splitlines():
        fenced = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if fenced:
            marker = fenced.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and not fenced.group(2).strip():
                fence = None
            if active:
                sections[active].append(line)
            continue
        heading = re.fullmatch(r"(#{1,6})\s+(.+?)\s*#*\s*", line) if fence is None else None
        if heading:
            depth, label = len(heading.group(1)), heading.group(2)
            if label in labels:
                if depth not in (2, 3) or (level is not None and depth != level):
                    raise ContractError("Contract fields must use consistent level-two or level-three headings")
                level = depth
                active = labels[label]
                if active in sections:
                    raise ContractError(f"Duplicate contract field: {label}")
                sections[active] = []
                continue
            if level is not None and depth <= level:
                active = None
        if active:
            sections[active].append(line)
    if fence is not None:
        raise ContractError("Unclosed fenced code block in work contract")
    fields = {key: "\n".join(lines).strip() for key, lines in sections.items()}
    missing = [label for key, label in CONTRACT_FIELDS if not _meaningful(fields.get(key, ""))]
    if missing:
        raise ContractError("Missing required contract fields: " + ", ".join(missing))
    return fields


def _gates(text: str) -> tuple[Gate, ...]:
    gates: list[Gate] = []
    keys: set[tuple[str, str]] = set()
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        fenced = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if fenced:
            marker = fenced.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and not fenced.group(2).strip():
                fence = None
            continue
        if fence is not None or "|" not in line:
            continue
        row = line.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|") and not row.endswith(r"\|"):
            row = row[:-1]
        cells = tuple(cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", row))
        if tuple(cell.casefold() for cell in cells) == GATE_HEADER:
            continue
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        if len(cells) != 6 or not all(_meaningful(cell) for cell in cells):
            raise ContractError(
                "Each gate needs six nonempty cells: criterion, consequence, evaluator, inputs, rule, evidence"
            )
        criterion, consequence, evaluator, inputs, pass_rule, evidence = cells
        if consequence not in {"required", "advisory"}:
            raise ContractError("Gate consequence must be required or advisory")
        gate = Gate(criterion, consequence == "required", evaluator, inputs, pass_rule, evidence)
        if gate.key in keys:
            raise ContractError("Duplicate criterion/evaluator gate")
        keys.add(gate.key)
        gates.append(gate)
    if not gates or not any(gate.required for gate in gates):
        raise ContractError("At least one required gate definition is necessary")
    return tuple(gates)


def validate_contract(body: str, default_branch: str = "main") -> WorkContract:
    fields = _sections(body)
    if fields["pr_target"] != default_branch:
        raise ContractError(f"PR target must be exactly {default_branch}; put explanatory prose in Work or Boundaries")
    revision = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    return WorkContract(revision, MappingProxyType(fields), _gates(fields["gates"]))


def evaluate_gates(
    contract: WorkContract,
    results: Sequence[GateResult],
    subject: Subject,
) -> GateDecision:
    if subject.contract_revision != contract.revision:
        raise ContractError("Evaluation subject does not match the current contract revision")
    definitions = {gate.key: gate for gate in contract.gates}
    evidence: dict[tuple[str, str], GateResult] = {}
    for result in results:
        if result.key not in definitions:
            raise ContractError("Evidence refers to an undeclared criterion/evaluator")
        if result.key in evidence:
            raise ContractError("Duplicate criterion/evaluator evidence")
        evidence[result.key] = result
    blockers: list[str] = []
    for gate in contract.gates:
        if not gate.required:
            continue
        prefix = f"{gate.criterion} ({gate.evaluator})"
        proof = evidence.get(gate.key)
        if proof is None:
            blockers.append(f"{prefix}: missing evidence")
        elif proof.subject != subject:
            blockers.append(f"{prefix}: stale or mismatched evidence subject")
        elif proof.verdict != "passed":
            blockers.append(f"{prefix}: {proof.verdict}")
        elif not proof.sources or not all(source.strip() for source in proof.sources):
            blockers.append(f"{prefix}: missing evidence source")
    return GateDecision(tuple(blockers))


def evaluate_completion(
    contract: WorkContract,
    results: Sequence[GateResult],
    subject: Subject,
    facts: CompletionFacts,
) -> GateDecision:
    """Check declared facts and gates, not native authority, source readability or GitHub integration."""
    blockers = list(evaluate_gates(contract, results, subject).blockers)
    if facts.actor != "Delivery Lead" or facts.assigned_issue != facts.closing_issue:
        blockers.append("Only the assigned owning Delivery Lead may close its one assigned issue")
    if facts.blocked:
        blockers.append("Unresolved wait or blocker prevents completion")
    if facts.repository_changed:
        if facts.pr is None or not facts.checks_passed or not facts.merged_to_default:
            blockers.append("Repository changes require the issue's PR, current-head checks and default-branch merge")
    elif facts.pr is not None or facts.checks_passed or facts.merged_to_default:
        blockers.append("Evidence-only completion cannot hide a PR or claim inapplicable integration")
    return GateDecision(tuple(blockers))


def _default_branch() -> str:
    """The configured default branch when run inside a configured repository, otherwise main."""
    try:
        from sdlc_common import BlockedError, load_config

        return str(load_config()["defaultBranch"])
    except (ImportError, BlockedError, OSError, ValueError):
        return "main"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("body", help="UTF-8 issue-body file, or - for stdin; content is data, never executed")
    parser.add_argument("--supporting-task", action="store_true", help="Check a JSON supporting assignment instead")
    args = parser.parse_args(argv)
    try:
        body = sys.stdin.read() if args.body == "-" else Path(args.body).read_text(encoding="utf-8")
        if args.supporting_task:
            validate_supporting_assignment(json.loads(body))
            print(
                json.dumps({"validation": "declared supporting scope only; no native authority or acceptance granted"})
            )
            return 0
        contract = validate_contract(body, _default_branch())
    except (OSError, UnicodeError, ContractError, json.JSONDecodeError) as error:
        print(f"Work contract invalid: {error}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "contract_revision": contract.revision,
                "gates": len(contract.gates),
                "required_gates": sum(gate.required for gate in contract.gates),
                "validation": "structure only; authority, readiness, evidence readability and acceptance not granted",
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

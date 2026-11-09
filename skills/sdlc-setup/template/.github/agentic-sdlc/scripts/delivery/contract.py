"""Native work-contract parsing, exact revision, criterion gates, proof plans and completion evaluation."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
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
    merged_to_main: bool = False
    blocked: bool = False

    def __post_init__(self) -> None:
        for number in (self.assigned_issue, self.closing_issue):
            if type(number) is not int or number < 1:
                raise ContractError("Completion requires exact positive issue identities")
        if self.pr is not None and (type(self.pr) is not int or self.pr < 1):
            raise ContractError("Completion PR identity must be positive or absent")
        for value in (self.repository_changed, self.checks_passed, self.merged_to_main, self.blocked):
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


def revision(body: str) -> str:
    """Digest of the exact UTF-8 native body, without normalization or an added newline."""
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def kit_default_branch() -> str:
    """The repository kit's default `defaultBranch`, for callers without a loaded configuration."""
    import sdlc_common

    return str(sdlc_common.DEFAULTS["defaultBranch"])


def validate_contract(body: str, default_branch: str | None = None) -> WorkContract:
    """The parsed contract; its PR target must be exactly the configured default branch (the engine always passes
    it; None means the kit default)."""
    default_branch = default_branch if default_branch is not None else kit_default_branch()
    fields = _sections(body)
    if fields["pr_target"] != default_branch:
        raise ContractError(f"PR target must be exactly {default_branch}; put explanatory prose in Work or Boundaries")
    return WorkContract(revision(body), MappingProxyType(fields), _gates(fields["gates"]))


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
        if facts.pr is None or not facts.checks_passed or not facts.merged_to_main:
            blockers.append("Repository changes require the issue's PR, current-head checks and main integration")
    elif facts.pr is not None or facts.checks_passed or facts.merged_to_main:
        blockers.append("Evidence-only completion cannot hide a PR or claim inapplicable integration")
    return GateDecision(tuple(blockers))


REVISION = re.compile(r"sha256:[0-9a-f]{64}")
# Wording that makes a required gate's subject, pass rule or evidence exist only after merge.
POST_MERGE = re.compile(r"\b(post[- ]merge|after (?:the )?merg(?:e|ing)|once merged|after integration)\b", re.I)
WORKFLOW_GATE = r"(?:CI|GitHub Actions|fast[- ]gate|pre[- ]?merge|merge|merged)"
WORKFLOW_EVALUATOR = re.compile(rf"{WORKFLOW_GATE}(?:\s*(?:,|and|/|\+)\s*{WORKFLOW_GATE})*", re.I)
WORKFLOW_PROOF = (
    r"\b(?:fast[- ]gate\s+(?:pass(?:es|ed)?|green|success|runs?|evidence|checks?)"
    r"|(?:CI|GitHub Actions)\s+(?:gate|runs?|checks?|pass(?:es|ed)?|green|success|evidence|logs?|results?)"
    r"|pre[- ]?merge\s+(?:pass(?:es|ed)?|green|success|checks?|gate|run|evidence)"
    r"|(?:PR|pull request|branch|changes?)\s+(?:(?:is|are)\s+)?merged"
    r"|merged\s+(?:to|into)\s+{branch}|merge\s+(?:commit|completed|success)"
    r"|integrated\s+(?:into|to)\s+{branch}|check[- ]runs?)\b"
)


def workflow_proof(default_branch: str) -> re.Pattern[str]:
    """Wording that names workflow CI, premerge or integration into the default branch as task proof."""
    branch = rf"(?:the\s+)?(?:default\s+branch|{re.escape(default_branch)})"
    return re.compile(WORKFLOW_PROOF.replace("{branch}", branch), re.I)


PLAN_FIELDS = ("id", "evaluator", "subject", "pass_rule", "evidence_required")
PROOF_VERDICTS = frozenset({"pass", "fail", "inconclusive"})


def required_criteria(contract: WorkContract) -> tuple[str, ...]:
    return tuple(dict.fromkeys(gate.criterion for gate in contract.gates if gate.required))


def post_merge_criteria(contract: WorkContract) -> tuple[str, ...]:
    """Required criteria whose proof would exist only after merge; a repository-changing contract refuses them."""
    return tuple(
        dict.fromkeys(
            gate.criterion
            for gate in contract.gates
            if gate.required and POST_MERGE.search(" ".join((gate.inputs, gate.pass_rule, gate.evidence)))
        )
    )


def workflow_owned_criteria(contract: WorkContract, default_branch: str | None = None) -> tuple[str, ...]:
    """Required task gates cannot require workflow acceptance before they can be queued."""
    proof = workflow_proof(default_branch if default_branch is not None else kit_default_branch())
    return tuple(
        dict.fromkeys(
            gate.criterion
            for gate in contract.gates
            if gate.required
            and (
                any(
                    WORKFLOW_EVALUATOR.fullmatch(value.strip())
                    for value in (gate.evaluator, gate.inputs, gate.pass_rule, gate.evidence)
                )
                or proof.search(" ".join((gate.evaluator, gate.inputs, gate.pass_rule, gate.evidence)))
            )
        )
    )


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def plan_problems(contract: WorkContract, plan: object) -> list[str]:
    """Why a proof plan does not map every required criterion/evaluator to a subject, pass rule and evidence."""
    if not isinstance(plan, dict) or not isinstance(plan.get("criteria"), list):
        return ["plan needs a criteria list"]
    problems: list[str] = []
    declared = {gate.key for gate in contract.gates}
    seen: set[tuple[str, str]] = set()
    for entry in plan["criteria"]:
        if (
            not isinstance(entry, dict)
            or set(entry) != set(PLAN_FIELDS)
            or not all(_text(entry[k]) for k in PLAN_FIELDS)
        ):
            problems.append(f"criterion entries need exactly nonempty {', '.join(PLAN_FIELDS)}")
            continue
        key = (entry["id"], entry["evaluator"])
        if key not in declared:
            problems.append(f"{key[0]} ({key[1]}) is not a declared criterion/evaluator gate")
        if key in seen:
            problems.append(f"{key[0]} ({key[1]}) is planned twice")
        seen.add(key)
    problems += [
        f"{gate.criterion} ({gate.evaluator}) is required but unplanned"
        for gate in contract.gates
        if gate.required and gate.key not in seen
    ]
    commands = plan.get("commands", [])
    if not isinstance(commands, list) or not all(
        isinstance(item, dict)
        and set(item) == {"command", "deadline", "deadline_source"}
        and all(_text(item[k]) for k in item)
        for item in commands
    ):
        problems.append("commands, when given, need command, deadline and deadline_source for every planned command")
    return problems


def proof_problems(contract: WorkContract, proof: object) -> list[str]:
    """Why proof criteria do not give every required criterion a readable pass for an exact subject."""
    if not isinstance(proof, dict) or not isinstance(proof.get("criteria"), list):
        return ["proof needs a criteria list"]
    problems: list[str] = []
    verdicts: dict[str, str] = {}
    declared = {gate.criterion for gate in contract.gates}
    for entry in proof["criteria"]:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"id", "verdict", "subject", "evidence"}
            or not _text(entry["id"])
            or entry["verdict"] not in PROOF_VERDICTS
            or not _text(entry["subject"])
            or not isinstance(entry["evidence"], list)
        ):
            problems.append("proof entries need id, pass/fail/inconclusive verdict, exact subject and evidence list")
            continue
        if entry["id"] not in declared:
            problems.append(f"{entry['id']} is not a declared criterion")
        elif entry["id"] in verdicts:
            problems.append(f"{entry['id']} has duplicate verdicts")
        elif entry["verdict"] == "pass" and not (entry["evidence"] and all(_text(e) for e in entry["evidence"])):
            problems.append(f"{entry['id']}: pass without readable evidence")
            verdicts[entry["id"]] = "inconclusive"
        else:
            verdicts[entry["id"]] = entry["verdict"]
    for criterion in required_criteria(contract):
        if verdicts.get(criterion) != "pass":
            problems.append(f"{criterion}: {verdicts.get(criterion, 'missing')}")
    return problems

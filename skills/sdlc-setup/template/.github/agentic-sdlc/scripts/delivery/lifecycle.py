"""States, checkpoint records, state derivation and effect execution shared by the role CLIs and the queue step."""

from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qsl, urlsplit

from delivery.contract import (
    REVISION,
    ContractError,
    WorkContract,
    plan_problems,
    post_merge_criteria,
    proof_problems,
    required_criteria,
    revision,
    validate_contract,
    workflow_owned_criteria,
)
from delivery.github import (
    COMPLETED,
    LANES,
    MERGING,
    NEEDS_INPUT,
    NOT_READY,
    READY,
    RUNNING,
    Comment,
    GhClient,
    GitHub,
    GitRepo,
    Issue,
    Job,
    Pull,
    Repo,
    Run,
    Runner,
    Settings,
    Status,
    UnavailableError,
    load_settings,
    remote_matches,
    utc_now,
)

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from sdlc_common import Workflow

MARKER = "<!-- agentic-sdlc-delivery:v1 -->"
KINDS = frozenset(
    {
        "validation",
        "approval",
        "dispatch",
        "acknowledgement",
        "amendment",
        "proof-plan",
        "proof",
        "pause",
        "answer",
        "shelve",
        "withdraw",
        "queue",
        "release",
        "acceptance",
        "report",
        "ack",
    }
)
ACTORS = frozenset({"lead", "assistant", "workflow"})
PHASES = ("none", "queued", "ci", "premerge", "finalizing")
# Terminal laneless state of an issue closed as duplicate or not planned with no item in the configured Project.
CLOSED_NOT_DELIVERED = "Closed, not delivered"
UNDELIVERED_REASONS = frozenset({"duplicate", "not_planned"})
REPORT_FLAGS = ("pause-unreported", "completion-unreported")
DISPATCH_WAIT_SECONDS = 46
DISPATCH_POLL_SECONDS = 1
SHA = re.compile(r"[0-9a-f]{40}")
# The commands each role may be offered, by lane, when the observed state is consistent.
ROLE_COMMANDS: dict[str, dict[str, tuple[str, ...]]] = {
    "lead": {
        NOT_READY: ("status",),
        READY: ("status", "start"),
        RUNNING: ("status", "proof-plan", "queue", "pause", "complete"),
        NEEDS_INPUT: ("status", "resume"),
        MERGING: ("status", "pause", "watch"),
        COMPLETED: ("status",),
    },
    "assistant": {
        NOT_READY: ("status", "validate", "approve", "amend"),
        READY: ("status", "validate", "dispatch", "withdraw"),
        RUNNING: ("status",),
        NEEDS_INPUT: ("status", "validate", "amend", "shelve"),
        MERGING: ("status",),
        COMPLETED: ("status",),
    },
}
COMMAND_KIND = {
    "acknowledgement": "start",
    "approval": "approve",
    "queue": "queue",
    "pause": "pause",
    "answer": "resume",
    "shelve": "shelve",
    "withdraw": "withdraw",
    "release": "release",
}
COMMAND_ROLE = {
    "start": "lead",
    "queue": "lead",
    "pause": "lead",
    "resume": "lead",
    "complete": "lead",
    "approve": "assistant",
    "shelve": "assistant",
    "withdraw": "assistant",
    "amend": "assistant",
    "release": "workflow",
    "merge": "workflow",
}


class RefusalError(Exception):
    def __init__(self, code: str, reason: str, *, retryable: bool = False) -> None:
        super().__init__(reason)
        self.code = code
        self.reason = reason
        self.retryable = retryable


class PartialWriteError(Exception):
    """Some ordered writes happened, or a read failed; the same operation must be retried to finish."""

    def __init__(self, reason: str, remaining: list[str], changed: bool) -> None:
        super().__init__(reason)
        self.reason = reason
        self.remaining = remaining
        self.changed = changed


def compact(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class Record:
    id: int
    url: str
    author: str
    data: dict[str, Any]

    @property
    def kind(self) -> str:
        return str(self.data["kind"])

    @property
    def operation(self) -> str:
        return str(self.data["operation"])

    @property
    def source(self) -> str:
        return str(self.data["from"])

    @property
    def target(self) -> str:
        return str(self.data["to"])

    @property
    def contract(self) -> str:
        return str(self.data["contract"])

    def ext(self, key: str) -> Any:
        return self.data.get(key)


def format_record(data: dict[str, Any]) -> str:
    return f"{MARKER}\n```json\n{compact(data)}\n```\n"


def _strings(value: object, *, nullable: bool = False) -> bool:
    return (nullable and value is None) or (isinstance(value, str) and bool(value.strip()))


def chat_target(link: str, *, message: bool = False) -> tuple[str, str, tuple[tuple[str, str], ...]] | None:
    """A native chat link's identity (host, path and query fields, including a nested `chat` selector), apart
    from the `message` field of a message reference; None for anything else. `message` requires that field."""
    try:
        parsed = urlsplit(link)
        pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    fields = dict(pairs)
    if (
        parsed.scheme != "agent-host-session"
        or not parsed.netloc
        or parsed.fragment
        or any(character.isspace() for character in link)
        or len(fields) != len(pairs)
        or any(not value for value in fields.values())
        or ("message" in fields) != message
    ):
        return None
    return parsed.netloc, parsed.path, tuple(sorted((key, value) for key, value in pairs if key != "message"))


def assistant_message(link: object, assistant: object) -> bool:
    """Whether `link` references a message (`message=<id>`) in exactly the `assistant` chat."""
    if not isinstance(link, str) or not isinstance(assistant, str):
        return False
    target = chat_target(link, message=True)
    return target is not None and target == chat_target(assistant)


def _require(condition: object) -> None:
    if not condition:
        raise ValueError("required record field is missing or invalid")


def _check_extension(data: dict[str, Any]) -> None:
    kind = data["kind"]
    if kind == "acknowledgement":
        ack = data["acknowledgement"]
        _require(
            isinstance(ack, dict) and REVISION.fullmatch(str(ack.get("revision"))) and _strings(ack.get("assignment"))
        )
    elif kind == "approval":
        approval = data["approval"]
        _require(isinstance(approval, dict) and REVISION.fullmatch(str(approval.get("revision"))))
        _require(approval.get("decision") == "approved" and _strings(approval.get("source")))
        _require(approval.get("authority") in {"human", "delegated-assistant"})
        _require(_strings(approval.get("delegation"), nullable=approval["authority"] == "human"))
    elif kind == "amendment":
        _require(REVISION.fullmatch(str(data["previous_contract"])))
        approval = data["approval"]
        _require(isinstance(approval, dict) and _strings(approval.get("new")))
        _require(_strings(approval.get("previous"), nullable=True))
        _require(isinstance(data["affected"], list))
    elif kind == "proof-plan":
        _require(isinstance(data["criteria"], list) and isinstance(data["commands"], list))
    elif kind == "proof":
        _require(_strings(data["plan"]) and isinstance(data["criteria"], list))
        proof = data["proof"]
        _require(isinstance(proof, dict) and set(proof) == {"base", "tip", "diff"})
    elif kind == "pause":
        _require(_strings(data["reason"]) and _strings(data["next_actor"]))
    elif kind == "answer":
        answer = data["answer"]
        _require(isinstance(answer, dict) and REVISION.fullmatch(str(answer.get("revision"))))
        _require(_strings(answer.get("source"), nullable=True))
    elif kind == "report":
        report = data["report"]
        _require(data["actor"] == "lead" and isinstance(report, dict) and _strings(report.get("event")))
        _require(report.get("flag") in REPORT_FLAGS)
        _require(assistant_message(report.get("message"), report.get("assistant")))
    elif kind == "ack":
        ack = data["ack"]
        _require(data["actor"] == "assistant" and isinstance(ack, dict) and ack.get("flag") in REPORT_FLAGS)
        _require(_strings(ack.get("event")) and _strings(ack.get("source")))
    elif kind == "shelve":
        shelve = data["shelve"]
        _require(isinstance(shelve, dict) and _strings(shelve.get("source")))
    elif kind == "withdraw":
        withdraw = data["withdraw"]
        _require(isinstance(withdraw, dict) and _strings(withdraw.get("source")))
        _require(_strings(withdraw.get("approval"), nullable=True))
    elif kind in {"queue", "release", "acceptance"}:
        _require(kind == "acceptance" or isinstance(data["pr"], int))
        if kind == "queue":
            _require(_strings(data["queued_at"]) and _strings(data["proof"]))
        if kind == "release":
            refusal = data["refusal"]
            _require(isinstance(refusal, dict) and _strings(refusal.get("code")))
        if kind == "acceptance":
            _require(isinstance(data["criteria"], list))
    elif kind == "dispatch":
        dispatch = data["dispatch"]
        _require(isinstance(dispatch, dict) and dispatch.get("phase") in {"reservation", "receipt"})
        _require(REVISION.fullmatch(str(dispatch.get("revision"))))
        if "assistant" in dispatch:
            _require(isinstance(dispatch["assistant"], str) and chat_target(dispatch["assistant"]) is not None)
        if dispatch["phase"] == "receipt":
            binding = dispatch.get("binding")
            _require(
                isinstance(binding, dict) and _strings(binding.get("branch")) and _strings(binding.get("worktree"))
            )
    elif kind == "validation":
        validation = data["validation"]
        _require(isinstance(validation, dict) and REVISION.fullmatch(str(validation.get("revision"))))


def check_record(data: object, issue: int) -> dict[str, Any]:
    """The record if it has the exact common fields and its kind's extension fields; ValueError otherwise."""
    if not isinstance(data, dict):
        raise ValueError("malformed delivery record: not an object")
    try:
        _require(data.get("schema") == 1 and data.get("kind") in KINDS and data.get("issue") == issue)
        uuid.UUID(str(data.get("operation")))
        _require(data.get("actor") in ACTORS and _strings(data.get("owner"), nullable=True))
        _require(REVISION.fullmatch(str(data.get("contract"))))
        _require(data.get("from") in LANES and data.get("to") in LANES)
        subject = data.get("subject")
        _require(
            subject is None
            or (
                isinstance(subject, dict)
                and set(subject) == {"head", "diff", "plan"}
                and (subject["head"] is None or SHA.fullmatch(str(subject["head"])) is not None)
                and (subject["diff"] is None or REVISION.fullmatch(str(subject["diff"])) is not None)
            )
        )
        evidence = data.get("evidence")
        _require(isinstance(evidence, list) and all(_strings(item) for item in evidence))
        _require(_strings(data.get("reason"), nullable=True))
        _check_extension(data)
    except (ValueError, TypeError, KeyError) as error:
        raise ValueError(f"malformed delivery record: {error}") from error
    return data


def parse_record(comment: Comment, issue: int, trusted: frozenset[str]) -> Record | None:
    """None for an ordinary comment; ValueError for a marked comment that is not an exact trusted record."""
    if not comment.body.startswith(MARKER):
        return None
    match = re.fullmatch(re.escape(MARKER) + r"\n```json\n(.*)\n```\n?", comment.body, re.DOTALL)
    if match is None or comment.author not in trusted:
        raise ValueError("marked comment is not an exact trusted delivery record")
    try:
        data = json.loads(match[1])
    except json.JSONDecodeError as error:
        raise ValueError("delivery record JSON is unreadable") from error
    return Record(comment.id, comment.url, comment.author, check_record(data, issue))


def new_record(
    kind: str,
    *,
    issue: int,
    actor: str,
    owner: str | None,
    contract: str,
    source: str,
    target: str,
    operation: str,
    subject: dict[str, Any] | None = None,
    evidence: list[str] | None = None,
    reason: str | None = None,
    **extension: Any,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "operation": operation,
        "kind": kind,
        "issue": issue,
        "actor": actor,
        "owner": owner,
        "contract": contract,
        "from": source,
        "to": target,
        "subject": subject,
        "evidence": evidence or [],
        "reason": reason,
        **extension,
    }
    return check_record(data, issue)


def result(
    command: str,
    issue: int,
    *,
    ok: bool = True,
    operation: str | None = None,
    state: str | None = None,
    phase: str = "none",
    changed: bool = False,
    allowed: list[str] | tuple[str, ...] = (),
    evidence: list[str] | None = None,
    refusal: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """The one JSON object every CLI prints: exit 0 verified success, 2 refusal, 3 partial/unavailable."""
    return {
        "schema": 1,
        "ok": ok,
        "command": command,
        "issue": issue,
        "operation": operation,
        "state": state,
        "phase": phase,
        "changed": changed,
        "allowed_commands": list(allowed),
        "evidence": evidence or [],
        "refusal": refusal,
        **extra,
    }


def with_final_action(value: dict[str, Any], role: str) -> dict[str, Any]:
    """A Lead result observing Completed carries `final_action`: the completion report to send and record while one
    is outstanding (never a rename), then the DONE rename. Code records references and never sends messages.
    Assistant results carry their `archive_chat` action from `reporting`, which needs the observed records."""
    if role != "lead" or value.get("state") != COMPLETED:
        return value
    action = value.get("report_action")
    if action is not None:
        return {**value, "final_action": {**action, "then": "Run report; rename is offered only after recording it"}}
    return {**value, "final_action": {"rename_chat": f"DONE #{value['issue']}"}}


def exit_code(value: dict[str, Any]) -> int:
    if value["ok"]:
        return 0
    return 3 if value.get("remaining") is not None or value["refusal"]["code"] == "state-unavailable" else 2


@dataclass
class Observed:
    """Readable source facts for one issue; derivation never guesses a replacement lane."""

    settings: Settings
    issue: Issue
    records: list[Record]
    malformed: list[str]
    revision: str
    contract: WorkContract | None
    pulls: list[Pull]
    pr: Pull | None
    statuses: dict[str, Status] = field(default_factory=dict)
    runs: list[Run] = field(default_factory=list)

    def latest(self, *kinds: str, after: int = 0) -> Record | None:
        return next((r for r in reversed(self.records) if r.kind in kinds and r.id > after), None)

    def since(self, record: Record | None) -> list[Record]:
        return [r for r in self.records if record is None or r.id > record.id]

    @property
    def receipt(self) -> Record | None:
        latest = self.latest("dispatch", "shelve")
        return latest if latest is not None and latest.kind == "dispatch" and _phase(latest) == "receipt" else None

    @property
    def reservation(self) -> Record | None:
        latest = self.latest("dispatch", "shelve")
        return latest if latest is not None and latest.kind == "dispatch" and _phase(latest) == "reservation" else None

    @property
    def owner(self) -> str | None:
        receipt = self.receipt
        return None if receipt is None else str(receipt.data["owner"])

    def assistant_for(self, event: Record | None = None) -> str | None:
        """The originating Assistant chat the latest dispatch receipt (before `event`, if given) recorded."""
        return dispatch_assistant(self.records, event)

    @property
    def unreported(self) -> list[tuple[str, Record]]:
        return unreported_events(self.records)

    def owner_unreported(self, owner: str | None) -> list[tuple[str, Record]]:
        """The unreported events of exactly this owner: the only ones its Lead reports."""
        return [(flag, event) for flag, event in self.unreported if owner is not None and event.data["owner"] == owner]

    @property
    def ackable(self) -> list[tuple[str, Record]]:
        """The unreported events the Assistant may acknowledge: completions, and pauses whose Lead no longer owns
        the issue (it can never report them)."""
        return [
            (flag, event)
            for flag, event in self.unreported
            if flag == "completion-unreported" or event.data["owner"] != self.owner
        ]

    @property
    def owner_conflict(self) -> bool:
        """An acknowledgement by a different owner since the active receipt, or several receipts without shelving."""
        receipt = self.receipt
        if receipt is None:
            return False
        shelve = self.latest("shelve")
        receipts = [r for r in self.since(shelve) if r.kind == "dispatch" and _phase(r) == "receipt"]
        owners = {str(r.data["owner"]) for r in receipts}
        acks = {str(r.data["owner"]) for r in self.since(shelve) if r.kind in {"acknowledgement", "answer"}}
        return len(owners) > 1 or bool(acks - owners)

    @property
    def acknowledged(self) -> str | None:
        receipt = self.receipt
        latest = self.latest("acknowledgement", "answer", after=receipt.id if receipt else 0)
        if receipt is None or latest is None:
            return None
        if latest.kind == "acknowledgement":
            return str(latest.data["acknowledgement"]["revision"])
        return str(latest.data["answer"]["revision"])

    @property
    def withdrawal(self) -> Record | None:
        """The latest withdrawal; it voids every earlier approval."""
        return self.latest("withdraw")

    def approved(self, digest: str) -> Record | None:
        """The approval or approved amendment of exactly this contract digest since the latest withdrawal."""
        for record in reversed(self.since(self.withdrawal)):
            if record.kind == "approval" and record.data["approval"]["revision"] == digest:
                return record
            if record.kind == "amendment" and record.contract == digest:
                return record
        return None

    @property
    def plan(self) -> Record | None:
        receipt = self.receipt
        return self.latest("proof-plan", after=receipt.id if receipt else 0)

    @property
    def proof(self) -> Record | None:
        plan = self.plan
        latest = self.latest("proof", after=plan.id if plan else 0)
        return latest if plan is not None and latest is not None and latest.data["plan"] == plan.url else None

    @property
    def pause(self) -> Record | None:
        """The unresolved pause: the latest pause with no later answer or shelving."""
        latest = self.latest("pause", "answer", "shelve")
        return latest if latest is not None and latest.kind == "pause" else None

    @property
    def pause_request(self) -> Record | None:
        """A Merging pause the workflow has not yet applied by releasing the PR."""
        pause = self.pause
        if pause is None or pause.source != MERGING:
            return None
        return None if self.issue.lane == NEEDS_INPUT else pause

    @property
    def queue(self) -> Record | None:
        """The active queue entry: the latest queue record not superseded by a release, answer or start."""
        latest = self.latest("queue", "release", "answer", "acknowledgement", "acceptance")
        return latest if latest is not None and latest.kind == "queue" else None


def _phase(record: Record) -> str:
    return str(record.data["dispatch"]["phase"])


def read_records(comments: list[Comment], number: int, trusted: frozenset[str]) -> tuple[list[Record], list[str]]:
    """The trusted delivery records among an issue's comments, oldest first, and the malformed marked comments."""
    records: list[Record] = []
    malformed: list[str] = []
    for comment in comments:
        try:
            record = parse_record(comment, number, trusted)
        except ValueError as error:
            malformed.append(f"{comment.url}: {error}")
            continue
        if record is not None:
            records.append(record)
    records.sort(key=lambda record: record.id)
    return records, malformed


def dispatch_assistant(records: list[Record], event: Record | None = None) -> str | None:
    """The originating Assistant chat the latest dispatch receipt (before `event`, if given) recorded."""
    receipts = [
        record
        for record in records
        if record.kind == "dispatch" and _phase(record) == "receipt" and (event is None or record.id < event.id)
    ]
    return receipts[-1].data["dispatch"].get("assistant") if receipts else None


def unreported_events(records: list[Record]) -> list[tuple[str, Record]]:
    """Every pause naming the dispatch-bound Assistant and every acceptance not yet settled, oldest first, with its
    flag. A report of that event by its owner settles it, as does an Assistant ack of it; an answer referencing a
    message in that Assistant chat also settles a pause. Flags never expire."""
    pending = []
    for event in records:
        assistant = dispatch_assistant(records, event)
        if event.kind == "acceptance":
            flag = "completion-unreported"
        elif event.kind == "pause" and assistant is not None and event.data["next_actor"] == assistant:
            flag = "pause-unreported"
        else:
            continue
        settled = any(
            (
                record.kind == "report"
                and record.data["report"]["event"] == event.url
                and record.data["report"]["flag"] == flag
                and record.data["report"]["assistant"] == assistant
                and record.data["owner"] == event.data["owner"]
            )
            or (record.kind == "ack" and record.data["ack"]["event"] == event.url)
            or (
                flag == "pause-unreported"
                and record.kind == "answer"
                and event.url in record.data["evidence"]
                and assistant_message(record.data["answer"]["source"], assistant)
            )
            for record in records
            if record.id > event.id
        )
        if not settled:
            pending.append((flag, event))
    return pending


def completion_report_pending(records: list[Record]) -> bool:
    """Whether a completion still awaits its report to an Assistant destination recorded at dispatch. A completion
    whose dispatch recorded none (an earlier kit) is never held for a report."""
    return any(
        flag == "completion-unreported" and dispatch_assistant(records, event) is not None
        for flag, event in unreported_events(records)
    )


def associated_pulls(pulls: list[Pull], number: int, base: str) -> list[Pull]:
    return [pull for pull in pulls if number in pull.closing_issues and pull.base_ref == base]


def observe(gh: GitHub, number: int, pulls: list[Pull] | None = None) -> Observed:
    """Read one issue's facts; `pulls` reuses an open-PR listing the caller already made."""
    settings = gh.settings
    issue = gh.issue(number)
    records, malformed = read_records(gh.comments(number), number, settings.trusted_authors)
    try:
        contract: WorkContract | None = validate_contract(issue.body, settings.default_branch)
    except ContractError:
        contract = None
    associated = associated_pulls(gh.open_pulls() if pulls is None else pulls, number, settings.default_branch)
    pr = associated[0] if len(associated) == 1 else None
    observed = Observed(settings, issue, records, malformed, revision(issue.body), contract, associated, pr)
    queue = observed.queue
    if pr is None and not pulls and queue is not None:
        observed.pr = gh.pull(int(queue.data["pr"]))
    if observed.pr is not None:
        observed.statuses = gh.statuses(observed.pr.head_sha)
        observed.runs = gh.runs(observed.pr.head_sha)
    return observed


def status_json(status: Status | None) -> dict[str, Any] | None:
    if status is None:
        return None
    try:
        value = json.loads(status.description)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) and value.get("v") == 1 else None


def stamp_record(observed: Observed) -> Record | None:
    """The queue record a trusted current-head stamp authenticates, or None (forged, stale, revoked or missing)."""
    status = observed.statuses.get(observed.settings.queue_context)
    queue = observed.queue
    value = status_json(status)
    if (
        status is None
        or status.state != "success"
        or status.creator not in observed.settings.trusted_authors
        or value is None
        or queue is None
        or observed.pr is None
        or value.get("issue") != observed.issue.number
        or value.get("record") != queue.id
        or queue.data.get("pr") != observed.pr.number
        or status.target_url != queue.url
    ):
        return None
    return queue


def active_runs(observed: Observed) -> list[Run]:
    return [run for run in observed.runs if run.status != "completed"]


def holder_run(runs: list[Run], slot: Status | None, workflow: Workflow) -> Run | None:
    """The slot holder's authorized run: the newest exact-head PR CI run created at or after its slot reservation."""
    since = slot.created_at if slot is not None else ""
    held = [run for run in runs if run.event == "pull_request" and workflow.owns(run.path) and run.created_at >= since]
    return max(held, key=lambda run: run.id) if held else None


def unclaimed_cancellation(jobs: list[Job]) -> list[Job] | None:
    """The cancelled jobs of an attempt when there are some and no runner claimed any of them, else None."""
    cancelled = [job for job in jobs if job.conclusion == "cancelled"]
    return cancelled if cancelled and not any(job.runner for job in cancelled) else None


def stranded(jobs: list[Job], runners: list[Runner]) -> list[Job] | None:
    """The jobs an attempt lost to a runner host outage, or None. Every cancelled job is unclaimed, no online runner
    covers any of their labels, and at least one of them is covered only by registered, offline self-hosted runners;
    those are returned. A cancellation no registered runner could serve (GitHub-hosted labels) is ordinary."""
    cancelled = unclaimed_cancellation(jobs)
    if cancelled is None:
        return None
    labelled = [job for job in cancelled if job.labels]
    if any(runner.online and job.labels <= runner.labels for job in labelled for runner in runners):
        return None
    covered = [job for job in labelled if any(job.labels <= runner.labels for runner in runners)]
    return covered or None


def outage_since(gh: GitHub, run_id: int, attempt: int) -> tuple[list[frozenset[str]], str] | None:
    """Walk back from `attempt` over consecutive attempts lost to a runner host outage: their stranded jobs' label
    sets and the time the earliest of them was queued, or None when `attempt` itself is not one."""
    labels: set[frozenset[str]] = set()
    since = None
    runners: list[Runner] | None = None
    for number in range(attempt, 0, -1):
        jobs = gh.jobs(run_id, number)
        if unclaimed_cancellation(jobs) is None:
            break
        if runners is None:
            runners = gh.runners()
        lost = stranded(jobs, runners)
        if lost is None:
            break
        labels |= {job.labels for job in lost}
        since = min(job.created_at for job in lost)
    return None if since is None else (sorted(labels, key=sorted), since)


def offline_report(run: Run, labels: list[frozenset[str]], since: str) -> dict[str, Any]:
    return {
        "code": "ci-host-offline",
        "labels": sorted({name for group in labels for name in group}),
        "since": since,
        "run": run.url,
    }


def host_offline(gh: GitHub, run: Run | None) -> dict[str, Any] | None:
    """`ci-host-offline` while the holder's rerun after attempts lost to a runner host outage still waits for a
    runner for their labels; every input is read from GitHub."""
    if run is None or run.status == "completed" or run.attempt < 2:
        return None
    chain = outage_since(gh, run.id, run.attempt - 1)
    if chain is None:
        return None
    if any(job.runner and job.labels in chain[0] for job in gh.jobs(run.id, run.attempt)):
        return None
    return offline_report(run, *chain)


def incomplete(observed: Observed) -> tuple[str, Record] | None:
    """The command whose recorded operation has unfinished ordered writes, with its operation record."""
    lane = observed.issue.lane
    latest = observed.latest(*COMMAND_KIND, "acceptance", "amendment")
    if latest is None:
        return None
    if latest.kind == "amendment":
        return ("amend", latest) if observed.revision != latest.contract else None
    if latest.kind == "pause" and latest.source == MERGING:
        return None
    if latest.kind == "release" and lane == NEEDS_INPUT and observed.pause is not None:
        return None
    if latest.kind == "release" and lane == RUNNING and observed.pause_request is not None:
        return "release", latest  # the recorded pause is not yet applied
    command = _command(latest)
    if latest.target != lane:
        return (command, latest) if lane == latest.source else None
    if latest.kind == "queue" and observed.pr is not None:
        stamped = stamp_record(observed) is not None
        if not stamped or (observed.pr.draft and observed.settings.queue_label not in observed.pr.labels):
            return command, latest
    if latest.kind == "acceptance" and observed.issue.state != "closed":
        return command, latest
    if latest.kind == "approval" and observed.settings.ready_label not in observed.issue.labels:
        return command, latest
    return None


def _command(record: Record) -> str:
    return COMMAND_KIND.get(record.kind) or ("complete" if record.data["actor"] == "lead" else "merge")


def derive(observed: Observed, role: str) -> dict[str, Any]:
    """`status`: declared lane, consistency of observed side effects, phase and the role's allowed commands."""
    issue, pr = observed.issue, observed.pr
    lane = issue.lane
    undelivered = issue.state == "closed" and issue.reason in UNDELIVERED_REASONS
    if undelivered and not issue.has_item:
        return {
            "state": CLOSED_NOT_DELIVERED,
            "phase": "none",
            "consistent": True,
            "allowed_commands": ["status"],
            "discrepancies": [],
            "facts": _facts(observed),
        }
    problems = list(observed.malformed)
    if undelivered and lane != COMPLETED:
        closure = str(issue.reason).replace("_", " ")
        problems.append(f"undelivered-card: closed as {closure} but on the board; remove it from the Project")
    elif lane not in LANES:
        problems.append(f"lane-unavailable: {lane!r}")
    if len(observed.pulls) > 1:
        problems.append("ambiguous-pr: several open default-branch PRs close this issue")
    if observed.owner_conflict:
        problems.append("owner-conflict: several owners since the last shelving")
    labelled = pr is not None and pr.state == "open" and observed.settings.queue_label in pr.labels
    stamped = stamp_record(observed) is not None
    slot = observed.statuses.get(observed.settings.slot_context)
    reserved = slot is not None and slot.state == "pending"
    runs = active_runs(observed)
    phase = "none"
    if lane in LANES and lane != COMPLETED and issue.state != "open" and not undelivered:
        problems.append("closed-issue: only Completed is closed")
    if lane in {RUNNING, NEEDS_INPUT, MERGING} and observed.owner is None:
        problems.append("owner-missing: no active dispatch receipt")
    if lane in {NOT_READY, READY, RUNNING, NEEDS_INPUT, COMPLETED}:
        authority = [
            name
            for name, present in (
                ("queue-label", labelled),
                ("queue-authorization", stamped),
                ("slot-reservation", reserved),
                ("unauthorized-run", bool(runs)),
                ("non-draft-pr", pr is not None and pr.state == "open" and not pr.draft and lane != COMPLETED),
            )
            if present
        ]
        problems += [f"{name}: {lane} holds no queue authorization or CI" for name in authority]
    if lane == NOT_READY and observed.owner is not None:
        problems.append("active-owner: Not ready has no active owner")
    if lane == READY and observed.approved(observed.revision) is None:
        problems.append("approval-missing: Ready needs an approval of the current contract")
    if lane == NEEDS_INPUT and observed.pause is None:
        problems.append("pause-missing: Needs input needs an unresolved pause checkpoint")
    if lane == RUNNING and observed.pause_request is not None:
        problems.append("pause-pending: the workflow applies the recorded pause after release")
    if lane == COMPLETED and observed.latest("acceptance") is None:
        problems.append("acceptance-missing: Completed needs an acceptance checkpoint")
    if lane == MERGING:
        phase = _merging_phase(observed, problems, stamped, reserved)
    pending = incomplete(observed)
    consistent = not problems and pending is None
    if pending is not None:
        problems.append(f"incomplete-operation: {pending[0]} {pending[1].url}")
    if consistent and lane in LANES:
        allowed = list(ROLE_COMMANDS[role][lane])
    else:
        allowed = ["status"] + ([pending[0]] if pending and COMMAND_ROLE.get(pending[0]) == role else [])
    if (
        role == "assistant"
        and lane == READY
        and problems == ["approval-missing: Ready needs an approval of the current contract"]
        and pending is None
        and approval_repairable(observed)
    ):
        allowed = ["status", "validate", "approve"]
    if consistent and role == "lead" and observed.owner_unreported(observed.owner):
        allowed.append("report")
    elif consistent and role == "assistant" and observed.ackable:
        allowed.append("ack")
    return {
        "state": lane if lane in LANES else None,
        "phase": phase,
        "consistent": consistent,
        "allowed_commands": allowed,
        "discrepancies": problems,
        "facts": _facts(observed),
    }


def _facts(observed: Observed) -> dict[str, Any]:
    pr, settings = observed.pr, observed.settings
    slot = observed.statuses.get(settings.slot_context)
    return {
        "issue_state": observed.issue.state,
        "owner": observed.owner,
        "contract": observed.revision,
        "acknowledged": observed.acknowledged,
        "pr": None if pr is None else {"number": pr.number, "draft": pr.draft, "head": pr.head_sha},
        "queue_label": pr is not None and pr.state == "open" and settings.queue_label in pr.labels,
        "queue_authorized": stamp_record(observed) is not None,
        "slot": None if slot is None else slot.state,
        "active_runs": [run.url for run in active_runs(observed)],
        "pause": None if observed.pause is None else observed.pause.url,
        "assistant": observed.assistant_for(),
    }


def archive_action(observed: Observed) -> dict[str, str] | None:
    """The Assistant archives only the bound owner chat of a Completed issue whose completion report or ack is
    recorded; it never deletes chats, and archiving has no resource effect."""
    acceptance = observed.latest("acceptance")
    owner = observed.owner
    if observed.issue.lane != COMPLETED or acceptance is None or owner is None:
        return None
    if acceptance.data["owner"] != owner:
        return None
    if any(flag == "completion-unreported" for flag, _ in observed.unreported):
        return None
    return {"archive_chat": owner}


def reporting(observed: Observed, role: str) -> dict[str, Any]:
    """`flags` and `report_action` (the oldest pending event's native report and its recording command): for a Lead,
    of the current owner's events only; for the Assistant, of every event, naming `ack` for one whose Lead no longer
    owns the issue. The Assistant also gets `final_action` `archive_chat` once the completion is reported or
    acknowledged."""
    pending = observed.owner_unreported(observed.owner) if role == "lead" else observed.unreported
    flags = list(dict.fromkeys(flag for flag, _ in pending))
    action: dict[str, Any] | None = None
    if pending:
        flag, event = pending[0]
        assistant = observed.assistant_for(event)
        pr = observed.pr
        integration = event.data.get("integration")
        merged = event.data.get("pr") if event.kind == "acceptance" else None
        repository = observed.settings.repository
        action = {
            "send_message": {
                "session": assistant,
                "message": {
                    "issue": observed.issue.url,
                    "lead": event.data["owner"],
                    "flag": flag,
                    "reason": event.data["reason"],
                    "pr": f"https://github.com/{repository}/pull/{merged}"
                    if merged
                    else (pr.url if pr is not None else None),
                    "merge_commit": integration.rsplit("/", 1)[-1] if integration else None,
                    "criteria": event.data.get("criteria", []),
                },
            },
            "record": f"lead.py --issue {observed.issue.number} report --message <LINK>",
        }
        if event.data["owner"] != observed.owner:
            action["record"] = f"assistant.py --issue {observed.issue.number} ack --source <EXPLANATION>"
            action["unavailable"] = (
                "The Lead of this event no longer owns the issue and cannot report it; the Assistant settles it with "
                "ack --source"
            )
        elif assistant is None:
            action["unavailable"] = "Dispatch has no Assistant destination; notify the Assistant for ack --source"
    archive = archive_action(observed) if role == "assistant" else None
    return {"flags": flags, "report_action": action, **({"final_action": archive} if archive else {})}


def _merging_phase(observed: Observed, problems: list[str], stamped: bool, reserved: bool) -> str:
    pr = observed.pr
    if observed.acknowledged != observed.revision:
        problems.append("revision-mismatch: Merging needs the acknowledged current contract")
    if pr is None:
        problems.append("pr-missing: Merging needs its PR")
        return "none"
    if pr.state == "merged":
        return "finalizing"
    if not stamped:
        problems.append("stamp-invalid: Merging needs a current-head queue stamp")
        return "none"
    premerge = observed.statuses.get(observed.settings.premerge_context)
    if pr.draft:
        if observed.settings.queue_label not in pr.labels:
            problems.append("queue-label-missing: a waiting stamped draft carries the queue label")
        if reserved:
            problems.append("slot-reservation: a waiting draft holds no slot")
        return "queued"
    if not reserved:
        problems.append("unreserved-non-draft: a non-draft Merging PR needs a slot reservation")
        return "none"
    if premerge is not None and premerge.state == "success":
        return "finalizing"
    if premerge is not None and premerge.state == "pending":
        return "premerge"
    return "ci"


Step = tuple[str, Callable[[], bool]]


@dataclass
class Context:
    """One CLI invocation: its GitHub and Git access, assigned issue and role, and injectable clock/ids."""

    gh: GitHub
    repo: Repo
    issue: int
    role: str
    now: Callable[[], str] = utc_now
    new_id: Callable[[], str] = field(default=lambda: str(uuid.uuid4()))
    # Optional repository policy: the local-proof commands an own diff (paths, base, tip, issue) must plan and
    # record, and the check of recorded command results. None requires no particular command.
    local_proof: Callable[[list[str], str, str, int], list[str]] | None = None
    check_commands: Callable[[list[str], list[Any]], list[str]] | None = None
    # The host-wide queue lock; None takes the flock under the Git common directory.
    queue_lock: Callable[[], AbstractContextManager[object]] | None = None

    @property
    def settings(self) -> Settings:
        """The repository configuration this invocation loaded once, carried by its GitHub access."""
        return self.gh.settings


def run_steps(steps: list[Step]) -> bool:
    """Perform ordered writes; each step skips completed effects and verifies its own readback."""
    changed = False
    for index, (name, step) in enumerate(steps):
        try:
            changed |= step()
        except UnavailableError as error:
            raise PartialWriteError(f"{name}: {error}", [n for n, _ in steps[index:]], changed) from error
    return changed


def find_operation(gh: GitHub, issue: int, operation: str, kind: str) -> Record | None:
    for comment in gh.comments(issue):
        try:
            record = parse_record(comment, issue, gh.settings.trusted_authors)
        except ValueError:
            continue
        if record is not None and record.operation == operation and record.kind == kind:
            return record
    return None


def record_step(gh: GitHub, issue: int, data: dict[str, Any], holder: list[Record]) -> Step:
    def step() -> bool:
        existing = find_operation(gh, issue, data["operation"], data["kind"])
        if existing is not None:
            holder.append(existing)
            return False
        gh.comment(issue, format_record(data))
        written = find_operation(gh, issue, data["operation"], data["kind"])
        if written is None:
            raise UnavailableError("checkpoint readback failed")
        holder.append(written)
        return True

    return f"checkpoint {data['kind']}", step


def existing_step(record: Record, holder: list[Record]) -> Step:
    def step() -> bool:
        holder.append(record)
        return False

    return f"checkpoint {record.kind}", step


def lane_step(gh: GitHub, issue: int, lane: str) -> Step:
    def step() -> bool:
        if gh.issue(issue).lane == lane:
            return False
        gh.set_lane(issue, lane)
        if gh.issue(issue).lane != lane:
            raise UnavailableError(f"lane {lane} readback failed")
        return True

    return f"lane {lane}", step


def label_step(gh: GitHub, number: int, label: str, present: bool, *, pull: bool = False) -> Step:
    def labels() -> frozenset[str]:
        return gh.pull(number).labels if pull else gh.issue(number).labels

    def step() -> bool:
        if (label in labels()) == present:
            return False
        (gh.add_label if present else gh.remove_label)(number, label)
        if (label in labels()) != present:
            raise UnavailableError(f"label {label} readback failed")
        return True

    return f"{'add' if present else 'remove'} label {label}", step


def status_step(gh: GitHub, sha: str, context: str, state: str, value: Callable[[], tuple[str, str]]) -> Step:
    def step() -> bool:
        description, url = value()
        current = gh.statuses(sha).get(context)
        if current is not None and (current.state, current.description, current.target_url) == (
            state,
            description,
            url,
        ):
            return False
        gh.set_status(sha, context, state, description, url)
        current = gh.statuses(sha).get(context)
        if current is None or (current.state, current.description, current.target_url) != (state, description, url):
            raise UnavailableError(f"status {context} readback failed")
        return True

    return f"status {context}={state}", step


def draft_step(gh: GitHub, number: int, draft: bool) -> Step:
    def step() -> bool:
        if gh.pull(number).draft == draft:
            return False
        gh.set_draft(number, draft)
        if gh.pull(number).draft != draft:
            raise UnavailableError(f"PR #{number} draft={draft} readback failed")
        return True

    return f"{'draft' if draft else 'ready'} PR #{number}", step


def close_step(gh: GitHub, issue: int) -> Step:
    def step() -> bool:
        if gh.issue(issue).state == "closed":
            return False
        gh.close_issue(issue)
        if gh.issue(issue).state != "closed":
            raise UnavailableError("issue closure readback failed")
        return True

    return f"close issue #{issue}", step


def stamp_value(issue: int, record: Callable[[], Record]) -> Callable[[], tuple[str, str]]:
    return lambda: (compact({"v": 1, "issue": issue, "record": record().id}), record().url)


def finish(ctx: Context, command: str, operation: str | None, changed: bool, **extra: Any) -> dict[str, Any]:
    observed = observe(ctx.gh, ctx.issue)
    derived = derive(observed, ctx.role)
    return result(
        command,
        ctx.issue,
        operation=operation,
        state=derived["state"],
        phase=derived["phase"],
        changed=changed,
        allowed=derived["allowed_commands"],
        **reporting(observed, ctx.role),
        **extra,
    )


def execute(ctx: Context, command: str, body: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Run a command; refusals and partial writes become the shared JSON result shape."""
    try:
        return body()
    except RefusalError as refusal:
        return result(
            command,
            ctx.issue,
            ok=False,
            refusal={"code": refusal.code, "reason": refusal.reason, "retryable": refusal.retryable},
        )
    except PartialWriteError as partial:
        return result(
            command,
            ctx.issue,
            ok=False,
            changed=partial.changed,
            refusal={"code": "state-unavailable", "reason": partial.reason, "retryable": True},
            remaining=partial.remaining,
        )
    except UnavailableError as error:
        return result(
            command,
            ctx.issue,
            ok=False,
            refusal={"code": "state-unavailable", "reason": str(error), "retryable": True},
            remaining=[],
        )


def transported(repo: Repo, tip: str, head: str, main: str) -> bool:
    """Whether head is tip plus only clean main-only merges: each step's second parent is on main and its tree is
    exactly the conflict-free merge tree of the previous head and that main commit, with no extra edits."""
    current = head
    for _ in range(1000):
        if current == tip:
            return True
        parents = repo.parents(current)
        if len(parents) != 2 or not repo.is_ancestor(parents[1], main):
            return False
        merged = repo.merge_tree(parents[0], parents[1])
        if merged is None or merged != repo.tree(current):
            return False
        current = parents[0]
    return False


def lead_binding(ctx: Context, *, wait_for_dispatch: bool = False) -> tuple[str, str]:
    """Context proof: a registered linked worktree on a non-default branch bound to exactly this issue."""
    repo, settings = ctx.repo, ctx.settings
    try:
        top, git_dir, common = repo.toplevel(), repo.git_dir(), repo.common_dir()
        linked = [tree.path for tree in repo.worktrees()[1:]]
        branch = repo.branch()
        values = repo.config_values(f"branch.{branch}.{settings.binding_key}") if branch else []
        remote = repo.remote_url()
    except UnavailableError as error:
        raise RefusalError("wrong-context", f"Git context is unreadable: {error}") from error
    if git_dir == common or top not in linked:
        raise RefusalError(
            "wrong-context", "lead.py runs only in a registered linked worktree, not the primary checkout"
        )
    if branch is None or branch == settings.default_branch:
        raise RefusalError("wrong-context", f"lead.py needs a symbolic branch other than {settings.default_branch}")
    if not remote_matches(remote, settings.repository):
        raise RefusalError("wrong-context", "origin is not this repository")
    if not values and wait_for_dispatch:
        values = wait_for_binding(ctx, branch, top)
    if values != [str(ctx.issue)]:
        raise RefusalError(
            "wrong-context",
            f"branch.{branch}.{settings.binding_key} must be exactly {ctx.issue}; found {values or 'none'}",
        )
    return branch, top


def wait_for_binding(ctx: Context, branch: str, top: str) -> list[str]:
    """Wait only for an approved dispatch's new worktree; never repair or write its binding."""
    observed = observe(ctx.gh, ctx.issue)
    reservation = next(
        (
            r
            for r in reversed(observed.since(observed.latest("shelve")))
            if r.kind == "dispatch" and _phase(r) == "reservation"
        ),
        None,
    )
    receipt = observed.receipt
    if (
        observed.issue.lane != READY
        or observed.contract is None
        or observed.approved(observed.revision) is None
        or observed.malformed
        or observed.owner_conflict
        or reservation is None
        or reservation.contract != observed.revision
        or top in reservation.data["dispatch"]["worktrees"]
        or (receipt is not None and receipt.data["dispatch"]["binding"] != {"branch": branch, "worktree": top})
    ):
        raise RefusalError("wrong-context", "No current approved dispatch is awaiting this new worktree's binding")
    deadline = time.monotonic() + DISPATCH_WAIT_SECONDS
    while True:
        values = ctx.repo.config_values(f"branch.{branch}.{ctx.settings.binding_key}")
        if values:
            return values
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RefusalError(
                "wrong-context",
                f"Dispatch binding is still pending after {DISPATCH_WAIT_SECONDS} seconds of readiness waiting",
            )
        time.sleep(min(DISPATCH_POLL_SECONDS, remaining))


def assistant_checkout(ctx: Context) -> None:
    """Context proof: the primary checkout of this repository, never a linked worktree."""
    repo = ctx.repo
    try:
        top, git_dir, common = repo.toplevel(), repo.git_dir(), repo.common_dir()
        trees = repo.worktrees()
        remote = repo.remote_url()
    except UnavailableError as error:
        raise RefusalError("wrong-context", f"Git context is unreadable: {error}") from error
    primary = str(PurePath(common).parent)
    if git_dir != common or top != primary or not trees or trees[0].path != top:
        raise RefusalError("wrong-context", "assistant.py runs only in the primary checkout")
    if not remote_matches(remote, ctx.settings.repository):
        raise RefusalError("wrong-context", "origin is not this repository")


def role_context(ctx: Context) -> None:
    """The role's local context proof, checked before a command runs its queue step."""
    if ctx.role == "lead":
        lead_binding(ctx)
    else:
        assistant_checkout(ctx)


def lead_observe(ctx: Context, *, wait_for_dispatch: bool = False) -> tuple[Observed, str, str]:
    """The issue facts, the active owner named by this worktree's dispatch receipt, and the bound branch."""
    branch, top = lead_binding(ctx, wait_for_dispatch=wait_for_dispatch)
    observed = observe(ctx.gh, ctx.issue)
    receipt = observed.receipt
    if receipt is None or receipt.data["dispatch"]["binding"] != {"branch": branch, "worktree": top}:
        raise RefusalError("wrong-context", "No active dispatch receipt binds this issue to this worktree and branch")
    if observed.owner_conflict:
        raise RefusalError("owner-conflict", "Another owner acknowledged this issue since its last shelving")
    return observed, str(receipt.data["owner"]), branch


def _record(
    ctx: Context, observed: Observed, kind: str, owner: str | None, source: str, target: str, **fields: Any
) -> dict[str, Any]:
    return new_record(
        kind,
        issue=ctx.issue,
        actor=ctx.role,
        owner=owner,
        contract=observed.revision,
        source=source,
        target=target,
        operation=ctx.new_id(),
        **fields,
    )


def _transition(
    ctx: Context,
    command: str,
    observed: Observed,
    fresh: Callable[[list[Record]], tuple[dict[str, Any], list[Step]]],
    resume: Callable[[Record], list[Step]],
    **extra: Any,
) -> dict[str, Any]:
    """Finish an incomplete recorded operation of this command, or validate and start a new one."""
    pending = incomplete(observed)
    holder: list[Record] = []
    latest = observed.latest(*COMMAND_KIND, "acceptance", "amendment")
    if (
        pending is None
        and latest is not None
        and latest.kind != "amendment"
        and _command(latest) == command
        and latest.target == observed.issue.lane
        and latest.data["actor"] == ctx.role
    ):
        # A retry after every write of this operation landed: verified, nothing remains.
        return finish(ctx, command, latest.operation, False, evidence=[latest.url], **extra)
    if pending is not None and pending[0] == command:
        steps = [existing_step(pending[1], holder), *resume(pending[1])]
        operation = pending[1].operation
    else:
        data, rest = fresh(holder)
        steps = [record_step(ctx.gh, ctx.issue, data, holder), *rest]
        operation = data["operation"]
    changed = run_steps(steps)
    return finish(ctx, command, operation, changed, evidence=[holder[0].url] if holder else [], **extra)


def _require_lane(observed: Observed, *lanes: str, command: str) -> None:
    if observed.issue.lane not in lanes:
        raise RefusalError(
            "illegal-transition", f"{command} requires {' or '.join(lanes)}; observed {observed.issue.lane}"
        )


def start(ctx: Context) -> dict[str, Any]:
    observed, owner, _branch = lead_observe(ctx)
    receipt = observed.receipt
    assert receipt is not None

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, READY, command="start")
        if receipt.data["dispatch"]["revision"] != observed.revision or observed.approved(observed.revision) is None:
            raise RefusalError(
                "revision-mismatch", "The dispatched, approved revision is not the current native contract"
            )
        if observed.issue.blocked_by:
            raise RefusalError("blocked-dependency", f"Open prerequisites: {list(observed.issue.blocked_by)}")
        data = _record(
            ctx,
            observed,
            "acknowledgement",
            owner,
            READY,
            RUNNING,
            acknowledgement={"revision": observed.revision, "assignment": receipt.url},
        )
        return data, [lane_step(ctx.gh, ctx.issue, RUNNING)]

    return _transition(ctx, "start", observed, fresh, lambda _r: [lane_step(ctx.gh, ctx.issue, RUNNING)])


def _require_acknowledged(observed: Observed) -> WorkContract:
    if observed.contract is None or observed.acknowledged != observed.revision:
        raise RefusalError(
            "revision-mismatch",
            f"Acknowledged {observed.acknowledged}, current {observed.revision}: pause for an approved amendment",
        )
    return observed.contract


def proof_plan(ctx: Context, plan: dict[str, Any] | None, results: dict[str, Any] | None) -> dict[str, Any]:
    """Record the criterion proof plan, or (with results) the proof verdicts for this worktree's own diff."""
    observed, owner, _branch = lead_observe(ctx)
    _require_lane(observed, RUNNING, command="proof-plan")
    contract = _require_acknowledged(observed)
    if plan is not None:
        problems = plan_problems(contract, plan)
        if problems:
            raise RefusalError("invalid-plan", "; ".join(problems))
        data = _record(
            ctx,
            observed,
            "proof-plan",
            owner,
            RUNNING,
            RUNNING,
            criteria=plan["criteria"],
            commands=plan.get("commands", []),
        )
    else:
        planned = observed.plan
        if planned is None or not isinstance(results, dict):
            raise RefusalError("invalid-plan", "Record a proof plan before its results")
        if planned.contract != observed.revision:
            raise RefusalError("revision-mismatch", "The proof plan names an older contract revision")
        problems = [p for p in proof_problems(contract, results) if not _verdict_problem(p, contract)]
        if problems or not isinstance(results.get("commands", []), list):
            raise RefusalError("invalid-plan", "; ".join(problems) or "commands must be a list of results")
        base, tip, diff = own_diff(ctx)
        data = _record(
            ctx,
            observed,
            "proof",
            owner,
            RUNNING,
            RUNNING,
            subject={"head": tip, "diff": diff, "plan": planned.url},
            evidence=[planned.url],
            plan=planned.url,
            criteria=results["criteria"],
            commands=results.get("commands", []),
            proof={"base": base, "tip": tip, "diff": diff},
        )
    holder: list[Record] = []
    changed = run_steps([record_step(ctx.gh, ctx.issue, data, holder)])
    return finish(ctx, "proof-plan", data["operation"], changed, evidence=[holder[0].url])


def _verdict_problem(problem: str, contract: WorkContract) -> bool:
    """Failing or missing verdicts are recordable facts, not malformed results."""
    return any(problem.startswith(f"{criterion}: ") for criterion in required_criteria(contract))


def own_diff(ctx: Context) -> tuple[str, str, str]:
    """The proof base (latest default branch in HEAD), own tip and own-diff digest of the current worktree."""
    ctx.repo.fetch(ctx.settings.default_branch)
    main = ctx.gh.main_sha()
    tip = ctx.repo.rev_parse("HEAD")
    base = ctx.repo.merge_base(main, tip)
    if base is None:
        raise UnavailableError(f"HEAD shares no history with {ctx.settings.default_branch}")
    return base, tip, ctx.repo.diff_digest(base, tip)


def current_proof(ctx: Context, observed: Observed, contract: WorkContract) -> tuple[Record, Record]:
    """The latest plan and its proof when every required criterion passes for the current contract."""
    plan, proof = observed.plan, observed.proof
    if plan is None or proof is None:
        raise RefusalError("proof-missing", "Record a proof plan and its results first")
    problems = proof_problems(contract, proof.data)
    if problems:
        raise RefusalError("proof-missing", "; ".join(problems))
    if plan.contract != observed.revision or proof.contract != observed.revision:
        raise RefusalError("proof-stale", "The proof was recorded under another contract revision")
    return plan, proof


def queue(ctx: Context) -> dict[str, Any]:
    observed, owner, _branch = lead_observe(ctx)
    gh, issue, settings = ctx.gh, ctx.issue, ctx.settings
    branch = str(issue)

    def remaining(record: Record) -> list[Step]:
        pr = int(record.data["pr"])
        head = str(record.data["subject"]["head"])
        return [
            status_step(gh, head, settings.queue_context, "success", stamp_value(issue, lambda: record)),
            lane_step(gh, issue, MERGING),
            label_step(gh, pr, settings.queue_label, True, pull=True),
        ]

    def fresh(holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, RUNNING, command="queue")
        contract = _require_acknowledged(observed)
        if observed.approved(observed.revision) is None:
            raise RefusalError("approval-missing", "No approval of the current contract revision is recorded")
        if ctx.repo.dirty():
            raise RefusalError("dirty-worktree", "Commit every change before queueing")
        head = ctx.repo.rev_parse("HEAD")
        pr = _queue_pull(ctx, observed, branch)
        plan, proof = current_proof(ctx, observed, contract)
        base, tip, diff = (proof.data["proof"][key] for key in ("base", "tip", "diff"))
        if not (base and tip and diff):
            raise RefusalError("proof-missing", "The proof records no own diff to queue")
        ctx.repo.fetch(settings.default_branch)
        main = gh.main_sha()
        if ctx.repo.diff_digest(base, tip) != diff or not transported(ctx.repo, tip, head, main):
            raise RefusalError("proof-stale", "The PR's own diff changed since its proof; prove the affected criteria")
        problems = _command_problems(ctx, plan, proof, base, tip)
        if problems:
            raise RefusalError("proof-missing", "; ".join(problems))
        if pr is not None and not pr.draft:
            run_steps([draft_step(gh, pr.number, True)])
        ctx.repo.push(branch)
        if gh.branch_head(branch) != head:
            raise UnavailableError(f"origin/{branch} does not have pushed HEAD {head}")
        if pr is None:
            pr = gh.create_pull(branch, observed.issue.title, f"Closes #{issue}\n")
            if pr.closing_issues != (issue,) or not pr.draft:
                raise UnavailableError(f"PR #{pr.number} readback is not a draft closing only #{issue}")
        data = _record(
            ctx,
            observed,
            "queue",
            owner,
            RUNNING,
            MERGING,
            subject={"head": head, "diff": diff, "plan": plan.url},
            evidence=[pr.url, proof.url],
            pr=pr.number,
            queued_at=ctx.now(),
            proof=proof.url,
        )
        return data, [
            status_step(gh, head, settings.queue_context, "success", stamp_value(issue, lambda: holder[0])),
            lane_step(gh, issue, MERGING),
            label_step(gh, pr.number, settings.queue_label, True, pull=True),
        ]

    return _transition(ctx, "queue", observed, fresh, remaining)


def _queue_pull(ctx: Context, observed: Observed, branch: str) -> Pull | None:
    own = [pull for pull in ctx.gh.branch_pulls(branch) if pull.state == "open"]
    others = [pull for pull in observed.pulls if pull.head_ref != branch]
    if others or len(own) > 1:
        raise RefusalError("invalid-pr", "Exactly one open PR from this branch may close this issue")
    base = ctx.settings.default_branch
    if own and (own[0].base_ref != base or own[0].closing_issues != (ctx.issue,)):
        raise RefusalError("invalid-pr", f"PR #{own[0].number} must target {base} and close only #{ctx.issue}")
    return own[0] if own else None


def _command_problems(ctx: Context, plan: Record, proof: Record, base: str, tip: str) -> list[str]:
    """Commands the repository's optional local-proof policy selects must be planned and recorded as passed."""
    if ctx.local_proof is None or ctx.check_commands is None:
        return []
    required = ctx.local_proof(ctx.repo.changed_paths(base, tip), base, tip, ctx.issue)
    planned = {item["command"] for item in plan.data["commands"]}
    problems = [f"local proof command is unplanned: {command}" for command in required if command not in planned]
    return problems + ctx.check_commands(required, list(proof.data.get("commands") or []))


def _work_refs(observed: Observed) -> list[str]:
    refs = [record.url for record in (observed.plan, observed.proof) if record is not None]
    return refs + ([observed.pr.url] if observed.pr is not None else [])


def pause(ctx: Context, reason: str | None, next_actor: str | None) -> dict[str, Any]:
    """Running: checkpoint then Needs input. Merging: a durable request the workflow applies after release."""
    observed, owner, _branch = lead_observe(ctx)
    if not (reason and reason.strip() and next_actor and next_actor.strip()):
        raise RefusalError("reason-missing", "pause needs a reason and the accountable next actor")
    if observed.issue.lane == MERGING:
        request = observed.pause_request
        if request is None:
            data = _record(
                ctx,
                observed,
                "pause",
                owner,
                MERGING,
                NEEDS_INPUT,
                reason=reason,
                next_actor=next_actor,
                evidence=_work_refs(observed),
                pending="release-then-pause",
            )
            holder: list[Record] = []
            changed = run_steps([record_step(ctx.gh, ctx.issue, data, holder)])
            request = holder[0]
        else:
            changed = False
        return finish(ctx, "pause", request.operation, changed, evidence=[request.url], pending="release-then-pause")

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, RUNNING, MERGING, command="pause")
        data = _record(
            ctx,
            observed,
            "pause",
            owner,
            RUNNING,
            NEEDS_INPUT,
            reason=reason,
            next_actor=next_actor,
            evidence=_work_refs(observed),
        )
        return data, [lane_step(ctx.gh, ctx.issue, NEEDS_INPUT)]

    return _transition(ctx, "pause", observed, fresh, lambda _r: [lane_step(ctx.gh, ctx.issue, NEEDS_INPUT)])


def resume(ctx: Context, contract: str | None, answer: str | None) -> dict[str, Any]:
    observed, owner, _branch = lead_observe(ctx)

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, NEEDS_INPUT, command="resume")
        if observed.pause is None:
            raise RefusalError("illegal-transition", "No unresolved pause to resume")
        if contract != observed.revision or observed.contract is None:
            raise RefusalError("revision-mismatch", f"Acknowledge the exact current revision {observed.revision}")
        amended = observed.acknowledged != observed.revision
        if amended and observed.approved(observed.revision) is None:
            raise RefusalError("approval-missing", "The changed contract has no recorded approved amendment")
        if not amended and not (answer and answer.strip()):
            raise RefusalError("answer-missing", "Record the exact answer source that settles the pause")
        affected = list(required_criteria(observed.contract)) if amended else []
        data = _record(
            ctx,
            observed,
            "answer",
            owner,
            NEEDS_INPUT,
            RUNNING,
            evidence=[observed.pause.url],
            answer={"source": answer or None, "revision": observed.revision},
            affected=affected,
        )
        return data, [lane_step(ctx.gh, ctx.issue, RUNNING)]

    return _transition(ctx, "resume", observed, fresh, lambda _r: [lane_step(ctx.gh, ctx.issue, RUNNING)])


def report(ctx: Context, message: str) -> dict[str, Any]:
    """Record the native report of this owner's oldest unreported pause or completion to the dispatch-bound
    Assistant; an identical retry is idempotent."""
    observed, owner, _branch = lead_observe(ctx)
    _require_lane(observed, NEEDS_INPUT, MERGING, RUNNING, COMPLETED, command="report")
    previous = next(
        (
            record
            for record in reversed(observed.records)
            if record.kind == "report" and record.data["owner"] == owner and record.data["report"]["message"] == message
        ),
        None,
    )
    if previous is not None:
        return finish(ctx, "report", previous.operation, False, evidence=[previous.url])
    pending = [(flag, event) for flag, event in observed.unreported if event.data["owner"] == owner]
    if not pending:
        raise RefusalError("report-missing", "No unreported event for this Lead")
    flag, event = pending[0]
    assistant = observed.assistant_for(event)
    if not assistant_message(message, assistant):
        raise RefusalError("invalid-report", "Message must reference the Assistant chat recorded at dispatch")
    lane = observed.issue.lane
    assert lane is not None
    data = _record(
        ctx,
        observed,
        "report",
        owner,
        lane,
        lane,
        evidence=[event.url, message],
        report={"event": event.url, "flag": flag, "assistant": assistant, "message": message},
    )
    holder: list[Record] = []
    changed = run_steps([record_step(ctx.gh, ctx.issue, data, holder)])
    return finish(ctx, "report", data["operation"], changed, evidence=[holder[0].url])


def ack(ctx: Context, source: str | None) -> dict[str, Any]:
    """Acknowledge, with the recorded explanation, the oldest unreported event no Lead can report: a completion, or a
    pause whose Lead no longer owns the issue. An identical retry (same source) returns the earlier ack."""
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    _require_lane(observed, *LANES, command="ack")
    if not (source and source.strip()):
        raise RefusalError("approval-missing", "ack needs the source explaining why the Lead cannot report")
    previous = next(
        (
            record
            for record in reversed(observed.records)
            if record.kind == "ack" and record.data["ack"]["source"] == source
        ),
        None,
    )
    if previous is not None:
        acknowledged = {key: previous.data["ack"][key] for key in ("event", "flag")}
        return finish(ctx, "ack", previous.operation, False, evidence=[previous.url], acknowledged=acknowledged)
    if not observed.ackable:
        raise RefusalError(
            "report-missing",
            "ack settles the oldest unreported completion, or a pause whose Lead no longer owns the issue; none is "
            "pending",
        )
    flag, event = observed.ackable[0]
    lane = observed.issue.lane
    assert lane is not None
    data = _record(
        ctx,
        observed,
        "ack",
        observed.owner,
        lane,
        lane,
        evidence=[event.url, source],
        ack={"event": event.url, "flag": flag, "source": source},
    )
    holder: list[Record] = []
    changed = run_steps([record_step(ctx.gh, ctx.issue, data, holder)])
    acknowledged = {"event": event.url, "flag": flag}
    return finish(ctx, "ack", data["operation"], changed, evidence=[holder[0].url], acknowledged=acknowledged)


def complete(ctx: Context, contract: str | None) -> dict[str, Any]:
    """Evidence-only completion: Running to Completed with no delivery PR, own diff, wait or integration."""
    observed, owner, branch = lead_observe(ctx)
    steps_after = [lane_step(ctx.gh, ctx.issue, COMPLETED), close_step(ctx.gh, ctx.issue)]

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, RUNNING, command="complete")
        work = _require_acknowledged(observed)
        if contract != observed.revision:
            raise RefusalError("revision-mismatch", f"The exact current contract is {observed.revision}")
        if observed.pause is not None or observed.pause_request is not None:
            raise RefusalError("unresolved-wait", "An unresolved pause blocks completion")
        if observed.pulls or any(
            pull.state == "open" or ctx.issue in pull.closing_issues for pull in ctx.gh.branch_pulls(branch)
        ):
            raise RefusalError(
                "not-evidence-only", "An open branch PR or a PR closing this issue exists; repository changes merge"
            )
        base, tip, _diff = own_diff(ctx)
        if base != tip or ctx.repo.dirty():
            raise RefusalError("not-evidence-only", "This worktree has changes; evidence-only work changes nothing")
        _plan, proof = current_proof(ctx, observed, work)
        data = _record(
            ctx,
            observed,
            "acceptance",
            owner,
            RUNNING,
            COMPLETED,
            evidence=[proof.url],
            criteria=proof.data["criteria"],
            ci=None,
            premerge=None,
            integration=None,
        )
        return data, steps_after

    return _transition(ctx, "complete", observed, fresh, lambda _r: steps_after)


def validate(ctx: Context, body: str | None) -> dict[str, Any]:
    """Validate the current or a candidate body; checkpoints the exact digest and never approves."""
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    text = observed.issue.body if body is None else body
    try:
        contract = validate_contract(text, ctx.settings.default_branch)
    except ContractError as error:
        raise RefusalError("invalid-contract", str(error)) from error
    late = post_merge_criteria(contract)
    if late:
        raise RefusalError("post-merge-evidence", f"Required criteria proven only after merge: {', '.join(late)}")
    workflow = workflow_owned_criteria(contract, ctx.settings.default_branch)
    if workflow:
        raise RefusalError("invalid-contract", f"Required criteria assign workflow-owned gates: {', '.join(workflow)}")
    lane = observed.issue.lane or NOT_READY
    data = _record(ctx, observed, "validation", observed.owner, lane, lane, validation={"revision": contract.revision})
    holder: list[Record] = []
    changed = run_steps([record_step(ctx.gh, ctx.issue, data, holder)])
    return finish(ctx, "validate", data["operation"], changed, evidence=[holder[0].url], validated=contract.revision)


def approval_repairable(observed: Observed) -> bool:
    return (
        observed.issue.state == "open"
        and observed.latest("approval", "amendment") is None
        and observed.owner is None
        and observed.reservation is None
        and not observed.malformed
    )


def approve(
    ctx: Context, contract: str | None, source: str | None, authority: str, delegation: str | None
) -> dict[str, Any]:
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    _require_lane(observed, NOT_READY, READY, command="approve")
    if observed.contract is None:
        raise RefusalError("invalid-contract", "The native contract is invalid")
    if contract != observed.revision:
        raise RefusalError("revision-mismatch", f"Approve the exact current revision {observed.revision}")
    if not (source and source.strip()) or authority not in {"human", "delegated-assistant"}:
        raise RefusalError("approval-missing", "Record the exact native approval source and authority")
    if authority == "delegated-assistant" and not (delegation and delegation.strip()):
        raise RefusalError("approval-missing", "Delegated approval needs the human's scoped delegation source")
    if (
        observed.issue.lane == READY
        and observed.latest("approval") is not None
        and observed.approved(observed.revision) is None
    ):
        raise RefusalError("owner-conflict", "Ready approval repair cannot replace an existing approval")
    after = [lane_step(ctx.gh, ctx.issue, READY), label_step(ctx.gh, ctx.issue, ctx.settings.ready_label, True)]

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        if observed.issue.lane == READY and not approval_repairable(observed):
            raise RefusalError("owner-conflict", "Ready approval repair needs no prior approval, owner or reservation")
        data = _record(
            ctx,
            observed,
            "approval",
            observed.owner,
            observed.issue.lane or NOT_READY,
            READY,
            approval={
                "revision": observed.revision,
                "decision": "approved",
                "authority": authority,
                "source": source,
                "delegation": delegation or None,
            },
        )
        return data, after

    return _transition(ctx, "approve", observed, fresh, lambda _r: after)


def dispatch(ctx: Context, owner: str | None, refresh: bool = False, assistant: str | None = None) -> dict[str, Any]:
    """Without owner: reserve before native Lead creation, recording the originating Assistant chat (`assistant`,
    required for a new reservation). With owner: record the receipt, which copies it, and bind the worktree. A
    reservation an earlier kit recorded without an Assistant gets one from `assistant` through a superseding
    reservation (keeping its worktree snapshot, or taking a new one with `refresh`) before a receipt."""
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    gh, issue = ctx.gh, ctx.issue
    taken, binding_key = ctx.settings.taken_label, ctx.settings.binding_key
    _require_lane(observed, READY, command="dispatch")
    if observed.approved(observed.revision) is None:
        raise RefusalError("approval-missing", "Dispatch needs an approval of the current contract")
    reservation = observed.reservation
    existing = observed.receipt or reservation
    recorded = existing.data["dispatch"].get("assistant") if existing is not None else None
    if recorded is not None and assistant is not None and assistant != recorded:
        raise RefusalError("owner-conflict", "Dispatch cannot change its originating Assistant")
    if assistant is not None and chat_target(assistant) is None:
        raise RefusalError("wrong-context", "--assistant must be the exact originating Assistant chat link")
    destination = recorded or assistant
    # An earlier kit's reservation records no Assistant: a superseding reservation records it before any receipt.
    unbound = reservation is not None and recorded is None
    holder: list[Record] = []

    def supersede(worktrees: list[str]) -> dict[str, Any]:
        assert reservation is not None
        if destination is None:
            raise RefusalError(
                "wrong-context", "The reservation records no originating Assistant; pass --assistant with its chat link"
            )
        data = _record(
            ctx,
            observed,
            "dispatch",
            None,
            READY,
            READY,
            dispatch={
                "phase": "reservation",
                "revision": observed.revision,
                "worktrees": worktrees,
                "supersedes": reservation.url,
                "assistant": destination,
            },
        )
        changed = run_steps([record_step(gh, issue, data, holder), label_step(gh, issue, taken, True)])
        return finish(ctx, "dispatch", data["operation"], changed, evidence=[holder[0].url])

    if refresh:
        if owner is not None:
            raise RefusalError("illegal-transition", "Refresh cannot record a dispatch receipt")
        if observed.owner is not None:
            raise RefusalError("owner-conflict", "An owned dispatch cannot be refreshed")
        if reservation is None:
            raise RefusalError("illegal-transition", "Reserve the issue before refreshing its snapshot")
        if reservation.contract != observed.revision:
            raise RefusalError("revision-mismatch", "The contract changed after reservation")
        if observed.issue.blocked_by:
            raise RefusalError("blocked-dependency", f"Open prerequisites: {list(observed.issue.blocked_by)}")
        worktrees = [tree.path for tree in ctx.repo.worktrees()]
        if unbound or reservation.data["dispatch"]["worktrees"] != worktrees:
            return supersede(worktrees)
    if owner is None:
        if reservation is not None and unbound:
            return supersede(list(reservation.data["dispatch"]["worktrees"]))
        if reservation is not None:
            changed = run_steps([existing_step(reservation, holder), label_step(gh, issue, taken, True)])
            return finish(ctx, "dispatch", reservation.operation, changed, evidence=[reservation.url])
        if observed.issue.blocked_by:
            raise RefusalError("blocked-dependency", f"Open prerequisites: {list(observed.issue.blocked_by)}")
        if taken in observed.issue.labels or observed.owner is not None:
            raise RefusalError("owner-conflict", "The issue is already reserved or owned")
        if destination is None or chat_target(destination) is None:
            raise RefusalError(
                "wrong-context", "Dispatch requires --assistant with the originating Assistant chat link"
            )
        data = _record(
            ctx,
            observed,
            "dispatch",
            None,
            READY,
            READY,
            dispatch={
                "phase": "reservation",
                "revision": observed.revision,
                "worktrees": [tree.path for tree in ctx.repo.worktrees()],
                "assistant": destination,
            },
        )
        changed = run_steps([record_step(gh, issue, data, holder), label_step(gh, issue, taken, True)])
        return finish(ctx, "dispatch", data["operation"], changed, evidence=[holder[0].url])
    receipt = observed.receipt
    if receipt is not None and receipt.data["owner"] == owner:
        binding = receipt.data["dispatch"]["binding"]
        key = f"branch.{binding['branch']}.{binding_key}"
        changed = run_steps([existing_step(receipt, holder), (f"bind {key}", _binder(ctx, key))])
        return finish(ctx, "dispatch", receipt.operation, changed, evidence=[receipt.url], binding=binding["branch"])
    if reservation is None:
        raise RefusalError("illegal-transition", "Reserve the issue before recording a dispatch receipt")
    if unbound:
        raise RefusalError(
            "wrong-context", "The reservation records no originating Assistant; run dispatch --assistant LINK first"
        )
    if reservation.data["dispatch"]["revision"] != observed.revision:
        raise RefusalError("revision-mismatch", "The contract changed after reservation")
    before = set(reservation.data["dispatch"]["worktrees"])
    created = [tree for tree in ctx.repo.worktrees()[1:] if tree.path not in before and tree.branch]
    eligible = [
        tree for tree in created if ctx.repo.config_values(f"branch.{tree.branch}.{binding_key}") in ([], [str(issue)])
    ]
    if created and not eligible:
        raise RefusalError("owner-conflict", "All new linked worktrees are bound to another issue")
    created = eligible
    if len(created) != 1:
        raise RefusalError("wrong-context", f"Expected exactly one new linked worktree; found {len(created)}")
    branch, path = str(created[0].branch), created[0].path
    key = f"branch.{branch}.{binding_key}"
    if ctx.repo.config_values(key) not in ([], [str(issue)]):
        raise RefusalError("owner-conflict", f"{branch} is bound to another issue")
    data = _record(
        ctx,
        observed,
        "dispatch",
        owner,
        READY,
        READY,
        dispatch={
            "phase": "receipt",
            "revision": observed.revision,
            "binding": {"branch": branch, "worktree": path},
            "assistant": destination,
        },
    )

    changed = run_steps([record_step(gh, issue, data, holder), (f"bind {key}", _binder(ctx, key))])
    return finish(ctx, "dispatch", data["operation"], changed, evidence=[holder[0].url], binding=branch)


def _binder(ctx: Context, key: str) -> Callable[[], bool]:
    def bind() -> bool:
        values = ctx.repo.config_values(key)
        if values == [str(ctx.issue)]:
            return False
        if values:
            raise RefusalError("owner-conflict", f"{key} is bound to another issue")
        ctx.repo.set_config(key, str(ctx.issue))
        if ctx.repo.config_values(key) != [str(ctx.issue)]:
            raise UnavailableError(f"{key} readback failed")
        return True

    return bind


def _affected(old: WorkContract, new: WorkContract) -> list[str]:
    rows: dict[str, set[tuple[object, ...]]] = {}
    for label, contract in (("old", old), ("new", new)):
        for gate in contract.gates:
            rows.setdefault(gate.criterion, set()).add(
                (label, gate.required, gate.evaluator, gate.inputs, gate.pass_rule, gate.evidence)
            )
    changed = []
    for criterion, values in rows.items():
        before = {value[1:] for value in values if value[0] == "old"}
        after = {value[1:] for value in values if value[0] == "new"}
        if before != after:
            changed.append(criterion)
    return changed


def amend(ctx: Context, body: str, previous: str | None, approval: str | None) -> dict[str, Any]:
    """Replace the native body with an approved digest in Not ready or Needs input."""
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    gh, issue = ctx.gh, ctx.issue
    digest = revision(body)

    def replace_body() -> bool:
        if revision(gh.issue(issue).body) == digest:
            return False
        gh.edit_body(issue, body)
        if revision(gh.issue(issue).body) != digest:
            raise UnavailableError("contract body readback digest differs")
        return True

    pending = incomplete(observed)
    done = observed.latest("amendment")
    if pending is None and done is not None and done.contract == digest == observed.revision:
        return finish(ctx, "amend", done.operation, False, evidence=[done.url], contract=digest)
    if pending is not None and pending[0] == "amend":
        if pending[1].contract != digest:
            raise RefusalError("revision-mismatch", "The pending amendment approved a different body")
        changed = run_steps([("replace contract body", replace_body)])
        return finish(ctx, "amend", pending[1].operation, changed, evidence=[pending[1].url], contract=digest)
    _require_lane(observed, NOT_READY, NEEDS_INPUT, command="amend")
    if previous != observed.revision:
        raise RefusalError("revision-mismatch", f"The current revision is {observed.revision}")
    try:
        new = validate_contract(body, ctx.settings.default_branch)
    except ContractError as error:
        raise RefusalError("invalid-contract", str(error)) from error
    if post_merge_criteria(new):
        raise RefusalError("invalid-contract", "Required criteria must be provable before merge")
    if not (approval and approval.strip()):
        raise RefusalError("approval-missing", "Record the explicit approval source of the proposed digest")
    old_approval = observed.approved(observed.revision)
    data = new_record(
        "amendment",
        issue=issue,
        actor="assistant",
        owner=observed.owner,
        contract=digest,
        source=observed.issue.lane or NOT_READY,
        target=observed.issue.lane or NOT_READY,
        operation=ctx.new_id(),
        previous_contract=observed.revision,
        approval={"previous": old_approval.url if old_approval else None, "new": approval},
        affected=_affected(observed.contract, new) if observed.contract else list(required_criteria(new)),
    )
    holder: list[Record] = []
    changed = run_steps([record_step(gh, issue, data, holder), ("replace contract body", replace_body)])
    return finish(ctx, "amend", data["operation"], changed, evidence=[holder[0].url], contract=digest)


def shelve(ctx: Context, source: str | None) -> dict[str, Any]:
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    gh, issue = ctx.gh, ctx.issue
    settings = ctx.settings
    after = [
        label_step(gh, issue, settings.taken_label, False),
        label_step(gh, issue, settings.ready_label, False),
        lane_step(gh, issue, NOT_READY),
    ]

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, NEEDS_INPUT, command="shelve")
        if not (source and source.strip()):
            raise RefusalError("approval-missing", "Record the human shelving decision source")
        if observed.pause is None or observed.pause_request is not None:
            raise RefusalError("unresolved-wait", "The pause is not settled in Needs input")
        pr = observed.pr
        if (
            (pr is not None and settings.queue_label in pr.labels)
            or stamp_record(observed) is not None
            or (observed.statuses.get(settings.slot_context) or Status("", "", "", "", "")).state == "pending"
            or active_runs(observed)
        ):
            raise RefusalError("queue-active", "A queue entry or PR run is still active")
        receipt = observed.receipt
        data = _record(
            ctx,
            observed,
            "shelve",
            observed.owner,
            NEEDS_INPUT,
            NOT_READY,
            evidence=_work_refs(observed),
            shelve={
                "source": source,
                "previous_owner": observed.owner,
                "branch": receipt.data["dispatch"]["binding"]["branch"] if receipt else None,
                "pr": pr.number if pr else None,
            },
        )
        return data, after

    return _transition(ctx, "shelve", observed, fresh, lambda _r: after)


def withdraw(ctx: Context, source: str | None) -> dict[str, Any]:
    """Ready to Not ready before dispatch on a recorded human decision; re-entry needs a new approval."""
    assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    gh, issue, settings = ctx.gh, ctx.issue, ctx.settings
    after = [label_step(gh, issue, settings.ready_label, False), lane_step(gh, issue, NOT_READY)]

    def fresh(_holder: list[Record]) -> tuple[dict[str, Any], list[Step]]:
        _require_lane(observed, READY, command="withdraw")
        if not (source and source.strip()):
            raise RefusalError("approval-missing", "Record the human withdrawal decision source")
        if (
            observed.owner is not None
            or observed.reservation is not None
            or settings.taken_label in observed.issue.labels
        ):
            raise RefusalError("owner-conflict", "A dispatch reservation or owner exists; withdraw before dispatch")
        approval = observed.approved(observed.revision)
        data = _record(
            ctx,
            observed,
            "withdraw",
            None,
            READY,
            NOT_READY,
            withdraw={"source": source, "approval": approval.url if approval else None},
        )
        return data, after

    return _transition(ctx, "withdraw", observed, fresh, lambda _r: after)


def status(ctx: Context) -> dict[str, Any]:
    """Read-only: observed state, discrepancies and this role's allowed commands; never writes."""
    if ctx.role == "lead":
        lead_observe(ctx, wait_for_dispatch=True)
    else:
        assistant_checkout(ctx)
    observed = observe(ctx.gh, ctx.issue)
    derived = derive(observed, ctx.role)
    waiting = None
    if derived["phase"] == "ci":
        slot = observed.statuses.get(ctx.settings.slot_context)
        waiting = host_offline(ctx.gh, holder_run(observed.runs, slot, ctx.settings.pr_workflow))
    return result(
        "status",
        ctx.issue,
        state=derived["state"],
        phase=derived["phase"],
        allowed=derived["allowed_commands"],
        consistent=derived["consistent"],
        discrepancies=derived["discrepancies"],
        facts=derived["facts"],
        waiting=waiting,
        **reporting(observed, ctx.role),
    )


def cli_context(cwd: str, issue: int, role: str) -> Context:
    """A role CLI's context for the checkout at `cwd`, loading the repository configuration once. Outside a Git
    checkout it refuses `wrong-context`; an unreadable configuration is unavailable. No local-proof policy is
    installed: `local_proof`/`check_commands` stay None, so no particular command is required."""
    repo = GitRepo(cwd)
    try:
        top = repo.toplevel()
    except UnavailableError as error:
        raise RefusalError("wrong-context", f"Git context is unreadable: {error}") from error
    return Context(GhClient(load_settings(top)), repo, issue, role)


def cli_failure(command: str, issue: int, error: RefusalError | UnavailableError) -> dict[str, Any]:
    """The result of a CLI whose context could not be built: a refusal, or unavailable configuration."""
    if isinstance(error, RefusalError):
        refusal = {"code": error.code, "reason": error.reason, "retryable": error.retryable}
        return result(command, issue, ok=False, refusal=refusal)
    refusal = {"code": "state-unavailable", "reason": str(error), "retryable": True}
    return result(command, issue, ok=False, refusal=refusal, remaining=[])


def emit(value: dict[str, Any]) -> int:
    print(json.dumps(value, sort_keys=True))
    return exit_code(value)

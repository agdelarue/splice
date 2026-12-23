"""`splice.py repair`: the separately authorized repair of this repository's past publications (PRIV-REPAIR-1..17,
PRIV-USAGE-7..9, REPAIR-1..7), the only route by which SPLICE edits an earlier public record for privacy.

Without `--apply` it inventories this repository's issue and pull request bodies and conversation comments, its
commit messages and committed workstation facts. Only protected values are findings: values failing the publication
check, the owners, worktree bindings and chat links an earlier release recorded, quoted human questions and replies
in earlier record fields and the spans the human marks protected (`--protect ID=START:END`); usage records that
published only Budget accounting are listed for restoration from this clone's held detail, or as unavailable. Values
an earlier repair wrote are repaired, not findings. Each item names its kind, categories and disposition, the
`sha256:` digests of its text's current and replacement bytes and a plan of replacement values; the original values
appear only in the result's private section. The stored preview, which replaces any earlier one, holds the items, two
mappings (each chat route's digest to its `agent-host-session://withheld/` placeholder, each start checkpoint's
original-owner digest) and per issue the digests of what readers derived before the repair began, never original
text. `--decide ID=DISPOSITION`, `--summary ID=FILE` and `--protect ID=START:END` state the human's dispositions,
approved decision summaries and protected spans, yielding a new preview with a new digest.

`--apply --preview DIGEST` edits, under the repository's queue lease and only while no delivery is active, the texts
of exactly that preview whose current bytes and recomputed replacement still equal those previewed, journaling each
edit privately, verifying it by readback, attesting each edited issue body and mirroring each restored usage record to
its Project item; held usage detail is deleted once its restoration is verified or its decline applied. It never
edits revisions, comments it cannot edit, other repositories or Git history, and never claims a value is erased.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol

from delivery import lifecycle, publication
from delivery import private_state as pstate
from delivery import usage as session_usage
from delivery.github import (
    APPROVED,
    INPUT_NEEDED,
    MERGING,
    WORKING,
    Comment,
    GitHub,
    Issue,
    Settings,
    UnavailableError,
)

KINDS = (
    "current",
    "history",
    "ambiguous",
    "unreachable",
    "committed",
    "usage-restore",
    "usage-unavailable",
    "usage-nulled",
)
# The dispositions that change a text on apply; `keep`, `decline`, `undecided` and `report` change none.
EDITS = frozenset({"replace", "summary", "withhold", "restore"})
DISPOSITIONS = ("replace", "keep", "summary", "withhold", "restore", "decline", "undecided", "report")
UNDECIDED, REPORT = "undecided", "report"
NOT_IDLE = "repair-not-idle"
STALE = "preview-stale"
STATEMENT = (
    "Repair edits only the current text of this repository's issue and pull request bodies and conversation "
    "comments. GitHub's edit history, notifications already sent, copies in other repositories or anywhere else, "
    "pull request review comments and Git history may still hold the original values: repair erases none of them."
)
QUESTION, REPLY = "withheld:raw-question", "withheld:raw-reply"
WORKTREE = "withheld:local-path"
MARKED = "withheld:human-marked"
ROUTE_PLACEHOLDER = "agent-host-session://withheld/"
OWNER_PATHS = (("owner",), ("shelve", "previous_owner"), ("report", "content", "lead"))
QUOTE_FIELDS = frozenset({("intervention", "question"), ("report", "notification", "question"), ("answer", "quote")})
BINDING = ("acknowledgement", "binding", "worktree")
# The record kinds whose chat links readers compare or require as chat URIs (REPAIR-7).
CHAT_KINDS = frozenset({"dispatch", "pause", "answer", "report", "approval", "ack"})
DETAIL = session_usage.DETAIL_FIELDS
RECORD = re.compile(re.escape(lifecycle.MARKER) + r"\n```json\n(.*)\n```\n?", re.DOTALL)


def digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_json(body: str) -> Any:
    """The JSON of an exact record comment; ValueError for any other text."""
    match = RECORD.fullmatch(body)
    if match is None:
        raise ValueError("not an exact delivery record")
    return json.loads(match[1])


@dataclass(frozen=True)
class Text:
    """One editable current text: an issue or pull request body (`issue:N`) or a conversation comment
    (`comment:ID`), with the earlier revisions GitHub's edit history holds, when readable."""

    key: str
    id: int
    url: str
    issue: int
    body: str
    author: str
    created_at: str = ""
    labels: frozenset[str] = frozenset()
    state: str = "open"
    pull: bool = False
    history: tuple[str, ...] = ()

    @property
    def is_body(self) -> bool:
        return self.key.startswith("issue:")


class Source(Protocol):
    """This repository's texts on GitHub, as the human's own `gh` reads and edits them."""

    def texts(self) -> list[Text]: ...
    def read(self, text: Text) -> str: ...
    def write(self, text: Text, body: str) -> None: ...
    def can_edit(self, text: Text) -> bool: ...
    def references(self, issue: int) -> list[str]: ...
    def viewer(self) -> str: ...


class UsageError(ValueError):
    """The command line names something the preview does not hold, or a disposition it cannot take."""


class Ambiguous(ValueError):
    """No deterministic replacement keeps this record valid."""


# Reading and replacing values of a record's JSON in place (REPAIR-2) ----------------------------------------------


@dataclass(frozen=True)
class Leaf:
    """One value of a record's JSON text: its path (keys and list indices), its span in the text and its value."""

    path: tuple[str | int, ...]
    start: int
    end: int
    value: Any


def leaves(text: str) -> list[Leaf]:
    """Every value of the JSON `text`, containers included, with its exact span; every other byte stays as recorded."""
    decoder = json.JSONDecoder()
    found: list[Leaf] = []

    def blank(pos: int) -> int:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        return pos

    def value(pos: int, path: tuple[str | int, ...]) -> int:
        pos = blank(pos)
        start = pos
        if text[pos] == "{":
            pos = blank(pos + 1)
            while text[pos] != "}":
                key, end = decoder.raw_decode(text, pos)
                pos = blank(end)
                if text[pos] != ":":
                    raise Ambiguous("unreadable record object")
                pos = blank(value(pos + 1, (*path, str(key))))
                if text[pos] != ",":
                    break
                pos = blank(pos + 1)
            if text[pos] != "}":
                raise Ambiguous("unclosed record object")
            end = pos + 1
        elif text[pos] == "[":
            pos = blank(pos + 1)
            index = 0
            while text[pos] != "]":
                pos = blank(value(pos, (*path, index)))
                index += 1
                if text[pos] != ",":
                    break
                pos = blank(pos + 1)
            if text[pos] != "]":
                raise Ambiguous("unclosed record array")
            end = pos + 1
        else:
            _item, end = decoder.raw_decode(text, pos)
        found.append(Leaf(path, start, end, json.loads(text[start:end])))
        return end

    try:
        if blank(value(0, ())) != len(text):
            raise Ambiguous("trailing record data")
    except (ValueError, IndexError) as error:
        raise Ambiguous(f"unreadable record: {error}") from error
    return found


def _overlap(ranges: list[tuple[int, int]]) -> bool:
    ordered = sorted(ranges)
    return any(a[1] > b[0] for a, b in zip(ordered, ordered[1:], strict=False))


def _within(value: str, entries: list[dict[str, Any]]) -> str:
    """A string with each planned character range replaced, after checking they do not overlap."""
    ranges = [(int(entry["range"][0]), int(entry["range"][1])) for entry in entries]
    if _overlap(ranges) or any(not 0 <= start < end <= len(value) for start, end in ranges):
        raise ValueError("planned ranges overlap or fall outside the value")
    for entry in sorted(entries, key=lambda item: -int(item["range"][0])):
        start, end = entry["range"]
        value = value[:start] + str(entry["value"]) + value[end:]
    return value


def restored(usage: dict[str, Any], held: dict[str, Any]) -> dict[str, Any]:
    """The usage record with `schema: 1` and the held measurements, every other field unchanged (REPAIR-4)."""
    return {**usage, "schema": 1, **{key: held.get(key) for key in DETAIL}}


def apply_plan(body: str, entries: list[dict[str, Any]], held: dict[str, dict[str, Any]]) -> str:
    """The text with the plan's replacement values in place: JSON paths of a record, or character ranges of free
    text. ValueError when the plan does not fit the text."""
    if not entries:
        return body
    if all("path" not in entry for entry in entries):
        return _within(body, entries)
    match = RECORD.fullmatch(body)
    if match is None or any("path" not in entry for entry in entries):
        raise ValueError("a record plan for a text that is not an exact record")
    inner = match[1]
    spans = {leaf.path: leaf for leaf in leaves(inner)}
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for entry in entries:
        grouped.setdefault(tuple(entry["path"]), []).append(entry)
    changes: list[tuple[int, int, str]] = []
    for path, items in grouped.items():
        leaf = spans.get(path)
        if leaf is None:
            raise ValueError("a planned path the record lacks")
        if any("restore" in item for item in items):
            detail = held.get(str(items[0]["restore"]))
            if len(items) != 1 or not isinstance(leaf.value, dict) or detail is None:
                raise ValueError("a restoration without its held detail")
            new: Any = restored(leaf.value, detail)
        elif any("range" in item for item in items):
            if not isinstance(leaf.value, str) or any("range" not in item for item in items):
                raise ValueError("a range planned in a value that is not text")
            new = _within(leaf.value, items)
        elif len(items) == 1:
            new = items[0]["value"]
        else:
            raise ValueError("two replacements for one value")
        changes.append((leaf.start, leaf.end, lifecycle.compact(new)))
    if _overlap([(start, end) for start, end, _new in changes]):
        raise ValueError("planned values overlap")
    for start, end, new in sorted(changes, reverse=True):
        inner = inner[:start] + new + inner[end:]
    return body[: match.start(1)] + inner + body[match.end(1) :]


# Derived state stays the same (PRIV-REPAIR-7, REPAIR-2) ---------------------------------------------------------------


def derivation(settings: Settings, issue: Issue, comments: list[Comment]) -> str:
    """Everything readers derive from an issue's records: ownership and owner equality, the started and reserving
    records, acknowledged and approved revisions, proof subjects, pauses and their resolution, flags, closure and
    spend. Repairs must leave it unchanged."""
    records, malformed = lifecycle.read_records(comments, issue.number, settings.trusted_authors)
    observed = lifecycle.Observed(settings, issue, records, malformed, lifecycle.revision(issue.body), None, [], None)

    def url(record: lifecycle.Record | None) -> str | None:
        return None if record is None else record.url

    facts = {
        "malformed": len(malformed),
        "records": [
            [r.id, r.kind, r.data["owner"], r.contract, r.data["subject"], r.source, r.target] for r in records
        ],
        "revisions": [
            [r.id, r.data[r.kind].get("revision")]
            for r in records
            if isinstance(r.data.get(r.kind), dict) and "revision" in r.data[r.kind]
        ],
        "start": url(observed.start),
        "reservation": url(observed.reservation),
        "owner": observed.owner,
        "acknowledged": observed.acknowledged,
        "proof": url(observed.proof),
        "pause": url(observed.pause),
        "queue": url(observed.queue),
        "unreported": [[flag, event.url] for flag, event in observed.unreported],
        "out_of_order": [r.url for r in lifecycle.out_of_order_answers(records)],
        "owner_conflict": observed.owner_conflict,
        "closed": [[a.url, observed.closed(a)] for a in records if a.kind == "acceptance"],
        "usage": [
            [r.id, r.data["usage"]["credits_used"], r.data["usage"]["coverage"]] for r in records if r.kind == "usage"
        ],
        "spend": lifecycle.earlier_spend(observed, None),
    }
    return json.dumps(facts, sort_keys=True, default=str)


def _issue_of(texts: list[Text]) -> Issue:
    body = next((t for t in texts if t.is_body), texts[0])
    return Issue(body.issue, body.url, "", body.body if body.is_body else "", body.state, body.labels, None)


def _comments(texts: list[Text], bodies: dict[str, str] | None = None) -> list[Comment]:
    return sorted(
        (
            Comment(t.id, t.url, (bodies or {}).get(t.key, t.body), t.author, t.created_at)
            for t in texts
            if not t.is_body
        ),
        key=lambda comment: comment.id,
    )


def fingerprint(settings: Settings, texts: list[Text], edits: dict[str, str] | None = None) -> str:
    """The digest of what readers derive from one issue's records, with these record edits in place. The body is left
    out: a body repair is a revision change attested on its own (REPAIR-6)."""
    records = {key: body for key, body in (edits or {}).items() if not key.startswith("issue:")}
    issue = _issue_of(texts)
    issue = Issue(issue.number, issue.url, "", "", issue.state, issue.labels, None)
    return digest(derivation(settings, issue, _comments(texts, records)))


# The two stored mappings (REPAIR-2, REPAIR-7) ------------------------------------------------------------------------


@dataclass
class Mappings:
    """Per issue: each original chat route's digest to its placeholder, and each start checkpoint's id to the digest
    of its original owner. Both are stored with the preview before any edit and reused by every later preview and
    run, so one original always gets the same replacement and a record finds its start after that start is
    repaired."""

    routes: dict[str, dict[str, str]] = field(default_factory=dict)
    owners: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def merged(cls, previews: list[dict[str, Any]]) -> Mappings:
        found = cls()
        for preview in previews:
            stored = preview.get("mappings") or {}
            for name in ("routes", "owners"):
                for issue, table in (stored.get(name) or {}).items():
                    mine = getattr(found, name).setdefault(str(issue), {})
                    for key, value in table.items():
                        mine.setdefault(str(key), str(value))
        return found

    def as_json(self) -> dict[str, Any]:
        return {"routes": self.routes, "owners": self.owners}

    def placeholder(self, issue: int, route: str) -> str:
        table = self.routes.setdefault(str(issue), {})
        key = digest(route)
        if key not in table:
            taken = set(table.values())
            value = ROUTE_PLACEHOLDER + secrets.token_hex(16)
            while value in taken:
                value = ROUTE_PLACEHOLDER + secrets.token_hex(16)
            table[key] = value
        return table[key]

    def start(self, issue: int, start: int, owner: str) -> None:
        self.owners.setdefault(str(issue), {}).setdefault(str(start), digest(owner))

    def owner(self, issue: int, value: str, record: int) -> str | None:
        """`legacy:<id>` of the latest start checkpoint at or before the record whose original owner was this value."""
        wanted = digest(value)
        starts = [
            int(s) for s, owner in self.owners.get(str(issue), {}).items() if owner == wanted and int(s) <= record
        ]
        return f"legacy:{max(starts)}" if starts else None


# The inventory (PRIV-REPAIR-2, -3, -9, -15, -17, PRIV-USAGE-7) -------------------------------------------------------


@dataclass
class Part:
    """One preview item of a current text: its findings, the dispositions the human may state, its default and its
    plan entries; `originals` (private output only) holds the values it replaces."""

    text: Text
    id: int | str
    kind: str
    categories: list[str]
    choices: tuple[str, ...]
    default: str
    plan: list[dict[str, Any]]
    originals: list[dict[str, Any]] = field(default_factory=list)
    # `question` or `reply` for a quoted human question or reply, with the digest of its value.
    quote: str | None = None
    value: str | None = None
    event: str | None = None


@dataclass
class Scope:
    """What one inventory reads besides the texts: settings, this workstation's facts, the stored mappings, the
    summaries earlier repairs wrote and the usage detail this clone holds."""

    settings: Settings
    facts: publication.Locals
    mappings: Mappings
    known: frozenset[str] = frozenset()
    held: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Per issue, the digests of what readers derived before this repair began: carried from the stored preview so a
    # new preview after an interrupted run still binds the original state (REPAIR-2).
    baselines: dict[str, list[str]] = field(default_factory=dict)

    @property
    def digest_label(self) -> str:
        return self.settings.config.get("labels", {}).get("learningsDigest") or "learnings-digest"


def _path_owner(value: object) -> bool:
    return (
        isinstance(value, str)
        and pstate.ASSIGNMENT.fullmatch(value) is None
        and pstate.LEGACY_OWNER.fullmatch(value) is None
        and pstate.REFERENCE.fullmatch(value) is None
        and not value.startswith("withheld:")
    )


def _quote(data: dict[str, Any], path: tuple[str | int, ...]) -> str | None:
    """`question` or `reply` for a field in which an earlier release quoted the human."""
    kind = data["kind"]
    if kind == "pause" and path == ("intervention", "question") and "lead_chat" in data.get("intervention", {}):
        return "question"
    if kind == "report" and path == ("report", "notification", "question"):
        return "question"
    if kind == "answer" and path == ("answer", "quote"):
        return "reply"
    return None


def _repaired(value: str, known: frozenset[str]) -> bool:
    """A value an earlier repair wrote: a placeholder, an owner id, a private reference or an approved summary."""
    return (
        value.startswith(("withheld:", "legacy:", "private:", ROUTE_PLACEHOLDER))
        or publication.WITHHELD_ROUTE.fullmatch(value) is not None
        or value in known
    )


def _sums(held: dict[str, Any], usage: dict[str, Any]) -> bool:
    """The held per-model credits sum to the record's total at its recorded precision, when both are recorded."""
    models, total = held.get("models_used"), usage.get("credits_used")
    if not isinstance(models, dict) or total is None:
        return True
    try:
        exact = Decimal(str(total))
        places = max(0, -int(exact.as_tuple().exponent))
        step = Decimal(1).scaleb(-places)
        added = sum((Decimal(str(value)) for value in models.values()), Decimal(0))
        return added.quantize(step) == exact.quantize(step)
    except (InvalidOperation, TypeError, ValueError):
        return False


def _nulled(usage: dict[str, Any]) -> list[str]:
    """The measurements of a complete schema 1 usage record an earlier repair replaced with null."""
    found = []
    for key in DETAIL:
        value = usage.get(key)
        if value is None or (isinstance(value, dict) and any(item is None for item in value.values())):
            found.append(key)
    return found


def _span_entries(value: str, facts: publication.Locals) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """The failing spans of one string as range entries, their categories and their original values."""
    found = publication.spans(value, facts)
    entries = [{"range": [start, end], "value": f"withheld:{category}"} for start, end, category in found]
    return entries, [category for _s, _e, category in found], [value[start:end] for start, end, _c in found]


def _marked(text: Text, start: int, end: int, inner: tuple[str, int] | None) -> dict[str, Any]:
    """The plan entry replacing a span the human marked protected: a character range of free text, or the same range
    inside one string value of a record."""
    if not 0 <= start < end <= len(text.body):
        raise UsageError(f"--protect {text.id}={start}:{end} falls outside the item's text")
    if inner is None:
        return {"range": [start, end], "value": MARKED}
    raw, offset = inner
    first, last = start - offset, end - offset
    for leaf in leaves(raw):
        if isinstance(leaf.value, str) and leaf.start < first and last < leaf.end:
            piece = raw[first:last]
            if "\\" in piece or '"' in piece:
                break
            try:
                prefix = json.loads('"' + raw[leaf.start + 1 : first] + '"')
            except ValueError:
                break
            return {"path": list(leaf.path), "range": [len(prefix), len(prefix) + len(piece)], "value": MARKED}
    raise UsageError(f"--protect {text.id}={start}:{end} must lie inside one text value of the record")


def text_parts(
    text: Text,
    scope: Scope,
    data: dict[str, Any] | None,
    malformed: bool,
    decisions: set[str],
    protect: list[tuple[int, int]],
) -> list[Part]:
    """The preview items of one current text; Ambiguous when an earlier owner has no start to name it, the record is
    unreadable or the replacement would be no valid record."""
    facts = scope.facts
    undecided = text.url in decisions or scope.digest_label in text.labels
    base_default = UNDECIDED if undecided else "replace"
    if data is None:
        if malformed and (publication.spans(text.body, facts) or protect):
            raise Ambiguous("a malformed record")
        entries, categories, originals = _span_entries(text.body, facts)
        parts = []
        if entries:
            parts.append(
                Part(
                    text,
                    text.id,
                    "current",
                    list(dict.fromkeys(categories)),
                    ("replace", "keep"),
                    base_default,
                    entries,
                    [{"at": e["range"], "original": o} for e, o in zip(entries, originals, strict=True)],
                )
            )
        for start, end in protect:
            mark = _marked(text, start, end, None)
            if _overlap([(start, end), *((e["range"][0], e["range"][1]) for e in entries)]):
                raise UsageError(f"--protect {text.id}={start}:{end} overlaps a listed finding")
            parts.append(
                Part(
                    text,
                    f"{text.id}/{start}-{end}",
                    "current",
                    ["human-marked"],
                    ("replace", "keep"),
                    "replace",
                    [mark],
                    [{"at": [start, end], "original": text.body[start:end]}],
                )
            )
        return parts
    match = RECORD.fullmatch(text.body)
    assert match is not None
    inner = match[1]
    kind, issue = data["kind"], text.issue
    base: list[dict[str, Any]] = []
    categories: list[str] = []
    originals: list[dict[str, Any]] = []
    parts: list[Part] = []
    for leaf in leaves(inner):
        path, value = leaf.path, leaf.value
        if isinstance(value, dict | list):
            continue
        quote = _quote(data, path)
        if quote is not None:
            if isinstance(value, str) and not _repaired(value, scope.known):
                parts.append(
                    Part(
                        text,
                        f"{text.id}/{'.'.join(map(str, path))}",
                        "current",
                        [f"raw-{quote}"],
                        ("keep", "summary", "withhold"),
                        UNDECIDED,
                        [{"path": list(path), "value": None}],
                        [{"at": list(path), "original": value}],
                        quote,
                        digest(value),
                        data.get("answer", {}).get("event")
                        if quote == "reply"
                        else (text.url if kind == "pause" else data["report"]["event"]),
                    )
                )
            continue
        if kind == "acceptance" and path == ("decision_record", "text"):
            if isinstance(value, str) and (found := _span_entries(value, facts))[0]:
                entries, found_categories, found_originals = found
                parts.append(
                    Part(
                        text,
                        f"{text.id}/decision_record.text",
                        "current",
                        list(dict.fromkeys(found_categories)),
                        ("replace", "keep"),
                        UNDECIDED,
                        [{"path": list(path), **entry} for entry in entries],
                        [
                            {"at": [*path, *e["range"]], "original": o}
                            for e, o in zip(entries, found_originals, strict=True)
                        ],
                    )
                )
            continue
        if kind == "usage" and path[:1] == ("usage",):
            continue  # usage measurements are never findings (PRIV-REPAIR-15)
        new: Any = None
        if path in OWNER_PATHS and _path_owner(value):
            new = scope.mappings.owner(issue, str(value), text.id)
            if new is None:
                raise Ambiguous("an earlier owner with no start checkpoint naming it")
            categories.append("local-path")
        elif path == BINDING and isinstance(value, str) and value != WORKTREE:
            new = WORKTREE
            categories.append("local-path")
        elif (
            isinstance(value, str)
            and kind in CHAT_KINDS
            and lifecycle.chat_target(value) is not None
            and not _repaired(value, frozenset())
        ):
            new = scope.mappings.placeholder(issue, value)
            categories.append("chat-route")
        elif isinstance(value, str):
            entries, found_categories, found_originals = _span_entries(value, facts)
            if entries:
                base.extend({"path": list(path), **entry} for entry in entries)
                categories.extend(found_categories)
                originals.extend(
                    {"at": [*path, *e["range"]], "original": o} for e, o in zip(entries, found_originals, strict=True)
                )
            continue
        if new is not None and new != value:
            base.append({"path": list(path), "value": new})
            originals.append({"at": list(path), "original": value})
    if base:
        parts.insert(
            0,
            Part(
                text,
                text.id,
                "current",
                list(dict.fromkeys(categories)),
                ("replace", "keep"),
                base_default,
                base,
                originals,
            ),
        )
    for start, end in protect:
        mark = _marked(text, start, end, (inner, match.start(1)))
        taken = [
            entry
            for part in parts
            for entry in part.plan
            if entry.get("path") == mark["path"]
            and ("range" not in entry or _overlap([tuple(entry["range"]), tuple(mark["range"])]))
        ]
        if taken:
            raise UsageError(f"--protect {text.id}={start}:{end} overlaps a listed finding")
        parts.append(
            Part(
                text,
                f"{text.id}/{start}-{end}",
                "current",
                ["human-marked"],
                ("replace", "keep"),
                "replace",
                [mark],
                [{"at": [start, end], "original": text.body[start:end]}],
            )
        )
    if kind == "usage":
        parts.extend(_usage_parts(text, data["usage"], scope))
    # The deterministic replacements alone must keep the record valid; a human's decisions are checked later.
    deterministic = [entry for part in parts if part.default == "replace" for entry in part.plan]
    try:
        lifecycle.check_record(record_json(apply_plan(text.body, deterministic, {})), issue)
    except (ValueError, TypeError) as error:
        raise Ambiguous(f"the replacement is no valid record: {error}") from error
    return parts


def _usage_parts(text: Text, usage: dict[str, Any], scope: Scope) -> list[Part]:
    """A usage record publishing only Budget accounting: a restoration when this clone holds its own acceptance's
    detail for the same issue, agreeing with its total; otherwise unavailable usage. A complete record whose detail an
    earlier repair nulled is reported missing (PRIV-USAGE-7, REPAIR-4, PRIV-REPAIR-17)."""
    part_id = f"{text.id}/usage"
    if usage.get("schema") == 2:
        event = str(usage.get("event"))
        held = scope.held.get(event)
        mine = held is not None and held.get("issue") == usage.get("issue")
        if held is not None and mine and _sums(held, usage):
            return [
                Part(
                    text,
                    part_id,
                    "usage-restore",
                    list(DETAIL),
                    ("restore", "decline"),
                    UNDECIDED,
                    [{"path": ["usage"], "restore": event}],
                    [{"at": ["usage"], "held": {key: held.get(key) for key in DETAIL}}],
                    event=event,
                )
            ]
        reasons = ["detail-mismatch"] if held is not None and mine else []
        choices = ("decline",) if held is not None else ()
        return [Part(text, part_id, "usage-unavailable", [*DETAIL, *reasons], choices, REPORT, [], event=event)]
    if usage.get("schema") == 1 and usage.get("coverage") == "complete" and (nulled := _nulled(usage)):
        return [Part(text, part_id, "usage-nulled", nulled, (), REPORT, [])]
    return []


def _ident(value: str) -> int | str:
    return int(value) if value.isdigit() else value


def _text_of(item_id: int | str) -> int:
    return int(str(item_id).split("/", 1)[0])


@dataclass
class Plan:
    """One inventory with the human's dispositions: its items, their originals (private output), each text's
    replacement, the dispositions refused, and the record edits that would change what readers derive."""

    items: list[dict[str, Any]]
    originals: dict[str, list[dict[str, Any]]]
    targets: dict[str, str]
    refused: list[dict[str, Any]]
    dependent: set[str]
    texts: dict[str, Text]
    invalid: set[str] = field(default_factory=set)
    baselines: dict[str, list[str]] = field(default_factory=dict)


def _support(
    refs: list[str],
    records: dict[int, dict[str, Any]],
    summaries: dict[int | str, str],
    changing: set[str],
    known: frozenset[str],
) -> list[dict[str, str]]:
    """The human judges meaning. Bind each of their four citations to surviving public text, never its wording."""
    if len(refs) != 4:
        return []
    support = []
    for ref in refs:
        number, _, field_path = ref.partition("/")
        if not re.fullmatch(r"[1-9][0-9]*/\w+(?:\.\w+)*", ref):
            return []
        value: Any = records.get(int(number))
        path = field_path.split(".")
        for key in path:
            if isinstance(value, dict):
                value = value.get(key)
            elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", key) and int(key) < len(value):
                value = value[int(key)]
            else:
                return []
        if tuple(path) in QUOTE_FIELDS:
            if ref in summaries:
                value = summaries[ref].strip()
            elif not isinstance(value, str) or value not in known:
                return []
        elif ref in changing:
            return []
        if not isinstance(value, str) or not value.strip() or _repaired(value, frozenset()):
            return []
        support.append({"field": ref, "digest": digest(value)})
    return support


def inventory(
    texts: list[Text],
    scope: Scope,
    references: Callable[[int], list[str]],
    committed: list[Committed],
    decisions: dict[int | str, str] | None = None,
    summaries: dict[int | str, str] | None = None,
    protect: dict[int, list[tuple[int, int]]] | None = None,
    strict: bool = True,
) -> Plan:
    """The preview items in id order: current text repair can edit, usage restorations, edit history, ambiguous
    material, unavailable and nulled usage, copies in other repositories and Git history. `strict` refuses unknown
    items and invalid dispositions; otherwise (recomputing on apply) a text whose plan no longer fits is invalid."""
    decisions, summaries, protect = decisions or {}, summaries or {}, protect or {}
    trusted = scope.settings.trusted_authors
    grouped: dict[int, list[Text]] = {}
    for text in texts:
        grouped.setdefault(text.issue, []).append(text)
    items: list[dict[str, Any]] = []
    originals: dict[str, list[dict[str, Any]]] = {}
    targets: dict[str, str] = {}
    refused: list[dict[str, Any]] = []
    dependent: set[str] = set()
    invalid: set[str] = set()
    baselines: dict[str, list[str]] = {}
    seen: set[int | str] = set()
    for number, issue_texts in sorted(grouped.items()):
        records: dict[int, dict[str, Any]] = {}
        malformed: set[int] = set()
        for text in issue_texts:
            if text.is_body or not text.body.startswith(lifecycle.MARKER) or text.author not in trusted:
                continue
            try:
                record = lifecycle.parse_record(
                    Comment(text.id, text.url, text.body, text.author, text.created_at), number, trusted
                )
                match = RECORD.fullmatch(text.body)
                if record is not None and match is not None:
                    records[text.id] = json.loads(match[1])
            except ValueError:
                malformed.add(text.id)
        for record_id, data in sorted(records.items()):
            if data["kind"] == "acknowledgement" and _path_owner(data.get("owner")):
                scope.mappings.start(number, record_id, str(data["owner"]))
        decision_urls = {
            str(data["decision_record"]["url"])
            for data in records.values()
            if data["kind"] == "acceptance" and isinstance(data.get("decision_record"), dict)
        }
        parts: dict[str, list[Part]] = {}
        ambiguous: dict[str, list[str]] = {}
        for text in sorted(issue_texts, key=lambda t: (not t.is_body, t.id)):
            try:
                found = text_parts(
                    text,
                    scope,
                    records.get(text.id),
                    text.id in malformed,
                    decision_urls,
                    protect.get(text.id, []),
                )
            except Ambiguous:
                data = records.get(text.id)
                ambiguous[text.key] = [
                    item["category"] for item in publication.findings(data or text.body, scope.facts)
                ] or ["local-path"]
                continue
            except UsageError:
                if strict:
                    raise
                invalid.add(text.key)
                continue
            if found:
                parts[text.key] = found
        # What readers derived before this repair began: the edits that land must leave it unchanged (REPAIR-2).
        accepted: list[str] = []
        if parts:
            current = fingerprint(scope.settings, issue_texts)
            accepted = list(dict.fromkeys([*scope.baselines.get(str(number), []), current]))
            baselines[str(number)] = accepted
        # Each withholding cites the surviving decision, authority, effect and reason (PRIV-REPAIR-9).
        chosen: dict[int | str, str] = {}
        citations: dict[int | str, list[str]] = {}
        for found in parts.values():
            for part in found:
                seen.add(part.id)
                wanted = decisions.get(part.id) or ("summary" if part.id in summaries else None)
                if wanted and wanted.startswith("withhold:"):
                    citations[part.id] = wanted.removeprefix("withhold:").split(",")
                    wanted = "withhold"
                if wanted is not None and wanted not in part.choices and wanted != part.default:
                    if strict:
                        raise UsageError(f"item {part.id} takes {' or '.join(part.choices) or 'no disposition'}")
                    invalid.add(part.text.key)
                chosen[part.id] = wanted if wanted in part.choices else part.default
                if chosen[part.id] == "summary" and not summaries.get(part.id, "").strip():
                    if strict:
                        raise UsageError(f"item {part.id} needs --summary {part.id}=FILE with the approved summary")
                    invalid.add(part.text.key)
        changing = {
            f"{part.text.id}/{'.'.join(map(str, entry['path']))}"
            for found in parts.values()
            for part in found
            if chosen[part.id] in EDITS
            for entry in part.plan
            if "path" in entry
        }
        summarized = {
            (part.event, part.quote, part.value): str(part.id)
            for found in parts.values()
            for part in found
            if part.quote and part.event and chosen[part.id] == "summary"
        }
        for key, found in parts.items():
            text = by_key(issue_texts)[key]
            entries: list[dict[str, Any]] = []
            for part in found:
                disposition = chosen[part.id]
                plan = [dict(entry) for entry in part.plan]
                if part.quote is not None:
                    if disposition == "withhold":
                        copy = summarized.get((part.event, part.quote, part.value))
                        refs = citations.get(part.id, [copy] * 4 if copy else [])
                        support = _support(refs, records, summaries, changing, scope.known)
                        if support:
                            plan[0]["support"] = support
                    if disposition == "withhold" and not support:
                        refused.append(
                            {
                                "id": part.id,
                                "disposition": "withhold",
                                "reason": "no other public field or approved summary states this decision, its "
                                "authority, effect and reason: keep it or approve a decision summary",
                            }
                        )
                        disposition = UNDECIDED
                    value = {"summary": summaries.get(part.id, "").strip(), "withhold": None}.get(disposition)
                    if disposition == "withhold":
                        value = QUESTION if part.quote == "question" else REPLY
                    for entry in plan:
                        entry["value"] = value
                part.plan = plan
                part.default = disposition
                if disposition in EDITS:
                    entries.extend(plan)
            try:
                target = apply_plan(text.body, entries, scope.held)
                if RECORD.fullmatch(text.body) and text.author in trusted and not text.is_body and entries:
                    lifecycle.check_record(record_json(target), number)
            except (ValueError, TypeError) as error:
                if strict:
                    raise UsageError(f"the dispositions for {text.url} leave no valid record: {error}") from error
                invalid.add(key)
                continue
            if target != text.body:
                targets[key] = target
        records_landing = {
            k: v for k, v in targets.items() if k in parts and by_key(issue_texts)[k].body.startswith(lifecycle.MARKER)
        }
        if records_landing and fingerprint(scope.settings, issue_texts, records_landing) not in accepted:
            dependent |= set(records_landing)
        issue_urls = {text.url for text in issue_texts}
        for text in issue_texts:
            found_parts = parts.get(text.key, [])
            target = targets.get(text.key)
            for part in found_parts:
                edits = part.default in EDITS and target is not None
                items.append(
                    _item(
                        text.url,
                        part.id,
                        part.kind,
                        part.categories,
                        part.default,
                        digest(text.body),
                        digest(target) if edits and target is not None else None,
                        part.plan,
                    )
                )
                if part.originals:
                    originals[str(part.id)] = part.originals
            if text.key in ambiguous:
                items.append(_item(text.url, text.id, "ambiguous", ambiguous[text.key], REPORT, digest(text.body)))
            history = [c for revision in text.history for c in publication.categories(revision, scope.facts)]
            nulled = [c for part in found_parts if part.kind == "usage-nulled" for c in part.categories]
            current = [c for part in found_parts if part.kind == "current" for c in part.categories]
            if history or nulled or current:
                categories = list(dict.fromkeys(history or nulled or current))
                items.append(_item(text.url, text.id, "history", categories, REPORT, digest(text.body)))
        if parts or ambiguous or any(item["kind"] == "history" and item["url"] in issue_urls for item in items):
            body = next((t for t in issue_texts if t.is_body), issue_texts[0])
            for url in sorted(set(references(number))):
                items.append(_item(url, body.id, "unreachable", [], REPORT))
    if strict:
        unknown = sorted(map(str, (set(decisions) | set(summaries)) - seen))
        unknown += [str(number) for number in protect if not any(t.id == number for t in texts)]
        if unknown:
            raise UsageError(f"--decide, --summary or --protect names no item of this preview: {', '.join(unknown)}")
        loose = sorted(str(k) for k in summaries if decisions.get(k, "summary") != "summary")
        if loose:
            raise UsageError(f"--summary is given only for an item decided summary: {', '.join(loose)}")
    for finding in committed:
        url = f"https://github.com/{scope.settings.repository}/commit/{finding.sha}"
        items.append(_item(url, finding.sha, "committed", list(finding.categories), REPORT))
    return Plan(
        sorted(items, key=_order),
        originals,
        targets,
        refused,
        dependent,
        {t.key: t for t in texts},
        invalid,
        baselines,
    )


def by_key(texts: list[Text]) -> dict[str, Text]:
    return {text.key: text for text in texts}


@dataclass(frozen=True)
class Committed:
    """A finding in Git history: a commit whose message fails the check, or that added or removed a workstation
    fact in committed content."""

    sha: str
    categories: tuple[str, ...]


def committed_findings(root: Path, facts: publication.Locals) -> list[Committed]:
    """Findings in commit messages (every category) and in committed content (this workstation's facts and recorded
    chat routes, which pickaxe searches find without reading every file of every commit). Git is only read."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, check=True, timeout=600
        ).stdout

    found: dict[str, list[str]] = {}
    for entry in git("log", "--all", "--format=%H%x00%B%x1e").split("\x1e"):
        sha, _sep, message = entry.strip("\n").partition("\x00")
        if sha and (categories := publication.categories(message, facts)):
            found.setdefault(sha, []).extend(categories)
    literal = [(facts.home, "local-path"), (facts.clone, "local-path")] + [(r, "chat-route") for r in facts.routes]
    if facts.user:
        literal.append((f"/{facts.user}/", "local-identity"))
    if facts.hostname and facts.hostname != "localhost":
        literal.append((facts.hostname, "local-identity"))
    for value, category in literal:
        if len(value) > 1:
            for sha in git("log", "--all", "--format=%H", f"-S{value}").split():
                found.setdefault(sha, []).append(category)
    return [Committed(sha, tuple(dict.fromkeys(categories))) for sha, categories in sorted(found.items())]


def _item(
    url: str,
    id_: int | str,
    kind: str,
    categories: list[str],
    disposition: str,
    original: str | None = None,
    replacement: str | None = None,
    plan: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "url": url,
        "id": id_,
        "kind": kind,
        "categories": list(categories),
        "disposition": disposition,
        "original": original,
        "replacement": replacement,
        "plan": plan or [],
    }


def _order(item: dict[str, Any]) -> tuple[Any, ...]:
    ident = str(item["id"])
    head, _sep, rest = ident.partition("/")
    numeric = head.isdigit() and item["kind"] != "committed"
    return (
        not numeric,
        int(head) if numeric else 0,
        rest if numeric else ident,
        KINDS.index(item["kind"]),
        item["url"],
    )


def preview_digest(items: list[dict[str, Any]]) -> str:
    return digest(json.dumps(items, sort_keys=True, separators=(",", ":")))


def counts(items: list[dict[str, Any]]) -> dict[str, int]:
    found = dict.fromkeys(KINDS, 0)
    for item in items:
        found[item["kind"]] += 1
    found["undecided"] = sum(1 for item in items if item["disposition"] == UNDECIDED)
    return found


# The repair command ---------------------------------------------------------------------------------------------------


@dataclass
class Repair:
    """One repair run over this repository: its texts, lanes and lease on GitHub, its clone's private local state
    and this workstation's facts."""

    source: Source
    gh: GitHub
    store: pstate.PrivateState
    facts: publication.Locals
    lock: Callable[[], AbstractContextManager[None]]
    committed: Callable[[], list[Committed]] = field(default=lambda: [])
    now: Callable[[], float] = time.time
    # The queue lease as GitHub holds it; by default read with `gh`.
    leased: Callable[[], Any] | None = None

    @property
    def settings(self) -> Settings:
        return self.gh.settings

    def _scope(self) -> Scope:
        try:
            previews = list(self.store.previews().values())
            held = self.store.held_usage()
            journal = self.store.journaled()
        except pstate.PrivateStateError as error:
            raise lifecycle.RefusalError(pstate.UNAVAILABLE, f"{error}; nothing was edited") from error
        # The decision summaries earlier runs wrote in place of quotes are repaired values, not findings.
        known = frozenset(
            str(entry["value"])
            for texts in journal.values()
            if isinstance(texts, dict)
            for logged in texts.values()
            if isinstance(logged, dict) and "verified" in logged.get("steps", [])
            for entry in logged.get("plan", [])
            if tuple(entry.get("path") or ()) in QUOTE_FIELDS and isinstance(entry.get("value"), str)
        )
        baselines: dict[str, list[str]] = {}
        for preview in previews:
            for issue, values in (preview.get("derived") or {}).items():
                baselines.setdefault(str(issue), []).extend(str(value) for value in values)
        return Scope(self.settings, self.facts, Mappings.merged(previews), known, held, baselines)

    def preview(
        self,
        decisions: dict[int | str, str] | None = None,
        summaries: dict[int | str, str] | None = None,
        protect: dict[int, list[tuple[int, int]]] | None = None,
    ) -> dict[str, Any]:
        for item_id, text in (summaries or {}).items():
            found = publication.findings(text, self.facts, f"summary[{item_id}]")
            if found:
                raise lifecycle.unsafe(found)
        scope = self._scope()
        plan = inventory(
            self.source.texts(), scope, self.source.references, self.committed(), decisions, summaries, protect
        )
        value = preview_digest(plan.items)
        stored = {"items": plan.items, "mappings": scope.mappings.as_json(), "derived": plan.baselines}
        try:
            self.store.save_preview(value, stored)
        except pstate.PrivateStateError as error:
            raise lifecycle.RefusalError(pstate.UNAVAILABLE, f"{error}; nothing was edited") from error
        return {
            "schema": 1,
            "ok": True,
            "command": "repair",
            "applied": False,
            "preview": value,
            "counts": {**counts(plan.items), "dependent": len(plan.dependent), "refused": len(plan.refused)},
            "refused": plan.refused,
            "items": plan.items,
            "statement": STATEMENT,
            "next": (
                "Walk the human through the items one by one, showing originals only from the private output; "
                "record their dispositions with --decide ID=DISPOSITION, --summary ID=FILE and --protect "
                "ID=START:END for a new preview, and run --apply --preview DIGEST only on their go for that exact "
                "digest"
            ),
            "refusal": None,
            "private": {"originals": plan.originals},
        }

    def busy(self) -> list[str]:
        """What keeps the repository from being idle: reserved or active issues, and a live queue lease."""
        found = {n for lane in (WORKING, INPUT_NEEDED, MERGING) for n in self.gh.lane_issues(lane)}
        found |= {n for n in self.gh.lane_issues(APPROVED) if self.settings.taken_label in self.gh.issue(n).labels}
        return [f"#{number}" for number in sorted(found)]

    def apply(self, value: str) -> dict[str, Any]:
        try:
            stored = self.store.preview(value)
        except pstate.PrivateStateError as error:
            raise lifecycle.RefusalError(pstate.UNAVAILABLE, f"{error}; nothing was edited") from error
        if stored is None:
            raise lifecycle.RefusalError(STALE, "No stored preview has this digest: preview again; nothing was edited")
        items: list[dict[str, Any]] = stored["items"]
        login = self.source.viewer()
        if login not in self.settings.trusted_authors:
            report = {"refused": sorted({item["url"] for item in items if _acts(item)})}
            return self._result(
                value,
                items,
                report,
                "untrusted-author",
                f"gh is authenticated as {login}, not a trusted author: every item is refused and nothing was edited",
            )
        busy = self.busy()
        lease = (self.leased or self.gh.lease)()
        if lease is not None and lease.expires > self.now():
            busy.append("the queue lease")
        if busy:
            raise lifecycle.RefusalError(
                NOT_IDLE, f"Repair applies only while idle; active: {', '.join(busy)}. Nothing was edited"
            )
        with self.lock():
            busy = self.busy()
            if busy:
                raise lifecycle.RefusalError(
                    NOT_IDLE, f"Repair applies only while idle; active: {', '.join(busy)}. Nothing was edited"
                )
            return self._apply(value, stored)

    def _apply(self, value: str, stored: dict[str, Any]) -> dict[str, Any]:
        items: list[dict[str, Any]] = stored["items"]
        scope = self._scope()
        scope.mappings = Mappings.merged([stored, {"mappings": scope.mappings.as_json()}])
        texts = self.source.texts()
        by_ref = {(t.url, t.id): t for t in texts}
        live = [item for item in items if item["kind"] in ("current", "usage-restore", "usage-unavailable")]
        decisions = {item["id"]: item["disposition"] for item in live}
        for item in live:
            if item["disposition"] == "withhold":
                refs = item["plan"][0].get("support", [])
                decisions[item["id"]] = "withhold:" + ",".join(ref["field"] for ref in refs)
        summaries = {
            item["id"]: str(item["plan"][0]["value"])
            for item in live
            if item["disposition"] == "summary" and item["plan"]
        }
        protect: dict[int, list[tuple[int, int]]] = {}
        for item in live:
            mark = re.fullmatch(r"(\d+)/(\d+)-(\d+)", str(item["id"]))
            if mark:
                protect.setdefault(int(mark[1]), []).append((int(mark[2]), int(mark[3])))
        fresh = inventory(texts, scope, lambda _n: [], [], decisions, summaries, protect, strict=False)
        recomputed = {(item["url"], str(item["id"]), item["kind"]): item for item in fresh.items}
        report: dict[str, list[str]] = {
            name: []
            for name in ("repaired", "verified", "refused", "stale", "undecided", "kept", "dependent", "declined")
        }
        report["attested"] = []
        groups: dict[tuple[str, int], list[dict[str, Any]]] = {}
        for item in live:
            if item["disposition"] in EDITS:
                groups.setdefault((item["url"], _text_of(item["id"])), []).append(item)
            elif item["disposition"] == "keep":
                report["kept"].append(item["url"])
            elif item["disposition"] == UNDECIDED:
                report["undecided"].append(item["url"])
        # First classify every text without editing, so the edits that will land are known before the first one.
        steps: list[tuple[Text, list[dict[str, Any]], str]] = []
        landing: dict[int, dict[str, str]] = {}
        for ref, group in sorted(groups.items()):
            text = by_ref.get(ref)
            original, replacement = group[0]["original"], group[0]["replacement"]
            if text is None:
                report["stale"].append(ref[0])
                continue
            now = digest(text.body)
            if now == replacement:
                steps.append((text, group, "verify"))
                continue
            same = all(
                (again := recomputed.get((item["url"], str(item["id"]), item["kind"]))) is not None
                and again["original"] == original
                and again["replacement"] == replacement
                and again["plan"] == item["plan"]
                for item in group
            )
            if now != original or not same or text.key in fresh.invalid or text.key not in fresh.targets:
                report["stale"].append(ref[0])
                continue
            if not self.source.can_edit(text):
                report["refused"].append(ref[0])
                continue
            steps.append((text, group, "edit"))
            landing.setdefault(text.issue, {})[text.key] = fresh.targets[text.key]
        held: set[str] = set()
        # A proposed summary is evidence only if its exact edit can land or was already read back.
        missing = summaries.keys() - {item["id"] for _, group, _ in steps for item in group}
        supporting: set[int] = set()
        for text, group, action in steps:
            cited = {ref["field"] for item in group for entry in item["plan"] for ref in entry.get("support", [])}
            supporting.update(_text_of(ref) for ref in cited & summaries.keys())
            if action == "edit" and cited & missing:
                held.add(text.key)
                del landing[text.issue][text.key]
        accepted = stored.get("derived") or {}
        for number, edits in landing.items():
            issue_texts = [t for t in texts if t.issue == number]
            keyed = by_key(issue_texts)
            records = {key: body for key, body in edits.items() if keyed[key].body.startswith(lifecycle.MARKER)}
            if records and fingerprint(self.settings, issue_texts, records) not in accepted.get(str(number), []):
                held |= set(records)
        # Publish and verify supporting summaries first. Otherwise newest first: a start is edited after every
        # record naming its owner, so a run stopped at
        # any point leaves owners equal, the later records already naming `legacy:<start id>` the start still maps to.
        steps.sort(key=lambda step: (step[0].issue, step[0].id not in supporting, -step[0].id))
        reapproval: set[int] = set()
        stopped: tuple[str, str] | None = None
        for text, group, action in steps:
            if action == "edit" and text.key in held:
                report["dependent"].append(text.url)
                continue
            entry = {
                "url": text.url,
                "id": text.id,
                "original": group[0]["original"],
                "replacement": group[0]["replacement"],
                "plan": [entry for item in group for entry in item["plan"]],
            }
            if action == "edit":
                target = fresh.targets[text.key]
                try:
                    self.store.journal(value, text.key, "intent", entry)
                except pstate.PrivateStateError:
                    stopped = (pstate.UNAVAILABLE, text.url)
                    break
                for item in group:
                    publication.require(
                        [e.get("value") for e in item["plan"] if isinstance(e.get("value"), str)],
                        "replacement",
                        self.facts,
                    )
                self.source.write(text, target)
                if self.source.read(text) != target:
                    stopped = ("state-unavailable", text.url)
                    break
            try:
                attested = self._settle(value, text, group, entry)
            except UnavailableError:
                stopped = ("state-unavailable", text.url)
                break
            except pstate.PrivateStateError:
                stopped = (pstate.UNAVAILABLE, text.url)
                break
            if attested:
                report["attested"].append(text.url)
            report["repaired" if action == "edit" else "verified"].append(text.url)
            if action == "edit" and text.is_body and text.state == "open":
                reapproval.add(text.issue)
        if stopped is None:
            for item in live:
                if item["disposition"] != "decline":
                    continue
                text = by_ref.get((item["url"], _text_of(item["id"])))
                if text is None or digest(text.body) != item["original"]:
                    report["stale"].append(item["url"])
                    continue
                event = self._event(text)
                try:
                    if event is not None:
                        self.store.drop_usage(event)
                except pstate.PrivateStateError:
                    stopped = (pstate.UNAVAILABLE, item["url"])
                    break
                report["declined"].append(item["url"])
        result = self._result(value, items, report)
        result["reapproval"] = [f"#{number}" for number in sorted(reapproval)]
        if stopped is not None:
            code, url = stopped
            cause = (
                "its journal entry or held detail could not be written"
                if code == pstate.UNAVAILABLE
                else "its readback, attestation or Project mirror did not complete"
            )
            result["ok"] = False
            result["private"]["report"]["stopped"] = [url]
            result["counts"]["stopped"] = 1
            result["refusal"] = {
                "code": code,
                "reason": f"Repair stopped at the item named in private.report.stopped: {cause}; no further item was "
                "edited. Rerun with the same preview to verify and finish",
                "retryable": True,
            }
        return result

    def _event(self, text: Text) -> str | None:
        match = RECORD.fullmatch(text.body)
        try:
            data = json.loads(match[1]) if match else None
        except ValueError:
            return None
        usage = data.get("usage") if isinstance(data, dict) else None
        return str(usage["event"]) if isinstance(usage, dict) and usage.get("event") else None

    def _settle(self, value: str, text: Text, group: list[dict[str, Any]], entry: dict[str, Any]) -> bool:
        """After a verified readback: attest an edited issue body once (REPAIR-6), mirror a restored usage record to
        the issue's Project item (REPAIR-4), then record the text verified and delete the restored held detail
        (PSTATE-STORE-6). Returns whether an attestation was posted now."""
        posted = False
        if text.is_body:
            previous, revision = entry["original"], entry["replacement"]
            comments = self.gh.comments(text.issue)
            found = lifecycle.read_attestations(comments, text.issue, self.settings.trusted_authors)
            if not any(item["previous"] == previous and item["revision"] == revision for item in found):
                attestation = {"issue": text.issue, "previous": previous, "revision": revision, "preview": value}
                self.gh.comment(text.issue, lifecycle.format_attestation(attestation))
                posted = True
        events = [str(e["restore"]) for item in group if item["kind"] == "usage-restore" for e in item["plan"]]
        if events:
            records, _malformed = lifecycle.read_records(
                self.gh.comments(text.issue), text.issue, self.settings.trusted_authors
            )
            usage = next((r for r in records if r.id == text.id and r.kind == "usage"), None)
            if usage is None:
                raise UnavailableError("the restored usage record did not read back")
            acceptance = next((r for r in records if r.url == usage.data["usage"]["event"]), None)
            extensions = [] if acceptance is None else lifecycle.budget_extensions(records, acceptance)
            skipped: list[str] = []
            _name, mirror = lifecycle.mirror_step(
                self.gh, text.issue, lambda: usage.data["usage"], skipped, lambda: extensions
            )
            mirror()
        self.store.journal(value, text.key, "verified", entry)
        for event in events:
            self.store.drop_usage(event)
        return posted

    def _result(
        self,
        value: str,
        items: list[dict[str, Any]],
        report: dict[str, list[str]],
        code: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """The apply report: what was repaired, verified, refused, stale, undecided, kept, held as dependent or
        declined, and the ambiguous, history, unavailable or nulled usage, unreachable and committed material repair
        does not edit (PRIV-REPAIR-13)."""
        remaining = {
            kind: sorted({item["url"] for item in items if item["kind"] == kind})
            for kind in ("ambiguous", "history", "usage-unavailable", "usage-nulled", "unreachable", "committed")
        }
        full = {name: sorted(set(urls)) for name, urls in {**report, **remaining}.items()}
        return {
            "schema": 1,
            "ok": code is None,
            "command": "repair",
            "applied": True,
            "preview": value,
            "counts": {name: len(urls) for name, urls in full.items()},
            "statement": STATEMENT,
            "refusal": None if code is None else {"code": code, "reason": reason, "retryable": False},
            "private": {"report": full},
        }


def _acts(item: dict[str, Any]) -> bool:
    """An item apply would act on: an edit, a restoration or a decline."""
    return item["disposition"] in EDITS | {"decline"}


# GitHub through the human's own gh ------------------------------------------------------------------------------------


class GhSource:
    """This repository's issue and pull request bodies and conversation comments, their edit history and
    cross-repository references, read and edited with the human's own `gh`."""

    def __init__(self, gh: Any, repository: str) -> None:
        self.gh = gh
        self.repository = repository

    def _pages(self, path: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        separator = "&" if "?" in path else "?"
        while True:
            batch = self.gh.api(f"{path}{separator}per_page=100&page={page}")
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1

    def _history(self, node: str) -> tuple[str, ...]:
        data = self.gh.graphql(
            """query($id:ID!){node(id:$id){... on Comment{userContentEdits(first:100){nodes{diff}}}}}""", id=node
        )
        edits = ((data.get("node") or {}).get("userContentEdits") or {}).get("nodes") or []
        return tuple(str(edit["diff"]) for edit in edits if edit.get("diff"))

    def texts(self) -> list[Text]:
        issues = {item["number"]: item for item in self._pages(f"repos/{self.repository}/issues?state=all")}
        found: list[Text] = []
        for number, item in sorted(issues.items()):
            edited = item.get("updated_at") != item.get("created_at")
            found.append(
                Text(
                    key=f"issue:{number}",
                    id=int(item["id"]),
                    url=item["html_url"],
                    issue=number,
                    body=item.get("body") or "",
                    author=(item.get("user") or {}).get("login", ""),
                    created_at=item.get("created_at", ""),
                    labels=frozenset(label["name"] for label in item.get("labels", [])),
                    state=item.get("state", "open"),
                    pull="pull_request" in item,
                    history=self._history(item["node_id"]) if edited and item.get("node_id") else (),
                )
            )
        for comment in self._pages(f"repos/{self.repository}/issues/comments"):
            number = int(str(comment["issue_url"]).rsplit("/", 1)[-1])
            owner = issues.get(number, {})
            edited = comment.get("updated_at") != comment.get("created_at")
            found.append(
                Text(
                    key=f"comment:{comment['id']}",
                    id=int(comment["id"]),
                    url=comment["html_url"],
                    issue=number,
                    body=comment.get("body") or "",
                    author=(comment.get("user") or {}).get("login", ""),
                    created_at=comment.get("created_at", ""),
                    labels=frozenset(label["name"] for label in owner.get("labels", [])),
                    state=owner.get("state", "open"),
                    pull="pull_request" in owner,
                    history=self._history(comment["node_id"]) if edited and comment.get("node_id") else (),
                )
            )
        return found

    def _path(self, text: Text) -> str:
        if text.is_body:
            return f"repos/{self.repository}/issues/{text.issue}"
        return f"repos/{self.repository}/issues/comments/{text.id}"

    def read(self, text: Text) -> str:
        return str(self.gh.api(self._path(text)).get("body") or "")

    def write(self, text: Text, body: str) -> None:
        self.gh.api(self._path(text), {"body": body}, method="PATCH")

    def can_edit(self, text: Text) -> bool:
        kind = "Issue" if text.is_body and not text.pull else "PullRequest" if text.is_body else "IssueComment"
        node = self.gh.api(self._path(text)).get("node_id")
        data = self.gh.graphql(f"query($id:ID!){{node(id:$id){{... on {kind}{{viewerCanUpdate}}}}}}", id=node)
        return bool((data.get("node") or {}).get("viewerCanUpdate"))

    def references(self, issue: int) -> list[str]:
        """Issues and pull requests in other repositories that cross-reference this one: where copies may be."""
        found = []
        for event in self._pages(f"repos/{self.repository}/issues/{issue}/timeline"):
            source = (event.get("source") or {}).get("issue") or {}
            repository = (source.get("repository") or {}).get("full_name")
            if event.get("event") == "cross-referenced" and repository and repository != self.repository:
                found.append(str(source.get("html_url")))
        return found

    def viewer(self) -> str:
        return str(self.gh.viewer())


def _pairs(values: list[str], option: str, pattern: str) -> list[tuple[int | str, re.Match[str]]]:
    found = []
    for value in values:
        name, _sep, rest = value.partition("=")
        match = re.fullmatch(pattern, rest)
        if not name or match is None:
            raise UsageError(f"{option} takes ID={pattern}, not {value!r}")
        found.append((_ident(name), match))
    return found


def parse_decisions(values: list[str]) -> dict[int | str, str]:
    """`--decide ID=DISPOSITION`: replace or keep an ordinary item, keep, summary or withhold a quoted question or
    reply, restore or decline a usage restoration."""
    choices = r"replace|keep|summary|withhold(?::[0-9]+/[\w.]+(?:,[0-9]+/[\w.]+){3})?|restore|decline"
    return {name: match[0] for name, match in _pairs(values, "--decide", choices)}


def parse_summaries(values: list[str]) -> dict[int | str, str]:
    """`--summary ID=FILE`: the decision summary text the human approved, read from FILE."""
    return {
        name: Path(match[0]).read_text(encoding="utf-8").strip() for name, match in _pairs(values, "--summary", r".+")
    }


def parse_protect(values: list[str]) -> dict[int, list[tuple[int, int]]]:
    """`--protect ID=START:END`: a character range of an item's current text the human marks protected."""
    found: dict[int, list[tuple[int, int]]] = {}
    for name, match in _pairs(values, "--protect", r"(\d+):(\d+)"):
        found.setdefault(_text_of(name), []).append((int(match[1]), int(match[2])))
    return found


@contextmanager
def _held(gh: GitHub, store: pstate.PrivateState) -> Iterator[None]:
    """The repository's queue lease under a fresh private lease ID, as a queue step holds it (PRIV-REPAIR-10)."""
    from delivery import queue_step

    lease = pstate.new_lease()
    store.remember_lease(lease)
    with queue_step.github_lease(gh, lease, owns=store.owns_lease):
        yield


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice.py repair", description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply the preview named by --preview")
    parser.add_argument(
        "--preview", metavar="DIGEST", help="The digest of the preview the human approved (required with --apply)"
    )
    parser.add_argument(
        "--decide",
        action="append",
        default=[],
        metavar="ID=DISPOSITION",
        help="The human's disposition of an item: replace|keep, keep|summary|withhold for a quoted question or "
        "reply (withhold:COMMENT/path,... cites decision, authority, effect and reason in order), "
        "restore|decline for a usage restoration",
    )
    parser.add_argument(
        "--summary",
        action="append",
        default=[],
        metavar="ID=FILE",
        help="The decision summary the human approved for a quoted question or reply (with --decide ID=summary)",
    )
    parser.add_argument(
        "--protect",
        action="append",
        default=[],
        metavar="ID=START:END",
        help="A character range of an item's current text the human marks protected",
    )
    args = parser.parse_args(argv)
    if args.apply and not args.preview:
        parser.error("--apply requires --preview DIGEST: the digest of the preview the human approved")
    if args.preview and not args.apply:
        parser.error("--preview is used only with --apply")
    if args.apply and (args.decide or args.summary or args.protect):
        parser.error("--decide, --summary and --protect make a new preview; they are not used with --apply")
    from delivery.github import GhClient, GitRepo, load_settings

    try:
        root = Path.cwd()
        repo = GitRepo(str(root))
        settings = load_settings(str(root))
        gh = GhClient(settings)
        store = pstate.PrivateState.for_common_dir(repo.common_dir())
        clone = str(Path(repo.common_dir()).resolve().parent)
        facts = publication.local_facts(clone, store.routes())
        top = Path(repo.toplevel())
        run = Repair(
            GhSource(gh, settings.repository),
            gh,
            store,
            facts,
            lambda: _held(gh, store),
            committed=lambda: committed_findings(top, facts),
        )
        if args.apply:
            outcome = run.apply(args.preview)
        else:
            outcome = run.preview(
                parse_decisions(args.decide), parse_summaries(args.summary), parse_protect(args.protect)
            )
    except UsageError as error:
        parser.error(str(error))
    except lifecycle.RefusalError as refusal:
        outcome = {
            "schema": 1,
            "ok": False,
            "command": "repair",
            "refusal": {"code": refusal.code, "reason": refusal.reason, "retryable": refusal.retryable},
        }
    except (UnavailableError, pstate.PrivateStateError, publication.UnsafeContent, ValueError, OSError) as error:
        outcome = {
            "schema": 1,
            "ok": False,
            "command": "repair",
            "refusal": {"code": "state-unavailable", "reason": publication.screened(str(error)), "retryable": True},
        }
    value = publication.safe_result(outcome)
    print(json.dumps(value, sort_keys=True))
    sys.stdout.flush()
    return 0 if value.get("ok") else 2

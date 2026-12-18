"""`splice.py repair`: the separately authorized repair of this repository's past publications (PRIV-REPAIR-1..14,
REPAIR-1..3), the only route by which SPLICE edits an earlier public record for privacy.

Without `--apply` it inventories the findings of the publication check, and the private fields an earlier release
recorded, in this repository's issue and pull request bodies and conversation comments, plus its commit messages and
committed workstation facts, and keeps the items, their original bytes and proposed replacements in private local
state. It prints only the preview's digest and counts; the inventory itself is private output for the human's
walkthrough. `--decide ID=replace|keep` states the human's disposition of an item and yields a new preview.

`--apply --preview DIGEST` edits, under the repository's queue lease and only while no delivery is active, the current
items of exactly that preview whose bytes and this release's replacement still equal those previewed, journaling
each edit privately and verifying it by readback. It never edits revisions, comments it cannot edit, other
repositories or Git history, and never claims a value is erased.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from delivery import lifecycle, publication
from delivery import private_state as pstate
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

KINDS = ("current", "history", "ambiguous", "unreachable", "committed")
# `replace`: edited on apply; `decide`: a decision record or a copy, edited only on the human's explicit `replace`;
# `keep`: the human chose to leave it; `report`: material repair does not edit.
DISPOSITIONS = ("replace", "decide", "keep", "report")
NOT_IDLE = "repair-not-idle"
STALE = "preview-stale"
STATEMENT = (
    "Repair edits only the current text of this repository's issue and pull request bodies and conversation "
    "comments. GitHub's edit history, notifications already sent, copies in other repositories or anywhere else, "
    "pull request review comments and Git history may still hold the original values: repair erases none of them."
)
# The private values an earlier release recorded in fields of its own, replaced whatever the check finds.
QUESTION, REPLY = "withheld:raw-question", "withheld:raw-reply"
OWNER_PATHS = (("owner",), ("shelve", "previous_owner"), ("report", "content", "lead"))
QUESTION_PATHS = (("intervention", "question"), ("report", "notification", "question"))


def digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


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


@dataclass(frozen=True)
class Proposal:
    """One text's findings and this release's deterministic replacement; None when no safe replacement exists
    (ambiguous: a human decides outside repair)."""

    text: Text
    categories: tuple[str, ...]
    replacement: str | None
    decide: bool = False


# Replacing spans in a delivery record (REPAIR-2) ----------------------------------------------------------------------


class UsageError(ValueError):
    """The command line names something the preview does not hold."""


class Ambiguous(ValueError):
    """No deterministic replacement keeps this record valid."""


def _record_spans(
    text: str,
    rewrite: Callable[[tuple[str, ...], Any], tuple[bool, Any]],
    whole: Callable[[tuple[str, ...]], bool] = lambda _path: False,
) -> list[tuple[int, int, str]]:
    """The value spans of the record JSON `text` that `rewrite(path, value)` changes, with their new JSON text; every
    other byte stays as recorded. A value at a `whole` path is rewritten as one value, object or array included."""
    decoder = json.JSONDecoder()
    changes: list[tuple[int, int, str]] = []

    def blank(pos: int) -> int:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        return pos

    def value(pos: int, path: tuple[str, ...]) -> int:
        pos = blank(pos)
        if whole(path):
            item, end = decoder.raw_decode(text, pos)
            changed, new = rewrite(path, item)
            if changed:
                changes.append((pos, end, json.dumps(new)))
            return end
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
            return pos + 1
        if text[pos] == "[":
            pos = blank(pos + 1)
            while text[pos] != "]":
                pos = blank(value(pos, (*path, "[]")))
                if text[pos] != ",":
                    break
                pos = blank(pos + 1)
            if text[pos] != "]":
                raise Ambiguous("unclosed record array")
            return pos + 1
        item, end = decoder.raw_decode(text, pos)
        changed, new = rewrite(path, item)
        if changed:
            changes.append((pos, end, json.dumps(new)))
        return end

    try:
        if blank(value(0, ())) != len(text):
            raise Ambiguous("trailing record data")
    except (ValueError, IndexError) as error:
        raise Ambiguous(f"unreadable record: {error}") from error
    return changes


def _path_owner(value: object) -> bool:
    return (
        isinstance(value, str)
        and pstate.ASSIGNMENT.fullmatch(value) is None
        and pstate.LEGACY_OWNER.fullmatch(value) is None
        and not value.startswith("withheld:")
    )


def edit_record(
    body: str, record: lifecycle.Record, owner_for: Callable[[str, int], str | None], facts: publication.Locals
) -> tuple[str, list[str]]:
    """The record comment with only its failing value spans replaced by their deterministic replacements, and the
    categories found; Ambiguous when an owner has no start to name it or the result is no valid record."""
    match = re.fullmatch(re.escape(lifecycle.MARKER) + r"\n```json\n(.*)\n```\n?", body, re.DOTALL)
    if match is None:
        raise Ambiguous("not an exact delivery record")
    found: list[str] = []
    usage_v1 = record.kind == "usage" and record.data["usage"].get("schema") == 1

    def rewrite(path: tuple[str, ...], value: Any) -> tuple[bool, Any]:
        if path in OWNER_PATHS and _path_owner(value):
            owner = owner_for(str(value), record.id)
            if owner is None:
                raise Ambiguous("an earlier owner with no start checkpoint naming it")
            found.append("local-path")
            return True, owner
        if path == ("acknowledgement", "binding", "worktree") and value != "withheld:local-path":
            found.append("local-path")
            return True, "withheld:local-path"
        if path in QUESTION_PATHS and isinstance(value, str) and value != QUESTION:
            if not (path[0] == "intervention" and pstate.REFERENCE.fullmatch(value)):
                found.append("raw-question")
                return True, QUESTION
        if path == ("answer", "quote") and isinstance(value, str) and value != REPLY:
            found.append("raw-reply")
            return True, REPLY
        if usage_v1 and len(path) == 2 and path[0] == "usage" and path[1] in publication.USAGE_DETAIL:
            if value is not None:
                found.append("usage-detail")
                return True, None
            return False, value
        if isinstance(value, str):
            replaced = publication.withhold_spans(value, facts)
            if replaced != value:
                found.extend(category for _start, _end, category in publication.spans(value, facts))
                return True, replaced
        return False, value

    def detail(path: tuple[str, ...]) -> bool:
        return usage_v1 and len(path) == 2 and path[0] == "usage" and path[1] in publication.USAGE_DETAIL

    text = match[1]
    for start, end, new in reversed(_record_spans(text, rewrite, detail)):
        text = text[:start] + new + text[end:]
    try:
        data = lifecycle.check_record(json.loads(text), record.data["issue"])
    except ValueError as error:
        raise Ambiguous(f"the replacement is no valid record: {error}") from error
    if [item for item in publication.findings(data, facts) if item["category"] != "usage-detail"]:
        raise Ambiguous("a value with no deterministic replacement fails the check")
    return body[: match.start(1)] + text + body[match.end(1) :], list(dict.fromkeys(found))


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


# The inventory (PRIV-REPAIR-2, -3, -9) --------------------------------------------------------------------------------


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


def _owner_mapping(records: list[lifecycle.Record]) -> Callable[[str, int], str | None]:
    """`legacy:<id>` of the latest start checkpoint at or before a record whose own owner equals the value."""
    starts = [r for r in records if r.kind == "acknowledgement" and _path_owner(r.data["owner"])]

    def owner_for(value: str, record_id: int) -> str | None:
        start = next((s for s in reversed(starts) if s.data["owner"] == value and s.id <= record_id), None)
        return None if start is None else f"legacy:{start.id}"

    return owner_for


def propose_issue(
    texts: list[Text], settings: Settings, facts: publication.Locals, digest_label: str
) -> list[Proposal]:
    """The proposals of one issue's texts that hold findings."""
    trusted = settings.trusted_authors
    raw: list[lifecycle.Record] = []
    malformed: set[int] = set()
    for comment in _comments(texts):
        try:
            record = lifecycle.parse_record(comment, texts[0].issue, trusted)
        except ValueError:
            malformed.add(comment.id)
            continue
        if record is not None:
            raw.append(record)
    by_id = {record.id: record for record in raw}
    owner_for = _owner_mapping(raw)
    decisions = {
        r.data["decision_record"]["url"] for r in raw if r.kind == "acceptance" and "decision_record" in r.data
    }
    proposals: list[Proposal] = []
    for text in sorted(texts, key=lambda t: (not t.is_body, t.id)):
        record = None if text.is_body else by_id.get(text.id)
        replacement: str | None
        if record is not None:
            try:
                replacement, found = edit_record(text.body, record, owner_for, facts)
            except Ambiguous:
                replacement = None
                found = [item["category"] for item in publication.findings(record.data, facts)] or ["local-path"]
        else:
            found = publication.categories(text.body, facts)
            replacement = publication.withhold_spans(text.body, facts) if found else text.body
            if text.id in malformed or publication.categories(replacement, facts):
                replacement = None
        if not found or replacement == text.body:
            continue
        decide = (
            text.url in decisions
            or (record is not None and record.kind == "acceptance" and "decision_record" in record.data)
            or digest_label in text.labels
        )
        proposals.append(Proposal(text, tuple(dict.fromkeys(found)), replacement, decide))
    record_edits = {
        p.text.key: p.replacement
        for p in proposals
        if p.replacement is not None and not p.text.is_body and p.text.id in by_id
    }
    if record_edits:
        issue = _issue_of(texts)
        if derivation(settings, issue, _comments(texts)) != derivation(settings, issue, _comments(texts, record_edits)):
            # A replacement would change what readers derive: every record edit of this issue waits for a human.
            proposals = [
                Proposal(p.text, p.categories, None, p.decide) if p.text.key in record_edits else p for p in proposals
            ]
    return proposals


def by_key(texts: list[Text]) -> dict[str, Text]:
    return {text.key: text for text in texts}


def propose(texts: list[Text], settings: Settings, facts: publication.Locals) -> dict[str, Proposal]:
    digest_label = settings.config.get("labels", {}).get("learningsDigest") or "learnings-digest"
    grouped: dict[int, list[Text]] = {}
    for text in texts:
        grouped.setdefault(text.issue, []).append(text)
    found: dict[str, Proposal] = {}
    for _number, items in sorted(grouped.items()):
        for proposal in propose_issue(items, settings, facts, digest_label):
            found[proposal.text.key] = proposal
    return found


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
    categories: tuple[str, ...],
    disposition: str,
    original: str | None,
    replacement: str | None,
) -> dict[str, Any]:
    return {
        "url": url,
        "id": id_,
        "kind": kind,
        "categories": list(categories),
        "disposition": disposition,
        "original": original,
        "replacement": replacement,
    }


def _order(item: dict[str, Any]) -> tuple[Any, ...]:
    ident = item["id"]
    return (
        isinstance(ident, str),
        ident if isinstance(ident, int) else 0,
        str(ident),
        KINDS.index(item["kind"]),
        item["url"],
    )


def inventory(
    texts: list[Text],
    proposals: dict[str, Proposal],
    references: Callable[[int], list[str]],
    committed: list[Committed],
    repository: str,
    facts: publication.Locals,
    decisions: dict[int, str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """The preview items in id order and each item's text key: current text repair can edit, edit history it cannot,
    ambiguous material for a human, copies in other repositories and Git history."""
    decisions = decisions or {}
    items: list[dict[str, Any]] = []
    keys: dict[str, str] = {}
    issues_with_findings: dict[int, Text] = {}
    for text in texts:
        proposal = proposals.get(text.key)
        history = [c for revision in text.history for c in publication.categories(revision, facts)]
        if proposal is None and not history:
            continue
        body = next((t for t in texts if t.issue == text.issue and t.is_body), text)
        issues_with_findings.setdefault(text.issue, body)
        if proposal is not None and proposal.replacement is not None:
            disposition = decisions.get(text.id) or ("decide" if proposal.decide else "replace")
            item = _item(
                text.url,
                text.id,
                "current",
                proposal.categories,
                disposition,
                digest(text.body),
                digest(proposal.replacement),
            )
            keys[json.dumps([text.id, "current", text.url])] = text.key
            items.append(item)
        elif proposal is not None:
            items.append(_item(text.url, text.id, "ambiguous", proposal.categories, "report", digest(text.body), None))
        if history or (proposal is not None and proposal.replacement is not None):
            categories = tuple(dict.fromkeys(history or (proposal.categories if proposal is not None else ())))
            items.append(_item(text.url, text.id, "history", categories, "report", digest(text.body), None))
    for number, body in sorted(issues_with_findings.items()):
        for url in sorted(set(references(number))):
            items.append(_item(url, body.id, "unreachable", (), "report", None, None))
    for finding in committed:
        url = f"https://github.com/{repository}/commit/{finding.sha}"
        items.append(_item(url, finding.sha, "committed", finding.categories, "report", None, None))
    return sorted(items, key=_order), keys


def preview_digest(items: list[dict[str, Any]]) -> str:
    return digest(json.dumps(items, sort_keys=True, separators=(",", ":")))


def counts(items: list[dict[str, Any]]) -> dict[str, int]:
    found = {f"{kind}": 0 for kind in KINDS}
    for item in items:
        found[item["kind"]] += 1
    found["decide"] = sum(1 for item in items if item["disposition"] == "decide")
    return found


# The repair command ---------------------------------------------------------------------------------------------------


def dependent(snapshot: list[Text], landing: dict[str, str], settings: Settings) -> set[str]:
    """The record edits to hold: every pending record edit of an issue whose records, with exactly the edits that would
    land (not the ones skipped as undecided, kept, stale or refused), would derive a different state than as
    previewed. A start checkpoint repaired without a record naming the same earlier owner would strand that record's
    owner (REPAIR-2)."""
    held: set[str] = set()
    grouped: dict[int, list[Text]] = {}
    for text in snapshot:
        grouped.setdefault(text.issue, []).append(text)
    for texts in grouped.values():
        edits = {
            t.key: landing[t.key]
            for t in texts
            if not t.is_body and t.key in landing and t.body.startswith(lifecycle.MARKER)
        }
        if not edits:
            continue
        issue = _issue_of(texts)
        if derivation(settings, issue, _comments(texts)) != derivation(settings, issue, _comments(texts, edits)):
            held |= set(edits)
    return held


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

    def preview(self, decisions: dict[int, str] | None = None) -> dict[str, Any]:
        texts = self.source.texts()
        proposals = propose(texts, self.settings, self.facts)
        items, keys = inventory(
            texts, proposals, self.source.references, self.committed(), self.settings.repository, self.facts, decisions
        )
        current = {item["id"] for item in items if item["kind"] == "current"}
        unknown = sorted(set(decisions or {}) - current)
        if unknown:
            raise UsageError(f"--decide names no current item of this preview: {', '.join(map(str, unknown))}")
        affected = {proposals[key].text.issue for key in keys.values()}
        snapshot = {t.key: {"body": t.body, **_meta(t)} for t in texts if t.issue in affected}
        value = preview_digest(items)
        replacements = {key: proposals[key].replacement for key in keys.values()}
        landing = {
            keys[json.dumps([item["id"], "current", item["url"]])]: str(
                replacements[keys[json.dumps([item["id"], "current", item["url"]])]]
            )
            for item in items
            if item["kind"] == "current" and item["disposition"] == "replace"
        }
        held = len(dependent([t for t in texts if t.issue in affected], landing, self.settings))
        try:
            self.store.save_preview(
                value, {"items": items, "keys": keys, "texts": snapshot, "replacements": replacements}
            )
        except pstate.PrivateStateError as error:
            raise lifecycle.RefusalError(pstate.UNAVAILABLE, f"{error}; nothing was edited") from error
        return {
            "schema": 1,
            "ok": True,
            "command": "repair",
            "applied": False,
            "preview": value,
            "counts": {**counts(items), "dependent": held},
            "statement": STATEMENT,
            "next": (
                "Walk the human through the private inventory item by item; record their dispositions with --decide "
                "ID=replace|keep for a new preview, and run --apply --preview DIGEST only on their go for that exact "
                "digest"
            ),
            "refusal": None,
            "private": {"inventory": items},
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
        current = [item for item in items if item["kind"] == "current"]
        login = self.source.viewer()
        if login not in self.settings.trusted_authors:
            report = {"refused": [item["url"] for item in current]}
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
            return self._apply(value, stored, items, current)

    def _apply(
        self, value: str, stored: dict[str, Any], items: list[dict[str, Any]], current: list[dict[str, Any]]
    ) -> dict[str, Any]:
        snapshot = [_text(key, meta) for key, meta in stored["texts"].items()]
        recomputed = propose(snapshot, self.settings, self.facts)
        fresh = by_key(self.source.texts())
        report: dict[str, list[str]] = {
            name: [] for name in ("repaired", "verified", "refused", "stale", "undecided", "kept", "dependent")
        }
        # First classify every item without editing, so the edits that will land are known before the first one.
        plan: list[tuple[dict[str, Any], str, str, Text]] = []
        landing: dict[str, str] = {}
        for item in current:
            key = stored["keys"][json.dumps([item["id"], "current", item["url"]])]
            if item["disposition"] in ("decide", "keep"):
                report["undecided" if item["disposition"] == "decide" else "kept"].append(item["url"])
                continue
            proposal = recomputed.get(key)
            replacement = None if proposal is None else proposal.replacement
            text = fresh.get(key)
            if replacement is None or digest(replacement) != item["replacement"] or text is None:
                report["stale"].append(item["url"])
                continue
            now = digest(text.body)
            if now not in (item["original"], item["replacement"]):
                report["stale"].append(item["url"])
                continue
            if now == item["original"] and not self.source.can_edit(text):
                report["refused"].append(item["url"])
                continue
            plan.append((item, key, replacement, text))
            landing[key] = replacement
        held = dependent(snapshot, landing, self.settings)
        # Newest first: an issue's start checkpoint is edited after every record naming its owner, so a run stopped at
        # any point leaves owners equal, the later records already naming `legacy:<start id>` the start still maps to.
        plan.sort(key=lambda step: (step[3].issue, -step[3].id))
        reapproval: set[int] = set()
        stopped: tuple[str, str] | None = None
        for item, key, replacement, text in plan:
            if digest(text.body) == item["replacement"]:
                try:
                    self.store.journal(value, key, "verified")
                except pstate.PrivateStateError:
                    stopped = (pstate.UNAVAILABLE, item["url"])
                    break
                report["verified"].append(item["url"])
                continue
            if key in held:
                report["dependent"].append(item["url"])
                continue
            try:
                self.store.journal(value, key, "intent")
            except pstate.PrivateStateError:
                stopped = (pstate.UNAVAILABLE, item["url"])
                break
            publication.require(replacement, "replacement", self.facts)
            self.source.write(text, replacement)
            if self.source.read(text) != replacement:
                stopped = ("state-unavailable", item["url"])
                break
            try:
                self.store.journal(value, key, "verified")
            except pstate.PrivateStateError:
                stopped = (pstate.UNAVAILABLE, item["url"])
                break
            report["repaired"].append(item["url"])
            if text.is_body and text.state == "open":
                reapproval.add(text.issue)
        result = self._result(value, items, report)
        result["reapproval"] = [f"#{number}" for number in sorted(reapproval)]
        if stopped is not None:
            code, url = stopped
            cause = (
                "its journal entry could not be written, so it was not edited"
                if code == pstate.UNAVAILABLE
                else "its readback differs from the replacement"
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

    def _result(
        self,
        value: str,
        items: list[dict[str, Any]],
        report: dict[str, list[str]],
        code: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """The apply report: what was repaired, verified, refused, stale, undecided or kept, and the ambiguous,
        history, unreachable and committed material repair does not edit (PRIV-REPAIR-13)."""
        remaining = {
            kind: [item["url"] for item in items if item["kind"] == kind]
            for kind in ("ambiguous", "history", "unreachable", "committed")
        }
        full = {**report, **remaining}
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


def _meta(text: Text) -> dict[str, Any]:
    return {
        "id": text.id,
        "url": text.url,
        "issue": text.issue,
        "author": text.author,
        "created_at": text.created_at,
        "labels": sorted(text.labels),
        "state": text.state,
        "pull": text.pull,
    }


def _text(key: str, meta: dict[str, Any]) -> Text:
    return Text(
        key=key,
        id=int(meta["id"]),
        url=str(meta["url"]),
        issue=int(meta["issue"]),
        body=str(meta["body"]),
        author=str(meta["author"]),
        created_at=str(meta["created_at"]),
        labels=frozenset(meta["labels"]),
        state=str(meta["state"]),
        pull=bool(meta["pull"]),
    )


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


def parse_decisions(values: list[str]) -> dict[int, str]:
    decisions: dict[int, str] = {}
    for value in values:
        match = re.fullmatch(r"(\d+)=(replace|keep)", value)
        if match is None:
            raise ValueError(f"--decide takes ID=replace or ID=keep, not {value!r}")
        decisions[int(match[1])] = match[2]
    return decisions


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
        "--decide", action="append", default=[], metavar="ID=replace|keep", help="The human's disposition of an item"
    )
    args = parser.parse_args(argv)
    if args.apply and not args.preview:
        parser.error("--apply requires --preview DIGEST: the digest of the preview the human approved")
    if args.preview and not args.apply:
        parser.error("--preview is used only with --apply")
    if args.apply and args.decide:
        parser.error("--decide makes a new preview; it is not used with --apply")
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
        outcome = run.apply(args.preview) if args.apply else run.preview(parse_decisions(args.decide))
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

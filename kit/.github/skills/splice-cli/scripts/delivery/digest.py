"""Learnings digest: aggregate the closure learnings of issues closed as completed and not yet labelled collected
(config `labels.learningsCollected`) into the one open digest issue (`labels.learningsDigest`), then label exactly
those issues collected.

A mechanical aggregation for Factory Assistant triage: no agent run, model call or synthesis, and never a contract.
Selection reads only the collected label, never dates. `--dry-run` reads and renders without writing.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import quote

from delivery import publication
from delivery.common import Gh, load_config, repository
from delivery.github import Comment, Settings
from delivery.learnings import CATEGORIES, FIELDS, digest_labels, entry_digest, splice_owned
from delivery.lifecycle import MARKER as MARKER_PREFIX
from delivery.lifecycle import Record, read_records

TITLE = "Learnings digest"
MARKER = re.compile(r"\A<!-- splice-learnings-digest:v1 issues=([0-9,]*) -->\n")
# GitHub's issue body limit, in characters.
BODY_LIMIT = 65536
DIGEST_COLOR = ("fbca04", "Closure-learnings notification for Factory Assistant triage; not a contract")
COLLECTED_COLOR = ("c5def5", "Closure learnings already aggregated into a learnings digest")


class DigestError(RuntimeError):
    """An ambiguous or unavailable observation; nothing further is written."""


class Source(Protocol):
    repo: str

    def closed_issues(self) -> list[dict[str, Any]]: ...
    def open_digests(self, label: str) -> list[dict[str, Any]]: ...
    def repository_comments(self, since: str | None = None) -> list[tuple[int, Comment]]: ...
    def comments(self, number: int) -> list[Comment]: ...
    def labels(self) -> set[str]: ...
    def create_label(self, name: str, color: str, description: str) -> None: ...
    def create_issue(self, title: str, body: str, labels: list[str]) -> dict[str, Any]: ...
    def edit_body(self, number: int, body: str) -> None: ...
    def add_label(self, number: int, label: str) -> None: ...
    def issue_body(self, number: int) -> str: ...


@dataclass
class GitHubSource:
    """REST reads and writes through `gh api`; the workflow supplies its token in the environment."""

    github: Gh

    @property
    def repo(self) -> str:
        return self.github.repo

    def _pages(self, path: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            batch = self.github.api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1

    def closed_issues(self) -> list[dict[str, Any]]:
        return self._pages(f"repos/{self.repo}/issues?state=closed")

    def open_digests(self, label: str) -> list[dict[str, Any]]:
        return self._pages(f"repos/{self.repo}/issues?state=open&labels={quote(label, safe='')}")

    def repository_comments(self, since: str | None = None) -> list[tuple[int, Comment]]:
        """Every issue comment of the repository (updated since `since`), with its issue number, in one paginated
        read."""
        query = f"&since={quote(since, safe='')}" if since else ""
        return [
            (
                int(str(c["issue_url"]).rsplit("/", 1)[-1]),
                Comment(int(c["id"]), c["html_url"], c["body"] or "", c["user"]["login"], c["created_at"]),
            )
            for c in self._pages(f"repos/{self.repo}/issues/comments?sort=created&direction=asc{query}")
        ]

    def comments(self, number: int) -> list[Comment]:
        return [
            Comment(int(c["id"]), c["html_url"], c["body"] or "", c["user"]["login"], c["created_at"])
            for c in self.github.comments(number)
        ]

    def labels(self) -> set[str]:
        return {str(label["name"]) for label in self._pages(f"repos/{self.repo}/labels")}

    def create_label(self, name: str, color: str, description: str) -> None:
        self.github.api(f"repos/{self.repo}/labels", {"name": name, "color": color, "description": description})

    def create_issue(self, title: str, body: str, labels: list[str]) -> dict[str, Any]:
        return dict(self.github.api(f"repos/{self.repo}/issues", {"title": title, "body": body, "labels": labels}))

    def edit_body(self, number: int, body: str) -> None:
        self.github.api(f"repos/{self.repo}/issues/{number}", {"body": body}, method="PATCH")

    def add_label(self, number: int, label: str) -> None:
        self.github.api(f"repos/{self.repo}/issues/{number}/labels", {"labels": [label]})

    def issue_body(self, number: int) -> str:
        return str(self.github.api(f"repos/{self.repo}/issues/{number}").get("body") or "")


@dataclass(frozen=True)
class Digest:
    """The configured labels and the logins whose delivery records are trusted."""

    digest_label: str
    collected_label: str
    trusted: frozenset[str]


def _labels(item: dict[str, Any]) -> set[str]:
    return {str(label["name"]) for label in item.get("labels") or []}


def select(items: list[dict[str, Any]], collected: str) -> list[int]:
    """Exactly the issues closed as completed that do not carry the collected label; never pull requests."""
    return sorted(
        int(item["number"])
        for item in items
        if "pull_request" not in item
        and item.get("state") == "closed"
        and item.get("state_reason") == "completed"
        and collected not in _labels(item)
    )


@dataclass(frozen=True)
class Learnings:
    """One trusted learnings record: its comment link, whether its entries were reviewed (the publication check and
    the Lead's review, recorded as `reviewed: true`; an earlier release's record lacks it) and its entries."""

    url: str
    reviewed: bool
    entries: list[dict[str, str]]
    # The Assistant's latest trusted review verdict of each entry of an unreviewed record, by one-based entry index
    # (PRIV-OUT-4); it applies only while its digest equals the entry's current text.
    verdicts: dict[int, dict[str, Any]] = field(default_factory=dict)


def learnings_of(records: list[Record]) -> list[Learnings]:
    """The learnings records among one issue's trusted records, each with its entries' review verdicts."""
    verdicts: dict[str, dict[int, dict[str, Any]]] = {}
    for record in records:
        if record.kind == "learnings-review":
            review = record.data["review"]
            verdicts.setdefault(review["learnings"], {})[review["entry"]] = review
    return [
        Learnings(
            record.url,
            record.data["learnings"].get("reviewed") is True,
            record.data["learnings"]["entries"],
            verdicts.get(record.url, {}),
        )
        for record in records
        if record.kind == "learnings"
    ]


def recorded(source: Source, number: int, trusted: frozenset[str]) -> list[Learnings] | None:
    """Each trusted learnings record on the issue, or None when it has none (not captured)."""
    records, _malformed = read_records(source.comments(number), number, trusted)
    return learnings_of(records) or None


# A SPLICE-owned entry: its issue, its number among the issue's SPLICE entries, the entry, the recorded outcome
# (`reported`/`rejected` with its source and the outcome record's `url`) or None while not yet reported, the
# learnings record holding the entry and the entry's one-based index in it.
SpliceItem = tuple[int, int, dict[str, str], dict[str, Any] | None, Learnings, int]


def splice_items(source: Source, trusted: frozenset[str]) -> dict[int, list[SpliceItem]]:
    """Every issue's SPLICE-owned learnings entries with their outcomes, from one read of the repository's comments."""
    by_issue: dict[int, list[Comment]] = {}
    for number, comment in source.repository_comments(None):
        if comment.body.startswith(MARKER_PREFIX):
            by_issue.setdefault(number, []).append(comment)
    found: dict[int, list[SpliceItem]] = {}
    for number, comments in by_issue.items():
        records, _malformed = read_records(comments, number, trusted)
        outcomes = {
            (record.data["outcome"]["learnings"], record.data["outcome"]["entry"]): {
                **record.data["outcome"],
                "url": record.url,
            }
            for record in records
            if record.kind == "learning-outcome"
        }
        owned = [
            (learnings, index, entry)
            for learnings in learnings_of(records)
            for index, entry in enumerate(learnings.entries, 1)
            if splice_owned(entry)
        ]
        if owned:
            found[number] = [
                (number, position, entry, outcomes.get((learnings.url, index)), learnings, index)
                for position, (learnings, index, entry) in enumerate(owned, 1)
            ]
    return found


def inert(text: str) -> str:
    """One line of Markdown that cannot open HTML, hide markers or mention anyone."""
    return html.escape(" ".join(text.split()), quote=False).replace("@", "&#64;")


def held(entry: dict[str, str], learnings: Learnings, facts: publication.Locals, index: int) -> str | None:
    """The withheld placeholder replacing a whole entry, linking its learnings record: one failing the check (its
    category), or one recorded before author review without a trusted `publishable` verdict bound to its current text
    (the verdict's category, or `unreviewed`); None when the entry may be published (PUBCHECK-4, PRIV-OUT-5)."""
    found = [category for name in FIELDS for category in publication.categories(entry[name], facts)]
    if found:
        return publication.withheld(found[0], learnings.url)
    if not learnings.reviewed:
        verdict = learnings.verdicts.get(index)
        if verdict is None or verdict["digest"] != entry_digest(entry):
            return publication.withheld("unreviewed", learnings.url)
        if verdict["verdict"] != "publishable":
            return publication.withheld(str(verdict.get("category") or "unreviewed"), learnings.url)
    return None


def _splice_line(item: SpliceItem, carried: bool, facts: publication.Locals) -> str:
    number, position, entry, outcome, learnings, index = item
    if outcome is None:
        status = "**Not yet reported**" + (" (from an earlier digest)" if carried else "")
    else:
        failing = publication.categories(outcome["source"], facts)
        source = publication.withheld(failing[0], outcome["url"]) if failing else inert(outcome["source"])
        status = f"{outcome['result'].capitalize()}: {source}"
    placeholder = held(entry, learnings, facts, index)
    if placeholder is not None:
        return f"- #{number} SPLICE entry {position}: {placeholder}. {status}."
    return (
        f"- #{number} SPLICE entry {position} ({entry['category']}): {inert(entry['what'])} "
        f"Evidence: {inert(entry['evidence'])}. Cost: {inert(entry['cost'])}. Fix: {inert(entry['fix'])}. {status}."
    )


def render(
    repo: str,
    included: list[int],
    records: dict[int, list[Learnings] | None],
    splice: dict[int, list[SpliceItem]] | None = None,
    facts: publication.Locals | None = None,
) -> str:
    splice = splice or {}
    facts = facts or publication.local_facts()
    grouped: dict[str, list[str]] = {category: [] for category in CATEGORIES}
    withheld: list[str] = []
    empty: list[int] = []
    missing: list[int] = []
    for number in included:
        found = records[number]
        if found is None:
            missing.append(number)
            continue
        if not any(record.entries for record in found):
            empty.append(number)
        for record in found:
            for index, entry in enumerate(record.entries, 1):
                if splice_owned(entry):
                    continue
                placeholder = held(entry, record, facts, index)
                if placeholder is not None:
                    withheld.append(f"- #{number}: {placeholder}")
                    continue
                grouped[entry["category"]].append(
                    f"- #{number}: {inert(entry['what'])} Evidence: {inert(entry['evidence'])}. "
                    f"Cost: {inert(entry['cost'])}. Fix: {inert(entry['fix'])}. "
                    f"Owning source: {inert(entry['fix_owner'])}."
                )
    count = sum(len(lines) for lines in grouped.values()) + len(withheld)
    core = [_splice_line(item, False, facts) for number in included for item in splice.get(number, [])]
    core += [
        _splice_line(item, True, facts)
        for number in sorted(set(splice) - set(included))
        for item in splice[number]
        if item[3] is None
    ]
    pending = sum(1 for number in splice for item in splice[number] if item[3] is None)
    workflow = f"https://github.com/{repo}/actions/workflows/learnings-digest.yml"
    sections = [
        f"<!-- splice-learnings-digest:v1 issues={','.join(map(str, included))} -->",
        f"Closure learnings of {len(included)} issues closed as completed, aggregated by the "
        f"[Learnings Digest]({workflow}) workflow without synthesis. A notification, not a contract: no lane, "
        "approval or dispatch. The Factory Assistant triages it with the human and closes it once triage is decided. "
        "The workflow rewrites this body when it adds issues; comment instead of editing it.",
        f"Entries: {count}. "
        + (f"SPLICE core: {len(core)} ({pending} not yet reported). " if core else "")
        + f"Recorded no learnings: {len(empty)}. Not captured: {len(missing)}.",
    ]
    if core:
        sections.append(
            "## SPLICE core\n\nFixes owned by SPLICE itself (`fix_owner: splice`), never made by editing SPLICE's "
            "files here. When one is sound, generic and consistent with SPLICE's constitution, the Factory Assistant "
            "drafts an issue for SPLICE's repository and files it on your go. Each stays listed in later digests until "
            "that issue is filed or you reject it, and the Factory Assistant records that outcome (`splice.py "
            "assistant --issue N learning-outcome --entry K --result reported|rejected --source="
            "SPLICE-ISSUE-LINK-OR-REASON`)."
            "\n\n" + "\n".join(core)
        )
    sections += [f"## {category}\n\n" + "\n".join(lines) for category, lines in grouped.items() if lines]
    if withheld:
        sections.append(
            "## Withheld\n\nEntries recorded before the publication check and author review with no `publishable` "
            "review verdict for their current text (`unreviewed`), withheld by review, or failing the check (its "
            "category), stay unresolved at their linked source record instead of being republished here.\n\n"
            + "\n".join(withheld)
        )
    if empty:
        sections.append("## Recorded no learnings\n\n" + "\n".join(f"- #{number}" for number in empty))
    if missing:
        sections.append("## Not captured\n\n" + "\n".join(f"- #{number}" for number in missing))
    return "\n\n".join(sections) + "\n"


def digest(source: Source, settings: Digest, *, dry_run: bool = False) -> dict[str, Any]:
    """Rewrite or create the open digest with every collected issue, then label the newly selected ones collected."""
    selected = select(source.closed_issues(), settings.collected_label)
    if not selected:
        return {"state": "noop", "selected": []}
    digests = [item for item in source.open_digests(settings.digest_label) if "pull_request" not in item]
    if len(digests) > 1:
        numbers = sorted(int(item["number"]) for item in digests)
        raise DigestError(f"Several open {settings.digest_label} issues: {numbers}; close all but one")
    existing = digests[0] if digests else None
    previous: list[int] = []
    if existing is not None:
        match = MARKER.match(existing.get("body") or "")
        if match is None:
            raise DigestError(f"Open digest #{existing['number']} lost its issues marker; nothing is rewritten")
        previous = [int(value) for value in match[1].split(",") if value]
    included = sorted(set(previous) | set(selected))
    records = {number: recorded(source, number, settings.trusted) for number in included}
    body = render(source.repo, included, records, splice_items(source, settings.trusted))
    if len(body) > BODY_LIMIT:
        raise DigestError(f"The digest body would exceed {BODY_LIMIT} characters; triage and close the open digest")
    publication.require(body, "body")
    result: dict[str, Any] = {"selected": selected, "digest": None if existing is None else existing["html_url"]}
    if dry_run:
        return {**result, "state": "dry-run", "body": body}
    present = source.labels()
    for name, (color, description) in (
        (settings.digest_label, DIGEST_COLOR),
        (settings.collected_label, COLLECTED_COLOR),
    ):
        if name not in present:
            source.create_label(name, color, description)
    if existing is None:
        # The digest carries the collected label so its own closure is never selected.
        created = source.create_issue(TITLE, body, [settings.digest_label, settings.collected_label])
        number = int(created["number"])
        result = {**result, "state": "created", "digest": created["html_url"]}
    else:
        number = int(existing["number"])
        if existing.get("body") != body:
            source.edit_body(number, body)
        result = {**result, "state": "updated"}
    # Selected issues are collected only once the published body reads back exactly.
    if source.issue_body(number) != body:
        raise DigestError(f"Digest #{number} did not read back as published; nothing was collected")
    for number in selected:
        source.add_label(number, settings.collected_label)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice.py learnings", description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Read and render only; write nothing")
    args = parser.parse_args(argv)
    try:
        config = load_config(required=True)
        repo = repository()
        label, collected = digest_labels(config)
        settings = Digest(label, collected, Settings.from_config(config, repo).trusted_authors)
        result = digest(GitHubSource(Gh(repo)), settings, dry_run=args.dry_run)
    except (RuntimeError, KeyError, ValueError, OSError) as error:
        reason = publication.screened(str(error))
        print(json.dumps({"state": "blocked", "reason": reason}))
        print(f"BLOCKED: {reason}", file=sys.stderr)
        return 2
    print(json.dumps(publication.safe_result(result), sort_keys=True))
    return 0

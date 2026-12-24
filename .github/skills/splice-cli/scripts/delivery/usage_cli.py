"""`splice.py usage`: every recorded usage record of this repository's deliveries as CSV, one row per closure,
read from the trusted `usage` records on every issue (open, closed or reopened) with one paginated read of the
repository's issue comments, with every usage measurement the record publishes and the effective Budget's recorded
extensions. It reads no private local state, so every clone exports the same rows (PRIV-USAGE-5); a measurement a
record lacks or holds null is empty. Read-only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Protocol

from delivery.common import BlockedError, Gh, load_config, repository
from delivery.digest import GitHubSource
from delivery.github import Comment, Settings
from delivery.lifecycle import MARKER, budget_extensions, read_records
from delivery.usage import csv_rows


class Source(Protocol):
    def repository_comments(self, since: str | None) -> list[tuple[int, Comment]]: ...


def usage_records(source: Source, trusted: frozenset[str], since: str | None = None) -> list[dict[str, Any]]:
    """The usage records on every issue (recorded on or after `since`, an ISO date, when given), by issue number,
    each with the limits of the delegated Budget extensions recorded for its acceptance (`budget_extensions`)."""
    by_issue: dict[int, list[Comment]] = {}
    for number, comment in source.repository_comments(None):
        if comment.body.startswith(MARKER):
            by_issue.setdefault(number, []).append(comment)
    found = []
    for number, comments in by_issue.items():
        records, _malformed = read_records(comments, number, trusted)
        for record in records:
            if record.kind != "usage" or (since and record.created_at < since):
                continue
            acceptance = next((item for item in records if item.url == record.data["usage"]["event"]), None)
            extensions = budget_extensions(records, acceptance) if acceptance is not None else []
            found.append({**record.data["usage"], "budget_extensions": extensions})
    return sorted(found, key=lambda usage: (usage["issue"], usage["event"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice.py usage", description=__doc__)
    parser.add_argument("--since", help="Only usage recorded on or after this date (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, help="Write the CSV to this file instead of standard output")
    args = parser.parse_args(argv)
    try:
        config = load_config(required=True)
        repo = repository()
        trusted = Settings.from_config(config, repo).trusted_authors
        records = usage_records(GitHubSource(Gh(repo)), trusted, args.since)
        text = csv_rows(records)
    except (BlockedError, KeyError, ValueError, OSError) as error:
        print(json.dumps({"state": "blocked", "reason": str(error)}))
        return 2
    if args.output is None:
        sys.stdout.write(text)
    else:
        args.output.write_text(text, encoding="utf-8")
        print(json.dumps({"state": "written", "output": str(args.output), "rows": text.count("\n") - 1}))
    return 0

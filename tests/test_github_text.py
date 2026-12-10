from __future__ import annotations

import hashlib
import json

import github_text
import pytest
from github_text import FIELDS, Text, connections, scan
from github_text import github_text as fetch_text

DIGESTS = frozenset({hashlib.sha256(b"zorblat").hexdigest()})


@pytest.mark.parametrize("field", FIELDS)
def test_scan_flags_each_field_without_disclosing_text(field: str) -> None:
    report = scan(iter([Text("item", field, "ZORBLAT_token zorblatDB")]), DIGESTS, (7,))
    assert report["findings"] == [{"item": "item", "field": field, "count": 2}]
    assert report["flagged"][field] == 2
    assert "zorblat" not in json.dumps(report).lower()
    assert scan(iter([Text("item", field, "clean xzorblat zorbla")]), DIGESTS, (7,))["findings"] == []


def test_connections_paginates_and_rejects_missing_nodes(monkeypatch: pytest.MonkeyPatch) -> None:
    cursors = []

    def graphql(query: str, variables: dict) -> dict:
        cursors.append(variables["cursor"])
        return {
            "nodes": [
                {
                    "__typename": "Issue",
                    "id": "i",
                    "userContentEdits": {
                        "nodes": [{"id": variables["cursor"] or "first"}],
                        "pageInfo": {"hasNextPage": variables["cursor"] is None, "endCursor": "next"},
                    },
                }
            ]
        }

    monkeypatch.setattr(github_text, "graphql", graphql)
    assert list(connections(["i"], "Issue", "userContentEdits", "id")) == [
        ("i", {"id": "first"}),
        ("i", {"id": "next"}),
    ]
    assert cursors == [None, "next"]
    monkeypatch.setattr(github_text, "graphql", lambda *_: {"nodes": [None]})
    with pytest.raises(RuntimeError, match="Missing"):
        list(connections(["i"], "Issue", "userContentEdits", "id"))


@pytest.mark.parametrize("text", ["clean", "zorblat"])
def test_fetches_all_text_kinds_and_live_revisions(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    def rest(path: str) -> list[dict]:
        if "/issues?" in path:
            return [
                {"node_id": "i", "html_url": "issue", "title": text, "body": text},
                {"node_id": "p", "html_url": "pr", "title": text, "body": text, "pull_request": {}},
            ]
        if "/releases?" in path:
            return [{"html_url": "release", "name": text, "body": text}]
        return [{"node_id": path.split("/")[-1], "html_url": path, "body": text}]

    def connected(ids: list[str], kind: str, field: str, selection: str):
        for node_id in ids:
            if field == "reviews":
                yield node_id, {"id": "review", "url": "review", "body": text}
            elif field == "timelineItems":
                yield (
                    node_id,
                    {
                        "__typename": "RenamedTitleEvent",
                        "id": "event",
                        "previousTitle": text,
                        "currentTitle": text,
                    },
                )
            else:
                yield node_id, {"id": "edit", "diff": text, "deletedAt": None, "editedAt": "date"}
                yield node_id, {"id": "deleted", "diff": None, "deletedAt": "date", "editedAt": "date"}

    monkeypatch.setattr(github_text, "rest", rest)
    monkeypatch.setattr(github_text, "connections", connected)
    texts = list(fetch_text("owner/repo"))
    assert {text.field for text in texts} == set(FIELDS)
    assert all("deleted" not in text.item for text in texts)
    assert sum(text.field.endswith(".revision") for text in texts) == 5
    report = scan(iter(texts), DIGESTS, (7,))
    if text == "zorblat":
        assert {finding["field"] for finding in report["findings"]} == set(FIELDS)
    else:
        assert report["findings"] == []


def test_api_errors_are_not_clean_scans(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    def failed(repo: str):
        yield Text("item", "Issue.body", "clean")
        raise RuntimeError("API unavailable")

    monkeypatch.setattr(github_text, "github_text", failed)
    assert github_text.main(["--repo", "owner/repo"]) == 2
    assert json.loads(capsys.readouterr().out) == {"complete": False, "error": "API unavailable"}


def test_live_revision_without_text_is_not_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        github_text,
        "rest",
        lambda path: [{"node_id": "i", "html_url": "issue", "title": "", "body": ""}] if "/issues?" in path else [],
    )
    monkeypatch.setattr(
        github_text,
        "connections",
        lambda ids, *args: iter((node_id, {"id": "edit", "diff": None, "deletedAt": None}) for node_id in ids),
    )
    with pytest.raises(RuntimeError, match="Unreadable edit revision"):
        list(fetch_text("owner/repo"))


def test_identifiers_are_redacted_too() -> None:
    report = scan(iter([Text("release/zorblat-tag", "Release.body", "zorblat")]), DIGESTS, (7,))
    assert report["findings"] == [{"item": "release/[redacted]-tag", "field": "Release.body", "count": 1}]

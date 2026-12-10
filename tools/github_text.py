"""Read-only, redacted scan of GitHub text and its available edit history."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

FORBIDDEN_DIGESTS = frozenset(
    {
        "7d50f20853334a3098a0e7389adfc0a56755c7df9606af98c97ccf7aad34ebaa",
        "faa2a9bdcc837728fffdebbca0ada344aca67ebe6aa54836d298377820590de2",
        "8368e1ace1f25a6c05d2b6929a0c4e66d66bb428c9b59a8a94cf39da653b25c3",
        "dcfe74ebfe0df65745d83e179343c188faf2bf1b395d9bada5ba56e243fdddf5",
        "8b3ed8af70bd3b1d283fdbd462a4bc22044c6d1877fac90ed56cf8d7e5c80423",
    }
)
FORBIDDEN_LENGTHS = (4, 6, 9, 10)


def forbidden_words(
    text: str, digests: frozenset[str] = FORBIDDEN_DIGESTS, lengths: tuple[int, ...] = FORBIDDEN_LENGTHS
) -> set[str]:
    """Find distinct lowercase words and identifier parts starting with a forbidden term."""
    return {
        word
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if any(hashlib.sha256(word[:n].encode()).hexdigest() in digests for n in lengths if len(word) >= n)
    }


def redacted(
    text: str, digests: frozenset[str] = FORBIDDEN_DIGESTS, lengths: tuple[int, ...] = FORBIDDEN_LENGTHS
) -> str:
    words = forbidden_words(text, digests, lengths)
    return re.sub(r"[A-Za-z0-9]+", lambda match: "[redacted]" if match[0].lower() in words else match[0], text)


def api(*args: str) -> object:
    result = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("GitHub API request failed; scan incomplete (check gh authentication and API access)")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("GitHub returned invalid JSON; scan incomplete") from error
    if isinstance(value, dict) and value.get("errors"):
        raise RuntimeError("GitHub GraphQL returned errors; scan incomplete")
    return value


def rest(path: str) -> list[dict]:
    pages = api("--paginate", "--slurp", path)
    if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
        raise RuntimeError("Unexpected GitHub REST connection; scan incomplete")
    return [item for page in pages for item in page]


def connections(ids: list[str], kind: str, field: str, selection: str) -> Iterator[tuple[str, dict]]:
    pending = [(node_id, None) for node_id in ids]
    while pending:
        cursor = pending[0][1]
        batch = [entry for entry in pending if entry[1] == cursor][:20]
        pending = [entry for entry in pending if entry not in batch]
        query = (
            "query($ids:[ID!]!,$cursor:String){nodes(ids:$ids){__typename ... on "
            + kind
            + "{id "
            + field
            + "(first:100,after:$cursor"
            + (",itemTypes:[RENAMED_TITLE_EVENT]" if field == "timelineItems" else "")
            + "){nodes{"
            + selection
            + "} pageInfo{hasNextPage endCursor}}}}}"
        )
        response = graphql(query, {"ids": [entry[0] for entry in batch], "cursor": cursor})
        nodes = response["nodes"]
        if len(nodes) != len(batch):
            raise RuntimeError("Missing GitHub nodes; scan incomplete")
        for node in nodes:
            if node is None or node.get("__typename") != kind:
                raise RuntimeError("Missing or unexpected GitHub node; scan incomplete")
            connection = node[field]
            for child in connection["nodes"]:
                yield node["id"], child
            page = connection["pageInfo"]
            if page["hasNextPage"]:
                if not page["endCursor"] or page["endCursor"] == cursor:
                    raise RuntimeError("GitHub pagination did not advance; scan incomplete")
                pending.append((node["id"], page["endCursor"]))


def graphql(query: str, variables: dict) -> dict:
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps({"query": query, "variables": variables}),
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError("GitHub GraphQL request failed; scan incomplete (check authentication and API access)")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("GitHub returned invalid JSON; scan incomplete") from error
    if value.get("errors") or not value.get("data"):
        raise RuntimeError("GitHub GraphQL returned errors or missing data; scan incomplete")
    return value["data"]


@dataclass(frozen=True)
class Text:
    item: str
    field: str
    value: str


def github_text(repo: str) -> Iterator[Text]:
    subjects: dict[str, dict[str, str]] = {}
    for issue in rest(f"repos/{repo}/issues?state=all&per_page=100"):
        kind = "PullRequest" if "pull_request" in issue else "Issue"
        subjects.setdefault(kind, {})[issue["node_id"]] = issue["html_url"]
        for field in ("title", "body"):
            yield Text(issue["html_url"], f"{kind}.{field}", issue[field] or "")
    for endpoint, kind in (("issues/comments", "IssueComment"), ("pulls/comments", "PullRequestReviewComment")):
        for comment in rest(f"repos/{repo}/{endpoint}?per_page=100"):
            subjects.setdefault(kind, {})[comment["node_id"]] = comment["html_url"]
            yield Text(comment["html_url"], f"{kind}.body", comment["body"])
    reviews = subjects.setdefault("PullRequestReview", {})
    for _, review in connections(list(subjects.get("PullRequest", {})), "PullRequest", "reviews", "id url body"):
        reviews[review["id"]] = review["url"]
        yield Text(review["url"], "PullRequestReview.body", review["body"])
    for kind, items in subjects.items():
        for parent, revision in connections(list(items), kind, "userContentEdits", "id diff deletedAt editedAt"):
            if revision["deletedAt"]:
                continue
            if revision["diff"] is None:
                raise RuntimeError(f"Unreadable edit revision for {items[parent]}; scan incomplete")
            yield Text(
                f"{items[parent]} (revision {revision['id']}, {revision['editedAt']})",
                f"{kind}.revision",
                revision["diff"],
            )
    for kind in ("Issue", "PullRequest"):
        for parent, event in connections(
            list(subjects.get(kind, {})),
            kind,
            "timelineItems",
            "__typename ... on RenamedTitleEvent{id previousTitle currentTitle}",
        ):
            if event["__typename"] == "RenamedTitleEvent":
                for field in ("previousTitle", "currentTitle"):
                    yield Text(
                        f"{subjects[kind][parent]} (title revision {event['id']})", f"{kind}.{field}", event[field]
                    )
    for release in rest(f"repos/{repo}/releases?per_page=100"):
        for field in ("name", "body"):
            yield Text(release["html_url"], f"Release.{field}", release[field] or "")


FIELDS = tuple(
    [
        f"{kind}.{field}"
        for kind in ("Issue", "PullRequest")
        for field in ("title", "body", "previousTitle", "currentTitle")
    ]
    + [
        f"{kind}.{field}"
        for kind in ("IssueComment", "PullRequestReviewComment", "PullRequestReview")
        for field in ("body",)
    ]
    + [
        f"{kind}.revision"
        for kind in ("Issue", "PullRequest", "IssueComment", "PullRequestReviewComment", "PullRequestReview")
    ]
    + ["Release.name", "Release.body"]
)


def scan(
    texts: Iterator[Text],
    digests: frozenset[str] = FORBIDDEN_DIGESTS,
    lengths: tuple[int, ...] = FORBIDDEN_LENGTHS,
) -> dict:
    checked: Counter[str] = Counter(dict.fromkeys(FIELDS, 0))
    flagged: Counter[str] = Counter(dict.fromkeys(FIELDS, 0))
    findings = []
    for text in texts:
        checked[text.field] += 1
        count = len(forbidden_words(text.value, digests, lengths))
        flagged[text.field] += count
        if count:
            findings.append({"item": redacted(text.item, digests, lengths), "field": text.field, "count": count})
    return {"complete": True, "checked": dict(checked), "flagged": dict(flagged), "findings": findings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="GitHub owner/repository")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        parser.error("--repo must be owner/repository")
    try:
        report = scan(github_text(args.repo))
    except RuntimeError as error:
        print(json.dumps({"complete": False, "error": redacted(str(error))}))
        return 2
    except (KeyError, TypeError):
        print(json.dumps({"complete": False, "error": "Unexpected GitHub response schema; scan incomplete"}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())

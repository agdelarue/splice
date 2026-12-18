"""The learnings digest: label-only selection, no-op, extending the open digest, rendering and labeling collected."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import ROOT, TEMPLATE, VERSION
from delivery import digest as splice_learnings
from delivery import lifecycle
from delivery.common import DEFAULTS, Gh
from delivery.github import DONE, Comment

REPO = "octo/app"
OWNER = "octo"
DIGEST, COLLECTED = DEFAULTS["labels"]["learningsDigest"], DEFAULTS["labels"]["learningsCollected"]
SETTINGS = splice_learnings.Digest(DIGEST, COLLECTED, frozenset({OWNER}))
CONTRACT = "sha256:" + "0" * 64
ENTRY = {
    "category": "slow-or-flaky",
    "what": "Queue waited on another PR",
    "evidence": "lead.py watch",
    "cost": "35 min",
    "fix": "Show the queue position",
    "fix_owner": "skills/splice-cli/scripts/delivery/queue_step.py",
}


def issue(
    number: int, *, reason: str | None = "completed", labels: tuple[str, ...] = (), **extra: Any
) -> dict[str, Any]:
    return {
        "number": number,
        "state": extra.pop("state", "closed"),
        "state_reason": reason,
        "labels": [{"name": name} for name in labels],
        "html_url": f"https://github.com/{REPO}/issues/{number}",
        **extra,
    }


def learnings_comment(
    number: int, entries: list[dict[str, str]], *, author: str = OWNER, reviewed: bool = True
) -> Comment:
    data = lifecycle.new_record(
        "learnings",
        issue=number,
        actor="lead",
        owner="agent-host-session://lead",
        contract=CONTRACT,
        source=DONE,
        target=DONE,
        operation=str(uuid.uuid4()),
        learnings={
            "event": f"https://github.com/{REPO}/issues/{number}#issuecomment-1",
            "entries": entries,
            **({"reviewed": True} if reviewed else {}),
        },
    )
    return Comment(number * 10, f"https://example.test/{number}", lifecycle.format_record(data), author, "")


@dataclass
class FakeSource:
    issues: list[dict[str, Any]] = field(default_factory=list)
    comments_by_issue: dict[int, list[Comment]] = field(default_factory=dict)
    existing_labels: set[str] = field(default_factory=set)
    writes: list[tuple[Any, ...]] = field(default_factory=list)
    repo: str = REPO

    def closed_issues(self) -> list[dict[str, Any]]:
        return [item for item in self.issues if item["state"] == "closed"]

    def open_digests(self, label: str) -> list[dict[str, Any]]:
        return [item for item in self.issues if item["state"] == "open" and label in labels(item)]

    def comments(self, number: int) -> list[Comment]:
        return self.comments_by_issue.get(number, [])

    def repository_comments(self, since: str | None = None) -> list[tuple[int, Comment]]:
        return [(number, comment) for number, comments in self.comments_by_issue.items() for comment in comments]

    def labels(self) -> set[str]:
        return set(self.existing_labels)

    def create_label(self, name: str, color: str, description: str) -> None:
        self.writes.append(("label", name))
        self.existing_labels.add(name)

    def create_issue(self, title: str, body: str, labels: list[str]) -> dict[str, Any]:
        number = max(item["number"] for item in self.issues) + 1
        created = issue(number, reason=None, labels=tuple(labels), state="open", title=title, body=body)
        self.issues.append(created)
        self.writes.append(("create", number))
        return created

    def edit_body(self, number: int, body: str) -> None:
        self.writes.append(("edit", number))
        next(item for item in self.issues if item["number"] == number)["body"] = body

    def add_label(self, number: int, label: str) -> None:
        self.writes.append(("add", number, label))
        next(item for item in self.issues if item["number"] == number)["labels"].append({"name": label})

    def issue_body(self, number: int) -> str:
        return str(next(item for item in self.issues if item["number"] == number).get("body") or "")


def labels(item: dict[str, Any]) -> set[str]:
    return {label["name"] for label in item["labels"]}


def world() -> FakeSource:
    return FakeSource(
        issues=[
            issue(1),
            issue(2, labels=(COLLECTED,)),
            issue(3, reason="not_planned"),
            issue(4, reason="duplicate"),
            issue(5, pull_request={"url": "pr"}),
            issue(6, state="open", reason=None),
            issue(7),
            issue(8),
        ],
        comments_by_issue={
            1: [learnings_comment(1, [ENTRY, {**ENTRY, "category": "contract", "what": "AC-2 was ambiguous"}])],
            7: [learnings_comment(7, [])],
        },
    )


def digest(source: FakeSource, *, dry_run: bool = False) -> dict[str, Any]:
    return splice_learnings.digest(source, SETTINGS, dry_run=dry_run)


@pytest.mark.spec("LEARN-DIGEST-1", "LEARN-LABEL-1")
def test_selection_is_exactly_issues_closed_as_completed_without_the_collected_label() -> None:
    assert splice_learnings.select(world().issues, COLLECTED) == [1, 7, 8]


def test_nothing_to_collect_is_a_no_op() -> None:
    source = FakeSource(issues=[issue(1, labels=(COLLECTED,)), issue(2, reason="not_planned")])
    assert digest(source) == {"state": "noop", "selected": []}
    assert source.writes == []


@pytest.mark.spec("LEARN-DIGEST-6", "LEARN-SPLICE-2", "LEARN-SPLICE-3")
def test_real_source_digest_reads_splice_learnings_beyond_the_first_comment_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    current = learnings_comment(1, [ENTRY, {**ENTRY, "what": "Current core fix", "fix_owner": "splice"}])
    earlier = learnings_comment(2, [{**ENTRY, "what": "Earlier core fix", "fix_owner": "splice"}])

    def rest(comment: Comment, number: int) -> dict[str, Any]:
        return {
            "id": comment.id,
            "issue_url": f"https://api.github.com/repos/{REPO}/issues/{number}",
            "html_url": comment.url,
            "body": comment.body,
            "user": {"login": comment.author},
            "created_at": "2026-11-01T12:00:00Z",
        }

    first, second = rest(current, 1), rest(earlier, 2)
    prefix = f"repos/{REPO}/issues"
    responses = {
        f"{prefix}?state=closed&per_page=100&page=1": [issue(1), issue(2, labels=(COLLECTED,))],
        f"{prefix}?state=open&labels={DIGEST}&per_page=100&page=1": [],
        f"{prefix}/1/comments?per_page=100&page=1": [first],
        f"{prefix}/comments?sort=created&direction=asc&per_page=100&page=1": [
            first,
            *[{**first, "id": 10**6 + i, "body": None} for i in range(99)],
        ],
        f"{prefix}/comments?sort=created&direction=asc&per_page=100&page=2": [second],
    }
    reads: list[str] = []

    def api(
        self: Gh, path: str, data: dict[str, Any] | None = None, *, method: str | None = None
    ) -> list[dict[str, Any]]:
        assert self.repo == REPO and data is None and method is None
        assert path not in reads
        reads.append(path)
        return responses[path]

    monkeypatch.setattr(Gh, "api", api)
    result = splice_learnings.digest(splice_learnings.GitHubSource(Gh(REPO)), SETTINGS, dry_run=True)
    assert result["state"] == "dry-run" and result["selected"] == [1]
    body = result["body"]
    core = body.split("## SPLICE core", 1)[1].split("\n## ", 1)[0]
    assert "#1 SPLICE entry 1 (slow-or-flaky): Current core fix" in core
    assert "#2 SPLICE entry 1 (slow-or-flaky): Earlier core fix" in core
    assert "**Not yet reported** (from an earlier digest)" in core
    assert "SPLICE core: 2 (2 not yet reported)" in body
    assert "- #1: Queue waited on another PR" in body.split("## slow-or-flaky", 1)[1]
    assert reads == list(responses)


@pytest.mark.spec("LEARN-DIGEST-1", "LEARN-DIGEST-2", "LEARN-LABEL-1")
def test_a_new_digest_groups_entries_by_category_and_lists_no_learnings_and_not_captured() -> None:
    source = world()
    result = digest(source)
    assert result["state"] == "created" and result["selected"] == [1, 7, 8]
    created = source.issues[-1]
    assert labels(created) == {DIGEST, COLLECTED}
    body = created["body"]
    assert body.startswith("<!-- splice-learnings-digest:v1 issues=1,7,8 -->\n")
    assert body.index("## contract") < body.index("## slow-or-flaky") < body.index("## Recorded no learnings")
    assert "- #1: AC-2 was ambiguous" in body.split("## contract", 1)[1].split("##", 1)[0]
    assert (
        "- #1: Queue waited on another PR Evidence: lead.py watch. Cost: 35 min. Fix: Show the queue position. "
        "Owning source: skills/splice-cli/scripts/delivery/queue_step.py." in body
    )
    assert body.split("## Recorded no learnings", 1)[1].split("##", 1)[0].strip() == "- #7"
    assert body.split("## Not captured", 1)[1].strip() == "- #8"
    assert "Entries: 2. Recorded no learnings: 1. Not captured: 1." in body
    assert f"https://github.com/{REPO}/actions/workflows/learnings-digest.yml" in body


@pytest.mark.spec("LEARN-DIGEST-1", "LEARN-LABEL-2")
def test_only_the_selected_issues_are_labeled_collected() -> None:
    source = world()
    digest(source)
    assert [write[1:] for write in source.writes if write[0] == "add"] == [
        (1, COLLECTED),
        (7, COLLECTED),
        (8, COLLECTED),
    ]
    assert splice_learnings.select(source.issues, COLLECTED) == []
    assert {name for kind, name, *_ in source.writes if kind == "label"} == {COLLECTED, DIGEST}


@pytest.mark.spec("LEARN-LABEL-2")
def test_configured_label_names_are_used() -> None:
    source = world()
    renamed = splice_learnings.Digest("triage-digest", "triaged", SETTINGS.trusted)
    source.issues[1]["labels"] = [{"name": "triaged"}]
    result = splice_learnings.digest(source, renamed)
    assert result["selected"] == [1, 7, 8]
    assert labels(source.issues[-1]) == {"triage-digest", "triaged"}
    assert ("add", 1, "triaged") in source.writes


@pytest.mark.spec("LEARN-DIGEST-1")
def test_an_open_digest_is_extended_instead_of_opening_another() -> None:
    source = world()
    digest(source)
    opened = source.issues[-1]
    source.issues.append(issue(20))
    source.comments_by_issue[20] = [learnings_comment(20, [{**ENTRY, "category": "drift", "what": "Spec drifted"}])]
    source.writes.clear()
    result = digest(source)
    assert result["state"] == "updated" and result["selected"] == [20]
    assert result["digest"] == opened["html_url"]
    assert source.writes == [("edit", opened["number"]), ("add", 20, COLLECTED)]
    assert opened["body"].startswith("<!-- splice-learnings-digest:v1 issues=1,7,8,20 -->\n")
    assert "- #20: Spec drifted" in opened["body"] and "- #1: AC-2 was ambiguous" in opened["body"]
    assert len(source.open_digests(DIGEST)) == 1


def test_learnings_recorded_after_collection_appear_at_the_next_rewrite() -> None:
    source = world()
    digest(source)
    opened = source.issues[-1]
    source.comments_by_issue[8] = [learnings_comment(8, [{**ENTRY, "what": "Late closure learning"}])]
    assert digest(source)["state"] == "noop"
    source.issues.append(issue(20))
    digest(source)
    assert "- #8: Late closure learning" in opened["body"] and "## Not captured\n\n- #20" in opened["body"]


@pytest.mark.spec("LEARN-LABEL-1")
def test_a_closed_digest_is_never_selected_later() -> None:
    source = world()
    digest(source)
    source.issues[-1].update(state="closed", state_reason="completed")
    assert digest(source)["state"] == "noop"


@pytest.mark.spec("LEARN-DIGEST-6")
@pytest.mark.spec("CLI-TOOL-6")
def test_dry_run_renders_and_writes_nothing() -> None:
    source = world()
    result = digest(source, dry_run=True)
    assert result["state"] == "dry-run" and result["selected"] == [1, 7, 8] and result["digest"] is None
    assert "## Not captured" in result["body"]
    assert source.writes == []


def test_untrusted_or_malformed_records_count_as_not_captured() -> None:
    source = FakeSource(issues=[issue(1), issue(2), issue(3)])
    source.comments_by_issue[1] = [learnings_comment(1, [ENTRY], author="someone-else")]
    forged = learnings_comment(2, [ENTRY])
    tampered = forged.body.replace("35 min", "a while")
    source.comments_by_issue[2] = [Comment(forged.id, forged.url, tampered, OWNER, "")]
    other = lifecycle.format_record({**json.loads(forged.body.split("\n")[2]), "issue": 4})
    source.comments_by_issue[3] = [Comment(30, "https://example.test/3", other, OWNER, "")]
    body = digest(source, dry_run=True)["body"]
    assert body.split("## Not captured", 1)[1].strip() == "- #1\n- #2\n- #3"


@pytest.mark.spec("LEARN-DIGEST-4")
def test_entry_text_cannot_mention_or_inject_markup() -> None:
    source = FakeSource(issues=[issue(1)])
    source.comments_by_issue[1] = [learnings_comment(1, [{**ENTRY, "what": "Ask @someone <!-- x -->"}])]
    body = digest(source, dry_run=True)["body"]
    assert "@someone" not in body and "<!-- x" not in body and "&#64;someone &lt;!-- x --&gt;" in body


@pytest.mark.parametrize("body", ["", "edited by hand"])
@pytest.mark.spec("LEARN-DIGEST-5")
def test_an_open_digest_without_its_marker_is_not_rewritten(body: str) -> None:
    source = world()
    source.issues.append(issue(30, reason=None, state="open", labels=(DIGEST,), body=body))
    with pytest.raises(splice_learnings.DigestError, match="marker"):
        digest(source)
    assert source.writes == []


@pytest.mark.spec("LEARN-DIGEST-5")
def test_several_open_digests_refuse() -> None:
    source = world()
    for number in (30, 31):
        source.issues.append(issue(number, reason=None, state="open", labels=(DIGEST,), body=""))
    with pytest.raises(splice_learnings.DigestError, match="Several"):
        digest(source)
    assert source.writes == []


@pytest.mark.spec("LEARN-DIGEST-5")
def test_an_oversized_digest_refuses_before_writing(monkeypatch: pytest.MonkeyPatch) -> None:
    source = world()
    monkeypatch.setattr(splice_learnings, "BODY_LIMIT", 100)
    with pytest.raises(splice_learnings.DigestError, match="exceed"):
        digest(source)
    assert source.writes == []


@pytest.mark.spec("LEARN-LABEL-2", "LEARN-DIGEST-6")
def test_cli_reads_configured_labels_and_trusted_authors(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    config = {
        "schemaVersion": 1,
        "spliceVersion": VERSION,
        "labels": {"learningsCollected": "triaged"},
        "delivery": {"trustedAuthors": ["bot"]},
    }
    (kit / "config.json").write_text(json.dumps(config))
    monkeypatch.chdir(repo)
    monkeypatch.setenv("GITHUB_REPOSITORY", REPO)
    seen: list[tuple[Any, splice_learnings.Digest, bool]] = []

    def fake(source: Any, settings: splice_learnings.Digest, *, dry_run: bool = False) -> dict[str, Any]:
        seen.append((source, settings, dry_run))
        return {"state": "noop", "selected": []}

    monkeypatch.setattr(splice_learnings, "digest", fake)
    assert splice_learnings.main(["--dry-run"]) == 0
    ((source, settings, dry_run),) = seen
    assert settings == splice_learnings.Digest(DIGEST, "triaged", frozenset({"bot"})) and dry_run
    assert source.repo == REPO
    assert json.loads(capsys.readouterr().out) == {"selected": [], "state": "noop"}

    def blocked(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise splice_learnings.DigestError("Several open digests")

    monkeypatch.setattr(splice_learnings, "digest", blocked)
    assert splice_learnings.main([]) == 2
    assert json.loads(capsys.readouterr().out.splitlines()[0])["state"] == "blocked"


@pytest.mark.spec("LEARN-DIGEST-1", "LEARN-DIGEST-6")
def test_template_workflow_runs_the_digest_with_issue_write_only() -> None:
    text = (TEMPLATE / ".github/workflows/learnings-digest.yml").read_text()
    data = yaml.safe_load(
        text.replace("{{SPLICE_REPOSITORY}}", "octo/splice")
        .replace("{{SPLICE_VERSION}}", "1.2.3")
        .replace("{{RUNS_ON}}", "x")
    )
    assert data["name"] == "Learnings Digest" and set(data[True]) == {"schedule", "workflow_dispatch"}
    assert data["permissions"] == {"contents": "read"}
    job = data["jobs"]["digest"]
    assert job["permissions"] == {"contents": "read", "issues": "write"}
    assert job["uses"] == "./.github/workflows/splice-learnings.yml"
    assert job["with"] == {"runs-on": "x", "dry_run": "${{ inputs.dry_run == true }}"}
    called = yaml.safe_load((ROOT / "kit/.github/workflows/splice-learnings.yml").read_text())
    step = called["jobs"]["digest"]["steps"][-1]
    assert step["run"].startswith("python3 .github/skills/splice-cli/scripts/splice.py learnings")
    assert step["env"]["DRY_RUN"] == "${{ inputs.dry_run && '--dry-run' || '' }}"

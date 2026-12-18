"""Release compatibility: what the previous minor wrote (delivery records, seeded calls of SPLICE's reusable
workflows) keeps working with this release, and a layout migration is applied by `upgrade`, previewed."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_install import LEGACY_BLOCK, run

from conftest import ROOT, run_git
from delivery import install, lane_migration, lifecycle
from delivery.contract import canonical_tier
from delivery.github import Comment

FIXTURE = ROOT / "tests/fixtures/release-0.28.1"
CALL = re.compile(r"^\./\.github/workflows/(splice-[\w-]+\.yml)$")
# The previous minor's seeded workflows, which call SPLICE's reusable workflows remotely at its tag.
PREVIOUS_MINOR = ROOT / "tests/fixtures/release-0.32.0"
# The release this one upgrades from: its seeded workflows and the delivery histories its engine wrote.
PREVIOUS_RELEASE = ROOT / "tests/fixtures/release-0.36.0"


def previous_records() -> tuple[int, list[dict[str, Any]]]:
    data = json.loads((FIXTURE / "records.json").read_text())
    assert data["release"] == "0.28.1"
    return int(data["issue"]), data["records"]


@pytest.mark.spec("INSTALL-UPGRADE-4", "INSTALL-UPGRADE-5")
def test_records_the_previous_minor_wrote_are_read_after_explicit_lane_migration() -> None:
    issue, records = previous_records()
    kinds = {record["kind"] for record in records}
    assert kinds >= {"approval", "dispatch", "acknowledgement", "pause", "answer", "proof", "queue", "learnings"}
    for index, record in enumerate(records, 1):
        body, _sources = lane_migration.record_edit(lifecycle.format_record(record))
        record = json.loads(body.split("```json\n", 1)[1].rsplit("\n```", 1)[0])
        expected = record
        if record["kind"] == "usage":
            usage = {key: value for key, value in record["usage"].items() if key != "effort"}
            usage["tier"] = canonical_tier(usage["tier"])
            expected = {**record, "usage": usage}
        assert lifecycle.check_record(record, issue) == expected, record["kind"]
        comment = Comment(index, f"u{index}", lifecycle.format_record(record), "example-owner", "2026-12-08T00:00:00Z")
        parsed = lifecycle.parse_record(comment, issue, frozenset({"example-owner"}))
        assert parsed is not None and parsed.kind == record["kind"]


def inputs(workflow: Path) -> tuple[set[str], set[str], set[str]]:
    """(input names, required input names, secret names) of a reusable workflow's workflow_call."""
    call = yaml.safe_load(workflow.read_text())[True]["workflow_call"]
    declared = call.get("inputs") or {}
    required = {name for name, spec in declared.items() if spec.get("required") and "default" not in spec}
    return set(declared), required, set(call.get("secrets") or {})


@pytest.mark.spec("INSTALL-UPGRADE-4", "INSTALL-UPGRADE-10")
@pytest.mark.parametrize("fixture", [FIXTURE, PREVIOUS_MINOR, PREVIOUS_RELEASE], ids=lambda path: path.name)
def test_every_call_a_previous_release_seeded_is_migrated_to_this_releases_installed_workflows(fixture: Path) -> None:
    from delivery.kit import localized

    checked = 0
    for path in sorted((fixture / "workflows").glob("*.yml")):
        text = path.read_text().replace("{{TEST_SETUP}}\n", "").replace("{{SPLICE_REPOSITORY}}", "agdelarue/splice")
        text = re.sub(r"\{\{[A-Z_]+\}\}", "x", text)
        text, _renames = install.promotion_workflow(text)
        text, _rewrites = localized(text)
        assert "agdelarue/splice" not in text, path.name
        for job in (yaml.safe_load(text).get("jobs") or {}).values():
            match = CALL.search(str(job.get("uses", "")))
            if match is None:
                assert "/splice-" not in str(job.get("uses", "")), path.name
                continue
            names, required, secrets = inputs(ROOT / "kit/.github/workflows" / match[1])
            given = set(job.get("with") or {})
            assert given <= names and required <= given, (path.name, match[1], given - names, required - given)
            passed = job.get("secrets")
            assert passed in (None, "inherit") or set(passed) <= secrets, (path.name, match[1])
            checked += 1
    assert checked >= 8


@pytest.mark.spec("INSTALL-UPGRADE-5")
def test_a_layout_migration_is_previewed_by_upgrade_and_applied_in_the_same_change(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    legacy = repo / ".github/splice"
    legacy.mkdir(parents=True)
    (legacy / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": "0.27.0"}) + "\n")
    (repo / ".github/copilot-instructions.md").write_text("# Ours\n\n" + LEGACY_BLOCK)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "SPLICE 0.27")
    preview = run(repo, capsys)
    migrations = {r["path"] for r in preview if r.get("kind") == "migrate"}
    assert migrations == {".splice/config.json", ".github/splice/", ".github/copilot-instructions.md"}
    assert run_git(repo, "status", "--porcelain") == ""  # previewed: nothing written
    applied = run(repo, capsys, "--apply")
    assert all(r["applied"] for r in applied if r.get("kind") == "migrate" and r["action"] != "keep")
    assert not legacy.exists() and (repo / ".github/copilot-instructions.md").read_text() == "# Ours\n"

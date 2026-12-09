"""Closure learnings: `close` records a structured, possibly empty list before the usage and completion report."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from conftest import cli_module
from delivery import learnings as closure
from delivery import lifecycle
from delivery_world import DECIDE, LEARNING, Lead, World

if TYPE_CHECKING:
    from collections.abc import Callable

pytest_plugins = ["delivery_fixtures"]

REPORT = {"summary": "Delivered."}


def completed(world: World) -> Lead:
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    return lead


def learnings_records(world: World, issue: int) -> list[dict[str, Any]]:
    return [record for record in world.gh.records(issue) if record["kind"] == "learnings"]


@pytest.mark.spec("LEARN-ENTRY-1")
def test_an_empty_list_is_an_explicit_no_learnings_record(world: World) -> None:
    lead = completed(world)
    assert lead.close([])["ok"]
    assert learnings_records(world, lead.issue)[0]["learnings"]["entries"] == []


@pytest.mark.parametrize(
    "body",
    [
        {"entries": [{**LEARNING, "category": "bad-luck"}]},
        {"entries": [{key: value for key, value in LEARNING.items() if key != "fix_owner"}]},
        {"entries": [{**LEARNING, "extra": "field"}]},
        {"entries": [{**LEARNING, "evidence": "line one\nline two"}]},
        {"entries": [{**LEARNING, "what": "  "}]},
        {"entries": [{**LEARNING, "cost": "a while"}]},
        {"entries": [LEARNING, "not an entry"]},
        {"entries": {}},
        {"entries": [], "none": True},
        [],
        None,
    ],
)
@pytest.mark.spec("LEARN-ENTRY-1", "LEARN-ENTRY-2", "LEARN-ENTRY-3", "LEARN-ENTRY-4")
def test_a_malformed_body_is_refused_without_writes(world: World, body: object) -> None:
    lead = completed(world)
    mark = len(world.gh.log)
    value = lead.run("close", body, REPORT)
    assert value["refusal"]["code"] == "invalid-learnings"
    assert len(world.gh.log) == mark
    assert "close" in lead.run("status")["allowed_commands"]


@pytest.mark.spec("LEARN-ENTRY-3")
def test_an_invalid_category_names_the_allowed_categories(world: World) -> None:
    lead = completed(world)
    reason = lead.run("close", {"entries": [{**LEARNING, "category": "bad-luck"}]}, REPORT)["refusal"]["reason"]
    assert "'bad-luck'" in reason and "slow-or-flaky" in reason and "human-wait" in reason


@pytest.mark.parametrize("cost", ["unknown", "12 min", "1h 5m"])
@pytest.mark.spec("LEARN-ENTRY-4")
def test_cost_is_a_measured_time_or_unknown(world: World, cost: str) -> None:
    lead = completed(world)
    assert lead.close([{**LEARNING, "cost": cost}])["ok"]


def lead_cli(lead: Lead, monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], int]:
    spec = importlib.util.spec_from_file_location("lead_learnings_cli", cli_module("lead"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    return module.main


def test_lead_cli_reads_the_close_files(
    world: World, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lead = completed(world)
    main = lead_cli(lead, monkeypatch)
    unreadable = tmp_path / "broken.json"
    unreadable.write_text("{not json", encoding="utf-8")
    body = tmp_path / "learnings.json"
    body.write_text(json.dumps({"entries": [LEARNING]}), encoding="utf-8")
    report = tmp_path / "report.json"
    report.write_text(json.dumps(REPORT), encoding="utf-8")
    for learnings, summary, code in ((unreadable, report, "invalid-learnings"), (body, unreadable, "invalid-report")):
        assert main(["--issue", str(lead.issue), "close", "--learnings", str(learnings), "--report", str(summary)]) == 2
        assert json.loads(capsys.readouterr().out)["refusal"]["code"] == code
    assert main(["--issue", str(lead.issue), "close", "--learnings", str(body), "--report", str(report)]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["command"] == "close" and value["changed"] and "queue_step" in value
    assert value["final_action"]["rename_chat"] == f"Done #{lead.issue} {lead.world.gh.issues[lead.issue].title}"
    assert learnings_records(world, lead.issue)[0]["learnings"]["entries"] == [LEARNING]


def test_a_tampered_learnings_record_is_malformed(world: World) -> None:
    lead = completed(world)
    assert lead.close([LEARNING])["ok"]
    data = learnings_records(world, lead.issue)[0]
    data["learnings"]["entries"][0]["category"] = "bad-luck"
    with pytest.raises(ValueError, match="malformed delivery record"):
        lifecycle.check_record(data, lead.issue)


def test_digest_label_names_come_from_the_configuration() -> None:
    config = {"labels": {"learningsDigest": "digest-x", "learningsCollected": "collected-x"}}
    assert closure.digest_labels(config) == ("digest-x", "collected-x")

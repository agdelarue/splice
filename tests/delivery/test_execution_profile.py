"""Execution profiles, active only when the repository configures `executionProfiles`: declared Tier, Model and
Budget, the model check, the budget pause, the `usage` record and its Project mirror. Without them none apply."""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from conftest import SCRIPTS
from delivery import lifecycle, usage
from delivery_world import (
    ANSWER,
    ASSISTANT_LINK,
    PROFILE,
    PROFILES,
    RESULTS,
    SESSION,
    Lead,
    World,
    contract_body,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]


def profile(tier: str | None, model: str | None, budget: str | None) -> tuple[tuple[str, str], ...]:
    values = (("Tier", tier), ("Model", model), ("Budget (AI credits)", budget))
    return tuple((label, value) for label, value in values if value is not None)


def validated(world: World, body: str) -> dict[str, Any]:
    return world.assistant("validate", world.issue(body), None)


@pytest.mark.parametrize("tier", ["low", "medium", "high"])
def test_each_tier_validates_with_its_model_and_reports_the_profile(profiled: World, tier: str) -> None:
    model = PROFILES["tiers"][tier]["model"]
    outcome = validated(profiled, contract_body(profile=profile(tier, model, "2,000")))
    assert outcome["ok"], outcome
    span = PROFILES["tiers"][tier]["budget"]
    assert outcome["validation"]["profile"] == {"tier": tier, "model": model, "budget": 2000, "budget_range": span}


@pytest.mark.parametrize(
    ("declared", "reason"),
    [
        (profile(None, "example-model-medium", "500"), "missing: Tier"),
        (profile("medium", None, "500"), "missing: Model"),
        (profile("medium", "example-model-medium", None), "missing: Budget (AI credits)"),
        ((), "missing: Tier, Model, Budget (AI credits)"),
        (profile("medium", "example-model-low", "500"), "Tier medium runs on example-model-medium"),
        (profile("extreme", "example-model-medium", "500"), "Unknown Tier 'extreme'"),
        (profile("medium", "example-model-medium", "0"), "positive whole number"),
        (profile("medium", "example-model-medium", "lots"), "positive whole number"),
    ],
)
def test_validate_approve_and_amend_refuse_a_missing_or_mismatched_profile(
    profiled: World, declared: tuple[tuple[str, str], ...], reason: str
) -> None:
    world = profiled
    issue = world.issue(contract_body(profile=declared))
    refused = world.assistant("validate", issue, None)
    assert refused["refusal"]["code"] == "invalid-contract" and reason in refused["refusal"]["reason"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("approve", issue, revision, "agent-host-session://h", "human", None)["refusal"]["code"] == (
        "invalid-contract"
    )
    valid = world.issue()
    amended = world.assistant(
        "amend", valid, contract_body(profile=declared), lifecycle.revision(world.gh.issues[valid].body), ASSISTANT_LINK
    )
    assert amended["refusal"]["code"] == "invalid-contract" and reason in amended["refusal"]["reason"]


def test_without_execution_profiles_no_profile_field_is_required_or_checked(world: World) -> None:
    assert world.gh.settings.tiers is None
    for declared in ((), profile("unknown", "any-model", "lots")):
        outcome = validated(world, contract_body(profile=declared))
        assert outcome["ok"] and "profile" not in outcome["validation"]
    lead = world.lead()
    status = lead.run("status")
    assert "budget" not in status
    world.session = replace(SESSION, credits_used=10_000.0)
    assert lead.run("proof", RESULTS)["ok"]
    estimate = {"completion_pct": 50, "remaining_credits": 10}
    assert lead.run("pause", "Budget", ASSISTANT_LINK, estimate)["refusal"]["code"] == "budget-unavailable"


# Session log ----------------------------------------------------------------------------------------------------


def usage_event(model: str, nano: int | None, *, agent: str | None = None, effort: str = "high") -> dict[str, Any]:
    record: dict[str, Any] = {
        "model": model,
        "inputTokens": 1000,
        "cacheReadTokens": 800,
        "outputTokens": 50,
        "reasoningEffort": effort,
        "apiCallId": f"call-{model}-{nano}",
    }
    if nano is not None:
        record |= {"copilotUsage": {"totalNanoAiu": nano}, "aiCreditsStatus": "complete"}
    event: dict[str, Any] = {"type": "session.usage_record", "data": {"usage": record}}
    return event | ({"agentId": agent} if agent else {})


def turn(kind: str, number: int, at: str, agent: str | None = None) -> dict[str, Any]:
    event = {"type": f"assistant.turn_{kind}", "data": {"turnId": str(number)}, "timestamp": at}
    return event | ({"agentId": agent} if agent else {})


def write_log(path: Path, *events: dict[str, Any]) -> Path:
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    return path


def complete_log(path: Path) -> Path:
    return write_log(
        path,
        {"type": "session.start", "data": {"selectedModel": "example-model-high"}},
        turn("start", 0, "2026-11-23T10:00:00Z"),
        usage_event("example-model-high", 15_500_000_000),
        {"type": "subagent.started", "data": {"model": "example-model-high"}, "agentId": "a1"},
        {"type": "session.model_change", "data": {"newModel": "example-model-low"}, "agentId": "a1"},
        turn("start", 0, "2026-11-23T10:00:30Z", agent="a1"),
        usage_event("example-model-high", 4_500_000_000, agent="a1", effort="low"),
        turn("end", 0, "2026-11-23T10:00:40Z", agent="a1"),
        turn("end", 0, "2026-11-23T10:01:00Z"),
        turn("start", 1, "2026-11-23T10:05:00Z"),
        usage_event("example-model-high", 10_000_000_000),
        turn("end", 1, "2026-11-23T10:06:30Z"),
    )


def test_a_complete_log_counts_the_lead_and_its_inheriting_sub_agents(tmp_path: Path) -> None:
    read = usage.read_session(complete_log(tmp_path / "events.jsonl"))
    assert read.coverage == "complete" and read.gaps == ()
    assert (read.model, read.effort) == ("example-model-high", "high")
    assert read.models_used == {"example-model-high": 30.0} and read.credits_used == 30.0
    assert read.model_calls == 3
    assert read.tokens == {"input": 3000, "cached_input": 2400, "output": 150}
    assert read.active_min == 2.5


def test_unreadable_sub_agent_usage_stays_null_with_partial_coverage(tmp_path: Path) -> None:
    log = write_log(
        tmp_path / "events.jsonl",
        {"type": "session.start", "data": {"selectedModel": "example-model-medium"}},
        usage_event("example-model-medium", 2_000_000_000),
        {"type": "subagent.started", "data": {}, "agentId": "silent"},
    )
    read = usage.read_session(log)
    assert read.coverage == "partial" and "silent" in read.gaps[0]
    assert (read.models_used, read.credits_used, read.model_calls, read.tokens) == (None, None, None, None)
    assert read.model == "example-model-medium"


def test_a_call_without_a_complete_credit_record_nulls_credits_only(tmp_path: Path) -> None:
    calls = (usage_event("example-model-medium", 2_000_000_000), usage_event("example-model-medium", None))
    log = write_log(tmp_path / "events.jsonl", *calls)
    read = usage.read_session(log)
    assert read.coverage == "partial"
    assert (read.models_used, read.credits_used) == (None, None)
    assert read.model_calls == 2 and read.tokens == {"input": 2000, "cached_input": 1600, "output": 100}


@pytest.mark.parametrize("content", [None, "{not json\n"])
def test_a_missing_or_unreadable_log_is_all_null_and_partial(tmp_path: Path, content: str | None) -> None:
    path = tmp_path / "events.jsonl"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    read = usage.read_session(path)
    assert read.coverage == "partial" and read.credits_used is None and read.model is None
    assert usage.read_session(None).coverage == "partial"


def test_the_log_is_located_from_the_host_session_environment(tmp_path: Path) -> None:
    env = {"COPILOT_AGENT_SESSION_ID": "abc", "COPILOT_HOME": str(tmp_path)}
    assert usage.session_log(env) == tmp_path / "session-state/abc/events.jsonl"
    assert usage.session_log({}) is None


# Budget ---------------------------------------------------------------------------------------------------------


def test_reaching_the_budget_makes_the_next_checkpoint_a_budget_pause(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    assert lead.run("status")["budget"] == {"spent": 120.5, "budget": 500, "coverage": "complete"}
    world.session = replace(SESSION, credits_used=499.99)
    assert lead.run("proof", RESULTS)["ok"]
    world.session = replace(SESSION, credits_used=500.0)
    for refused in (lead.run("proof", RESULTS), lead.run("queue")):
        assert refused["refusal"]["code"] == "budget-reached" and "500.0 of 500" in refused["refusal"]["reason"]
    estimate = {"completion_pct": 70, "remaining_credits": 180}
    paused = lead.run("pause", "Budget reached", ASSISTANT_LINK, estimate)
    assert paused["ok"] and paused["state"] == "Needs input"
    record = world.gh.records(lead.issue)[-1]
    assert record["budget"] == {"spent": 500.0, "budget": 500, "completion_pct": 70, "remaining_credits": 180}
    assert paused["report_action"]["send_message"]["message"]["budget"] == record["budget"]


@pytest.mark.parametrize(
    "estimate", [{"completion_pct": 101, "remaining_credits": 1}, {"completion_pct": 50, "remaining_credits": -1}, {}]
)
def test_a_budget_pause_needs_valid_estimates(profiled: World, estimate: dict[str, Any]) -> None:
    world = profiled
    lead = world.lead()
    assert lead.run("pause", "Budget", ASSISTANT_LINK, estimate)["refusal"]["code"] == "invalid-budget"


def test_unreadable_spend_never_blocks_or_fakes_a_budget_pause(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=None, gaps=("session log unreadable",))
    assert lead.run("proof", RESULTS)["ok"]
    estimate = {"completion_pct": 50, "remaining_credits": 10}
    assert lead.run("pause", "Budget", ASSISTANT_LINK, estimate)["refusal"]["code"] == "budget-unavailable"


def test_an_amended_budget_resumes_the_lead_past_its_old_budget(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=600.0)
    estimate = {"completion_pct": 80, "remaining_credits": 150}
    assert lead.run("pause", "Budget reached", ASSISTANT_LINK, estimate)["ok"]
    previous = lifecycle.revision(world.gh.issues[lead.issue].body)
    extended = contract_body(profile=(*PROFILE[:2], ("Budget (AI credits)", "800")))
    decision = ASSISTANT_LINK + "/extend-budget"
    assert world.assistant("amend", lead.issue, extended, previous, decision)["ok"]
    assert lead.run("resume", lifecycle.revision(extended), None)["ok"]
    assert lead.run("proof", RESULTS)["ok"]


# Usage record and Project mirror ------------------------------------------------------------------------


def completed(world: World) -> Lead:
    lead = world.lead(contract_body(outcome="evidence", profile=PROFILE))
    lead.prove()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
    return lead


def usage_records(world: World, issue: int) -> list[dict[str, Any]]:
    return [record for record in world.gh.records(issue) if record["kind"] == "usage"]


def test_completion_records_the_usage_checkpoint_and_mirrors_it_before_the_report(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    value = lead.close()
    assert value["ok"] and value["changed"]
    kinds = [r["kind"] for r in world.gh.records(lead.issue) if r["kind"] in {"usage", "report"}]
    assert kinds == ["usage", "report"]
    (record,) = usage_records(world, lead.issue)
    data = record["usage"]
    assert set(data) == {"event", *usage.USAGE_FIELDS}
    acceptance = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    assert data["event"] == acceptance.url and data["contract"] == acceptance.contract
    assert data["schema"] == 1 and data["issue"] == lead.issue
    assert (data["tier"], data["budget_credits"], data["model"], data["effort"]) == (
        "medium",
        500,
        "example-model-medium",
        "medium",
    )
    assert (data["credits_used"], data["model_calls"], data["active_min"]) == (120.5, 40, 35.25)
    assert data["models_used"] == {"example-model-medium": 120.5} and data["tokens"] == SESSION.tokens
    assert data["elapsed_min"] is not None and data["elapsed_min"] > 0
    assert (data["rework_cycles"], data["budget_pauses"], data["coverage"]) == (0, 0, "complete")
    assert world.gh.fields[lead.issue] == {
        "Tier": "medium",
        "Model": "example-model-medium",
        "Effort": "medium",
        "Budget": 500.0,
        "AI credits used": 120.5,
        "Agent-min": 35.25,
        "Elapsed min": data["elapsed_min"],
        "Resource coverage": "Complete",
    }
    again = lead.close()
    assert again["ok"] and not again["changed"] and len(usage_records(world, lead.issue)) == 1


def test_partial_usage_records_nulls_and_clears_the_unavailable_project_fields(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.fields[lead.issue] = {"AI credits used": 9.0}
    world.session = replace(SESSION, models_used=None, credits_used=None, gaps=("sub-agents without usage: a1",))
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["credits_used"], data["models_used"], data["coverage"]) == (None, None, "partial")
    assert "AI credits used" not in world.gh.fields[lead.issue]
    assert world.gh.fields[lead.issue]["Resource coverage"] == "Partial"


def test_an_interrupted_mirror_finishes_on_retry_without_a_second_record(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.unavailable_reads.add("project_fields")
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["refusal"]["code"] == "state-unavailable"
    world.gh.unavailable_reads.clear()
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["ok"]
    assert world.gh.fields[lead.issue]["Tier"] == "medium"
    assert len(usage_records(world, lead.issue)) == 1


def test_budget_pauses_and_rework_are_counted_in_the_usage_record(profiled: World) -> None:
    world = profiled
    lead = world.lead(contract_body(outcome="evidence", profile=PROFILE))
    world.session = replace(SESSION, credits_used=600.0)
    assert lead.run("pause", "Budget reached", ASSISTANT_LINK, {"completion_pct": 90, "remaining_credits": 50})["ok"]
    assert lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body), ANSWER)["ok"]
    world.session = SESSION
    lead.prove()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["budget_pauses"], data["rework_cycles"]) == (1, 0)


def test_a_contract_without_a_profile_still_records_usage_before_the_report(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.issues[lead.issue].body = contract_body(outcome="evidence")
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["tier"], data["budget_credits"]) == (None, None)


def test_a_tampered_usage_record_is_malformed(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]
    data["usage"]["coverage"] = "estimated"
    with pytest.raises(ValueError, match="malformed delivery record"):
        lifecycle.check_record(data, lead.issue)


# CLI -------------------------------------------------------------------------------------------------


def lead_cli(lead: Lead, monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], int]:
    spec = importlib.util.spec_from_file_location("lead_usage_cli", SCRIPTS / "lead.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    return module.main


def test_lead_cli_reads_the_named_session_log_and_records_a_budget_pause(
    profiled: World, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    world = profiled
    lead = world.lead()
    main = lead_cli(lead, monkeypatch)
    log = str(complete_log(tmp_path / "events.jsonl"))
    args = ["--issue", str(lead.issue), "--session-log", log, "pause", "--reason", "Budget", "--next-actor"]
    estimate = ["--budget", "--completion", "40", "--remaining-credits", "60"]
    assert main([*args, ASSISTANT_LINK, *estimate]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["state"] == "Needs input"
    assert world.gh.records(lead.issue)[-1]["budget"] == {
        "spent": 30.0,
        "budget": 500,
        "completion_pct": 40.0,
        "remaining_credits": 60.0,
    }


# Mode ----------------------------------------------------------------------------------------------------------

SPECIFIES = (("Spec relation", "specifies"), ("Spec references", "docs/product-specs/reports.md#reporting"))
SPEC_GATE = "AC-1 | required | human: @alice | docs/product-specs/reports.md#reporting | approved | comment link"


@pytest.mark.parametrize(("mode", "reason"), [(None, "needs a Mode"), ("hitl", "Unknown Mode 'hitl'")])
def test_validate_and_approve_refuse_a_missing_or_unknown_mode(world: World, mode: str | None, reason: str) -> None:
    issue = world.issue(contract_body(mode=mode))
    refused = world.assistant("validate", issue, None)
    assert refused["refusal"]["code"] == "invalid-contract" and reason in refused["refusal"]["reason"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    approved = world.assistant("approve", issue, revision, "agent-host-session://h", "human", None)
    assert approved["refusal"]["code"] == "invalid-contract"


@pytest.mark.parametrize(
    ("outcome", "typed", "gates"),
    [("evidence", None, None), ("pull-request", SPECIFIES, SPEC_GATE)],
)
def test_hitl_defines_work_research_or_specs(
    world: World, outcome: str, typed: tuple[tuple[str, str], ...] | None, gates: str | None
) -> None:
    body = contract_body(outcome=outcome, typed=typed, mode="HITL", **({"gates": gates} if gates else {}))
    outcome_ = validated(world, body)
    assert outcome_["ok"], outcome_
    assert outcome_["validation"]["mode"] == "HITL"


@pytest.mark.parametrize("relation", ["delivers", "changes", "fixes", "no-spec"])
def test_hitl_refuses_code_delivery(relation: str) -> None:
    from delivery.contract import ContractError, contract_mode, validate_contract
    from delivery_world import DEFAULT_BRANCH

    body = contract_body(typed=(("Spec relation", relation),), mode="HITL")
    with pytest.raises(ContractError, match="Mode HITL needs Outcome evidence or Spec relation specifies"):
        contract_mode(validate_contract(body, DEFAULT_BRANCH), relation)


def test_a_profiled_hitl_contract_needs_tier_high(profiled: World) -> None:
    medium = validated(profiled, contract_body(outcome="evidence", profile=PROFILE, mode="HITL"))
    assert medium["refusal"]["code"] == "invalid-contract"
    assert "Mode HITL needs Tier high" in medium["refusal"]["reason"]
    high = profile("high", "example-model-high", "500")
    assert validated(profiled, contract_body(outcome="evidence", profile=high, mode="HITL"))["ok"]

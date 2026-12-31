"""Execution profiles, active only when the repository configures `executionProfiles`: declared Tier, Model and
Budget, the model check, the budget pause, the `usage` record and its Project mirror. Without them none apply."""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from conftest import cli_module
from delivery import lifecycle, usage
from delivery.contract import canonical_profiles
from delivery.github import Comment
from delivery_world import (
    ANSWER,
    ASSISTANT_LINK,
    LEGACY_PROFILE,
    LEGACY_RESULTS,
    PROFILES,
    RESULTS,
    SESSION,
    Lead,
    World,
    contract_body,
    legacy_body,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]


def refusal(outcome: dict[str, Any]) -> str | None:
    return outcome["refusal"]["code"] if not outcome["ok"] else None


def validated(world: World, body: str) -> dict[str, Any]:
    return world.assistant("validate", world.issue(body), None)


@pytest.mark.parametrize("tier", ["routine", "standard", "critical"])
def test_each_tier_validates_with_its_model_and_reports_the_profile(profiled: World, tier: str) -> None:
    profiles = canonical_profiles(PROFILES)
    assert profiles is not None
    model = profiles["tiers"][tier]["model"]
    outcome = validated(profiled, contract_body(profile=f"{tier}, 2,000"))
    assert outcome["ok"], outcome
    span = profiles["tiers"][tier]["budget"]
    assert outcome["validation"]["profile"] == {"tier": tier, "model": model, "budget": 2000, "budget_range": span}


@pytest.mark.parametrize(
    ("declared", "reason"),
    [
        ("", "needs Tier and Budget"),
        ("standard", "must read `<tier>, <AI credits>`"),
        ("extreme, 500", "Unknown Tier 'extreme'"),
        ("xl, 400", "Unknown Tier 'xl'"),
        ("standard, 0", "positive whole number"),
        ("standard, lots", "positive whole number"),
    ],
)
@pytest.mark.spec("CONTRACT-TIER-1", "CONFIG-TIER-2")
def test_validate_approve_and_amend_refuse_a_missing_or_mismatched_profile(
    profiled: World, declared: str, reason: str
) -> None:
    world = profiled
    issue = world.issue(contract_body(profile=declared))
    refused = world.assistant("validate", issue, None)
    assert refused["refusal"]["code"] == "invalid-contract" and reason in refused["refusal"]["reason"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("approve", issue, revision, "session", "human", None)["refusal"]["code"] == (
        "invalid-contract"
    )
    valid = world.issue()
    amended = world.assistant(
        "amend", valid, contract_body(profile=declared), lifecycle.revision(world.gh.issues[valid].body), ASSISTANT_LINK
    )
    assert amended["refusal"]["code"] == "invalid-contract" and reason in amended["refusal"]["reason"]


@pytest.mark.spec("CONTRACT-TIER-4")
def test_a_budget_outside_its_tiers_range_is_approved_only_with_a_recorded_reason(profiled: World) -> None:
    world = profiled
    issue = world.issue(contract_body(profile="standard, 1000"))
    assert validated(world, world.gh.issues[issue].body)["ok"]
    revision = lifecycle.revision(world.gh.issues[issue].body)
    refused = world.assistant("approve", issue, revision, "session", "human", None)
    assert (
        refusal(refused) == "invalid-budget" and "outside Tier standard's range 150-800" in refused["refusal"]["reason"]
    )
    why = "Two migrations measured at 450 credits each"
    assert world.assistant("approve", issue, revision, "session", "human", None, why)["ok"]
    assert world.gh.records(issue)[-1]["approval"]["budget_reason"] == why
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["ok"]
    wider = contract_body(profile="standard, 2000")
    assert (
        refusal(world.assistant("amend", issue, wider, revision, "The human approved this change in chat."))
        == "invalid-budget"
    )
    assert world.assistant("amend", issue, wider, revision, "The human approved this change in chat.", why)["ok"]
    amendment = next(r for r in reversed(world.gh.records(issue)) if r["kind"] == "amendment")
    assert amendment["approval"]["budget_reason"] == why


@pytest.mark.spec("CONFIG-TIER-2")
@pytest.mark.spec("BUDGET-PROFILE-2", "BUDGET-PROFILE-3")
@pytest.mark.parametrize("effort", ["low", "medium", "high", None, {"unreadable": True}])
def test_dispatch_names_the_tiers_model_and_start_ignores_effort(
    profiled: World, tmp_path: Path, effort: object
) -> None:
    world = profiled
    issue = world.issue(contract_body(profile="critical, 500"))
    world.approve(issue)
    reserved = world.assistant("dispatch", issue)
    assert reserved["model"] == "example-model-high" and reserved["tier"] == "critical"
    assert reserved["message"] == "Tier critical → example-model-high" and "effort" not in reserved
    lead = world.dispatch(issue)
    world.session = usage.read_session(
        write_log(
            tmp_path / "session.jsonl",
            {"type": "session.start", "data": {"selectedModel": "example-model-high"}},
            {"type": "session.usage_record", "data": {"usage": {"reasoningEffort": effort}}},
        )
    )
    assert lead.run("start")["ok"]


@pytest.mark.spec("CONTRACT-TIER-1", "CONTRACT-TIER-2", "CONTRACT-TIER-3", "CONTRACT-TIER-8")
@pytest.mark.spec("BUDGET-SPEND-1")
def test_without_execution_profiles_every_contract_still_declares_tier_and_budget(world: World) -> None:
    """Tier and Budget is required on every contract, over the default tiers; hitl- Kinds are Tier critical. Without
    execution profiles there is no model, but the Budget is tracked and enforced all the same."""
    assert world.gh.settings.tiers is None
    for declared, reason in (
        ("", "needs Tier and Budget"),
        ("unknown, 500", "Unknown Tier 'unknown'; use one of routine, standard, critical"),
        ("standard, lots", "positive whole number"),
    ):
        refused = validated(world, contract_body(profile=declared))
        assert refused["refusal"]["code"] == "invalid-contract" and reason in refused["refusal"]["reason"]
    decide = validated(world, contract_body(kind="hitl-explore", profile="standard, 500"))
    assert "needs Tier critical, not standard" in decide["refusal"]["reason"]
    for old, canonical, budget, span in (
        ("low", "routine", 120, (25, 200)),
        ("medium", "standard", 600, (150, 800)),
        ("high", "critical", 1000, (250, 3500)),
    ):
        for tier in (old, canonical):
            body = contract_body(profile=f"{tier}, {budget}")
            outcome = validated(world, body)
            assert outcome["ok"] and outcome["validation"]["profile"] == {
                "tier": canonical,
                "model": None,
                "budget": budget,
                "budget_range": {"minimum": span[0], "maximum": span[1]},
            }
            assert world.gh.issues[outcome["issue"]].body == body
    lead = world.lead()
    budget = lead.run("status")["budget"]
    assert (budget["spent"], budget["budget"], budget["coverage"]) == (SESSION.credits_used, 500, "complete")
    world.session = replace(SESSION, credits_used=10_000.0)
    assert lead.run("proof", RESULTS)["refusal"]["code"] == "budget-reached"
    estimate = {"completion_pct": 50, "remaining_credits": 10}
    paused = lead.run("pause", "Budget", ASSISTANT_LINK, estimate)
    assert paused["ok"], paused


# Session log ----------------------------------------------------------------------------------------------------


def usage_event(model: str, nano: int | None, *, agent: str | None = None, effort: str = "critical") -> dict[str, Any]:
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
        usage_event("example-model-high", 4_500_000_000, agent="a1", effort="routine"),
        turn("end", 0, "2026-11-23T10:00:40Z", agent="a1"),
        turn("end", 0, "2026-11-23T10:01:00Z"),
        turn("start", 1, "2026-11-23T10:05:00Z"),
        usage_event("example-model-high", 10_000_000_000),
        turn("end", 1, "2026-11-23T10:06:30Z"),
    )


@pytest.mark.spec("BUDGET-USAGE-3")
def test_a_complete_log_counts_the_lead_and_its_inheriting_sub_agents(tmp_path: Path) -> None:
    read = usage.read_session(complete_log(tmp_path / "events.jsonl"))
    assert read.coverage == "complete" and read.gaps == ()
    assert read.model == "example-model-high" and not hasattr(read, "effort")
    assert read.models_used == {"example-model-high": 30.0} and read.credits_used == 30.0
    assert read.model_calls == 3
    assert read.tokens == {"input": 3000, "cached_input": 2400, "output": 150}
    assert read.active_min == 2.5


@pytest.mark.spec("BUDGET-USAGE-4")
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


@pytest.mark.spec("BUDGET-USAGE-4")
def test_a_call_without_a_complete_credit_record_nulls_credits_only(tmp_path: Path) -> None:
    calls = (usage_event("example-model-medium", 2_000_000_000), usage_event("example-model-medium", None))
    log = write_log(tmp_path / "events.jsonl", *calls)
    read = usage.read_session(log)
    assert read.coverage == "partial"
    assert (read.models_used, read.credits_used) == (None, None)
    assert read.model_calls == 2 and read.tokens == {"input": 2000, "cached_input": 1600, "output": 100}


@pytest.mark.parametrize("content", [None, "{not json\n"])
@pytest.mark.spec("BUDGET-SPEND-2")
def test_a_missing_or_unreadable_log_is_all_null_and_partial(tmp_path: Path, content: str | None) -> None:
    path = tmp_path / "events.jsonl"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    read = usage.read_session(path)
    assert read.coverage == "partial" and read.credits_used is None and read.model is None
    assert usage.read_session(None).coverage == "partial"


@pytest.mark.spec("BUDGET-SPEND-2")
def test_the_log_is_located_from_the_host_session_environment(tmp_path: Path) -> None:
    env = {"COPILOT_AGENT_SESSION_ID": "abc", "COPILOT_HOME": str(tmp_path)}
    assert usage.session_log(env) == tmp_path / "session-state/abc/events.jsonl"
    assert usage.session_log({}) is None


# Budget ---------------------------------------------------------------------------------------------------------


@pytest.mark.spec("BUDGET-SPEND-4", "BUDGET-SPEND-5", "BUDGET-PAUSE-1")
def test_reaching_the_budget_makes_the_next_checkpoint_a_budget_pause(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    assert lead.run("status")["budget"] == {
        "spent": 120.5,
        "session_spent": 120.5,
        "earlier_spent": 0,
        "budget": 500,
        "coverage": "complete",
    }
    world.session = replace(SESSION, credits_used=499.99)
    assert lead.run("proof", RESULTS)["ok"]
    world.session = replace(SESSION, credits_used=500.0)
    for refused in (lead.run("proof", RESULTS), lead.run("queue")):
        assert refused["refusal"]["code"] == "budget-reached" and "500.0 of 500" in refused["refusal"]["reason"]
    estimate = {"completion_pct": 70, "remaining_credits": 180}
    paused = lead.run("pause", "Budget reached", ASSISTANT_LINK, estimate)
    assert paused["ok"] and paused["state"] == "Input needed"
    record = world.gh.records(lead.issue)[-1]
    assert record["budget"] == {
        "spent": 500.0,
        "session_spent": 500.0,
        "budget": 500,
        "completion_pct": 70,
        "remaining_credits": 180,
    }
    observed = lifecycle.observe(world.gh, lead.issue)
    assert paused["report_action"]["send_message"]["message"] == {
        "issue": observed.issue.url,
        "lead_chat": observed.lead_chat,
    }


@pytest.mark.parametrize(
    "estimate", [{"completion_pct": 101, "remaining_credits": 1}, {"completion_pct": 50, "remaining_credits": -1}, {}]
)
def test_a_budget_pause_needs_valid_estimates(profiled: World, estimate: dict[str, Any]) -> None:
    world = profiled
    lead = world.lead()
    assert lead.run("pause", "Budget", ASSISTANT_LINK, estimate)["refusal"]["code"] == "invalid-budget"


@pytest.mark.spec("BUDGET-PAUSE-2")
def test_unreadable_spend_never_blocks_or_fakes_a_budget_pause(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=None, gaps=("session log unreadable",))
    assert lead.run("proof", RESULTS)["ok"]
    estimate = {"completion_pct": 50, "remaining_credits": 10}
    assert lead.run("pause", "Budget", ASSISTANT_LINK, estimate)["refusal"]["code"] == "budget-unavailable"


@pytest.mark.spec("BUDGET-PAUSE-4", "BUDGET-PAUSE-6", "REC-INPUT-3", "LIFE-PAUSE-8")
def test_an_amended_budget_resumes_the_lead_past_its_old_budget(profiled: World) -> None:
    """Budget beyond delegation: the human answers in the Lead's form, the Assistant amends from that recorded answer,
    and the same Lead resumes on the amended revision whose Budget exceeds the recorded spend."""
    world = profiled
    lead = world.lead()
    world.session = replace(SESSION, credits_used=600.0)
    estimate = {"completion_pct": 80, "remaining_credits": 150}
    assert lead.run("pause", "Budget reached", ASSISTANT_LINK, estimate)["ok"]
    previous = lifecycle.revision(world.gh.issues[lead.issue].body)
    assert lead.notify()["ok"]
    answered = lead.respond("The human raised the Budget to 800.", "required")
    assert answered["ok"] and answered["state"] == "Input needed"
    assert refusal(lead.run("resume", previous)) == "budget-reached"
    extended = contract_body(profile="standard, 800")
    assert (
        refusal(world.assistant("amend", lead.issue, extended, previous, "The human approved this change in chat."))
        == "approval-missing"
    )
    assert world.assistant("amend", lead.issue, extended, previous, answered["evidence"][0])["ok"]
    resumed = lead.run("resume", lifecycle.revision(extended))
    assert resumed["ok"] and resumed["state"] == "Working"
    answer = world.gh.records(lead.issue)[-1]["answer"]
    assert "quote" not in answer and answer["source"] == "session"
    assert answer["summary"] == "The human raised the Budget to 800."
    assert answer["response"] == answered["evidence"][0]
    assert lead.run("proof", RESULTS)["ok"]


@pytest.mark.spec("BUDGET-SPEND-5", "BUDGET-PAUSE-5", "BUDGET-PAUSE-6", "BUDGET-PAUSE-7", "REC-INPUT-4", "CLI-INPUT-3")
def test_a_delegated_budget_extension_is_recorded_while_running_until_the_new_limit(profiled: World) -> None:
    """An extension within an existing scoped delegation is an answer Working to Working: no pause, no human form,
    the same revision; it is the effective Budget, and the refusal re-arms when spend reaches it."""
    world = profiled
    lead = world.lead()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    world.session = replace(SESSION, credits_used=600.0)
    refused = lead.run("proof", RESULTS)
    assert refusal(refused) == "budget-reached" and "existing scoped budget delegation" in refused["refusal"]["reason"]
    request = {**ANSWER, "event": "Budget extension requested from the Assistant at 600 AI credits"}
    delegation = "Budget extensions up to 1000 AI credits under #40"
    human = {"limit": 900, "authority": "human", "delegation": None}
    with pytest.raises(lifecycle.RefusalError, match="delegated-assistant"):
        lifecycle.answer_body({**request, "budget": human})
    with pytest.raises(lifecycle.RefusalError):
        lifecycle.answer_body({**request, "budget": {"limit": 900, "authority": "delegated-assistant"}})
    routine = {"limit": 600, "authority": "delegated-assistant", "delegation": delegation}
    below = lead.run("answer", lifecycle.answer_body({**request, "budget": routine}))
    assert refusal(below) == "invalid-budget" and "600.0" in below["refusal"]["reason"]
    covered = {"limit": 900, "authority": "delegated-assistant", "delegation": delegation}
    extended = lead.run("answer", lifecycle.answer_body({**request, "budget": covered}))
    assert extended["ok"] and extended["state"] == "Working" and not extended["flags"]
    assert extended["report_action"] is None and "final_action" not in extended
    record = world.gh.records(lead.issue)[-1]
    assert (record["from"], record["to"], record["contract"]) == ("Working", "Working", revision)
    extension = record["answer"]["budget"]
    assert record["answer"]["event"] == request["event"] and extension == covered
    assert (record["answer"]["source"], record["answer"]["summary"]) == ("session", ANSWER["summary"])
    assert not [r for r in world.gh.records(lead.issue) if r["kind"] == "pause"]
    assert lead.run("status")["budget"]["budget"] == 900
    assert lead.run("proof", RESULTS)["ok"]
    world.session = replace(SESSION, credits_used=900.0)
    assert refusal(lead.run("proof", RESULTS)) == "budget-reached"
    assert lifecycle.observe(world.gh, lead.issue).issue.lane == "Working"


@pytest.mark.spec("BUDGET-PAUSE-4")
def test_a_budget_pause_answered_without_an_amended_budget_cannot_resume(profiled: World) -> None:
    world = profiled
    lead = world.lead()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    world.session = replace(SESSION, credits_used=600.0)
    assert lead.run("pause", "Budget reached", ASSISTANT_LINK, {"completion_pct": 80, "remaining_credits": 200})["ok"]
    assert lead.notify()["ok"] and lead.respond("The human decided to keep going.", "none")["ok"]
    assert refusal(lead.run("resume", revision)) == "budget-reached"
    covered = {"limit": 900, "authority": "delegated-assistant", "delegation": "Budget extensions under #40"}
    late = lead.run("answer", {**ANSWER, "event": "request", "budget": covered})
    assert refusal(late) == "invalid-budget"
    assert lifecycle.observe(world.gh, lead.issue).issue.lane == "Input needed"


@pytest.mark.spec("BUDGET-SPEND-3", "BUDGET-SPEND-4")
def test_spend_is_cumulative_across_lead_sessions_on_the_issue(profiled: World) -> None:
    """A re-dispatched Lead's new session log starts at zero, so earlier sessions' recorded spend counts too."""
    world = profiled
    first = world.lead()
    world.session = replace(SESSION, credits_used=300.0)
    assert first.run("pause", "Budget check", ASSISTANT_LINK, {"completion_pct": 40, "remaining_credits": 400})["ok"]
    assert world.assistant("shelve", first.issue, "The human decided to shelve this for now.")["ok"]
    world.approve(first.issue)
    second = world.dispatch(first.issue, "agents/issue-second", "agent-host-session://lead/second")
    started = second.run("start")
    assert started["ok"], json.dumps(started.get("refusal"))
    world.session = replace(SESSION, credits_used=150.0)
    budget = second.run("status")["budget"]
    assert (budget["spent"], budget["session_spent"], budget["earlier_spent"]) == (450.0, 150.0, 300.0)
    world.session = replace(SESSION, credits_used=200.0)
    reached = second.run("proof", RESULTS)
    assert refusal(reached) == "budget-reached" and "500.0 of 500" in reached["refusal"]["reason"]
    paused = second.run("pause", "Budget reached", ASSISTANT_LINK, {"completion_pct": 70, "remaining_credits": 100})
    assert paused["ok"]
    assert world.gh.records(first.issue)[-1]["budget"]["session_spent"] == 200.0


# Usage record and Project mirror ------------------------------------------------------------------------


# Usage does not depend on the contract form: these complete a medium-tier evidence contract approved in the legacy
# work form, which keeps completing without a PR.
EVIDENCE = legacy_body(outcome="evidence", profile=LEGACY_PROFILE)


def completed(world: World) -> Lead:
    lead = world.lead(EVIDENCE, legacy=True)
    lead.prove(LEGACY_RESULTS)
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
    return lead


def usage_records(world: World, issue: int) -> list[dict[str, Any]]:
    return [record for record in world.gh.records(issue) if record["kind"] == "usage"]


@pytest.mark.spec("BUDGET-USAGE-1", "BUDGET-USAGE-6", "PRIV-USAGE-1", "PRIV-USAGE-4", "PRIV-LOCAL-1")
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
    assert "effort" not in data
    assert (data["tier"], data["budget_credits"], data["credits_used"]) == ("standard", 500, 120.5)
    # Every measurement is public, and private local state holds none of it (PRIV-USAGE-1, PRIV-LOCAL-1).
    assert (data["model"], data["model_calls"], data["active_min"]) == ("example-model-medium", 40, 35.25)
    assert data["models_used"] == {"example-model-medium": 120.5} and data["tokens"] == SESSION.tokens
    assert data["elapsed_min"] is not None and data["elapsed_min"] > 0
    assert world.private is not None and world.private.usage(acceptance.url) is None
    assert (data["rework_cycles"], data["budget_pauses"], data["coverage"]) == (0, 0, "complete")
    # The Project mirrors every measurement whatever its visibility (PRIV-USAGE-4, BUDGET-USAGE-6).
    assert world.gh.fields[lead.issue] == {
        "Tier": "standard",
        "Budget": 500.0,
        "AI credits used": 120.5,
        "Models used": "example-model-medium: 120.5",
        "Model": "example-model-medium",
        "Model calls": 40.0,
        "Input tokens": float(SESSION.tokens["input"]),
        "Cached-input tokens": float(SESSION.tokens["cached_input"]),
        "Output tokens": float(SESSION.tokens["output"]),
        "Agent-min": 35.25,
        "Elapsed min": data["elapsed_min"],
        "Rework cycles": 0.0,
        "Budget pauses": 0.0,
        "Resource coverage": "Complete",
    }
    again = lead.close()
    assert again["ok"] and not again["changed"] and len(usage_records(world, lead.issue)) == 1


@pytest.mark.spec("BUDGET-USAGE-4", "PRIV-USAGE-3", "PRIV-USAGE-4")
def test_partial_usage_records_nulls_and_clears_the_unavailable_project_fields(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.fields[lead.issue] = {"AI credits used": 9.0, "Agent-min": 3.0}
    world.session = replace(
        SESSION, models_used=None, credits_used=None, active_min=None, gaps=("sub-agents without usage: a1",)
    )
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["credits_used"], data["models_used"], data["active_min"], data["coverage"]) == (
        None,
        None,
        None,
        "partial",
    )
    # A null measurement leaves its field empty, never 0; the others are written.
    assert "AI credits used" not in world.gh.fields[lead.issue] and "Agent-min" not in world.gh.fields[lead.issue]
    assert world.gh.fields[lead.issue]["Model"] == "example-model-medium"
    assert world.gh.fields[lead.issue]["Resource coverage"] == "Partial"


def test_an_interrupted_mirror_finishes_on_retry_without_a_second_record(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.unavailable_reads.add("project_fields")
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["refusal"]["code"] == "state-unavailable"
    world.gh.unavailable_reads.clear()
    assert lead.run("close", {"entries": []}, {"summary": "ok"})["ok"]
    assert world.gh.fields[lead.issue]["Tier"] == "standard"
    assert len(usage_records(world, lead.issue)) == 1


@pytest.mark.spec("BUDGET-USAGE-5")
@pytest.mark.spec("REC-FORMAT-5", "REC-FORMAT-6")
def test_budget_pauses_and_rework_are_counted_in_the_usage_record(profiled: World) -> None:
    """A budget pause and its extension written by an earlier release stay well-formed legacy records: the pause is
    resolved by that answer, the extension is the effective Budget, and usage counts the pause."""
    world = profiled
    lead = world.lead(EVIDENCE, legacy=True)
    world.session = replace(SESSION, credits_used=600.0)
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    common = {"issue": lead.issue, "actor": "lead", "owner": lead.identity, "contract": revision}
    spend = {"spent": 600.0, "session_spent": 600.0, "budget": 500, "completion_pct": 90, "remaining_credits": 50}
    pause = lifecycle.new_record(
        "pause",
        **common,
        source="Working",
        target="Input needed",
        operation=world.new_id(),
        reason="Budget reached",
        next_actor=ASSISTANT_LINK,
        budget=spend,
    )
    paused = world.gh.comment(lead.issue, lifecycle.format_record(pause)).url
    extension = {"limit": 700, "authority": "human", "delegation": None}
    answer = lifecycle.new_record(
        "answer",
        **common,
        source="Input needed",
        target="Working",
        operation=world.new_id(),
        evidence=[paused],
        answer={"revision": revision, "source": ASSISTANT_LINK, "quote": "Raise it to 700.", "budget": extension},
        affected=[],
    )
    world.gh.comment(lead.issue, lifecycle.format_record(answer))
    status = lead.run("status")
    assert status["consistent"] and status["facts"]["pause"] is None and status["budget"]["budget"] == 700
    lead.prove(LEGACY_RESULTS)
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["budget_pauses"], data["rework_cycles"], data["budget_credits"]) == (1, 0, 700)


def test_a_contract_without_a_profile_still_records_usage_before_the_report(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    world.gh.issues[lead.issue].body = legacy_body(outcome="evidence")
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]["usage"]
    assert (data["tier"], data["budget_credits"]) == (None, None)


@pytest.mark.spec("REC-FORMAT-7")
def test_a_tampered_usage_record_is_malformed(profiled: World) -> None:
    world = profiled
    lead = completed(world)
    assert lead.close()["ok"]
    data = usage_records(world, lead.issue)[0]
    data["usage"]["coverage"] = "estimated"
    with pytest.raises(ValueError, match="malformed delivery record"):
        lifecycle.check_record(data, lead.issue)
    copy = Comment(10**9, "u", lifecycle.format_record(data), "mallory", "")
    assert lifecycle.parse_record(copy, lead.issue, world.gh.settings.trusted_authors) is None


# CLI -------------------------------------------------------------------------------------------------


def lead_cli(lead: Lead, monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], int]:
    spec = importlib.util.spec_from_file_location("lead_usage_cli", cli_module("lead"))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.lifecycle, "cli_context", lambda *_args: lead.ctx)
    return module.main


@pytest.mark.spec("BUDGET-PAUSE-1")
def test_lead_cli_reads_the_named_session_log_and_records_a_budget_pause(
    profiled: World, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    world = profiled
    lead = world.lead()
    main = lead_cli(lead, monkeypatch)
    log = str(complete_log(tmp_path / "events.jsonl"))
    args = ["--issue", str(lead.issue), "--session-log", log, "pause", "--reason", "Budget", "--next-actor"]
    estimate = ["--budget", "--completion", "40", "--remaining-credits", "60"]
    case = ["--case", "budget-beyond-delegation"]
    assert main([*args, ASSISTANT_LINK, *estimate, *case]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["state"] == "Input needed"
    assert world.gh.records(lead.issue)[-1]["budget"] == {
        "spent": 30.0,
        "session_spent": 30.0,
        "budget": 500,
        "completion_pct": 40.0,
        "remaining_credits": 60.0,
    }


@pytest.mark.spec("BUDGET-EXPORT-1", "BUDGET-EXPORT-2", "CLI-TOOL-5")
def test_usage_exports_every_recorded_usage_record_as_csv(profiled: World) -> None:
    from delivery import usage_cli

    world = profiled
    lead = completed(world)
    assert lead.close()["ok"]
    (record,) = usage_records(world, lead.issue)

    # Every issue's comments are read in one repository-wide call, whatever the issue's state (open, closed or
    # reopened); an untrusted copy of the record is ignored.
    usage_comment = next(c for c in world.gh.comments(lead.issue) if '"kind":"usage"' in c.body)
    forged = replace(usage_comment, id=10**9, author="mallory")
    reads: list[str | None] = []

    class Source:
        def repository_comments(self, since: str | None) -> list[tuple[int, Any]]:
            reads.append(since)
            return [(lead.issue, comment) for comment in world.gh.comments(lead.issue)] + [(lead.issue, forged)]

    trusted = world.gh.settings.trusted_authors
    exported = usage_cli.usage_records(Source(), trusted)
    assert exported == [{**record["usage"], "budget_extensions": []}]
    assert usage_cli.usage_records(Source(), trusted, since="2099-01-01") == []
    assert reads == [None, None]
    header, row = usage.csv_rows(exported).splitlines()
    assert header.split(",") == list(usage.EXPORT_FIELDS) and row.startswith(f"1,{lead.issue},")


@pytest.mark.spec("CONFIG-TIER-4")
@pytest.mark.parametrize("name", ["xhigh", "max", "minor", "major", "patch", "HIGH"])
def test_configured_tier_names_cannot_resemble_effort_or_versions(name: str) -> None:
    from delivery.contract import tiers

    with pytest.raises(ValueError, match="complexity and criticality"):
        tiers({"tiers": {name: {"model": "chosen-model"}}})


@pytest.mark.spec("CONFIG-TIER-5", "CONFIG-TIER-6", "CONTRACT-TIER-8")
@pytest.mark.parametrize(("old", "new"), [("low", "routine"), ("medium", "standard"), ("high", "critical")])
def test_existing_configuration_and_contract_aliases_preserve_choices_and_revision(
    tmp_path: Path, world: World, old: str, new: str
) -> None:
    from delivery.common import load_config
    from delivery.contract import execution_profile, parse_contract, tiers

    config = {
        "schemaVersion": 1,
        "executionProfiles": {
            "tiers": {
                old: {
                    "model": "chosen-model",
                    "budget": {"minimum": 1, "maximum": 900},
                    "use": "chosen use",
                    "effort": {"not": "an execution setting"},
                }
            }
        },
    }
    path = tmp_path / ".splice/config.json"
    path.parent.mkdir()
    text = json.dumps(config)
    path.write_text(text)
    loaded = load_config(tmp_path)["executionProfiles"]
    assert loaded == {
        "tiers": {new: {"model": "chosen-model", "budget": {"minimum": 1, "maximum": 900}, "use": "chosen use"}}
    }
    assert path.read_text() == text
    body = contract_body(profile=f"{old}, 600")
    parsed = parse_contract(body)
    known = tiers(loaded)
    assert known is not None
    assert execution_profile(parsed, known).tier == new
    assert parsed.revision == lifecycle.revision(body) and parsed.fields["tier_budget"] == f"{old}, 600"


@pytest.mark.spec("CONTRACT-TIER-8", "CONFIG-TIER-2")
def test_aliases_cannot_bypass_the_configured_tier_set() -> None:
    from delivery.contract import ContractError, execution_profile, parse_contract, tiers

    known = tiers({"tiers": {"routine": {"model": "A"}, "critical": {"model": "B"}}})
    assert known is not None
    with pytest.raises(ContractError, match="Unknown Tier 'standard'"):
        execution_profile(parse_contract(contract_body(profile="medium, 600")), known)


@pytest.mark.spec("REC-TIER-1", "REC-TIER-2", "BUDGET-EXPORT-1")
@pytest.mark.parametrize(("old", "new"), [("low", "routine"), ("medium", "standard"), ("high", "critical")])
def test_historical_usage_aliases_and_effort_are_read_without_rewriting_comments(
    profiled: World, old: str, new: str
) -> None:
    import csv
    import io

    from delivery import usage_cli

    lead = completed(profiled)
    assert lead.close()["ok"]
    original = usage_records(profiled, lead.issue)[0]
    original["usage"].update(tier=old, effort={"arbitrary": "ignored"})
    body = lifecycle.format_record(original)
    comment = Comment(10**9, "historical", body, "example-owner", "2026-12-08T00:00:00Z")
    trusted = frozenset({"example-owner"})
    parsed = lifecycle.parse_record(comment, lead.issue, trusted)
    assert parsed is not None
    assert parsed.data["usage"] == {
        key: new if key == "tier" else value for key, value in original["usage"].items() if key != "effort"
    }
    assert comment.body == body and original["usage"]["tier"] == old

    class Source:
        def repository_comments(self, _since: str | None) -> list[tuple[int, Comment]]:
            return [(lead.issue, comment)]

    exported = usage_cli.usage_records(Source(), trusted)
    (row,) = csv.DictReader(io.StringIO(usage.csv_rows(exported)))
    assert row["tier"] == new and "effort" not in row
    assert float(row["credits_used"]) == original["usage"]["credits_used"]


@pytest.mark.spec("REC-TIER-3", "BUDGET-USAGE-11", "BUDGET-USAGE-12")
def test_closing_legacy_contract_omits_log_effort_and_leaves_existing_project_effort_untouched(
    profiled: World, tmp_path: Path
) -> None:
    lead = completed(profiled)
    body = profiled.gh.issues[lead.issue].body
    profiled.session = usage.read_session(complete_log(tmp_path / "events.jsonl"))
    profiled.gh.fields[lead.issue] = {"Effort": "historical value"}
    assert lead.close()["ok"]
    record = usage_records(profiled, lead.issue)[0]["usage"]
    assert record["tier"] == "standard" and record["model"] == "example-model-high"
    assert "effort" not in record
    assert record["contract"] == lifecycle.revision(body) and record["budget_credits"] == 500
    assert profiled.gh.fields[lead.issue]["Effort"] == "historical value"

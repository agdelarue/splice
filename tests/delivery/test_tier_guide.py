"""Project skill, private host choices, Assistant filing and the delivered configuration diff."""

import json
from copy import deepcopy
from typing import Any

import pytest

from conftest import KIT
from delivery import lifecycle
from delivery import tier_guide as guide
from delivery.contract import DEFAULT_TIERS, tiers
from delivery_world import BOUNDARIES, PROFILES, RESULTS, World, contract_body

pytest_plugins = ["delivery_fixtures"]


@pytest.mark.spec("GUIDE-7")
def test_missing_tool_list_uses_current_provider_root() -> None:
    calls = []

    def root() -> guide.RootCatalog:
        calls.append("root")
        return guide.RootCatalog(
            host="current",
            current=True,
            agents=[
                {"provider": "copilot", "models": [{"id": "new", "provider": "copilot", "policyState": "enabled"}]},
                {"provider": "other", "models": [{"id": "foreign", "provider": "other"}]},
            ],
        )

    def discover() -> set[str] | None:
        return guide.host_models(lambda: None, root, host="current", provider="copilot")

    assert discover() == {"new"}
    assert calls == ["root"]
    assert "choose" in guide.suggestions(discover)["standard"]
    assert guide.host_models(lambda: {"native"}, root, host="current", provider="copilot") == {"native"}
    assert calls == ["root", "root"]
    assert guide.host_models(lambda: set(), root, host="current", provider="copilot") == set()
    assert calls == ["root", "root"]


@pytest.mark.spec("GUIDE-7")
@pytest.mark.parametrize(
    ("host", "current", "agents", "expected"),
    [
        ("wrong", True, [{"provider": "copilot", "models": [{"id": "new", "provider": "copilot"}]}], None),
        ("current", False, [{"provider": "copilot", "models": [{"id": "new", "provider": "copilot"}]}], None),
        ("current", True, [{"provider": "other", "models": [{"id": "new", "provider": "other"}]}], None),
        ("current", True, [{"provider": "copilot", "models": []}], set()),
        (
            "current",
            True,
            [{"provider": "copilot", "models": [{"id": "new", "provider": "copilot", "policyState": "disabled"}]}],
            set(),
        ),
        (
            "current",
            True,
            [{"provider": "copilot", "models": [{"id": "new", "provider": "other"}]}],
            set(),
        ),
    ],
)
def test_root_cannot_supply_false_match(
    host: str, current: bool, agents: list[dict[str, Any]], expected: set[str] | None
) -> None:
    snapshot = guide.RootCatalog(host=host, current=current, agents=agents)
    assert guide.host_models(lambda: None, lambda: snapshot, host="current", provider="copilot") == expected
    assert guide.host_models(lambda: None, lambda: None, host="current", provider="copilot") is None


@pytest.mark.spec("GUIDE-7", "GUIDE-3", "GUIDE-5")
def test_root_exact_selection_rechecked(config: dict[str, Any]) -> None:
    models = [{"id": "new", "provider": "copilot", "policyState": "enabled"}]

    def discover() -> set[str] | None:
        return guide.host_models(
            lambda: None,
            lambda: guide.RootCatalog("current", [{"provider": "copilot", "models": models}], True),
            host="current",
            provider="copilot",
        )

    def refresh() -> guide.Preview:
        return guide.preview(config, {"standard": {"model": "new"}}, discover)

    shown = refresh()
    with pytest.raises(ValueError, match="not verified"):
        guide.preview(config, {"standard": {"model": "nonexistent"}}, discover)
    models[0]["policyState"] = "disabled"
    with pytest.raises(ValueError, match="not verified"):
        guide.confirm(shown, refresh, accepted=True, role="assistant")
    with pytest.raises(ValueError, match="not verified"):
        guide.preview(config, {"standard": {"model": "new"}}, discover, verify=lambda _: True)
    models.clear()
    with pytest.raises(ValueError, match="not verified"):
        guide.confirm(shown, refresh, accepted=True, role="assistant")


@pytest.mark.spec("GUIDE-7")
@pytest.mark.parametrize(
    "models",
    [
        None,
        ["new"],
        [{"id": " new", "provider": "copilot"}],
        [{"id": "new", "provider": "copilot", "policyState": "unknown"}],
        [{"id": "new", "provider": "copilot"}, {"id": "new", "provider": "copilot"}],
    ],
)
def test_malformed_root_is_not_partial_success(models: Any) -> None:
    with pytest.raises(ValueError, match="Current host model discovery"):
        guide.host_models(
            lambda: None,
            lambda: guide.RootCatalog("current", [{"provider": "copilot", "models": models}], True),
            host="current",
            provider="copilot",
        )


@pytest.fixture
def config() -> dict[str, Any]:
    return {"spliceVersion": "1.2.3", "spliceCommit": "a" * 40, "executionProfiles": deepcopy(PROFILES), "other": 1}


@pytest.mark.spec("SHARED-1")
def test_project_skill_without_plugin_and_host_without_menu(config: dict[str, Any]) -> None:
    skills = KIT / ".github/skills"
    skill = (skills / "splice-config/SKILL.md").read_text()
    assert "name: splice-config\n" in skill and "user-invocable: true" in skill
    assert "installed `.splice/config.json`" in skill and "../splice-cli/references/tier-guide.md" in skill
    fallback = (skills / "splice-factory-assistant/references/dispatch.md").read_text()
    assert (
        "lacks slash discovery" in fallback and "use `/splice-config` on a host supporting project skills" in fallback
    )
    config["executionProfiles"] = None
    shown = guide.preview(config, {}, lambda: None)
    assert not shown.changes and config["executionProfiles"] is None
    for name, bounds in DEFAULT_TIERS.items():
        assert shown.current[name] == {"model": None, "budget": dict(zip(("minimum", "maximum"), bounds, strict=True))}


@pytest.mark.spec("GUIDE-1", "GUIDE-2")
def test_collaborators_and_documented_preferences() -> None:
    reference = (KIT / ".github/skills/splice-cli/references/tier-guide.md").read_text()
    first = {choices[0] for _, choices in guide.PREFERENCES.values()}
    second = {choices[1] for _, choices in guide.PREFERENCES.values()}
    full = guide.suggestions(lambda: first | second)
    restricted = guide.suggestions(lambda: second)
    for tier, (purpose, (a, b)) in guide.PREFERENCES.items():
        assert f"`{a}` | `{b}`" in reference
        assert a in full[tier] and b in restricted[tier] and purpose in restricted[tier]
    for inventory in (["new-max", "model-999"], ["model-999", "new-max"]):
        assert all("choose" in text for text in guide.suggestions(lambda ids=inventory: set(ids)).values())


@pytest.mark.spec("GUIDE-1", "GUIDE-3")
@pytest.mark.parametrize(("inventory", "message"), [(None, "Discovery unavailable"), (set(), "No available models")])
def test_manual_verification(config: dict[str, Any], inventory: set[str] | None, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        guide.suggestions(lambda: inventory)
    edits = {"routine": {"model": "new"}}
    with pytest.raises(ValueError, match="refresh"):
        guide.preview(config, edits, lambda: inventory)
    if inventory is None:
        shown = guide.preview(config, edits, lambda: inventory, verify=lambda name: name == "new")
        assert shown.proposed["routine"]["model"] == "new"
    else:
        with pytest.raises(ValueError, match="not verified"):
            guide.preview(config, edits, lambda: inventory, verify=lambda name: name == "new")


@pytest.mark.spec("GUIDE-3", "CONFIG-TIER-7")
def test_explicit_activation(config: dict[str, Any]) -> None:
    config["executionProfiles"] = None
    selection = {name: {"model": "new", "budget": {"minimum": 1, "maximum": 10}} for name in DEFAULT_TIERS}
    selection["routine"]["budget"] = {"minimum": 25, "maximum": 200}
    with pytest.raises(ValueError, match="all three"):
        guide.preview(config, {"routine": selection["routine"]}, lambda: {"new"})
    shown = guide.preview(config, selection, lambda: {"new"})
    assert shown.proposed == selection
    assert all(set(row) == {"model", "budget"} for row in shown.changes.values())
    assert guide.apply_selection(config, selection) == {**config, "executionProfiles": {"tiers": selection}}


@pytest.mark.spec("GUIDE-4")
@pytest.mark.parametrize(("low", "high"), [(0, 10), (1.5, 10), (10, 9), (True, 10)])
def test_invalid_range(config: dict[str, Any], low: float, high: int) -> None:
    with pytest.raises(ValueError, match="standard.*minimum.*maximum"):
        guide.preview(config, {"standard": {"budget": {"minimum": low, "maximum": high}}}, lambda: set())


@pytest.mark.spec("GUIDE-4", "GUIDE-5", "GUIDE-6")
def test_masked_change_and_current_consent(config: dict[str, Any]) -> None:
    access = {"shared-new", "personal-only", "inventory-only"}

    def refresh() -> guide.Preview:
        return guide.preview(
            config,
            {"standard": {"model": "shared-new"}},
            lambda: access,
            models={"standard": "personal-only"},
            budgets={"routine": {"minimum": 2, "maximum": 3}},
        )

    shown = refresh()
    assert "AI credits" in shown.destination and guide.PATH in shown.destination
    assert shown.effective["standard"]["model"] == {"value": "personal-only", "source": "personal"}
    assert shown.effective["standard"]["budget"]["source"] == "shared"
    assert shown.effective["routine"]["budget"]["source"] == "personal"
    assert shown.changes == {"standard": {"model": ["example-model-medium", "shared-new"]}}
    line = guide.confirm(shown, refresh, accepted=True, role="assistant")
    assert line and "personal-only" not in line and "inventory-only" not in line and "budget" not in line
    assert guide.confirm(shown, refresh, accepted=False, role="assistant") is None
    same = guide.preview(config, {"standard": {"model": "example-model-medium"}}, lambda: {"example-model-medium"})
    assert guide.confirm(same, refresh, accepted=True, role="assistant") is None
    access.remove("shared-new")
    with pytest.raises(ValueError, match="not verified"):
        guide.confirm(shown, refresh, accepted=True, role="assistant")
    access.add("shared-new")
    config["spliceCommit"] = "b" * 40
    with pytest.raises(ValueError, match="renew confirmation"):
        guide.confirm(shown, refresh, accepted=True, role="assistant")
    config["spliceCommit"] = shown.pin[1]
    config["executionProfiles"]["tiers"]["high"]["model"] = "other"
    with pytest.raises(ValueError, match="renew confirmation"):
        guide.confirm(shown, refresh, accepted=True, role="assistant")


def body_for(config: dict[str, Any], edits: dict[str, Any], role: str = "assistant") -> str:
    def refresh() -> guide.Preview:
        return guide.preview(config, edits, lambda: {"new"})

    line = guide.confirm(refresh(), refresh, accepted=True, role=role)
    assert line
    return contract_body(
        goal="Change only shared tier defaults in .splice/config.json.",
        boundaries=BOUNDARIES.replace("Synthetic fixtures only.", "Only these tier changes:\n" + line),
    )


@pytest.mark.spec("SHARED-2", "SHARED-3", "GUIDE-6")
def test_assistant_draft_and_outstanding_work(world: World, config: dict[str, Any]) -> None:
    world.gh.advance_main(**{guide.PATH: json.dumps(config)})
    before = world.assistant_repo.head

    def submit(high: int, role: str = "assistant") -> dict[str, Any]:
        body = body_for(config, {"standard": {"budget": {"minimum": 150, "maximum": high}}}, role)
        ctx = world.context(world.assistant_repo, 0, role)
        return lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Change Standard range", body))

    with pytest.raises(ValueError, match="Factory Assistant"):
        submit(900, "lead")
    assert not world.gh.log
    result = submit(900)
    assert result["ok"], result
    issue = world.gh.issue(result["issue"])
    assert issue.lane == "Draft" and issue.url in result["review_card"]
    assert guide.MARKER in result["review_card"] and "900" in result["review_card"]
    request = guide.proposal(issue.body)
    assert request and request["changes"] == {
        "standard": {"budget": [{"minimum": 150, "maximum": 800}, {"minimum": 150, "maximum": 900}]}
    }
    assert "example-model" not in issue.body
    for value, reason in [(900, "Equivalent"), (901, "Conflicting")]:
        refusal = submit(value)["refusal"]["reason"]
        assert reason in refusal and f"#{issue.number}" in refusal
    world.gh.advance_main(**{guide.PATH: json.dumps({**config, "spliceVersion": "1.2.4"})})
    assert "pin changed" in submit(902)["refusal"]["reason"]
    assert world.assistant_repo.head == before
    assert [action for action, _ in world.gh.log] == ["create_issue", "add_to_project", "lane"]


@pytest.mark.spec("CONFIG-TIER-7")
def test_legacy_maximum_only(config: dict[str, Any]) -> None:
    config["executionProfiles"]["tiers"]["high"]["use"] = "custom"
    expected = deepcopy(config)
    expected["executionProfiles"]["tiers"]["high"]["budget"]["maximum"] = 4000
    assert guide.apply_selection(config, {"critical": {"budget": {"minimum": 250, "maximum": 4000}}}) == expected
    for edits in ({"high": {"model": "new"}}, {"critical": {"effort": "low"}}, {"critical": {"use": "new"}}):
        with pytest.raises(ValueError, match="supported tier"):
            guide.apply_selection(config, edits)


@pytest.mark.spec("SHARED-4", "CONFIG-TIER-2")
def test_configuration_only_proof_and_stale_base(world: World, config: dict[str, Any]) -> None:
    world.gh.advance_main(**{guide.PATH: json.dumps(config)})
    lead = world.lead(body_for(config, {"standard": {"model": "new"}}))
    wanted = deepcopy(config)
    wanted["executionProfiles"]["tiers"]["medium"]["model"] = "new"
    known = tiers(wanted["executionProfiles"])
    assert known and known["standard"].model == "new"
    lead.commit(**{guide.PATH: json.dumps({**wanted, "other": 2})})
    assert lead.run("proof", RESULTS)["refusal"]["code"] == "proof-stale"
    lead.commit(**{guide.PATH: json.dumps(wanted)})
    lead.prove()
    config["executionProfiles"]["tiers"]["medium"]["model"] = "changed"
    world.gh.advance_main(**{guide.PATH: json.dumps(config)})
    assert "renew review" in lead.run("queue")["refusal"]["reason"]
    assert not world.gh.pulls


@pytest.mark.spec("SHARED-4", "CONFIG-TIER-7")
def test_approved_range_through_queue(world: World, config: dict[str, Any]) -> None:
    world.gh.advance_main(**{guide.PATH: json.dumps(config), "history": "unchanged"})
    edits = {"critical": {"budget": {"minimum": 250, "maximum": 4000}}}
    lead = world.lead(body_for(config, edits))
    wanted = deepcopy(config)
    wanted["executionProfiles"]["tiers"]["high"]["budget"]["maximum"] = 4000
    lead.commit(**{guide.PATH: json.dumps(wanted), "history": "changed"})
    assert lead.run("proof", RESULTS)["refusal"]["code"] == "proof-stale"
    assert lead.deliver(history="unchanged")["ok"]
    assert lead.cli("watch")["state"] == "Done"
    files = world.objects.files(world.gh.main_sha())
    assert json.loads(files[guide.PATH]) == wanted and files["history"] == "unchanged"

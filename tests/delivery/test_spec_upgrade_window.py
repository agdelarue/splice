"""SPLICE upgrades run alone (K2): an upgrade contract dispatches only when the factory is idle, and alone."""

from __future__ import annotations

import pytest

from delivery_world import World

pytest_plugins = ["delivery_fixtures"]

UPGRADE = "splice-upgrade"


@pytest.mark.spec("LIFE-UPGRADE-1")
def test_an_upgrade_dispatches_only_when_no_other_issue_is_running_needs_input_or_merging(world: World) -> None:
    busy = world.lead()
    upgrade = world.issue(labels={UPGRADE})
    world.approve(upgrade)
    refused = world.assistant("dispatch", upgrade)
    assert not refused["ok"] and refused["refusal"]["code"] == "upgrade-not-idle"
    assert str([busy.issue]) in refused["refusal"]["reason"]
    assert "dispatch" not in [record["kind"] for record in world.gh.records(upgrade)]
    world.gh.issues[busy.issue].lane = "Completed"
    assert world.assistant("dispatch", upgrade)["ok"]


@pytest.mark.spec("LIFE-UPGRADE-2")
def test_no_other_issue_dispatches_while_an_upgrade_is_active(world: World) -> None:
    upgrade = world.lead(labels={UPGRADE})
    other = world.issue()
    world.approve(other)
    refused = world.assistant("dispatch", other)
    assert not refused["ok"] and refused["refusal"]["code"] == "upgrade-active"
    assert f"SPLICE upgrade #{upgrade.issue} is in progress" in refused["refusal"]["reason"]
    world.gh.issues[upgrade.issue].lane = "Completed"
    assert world.assistant("dispatch", other)["ok"]

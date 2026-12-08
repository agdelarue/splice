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


@pytest.mark.spec("LIFE-UPGRADE-1", "LIFE-UPGRADE-2")
def test_a_reserved_but_unstarted_issue_counts_as_busy_in_both_directions(world: World) -> None:
    other = world.issue()
    world.approve(other)
    assert world.assistant("dispatch", other)["ok"]  # reserved, its Lead not started: still Ready
    upgrade = world.issue(labels={UPGRADE})
    world.approve(upgrade)
    refused = world.assistant("dispatch", upgrade)
    assert refused["refusal"]["code"] == "upgrade-not-idle" and str([other]) in refused["refusal"]["reason"]
    world.gh.issues[other].labels.discard(world.gh.settings.taken_label)  # the reservation is shelved
    assert world.assistant("dispatch", upgrade)["ok"]  # the upgrade is now reserved, not started
    late = world.issue()
    world.approve(late)
    blocked = world.assistant("dispatch", late)
    assert blocked["refusal"]["code"] == "upgrade-active" and f"#{upgrade}" in blocked["refusal"]["reason"]


@pytest.mark.spec("LIFE-UPGRADE-3")
def test_start_rechecks_the_upgrade_window(world: World) -> None:
    upgrade = world.issue(labels={UPGRADE})
    world.approve(upgrade)
    lead = world.dispatch(upgrade)
    other = world.issue()
    world.approve(other)
    world.gh.issues[other].lane = "Running"  # work that began meanwhile, outside the dispatch checks
    refused = lead.run("start")
    assert refused["refusal"]["code"] == "upgrade-not-idle" and str([other]) in refused["refusal"]["reason"]
    assert "acknowledgement" not in [record["kind"] for record in world.gh.records(upgrade)]
    world.gh.issues[other].lane = "Completed"
    assert lead.run("start")["ok"]

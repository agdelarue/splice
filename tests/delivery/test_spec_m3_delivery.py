"""Requirements the event-sequence suites leave implicit: proof needs the repository test plan's local results for the
exact head and base, failure fixes jump the line without a freeze, and unauthorized runs hold promotion until GitHub
shows them terminal."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from delivery import lifecycle
from delivery_fakes import OWNER_LOGIN, sample_config, sample_settings
from delivery_world import RESULTS, make_world

if TYPE_CHECKING:
    from pathlib import Path

    from delivery_world import Lead, World

pytest_plugins = ["delivery_fixtures"]


def queued(world: World, count: int = 2) -> list[Lead]:
    leads = []
    for index in range(count):
        lead = world.lead()
        assert lead.deliver(**{f"src__f{lead.issue}_py": f"{index}\n"})["ok"]
        leads.append(lead)
    return leads


@pytest.mark.spec("PLAN-LOCAL-1", "PLAN-LOCAL-2")
def test_proof_needs_the_test_plans_local_results_for_the_exact_head_and_base(tmp_path: Path) -> None:
    config = sample_config()
    unit = {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make unit"}
    config["ci"] = {**config["ci"], "suites": {"checks": unit}}
    world = make_world(tmp_path, sample_settings(config))
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    missing = lead.run("proof", RESULTS)
    assert missing["refusal"]["code"] == "invalid-plan" and "make unit" in missing["refusal"]["reason"]
    base, tip, _ = lifecycle.own_diff(lead.ctx)
    result = {"command": "make unit", "head": tip, "base": base, "passed": 3, "failed": 0, "duration_seconds": 1}
    assert lead.run("proof", {**RESULTS, "commands": [result]})["ok"]
    lead.commit(src__b_py="b\n")
    stale = lead.run("proof", {**RESULTS, "commands": [result]})
    assert stale["refusal"]["code"] == "invalid-plan" and "make unit" in stale["refusal"]["reason"]


@pytest.mark.spec("CI-LANE-3", "QUEUE-ORDER-1")
def test_a_failure_fix_is_promoted_before_older_work_without_a_freeze(world: World) -> None:
    ordinary, fix = queued(world)
    world.gh.failures.add(fix.issue)
    outcome = world.step()
    assert outcome["state"] == "ci" and world.gh.authorized_ci() == {fix.pr}
    assert world.gh.pulls[ordinary.pr].draft
    world.gh.finish(fix.pr)
    world.step()
    assert world.gh.authorized_ci() == {ordinary.pr}
    assert not world.gh.in_step  # one step at a time: each released before the next


@pytest.mark.spec("QUEUE-SLOT-3")
def test_an_unauthorized_run_holds_promotion_until_its_cancellation_is_terminal(world: World) -> None:
    first, second = queued(world)
    world.step()
    stray = world.gh.start_run(world.gh.pulls[second.pr], OWNER_LOGIN)
    assert stray is not None and world.gh.authorized_ci() == {first.pr}
    world.gh.finish(first.pr)
    world.gh.cancel_lag = True
    outcome = world.step()
    assert outcome["state"] == "cancelling" and f"cancel run {stray.id}" in outcome["actions"]
    assert world.gh.issues[first.issue].lane == "Completed"
    assert world.gh.pulls[second.pr].draft and not world.gh.authorized_ci()
    world.gh.settle_cancellations()
    world.gh.cancel_lag = False
    assert world.step()["state"] == "ci" and world.gh.authorized_ci() == {second.pr}

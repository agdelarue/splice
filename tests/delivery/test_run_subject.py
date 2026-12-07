"""Issue-led CI titles bind settlement and premerge to the complete immutable subject."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from delivery.queue_step import QueueStep

if TYPE_CHECKING:
    from delivery_world import World

pytest_plugins = ["delivery_fixtures"]


@pytest.mark.parametrize(
    "change",
    ["none", "issue", "pr", "head", "run-head", "base", "truncated", "spacing", "suffix"],
)
@pytest.mark.spec("QUEUE-PREMERGE-1")
def test_settlement_validates_every_title_field(world: World, change: str) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.step()
    world.gh.finish(lead.pr)
    index = next(i for i, run in enumerate(world.gh.run_list) if run.pr == lead.pr)
    run = world.gh.run_list[index]
    issue, pr, head, base = str(lead.issue), str(lead.pr), run.head_sha, world.gh.main_sha()
    if change == "issue":
        issue = "1"
    elif change == "pr":
        pr = "1"
    elif change == "head":
        head = "0" * 40
    elif change == "base":
        base = "0" * 40
    title = f"#{issue} · PR {pr} · {head}/{base}"
    if change == "truncated":
        title = title[:-1]
    elif change == "spacing":
        title = title.replace(" · ", "  · ")
    elif change == "suffix":
        title += " extra"
    world.gh.run_list[index] = replace(run, title=title, **({"head_sha": "0" * 40} if change == "run-head" else {}))
    engine = QueueStep(world.gh, world.assistant_repo)
    view = engine.view(world.gh.pull(lead.pr))
    assert engine.premerge(view, world.gh.run_list[index], world.gh.main_sha()) == (
        None if change == "none" else "ci-not-passed"
    )
    # A moved base is refreshed, not merged; a mismatched run head is not selected at all.
    world.step()
    assert world.gh.pulls[lead.pr].state == ("merged" if change == "none" else "open")
    if change not in {"none", "base", "run-head"}:
        assert world.gh.issues[lead.issue].lane == "Running"


@pytest.mark.parametrize("branch", ["numbered", "named"])
def test_the_old_ci_title_format_is_never_accepted(world: World, branch: str) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.step()
    world.gh.finish(lead.pr)
    pull = world.gh.pulls[lead.pr]
    pull.created_at = "2020-01-01T00:00:00Z"
    if branch == "named":
        pull.head_ref = "agents/old-branch"
    index = next(i for i, run in enumerate(world.gh.run_list) if run.pr == lead.pr)
    run = world.gh.run_list[index]
    world.gh.run_list[index] = replace(run, title=f"CI {lead.pr} {run.head_sha} {world.gh.main_sha()}")
    engine = QueueStep(world.gh, world.assistant_repo)
    view = engine.view(world.gh.pull(lead.pr))
    assert engine.run_subject(view, world.gh.run_list[index]) is None
    expected = "ci-not-passed" if branch == "numbered" else "wrong-head-branch"
    assert engine.premerge(view, world.gh.run_list[index], world.gh.main_sha()) == expected
    assert engine.holder_step(view, world.gh.main_sha()) is False
    assert pull.state == "open" and world.gh.issues[lead.issue].lane == "Running"


@pytest.mark.spec("QUEUE-PREMERGE-1")
def test_premerge_refuses_wrong_head_branch(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    world.step()
    world.gh.finish(lead.pr)
    world.gh.pulls[lead.pr].head_ref = f"issue-{lead.issue}"
    engine = QueueStep(world.gh, world.assistant_repo)
    view = engine.view(world.gh.pull(lead.pr))
    run = next(run for run in world.gh.run_list if run.pr == lead.pr)
    assert engine.premerge(view, run, world.gh.main_sha()) == "wrong-head-branch"
    world.step()
    assert world.gh.pulls[lead.pr].state == "open"
    release = world.gh.records(lead.issue)[-1]
    assert release["kind"] == "release" and release["refusal"]["code"] == "wrong-head-branch"

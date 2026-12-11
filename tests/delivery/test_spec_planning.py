"""Planning: a grouping parent never dispatches and closes only once every sub-issue is closed as completed; the
Factory Assistant's decomposition instructions."""

from __future__ import annotations

from typing import Any

import pytest

from conftest import ROOT
from delivery import assistant_cli, lifecycle, queue_step
from delivery_world import World

pytest_plugins = ["delivery_fixtures"]

ISSUES = "kit/.github/skills/splice-github-issues/SKILL.md"
DISPATCH = "kit/.github/skills/splice-factory-assistant/references/dispatch.md"
SOURCE = "agent-host-session://assistant/chat#go"


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"] and not outcome["changed"], outcome
    return str(outcome["refusal"]["code"])


def close_parent(world: World, issue: int, source: str | None = SOURCE) -> dict[str, Any]:
    """`assistant close-parent` as the CLI runs it: one queue step, then the command."""
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return queue_step.run_command(ctx, "close-parent", lambda: lifecycle.close_parent(ctx, source))


def parent(world: World, *children: tuple[str, str | None]) -> tuple[int, list[int]]:
    """An approved Approved parent whose sub-issues have the given (state, close reason)."""
    numbers = [world.issue(state=state, reason=reason) for state, reason in children]
    number = world.issue(sub_issues=tuple(numbers))
    world.approve(number)
    return number, numbers


def says(*phrases: str) -> None:
    assert ISSUES.startswith("kit/.github/") and DISPATCH.startswith("kit/.github/")  # SPLICE-owned, from the kit
    text = " ".join(" ".join((ROOT / path).read_text(encoding="utf-8").split()) for path in (ISSUES, DISPATCH))
    assert [phrase for phrase in phrases if " ".join(phrase.split()) not in text] == []


@pytest.mark.spec("LIFE-PARENT-1")
def test_a_grouping_parent_is_neither_dispatched_nor_started(world: World) -> None:
    number, _children = parent(world, ("open", None), ("open", None))
    log = len(world.gh.log)
    outcome = world.assistant("dispatch", number)
    assert refusal(outcome) == "grouping-parent" and "token" not in outcome
    assert world.gh.log[log:] == []
    assert "dispatch" not in world.assistant("status", number)["allowed_commands"]
    reserved = world.issue()
    world.approve(reserved)
    lead = world.dispatch(reserved)
    world.gh.issues[reserved].sub_issues = (world.issue(),)
    assert refusal(lead.run("start")) == "grouping-parent"
    assert world.gh.issues[reserved].lane == "Approved" and "start" not in lead.run("status")["allowed_commands"]


@pytest.mark.spec("LIFE-PARENT-2")
def test_a_parent_whose_children_are_all_completed_closes_as_completed(world: World) -> None:
    number, children = parent(world, ("closed", "completed"), ("closed", "completed"))
    parsed = assistant_cli.parser().parse_args(["--issue", str(number), "close-parent", "--source", SOURCE])
    assert (parsed.command, parsed.source) == ("close-parent", SOURCE)
    outcome = close_parent(world, number)
    assert outcome["ok"] and outcome["changed"] and outcome["state"] == "Done", outcome
    assert outcome["evidence"] == [SOURCE, *(f"{world.gh.issue(number).url.rsplit('/', 1)[0]}/{n}" for n in children)]
    closed = world.gh.issues[number]
    assert (closed.state, closed.reason, closed.lane) == ("closed", "completed", "Done")
    status = world.assistant("status", number)
    assert status["consistent"] and status["discrepancies"] == [] and status["allowed_commands"] == ["status", "card"]
    again = close_parent(world, number)
    assert again["ok"] and not again["changed"]
    assert refusal(close_parent(world, parent(world, ("closed", "completed"))[0], " ")) == "approval-missing"


@pytest.mark.spec("LIFE-PARENT-3")
@pytest.mark.parametrize(
    ("children", "named"),
    [
        ((("closed", "completed"), ("closed", "not_planned")), "not planned or duplicate): [{1}]"),
        ((("closed", "duplicate"), ("open", None)), "Open sub-issues: [{1}]; closed without completion"),
        ((), "has no sub-issue"),
    ],
)
def test_cancelled_or_open_children_refuse_the_parent_closure(
    world: World, children: tuple[tuple[str, str | None], ...], named: str
) -> None:
    number, numbers = parent(world, *children)
    log = len(world.gh.log)
    outcome = close_parent(world, number)
    assert refusal(outcome) == "children-unaccepted"
    assert named.format(*numbers) in outcome["refusal"]["reason"]
    if children[:1] == (("closed", "duplicate"),):
        assert f"completion (not planned or duplicate): [{numbers[0]}]" in outcome["refusal"]["reason"]
    assert world.gh.log[log:] == []
    issue = world.gh.issues[number]
    assert (issue.state, issue.lane) == ("open", "Approved")
    assert "close-parent" not in world.assistant("status", number)["allowed_commands"]


@pytest.mark.spec("LIFE-PARENT-4", "CLI-REFUSE-1")
def test_status_offers_the_parent_closure_once_every_child_is_accepted(world: World) -> None:
    number, children = parent(world, ("closed", "completed"), ("open", None))
    assert "close-parent" not in world.assistant("status", number)["allowed_commands"]
    world.gh.issues[children[1]].state, world.gh.issues[children[1]].reason = "closed", "completed"
    assert world.assistant("status", number)["allowed_commands"] == [
        "status",
        "validate",
        "shelve",
        "close-parent",
        "card",
    ]
    world.gh.issues[number].state, world.gh.issues[number].reason = "closed", "completed"
    status = world.assistant("status", number)
    assert not status["consistent"] and status["allowed_commands"] == ["status", "card"]
    assert refusal(close_parent(world, number)) == "state-unavailable"


@pytest.mark.spec("ASSIST-PLAN-1")
def test_the_assistant_decomposes_into_parents_sub_issues_and_blocking_edges() -> None:
    says(
        "Decompose only when outcomes need separate ownership or acceptance: a parent issue with native sub-issues "
        "and blocked-by edges.",
        "file every known-scope step with its parent and blocked-by links in one pass",
        "Show the human the map.",
        "State whether each blocker is technical or deliberate sequencing, and why",
    )


@pytest.mark.spec("ASSIST-PLAN-2")
def test_the_assistant_assigns_milestones_explicitly() -> None:
    says("Assign each issue's milestone explicitly; never infer one from its parent, sub-issues, blockers or text.")


@pytest.mark.spec("ASSIST-PLAN-3")
def test_the_assistant_closes_parents_only_on_accepted_children() -> None:
    says(
        "Never dispatch it (`dispatch` refuses `grouping-parent`).",
        "Once every sub-issue is closed as completed, `status` offers `close-parent`: run `close-parent --source LINK`",
        "A sub-issue closed as not planned or duplicate proves nothing (`children-unaccepted`): bring the parent to "
        "the human, to file a replacement sub-issue or close the parent as not planned",
    )

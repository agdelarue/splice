"""AC-3: the six section 7 scenario sequences, end to end against the in-memory GitHub."""

from __future__ import annotations

from delivery import lifecycle
from delivery_fakes import DEFAULT_BRANCH, QUEUE_LABEL
from delivery_world import (
    ANSWER,
    APPROVAL,
    ASSISTANT_LINK,
    DECIDE,
    RESULTS,
    World,
    contract_body,
)

pytest_plugins = ["delivery_fixtures"]
HUMAN_ANSWER = {**ANSWER, "source": "agent-host-session://human/resume"}


def lane(world: World, issue: int) -> str | None:
    return world.gh.issues[issue].lane


def test_happy_path(world: World) -> None:
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("validate", issue, None)["ok"]
    assert world.assistant("approve", issue, revision, APPROVAL, "human", None)["state"] == "Ready"
    lead = world.dispatch(issue)
    assert lead.run("start")["state"] == "Running"
    lead.commit(src__feature_py="feature\n")
    lead.push()
    assert lead.run("proof", RESULTS)["ok"]
    queued = lead.run("queue")
    assert queued["state"] == "Merging" and queued["phase"] == "queued"
    assert world.step()["state"] == "ci"
    assert lead.run("status")["phase"] == "ci"
    world.gh.finish(lead.pr)
    world.step()
    pull = world.gh.pulls[lead.pr]
    assert pull.state == "merged" and world.gh.branches[DEFAULT_BRANCH] == pull.merge_commit
    assert world.gh.objects.files(pull.merge_commit)["src/feature_py"] == "feature\n"
    assert lane(world, issue) == "Completed" and world.gh.issues[issue].state == "closed"
    acceptance = world.gh.records(issue)[-1]
    assert (
        acceptance["kind"] == "acceptance"
        and acceptance["ci"]
        and acceptance["integration"].endswith(pull.merge_commit or "")
    )
    final = lead.run("status")
    assert final["state"] == "Completed" and final["consistent"]


def test_ci_failure(world: World) -> None:
    first, second = world.lead(), world.lead()
    assert first.deliver(src__first_py="1\n")["ok"]
    assert second.deliver(src__second_py="2\n")["ok"]
    world.step()
    world.gh.finish(first.pr, "failure")
    world.step()
    assert lane(world, first.issue) == "Running"
    assert world.gh.pulls[first.pr].draft and QUEUE_LABEL not in world.gh.pulls[first.pr].labels
    assert world.gh.authorized_ci() == {second.pr}
    release = world.gh.records(first.issue)[-1]
    assert release["kind"] == "release" and release["refusal"]["code"] == "ci-not-passed"
    assert first.run("status")["allowed_commands"] == ["status", "proof", "queue", "pause", "answer", "complete"]
    first.commit(src__first_py="1, repaired\n")
    first.push()
    first.prove()
    assert first.run("queue")["state"] == "Merging"
    world.gh.finish(second.pr)
    world.step()
    assert lane(world, second.issue) == "Completed" and world.gh.authorized_ci() == {first.pr}
    world.gh.finish(first.pr)
    world.step()
    assert lane(world, first.issue) == "Completed"


def test_escalation_approved_amendment_and_resume(world: World) -> None:
    lead = world.lead()
    lead.commit(src__work_py="work\n")
    lead.push()
    lead.prove()
    paused = lead.run("pause", "AC-1 contradicts the spec", ASSISTANT_LINK, None, None, "intent-change", "Which holds?")
    assert paused["state"] == "Needs input"
    old = lifecycle.revision(world.gh.issues[lead.issue].body)
    amended = contract_body("Synthetic delivery, clarified.")
    assert world.assistant("validate", lead.issue, amended)["ok"]
    assert lead.notify()["ok"]
    response = lead.respond("The spec holds; clarify the goal.", "required")["evidence"][0]
    assert world.assistant("amend", lead.issue, amended, old, response)["ok"]
    new = lifecycle.revision(amended)
    assert lead.run("resume", old, None)["refusal"]["code"] == "revision-mismatch"
    resumed = lead.run("resume", new, None)
    assert resumed["state"] == "Running"
    assert lead.run("queue")["refusal"]["code"] == "proof-stale"
    lead.prove()
    assert lead.run("queue")["ok"]
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    assert lane(world, lead.issue) == "Completed"
    assert world.gh.records(lead.issue)[-1]["contract"] == new


def test_human_pause_in_running_and_while_in_ci(world: World) -> None:
    running = world.lead()
    assert running.run("pause", "human pause", ASSISTANT_LINK)["state"] == "Needs input"
    revision = lifecycle.revision(world.gh.issues[running.issue].body)
    assert running.run("resume", revision, HUMAN_ANSWER)["state"] == "Running"

    in_ci, waiting = world.lead(), world.lead()
    assert in_ci.deliver(src__ci_py="ci\n")["ok"]
    assert waiting.deliver(src__wait_py="w\n")["ok"]
    world.step()
    paused = in_ci.run("pause", "human pause", ASSISTANT_LINK)
    assert paused["state"] == "Merging" and paused["pending"] == "release-then-pause"
    world.step()
    assert lane(world, in_ci.issue) == "Needs input" and world.gh.authorized_ci() == {waiting.pr}
    proof = [r for r in world.gh.records(in_ci.issue) if r["kind"] == "proof"]
    revision = lifecycle.revision(world.gh.issues[in_ci.issue].body)
    assert in_ci.run("resume", revision, HUMAN_ANSWER)["state"] == "Running"
    assert in_ci.run("queue")["ok"]  # retained work and still-valid proof
    assert [r for r in world.gh.records(in_ci.issue) if r["kind"] == "proof"] == proof
    world.gh.finish(waiting.pr)
    world.step()
    world.gh.finish(in_ci.pr)
    world.step()
    assert lane(world, in_ci.issue) == "Completed" and lane(world, waiting.issue) == "Completed"


def test_shelve_and_later_reenter(world: World) -> None:
    lead = world.lead()
    lead.commit(src__shelved_py="kept\n")
    lead.push()
    lead.run("pause", "deprioritized", ASSISTANT_LINK)
    assert world.assistant("shelve", lead.issue, "agent-host-session://human/shelve")["state"] == "Not ready"
    assert world.gh.issues[lead.issue].state == "open"
    assert world.gh.branches[lead.repo.current_branch or ""] == lead.repo.head  # source retained
    assert lead.run("status")["refusal"]["code"] == "wrong-context"  # ownership released
    world.approve(lead.issue)
    successor = world.dispatch(lead.issue, branch="agents/successor")
    assert successor.run("start")["state"] == "Running"
    assert successor.run("status")["facts"]["owner"] == successor.identity
    assert successor.deliver(src__resumed_py="r\n")["ok"]
    world.step()
    world.gh.finish(successor.pr)
    world.step()
    assert lane(world, lead.issue) == "Completed"


def test_evidence_only_completion(world: World) -> None:
    lead = world.lead(DECIDE)
    record = lead.decide()
    revision = lifecycle.revision(world.gh.issues[lead.issue].body)
    done = lead.run("complete", revision, record)
    assert done["state"] == "Completed" and done["ok"]
    assert world.gh.issues[lead.issue].state == "closed" and not world.gh.pulls and not world.gh.run_list
    assert world.assistant("status", lead.issue)["consistent"]

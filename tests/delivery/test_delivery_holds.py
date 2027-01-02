"""Run the delivery hold matrix through both role CLIs against disposable GitHub and git state."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from conftest import KIT
from delivery import assistant_cli, lead_cli, lifecycle, queue_step
from delivery_world import APPROVAL, ASSISTANT_LINK, DISCARD, Lead, World, contract_body

pytest_plugins = ["delivery_fixtures"]


@pytest.fixture
def command(capsys):
    def invoke(lead: Lead, *args: str, assistant=False, ok=True):
        world = lead.world
        ctx = world.context(world.assistant_repo, lead.issue, "assistant") if assistant else lead.ctx
        cli = assistant_cli if assistant else lead_cli
        with patch.object(lifecycle, "cli_context", return_value=ctx):
            code = cli.main(["--issue", str(lead.issue), *args])
        value = json.loads(capsys.readouterr().out)
        assert code == (0 if ok else 2) and value["ok"] is ok, value
        if not ok:
            assert not value["changed"] and "final_action" not in value
        return value

    return invoke


HOLD = ("pause", "--hold", "--reason", "Revisit scope", "--resume-by", "human")
SUMMARY = "Continuation approved for the current scope."


def readback(command, lead, lane, event=None):
    world = lead.world
    issue = world.gh.issue(lead.issue)
    assert issue.lane == lane
    status = command(lead, "status")
    assistant = command(lead, "status", assistant=True)
    assert "final_action" not in assistant
    for result in (status, assistant):
        assert result["consistent"] and result["state"] == lane, result
        facts = result["facts"]
        assert facts["owner"] == (None if lane == "Draft" else lead.identity)
        assert facts["hold"] == status["facts"]["hold"]
        if event:
            assert facts["hold"]["event"] == event and facts["hold"]["reason"] == "Revisit scope"
            assert facts["hold"]["pending"] == (lane == "Merging")
            assert "queue" not in result["allowed_commands"]
            if not facts["pause"]:
                assert not result["flags"] and not result["report_action"]
                assert "answer" not in result["allowed_commands"]
        else:
            assert facts["hold"] is None
    if lane == "Input needed" and event and not status["facts"]["pause"]:
        assert status["final_action"] == {"rename_chat": f"Input needed #{lead.issue} {issue.title}"}
        assert set(status["allowed_commands"]) == {"status", "resume", "pause"}
        assert "shelve" in assistant["allowed_commands"]
    if lane == "Merging":
        assert "final_action" not in status and status["allowed_commands"] == ["status"]
    return status["facts"]


def human(lead, event, revision):
    return lead.world.gh.comment(lead.issue, f"/splice-resume {event} {lead.identity} {revision} human").url


def resume(command, lead, event, revision, source, ok=True):
    return command(
        lead, "resume", "--hold", event, "--contract", revision, "--source", source, "--summary", SUMMARY, ok=ok
    )


@pytest.mark.spec(
    "CLI-HOLD-3",
    "CLI-HOLD-1",
    "LIFE-HOLD-2",
    "REC-HOLD-2",
    "REC-STATE-5",
    "CLI-RESULT-7",
    "GATE-GO-4",
    "LEAD-EDGE-1",
    "REC-CARD-1",
    "LIFE-HOLD-3",
    "CLI-HOLD-2",
    "REC-HOLD-1",
)
def test_discussion_then_idle_hold_and_only_fresh_authority(world: World, command):
    skills = KIT / ".github/skills"
    lead_rules = (skills / "splice-delivery-lead/SKILL.md").read_text()
    assistant_rules = (skills / "splice-factory-assistant/SKILL.md").read_text()
    workflow = (skills / "splice-delivery-workflow/references/lifecycle.md").read_text()
    assert "immediately stop consequential work and owned watches" in lead_rules
    assert "Before start keep the lane unchanged" in assistant_rules
    assert "Only the same Lead runs `resume --contract REV --hold EVENT --source URL --summary TEXT`" in workflow
    world.gh.number = 899
    issue = world.issue()
    world.gh.issues[issue].title = "Fix quotes"
    world.approve(issue)
    assert world.assistant("status", issue)["state"] == "Approved"
    assert not lifecycle.observe(world.gh, issue).reservation
    lead = world.dispatch(issue)
    lead.run("start")
    initial = readback(command, lead, "Working")
    revision = initial["contract"]
    before = world.gh.comments(issue)
    for extra in (("--case", "intent-change"), ("--review", "AC-1"), ("--budget",), ("--resume-by", "human")):
        command(lead, *HOLD, *extra, ok=False)
    command(lead, *HOLD[:-2], ok=False)
    command(lead, "pause", "--hold", "--reason", " ", "--resume-by", "human", ok=False)
    assert before == world.gh.comments(issue) and readback(command, lead, "Working") == initial
    held = command(lead, *HOLD)
    assert held["final_action"] == {"rename_chat": "Input needed #900 Fix quotes"}
    event = held["evidence"][0]
    facts = readback(command, lead, "Input needed", event)
    assert facts["hold"]["resume_by"] == ["human"] and facts["pause"] is None
    assert facts["owner"] == initial["owner"] and facts["pr"] is None
    with world.gh.acting("outsider"):
        outsider = human(lead, event, revision)
    sources = [
        outsider,
        APPROVAL,
        "human",
        human(lead, event, "old"),
        human(lead, "other", revision),
        world.gh.comment(issue, f"/splice-resume {event} other {revision} human").url,
        world.gh.comment(issue, "The contract already covers it.").url,
    ]
    before = list(world.gh.comments(issue))
    for source in sources:
        resume(command, lead, event, revision, source, ok=False)
    for args in (
        ("proof", "--results", "missing"),
        ("queue",),
        ("complete", "--contract", revision),
        ("answer", "--answer", "missing"),
        ("watch",),
        ("resume", "--contract", revision),
    ):
        assert command(lead, *args, ok=False)["refusal"]["code"] in ("illegal-transition", "approval-missing")
    assert before == world.gh.comments(issue) and readback(command, lead, "Input needed", event) == facts
    source = human(lead, event, revision)
    other = world.lead()
    wrong_issue = world.gh.comment(other.issue, f"/splice-resume {event} {lead.identity} {revision} human")
    resume(command, lead, event, revision, wrong_issue.url, ok=False)
    impostor = Lead(world, issue, other.repo, other.owner)
    assert resume(command, impostor, event, revision, source, ok=False)["refusal"]["code"] == "wrong-context"
    assert readback(command, lead, "Input needed", event) == facts
    released = resume(command, lead, event, revision, source)
    assert released["final_action"] == {"rename_chat": "Working #900 Fix quotes"}
    assert readback(command, lead, "Working") == initial
    card = command(lead, "card", assistant=True)["review_card"]
    assert card.count("| hold |") == card.count("| hold-release |") == 1
    assert all(text in card for text in (SUMMARY, source, event, "Revisit scope", "resume_by"))
    newer = command(lead, *HOLD)["evidence"][0]
    resume(command, lead, event, revision, source, ok=False)
    resume(command, lead, newer, revision, source, ok=False)
    readback(command, lead, "Input needed", newer)
    assert [r["kind"] for r in world.gh.records(issue)][-3:] == ["hold", "hold-release", "hold"]
    replay = world.gh.records(issue)[-2]
    replay["event"] = newer
    world.gh.comment(issue, lifecycle.format_record(replay))
    status = command(lead, "status")
    assert not status["consistent"] and status["facts"]["hold"]["event"] == newer
    assert status["allowed_commands"] == ["status"]


@pytest.mark.spec("REC-HOLD-2", "CLI-HOLD-2", "LIFE-HOLD-3")
def test_interrupted_hold_writes_retry_only_the_bound_release(world: World, command):
    lead = world.lead()
    ctx = lead.ctx
    world.gh.crash_after = 0
    partial = lifecycle.execute(
        ctx, "pause", lambda: lifecycle.pause(ctx, "Revisit scope", None, hold=True, resume_by=["human"])
    )
    assert lifecycle.exit_code(partial) == 3
    assert command(lead, "status")["allowed_commands"] == ["status", "pause"]
    event = command(lead, *HOLD)["evidence"][0]
    revision = readback(command, lead, "Input needed", event)["contract"]
    source = human(lead, event, revision)
    world.gh.crash_after = 0
    partial = lifecycle.execute(
        ctx, "resume", lambda: lifecycle.resume(ctx, revision, hold=event, source=source, summary=SUMMARY)
    )
    assert lifecycle.exit_code(partial) == 3
    command(lead, "resume", "--contract", revision, ok=False)
    resume(command, lead, event, revision, source)
    readback(command, lead, "Working")
    assert [r["kind"] for r in world.gh.records(lead.issue)][-2:] == ["hold", "hold-release"]


@pytest.mark.spec("LIFE-HOLD-3", "REC-HOLD-1", "CLI-HOLD-3")
@pytest.mark.parametrize("scope", ["Budget extensions only", "Resume delivery holds on this unchanged contract"])
def test_dispatch_assistant_needs_existing_scope(world: World, command, scope):
    issue = world.issue()
    revision = lifecycle.revision(world.gh.issue(issue).body)
    approval = world.assistant("approve", issue, revision, APPROVAL, "delegated-assistant", scope)["evidence"][0]
    lead = world.dispatch(issue)
    assert lead.run("start")["ok"]
    event = command(lead, *HOLD, "--resume-by", "originating-assistant")["evidence"][0]
    args = ("authorize", "--hold", event, "--source", approval, "--assistant")
    command(lead, *args, "agent-host-session://other/session", assistant=True, ok=False)
    resume(command, lead, event, revision, approval, ok=False)
    facts = readback(command, lead, "Input needed", event)
    if scope == "Budget extensions only":
        command(lead, *args, ASSISTANT_LINK, assistant=True, ok=False)
        assert readback(command, lead, "Input needed", event) == facts
        return
    source = command(lead, *args, ASSISTANT_LINK, assistant=True)["evidence"][0]
    assert resume(command, lead, event, revision, source)["final_action"] == {
        "rename_chat": f"Working #{issue} {world.gh.issue(issue).title}"
    }
    assert readback(command, lead, "Working")["owner"] == facts["owner"]
    assert not any(r["kind"] == "answer" for r in world.gh.records(issue))
    assert ASSISTANT_LINK not in world.gh.comments(issue)[-1].body


@pytest.mark.spec("LIFE-HOLD-4", "REC-HOLD-1", "CLI-HOLD-3", "LIFE-PAUSE-5")
def test_release_does_not_answer_named_review(world: World, command):
    lead = world.lead(DISCARD)
    lead.prove(lead.discard_results())
    command(lead, "pause", "--reason", "Review", "--case", "human-signoff", "--review", "AC-1")
    event = command(lead, *HOLD)["evidence"][0]
    facts = readback(command, lead, "Input needed", event)
    revision = facts["contract"]
    result = resume(command, lead, event, revision, human(lead, event, revision))
    assert "final_action" not in result and result["flags"] == ["pause-unreported"]
    assert readback(command, lead, "Input needed")["pause"] == facts["pause"]
    assert world.gh.records(lead.issue)[-1]["to"] == "Input needed"
    assert lead.notify()["ok"]
    with world.gh.acting("other"):
        wrong = world.gh.comment(lead.issue, "Approved").url
    assert not lead.respond(evidence=[wrong])["ok"]
    assert lead.respond(evidence=[world.gh.comment(lead.issue, "Approved").url])["ok"]
    assert command(lead, "resume", "--contract", revision)["state"] == "Working"
    readback(command, lead, "Working")


@pytest.mark.spec("LIFE-HOLD-4", "CLI-HOLD-1", "CLI-HOLD-3", "LIFE-PAUSE-5")
def test_amendment_does_not_clear_hold(world: World, command):
    lead = world.lead()
    event = command(lead, *HOLD)["evidence"][0]
    old = readback(command, lead, "Input needed", event)["contract"]
    stale = human(lead, event, old)
    command(lead, "pause", "--case", "boundary-expansion", "--reason", "Expand boundaries")
    revision = lead.amended(contract_body("Expand the synthetic delivery."))
    assert command(lead, "resume", "--contract", revision)["state"] == "Input needed"
    assert readback(command, lead, "Input needed", event)["pause"] is None
    resume(command, lead, event, revision, stale, ok=False)
    resume(command, lead, event, revision, human(lead, event, revision))
    assert readback(command, lead, "Working")["acknowledged"] == revision


@pytest.mark.spec(
    "LIFE-HOLD-1",
    "LIFE-HOLD-2",
    "LIFE-HOLD-5",
    "CLI-HOLD-3",
    "QUEUE-HOLD-1",
    "QUEUE-RELEASE-1",
    "GATE-GO-4",
    "CLI-RESULT-7",
)
@pytest.mark.parametrize("phase", ["waiting", "active", "green"])
def test_held_queue_entry_and_safe_stand_down(world: World, command, phase):
    lead, other = world.lead(), world.lead()
    assert lead.deliver()["ok"] and other.deliver()["ok"]
    pr = lead.pr
    head = world.gh.pull(pr).head_sha
    if phase != "waiting":
        world.step()
        assert not world.gh.pull(pr).draft
        if phase == "green":
            world.gh.finish(pr)
    before = lifecycle.observe(world.gh, lead.issue)
    if phase == "active":
        with patch.object(queue_step, "wait_for_holder", side_effect=lambda *_: command(lead, *HOLD)) as waiting:
            watched = lead.cli("watch")
        waiting.assert_called_once()
        assert watched["state"] == "Merging" and "final_action" not in watched
        event = watched["hold"]["event"]
    else:
        event = command(lead, *HOLD)["evidence"][0]
    readback(command, lead, "Merging", event)
    shelve = ("shelve", "--source", "Human chose to stand down and preserve the work")
    command(lead, *shelve, assistant=True, ok=False)
    command(lead, "watch", ok=False)
    if phase == "active":
        world.step()
        assert readback(command, lead, "Merging", event)["slot"] == "pending"
        assert lifecycle.active_runs(lifecycle.observe(world.gh, lead.issue))
        world.gh.finish(pr)
    world.step()
    held = readback(command, lead, "Input needed", event)
    assert held["slot"] != "pending" and not held["queue_authorized"] and not held["queue_label"]
    assert world.gh.pull(pr).draft and not world.gh.pull(other.pr).draft
    if phase == "waiting":
        assert not world.gh.runs(head)
    release = lifecycle.observe(world.gh, lead.issue).latest("release")
    assert release.data["refusal"]["code"] == "pause-requested"
    command(lead, "shelve", "--source", " ", assistant=True, ok=False)
    result = command(lead, *shelve, assistant=True)
    assert result["state"] == "Draft" and "final_action" not in result
    after = lifecycle.observe(world.gh, lead.issue)
    assert not (after.owner or after.reservation or after.hold or after.approved(after.revision))
    assert after.latest("proof") == before.proof and not after.latest("acceptance")
    assert after.pr.head_sha == head == world.gh.branches[str(lead.issue)]
    assert readback(command, lead, "Draft")["owner"] is None
    assert command(lead, "status")["allowed_commands"] == ["status"]
    command(lead, "resume", "--hold", event, "--contract", before.revision, ok=False)

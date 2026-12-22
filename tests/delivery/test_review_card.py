"""Filed review cards are read-only projections, including historical and partial delivery checkpoints."""

from __future__ import annotations

import copy
import json
from dataclasses import replace

import pytest

from conftest import ROOT
from delivery import assistant_cli, lifecycle, queue_step
from delivery.github import Comment
from delivery_world import APPROVAL, ASSISTANT_LINK, DECIDE, LEARNING, World, contract_body

pytest_plugins = ["delivery_fixtures"]


def read_card(world: World, issue: int) -> dict:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return queue_step.run_command(ctx, "card", lambda: lifecycle.card(ctx))


@pytest.mark.spec("LIFE-CARD-1", "LIFE-CARD-2", "CLI-CARD-4", "CLI-CARD-5", "CONTRACT-REVIEW-1")
@pytest.mark.parametrize("lane", ["Draft", "Approved", "Working", "Input needed", "Merging", "Done"])
def test_card_reads_every_real_delivery_stage_without_side_effects(world: World, lane: str) -> None:
    if lane in {"Draft", "Approved"}:
        issue = world.issue()
        if lane == "Approved":
            world.approve(issue)
            assert world.assistant("dispatch", issue)["ok"]
    else:
        lead = world.lead(DECIDE if lane == "Done" else None)
        issue = lead.issue
        if lane == "Input needed":
            assert lead.run("pause", "Need a decision", ASSISTANT_LINK)["ok"]
        elif lane == "Merging":
            assert lead.deliver()["ok"]
        elif lane == "Done":
            assert lead.complete()["ok"]
    before = copy.deepcopy((world.gh.issues, world.gh.comments_by_issue, world.gh.pulls, world.gh.branches))
    mark = len(world.gh.log)
    bindings = copy.deepcopy(world.objects.config)
    for _ in range(2):
        result = read_card(world, issue)
        assert result["ok"] and not result["changed"], result
        assert result["state"] == lane and result["consistent"]
        assert result["validated"] == lifecycle.revision(world.gh.issue(issue).body)
        assert "card" in result["allowed_commands"]
        assert "queue_step" not in result and "final_action" not in result
        assert f"[#{issue}]({world.gh.issue(issue).url})" in result["review_card"]
        assert "| Tier and Budget |" in result["review_card"]
    assert (world.gh.issues, world.gh.comments_by_issue, world.gh.pulls, world.gh.branches) == before
    assert len(world.gh.log) == mark and world.objects.config == bindings


@pytest.mark.spec("LIFE-CARD-1", "CLI-CARD-4", "CLI-CARD-5", "LIFE-LANE-3", "REC-STATE-7")
@pytest.mark.parametrize("reason", ["duplicate", "not_planned"])
def test_card_reads_closed_undelivered_contract_without_project_item(world: World, reason: str) -> None:
    issue = world.issue(lane=None, has_item=False, state="closed", reason=reason)
    result = read_card(world, issue)
    assert result["ok"] and result["state"] == "Closed, not delivered"
    assert result["allowed_commands"] == ["status", "card"]
    assert len(result["review_card"].splitlines()) == 13
    assert not world.gh.log and not world.gh.records(issue)


@pytest.mark.spec("CLI-CARD-5", "CLI-REFUSE-1", "LIFE-STATUS-2", "REC-STATE-8")
def test_inconsistent_state_offers_card_without_authorizing_repairs(world: World) -> None:
    issue = world.issue(state="closed", reason="duplicate", lane="Approved")
    status = world.assistant("status", issue)
    assert not status["consistent"] and status["allowed_commands"] == ["status", "card"]
    mark = len(world.gh.log)
    card = read_card(world, issue)
    assert card["ok"] and not card["consistent"]
    assert card["discrepancies"] == status["discrepancies"]
    assert "undelivered-card" in " ".join(card["discrepancies"])
    assert len(world.gh.log) == mark


@pytest.mark.spec("CLI-CARD-4", "CLI-CARD-6", "LIFE-CARD-2")
def test_card_cli_is_read_only_accepts_only_filed_revision_and_routes_errors(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    issue = world.issue()
    monkeypatch.setattr(
        lifecycle, "cli_context", lambda cwd, number, role: world.context(world.assistant_repo, number, role)
    )

    def forbidden_step(ctx: lifecycle.Context) -> dict:
        pytest.fail("card must not run the queue step")

    monkeypatch.setattr(queue_step, "local_step", forbidden_step)
    args = ["--issue", str(issue), "card"]
    assert assistant_cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["command"] == "card" and result["validated"] == lifecycle.revision(world.gh.issue(issue).body)
    assert "review_card" in result and not result["changed"] and not world.gh.log
    with pytest.raises(SystemExit) as error:
        assistant_cli.parser().parse_args([*args, "--body", "/tmp/unfiled.txt"])
    assert error.value.code == 2
    world.gh.unavailable_reads.add("comments")
    assert assistant_cli.main(args) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["refusal"]["code"] == "state-unavailable" and "review_card" not in result
    world.gh.unavailable_reads.clear()
    world.gh.issues[issue].body = "Not a contract"
    assert assistant_cli.main(args) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["refusal"]["code"] == "invalid-contract" and "review_card" not in result and not world.gh.log


@pytest.mark.spec("CLI-CARD-6", "REC-STATE-1")
def test_malformed_trusted_record_fails_instead_of_hiding_history(world: World) -> None:
    issue = world.issue()
    comment = world.gh.comment(issue, lifecycle.MARKER + "\ninvalid")
    mark = len(world.gh.log)
    result = read_card(world, issue)
    assert not result["ok"] and result["refusal"]["code"] == "state-unavailable"
    assert comment.url in result["refusal"]["reason"] and "review_card" not in result
    assert len(world.gh.log) == mark
    status = world.assistant("status", issue)
    assert not status["consistent"] and "card" in status["allowed_commands"]


@pytest.mark.spec("REC-CARD-1", "REC-CARD-2", "LIFE-CARD-3")
def test_history_survives_shelving_and_amendment_with_order_deduplication_and_token_redaction(world: World) -> None:
    issue = world.issue()
    assert len(read_card(world, issue)["review_card"].splitlines()) == 13
    world.approve(issue)
    assert world.assistant("dispatch", issue)["ok"]
    reservation = world.gh.records(issue)[-1]["dispatch"]["token"]
    assert world.assistant("shelve", issue, "Human held the earlier revision")["ok"]
    old_revision = lifecycle.revision(world.gh.issue(issue).body)
    revised = contract_body(goal="The revised contract summary")
    assert world.assistant("amend", issue, revised, old_revision, APPROVAL)["ok"]
    world.approve(issue)
    history = list(world.gh.comments_by_issue[issue])
    world.gh.comments_by_issue[issue] = [*reversed(history), history[0]]
    card = read_card(world, issue)["review_card"]
    assert "The revised contract summary" in card and reservation not in card and '"token"' not in card
    assert card.count("| approval |") == 2 and "| shelve |" in card and "| amendment |" in card
    positions = [card.index(f"[checkpoint]({comment.url})") for comment in history]
    assert positions == sorted(positions) and all(card.count(f"[checkpoint]({c.url})") == 1 for c in history)
    assert old_revision in card and lifecycle.revision(revised) in card
    assert card.index("| Tier and Budget |") < positions[0]
    for absent in ("proof", "acceptance", "learnings", "usage", "report"):
        assert f"| {absent} |" not in card
    outsider = Comment(999, "https://example.test/outsider", "outsider", history[0].body, history[0].created_at)
    world.gh.comments_by_issue[issue].append(outsider)
    assert read_card(world, issue)["review_card"] == card


@pytest.mark.spec("LIFE-CARD-3", "REC-CARD-1", "REC-CARD-2")
@pytest.mark.parametrize("entries", [[], [{**LEARNING, "fix_owner": "splice", "what": "Preserve pipes | and quotes"}]])
def test_closure_rows_appear_only_when_recorded(world: World, entries: list[dict[str, str]]) -> None:
    lead = world.lead(DECIDE)
    decision = lead.decide()
    card = read_card(world, lead.issue)["review_card"]
    for kind in ("approval", "dispatch", "acknowledgement", "proof", "pause"):
        assert f"| {kind} |" in card
    for kind in ("acceptance", "learnings", "usage"):
        assert f"| {kind} |" not in card
    assert lead.run("complete", lifecycle.revision(world.gh.issue(lead.issue).body), decision)["ok"]
    card = read_card(world, lead.issue)["review_card"]
    for kind in ("approval", "dispatch", "acknowledgement", "pause", "answer", "proof", "acceptance", "report"):
        assert f"| {kind} |" in card  # the only report so far is the pause notification
    assert '"flag":"completion-unreported"' not in card
    assert "| learnings |" not in card and "| usage |" not in card
    assert lead.close(entries, "Completion summary")["ok"]
    card = read_card(world, lead.issue)["review_card"]
    for kind in ("learnings", "usage", "report"):
        assert f"| {kind} |" in card
    assert "Completion summary" in card and '"credits_used":120.5' in card
    # Every usage measurement appears on the card as recorded (REC-CARD-1).
    assert '"coverage":"complete"' in card and '"models_used":{"example-model-medium":120.5}' in card
    assert '"tokens":{"cached_input":800000,"input":900000,"output":20000}' in card
    assert ("No learnings recorded." in card) == (not entries)
    if entries:
        for field in entries[0]:
            assert json.dumps(entries[0][field])[1:-1].replace("|", "&#124;") in card
        learnings = next(r for r in lifecycle.observe(world.gh, lead.issue).records if r.kind == "learnings")
        original = next(c for c in world.gh.comments(lead.issue) if c.url == learnings.url)
        world.gh.comments_by_issue[lead.issue].append(
            replace(original, id=999, author="outsider", url="https://example.test/outsider")
        )
        assert read_card(world, lead.issue)["review_card"] == card
    mark = len(world.gh.log)
    assert "final_action" not in read_card(world, lead.issue)
    assert len(world.gh.log) == mark


@pytest.mark.spec("REC-CARD-1", "REC-CARD-2")
def test_partial_closure_ack_and_later_learning_outcomes_are_not_inferred(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    assert lead.cli("watch")["state"] == "Done"
    assert lead.close([{**LEARNING, "fix_owner": "splice"}, {**LEARNING, "fix_owner": "splice"}])["ok"]
    comments = world.gh.comments_by_issue[lead.issue]
    removed = {r.url for r in lifecycle.observe(world.gh, lead.issue).records if r.kind in {"usage", "report"}}
    retained = [c for c in comments if c.url not in removed]
    world.gh.comments_by_issue[lead.issue] = retained
    card = read_card(world, lead.issue)["review_card"]
    assert "| acceptance |" in card and "| learnings |" in card
    assert "| usage |" not in card and "| report |" not in card
    ctx = world.context(world.assistant_repo, lead.issue, "assistant")
    assert lifecycle.ack(ctx, "Lead chat unavailable")["ok"]
    card = read_card(world, lead.issue)["review_card"]
    assert "| ack |" in card and "Lead chat unavailable" in card
    assert "| usage |" not in card and "| report |" not in card
    for entry, result, source in (
        (1, "reported", "https://github.com/agdelarue/splice/issues/9"),
        (2, "rejected", "Not applicable"),
    ):
        assert lifecycle.learning_outcome(ctx, entry, result, source)["ok"]
        card = read_card(world, lead.issue)["review_card"]
        assert card.count("| learning-outcome |") == entry and source in card
    learnings = next(r for r in lifecycle.observe(world.gh, lead.issue).records if r.kind == "learnings")
    assert learnings.url in card and '"entry":1' in card and '"entry":2' in card
    world.gh.comments_by_issue[lead.issue] = [c for c in retained if c.url != learnings.url]
    card = read_card(world, lead.issue)["review_card"]
    assert "| ack |" in card and "| learnings |" not in card and "| usage |" not in card


@pytest.mark.spec("REC-CARD-1", "LIFE-CARD-3")
def test_queue_and_release_rows_retain_their_recorded_subject_and_refusal(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    card = read_card(world, lead.issue)["review_card"]
    assert "| queue |" in card and f'"pr":{lead.pr}' in card and '"queued_at"' in card
    assert "| acceptance |" not in card
    world.gh.pulls[lead.pr].state = "closed"
    world.step()
    card = read_card(world, lead.issue)["review_card"]
    release = next(r for r in lifecycle.observe(world.gh, lead.issue).records if r.kind == "release")
    assert "| release |" in card and release.data["refusal"]["code"] in card
    assert release.data["refusal"]["reason"] in card and release.url in card
    assert "| acceptance |" not in card


@pytest.mark.spec("ASSIST-CARD-1")
@pytest.mark.parametrize(
    "path",
    ["splice-factory-assistant/SKILL.md", "splice-factory-assistant/references/contract-review-card.md"],
)
def test_assistant_guidance_reads_existing_cards_without_lifecycle_changes(path: str) -> None:
    text = " ".join((ROOT / "kit/.github/skills" / path).read_text().split())
    assert "assistant --issue N card" in text and "plain chat text" in text
    assert "any lane or after closure" in text
    assert "Never shelve, amend, approve or dispatch merely to obtain a card" in text
    assert "closure" in text and "learnings" in text

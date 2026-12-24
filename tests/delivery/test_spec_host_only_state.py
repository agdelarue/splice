"""Host-only private local state, review verdicts of older learnings and attested body repairs
(docs/product-specs/factory/public-records.md, docs/technical-specs/factory/private-state.md)."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
from test_learnings import ENTRY, OWNER, learnings_comment
from test_spec_private_publishers import SETTINGS, completed

from conftest import SKILLS
from delivery import digest, lifecycle, queue_step, usage
from delivery.github import Comment
from delivery.learnings import entry_digest
from delivery.private_state import PrivateState, PrivateStateError
from delivery_fakes import REPO_URL
from delivery_world import APPROVAL, ASSISTANT_LINK, LEARNING, LOCAL, World

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]

HOME_PATH = f"{LOCAL.home}/notes/plan.md"


def refusal(outcome: dict[str, Any]) -> str | None:
    return (outcome.get("refusal") or {}).get("code")


def reopen(world: World) -> PrivateState:
    """The same store opened afresh, as the next command opens it."""
    assert world.private is not None
    world.private = PrivateState(world.private.directory, inside=lambda _path: False)
    return world.private


def seed_earlier_state(world: World) -> dict[str, Any]:
    """Write the conversation copies and repair originals an earlier release kept beside its host bindings."""
    assert world.private is not None
    directory = world.private.directory
    references = json.loads((directory / "references.json").read_text())
    issue = next(iter(references.values()))["issue"]
    earlier = {
        "private:" + "1" * 32: {"issue": issue, "kind": "human-reply", "value": "Yes, ship it"},
        "private:" + "2" * 32: {"issue": issue, "kind": "answer", "value": {"quote": "Go", "route": "r"}},
        "private:" + "3" * 32: {"issue": issue, "kind": "question", "value": {"question": "Expand?"}},
        "private:" + "4" * 32: {"issue": issue, "kind": "notification", "value": "Sent privately"},
    }
    (directory / "references.json").write_text(json.dumps({**references, **earlier}))
    (directory / "usage.json").write_text(json.dumps({f"{REPO_URL}/issues/{issue}#issuecomment-1": {"issue": issue}}))
    (directory / "repair-previews.json").write_text(json.dumps({"sha256:" + "4" * 64: {"texts": {"1": "original"}}}))
    for path in directory.iterdir():
        path.chmod(0o600)
    return references


# Reduction of earlier state ---------------------------------------------------------------------------------------


@pytest.mark.spec("PSTATE-STORE-4", "PRIV-LOCAL-2", "PRIV-LOCAL-1")
def test_the_first_command_deletes_earlier_conversation_copies_and_reports_only_counts(world: World) -> None:
    lead = world.lead()
    references = seed_earlier_state(world)
    reopen(world)
    status = lead.cli("status")
    assert status["ok"] and status["private_state_reduced"] == {
        "reply": 2,
        "question": 1,
        "message": 1,
        "repair-original": 1,
    }
    text = json.dumps(status)
    assert "Yes, ship it" not in text and "Expand?" not in text and "Sent privately" not in text
    files = world.private_files()
    assert set(files["references.json"]) == set(references)  # the host bindings remain
    assert {entry["kind"] for entry in files["references.json"].values()} <= {"assistant", "lead"}
    assert files["usage.json"] and files["repair-previews.json"] == {}  # held usage detail stays
    assert files["assignments.json"]
    assert "private_state_reduced" not in lead.cli("status")  # done once


@pytest.mark.spec("PSTATE-STORE-4", "PRIV-LOCAL-2")
@pytest.mark.parametrize("blocked", ["references.json", "repair-previews.json"])
def test_a_reduction_that_cannot_delete_refuses_before_any_public_write(
    world: World, monkeypatch: pytest.MonkeyPatch, blocked: str
) -> None:
    lead = world.lead()
    seed_earlier_state(world)
    reopen(world)
    original = PrivateState._write

    def failing(self: PrivateState, name: str, data: dict[str, Any]) -> None:
        if name == blocked:
            raise PrivateStateError(f"private state file {name} did not read back intact")
        original(self, name, data)

    monkeypatch.setattr(PrivateState, "_write", failing)
    mark = len(world.gh.log)
    value = lead.cli("pause", "Needs the human to decide the scope", ASSISTANT_LINK, None, None, "intent-change")
    assert refusal(value) == "private-state-unavailable" and world.gh.log[mark:] == []
    # The next command finishes the deletion before writing anything else.
    monkeypatch.setattr(PrivateState, "_write", original)
    reopen(world)
    resumed = lead.cli("pause", "Needs the human to decide the scope", ASSISTANT_LINK, None, None, "intent-change")
    assert resumed["ok"] and resumed["private_state_reduced"]["repair-original"] == 1
    assert resumed["private_state_reduced"].get("reply", 0) == (2 if blocked == "references.json" else 0)


@pytest.mark.spec("PRIV-LOCAL-4", "PSTATE-STORE-4")
def test_an_unreadable_store_leaves_status_to_the_public_records_and_refuses_writes(world: World) -> None:
    lead = world.lead()
    seed_earlier_state(world)
    reopen(world).directory.chmod(0o755)  # readable by others: never trusted
    status = world.assistant("status", lead.issue)
    assert status["ok"] and status["state"] == "Working"
    assert status["unavailable_aids"] == ["worktree ownership", "archive route", "preview-only usage detail"]
    mark = len(world.gh.log)
    paused = lead.cli("pause", "Needs the human to decide the scope", ASSISTANT_LINK, None, None, "intent-change")
    # Without the store the Lead's ownership cannot be verified, so it writes nothing.
    assert refusal(paused) in {"private-state-unavailable", "wrong-context"} and world.gh.log[mark:] == []


# No second ledger ------------------------------------------------------------------------------------------------


@pytest.mark.spec("QUEUE-WATCH-2", "PSTATE-STORE-7", "PRIV-ASSIGN-4", "PRIV-LOCAL-5", "PRIV-LOCAL-6", "CLI-RESULT-5")
@pytest.mark.parametrize("failure", ["access", "cleanup", "readback", "assignment"])
def test_watch_stops_before_advancing_a_ready_holder(
    world: World, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    first, second = world.lead(), world.lead()
    assert first.deliver()["ok"] and second.deliver()["ok"]
    assert world.step()["ok"]
    world.gh.finish(first.pr)
    seed_earlier_state(world)
    store = reopen(world)
    mark = len(world.gh.log)
    original_read = store._read
    reads = 0

    def read(name: str, *, required: bool = False) -> dict[str, Any]:
        nonlocal reads
        if name == "references.json":
            reads += 1
            if failure == "readback" and reads == 2:
                return {"stale": True}
        if failure == "assignment" and name == "assignments.json":
            raise PrivateStateError("cannot verify assignment")
        return original_read(name, required=required)

    def deny(*args: object) -> None:
        raise PermissionError("denied")

    with monkeypatch.context() as patch:
        patch.setattr(queue_step, "local_step", lambda ctx: pytest.fail("attempted queue step"))
        patch.setattr(world, "locked", lambda: pytest.fail("attempted lock"))
        patch.setattr(store, "_read", read)
        if failure == "access":
            store.directory.chmod(0o755)
        elif failure == "cleanup":
            patch.setattr("os.replace", deny)
        stopped = second.cli("watch")
        assert refusal(stopped) == "private-state-unavailable" and "queue_step" not in stopped
        if failure == "cleanup":
            ctx = world.context(world.assistant_repo, second.issue, "assistant")
            status = second.cli("status")
            card = queue_step.run_command(ctx, "card", lambda: lifecycle.card(ctx))
            validation = world.assistant("validate", second.issue, None)
            for result in (status, card, validation):
                assert result["ok"] and result["state"] == "Merging"
                assert result["unavailable_aids"] == list(lifecycle.PRIVATE_AIDS)
                assert "private" not in result and "Yes, ship it" not in json.dumps(result)
                assert second.owner not in json.dumps(result)
            assert status["facts"]["pr"]["number"] == second.pr
            assert "proof" in card["review_card"] and validation["validated"] == status["facts"]["contract"]
    assert not [op for op, _ in world.gh.log[mark:] if op != "read"]
    assert all(world.gh.issues[lead.issue].lane == "Merging" for lead in (first, second))
    store.directory.chmod(0o700)
    reopen(world)
    if failure == "readback":
        assert first.cli("watch")["state"] == "Done"
        world.gh.finish(second.pr, "failure")
        world.step()
        status = second.cli("status")
        assert status["state"] == "Working" and "watch" not in status["allowed_commands"]
    else:
        status = second.cli("status")
        assert status["state"] == "Merging" and "watch" in status["allowed_commands"]
        assert second.cli("watch")["state"] == "Done"
        assert [detail[0] for op, detail in world.gh.log[mark:] if op == "merge"] == [first.pr, second.pr]


@pytest.mark.spec("PRIV-LOCAL-6")
def test_watch_recovery_guidance_follows_current_lane() -> None:
    guide = (SKILLS / "splice-delivery-workflow/references/lifecycle.md").read_text()
    text = " ".join(guide.split())
    assert "check `status` first" in text
    assert "return to the assigned worktree and branch" in text and "escalate" in text
    assert "without discarding the store" in text
    assert "only if `status` permits `watch` in Merging" in text and "follow the current lane" in text


@pytest.mark.spec("PRIV-LOCAL-4", "PRIV-USAGE-5", "PRIV-USAGE-6")
def test_a_fresh_clone_derives_lanes_decisions_proofs_and_measurements_from_public_records(
    profiled: World, tmp_path: Path
) -> None:
    world = profiled
    lead = world.lead()
    assert lead.deliver()["ok"] and lead.cli("watch")["state"] == lifecycle.DONE
    assert lead.close([LEARNING], "Delivered.")["ok"]
    here = world.assistant("status", lead.issue)
    ctx = world.context(world.assistant_repo, lead.issue, "assistant")
    card = lifecycle.execute(ctx, "card", lambda: lifecycle.card(ctx))["review_card"]
    records = [r["usage"] for r in world.gh.records(lead.issue) if r["kind"] == "usage"]
    exported = usage.csv_rows(records)
    # A fresh clone: an empty private store.
    world.private = PrivateState(tmp_path / "fresh-clone", inside=lambda _path: False)
    there = world.assistant("status", lead.issue)
    ctx = world.context(world.assistant_repo, lead.issue, "assistant")
    assert lifecycle.execute(ctx, "card", lambda: lifecycle.card(ctx))["review_card"] == card
    assert usage.csv_rows(records) == exported and '"model":' in card
    for key in ("state", "consistent", "allowed_commands", "facts"):
        assert there[key] == here[key], key
    # Only the archive aid differs: the route is not in this clone.
    assert "archive_chat" in here["final_action"] and "archive_by_human" in there["final_action"]


@pytest.mark.spec("PRIV-LOCAL-4", "PRIV-ASSIGN-4")
def test_a_successor_in_the_same_clone_archives_the_route_its_predecessor_recorded(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"] and lead.cli("watch")["state"] == lifecycle.DONE
    assert lead.close()["ok"]
    reopen(world)  # a successor Assistant's new session over the same clone
    status = world.assistant("status", lead.issue)
    reference = status["final_action"]["archive_chat"]
    assert status["private"]["references"][reference] == lead.owner


# Review verdicts of older learnings ---------------------------------------------------------------------------------


def legacy_learnings(world: World, entries: list[dict[str, str]]) -> tuple[int, str]:
    """A Done issue whose learnings were recorded before author review existed (no `reviewed`)."""
    lead = world.lead()
    assert lead.deliver()["ok"] and lead.cli("watch")["state"] == lifecycle.DONE
    assert lead.close([LEARNING] * len(entries))["ok"]
    comments = world.gh.comments_by_issue[lead.issue]
    for index, comment in enumerate(comments):
        record = lifecycle.parse_record(comment, lead.issue, world.gh.settings.trusted_authors)
        if record is not None and record.kind == "learnings":
            # An earlier release recorded these entries unchecked and unreviewed.
            learnings = {"event": record.data["learnings"]["event"], "entries": entries}
            comments[index] = replace(comment, body=lifecycle.format_record({**record.data, "learnings": learnings}))
            return lead.issue, comment.url
    raise AssertionError("no learnings")


def review(world: World, issue: int, url: str, entry: int, verdict: str, category: str | None = None) -> Any:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return lifecycle.execute(
        ctx, "learnings-review", lambda: lifecycle.learnings_review(ctx, url, entry, verdict, category)
    )


@pytest.mark.spec("PRIV-OUT-4", "PUBCHECK-5")
def test_one_older_entry_gets_one_verdict_bound_to_its_text(world: World) -> None:
    useful = {**LEARNING, "what": "The fake stub hid a timeout"}
    pathed = {**LEARNING, "what": "The run log was kept", "evidence": f"see {HOME_PATH}"}
    issue, url = legacy_learnings(world, [useful, {**LEARNING, "what": "Third entry"}])
    published = review(world, issue, url, 1, "publishable")
    assert published["ok"]
    (record,) = [r for r in world.gh.records(issue) if r["kind"] == "learnings-review"]
    assert record["review"] == {"learnings": url, "entry": 1, "digest": entry_digest(useful), "verdict": "publishable"}
    assert record["actor"] == "assistant" and LEARNING["fix"] not in json.dumps(record)
    assert review(world, issue, url, 1, "publishable")["changed"] is False
    # No blanket verdict: the other entries stay unreviewed.
    assert len([r for r in world.gh.records(issue) if r["kind"] == "learnings-review"]) == 1
    # An entry holding a home-directory path: publishable is refused naming field and category; withheld records.
    other, other_url = legacy_learnings(world, [useful, pathed])
    refused = review(world, other, other_url, 2, "publishable")
    assert refusal(refused) == "unsafe-content"
    assert {"field": "entries[1].evidence", "category": "local-path"} in refused["findings"]
    assert HOME_PATH not in json.dumps(refused)
    assert refusal(review(world, other, other_url, 2, "withheld")) == "invalid-learnings"  # it names its category
    withheld = review(world, other, other_url, 2, "withheld", "local-path")
    assert withheld["ok"] and world.gh.records(other)[-1]["review"]["category"] == "local-path"


def verdict_comment(source: Comment, entry: dict[str, str], verdict: str = "publishable", author: str = OWNER) -> Any:
    data = lifecycle.new_record(
        "learnings-review",
        issue=1,
        actor="assistant",
        owner=None,
        contract=json.loads(source.body.split("```json\n")[1].split("\n```")[0])["contract"],
        source=lifecycle.DONE,
        target=lifecycle.DONE,
        operation="00000000-0000-4000-8000-000000000001",
        evidence=[source.url],
        review={"learnings": source.url, "entry": 1, "digest": entry_digest(entry), "verdict": verdict},
    )
    return Comment(99, f"{source.url}-review", lifecycle.format_record(data), author, "")


@pytest.mark.spec("PRIV-OUT-5", "PUBCHECK-4")
@pytest.mark.parametrize("case", ["publishable", "edited-unsafe", "edited-prose", "outside-account"])
def test_the_digest_publishes_an_older_entry_only_under_a_trusted_verdict_for_its_current_text(case: str) -> None:
    reviewed = {**ENTRY, "what": "The stub hid a timeout in the unit suite"}
    current = {
        "publishable": reviewed,
        "edited-unsafe": {**reviewed, "evidence": "/home/alice/run.log"},
        "edited-prose": {**reviewed, "what": "The stub hid a timeout in every suite"},
        "outside-account": reviewed,
    }[case]
    source_comment = learnings_comment(1, [current], reviewed=False)
    verdict = verdict_comment(source_comment, reviewed, author="mallory" if case == "outside-account" else OWNER)
    source = completed(source_comment, verdict)
    body = digest.digest(source, SETTINGS, dry_run=True)["body"]
    link = f"([source]({source_comment.url}))"
    expected = {
        "publishable": None,
        "edited-unsafe": f"`withheld:local-path` {link}",
        "edited-prose": f"`withheld:unreviewed` {link}",
        "outside-account": f"`withheld:unreviewed` {link}",
    }[case]
    if expected is None:
        assert reviewed["what"] in body and "withheld:" not in body
    else:
        assert expected in body and current["what"] not in body and "/home/alice" not in body


# Attested body repairs --------------------------------------------------------------------------------------------


@pytest.mark.spec("CONTRACT-APPROVE-8", "REPAIR-6")
@pytest.mark.parametrize("attested_by", ["trusted", "outside", None])
def test_an_attested_repair_of_an_approved_body_needs_a_fresh_approval_not_an_amendment(
    world: World, attested_by: str | None
) -> None:
    issue = world.issue()
    world.approve(issue)
    previous = lifecycle.revision(world.gh.issues[issue].body)
    world.gh.issues[issue].body = world.gh.issues[issue].body.replace("Fixtures pass", "Fixtures pass (repaired)")
    current = lifecycle.revision(world.gh.issues[issue].body)
    if attested_by is not None:
        data = {"issue": issue, "previous": previous, "revision": current, "preview": "sha256:" + "5" * 64}
        if attested_by == "outside":
            with world.gh.acting("mallory"):
                world.gh.comment(issue, lifecycle.format_attestation(data))
        else:
            world.gh.comment(issue, lifecycle.format_attestation(data))
    status = world.assistant("status", issue)
    assert "approval-missing" in status["discrepancies"][0]
    approved = world.assistant("approve", issue, current, APPROVAL, "human", None)
    if attested_by == "trusted":
        assert status["facts"]["body"] == "repaired" and "approve" in status["allowed_commands"]
        assert approved["ok"] and approved["state"] == "Approved"
    else:
        assert "body" not in status["facts"] and refusal(approved) == "revision-mismatch"

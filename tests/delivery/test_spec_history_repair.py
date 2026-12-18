"""Authorized history repair: the private inventory and preview, consent bound to the exact preview, eligible actor,
idle and exclusive application, span replacements that keep records valid, the journal, readback verification and
the report (docs/product-specs/factory/public-records.md#authorized-history-repair,
docs/technical-specs/factory/private-state.md#repair-tool). Repairs run on 0.36.0's own synthetic records."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
from test_private_records import LeaseRef

from conftest import ENTRY
from delivery import lifecycle, publication, queue_step, repair
from delivery.github import Comment, Lease, UnavailableError
from delivery.private_state import PrivateStateError
from delivery_fakes import OWNER_LOGIN, REPO_URL
from delivery_world import APPROVAL, DECIDE, LOCAL, Lead, World, contract_body, previous_release

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]

CHAT = "agent-host-session://human/decision"
OTHER_REPOSITORY = "https://github.com/other-owner/other-repo/issues/9"
# The private values 0.36.0 recorded publicly, which no preview or report may repeat.
EARLIER = ("/repo.worktrees", "agent-host-session", "Expand the scope?", "Stay inside the scope.", "cached_input")


class FakeSource:
    """This repository's bodies and conversation comments on the fake GitHub, as `gh` reads and edits them."""

    def __init__(self, world: World) -> None:
        self.gh = world.gh
        self.locked: set[int] = set()
        self.history: dict[int, tuple[str, ...]] = {}
        self.refs: dict[int, list[str]] = {}
        self.writes: list[str] = []
        self.on_write: Callable[[repair.Text, str], str] = lambda _text, body: body
        self.on_read: Callable[[repair.Text], None] = lambda _text: None

    @staticmethod
    def body_id(number: int) -> int:
        return 900_000 + number

    def texts(self) -> list[repair.Text]:
        found = []
        for number, issue in self.gh.issues.items():
            common = {"labels": frozenset(issue.labels), "state": issue.state}
            found.append(
                repair.Text(
                    f"issue:{number}",
                    self.body_id(number),
                    f"{REPO_URL}/issues/{number}",
                    number,
                    issue.body,
                    OWNER_LOGIN,
                    history=self.history.get(self.body_id(number), ()),
                    **common,
                )
            )
            for comment in self.gh.comments_by_issue.get(number, []):
                found.append(
                    repair.Text(
                        f"comment:{comment.id}",
                        comment.id,
                        comment.url,
                        number,
                        comment.body,
                        comment.author,
                        comment.created_at,
                        history=self.history.get(comment.id, ()),
                        **common,
                    )
                )
        return found

    def _comments(self, text: repair.Text) -> list[Comment]:
        return self.gh.comments_by_issue[text.issue]

    def read(self, text: repair.Text) -> str:
        self.on_read(text)
        if text.is_body:
            return self.gh.issues[text.issue].body
        return next(c.body for c in self._comments(text) if c.id == text.id)

    def write(self, text: repair.Text, body: str) -> None:
        self.writes.append(text.key)
        body = self.on_write(text, body)
        if text.is_body:
            self.gh.issues[text.issue].body = body
            return
        comments = self._comments(text)
        index = next(i for i, c in enumerate(comments) if c.id == text.id)
        comments[index] = replace(comments[index], body=body)

    def can_edit(self, text: repair.Text) -> bool:
        return text.id not in self.locked

    def references(self, issue: int) -> list[str]:
        return self.refs.get(issue, [])

    def viewer(self) -> str:
        return self.gh.login


class Harness:
    """One clone running repair over a world, holding the queue lease on a shared lease ref with a fake clock."""

    def __init__(self, world: World, source: FakeSource | None = None, ref: LeaseRef | None = None) -> None:
        self.world = world
        self.source = source or FakeSource(world)
        self.ref = ref or LeaseRef()
        self.clock = [1000.0]
        assert world.private is not None
        self.run = repair.Repair(
            self.source, world.gh, world.private, LOCAL, self.lock, now=lambda: self.clock[0], leased=self.ref.lease
        )

    def tick(self, seconds: float) -> None:
        self.clock[0] += seconds

    def lock(self) -> Any:
        return queue_step.github_lease(
            self.ref, "lease_" + "1" * 32, now=lambda: self.clock[0], sleep=self.tick, renew_every=1e9
        )  # type: ignore[arg-type]

    def preview(self, decisions: dict[int, str] | None = None) -> dict[str, Any]:
        return self.run.preview(decisions)

    def apply(self, value: str) -> dict[str, Any]:
        try:
            return self.run.apply(value)
        except lifecycle.RefusalError as refusal:
            return {"ok": False, "refusal": {"code": refusal.code, "reason": refusal.reason}}


def bodies(world: World) -> dict[str, str]:
    found = {f"issue:{n}": issue.body for n, issue in world.gh.issues.items()}
    for comments in world.gh.comments_by_issue.values():
        found.update({f"comment:{c.id}": c.body for c in comments})
    return found


def first_edited(preview: dict[str, Any]) -> dict[str, Any]:
    """The item apply edits first in a one-issue preview: the newest."""
    return max(items(preview, "current"), key=lambda item: item["id"])


def items(preview: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    return [item for item in preview["private"]["inventory"] if kind is None or item["kind"] == kind]


def item_for(preview: dict[str, Any], url: str, kind: str = "current") -> dict[str, Any]:
    return next(item for item in items(preview, kind) if item["url"] == url)


def leaks(value: Any) -> list[str]:
    text = value if isinstance(value, str) else json.dumps(value)
    return [marker for marker in EARLIER if marker in text]


def derived(world: World, issue: int) -> str:
    texts = [t for t in FakeSource(world).texts() if t.issue == issue]
    return repair.derivation(world.gh.settings, repair._issue_of(texts), repair._comments(texts))


def record_comments(world: World, issue: int) -> list[Comment]:
    return [c for c in world.gh.comments_by_issue[issue] if c.body.startswith(lifecycle.MARKER)]


def add_record(world: World, issue: int, data: dict[str, Any]) -> Comment:
    return world.gh.comment(issue, lifecycle.format_record(data))


def edit_comment(world: World, issue: int, comment_id: int, change: Callable[[str], str]) -> None:
    comments = world.gh.comments_by_issue[issue]
    index = next(i for i, c in enumerate(comments) if c.id == comment_id)
    comments[index] = replace(comments[index], body=change(comments[index].body))


def to_earlier_shape(world: World, issue: int, paths: dict[str, str]) -> None:
    """Rewrite this release's records as 0.36.0 recorded them: each assignment owner as its `<path>#<branch>`."""
    for comment in record_comments(world, issue):
        data = json.loads(comment.body.split("```json\n", 1)[1].rsplit("\n```", 1)[0])
        owner = data.get("owner")
        if owner in paths:
            data["owner"] = paths[owner]
            if data["kind"] == "acknowledgement":
                worktree, branch = paths[owner].split("#")
                data["acknowledgement"]["binding"] = {"branch": branch, "worktree": worktree}
        edit_comment(world, issue, comment.id, lambda _body, d=data: lifecycle.format_record(d))


@pytest.fixture
def done(tmp_path: Path) -> Iterator[tuple[World, Lead]]:
    yield previous_release(tmp_path, "done")


# Preview ------------------------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-2", "REPAIR-1")
def test_the_preview_inventories_privately_and_writes_nothing(done: tuple[World, Lead]) -> None:
    world, lead = done
    harness = Harness(world)
    before, writes = bodies(world), len(world.gh.log)
    preview = harness.preview()
    assert preview["ok"] and re.fullmatch(r"sha256:[0-9a-f]{64}", preview["preview"]) and not preview["applied"]
    assert bodies(world) == before and len(world.gh.log) == writes and harness.source.writes == []
    current = items(preview, "current")
    records = record_comments(world, lead.issue)
    assert {item["url"] for item in current} >= {c.url for c in records if "/repo.worktrees" in c.body}
    for item in preview["private"]["inventory"]:
        assert set(item) == {"url", "id", "kind", "categories", "disposition", "original", "replacement"}
        assert item["kind"] in repair.KINDS and item["disposition"] in repair.DISPOSITIONS
    start = next(item for item in current if "/repo.worktrees" in bodies(world)[f"comment:{item['id']}"])
    assert {"local-path"} <= set(start["categories"]) and start["disposition"] == "replace"
    assert start["original"] == repair.digest(bodies(world)[f"comment:{start['id']}"])
    # The digest binds the canonical list of items in comment-id order; the printed result names no original value.
    assert preview["preview"] == repair.preview_digest(preview["private"]["inventory"])
    assert [i["id"] for i in current] == sorted(i["id"] for i in current)
    assert leaks(preview) == [] and publication.result_findings(preview, LOCAL) == []
    public = {key: value for key, value in preview.items() if key != "private"}
    assert "url" not in json.dumps(public) and public["counts"]["current"] == len(current)
    assert world.private is not None
    stored = world.private.preview(preview["preview"])
    assert (
        stored is not None
        and stored["texts"][f"comment:{start['id']}"]["body"] == bodies(world)[f"comment:{start['id']}"]
    )


@pytest.mark.spec("PRIV-REPAIR-3")
def test_edit_history_and_copies_elsewhere_are_reported_not_edited(done: tuple[World, Lead]) -> None:
    world, lead = done
    comment = world.gh.comment(lead.issue, f"Earlier context: {CHAT}")
    usage = next(c for c in record_comments(world, lead.issue) if '"kind":"usage"' in c.body)
    orphan = world.gh.comment(lead.issue, re.sub(r'"owner":"[^"]*"', '"owner":"/elsewhere/x#agents/x"', usage.body))
    source = FakeSource(world)
    source.history[comment.id] = (f"First draft citing {CHAT}",)
    source.refs[lead.issue] = [OTHER_REPOSITORY]
    harness = Harness(world, source)
    preview = harness.preview()
    assert item_for(preview, comment.url)["categories"] == ["chat-route"]
    history = item_for(preview, comment.url, "history")
    assert history["disposition"] == "report" and history["replacement"] is None
    unreachable = item_for(preview, OTHER_REPOSITORY, "unreachable")
    assert unreachable["disposition"] == "report"
    # An earlier owner no start checkpoint names has no deterministic replacement: a human decides.
    ambiguous = item_for(preview, orphan.url, "ambiguous")
    assert ambiguous["disposition"] == "report" and ambiguous["replacement"] is None
    applied = harness.apply(preview["preview"])
    assert applied["ok"], applied
    assert bodies(world)[f"comment:{comment.id}"] == "Earlier context: withheld:chat-route"
    assert (
        bodies(world)[f"comment:{orphan.id}"] == orphan.body and orphan.url in applied["private"]["report"]["ambiguous"]
    )
    report = applied["private"]["report"]
    assert comment.url in report["history"] and OTHER_REPOSITORY in report["unreachable"]
    assert OTHER_REPOSITORY not in source.writes and all(
        key.startswith(("issue:", "comment:")) for key in source.writes
    )


# Actor, idleness and exclusivity -------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-4")
def test_an_item_the_login_cannot_edit_is_refused_and_left_unchanged(done: tuple[World, Lead]) -> None:
    world, lead = done
    with world.gh.acting("someone-else"):
        theirs = world.gh.comment(lead.issue, f"My notes: {CHAT}")
    source = FakeSource(world)
    source.locked.add(theirs.id)
    harness = Harness(world, source)
    preview = harness.preview()
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["private"]["report"]["refused"] == [theirs.url], applied
    assert bodies(world)[f"comment:{theirs.id}"] == f"My notes: {CHAT}"
    assert applied["counts"]["repaired"] == len(items(preview, "current")) - 1


@pytest.mark.spec("PRIV-REPAIR-4")
def test_an_untrusted_login_has_every_item_refused(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    before = bodies(world)
    world.gh.login = "someone-else"
    applied = harness.apply(preview["preview"])
    assert applied["refusal"]["code"] == "untrusted-author" and not applied["ok"]
    assert applied["private"]["report"]["refused"] == [item["url"] for item in items(preview, "current")]
    assert bodies(world) == before and harness.source.writes == []


@pytest.mark.spec("PRIV-REPAIR-5")
@pytest.mark.parametrize("activity", ["Working", "reserved", "lease"])
def test_repair_applies_only_while_idle(done: tuple[World, Lead], activity: str) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    if activity == "Working":
        busy = world.lead()
    elif activity == "reserved":
        busy_issue = world.issue()
        world.approve(busy_issue)
        assert world.assistant("dispatch", busy_issue)["ok"]
    else:
        harness.ref.current = Lease("f" * 40, "lease_" + "2" * 32, harness.clock[0] + 600)
    before = bodies(world)
    refused = harness.apply(preview["preview"])
    assert refused["refusal"]["code"] == repair.NOT_IDLE, refused
    if activity == "Working":
        assert f"#{busy.issue}" in refused["refusal"]["reason"]
    elif activity == "reserved":
        assert f"#{busy_issue}" in refused["refusal"]["reason"]
    else:
        assert "the queue lease" in refused["refusal"]["reason"]
    assert bodies(world) == before and harness.source.writes == []


@pytest.mark.spec("PRIV-REPAIR-10")
def test_one_repair_at_a_time_under_the_queue_lease(done: tuple[World, Lead], tmp_path: Path) -> None:
    world, _lead = done
    first = Harness(world)
    preview = first.preview()
    second = Harness(world, ref=first.ref)
    seen: list[Any] = []

    def during(_text: repair.Text, body: str) -> str:
        if not seen:
            seen.append(second.apply(preview["preview"]))
            with pytest.raises(UnavailableError):
                with queue_step.github_lease(
                    first.ref, "lease_" + "3" * 32, now=lambda: first.clock[0], sleep=first.tick
                ):  # type: ignore[arg-type]
                    pytest.fail("a queue step never interleaves with a repair's edits")
            seen.append(list(first.source.writes))
        return body

    first.source.on_write = during
    applied = first.apply(preview["preview"])
    assert applied["ok"], applied
    assert seen[0]["refusal"]["code"] == repair.NOT_IDLE and "the queue lease" in seen[0]["refusal"]["reason"]
    assert len(seen[1]) == 1  # the second repair and the queue step edited nothing
    assert first.ref.current is None and first.ref.holders == ["lease_" + "1" * 32]


# Consent bound to the exact preview ----------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-6", "REPAIR-1")
def test_an_item_changed_after_the_preview_is_stale_and_the_others_repaired(done: tuple[World, Lead]) -> None:
    world, lead = done
    harness = Harness(world)
    preview = harness.preview()
    changed = items(preview, "current")[0]
    edit_comment(world, lead.issue, changed["id"], lambda body: body.replace('"schema":1', '"schema": 1'))
    after_edit = bodies(world)[f"comment:{changed['id']}"]
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["private"]["report"]["stale"] == [changed["url"]], applied
    assert bodies(world)[f"comment:{changed['id']}"] == after_edit
    assert applied["counts"]["repaired"] == len(items(preview, "current")) - 1


@pytest.mark.spec("PRIV-REPAIR-6", "REPAIR-1")
def test_an_item_whose_replacement_changed_after_the_preview_is_stale(
    done: tuple[World, Lead], monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    quoted = [item for item in items(preview, "current") if "raw-reply" in item["categories"]]
    assert quoted
    monkeypatch.setattr(repair, "REPLY", "withheld:a-later-release-reply")  # a later release proposes otherwise
    before = bodies(world)
    applied = harness.apply(preview["preview"])
    assert sorted(applied["private"]["report"]["stale"]) == sorted(item["url"] for item in quoted)
    assert all(bodies(world)[f"comment:{item['id']}"] == before[f"comment:{item['id']}"] for item in quoted)


@pytest.mark.spec("PRIV-REPAIR-6", "REPAIR-1")
def test_apply_needs_the_digest_of_a_stored_preview(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    harness.preview()
    before = bodies(world)
    unknown = harness.apply("sha256:" + "0" * 64)
    assert unknown["refusal"]["code"] == repair.STALE and bodies(world) == before
    missing = subprocess.run(["python3", str(ENTRY), "repair", "--apply"], capture_output=True, text=True, check=False)
    assert missing.returncode == 2 and "--apply requires --preview DIGEST" in missing.stderr
    assert harness.source.writes == []


# Repairs keep the record ---------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-7", "REPAIR-2", "PRIV-REPAIR-13")
def test_a_repaired_closed_delivery_derives_the_same_state(done: tuple[World, Lead]) -> None:
    world, lead = done
    observed = lifecycle.observe(world.gh, lead.issue)
    before = {
        "derived": derived(world, lead.issue),
        "status": world.assistant("status", lead.issue)["facts"],
        "urls": [c.url for c in world.gh.comments_by_issue[lead.issue]],
        "owners": [r.data["owner"] for r in observed.records],
        "subjects": [r.data["subject"] for r in observed.records],
        "usage": [r.data["usage"]["credits_used"] for r in observed.records if r.kind == "usage"],
        "revisions": [r.contract for r in observed.records],
    }
    harness = Harness(world)
    harness.source.refs[lead.issue] = [OTHER_REPOSITORY]
    preview = harness.preview()
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["counts"]["repaired"] == len(items(preview, "current")), applied
    repaired = lifecycle.observe(world.gh, lead.issue)
    assert repaired.malformed == []
    assert derived(world, lead.issue) == before["derived"]
    assert world.assistant("status", lead.issue)["facts"] == before["status"]
    assert [c.url for c in world.gh.comments_by_issue[lead.issue]] == before["urls"]
    assert [r.data["owner"] for r in repaired.records] == before["owners"]
    assert [r.data["subject"] for r in repaired.records] == before["subjects"]
    assert [r.data["usage"]["credits_used"] for r in repaired.records if r.kind == "usage"] == before["usage"]
    assert [r.contract for r in repaired.records] == before["revisions"]
    text = "\n".join(c.body for c in world.gh.comments_by_issue[lead.issue])
    assert leaks(text) == [] and "withheld:raw-reply" in text and "legacy:" in text
    for comment in record_comments(world, lead.issue):
        record = lifecycle.parse_record(comment, lead.issue, world.gh.settings.trusted_authors)
        assert record is not None
        found = publication.findings(record.data, LOCAL)
        assert {item["category"] for item in found} <= {"usage-detail"}
    # The report names what remains and claims no erasure.
    assert OTHER_REPOSITORY in applied["private"]["report"]["unreachable"]
    assert applied["private"]["report"]["history"] and "may still hold the original values" in applied["statement"]
    assert "erased" not in applied["statement"] and leaks(applied) == []


def two_ownerships(world: World, same_worktree: bool) -> tuple[int, list[int], str, str]:
    """Owner A started, was shelved, and owner B started and delivered, all rewritten in 0.36.0's owner shape;
    returns the issue, the two starts' ids and both path owners."""
    first = world.lead()
    issue = first.issue
    assert first.run("pause", "Scope question", None, None, None, "boundary-expansion", "Expand the scope?")["ok"]
    assert world.assistant("shelve", issue, "Reassign it")["ok"]
    world.approve(issue)
    second = world.dispatch(issue, "agents/issue-second", "agent-host-session://lead/second")
    assert second.run("start")["ok"]
    assert second.deliver()["ok"] and second.cli("watch")["state"] == lifecycle.DONE
    a = f"/repo.worktrees/issue-{issue}#agents/issue-{issue}"
    b = a if same_worktree else "/repo.worktrees/issue-second#agents/issue-second"
    owners = [r.data["owner"] for r in lifecycle.observe(world.gh, issue).records if r.kind == "acknowledgement"]
    to_earlier_shape(world, issue, {owners[0]: a, owners[1]: b})
    starts = [r.id for r in lifecycle.observe(world.gh, issue).records if r.kind == "acknowledgement"]
    return issue, starts, a, b


@pytest.mark.spec("REPAIR-2")
def test_two_starts_from_the_same_worktree_keep_their_own_start_ids(world: World) -> None:
    issue, starts, path, _same = two_ownerships(world, same_worktree=True)
    before = derived(world, issue)
    harness = Harness(world)
    applied = harness.apply(harness.preview()["preview"])
    assert applied["ok"], applied
    records = lifecycle.observe(world.gh, issue).records
    owners = [(r.id, r.data["owner"]) for r in records if r.data["owner"]]
    shelve = next(r.id for r in records if r.kind == "shelve")
    assert all(owner == f"legacy:{starts[0]}" for rid, owner in owners if starts[0] <= rid < starts[1])
    assert all(owner == f"legacy:{starts[1]}" for rid, owner in owners if rid >= starts[1])
    assert shelve < starts[1] and derived(world, issue) == before
    assert path not in "\n".join(c.body for c in world.gh.comments_by_issue[issue])


@pytest.mark.spec("REPAIR-2")
def test_a_late_record_of_a_superseded_owner_stays_inert(world: World) -> None:
    issue, starts, a, _b = two_ownerships(world, same_worktree=False)
    observed = lifecycle.observe(world.gh, issue)
    acceptance = observed.latest("acceptance")
    assert acceptance is not None
    late = lifecycle.new_record(
        "report", issue=issue, actor="lead", owner=a, contract=observed.revision, source="Done", target="Done",
        operation=world.new_id(), evidence=[acceptance.url],
        report={
            "event": acceptance.url, "flag": "completion-unreported", "assistant": "agent-host-session://assistant",
            "content": {"summary": "A late report of the earlier Lead."},
        },
    )  # fmt: skip
    late_comment = add_record(world, issue, late)
    before = derived(world, issue)
    flags = [(flag, event.url) for flag, event in lifecycle.observe(world.gh, issue).unreported]
    assert ("completion-unreported", acceptance.url) in flags  # the late report does not settle B's completion
    harness = Harness(world)
    assert harness.apply(harness.preview()["preview"])["ok"]
    record = lifecycle.parse_record(
        next(c for c in world.gh.comments_by_issue[issue] if c.id == late_comment.id),
        issue,
        world.gh.settings.trusted_authors,
    )
    assert record is not None and record.data["owner"] == f"legacy:{starts[0]}"
    assert derived(world, issue) == before
    assert [(flag, event.url) for flag, event in lifecycle.observe(world.gh, issue).unreported] == flags


@pytest.mark.spec("PRIV-REPAIR-8")
def test_a_repaired_open_contract_needs_a_fresh_approval(world: World) -> None:
    issue = world.issue(contract_body(references=f"The maintainer's direction: {CHAT}"))
    revision = lifecycle.revision(world.gh.issues[issue].body)
    # The contract predates the publication check: its approval is recorded as an earlier release did.
    approval = lifecycle.new_record(
        "approval", issue=issue, actor="assistant", owner=None, contract=revision, source="Draft", target="Approved",
        operation=world.new_id(),
        approval={"revision": revision, "decision": "approved", "source": APPROVAL, "authority": "human",
                  "delegation": None},
        classification={"kind": "afk-deliver"},
    )  # fmt: skip
    add_record(world, issue, approval)
    world.gh.set_lane(issue, lifecycle.APPROVED)
    assert lifecycle.observe(world.gh, issue).approved(revision) is not None
    harness = Harness(world)
    applied = harness.apply(harness.preview()["preview"])
    assert applied["ok"] and applied["reapproval"] == [f"#{issue}"], applied
    body = world.gh.issues[issue].body
    assert CHAT not in body and "withheld:chat-route" in body
    observed = lifecycle.observe(world.gh, issue)
    assert observed.revision != revision and observed.approved(observed.revision) is None
    dispatch = world.assistant("dispatch", issue)
    assert not dispatch["ok"], dispatch


@pytest.mark.spec("PRIV-REPAIR-9")
def test_a_decision_record_and_its_copy_need_their_own_disposition(world: World) -> None:
    lead = world.lead(DECIDE)
    assert lead.complete()["ok"]
    acceptance = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    assert acceptance is not None
    decision_url = acceptance.data["decision_record"]["url"]
    decision = next(c for c in world.gh.comments_by_issue[lead.issue] if c.url == decision_url)
    edit_comment(world, lead.issue, decision.id, lambda body: body + f"\nAgreed in {CHAT}\n")
    edit_comment(world, lead.issue, acceptance.id, lambda body: body.replace("synthetic.", f"synthetic. {CHAT}", 1))
    harness = Harness(world)
    preview = harness.preview()
    decided = {item["url"]: item for item in items(preview, "current") if item["disposition"] == "decide"}
    assert set(decided) == {decision_url, acceptance.url}
    before = bodies(world)
    applied = harness.apply(preview["preview"])
    assert sorted(applied["private"]["report"]["undecided"]) == sorted(decided)
    assert all(before[f"comment:{item['id']}"] == bodies(world)[f"comment:{item['id']}"] for item in decided.values())
    chosen = harness.preview({decision.id: "replace"})
    assert chosen["preview"] != preview["preview"]
    assert item_for(chosen, decision_url)["disposition"] == "replace"
    assert item_for(chosen, acceptance.url)["disposition"] == "decide"
    assert harness.apply(chosen["preview"])["ok"]
    assert CHAT not in bodies(world)[f"comment:{decision.id}"]
    assert CHAT in bodies(world)[f"comment:{acceptance.id}"]


@pytest.mark.spec("PRIV-REPAIR-9")
def test_a_digest_copy_is_its_own_item(done: tuple[World, Lead]) -> None:
    world, lead = done
    path = "/home/tester/notes/log.txt"
    learnings = next(c for c in record_comments(world, lead.issue) if '"kind":"learnings"' in c.body)
    edit_comment(
        world, lead.issue, learnings.id, lambda body: body.replace("The unit suite", f"{path}: the unit suite")
    )
    label = world.gh.settings.config["labels"]["learningsDigest"]
    digest_issue = world.gh.add_issue(
        "Learnings digest", f"- {path}: the unit suite waited on a stub\n", labels={label}
    )
    harness = Harness(world)
    preview = harness.preview()
    source = item_for(preview, learnings.url)
    copy = item_for(preview, f"{REPO_URL}/issues/{digest_issue}")
    assert source["disposition"] == "replace" and copy["disposition"] == "decide" and source["id"] != copy["id"]
    assert harness.apply(preview["preview"])["ok"]
    assert path not in bodies(world)[f"comment:{learnings.id}"]
    assert world.gh.issues[digest_issue].body.startswith(f"- {path}")


# Verification, the journal and resumption ----------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-11")
def test_a_readback_that_differs_stops_the_repair(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    harness.source.on_write = lambda _text, body: body + "\n"
    applied = harness.apply(preview["preview"])
    first = first_edited(preview)
    assert applied["refusal"]["code"] == "state-unavailable" and not applied["ok"], applied
    assert applied["private"]["report"]["stopped"] == [first["url"]] and len(harness.source.writes) == 1
    assert applied["counts"]["repaired"] == 0


@pytest.mark.spec("PRIV-REPAIR-12", "REPAIR-3")
def test_an_interrupted_repair_resumes_and_a_repeat_changes_nothing(done: tuple[World, Lead]) -> None:
    world, _lead = done
    before = derived(world, _lead.issue)
    harness = Harness(world)
    preview = harness.preview()
    current = items(preview, "current")
    half = len(current) // 2

    def crash(_text: repair.Text, body: str) -> str:
        if len(harness.source.writes) > half:
            raise RuntimeError("interrupted")
        return body

    harness.source.on_write = crash
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    harness.ref.current = None  # the interrupted holder's lease expired
    edited = dict(bodies(world))
    done_half = [item for item in current if repair.digest(edited[f"comment:{item['id']}"]) == item["replacement"]]
    assert len(done_half) == half
    # Edited newest first, the start checkpoint last: owners stay equal at any stopping point.
    assert derived(world, _lead.issue) == before
    harness.source.on_write, harness.source.writes = (lambda _text, body: body), []
    resumed = harness.apply(preview["preview"])
    assert resumed["ok"], resumed
    report = resumed["private"]["report"]
    assert sorted(report["verified"]) == sorted(item["url"] for item in done_half)
    assert len(report["repaired"]) == len(current) - half
    assert all(bodies(world)[f"comment:{item['id']}"] == edited[f"comment:{item['id']}"] for item in done_half)
    repeated = harness.apply(preview["preview"])
    assert repeated["ok"] and repeated["counts"]["repaired"] == 0
    assert repeated["counts"]["verified"] == len(current) and len(harness.source.writes) == len(current) - half


@pytest.mark.spec("REPAIR-3")
def test_a_crash_between_edit_and_readback_is_verified_on_the_next_run(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    first = first_edited(preview)

    def lost(_text: repair.Text) -> None:
        raise RuntimeError("crashed before the readback")

    harness.source.on_read = lost
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    assert world.private is not None
    key = f"comment:{first['id']}"
    assert world.private.journaled(preview["preview"]) == {key: ["intent"]}
    harness.ref.current = None
    harness.source.on_read = lambda _text: None
    resumed = harness.apply(preview["preview"])
    assert first["url"] in resumed["private"]["report"]["verified"]
    assert harness.source.writes.count(key) == 1
    assert world.private.journaled(preview["preview"])[key] == ["intent", "verified"]


@pytest.mark.spec("REPAIR-3")
def test_an_interrupted_item_changed_externally_is_stale(done: tuple[World, Lead]) -> None:
    world, lead = done
    harness = Harness(world)
    preview = harness.preview()
    first = first_edited(preview)

    def lost(_text: repair.Text) -> None:
        raise RuntimeError("crashed before the readback")

    harness.source.on_read = lost
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    edit_comment(world, lead.issue, first["id"], lambda body: body.replace('"schema":1', '"schema": 1'))
    changed = bodies(world)[f"comment:{first['id']}"]
    harness.ref.current = None
    harness.source.on_read = lambda _text: None
    resumed = harness.apply(preview["preview"])
    assert resumed["private"]["report"]["stale"] == [first["url"]]
    assert bodies(world)[f"comment:{first['id']}"] == changed


@pytest.mark.spec("REPAIR-3")
def test_an_unwritable_journal_stops_before_any_edit(done: tuple[World, Lead], monkeypatch: pytest.MonkeyPatch) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    before = bodies(world)

    def unwritable(*_args: Any) -> None:
        raise PrivateStateError("the private state is unavailable")

    assert world.private is not None
    monkeypatch.setattr(world.private, "journal", unwritable)
    applied = harness.apply(preview["preview"])
    assert applied["refusal"]["code"] == "private-state-unavailable" and not applied["ok"]
    assert harness.source.writes == [] and bodies(world) == before


# Git history ---------------------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-14")
def test_a_path_in_an_old_commit_is_reported_and_history_is_untouched(done: tuple[World, Lead], repo: Path) -> None:
    from conftest import run_git

    world, _lead = done
    (repo / "notes.md").write_text(f"Logs are under {LOCAL.home}/logs\n")
    run_git(repo, "add", "notes.md")
    run_git(repo, "commit", "-qm", "Add notes")
    run_git(repo, "commit", "-qm", f"Release notes: see {LOCAL.home}/release.txt", "--allow-empty")
    (repo / "notes.md").write_text("Logs are in the CI run.\n")
    run_git(repo, "commit", "-qam", "Remove the path")
    refs = run_git(repo, "for-each-ref", "--format=%(refname) %(objectname)")
    shas = run_git(repo, "log", "--all", "--format=%H").split()
    subjects = dict(line.split("\t", 1) for line in run_git(repo, "log", "--all", "--format=%H%x09%s").splitlines())
    expected = {sha for sha, subject in subjects.items() if subject.startswith(("Add notes", "Release", "Remove"))}
    committed = repair.committed_findings(repo, LOCAL)
    assert {finding.sha for finding in committed} == expected
    harness = Harness(world)
    harness.run.committed = lambda: committed
    preview = harness.preview()
    reported = items(preview, "committed")
    assert {item["id"] for item in reported} == expected
    assert all(item["disposition"] == "report" and item["url"].endswith(item["id"]) for item in reported)
    applied = harness.apply(preview["preview"])
    assert sorted(applied["private"]["report"]["committed"]) == sorted(item["url"] for item in reported)
    assert run_git(repo, "for-each-ref", "--format=%(refname) %(objectname)") == refs
    assert run_git(repo, "log", "--all", "--format=%H").split() == shas


class ScriptedGh:
    """`gh api` and GraphQL answers for one repository, recording what is sent."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, Any, str | None]] = []
        base = "https://github.com/o/r"
        self.issues = [
            {
                "number": 1,
                "id": 71,
                "node_id": "I_1",
                "html_url": f"{base}/issues/1",
                "body": f"See {CHAT}",
                "user": {"login": "o"},
                "labels": [{"name": "agent-ready"}],
                "state": "closed",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-02T00:00:00Z",
            },
            {
                "number": 2,
                "id": 72,
                "node_id": "PR_2",
                "html_url": f"{base}/pull/2",
                "body": None,
                "user": {"login": "o"},
                "labels": [],
                "state": "open",
                "pull_request": {},
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
            },
        ]
        self.comments = [
            {"id": 11, "node_id": "IC_11", "html_url": f"{base}/issues/1#issuecomment-11", "body": "Done.",
             "issue_url": "https://api.github.com/repos/o/r/issues/1", "user": {"login": "o"},
             "created_at": "2026-01-03T00:00:00Z", "updated_at": "2026-01-03T00:00:00Z"},
        ]  # fmt: skip

    def api(self, path: str, data: Any = None, *, method: str | None = None) -> Any:
        self.sent.append((path, data, method))
        if path == "repos/o/r/issues?state=all&per_page=100&page=1":
            return self.issues
        if path == "repos/o/r/issues/comments?per_page=100&page=1":
            return self.comments
        if path == "repos/o/r/issues/1/timeline?per_page=100&page=1":
            elsewhere = {"html_url": OTHER_REPOSITORY, "repository": {"full_name": "other-owner/other-repo"}}
            here = {"html_url": "https://github.com/o/r/issues/5", "repository": {"full_name": "o/r"}}
            return [
                {"event": "cross-referenced", "source": {"issue": elsewhere}},
                {"event": "cross-referenced", "source": {"issue": here}},
                {"event": "labeled"},
            ]
        if path == "repos/o/r/issues/comments/11":
            return {"body": "Done.", "node_id": "IC_11"}
        raise AssertionError(path)

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.sent.append(("graphql", variables, None))
        if "userContentEdits" in query:
            return {"node": {"userContentEdits": {"nodes": [{"diff": f"Draft citing {CHAT}"}]}}}
        assert "IssueComment" in query and variables == {"id": "IC_11"}
        return {"node": {"viewerCanUpdate": True}}

    def viewer(self) -> str:
        return "o"


@pytest.mark.spec("PRIV-REPAIR-2")
def test_the_inventory_reads_bodies_comments_history_and_cross_references_with_gh() -> None:
    gh = ScriptedGh()
    source = repair.GhSource(gh, "o/r")
    texts = {text.key: text for text in source.texts()}
    assert set(texts) == {"issue:1", "issue:2", "comment:11"}
    assert texts["issue:1"].history == (f"Draft citing {CHAT}",) and texts["issue:1"].state == "closed"
    assert texts["issue:2"].pull and texts["issue:2"].body == "" and texts["issue:2"].history == ()
    comment = texts["comment:11"]
    assert comment.issue == 1 and comment.labels == frozenset({"agent-ready"}) and not comment.is_body
    assert source.references(1) == [OTHER_REPOSITORY]
    assert source.can_edit(comment) and source.read(comment) == "Done."
    source.write(comment, "Done, repaired.")
    assert gh.sent[-1] == ("repos/o/r/issues/comments/11", {"body": "Done, repaired."}, "PATCH")
    assert all(method in (None, "PATCH") for _path, _data, method in gh.sent)


# The Factory Assistant runs it ----------------------------------------------------------------------------------------

GUIDANCE = "kit/.github/skills/splice-factory-assistant/references/history-repair.md"


def text(path: str) -> str:
    from conftest import ROOT

    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


@pytest.mark.spec("ASSIST-REPAIR-1")
def test_the_assistant_previews_and_walks_the_human_through_the_inventory() -> None:
    guidance = text(GUIDANCE)
    for phrase in (
        "You run it as a one-time maintenance step, never a Lead",
        "and never the human by hand",
        "From the primary checkout run `python3 .github/skills/splice-cli/scripts/splice.py repair`",
        "Show the human the inventory in this chat, never in a public record.",
        "Record their dispositions with `splice.py repair --decide ID=replace` or `--decide ID=keep`",
    ):
        assert phrase in guidance, phrase
    assert "[history repair](references/history-repair.md), run yourself" in text(
        "kit/.github/skills/splice-factory-assistant/SKILL.md"
    )
    assert "run `splice.py repair` yourself only when the human asks" in text(
        "kit/.github/agents/splice-factory-assistant.agent.md"
    )
    row = next(
        line for line in text("docs/technical-specs/factory/command-line.md").split("| `") if "repair" in line[:8]
    )
    assert "Factory Assistant, once, on the human's go for the exact preview" in row
    assert "Factory Assistant only, once, when the human asks" in text("kit/.github/skills/splice-cli/SKILL.md")
    assert "apart from the one-time history repair it runs on the human's go" in text(
        "kit/.github/instructions/splice.instructions.md"
    )


@pytest.mark.spec("ASSIST-REPAIR-1")
def test_only_a_go_for_the_exact_digest_applies(done: tuple[World, Lead]) -> None:
    guidance = text(GUIDANCE)
    assert "Ask for the human's go naming the final preview's digest, then run" in guidance
    assert (
        "A go for an earlier or different preview is no go for this one; after any new preview, ask again." in guidance
    )
    world, _lead = done
    harness = Harness(world)
    first = harness.preview()
    kept = harness.preview({items(first, "current")[0]["id"]: "keep"})
    assert kept["preview"] != first["preview"]  # each disposition the human states is a different preview


@pytest.mark.spec("ASSIST-REPAIR-1", "PRIV-REPAIR-1")
def test_no_other_authority_is_a_go_for_repair() -> None:
    guidance = text(GUIDANCE)
    assert (
        "A merged upgrade, an approved contract, a finished delivery or an earlier approval is no go: apply nothing "
        "on them." in guidance
    )
    from conftest import SCRIPTS

    # No lifecycle, upgrade or queue code applies a repair: only `splice.py repair` does.
    callers = [
        path.name
        for path in (SCRIPTS / "delivery").glob("*.py")
        if path.name != "repair.py" and re.search(r"\brepair\.|from delivery import .*\brepair\b", path.read_text())
    ]
    assert callers == []


@pytest.mark.spec("ASSIST-REPAIR-1")
def test_the_assistant_applies_only_once_idle(done: tuple[World, Lead]) -> None:
    guidance = text(GUIDANCE)
    assert "Tell the human what blocks it and start no work meanwhile; apply once idle." in guidance
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    world.lead()  # a Lead's own Working issue: no delivery can run the repair
    assert harness.apply(preview["preview"])["refusal"]["code"] == repair.NOT_IDLE


@pytest.mark.spec("REPAIR-2", "PRIV-REPAIR-7")
def test_record_edits_that_would_strand_a_kept_record_are_held(done: tuple[World, Lead]) -> None:
    world, lead = done
    acceptance = next(c for c in record_comments(world, lead.issue) if '"kind":"acceptance"' in c.body)
    note = world.gh.comment(lead.issue, f"Context: {CHAT}")
    before = derived(world, lead.issue)
    harness = Harness(world)
    preview = harness.preview({acceptance.id: "keep"})
    assert preview["counts"]["dependent"] > 0
    unchanged = bodies(world)
    applied = harness.apply(preview["preview"])
    assert applied["ok"], applied
    report = applied["private"]["report"]
    assert report["kept"] == [acceptance.url] and report["repaired"] == [note.url]
    held = {c.url for c in record_comments(world, lead.issue) if c.id != acceptance.id and c.url in report["dependent"]}
    assert held and all(bodies(world)[key] == unchanged[key] for key in unchanged if key != f"comment:{note.id}")
    assert derived(world, lead.issue) == before


@pytest.mark.spec("PRIV-REPAIR-7")
def test_only_failing_spans_of_free_text_change() -> None:
    text = "Saved to C:\\ then see agent-host-session://x/y and docs/a.md, ~ fine"
    assert publication.withhold_spans(text, LOCAL) == "Saved to C:\\ then see withheld:chat-route and docs/a.md, ~ fine"

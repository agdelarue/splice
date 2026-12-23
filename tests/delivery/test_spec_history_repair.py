"""Authorized history repair: the preview with originals only in its private output, consent bound to the exact
preview, eligible actor, idle and exclusive application, span replacements that keep records valid and readable by
the release that wrote them, explicit dispositions for decisions, quotes and copies, the journal, readback
verification, body attestations, usage restoration and the report
(docs/product-specs/factory/public-records.md#authorized-history-repair and #preview-only-usage-detail,
docs/technical-specs/factory/private-state.md#repair-tool). Repairs run on 0.36.0's own synthetic records and on
records built in the earlier shapes."""

from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest
from test_private_records import LeaseRef

from conftest import ENTRY
from delivery import lifecycle, publication, queue_step, repair
from delivery import usage as session_usage
from delivery.github import APPROVED, WORKING, Comment, Lease, UnavailableError
from delivery.private_state import PREVIEW_VERSION, PrivateStateError
from delivery_fakes import OWNER_LOGIN, REPO_URL, TAKEN_LABEL
from delivery_world import LOCAL, Lead, World, contract_body, previous_release

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

pytest_plugins = ["delivery_fixtures"]

CHAT = "agent-host-session://human/decision"
OTHER_REPOSITORY = "https://github.com/other-owner/other-repo/issues/9"
# The protected values 0.36.0 recorded publicly, which no preview's public part, stored preview or repaired record
# may repeat once their items are decided.
EARLIER = (
    "/repo.worktrees",
    "agent-host-session://lead/",
    "agent-host-session://assistant",
    "agent-host-session://human/",
    "message://",
    "log://",
    "Expand the scope?",
    "Stay inside the scope.",
)
QUOTES = ("Expand the scope?", "Stay inside the scope.")
# The 0.36.0 `done` scenario's issue and its records by comment id.
ISSUE = 401
APPROVAL_ID, PAUSE_ID, NOTICE_ID, RESPONSE_ID, RESUME_ID, USAGE_ID, REPORT_ID = 1001, 1005, 1006, 1007, 1008, 1013, 1014
QUESTION_SUMMARY = "The Lead asked whether to expand the scope beyond the contract's boundaries."
REPLY_SUMMARY = "The human decided to stay inside the contract's scope; no amendment was needed."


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

    def read(self, text: repair.Text) -> str:
        self.on_read(text)
        if text.is_body:
            return self.gh.issues[text.issue].body
        return next(c.body for c in self.gh.comments_by_issue[text.issue] if c.id == text.id)

    def write(self, text: repair.Text, body: str) -> None:
        self.writes.append(text.key)
        body = self.on_write(text, body)
        if text.is_body:
            self.gh.issues[text.issue].body = body
            return
        comments = self.gh.comments_by_issue[text.issue]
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

    def preview(
        self,
        decisions: dict[int | str, str] | None = None,
        summaries: dict[int | str, str] | None = None,
        protect: dict[int, list[tuple[int, int]]] | None = None,
    ) -> dict[str, Any]:
        return self.run.preview(decisions, summaries, protect)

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


def items(preview: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    return [item for item in preview["items"] if kind is None or item["kind"] == kind]


def item(preview: dict[str, Any], ident: int | str, kind: str = "current") -> dict[str, Any]:
    return next(i for i in items(preview, kind) if i["id"] == ident)


def item_for(preview: dict[str, Any], url: str, kind: str = "current") -> dict[str, Any]:
    return next(i for i in items(preview, kind) if i["url"] == url)


def edited(preview: dict[str, Any]) -> list[str]:
    """The URLs of the texts apply edits: those with an item whose replacement is set."""
    return sorted({i["url"] for i in items(preview) if i["replacement"] is not None})


def text_of(world: World, ident: int) -> str:
    return bodies(world)[f"comment:{ident}"]


def leaks(value: Any) -> list[str]:
    text = value if isinstance(value, str) else json.dumps(value)
    return [marker for marker in EARLIER if marker in text]


def derived(world: World, issue: int = ISSUE) -> str:
    return repair.fingerprint(world.gh.settings, [t for t in FakeSource(world).texts() if t.issue == issue])


def record_comments(world: World, issue: int = ISSUE) -> list[Comment]:
    return [c for c in world.gh.comments_by_issue[issue] if c.body.startswith(lifecycle.MARKER)]


def data_of(world: World, ident: int, issue: int = ISSUE) -> dict[str, Any]:
    return dict(repair.record_json(next(c.body for c in world.gh.comments_by_issue[issue] if c.id == ident)))


def edit_comment(world: World, issue: int, comment_id: int, change: Callable[[str], str]) -> None:
    comments = world.gh.comments_by_issue[issue]
    index = next(i for i, c in enumerate(comments) if c.id == comment_id)
    comments[index] = replace(comments[index], body=change(comments[index].body))


def edit_record(world: World, issue: int, comment_id: int, change: Callable[[dict[str, Any]], None]) -> None:
    data = data_of(world, comment_id, issue)
    change(data)
    edit_comment(world, issue, comment_id, lambda _body: lifecycle.format_record(data))


def url_of(ident: int, issue: int = ISSUE) -> str:
    return f"{REPO_URL}/issues/{issue}#issuecomment-{ident}"


def quotes_summarized() -> tuple[dict[int | str, str], dict[int | str, str]]:
    """Decision summaries for every quoted question and reply of the `done` scenario, the same for equal quotes."""
    summaries: dict[int | str, str] = {
        f"{PAUSE_ID}/intervention.question": QUESTION_SUMMARY,
        f"{NOTICE_ID}/report.notification.question": QUESTION_SUMMARY,
        f"{RESPONSE_ID}/answer.quote": REPLY_SUMMARY,
        f"{RESUME_ID}/answer.quote": REPLY_SUMMARY,
    }
    return dict.fromkeys(summaries, "summary"), summaries


def leaves(value: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[tuple[Any, ...], Any]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaves(item, (*path, index))
    else:
        yield path, value


def shape(data: dict[str, Any]) -> dict[tuple[Any, ...], str]:
    """A record's field set and value types: what a release's record check accepts."""
    return {path: type(value).__name__ for path, value in leaves(data)}


def interrupt(when: Callable[[repair.Text], bool]) -> Callable[[repair.Text, str], str]:
    """A write that crashes the run when `when` holds for the text being written."""

    def write(text: repair.Text, body: str) -> str:
        if when(text):
            raise RuntimeError("interrupted")
        return body

    return write


@pytest.fixture
def done(tmp_path: Path) -> Iterator[tuple[World, Lead]]:
    yield previous_release(tmp_path, "done")


# Records in an earlier release's shapes, built directly --------------------------------------------------------------


class History:
    """One issue's records written as 0.36.0 wrote them: path owners and chat links."""

    def __init__(self, world: World, body: str | None = None) -> None:
        self.world = world
        self.issue = world.issue(body or contract_body())
        self.revision = lifecycle.revision(world.gh.issues[self.issue].body)

    def add(self, kind: str, actor: str, owner: str | None, lanes: tuple[str, str], **extension: Any) -> Comment:
        data = {
            "schema": 1,
            "operation": str(uuid.uuid4()),
            "kind": kind,
            "issue": self.issue,
            "actor": actor,
            "owner": owner,
            "contract": self.revision,
            "from": lanes[0],
            "to": lanes[1],
            "subject": None,
            "evidence": [],
            "reason": None,
            **extension,
        }
        lifecycle.check_record(data, self.issue)
        return self.world.gh.comment(self.issue, lifecycle.format_record(data))

    def approval(self, source: str = CHAT) -> Comment:
        approval = {
            "revision": self.revision,
            "decision": "approved",
            "source": source,
            "authority": "human",
            "delegation": None,
        }
        return self.add(
            "approval",
            "assistant",
            None,
            ("Draft", "Approved"),
            approval=approval,
            classification={"kind": "afk-deliver"},
        )

    def start(self, owner: str, lead_chat: str) -> Comment:
        reservation = self.add(
            "dispatch",
            "assistant",
            None,
            ("Approved", "Approved"),
            dispatch={
                "phase": "reservation",
                "revision": self.revision,
                "assistant": "agent-host-session://assistant",
                "token": "sha256:" + "a" * 64,
                "supersedes": None,
            },
        )
        self.add(
            "dispatch",
            "assistant",
            None,
            ("Approved", "Approved"),
            dispatch={
                "phase": "lead",
                "revision": self.revision,
                "assistant": "agent-host-session://assistant",
                "lead": lead_chat,
            },
        )
        worktree, branch = owner.split("#")
        return self.add(
            "acknowledgement",
            "lead",
            owner,
            ("Approved", "Working"),
            acknowledgement={
                "revision": self.revision,
                "assignment": reservation.url,
                "binding": {"branch": branch, "worktree": worktree},
            },
        )

    def shelve(self, owner: str) -> Comment:
        return self.add(
            "shelve", "assistant", None, ("Working", "Approved"), shelve={"source": CHAT, "previous_owner": owner}
        )

    def proof(self, owner: str) -> Comment:
        return self.add(
            "proof",
            "lead",
            owner,
            ("Working", "Working"),
            criteria=[
                {"id": "AC-1", "verdict": "pass", "subject": "Fixtures pass", "evidence": [f"{REPO_URL}/pull/1"]}
            ],
            commands=[],
            proof={"base": "1" * 40, "tip": "2" * 40, "diff": "sha256:" + "b" * 64},
        )


def schema_two(world: World, held: dict[str, Any] | None = None, credits: float | None = None) -> dict[str, Any]:
    """Turn the `done` scenario's usage record into one 0.37.0-preview.1 wrote (Budget accounting only, schema 2),
    holding its detail in this clone's private local state unless `held` is `{}`; returns the record's usage."""
    usage = data_of(world, USAGE_ID)["usage"]
    detail = {"issue": ISSUE, **{key: usage[key] for key in session_usage.DETAIL_FIELDS}}

    def change(data: dict[str, Any]) -> None:
        for key in session_usage.DETAIL_FIELDS:
            del data["usage"][key]
        data["usage"]["schema"] = 2
        if credits is not None:
            data["usage"]["credits_used"] = credits

    edit_record(world, ISSUE, USAGE_ID, change)
    assert world.private is not None
    if held != {}:
        world.private.record_usage(usage["event"], {**detail, **(held or {})})
    return usage


# Preview ------------------------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-2", "REPAIR-1")
def test_the_preview_shows_originals_only_privately_and_stores_no_original_text(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    before, writes = bodies(world), len(world.gh.log)
    preview = harness.preview()
    assert preview["ok"] and re.fullmatch(r"sha256:[0-9a-f]{64}", preview["preview"]) and not preview["applied"]
    assert bodies(world) == before and len(world.gh.log) == writes and harness.source.writes == []
    for found in items(preview):
        assert set(found) == {"url", "id", "kind", "categories", "disposition", "original", "replacement", "plan"}
        assert found["kind"] in repair.KINDS and found["disposition"] in repair.DISPOSITIONS
    start = item(preview, 1004)
    assert start["categories"] == ["local-path"] and start["disposition"] == "replace"
    assert start["original"] == repair.digest(text_of(world, 1004))
    assert {"path": ["owner"], "value": "legacy:1004"} in start["plan"]
    assert {"path": ["acknowledgement", "binding", "worktree"], "value": "withheld:local-path"} in start["plan"]
    chat = item(preview, 1003)
    assert chat["categories"] == ["chat-route"]
    assert all(publication.WITHHELD_ROUTE.fullmatch(entry["value"]) for entry in chat["plan"])
    # The original values appear only in the private section; the public part and the stored preview hold none.
    originals = json.dumps(preview["private"]["originals"])
    assert all(marker in originals for marker in ("/repo.worktrees", "agent-host-session://lead/401", *QUOTES))
    assert leaks({key: value for key, value in preview.items() if key != "private"}) == []
    assert publication.result_findings(preview, LOCAL) == []
    assert world.private is not None
    stored = world.private.preview(preview["preview"])
    assert stored is not None and stored["items"] == preview["items"]
    assert set(stored) == {"items", "mappings", "derived", "version"} and leaks(stored) == []
    assert stored["derived"] == {str(ISSUE): [derived(world)]}
    assert all(re.fullmatch(r"sha256:[0-9a-f]{64}", key) for key in stored["mappings"]["routes"][str(ISSUE)])
    assert stored["mappings"]["owners"][str(ISSUE)] == {
        "1004": repair.digest("/repo.worktrees/issue-401#agents/issue-401")
    }
    # The digest binds the canonical list of items in comment-id order.
    assert preview["preview"] == repair.preview_digest(items(preview))
    ids = [repair._text_of(i["id"]) for i in items(preview) if i["kind"] != "committed"]
    assert ids == sorted(ids)


@pytest.mark.spec("PRIV-REPAIR-2")
def test_an_earlier_inventory_with_originals_is_deleted_before_the_new_preview_is_stored(
    done: tuple[World, Lead],
) -> None:
    world, _lead = done
    assert world.private is not None
    directory = world.private.directory
    directory.mkdir(mode=0o700, parents=True)
    earlier = {"sha256:" + "e" * 64: {"items": [], "texts": {"comment:1004": {"body": text_of(world, 1004)}}}}
    descriptor = os.open(directory / "repair-previews.json", os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as handle:
        json.dump(earlier, handle)
    preview = Harness(world).preview()
    assert world.private.reduced == {"repair-original": 1}
    stored = json.loads((directory / "repair-previews.json").read_text())
    assert list(stored) == [preview["preview"]] and stored[preview["preview"]]["version"] == PREVIEW_VERSION
    assert "/repo.worktrees" not in json.dumps(stored)


@pytest.mark.spec("PRIV-REPAIR-3")
def test_edit_history_and_copies_elsewhere_are_reported_not_edited(done: tuple[World, Lead]) -> None:
    world, _lead = done
    comment = world.gh.comment(ISSUE, f"Earlier context: {CHAT}")
    orphan = world.gh.comment(
        ISSUE, text_of(world, USAGE_ID).replace("/repo.worktrees/issue-401#agents/issue-401", "/elsewhere/x#agents/x")
    )
    source = FakeSource(world)
    source.history[comment.id] = (f"First draft citing {CHAT}",)
    source.refs[ISSUE] = [OTHER_REPOSITORY]
    harness = Harness(world, source)
    preview = harness.preview()
    assert item_for(preview, comment.url)["categories"] == ["chat-route"]
    history = item_for(preview, comment.url, "history")
    assert history["disposition"] == "report" and history["replacement"] is None
    assert item_for(preview, OTHER_REPOSITORY, "unreachable")["disposition"] == "report"
    # An earlier owner no start checkpoint names has no deterministic replacement: a human decides.
    ambiguous = item_for(preview, orphan.url, "ambiguous")
    assert ambiguous["disposition"] == "report" and ambiguous["replacement"] is None
    applied = harness.apply(preview["preview"])
    assert applied["ok"], applied
    assert text_of(world, comment.id) == "Earlier context: withheld:chat-route"
    report = applied["private"]["report"]
    assert text_of(world, orphan.id) == orphan.body and orphan.url in report["ambiguous"]
    assert comment.url in report["history"] and OTHER_REPOSITORY in report["unreachable"]
    assert all(key.startswith(("issue:", "comment:")) for key in source.writes)


# Actor, idleness and exclusivity -------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-4")
def test_an_item_the_login_cannot_edit_is_refused_and_left_unchanged(done: tuple[World, Lead]) -> None:
    world, _lead = done
    with world.gh.acting("someone-else"):
        theirs = world.gh.comment(ISSUE, f"My notes: {CHAT}")
    source = FakeSource(world)
    source.locked.add(theirs.id)
    harness = Harness(world, source)
    preview = harness.preview()
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["private"]["report"]["refused"] == [theirs.url], applied
    assert text_of(world, theirs.id) == f"My notes: {CHAT}"
    assert applied["counts"]["repaired"] == len(edited(preview)) - 1


@pytest.mark.spec("PRIV-REPAIR-4")
def test_an_untrusted_login_has_every_item_refused(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    before = bodies(world)
    world.gh.login = "someone-else"
    applied = harness.apply(preview["preview"])
    assert applied["refusal"]["code"] == "untrusted-author" and not applied["ok"]
    assert applied["private"]["report"]["refused"] == edited(preview)
    assert bodies(world) == before and harness.source.writes == []


@pytest.mark.spec("PRIV-REPAIR-5")
@pytest.mark.parametrize("activity", ["Working", "reserved", "lease"])
def test_repair_applies_only_while_idle(done: tuple[World, Lead], activity: str) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    busy = None
    if activity == "Working":
        busy = world.gh.add_issue("Busy", contract_body(), lane=WORKING)
    elif activity == "reserved":
        busy = world.gh.add_issue("Reserved", contract_body(), lane=APPROVED, labels={TAKEN_LABEL})
    else:
        harness.ref.current = Lease("f" * 40, "lease_" + "2" * 32, harness.clock[0] + 600)
    before = bodies(world)
    refused = harness.apply(preview["preview"])
    assert refused["refusal"]["code"] == repair.NOT_IDLE, refused
    assert (f"#{busy}" if busy else "the queue lease") in refused["refusal"]["reason"]
    assert bodies(world) == before and harness.source.writes == []


@pytest.mark.spec("PRIV-REPAIR-10")
def test_one_repair_at_a_time_under_the_queue_lease(done: tuple[World, Lead]) -> None:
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
    world, _lead = done
    note = world.gh.comment(ISSUE, f"Context: {CHAT}")
    harness = Harness(world)
    preview = harness.preview()
    edit_comment(world, ISSUE, note.id, lambda body: body + " (edited)")
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["private"]["report"]["stale"] == [note.url], applied
    assert text_of(world, note.id) == f"Context: {CHAT} (edited)"
    assert applied["counts"]["repaired"] == len(edited(preview)) - 1


@pytest.mark.spec("PRIV-REPAIR-6", "REPAIR-1")
def test_an_item_whose_replacement_changed_after_the_preview_is_stale(
    done: tuple[World, Lead], monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    monkeypatch.setattr(repair, "WORKTREE", "withheld:a-later-release-path")  # a later release proposes otherwise
    before = text_of(world, 1004)
    applied = harness.apply(preview["preview"])
    assert applied["private"]["report"]["stale"] == [url_of(1004)]
    assert text_of(world, 1004) == before and url_of(1009) in applied["private"]["report"]["repaired"]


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


@pytest.mark.spec("PRIV-REPAIR-7", "REPAIR-2", "PRIV-REPAIR-13", "PRIV-USAGE-6")
def test_a_repaired_closed_delivery_derives_the_same_state(done: tuple[World, Lead]) -> None:
    world, _lead = done
    observed = lifecycle.observe(world.gh, ISSUE)
    before = {
        "derived": derived(world),
        "lane": world.gh.issues[ISSUE].lane,
        "urls": [c.url for c in world.gh.comments_by_issue[ISSUE]],
        "owners": [r.data["owner"] for r in observed.records],
        "subjects": [r.data["subject"] for r in observed.records],
        "usage": [r.data["usage"] for r in observed.records if r.kind == "usage"],
        "revisions": [r.contract for r in observed.records],
        "spend": lifecycle.earlier_spend(observed, None),
    }
    harness = Harness(world)
    harness.source.refs[ISSUE] = [OTHER_REPOSITORY]
    decisions, summaries = quotes_summarized()
    preview = harness.preview(decisions, summaries)
    # The usage measurements are no finding: the usage record's only item is its earlier owner.
    usage = item(preview, USAGE_ID)
    assert usage["plan"] == [{"path": ["owner"], "value": "legacy:1004"}]
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["counts"]["repaired"] == len(edited(preview)), applied
    repaired = lifecycle.observe(world.gh, ISSUE)
    assert repaired.malformed == [] and derived(world) == before["derived"]
    assert world.gh.issues[ISSUE].lane == before["lane"]
    assert [c.url for c in world.gh.comments_by_issue[ISSUE]] == before["urls"]
    assert [r.data["owner"] for r in repaired.records] == before["owners"]
    assert [r.data["subject"] for r in repaired.records] == before["subjects"]
    assert [r.data["usage"] for r in repaired.records if r.kind == "usage"] == before["usage"]
    assert [r.contract for r in repaired.records] == before["revisions"]
    assert lifecycle.earlier_spend(repaired, None) == before["spend"]
    text = "\n".join(c.body for c in world.gh.comments_by_issue[ISSUE])
    assert leaks(text) == [] and "legacy:1004" in text and QUESTION_SUMMARY in text and REPLY_SUMMARY in text
    for comment in record_comments(world):
        record = lifecycle.parse_record(comment, ISSUE, world.gh.settings.trusted_authors)
        assert record is not None and publication.findings(record.data, LOCAL) == []
    # The report names what remains and claims no erasure.
    assert OTHER_REPOSITORY in applied["private"]["report"]["unreachable"]
    assert applied["private"]["report"]["history"] and "may still hold the original values" in applied["statement"]
    assert "erases none" in applied["statement"] and leaks(applied) == []


def body_with_chat(world: World, issue: int = ISSUE) -> tuple[str, str]:
    """The issue's body citing a chat link, with every record naming the new revision instead of the earlier one."""
    old = world.gh.issues[issue].body
    new = old.replace("### References\nNone.", f"### References\nThe maintainer's direction: {CHAT}")
    assert new != old
    world.gh.issues[issue].body = new
    for comment in list(world.gh.comments_by_issue[issue]):
        edit_comment(
            world, issue, comment.id, lambda body: body.replace(lifecycle.revision(old), lifecycle.revision(new))
        )
    return lifecycle.revision(new), new


@pytest.mark.spec("PRIV-REPAIR-7", "REPAIR-6")
def test_a_repaired_closed_contract_body_is_attested_and_its_records_stay_valid(done: tuple[World, Lead]) -> None:
    world, _lead = done
    revision, _body = body_with_chat(world)
    status = world.assistant("status", ISSUE)
    assert status["ok"] and "body" not in status["facts"], status
    harness = Harness(world)
    preview = harness.preview()
    body = item(preview, FakeSource.body_id(ISSUE))
    assert body["original"] == revision and body["disposition"] == "replace"
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["reapproval"] == [], applied
    assert f"{REPO_URL}/issues/{ISSUE}" in applied["private"]["report"]["attested"]
    new = lifecycle.revision(world.gh.issues[ISSUE].body)
    assert new == body["replacement"] and CHAT not in world.gh.issues[ISSUE].body
    attestations = lifecycle.read_attestations(world.gh.comments(ISSUE), ISSUE, world.gh.settings.trusted_authors)
    assert [(a["previous"], a["revision"], a["preview"]) for a in attestations] == [(revision, new, preview["preview"])]
    observed = lifecycle.observe(world.gh, ISSUE)
    assert observed.repaired is not None and observed.malformed == []
    assert {r.contract for r in observed.records} == {revision} and observed.latest("acceptance") is not None
    after = world.assistant("status", ISSUE)
    assert after["facts"]["body"] == "repaired" and after["facts"]["repair"]["previous"] == revision, after
    assert after["state"] == status["state"] and world.gh.issues[ISSUE].lane == lifecycle.DONE
    assert not [r for r in observed.records if r.kind in ("amendment", "approval") and r.contract == new]
    ctx = world.context(world.assistant_repo, ISSUE, "assistant")
    shown = lifecycle.execute(ctx, "card", lambda: lifecycle.card(ctx))
    assert shown["ok"] and shown["state"] == lifecycle.DONE and shown["consistent"], shown
    assert shown["discrepancies"] == [] and shown["validated"] == new


@pytest.mark.spec("REPAIR-6")
def test_an_attestation_by_an_outside_account_attests_nothing(done: tuple[World, Lead]) -> None:
    world, _lead = done
    old = lifecycle.revision(world.gh.issues[ISSUE].body)
    world.gh.issues[ISSUE].body += "\nEdited by hand.\n"
    new = lifecycle.revision(world.gh.issues[ISSUE].body)
    attestation = {"issue": ISSUE, "previous": old, "revision": new, "preview": "sha256:" + "0" * 64}
    with world.gh.acting("someone-else"):
        world.gh.comment(ISSUE, lifecycle.format_attestation(attestation))
    assert lifecycle.observe(world.gh, ISSUE).repaired is None
    assert world.assistant("status", ISSUE)["facts"]["body"] == "unapproved-edit"


@pytest.mark.spec("REPAIR-6")
def test_an_interrupted_attestation_is_posted_once_without_editing_the_body_again(
    done: tuple[World, Lead], monkeypatch: pytest.MonkeyPatch
) -> None:
    world, _lead = done
    body_with_chat(world)
    harness = Harness(world)
    preview = harness.preview()
    real = world.gh.comment

    def lost(number: int, body: str) -> Comment:
        if body.startswith(lifecycle.REPAIR_MARKER):
            raise UnavailableError("the attestation was not posted")
        return real(number, body)

    monkeypatch.setattr(world.gh, "comment", lost)
    stopped = harness.apply(preview["preview"])
    assert stopped["refusal"]["code"] == "state-unavailable"
    assert stopped["private"]["report"]["stopped"] == [f"{REPO_URL}/issues/{ISSUE}"]
    assert CHAT not in world.gh.issues[ISSUE].body
    assert lifecycle.read_attestations(world.gh.comments(ISSUE), ISSUE, world.gh.settings.trusted_authors) == []
    monkeypatch.setattr(world.gh, "comment", real)
    harness.ref.current = None
    resumed = harness.apply(preview["preview"])
    assert resumed["ok"] and f"{REPO_URL}/issues/{ISSUE}" in resumed["private"]["report"]["verified"], resumed
    assert harness.source.writes.count(f"issue:{ISSUE}") == 1
    repeated = harness.apply(preview["preview"])
    assert repeated["private"]["report"]["attested"] == []
    assert len(lifecycle.read_attestations(world.gh.comments(ISSUE), ISSUE, world.gh.settings.trusted_authors)) == 1


def two_ownerships(world: World, same_worktree: bool, late: bool = False) -> tuple[History, list[int], str, str]:
    """Owner A started, was shelved, and owner B started and proved, in 0.36.0's owner shape, optionally followed by
    a late record still naming A; returns the history, both starts' ids and both owners."""
    history = History(world)
    a = f"/repo.worktrees/issue-{history.issue}#agents/issue-{history.issue}"
    b = a if same_worktree else "/repo.worktrees/issue-second#agents/issue-second"
    history.approval()
    first = history.start(a, "agent-host-session://lead/first")
    history.proof(a)
    history.shelve(a)
    second = history.start(b, "agent-host-session://lead/second")
    history.proof(b)
    if late:
        history.proof(a)
    world.gh.set_lane(history.issue, lifecycle.DONE)
    return history, [first.id, second.id], a, b


@pytest.mark.spec("REPAIR-2")
def test_two_starts_from_the_same_worktree_keep_their_own_start_ids(world: World) -> None:
    history, starts, path, _same = two_ownerships(world, same_worktree=True)
    issue = history.issue
    before = derived(world, issue)
    harness = Harness(world)
    preview = harness.preview()
    order = sorted(edited(preview), key=lambda url: -int(url.rsplit("-", 1)[1]))
    # Interrupted after the second start checkpoint is edited, then resumed with the same preview.
    harness.source.on_write = interrupt(
        lambda _text: len(harness.source.writes) > order.index(url_of(starts[1], issue)) + 1
    )
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    assert data_of(world, starts[1], issue)["owner"] == f"legacy:{starts[1]}"
    assert data_of(world, starts[0], issue)["owner"] == path
    harness.ref.current = None
    harness.source.on_write = lambda _text, body: body
    assert harness.apply(preview["preview"])["ok"]
    records = lifecycle.observe(world.gh, issue).records
    owners = [(r.id, r.data["owner"]) for r in records if r.data["owner"]]
    assert all(owner == f"legacy:{starts[0]}" for rid, owner in owners if starts[0] <= rid < starts[1])
    assert all(owner == f"legacy:{starts[1]}" for rid, owner in owners if rid >= starts[1])
    shelve = next(r for r in records if r.kind == "shelve")
    assert shelve.data["shelve"]["previous_owner"] == f"legacy:{starts[0]}"
    assert derived(world, issue) == before
    assert path not in "\n".join(c.body for c in world.gh.comments_by_issue[issue])


@pytest.mark.spec("REPAIR-2")
def test_a_late_record_of_a_superseded_owner_stays_inert(world: World) -> None:
    history, starts, _a, _b = two_ownerships(world, same_worktree=False, late=True)
    issue = history.issue
    before = derived(world, issue)
    late = record_comments(world, issue)[-1]
    observed = lifecycle.observe(world.gh, issue)
    assert observed.owner == f"legacy:{starts[1]}"
    harness = Harness(world)
    assert harness.apply(harness.preview()["preview"])["ok"]
    assert data_of(world, late.id, issue)["owner"] == f"legacy:{starts[0]}"
    assert derived(world, issue) == before
    assert lifecycle.observe(world.gh, issue).owner == f"legacy:{starts[1]}"


@pytest.mark.spec("PRIV-REPAIR-8")
def test_a_repaired_open_contract_needs_a_fresh_approval(world: World) -> None:
    history = History(world, contract_body(references=f"The maintainer's direction: {CHAT}"))
    issue, revision = history.issue, history.revision
    history.approval()
    world.gh.set_lane(issue, APPROVED)
    assert lifecycle.observe(world.gh, issue).approved(revision) is not None
    harness = Harness(world)
    applied = harness.apply(harness.preview()["preview"])
    assert applied["ok"] and applied["reapproval"] == [f"#{issue}"], applied
    body = world.gh.issues[issue].body
    assert CHAT not in body and "withheld:chat-route" in body
    observed = lifecycle.observe(world.gh, issue)
    assert observed.revision != revision and observed.approved(observed.revision) is None
    assert observed.approved(revision) is not None
    dispatch = world.assistant("dispatch", issue)
    assert not dispatch["ok"], dispatch


@pytest.mark.spec("PRIV-REPAIR-8")
def test_an_amendment_approved_after_the_preview_stands(world: World) -> None:
    history = History(world, contract_body(references=f"The maintainer's direction: {CHAT}"))
    issue = history.issue
    history.approval()
    world.gh.set_lane(issue, APPROVED)
    harness = Harness(world)
    preview = harness.preview()
    amended = contract_body(references="The maintainer's direction is recorded on the issue.")
    world.gh.issues[issue].body = amended
    history.revision = lifecycle.revision(amended)
    history.approval(f"{REPO_URL}/issues/{issue}#issuecomment-1")
    applied = harness.apply(preview["preview"])
    assert f"{REPO_URL}/issues/{issue}" in applied["private"]["report"]["stale"] and applied["reapproval"] == []
    assert world.gh.issues[issue].body == amended
    assert lifecycle.observe(world.gh, issue).approved(lifecycle.revision(amended)) is not None


# Decisions, quotes and copies (PRIV-REPAIR-9, REPAIR-5) --------------------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-9")
def test_a_decision_record_and_its_copy_need_their_own_disposition(world: World) -> None:
    history = History(world)
    issue = history.issue
    decision = world.gh.comment(issue, f"## Decision record\n\n1. Keep the fixture synthetic, agreed in {CHAT}\n")
    acceptance = history.add(
        "acceptance",
        "workflow",
        None,
        ("Merging", "Done"),
        criteria=[],
        decision_record={"url": decision.url, "text": decision.body},
    )
    harness = Harness(world)
    preview = harness.preview()
    copy = f"{acceptance.id}/decision_record.text"
    assert item(preview, decision.id)["disposition"] == repair.UNDECIDED
    assert item(preview, copy)["disposition"] == repair.UNDECIDED and item(preview, copy)["url"] == acceptance.url
    before = bodies(world)
    applied = harness.apply(preview["preview"])
    assert sorted(applied["private"]["report"]["undecided"]) == sorted([decision.url, acceptance.url])
    assert bodies(world) == before
    with pytest.raises(repair.UsageError):
        harness.preview({decision.id: "summary"})  # a decision record is replaced or kept, never summarized
    chosen = harness.preview({decision.id: "replace"})
    assert chosen["preview"] != preview["preview"]
    assert item(chosen, decision.id)["disposition"] == "replace"
    assert item(chosen, copy)["disposition"] == repair.UNDECIDED
    assert harness.apply(chosen["preview"])["ok"]
    assert CHAT not in bodies(world)[f"comment:{decision.id}"]
    assert CHAT in bodies(world)[f"comment:{acceptance.id}"]


@pytest.mark.spec("PRIV-REPAIR-9", "REPAIR-5")
def test_a_legacy_answers_quote_is_replaced_by_the_summary_the_human_approved(done: tuple[World, Lead]) -> None:
    world, _lead = done
    before = derived(world)
    answers = {r.id: r.data["answer"] for r in lifecycle.observe(world.gh, ISSUE).records if r.kind == "answer"}
    harness = Harness(world)
    undecided = harness.preview()
    quote = item(undecided, f"{RESPONSE_ID}/answer.quote")
    assert quote["categories"] == ["raw-reply"] and quote["disposition"] == repair.UNDECIDED
    assert quote["replacement"] is None and quote["plan"] == [{"path": ["answer", "quote"], "value": None}]
    decisions, summaries = quotes_summarized()
    preview = harness.preview(decisions, summaries)
    chosen = item(preview, f"{RESPONSE_ID}/answer.quote")
    assert chosen["disposition"] == "summary" and chosen["plan"] == [
        {"path": ["answer", "quote"], "value": REPLY_SUMMARY}
    ]
    assert chosen["replacement"] is not None and chosen["replacement"] == item(preview, RESPONSE_ID)["replacement"]
    with pytest.raises(lifecycle.RefusalError) as unsafe:
        harness.preview(decisions, {**summaries, f"{RESPONSE_ID}/answer.quote": "See /home/tester/notes.txt"})
    assert unsafe.value.code == publication.UNSAFE
    assert harness.apply(preview["preview"])["ok"]
    repaired = {r.id: r.data["answer"] for r in lifecycle.observe(world.gh, ISSUE).records if r.kind == "answer"}
    for ident, answer in repaired.items():
        assert answer["quote"] == REPLY_SUMMARY
        assert {k: v for k, v in answer.items() if k not in ("quote", "source")} == {
            k: v for k, v in answers[ident].items() if k not in ("quote", "source")
        }
    assert derived(world) == before
    # A summary an earlier repair wrote is a repaired value, not a quote to decide again (PRIV-REPAIR-17).
    assert not [i for i in items(harness.preview()) if i["kind"] == "current"]


@pytest.mark.spec("PRIV-REPAIR-9")
def test_lone_quote_with_confirmed_public_fields(done: tuple[World, Lead]) -> None:
    world, _lead = done
    decision = "The maintainer kept the scope unchanged; no amendment because the extra work is independent."
    edit_record(world, ISSUE, RESUME_ID, lambda r: r.update(reason=decision))
    edit_record(world, ISSUE, RESUME_ID, lambda r: r["answer"].update(quote=repair.REPLY))
    harness = Harness(world)
    quote = f"{RESPONSE_ID}/answer.quote"
    fields = ",".join([f"{RESUME_ID}/reason"] * 4)
    preview = harness.preview(repair.parse_decisions([f"{quote}=withhold:{fields}"]))
    assert item(preview, quote)["disposition"] == "withhold"
    assert decision not in json.dumps(preview["items"])
    assert harness.apply(preview["preview"])["ok"]
    assert data_of(world, RESPONSE_ID)["answer"]["quote"] == repair.REPLY
    assert data_of(world, RESUME_ID)["reason"] == decision


@pytest.mark.spec("PRIV-REPAIR-9")
def test_withholding_requires_complete_current_support(done: tuple[World, Lead]) -> None:
    world, _lead = done
    quote = f"{RESPONSE_ID}/answer.quote"
    harness = Harness(world)
    fields = f"{RESUME_ID}/reason,{APPROVAL_ID}/approval.authority,{RESPONSE_ID}/answer.amendment"
    with pytest.raises(repair.UsageError):
        repair.parse_decisions([f"{quote}=withhold:{fields}"])
    edit_record(world, ISSUE, RESUME_ID, lambda r: r.update(reason="Keep scope because the extra work is independent."))
    for missing in ("99999/reason", f"{RESPONSE_ID}/reason", quote, f"{RESPONSE_ID}/answer.source"):
        refused = harness.preview({quote: f"withhold:{fields},{missing}"})
        assert refused["refused"] and item(refused, quote)["disposition"] == repair.UNDECIDED
    choice = {quote: f"withhold:{fields},{RESUME_ID}/reason"}
    approved = harness.preview(choice)
    assert item(approved, quote)["disposition"] == "withhold"
    edit_record(world, ISSUE, RESUME_ID, lambda r: r.update(reason="Review required."))
    result = harness.apply(approved["preview"])
    assert url_of(RESPONSE_ID) in result["private"]["report"]["stale"]
    assert data_of(world, RESPONSE_ID)["answer"]["quote"] == QUOTES[1]
    assert harness.preview(choice)["preview"] != approved["preview"]


@pytest.mark.spec("PRIV-REPAIR-9")
def test_withholding_the_only_statement_of_a_decision_is_refused(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    quote = f"{RESPONSE_ID}/answer.quote"
    preview = harness.preview({quote: "withhold"})
    assert preview["refused"] == [{"id": quote, "disposition": "withhold", "reason": preview["refused"][0]["reason"]}]
    assert item(preview, quote)["disposition"] == repair.UNDECIDED and item(preview, quote)["replacement"] is None
    applied = harness.apply(preview["preview"])
    assert url_of(RESPONSE_ID) in applied["private"]["report"]["undecided"]
    assert "Stay inside the scope." in text_of(world, RESPONSE_ID)
    # With an approved summary of the same reply elsewhere, the copy may be withheld.
    resume = f"{RESUME_ID}/answer.quote"
    allowed = harness.preview({quote: "withhold", resume: "summary"}, {resume: REPLY_SUMMARY})
    assert allowed["refused"] == [] and item(allowed, quote)["plan"][0]["value"] == repair.REPLY
    harness.source.locked.add(RESUME_ID)
    blocked = harness.apply(allowed["preview"])
    assert url_of(RESPONSE_ID) in blocked["private"]["report"]["dependent"]
    assert data_of(world, RESPONSE_ID)["answer"]["quote"] == QUOTES[1]


@pytest.mark.spec("REPAIR-5")
def test_a_summary_edited_after_the_go_makes_the_approved_digest_stale(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    decisions, summaries = quotes_summarized()
    approved = harness.preview(decisions, summaries)
    changed = harness.preview(decisions, {**summaries, f"{RESPONSE_ID}/answer.quote": "The human kept the scope."})
    assert changed["preview"] != approved["preview"]
    before = bodies(world)
    stale = harness.apply(approved["preview"])
    assert stale["refusal"]["code"] == repair.STALE and bodies(world) == before


@pytest.mark.spec("PRIV-REPAIR-9", "PRIV-REPAIR-11", "PRIV-REPAIR-12")
def test_older_summary_must_publish_before_withholding_a_newer_copy(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    response = f"{RESPONSE_ID}/answer.quote"
    resume = f"{RESUME_ID}/answer.quote"
    preview = harness.preview({response: "summary", resume: "withhold"}, {response: REPLY_SUMMARY})
    harness.source.on_write = interrupt(lambda text: text.id == RESPONSE_ID)
    with pytest.raises(RuntimeError, match="interrupted"):
        harness.apply(preview["preview"])
    assert data_of(world, RESUME_ID)["answer"]["quote"] == QUOTES[1]
    harness.ref.current = None
    harness.source.on_write = lambda _text, body: body
    assert harness.apply(preview["preview"])["ok"]
    assert data_of(world, RESPONSE_ID)["answer"]["quote"] == REPLY_SUMMARY
    assert data_of(world, RESUME_ID)["answer"]["quote"] == repair.REPLY


@pytest.mark.spec("PRIV-REPAIR-9")
def test_a_digest_copy_is_its_own_item(done: tuple[World, Lead]) -> None:
    world, _lead = done
    path = "/home/tester/notes/log.txt"
    learnings = next(c for c in record_comments(world) if '"kind":"learnings"' in c.body)
    edit_comment(world, ISSUE, learnings.id, lambda body: body.replace("The unit suite", f"{path}: the unit suite"))
    label = world.gh.settings.config["labels"]["learningsDigest"]
    digest_issue = world.gh.add_issue(
        "Learnings digest", f"- {path}: the unit suite waited on a stub\n", labels={label}
    )
    harness = Harness(world)
    preview = harness.preview()
    source = item(preview, learnings.id)
    copy = item(preview, FakeSource.body_id(digest_issue))
    assert source["disposition"] == "replace" and copy["disposition"] == repair.UNDECIDED
    assert harness.apply(preview["preview"])["ok"]
    assert path not in text_of(world, learnings.id)
    assert world.gh.issues[digest_issue].body.startswith(f"- {path}")


# Verification, the journal and resumption ----------------------------------------------------------------------------


def newest(preview: dict[str, Any]) -> str:
    """The text apply edits first in a one-issue preview: the newest."""
    return max(edited(preview), key=lambda url: int(url.rsplit("-", 1)[1]))


@pytest.mark.spec("PRIV-REPAIR-11")
def test_a_readback_that_differs_stops_the_repair(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    harness.source.on_write = lambda _text, body: body + "\n"
    applied = harness.apply(preview["preview"])
    assert applied["refusal"]["code"] == "state-unavailable" and not applied["ok"], applied
    assert applied["private"]["report"]["stopped"] == [newest(preview)] and len(harness.source.writes) == 1
    assert applied["counts"]["repaired"] == 0


@pytest.mark.spec("PRIV-REPAIR-12", "REPAIR-3", "PRIV-REPAIR-9", "PRIV-REPAIR-7", "REPAIR-2")
@pytest.mark.parametrize("after_summary", [False, True])
def test_an_interrupted_repair_resumes_and_a_repeat_changes_nothing(
    done: tuple[World, Lead], after_summary: bool
) -> None:
    world, _lead = done
    before = derived(world)
    owners = [r.data["owner"] for r in lifecycle.observe(world.gh, ISSUE).records]
    harness = Harness(world)
    decisions, summaries = quotes_summarized()
    quote = f"{RESPONSE_ID}/answer.quote"
    decisions[quote] = "withhold"
    del summaries[quote]
    preview = harness.preview(decisions, summaries) if after_summary else harness.preview()
    usage = data_of(world, USAGE_ID)["usage"]
    urls = edited(preview)
    half = len(urls) // 2
    if after_summary:
        half = sum(int(url.rsplit("-", 1)[1]) > RESPONSE_ID for url in urls)

    def crash(_text: repair.Text, body: str) -> str:
        if len(harness.source.writes) > half:
            raise RuntimeError("interrupted")
        return body

    harness.source.on_write = crash
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    harness.ref.current = None  # the interrupted holder's lease expired
    halfway = dict(bodies(world))
    replacements = {i["url"]: i["replacement"] for i in items(preview) if i["replacement"]}
    done_half = [url for url in urls if repair.digest(halfway[f"comment:{url.rsplit('-', 1)[1]}"]) == replacements[url]]
    assert len(done_half) == half
    if after_summary:
        assert data_of(world, RESUME_ID)["answer"]["quote"] == REPLY_SUMMARY
        assert data_of(world, RESPONSE_ID)["answer"]["quote"] == QUOTES[1]
    # Edited newest first, the start checkpoint last: owners stay equal at any stopping point.
    assert [r.data["owner"] for r in lifecycle.observe(world.gh, ISSUE).records] == owners
    harness.source.on_write, harness.source.writes = (lambda _text, body: body), []
    resumed = harness.apply(preview["preview"])
    assert resumed["ok"], resumed
    report = resumed["private"]["report"]
    assert report["verified"] == sorted(done_half) and len(report["repaired"]) == len(urls) - half
    assert all(bodies(world)[key] == halfway[key] for key in halfway if f"#issuecomment-{key[8:]}" in str(done_half))
    assert derived(world) == before
    if after_summary:
        assert data_of(world, RESPONSE_ID)["answer"]["quote"] == repair.REPLY
        assert data_of(world, RESUME_ID)["answer"]["response"] == url_of(RESPONSE_ID)
    assert data_of(world, USAGE_ID)["usage"] == usage
    final = bodies(world)
    repeated = harness.apply(preview["preview"])
    assert bodies(world) == final
    assert repeated["ok"] and repeated["counts"]["repaired"] == 0
    assert repeated["counts"]["verified"] == len(urls) and len(harness.source.writes) == len(urls) - half


@pytest.mark.spec("REPAIR-3")
def test_a_crash_between_edit_and_readback_is_verified_on_the_next_run(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    first = newest(preview)
    key = f"comment:{first.rsplit('-', 1)[1]}"

    def lost(_text: repair.Text) -> None:
        raise RuntimeError("crashed before the readback")

    harness.source.on_read = lost
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    assert world.private is not None
    journal = world.private.journaled(preview["preview"])
    assert list(journal) == [key] and journal[key]["steps"] == ["intent"]
    group = [i for i in items(preview) if i["url"] == first and i["replacement"]]
    assert set(journal[key]) == {"url", "id", "original", "replacement", "plan", "steps"}
    assert journal[key]["original"] == group[0]["original"] and journal[key]["replacement"] == group[0]["replacement"]
    assert leaks(journal) == []
    harness.ref.current = None
    harness.source.on_read = lambda _text: None
    resumed = harness.apply(preview["preview"])
    assert first in resumed["private"]["report"]["verified"]
    assert harness.source.writes.count(key) == 1
    assert world.private.journaled(preview["preview"])[key]["steps"] == ["intent", "verified"]


@pytest.mark.spec("REPAIR-3")
def test_an_interrupted_item_changed_externally_is_stale(done: tuple[World, Lead]) -> None:
    world, _lead = done
    harness = Harness(world)
    preview = harness.preview()
    first = newest(preview)
    ident = int(first.rsplit("-", 1)[1])

    def lost(_text: repair.Text) -> None:
        raise RuntimeError("crashed before the readback")

    harness.source.on_read = lost
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    edit_comment(world, ISSUE, ident, lambda body: body.replace('"schema":1', '"schema": 1'))
    changed = text_of(world, ident)
    harness.ref.current = None
    harness.source.on_read = lambda _text: None
    resumed = harness.apply(preview["preview"])
    assert resumed["private"]["report"]["stale"] == [first]
    assert text_of(world, ident) == changed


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


# Only protected values are findings (PRIV-REPAIR-15, PRIV-REPAIR-17) -------------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-15", "PRIV-USAGE-6")
def test_usage_measurements_and_technical_content_are_never_findings(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = data_of(world, USAGE_ID)["usage"]
    assert usage["models_used"] and usage["tokens"]
    docs = "https://docs.python.org/3/library/json.html"
    edit_record(
        world,
        ISSUE,
        1012,
        lambda data: data["learnings"]["entries"][0].update(
            evidence=f"/usr/bin/python3 -m pytest tests/unit, see {docs} and {REPO_URL}/issues/{ISSUE}"
        ),
    )
    preview = Harness(world).preview()
    for found in items(preview):
        assert all(not entry.get("path", [""])[0] == "usage" for entry in found["plan"])
        assert all(entry.get("path") != ["learnings", "entries", 0, "evidence"] for entry in found["plan"])
    assert "usage-detail" not in json.dumps(items(preview))
    assert docs not in json.dumps(preview["private"]["originals"])
    assert "/usr/bin/python3" not in json.dumps(preview["private"]["originals"])


@pytest.mark.spec("PRIV-REPAIR-15")
def test_a_span_the_human_marks_protected_is_its_own_item_in_a_new_preview(done: tuple[World, Lead]) -> None:
    world, _lead = done
    log = "ERROR worker-7 crashed at step 3"
    edit_record(
        world, ISSUE, REPORT_ID, lambda data: data["report"]["content"].update(summary=f"Delivered. Log: {log}")
    )
    note = world.gh.comment(ISSUE, f"Run output:\n{log}\n")
    harness = Harness(world)
    earlier = harness.preview()
    assert log not in json.dumps(earlier["private"]["originals"])  # the engine passes it
    start = text_of(world, REPORT_ID).index(log)
    plain = note.body.index(log)
    with pytest.raises(repair.UsageError):
        harness.preview(protect={REPORT_ID: [(start - 20, start + 4)]})  # across a JSON string's quotes
    marked = harness.preview(protect={REPORT_ID: [(start, start + len(log))], note.id: [(plain, plain + len(log))]})
    assert marked["preview"] != earlier["preview"]
    ident = f"{REPORT_ID}/{start}-{start + len(log)}"
    found = item(marked, ident)
    assert found["categories"] == ["human-marked"] and found["disposition"] == "replace"
    assert marked["private"]["originals"][ident] == [{"at": [start, start + len(log)], "original": log}]
    assert world.private is not None and world.private.preview(earlier["preview"]) is None
    assert harness.apply(earlier["preview"])["refusal"]["code"] == repair.STALE
    assert harness.apply(marked["preview"])["ok"]
    assert data_of(world, REPORT_ID)["report"]["content"]["summary"] == "Delivered. Log: withheld:human-marked"
    assert text_of(world, note.id) == "Run output:\nwithheld:human-marked\n"


@pytest.mark.spec("PRIV-REPAIR-17")
def test_a_partly_repaired_record_lists_only_its_remaining_spans(done: tuple[World, Lead]) -> None:
    world, _lead = done
    edit_record(world, ISSUE, PAUSE_ID, lambda data: data.update(owner="legacy:1004"))
    preview = Harness(world).preview()
    pause = item(preview, PAUSE_ID)
    assert {"path": ["owner"], "value": "legacy:1004"} not in pause["plan"]
    assert pause["categories"] == ["chat-route"] and {tuple(e["path"]) for e in pause["plan"]} == {
        ("next_actor",),
        ("intervention", "lead_chat"),
    }
    assert "legacy:1004" not in json.dumps(preview["private"]["originals"][str(PAUSE_ID)])


@pytest.mark.spec("PRIV-REPAIR-17")
def test_usage_nulled_by_an_earlier_repair_is_reported_missing(done: tuple[World, Lead]) -> None:
    world, _lead = done
    edit_record(world, ISSUE, USAGE_ID, lambda data: data["usage"].update(tokens=None, model_calls=None))
    preview = Harness(world).preview()
    nulled = item(preview, f"{USAGE_ID}/usage", "usage-nulled")
    assert nulled["categories"] == ["model_calls", "tokens"] and nulled["disposition"] == "report"
    assert item(preview, USAGE_ID, "history")["categories"] == ["model_calls", "tokens"]
    assert nulled["plan"] == [] and nulled["replacement"] is None
    records, _malformed = lifecycle.read_records(world.gh.comments(ISSUE), ISSUE, world.gh.settings.trusted_authors)
    usage = next(r.data["usage"] for r in records if r.kind == "usage")
    row = dict(
        zip(session_usage.USAGE_FIELDS, session_usage.csv_rows([usage]).splitlines()[1].split(","), strict=False)
    )
    assert row["model_calls"] == "" and row["tokens"] == ""


# Readers of the release that wrote a record (PRIV-REPAIR-16, REPAIR-7) -----------------------------------------------


@pytest.mark.spec("PRIV-REPAIR-16", "REPAIR-7")
def test_a_pause_written_by_0_36_0_stays_matched_to_its_answer_and_report(done: tuple[World, Lead]) -> None:
    world, _lead = done
    before = {c.id: repair.record_json(c.body) for c in record_comments(world)}
    derived_before = derived(world)
    decisions, summaries = quotes_summarized()
    harness = Harness(world)
    preview = harness.preview(decisions, summaries)
    # First run interrupted after the answers, the pause left; a new preview then finishes it.
    harness.source.on_write = interrupt(lambda text: text.id == PAUSE_ID)
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    harness.ref.current = None
    harness.source.on_write = lambda _text, body: body
    first_answer = data_of(world, RESPONSE_ID)["answer"]["source"]
    assert (
        publication.WITHHELD_ROUTE.fullmatch(first_answer)
        and "lead/401" in data_of(world, PAUSE_ID)["intervention"]["lead_chat"]
    )
    # The summaries already written are repaired values: only the pause's question is left to decide.
    remaining = f"{PAUSE_ID}/intervention.question"
    again = harness.preview({remaining: "summary"}, {remaining: QUESTION_SUMMARY})
    assert again["ok"] and again["counts"]["dependent"] == 0
    assert harness.apply(again["preview"])["ok"]
    after = {c.id: repair.record_json(c.body) for c in record_comments(world)}
    pause, notice = after[PAUSE_ID], after[NOTICE_ID]
    chat = pause["intervention"]["lead_chat"]
    assert publication.WITHHELD_ROUTE.fullmatch(chat) and lifecycle.chat_target(chat) is not None
    assert (
        chat == notice["report"]["notification"]["lead_chat"] == after[RESPONSE_ID]["answer"]["source"] == first_answer
    )
    assert chat == after[RESUME_ID]["answer"]["source"] == after[1003]["dispatch"]["lead"]
    assert pause["intervention"]["question"] == notice["report"]["notification"]["question"] == QUESTION_SUMMARY
    assert after[RESPONSE_ID]["answer"]["event"] == url_of(PAUSE_ID) and pause["next_actor"] != chat
    # Same kind, field set and value types as 0.36.0 wrote; fields that named one original still name one value.
    for ident, data in before.items():
        assert after[ident]["kind"] == data["kind"] and shape(after[ident]) == shape(data), ident
    old = {(ident, path): value for ident, data in before.items() for path, value in leaves(data)}
    new = {(ident, path): value for ident, data in after.items() for path, value in leaves(data)}
    by_value: dict[Any, set[Any]] = {}
    for key, value in old.items():
        if isinstance(value, str):
            by_value.setdefault(value, set()).add(key)
    for keys in by_value.values():
        assert len({new[key] for key in keys}) == 1
    routes = {value for value in old.values() if isinstance(value, str) and value.startswith("agent-host-session://")}
    placeholders = {new[key] for route in routes for key in by_value[route]}
    assert len(placeholders) == len(routes)
    assert derived(world) == derived_before
    state = world.assistant("status", ISSUE)
    assert state["ok"] and state["facts"]["pause"] is None and lifecycle.observe(world.gh, ISSUE).unreported == []


@pytest.mark.spec("PRIV-REPAIR-16")
def test_a_restored_usage_record_is_read_as_the_release_that_wrote_it_reads_it(done: tuple[World, Lead]) -> None:
    world, _lead = done
    schema_two(world)
    written = data_of(world, USAGE_ID)
    spend = lifecycle.earlier_spend(lifecycle.observe(world.gh, ISSUE), None)
    harness = Harness(world)
    preview = harness.preview({f"{USAGE_ID}/usage": "restore"})
    assert harness.apply(preview["preview"])["ok"]
    usage = data_of(world, USAGE_ID)["usage"]
    # 0.37.0-preview.1 accepted a usage record of schema 1 with exactly every usage field, as it read 0.36.0's.
    assert usage["schema"] == 1 and set(usage) == {"event", *session_usage.USAGE_FIELDS}
    assert {k: v for k, v in usage.items() if k in written["usage"] and k != "schema"} == {
        k: v for k, v in written["usage"].items() if k != "schema"
    }
    assert lifecycle.earlier_spend(lifecycle.observe(world.gh, ISSUE), None) == spend


# Preview-only usage detail (PRIV-USAGE-7..9, REPAIR-4, PSTATE-STORE-6) -----------------------------------------------


@pytest.mark.spec("PRIV-USAGE-7", "REPAIR-4")
def test_held_detail_for_the_records_own_acceptance_is_a_usage_restoration(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world)
    preview = Harness(world).preview()
    restore = item(preview, f"{USAGE_ID}/usage", "usage-restore")
    assert restore["disposition"] == repair.UNDECIDED and restore["replacement"] is None
    assert restore["categories"] == list(session_usage.DETAIL_FIELDS)
    assert restore["plan"] == [{"path": ["usage"], "restore": usage["event"]}]
    held = preview["private"]["originals"][f"{USAGE_ID}/usage"][0]["held"]
    assert held["tokens"] == usage["tokens"] and held["models_used"] == usage["models_used"]
    public = json.dumps({key: value for key, value in preview.items() if key != "private"})
    assert "example-model-medium" not in public and "900000" not in public
    assert world.private is not None and "900000" not in json.dumps(world.private.preview(preview["preview"]))


@pytest.mark.spec("PRIV-USAGE-7")
def test_a_record_closed_on_another_workstation_is_unavailable_usage(done: tuple[World, Lead]) -> None:
    world, _lead = done
    schema_two(world, held={})
    preview = Harness(world).preview()
    unavailable = item(preview, f"{USAGE_ID}/usage", "usage-unavailable")
    assert unavailable["categories"] == list(session_usage.DETAIL_FIELDS) and unavailable["plan"] == []
    assert not items(preview, "usage-restore") and f"{USAGE_ID}/usage" not in preview["private"]["originals"]
    with pytest.raises(repair.UsageError):
        Harness(world).preview({f"{USAGE_ID}/usage": "restore"})


@pytest.mark.spec("PRIV-USAGE-7", "REPAIR-4")
def test_held_detail_disagreeing_with_the_record_is_not_offered_and_kept_until_declined(
    done: tuple[World, Lead],
) -> None:
    world, _lead = done
    usage = schema_two(world, held={"models_used": {"model-a": 400, "model-b": 12}}, credits=420)
    harness = Harness(world)
    preview = harness.preview()
    unavailable = item(preview, f"{USAGE_ID}/usage", "usage-unavailable")
    assert unavailable["categories"] == [*session_usage.DETAIL_FIELDS, "detail-mismatch"]
    assert f"{USAGE_ID}/usage" not in preview["private"]["originals"]
    before = text_of(world, USAGE_ID)
    assert harness.apply(preview["preview"])["ok"]
    assert world.private is not None and world.private.usage(usage["event"]) is not None
    declined = harness.preview({f"{USAGE_ID}/usage": "decline"})
    applied = harness.apply(declined["preview"])
    assert applied["private"]["report"]["declined"] == [url_of(USAGE_ID)]
    assert world.private.usage(usage["event"]) is None
    assert data_of(world, USAGE_ID)["usage"] == repair.record_json(before)["usage"]


@pytest.mark.spec("REPAIR-4")
def test_held_detail_of_another_acceptance_is_never_offered(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world, held={})
    assert world.private is not None
    first = f"{REPO_URL}/issues/{ISSUE}#issuecomment-1"
    world.private.record_usage(first, {"issue": ISSUE, **{k: usage[k] for k in session_usage.DETAIL_FIELDS}})
    preview = Harness(world).preview()
    unavailable = item(preview, f"{USAGE_ID}/usage", "usage-unavailable")
    assert "detail-mismatch" not in unavailable["categories"] and not items(preview, "usage-restore")
    assert f"{USAGE_ID}/usage" not in preview["private"]["originals"]
    assert world.private.usage(first) is not None


@pytest.mark.spec("PRIV-USAGE-8", "REPAIR-1", "REPAIR-4", "PSTATE-STORE-6")
def test_an_approved_restoration_rewrites_mirrors_and_settles_the_record(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world)
    observed = lifecycle.observe(world.gh, ISSUE)
    spend = lifecycle.earlier_spend(observed, None)
    world.gh.fields[ISSUE] = {"AI credits used": usage["credits_used"], "Budget": 500.0}
    harness = Harness(world)
    preview = harness.preview({f"{USAGE_ID}/usage": "restore"})
    restore = item(preview, f"{USAGE_ID}/usage", "usage-restore")
    assert restore["disposition"] == "restore" and restore["replacement"] == item(preview, USAGE_ID)["replacement"]
    seen: list[Any] = []

    def recorded(text: repair.Text, body: str) -> str:
        assert world.private is not None
        if text.id == USAGE_ID:
            seen.append(world.private.usage(usage["event"]))
        return body

    harness.source.on_write = recorded
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and url_of(USAGE_ID) in applied["private"]["report"]["repaired"], applied
    restored = data_of(world, USAGE_ID)["usage"]
    assert restored == {**usage, "schema": 1}
    fields = world.gh.fields[ISSUE]
    assert fields["Model calls"] == 40.0 and fields["Input tokens"] == 900000.0 and fields["Agent-min"] == 35.25
    assert fields["Models used"] == "example-model-medium: 120.5"
    assert lifecycle.earlier_spend(lifecycle.observe(world.gh, ISSUE), None) == spend
    assert len([r for r in lifecycle.observe(world.gh, ISSUE).records if r.kind == "usage"]) == 1
    assert seen[-1] is not None and world.private is not None and world.private.usage(usage["event"]) is None
    assert world.private.journaled(preview["preview"])[f"comment:{USAGE_ID}"]["steps"] == ["intent", "verified"]


@pytest.mark.spec("PRIV-USAGE-8", "REPAIR-1")
def test_a_restoration_left_undecided_publishes_nothing(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world)
    harness = Harness(world)
    preview = harness.preview()
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and url_of(USAGE_ID) in applied["private"]["report"]["undecided"]
    assert data_of(world, USAGE_ID)["usage"]["schema"] == 2 and "tokens" not in data_of(world, USAGE_ID)["usage"]
    assert world.private is not None and world.private.usage(usage["event"]) is not None
    assert "Model calls" not in world.gh.fields[ISSUE]


@pytest.mark.spec("PRIV-USAGE-8", "REPAIR-4")
def test_a_restoration_interrupted_after_its_edit_is_verified_and_mirrored_once(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world)
    harness = Harness(world)
    preview = harness.preview({f"{USAGE_ID}/usage": "restore"})

    def lost(text: repair.Text) -> None:
        if text.id == USAGE_ID:
            raise RuntimeError("crashed before the readback and the mirror")

    harness.source.on_read = lost
    with pytest.raises(RuntimeError):
        harness.apply(preview["preview"])
    assert data_of(world, USAGE_ID)["usage"]["schema"] == 1 and "Model calls" not in world.gh.fields[ISSUE]
    assert world.private is not None and world.private.usage(usage["event"]) is not None
    # The record reads back restored, but its Project item cannot be mirrored: it is not recorded verified.
    harness.ref.current = None
    harness.source.on_read = lambda _text: None
    world.gh.unavailable_reads.add("project_fields")
    unmirrored = harness.apply(preview["preview"])
    assert unmirrored["refusal"]["code"] == "state-unavailable"
    assert unmirrored["private"]["report"]["stopped"] == [url_of(USAGE_ID)]
    assert world.private.journaled(preview["preview"])[f"comment:{USAGE_ID}"]["steps"] == ["intent"]
    assert world.private.usage(usage["event"]) is not None
    world.gh.unavailable_reads.clear()
    harness.ref.current = None
    resumed = harness.apply(preview["preview"])
    assert resumed["ok"] and url_of(USAGE_ID) in resumed["private"]["report"]["verified"], resumed
    assert harness.source.writes.count(f"comment:{USAGE_ID}") == 1
    assert world.gh.fields[ISSUE]["Model calls"] == 40.0 and world.private.usage(usage["event"]) is None


@pytest.mark.spec("PRIV-USAGE-9")
def test_a_declined_restoration_deletes_the_held_detail_and_is_reported(done: tuple[World, Lead]) -> None:
    world, _lead = done
    usage = schema_two(world)
    harness = Harness(world)
    before = text_of(world, USAGE_ID)
    preview = harness.preview({f"{USAGE_ID}/usage": "decline"})
    assert item(preview, f"{USAGE_ID}/usage", "usage-restore")["replacement"] is None
    applied = harness.apply(preview["preview"])
    assert applied["ok"] and applied["private"]["report"]["declined"] == [url_of(USAGE_ID)], applied
    assert applied["counts"]["declined"] == 1
    assert repair.record_json(text_of(world, USAGE_ID))["usage"] == repair.record_json(before)["usage"]
    assert world.private is not None and world.private.usage(usage["event"]) is None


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
    assert {i["id"] for i in reported} == expected
    assert all(i["disposition"] == "report" and i["url"].endswith(i["id"]) for i in reported)
    applied = harness.apply(preview["preview"])
    assert sorted(applied["private"]["report"]["committed"]) == sorted(i["url"] for i in reported)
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


@pytest.mark.spec("PRIV-REPAIR-9", "PRIV-REPAIR-15")
def test_the_command_line_takes_dispositions_summaries_and_protected_ranges(tmp_path: Path) -> None:
    summary = tmp_path / "summary.md"
    summary.write_text(f"{REPLY_SUMMARY}\n")
    assert repair.parse_decisions(["1007/answer.quote=summary", "1004=keep", "1013/usage=decline"]) == {
        "1007/answer.quote": "summary",
        1004: "keep",
        "1013/usage": "decline",
    }
    assert repair.parse_summaries([f"1007/answer.quote={summary}"]) == {"1007/answer.quote": REPLY_SUMMARY}
    assert repair.parse_protect(["1014=10:42", "1014=50:60"]) == {1014: [(10, 42), (50, 60)]}
    for bad in (["1004=erase"], ["=keep"]):
        with pytest.raises(repair.UsageError):
            repair.parse_decisions(bad)
    with pytest.raises(repair.UsageError):
        repair.parse_protect(["1014=10-42"])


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
        "Show the human those originals only from that private output, in this chat, never in a public record.",
        "Record their decisions with `splice.py repair --decide ID=DISPOSITION`, `--summary ID=FILE`",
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
    kept = harness.preview({1004: "keep"})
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
    world.gh.add_issue("Busy", contract_body(), lane=WORKING)  # a Lead's own Working issue: no delivery runs it
    assert harness.apply(preview["preview"])["refusal"]["code"] == repair.NOT_IDLE


@pytest.mark.spec("REPAIR-2", "PRIV-REPAIR-7")
def test_record_edits_that_would_strand_a_kept_record_are_held(done: tuple[World, Lead]) -> None:
    world, _lead = done
    note = world.gh.comment(ISSUE, f"Context: {CHAT}")
    before = derived(world)
    harness = Harness(world)
    preview = harness.preview({1011: "keep"})
    assert preview["counts"]["dependent"] > 0
    unchanged = bodies(world)
    applied = harness.apply(preview["preview"])
    assert applied["ok"], applied
    report = applied["private"]["report"]
    assert url_of(1011) in report["kept"] and report["repaired"] == [note.url]
    assert report["dependent"] and all(
        bodies(world)[key] == unchanged[key] for key in unchanged if key != f"comment:{note.id}"
    )
    assert derived(world) == before


@pytest.mark.spec("PRIV-REPAIR-7")
def test_only_failing_spans_of_free_text_change() -> None:
    text = "Saved to C:\\ then see agent-host-session://x/y and docs/a.md, ~ fine"
    assert publication.withhold_spans(text, LOCAL) == "Saved to C:\\ then see withheld:chat-route and docs/a.md, ~ fine"

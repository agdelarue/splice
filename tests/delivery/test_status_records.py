"""AC-2: status derivation (consistent and inconsistent per lane) and exact formats — records, status contexts, CLI
JSON and exit codes, proof identity across clean default-branch-only merges, re-proof on own-diff change."""

from __future__ import annotations

import dataclasses
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from conftest import command
from delivery import lifecycle
from delivery.github import LANES, Comment, GitRepo, UnavailableError
from delivery_fakes import (
    BINDING_KEY,
    DEFAULT_BRANCH,
    OWNER_LOGIN,
    PREMERGE_CONTEXT,
    QUEUE_CONTEXT,
    QUEUE_LABEL,
    SETTINGS,
    SLOT_CONTEXT,
)
from delivery_world import ASSISTANT_LINK, DECIDE, RESULTS, World, contract_body

pytest_plugins = ["delivery_fixtures"]
TRUSTED = SETTINGS.trusted_authors
RESULT_KEYS = {
    "schema",
    "ok",
    "command",
    "issue",
    "operation",
    "state",
    "phase",
    "changed",
    "allowed_commands",
    "evidence",
    "refusal",
}


def status(world: World, issue: int, role: str = "assistant") -> dict[str, Any]:
    outcome = world.assistant("status", issue)
    assert outcome["ok"] and set(RESULT_KEYS) <= set(outcome)
    del role
    return outcome


# Section 2: derivation per lane --------------------------------------------------------------------------------


def test_not_ready_consistent_and_with_queue_artifacts(world: World) -> None:
    issue = world.issue()
    outcome = status(world, issue)
    assert outcome["consistent"] and outcome["allowed_commands"] == ["status", "validate", "approve", "amend", "card"]
    world.gh.create_pull(DEFAULT_BRANCH, "t", f"Closes #{issue}\n")
    pr = max(world.gh.pulls)
    world.gh.add_label(pr, QUEUE_LABEL)
    outcome = status(world, issue)
    assert not outcome["consistent"] and outcome["allowed_commands"] == ["status", "card"]
    assert any(item.startswith("queue-label") for item in outcome["discrepancies"])


@pytest.mark.spec("LIFE-STATUS-1", "REC-STATE-5")
def test_ready_needs_an_approval_of_the_current_revision(world: World) -> None:
    issue = world.issue()
    world.approve(issue)
    assert status(world, issue)["allowed_commands"] == ["status", "validate", "dispatch", "shelve", "card"]
    world.gh.issues[issue].body += "edit\n"
    outcome = status(world, issue)
    assert not outcome["consistent"] and "approval-missing" in outcome["discrepancies"][0]


def test_unapproved_ready_status_offers_approval_repair_not_dispatch(world: World) -> None:
    issue = world.issue(lane="Approved")
    result = status(world, issue)
    assert not result["consistent"] and result["allowed_commands"] == ["status", "validate", "approve", "card"]
    assert not result["changed"]
    assert not world.gh.records(issue)


@pytest.mark.spec("REC-STATE-5")
def test_running_consistent_and_with_a_non_draft_pr_or_stamp(world: World) -> None:
    lead = world.lead()
    outcome = lead.run("status")
    assert outcome["consistent"] and outcome["allowed_commands"] == [
        "status",
        "proof",
        "queue",
        "pause",
        "answer",
        "complete",
    ]
    facts = outcome["facts"]
    assert facts["owner"] == lead.identity and facts["acknowledged"] == facts["contract"]
    lead.commit(src__s_py="s\n")
    lead.push()
    pr = world.gh.create_pull(lead.repo.current_branch or "", "t", f"Closes #{lead.issue}\n")
    world.gh.pulls[pr.number].draft = False
    outcome = lead.run("status")
    assert not outcome["consistent"] and any("non-draft-pr" in item for item in outcome["discrepancies"])
    assert outcome["allowed_commands"] == ["status"]


def test_needs_input_consistent_and_without_a_pause_checkpoint(world: World) -> None:
    lead = world.lead()
    lead.run("pause", "q", ASSISTANT_LINK)
    assert lead.run("status")["consistent"]
    assert world.assistant("status", lead.issue)["allowed_commands"] == [
        "status",
        "validate",
        "amend",
        "shelve",
        "card",
    ]
    other = world.lead()
    world.gh.issues[other.issue].lane = "Input needed"
    outcome = other.run("status")
    assert not outcome["consistent"] and any("pause-missing" in item for item in outcome["discrepancies"])


@pytest.mark.spec("REC-STATE-6")
def test_merging_phases_queued_ci_premerge_finalizing(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    queued = lead.run("status")
    assert (
        queued["consistent"]
        and queued["phase"] == "queued"
        and queued["allowed_commands"] == ["status", "pause", "watch"]
    )
    world.step()
    assert lead.run("status")["phase"] == "ci"
    head = world.gh.pulls[lead.pr].head_sha
    with world.gh.stepping():
        world.gh.set_status(head, PREMERGE_CONTEXT, "pending", "{}", "")
    assert lead.run("status")["phase"] == "premerge"
    with world.gh.stepping():
        world.gh.set_status(head, PREMERGE_CONTEXT, "success", "{}", "")
    assert lead.run("status")["phase"] == "finalizing"


def test_merging_with_a_stale_or_missing_stamp_is_inconsistent(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    lead.commit(src__later_py="later\n")
    lead.push()
    outcome = lead.run("status")
    assert not outcome["consistent"] and any("stamp-invalid" in item for item in outcome["discrepancies"])
    assert outcome["state"] == "Merging"  # the declared lane, never a guessed replacement


def test_status_names_missing_pr_closing_reference_when_stamp_is_revoked(world: World) -> None:
    lead = world.lead()
    assert lead.deliver()["ok"]
    pull = world.gh.pulls[lead.pr]
    pull.body = "Closing reference removed\n"
    pull.closing = ()
    world.step()

    outcome = lead.run("status")
    expected = (
        "stamp-invalid: Merging needs a current-head queue stamp; its PR must include "
        f"`Closes #{lead.issue}` as its sole closing reference"
    )

    assert outcome["state"] == "Merging"
    assert expected in outcome["discrepancies"]


def test_completed_consistent_and_open_issue_inconsistent(world: World) -> None:
    lead = world.lead(DECIDE)
    record = lead.decide()
    lead.run("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)
    assert lead.run("status")["consistent"]
    world.gh.issues[lead.issue].state = "open"
    outcome = lead.run("status")
    assert not outcome["consistent"] and any(
        "closed" in item or "incomplete" in item for item in outcome["discrepancies"]
    )


@pytest.mark.spec("LIFE-STATUS-2", "CLI-REFUSE-1")
def test_incomplete_operation_allows_only_status_and_the_identified_retry(world: World) -> None:
    lead = world.lead()
    lead.commit(src__i_py="i\n")
    lead.push()
    lead.prove()
    world.gh.crash_after = 2  # PR, checkpoint and stamp land; the lane write is lost
    assert lifecycle.exit_code(lead.run("queue")) == 3
    outcome = lead.run("status")
    assert not outcome["consistent"] and outcome["allowed_commands"] == ["status", "queue"]
    assert world.assistant("status", lead.issue)["allowed_commands"] == ["status", "card"]
    assert lead.run("queue")["ok"] and lead.run("status")["consistent"]


def test_unavailable_lane_and_ambiguous_pr_are_reported_not_guessed(world: World) -> None:
    lead = world.lead()
    world.gh.issues[lead.issue].lane = None
    outcome = lead.run("status")
    assert outcome["state"] is None and not outcome["consistent"] and outcome["allowed_commands"] == ["status"]
    world.gh.issues[lead.issue].lane = "Working"
    for branch in ("a", "b"):
        world.gh.branches[branch] = world.gh.branches[DEFAULT_BRANCH]
        world.gh.create_pull(branch, "t", f"Closes #{lead.issue}\n")
    assert any("ambiguous-pr" in item for item in lead.run("status")["discrepancies"])


@pytest.mark.parametrize("reason", ["duplicate", "not_planned"])
@pytest.mark.spec("LIFE-LANE-3", "REC-STATE-7")
def test_undelivered_closure_without_a_project_item_is_terminal_and_consistent(world: World, reason: str) -> None:
    issue = world.issue(lane=None, state="closed", reason=reason, has_item=False)
    outcome = status(world, issue)
    assert outcome["state"] == lifecycle.CLOSED_NOT_DELIVERED and outcome["phase"] == "none"
    assert (
        outcome["consistent"] and outcome["discrepancies"] == [] and outcome["allowed_commands"] == ["status", "card"]
    )
    assert "final_action" not in outcome


@pytest.mark.parametrize("lane", ["Draft", None])
@pytest.mark.spec("LIFE-STATUS-2", "REC-STATE-8")
def test_undelivered_closure_with_a_board_card_names_its_removal(world: World, lane: str | None) -> None:
    issue = world.issue(lane=lane, state="closed", reason="duplicate")
    outcome = status(world, issue)
    assert outcome["state"] == lane and not outcome["consistent"] and outcome["allowed_commands"] == ["status", "card"]
    assert outcome["discrepancies"] == [
        "undelivered-card: closed as duplicate but on the board; remove it from the Project"
    ]


def test_completed_closure_without_a_project_item_stays_unavailable(world: World) -> None:
    issue = world.issue(lane=None, state="closed", reason="completed", has_item=False)
    outcome = status(world, issue)
    assert outcome["state"] is None and not outcome["consistent"] and outcome["allowed_commands"] == ["status", "card"]
    assert outcome["discrepancies"] == ["lane-unavailable: None"]


@pytest.mark.spec("LIFE-STATUS-1")
def test_status_never_writes(world: World) -> None:
    lead = world.lead()
    lead.deliver()
    mark = len(world.gh.log)
    for _ in range(3):
        lead.run("status")
        world.assistant("status", lead.issue)
    assert len(world.gh.log) == mark


@pytest.mark.parametrize("lane", LANES)
def test_every_lane_offers_each_role_its_own_commands_only(lane: str) -> None:
    lead = set(lifecycle.ROLE_COMMANDS["lead"][lane])
    assistant = set(lifecycle.ROLE_COMMANDS["assistant"][lane])
    assert "status" in lead and "status" in assistant
    assert lead <= {"status", "start", "proof", "queue", "pause", "answer", "resume", "complete", "watch"}
    assert assistant <= {"status", "validate", "approve", "dispatch", "amend", "shelve"}


# Section 3: exact formats -----------------------------------------------------------------------------------------


@pytest.mark.spec("REC-FORMAT-1")
def test_checkpoint_is_the_marker_and_one_fenced_compact_json_object(world: World) -> None:
    lead = world.lead()
    body = world.gh.comments_by_issue[lead.issue][-1].body
    marker, fence, payload, close, end = body.split("\n")
    assert (marker, fence, close, end) == ("<!-- splice-delivery:v1 -->", "```json", "```", "")
    record = json.loads(payload)
    assert {
        "schema",
        "operation",
        "kind",
        "issue",
        "actor",
        "owner",
        "contract",
        "from",
        "to",
        "subject",
        "evidence",
        "reason",
    } <= set(record)
    assert (
        record["schema"] == 1
        and record["actor"] == "lead"
        and record["from"] == "Approved"
        and record["to"] == "Working"
    )
    assert "token" not in body.lower()


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"schema": 2}, "malformed"),
        ({"kind": "lease"}, "malformed"),
        ({"contract": "sha256:XYZ"}, "malformed"),
        ({"operation": "not-a-uuid"}, "malformed"),
        ({"to": "Completed"}, "malformed"),
        ({"acknowledgement": {"revision": "sha256:" + "0" * 64}}, "malformed"),
    ],
)
@pytest.mark.spec("REC-FORMAT-2", "REC-FORMAT-3")
def test_malformed_records_are_rejected(world: World, change: dict[str, Any], error: str) -> None:
    lead = world.lead()
    record = dict(world.gh.records(lead.issue)[-1], **change)
    with pytest.raises(ValueError, match=error):
        lifecycle.check_record(record, lead.issue)


@pytest.mark.spec("REC-FORMAT-1", "REC-STATE-1", "REC-TRUST-1")
def test_untrusted_marked_comments_are_ignored_and_inexact_ones_are_discrepancies(world: World) -> None:
    lead = world.lead()
    good = world.gh.comments_by_issue[lead.issue][-1]
    forged = Comment(1, "u", good.body, "someone-else", good.created_at)
    assert lifecycle.parse_record(forged, lead.issue, TRUSTED) is None
    with pytest.raises(ValueError):
        lifecycle.parse_record(Comment(2, "u", good.body + "trailing", good.author, ""), lead.issue, TRUSTED)
    assert lifecycle.parse_record(Comment(3, "u", "ordinary comment", good.author, ""), lead.issue, TRUSTED) is None
    world.gh.comment(lead.issue, "<!-- splice-delivery:v1 -->\nnot json")
    outcome = lead.run("status")
    assert not outcome["consistent"] and "delivery record" in outcome["discrepancies"][0]


@pytest.mark.spec("REC-FORMAT-3")
def test_every_kind_has_its_extension_fields(world: World) -> None:
    lead = world.lead()
    lead.prove()
    lead.run("pause", "q", ASSISTANT_LINK)
    kinds = {record["kind"]: record for record in world.gh.records(lead.issue)}
    assert set(kinds) >= {"approval", "dispatch", "acknowledgement", "proof", "pause"}
    assert set(kinds["proof"]) >= {"criteria", "commands"}
    assert set(kinds["proof"]["proof"]) == {"base", "tip", "diff"}
    assert (
        kinds["pause"]["next_actor"] == kinds["dispatch"]["dispatch"]["assistant"] and kinds["pause"]["reason"] == "q"
    )
    assert set(kinds["acknowledgement"]["acknowledgement"]) == {"revision", "assignment", "binding"}


@pytest.mark.spec("REC-STAMP-1")
def test_status_contexts_carry_compact_json_descriptions_and_checkpoint_targets(world: World) -> None:
    lead = world.lead()
    lead.deliver()
    world.step()
    head = world.gh.pulls[lead.pr].head_sha
    statuses = world.gh.status_by_sha[head]
    queue_id = next(c for c in world.gh.comments_by_issue[lead.issue] if '"kind":"queue"' in c.body)
    assert statuses[QUEUE_CONTEXT].description == lifecycle.compact(
        {"v": 1, "issue": lead.issue, "record": queue_id.id}
    )
    assert statuses[QUEUE_CONTEXT].target_url == queue_id.url
    assert statuses[SLOT_CONTEXT].state == "pending"
    assert json.loads(statuses[SLOT_CONTEXT].description) == {"v": 1, "pr": lead.pr, "record": queue_id.id}
    assert statuses[SLOT_CONTEXT].creator == OWNER_LOGIN
    world.gh.finish(lead.pr)
    world.step()
    assert world.gh.status_by_sha[head][SLOT_CONTEXT].state == "success"
    assert world.gh.status_by_sha[head][PREMERGE_CONTEXT].state == "success"


@pytest.mark.spec("CLI-RESULT-1", "CLI-RESULT-2")
def test_results_have_the_exact_shape_and_exit_codes() -> None:
    success = lifecycle.result("queue", 474, operation="u", state="Merging", phase="queued", changed=True)
    assert set(success) == RESULT_KEYS and lifecycle.exit_code(success) == 0
    refused = lifecycle.result(
        "queue",
        474,
        ok=False,
        refusal={"code": "illegal-transition", "reason": "queue requires Working", "retryable": False},
    )
    assert lifecycle.exit_code(refused) == 2 and not refused["changed"]
    partial = lifecycle.result(
        "queue",
        474,
        ok=False,
        changed=True,
        refusal={"code": "state-unavailable", "reason": "lane", "retryable": True},
        remaining=["lane Merging"],
    )
    assert lifecycle.exit_code(partial) == 3


@pytest.mark.parametrize(
    ("script", "argv"),
    [
        ("lead.py", ["--issue", "7", "status"]),
        ("assistant.py", ["--issue", "7", "status"]),
        ("status.py", ["--issue", "7", "--role", "lead"]),
    ],
)
@pytest.mark.spec("CLI-CONTEXT-1")
def test_cli_prints_one_json_object_and_refuses_with_exit_2(tmp_path: Path, script: str, argv: list[str]) -> None:
    """Outside any checkout the context proof refuses before any GitHub access."""
    completed = subprocess.run(
        ["python3", *command(script), *argv],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env={"PATH": "/usr/bin:/bin", "GH_TOKEN": "unused", "HOME": str(tmp_path)},
    )
    assert completed.returncode == 2, completed.stderr
    value = json.loads(completed.stdout)
    assert set(RESULT_KEYS) <= set(value) and value["refusal"]["code"] == "wrong-context"


# Proof identity -------------------------------------------------------------------------------------------------


@pytest.mark.spec("REC-PROOF-3")
def test_proof_survives_clean_main_only_merges_and_needs_no_local_retest(world: World) -> None:
    lead = world.lead()
    lead.commit(src__own_py="own\n")
    lead.push()
    lead.prove()
    proof = world.gh.records(lead.issue)[-1]["proof"]
    for name in ("a", "b"):
        world.gh.advance_main(**{f"docs__{name}_md": name})
        lead.repo.merge_main(world.gh.branches[DEFAULT_BRANCH])
    lead.push()
    assert lead.run("queue")["ok"]
    assert world.gh.records(lead.issue)[-1]["subject"]["diff"] == proof["diff"]
    assert lifecycle.transported(lead.repo, proof["tip"], lead.repo.head, world.gh.branches[DEFAULT_BRANCH])


@pytest.mark.spec("REC-PROOF-3", "LIFE-PROOF-2")
def test_own_edit_or_conflict_resolution_requires_new_proof(world: World) -> None:
    lead = world.lead()
    tip = lead.commit(src__own_py="own\n")
    lead.prove()
    world.gh.advance_main(docs__a_md="a")
    lead.repo.merge_main(world.gh.branches[DEFAULT_BRANCH])
    lead.commit(src__own_py="own, edited in the merge\n")
    lead.push()
    assert not lifecycle.transported(lead.repo, tip, lead.repo.head, world.gh.branches[DEFAULT_BRANCH])
    assert lead.run("queue")["refusal"]["code"] == "proof-stale"
    lead.prove()
    assert lead.run("queue")["ok"]


@pytest.mark.spec("REC-PROOF-3")
def test_a_merge_of_a_non_main_commit_is_not_transport(world: World) -> None:
    lead = world.lead()
    tip = lead.commit(src__own_py="own\n")
    side = world.objects.commit((world.gh.branches[DEFAULT_BRANCH],), {"README.md": "sample\n", "src/side.py": "s\n"})
    lead.repo.merge_main(side)  # merged, but the second parent is not on main
    assert not lifecycle.transported(lead.repo, tip, lead.repo.head, world.gh.branches[DEFAULT_BRANCH])


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()


@pytest.fixture
def real(tmp_path: Path) -> tuple[Path, GitRepo]:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    (root / "README.md").write_text("sample\n")
    (root / "binary.bin").write_bytes(bytes(range(256)))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    return root, GitRepo(str(root))


@pytest.mark.spec("LIFE-STATUS-3")
def test_status_selects_only_committed_changes_without_writing(
    real: tuple[Path, GitRepo], world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Like `plan` and `proof`, status selects local proof from the committed diff: uncommitted and untracked files
    are not in it, because results bind to the exact head."""
    root, repo = real
    base = repo.rev_parse("HEAD")
    git(root, "mv", "README.md", "renamed.md")
    git(root, "commit", "-qm", "move")
    head = repo.rev_parse("HEAD")
    (root / "binary.bin").write_bytes(b"changed")
    (root / "src").mkdir()
    (root / "src/new.py").write_text("x = 1\n")
    before = git(root, "status", "--porcelain")
    assert repo.changed_paths(base, None) == ["README.md", "binary.bin", "renamed.md", "src/new.py"]
    committed = repo.changed_paths(base, head)
    assert committed == ["README.md", "renamed.md"]
    lead = world.lead()
    seen: list[list[str]] = []

    def current_paths(_base: str, tip: str | None) -> list[str]:
        assert tip is not None
        return repo.changed_paths(base, head)

    def policy(paths: list[str], _base: str, tip: str | None, _issue: int) -> list[str]:
        assert tip is not None
        seen.append(paths)
        return ["python3 -m pytest tests/integration"]

    monkeypatch.setattr(lead.repo, "changed_paths", current_paths)
    ctx = dataclasses.replace(lead.ctx, local_proof=policy)
    outcome = lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx))
    assert outcome["ok"], outcome
    assert outcome["local_proof"]["commands"] == ["python3 -m pytest tests/integration"]
    assert outcome["local_proof"]["enforced"] is True and seen == [committed]
    assert git(root, "status", "--porcelain") == before
    assert repo.rev_parse("HEAD") == head


def test_fast_forward_moves_a_clean_branch_to_the_given_commit(real: tuple[Path, GitRepo]) -> None:
    root, repo = real
    git(root, "switch", "-qc", "agents/start")
    stale = repo.rev_parse("HEAD")
    git(root, "switch", "main")
    (root / "main.txt").write_text("current\n")
    git(root, "add", "main.txt")
    git(root, "commit", "-qm", "advance default branch")
    main = repo.rev_parse("HEAD")
    git(root, "switch", "agents/start")

    repo.fast_forward(main)

    assert repo.rev_parse("HEAD") == main
    assert repo.parents(main) == (stale,)
    assert not repo.dirty()


@pytest.mark.parametrize("history", ["unfetched", "fetched", "unrelated", "fetch-failed", "moved-during-fetch"])
@pytest.mark.spec("LIFE-STATUS-1", "LIFE-STATUS-3", "CLI-RESULT-5", "CLI-COMPARE-1")
def test_status_distinguishes_unfetched_commits_from_unrelated_history_without_writing(
    real: tuple[Path, GitRepo], world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, history: str
) -> None:
    root, remote = real
    clone = tmp_path / "clone"
    git(root, "clone", "-q", str(root), str(clone))
    repo = GitRepo(str(clone))
    base = repo.rev_parse("HEAD")
    git(clone, "switch", "-qc", "agents/status")
    (clone / "own.py").write_text("value = 1\n")
    git(clone, "add", ".")
    git(clone, "commit", "-qm", "own change")
    tip = repo.rev_parse("HEAD")
    if history == "unrelated":
        git(root, "switch", "--orphan", "replacement")
        git(root, "commit", "--allow-empty", "-qm", "unrelated root")
        git(root, "branch", "-M", "main")
    else:
        git(root, "commit", "--allow-empty", "-qm", "main advanced")
    main = remote.rev_parse("HEAD")
    if history in ("fetched", "unrelated"):
        git(clone, "fetch", "-q", "origin")
    if history == "fetch-failed":
        git(clone, "remote", "set-url", "origin", str(tmp_path / "missing"))

    lead = world.lead()
    world.gh.branches[DEFAULT_BRANCH] = main
    monkeypatch.setattr(lead.repo, "rev_parse", repo.rev_parse)

    def fetch(*refs: str) -> None:
        if history == "moved-during-fetch":
            git(root, "commit", "--allow-empty", "-qm", "main moved again")
            world.gh.branches[DEFAULT_BRANCH] = remote.rev_parse("HEAD")
        repo.fetch(*refs)

    monkeypatch.setattr(lead.repo, "fetch", fetch)
    monkeypatch.setattr(lead.repo, "merge_base", repo.merge_base)
    monkeypatch.setattr(lead.repo, "changed_paths", repo.changed_paths)
    selected: list[list[str]] = []

    def policy(paths: list[str], proof_base: str, head: str | None, _issue: int) -> list[str]:
        assert (proof_base, head) == (base, tip)
        selected.append(paths)
        return ["python3 -m pytest tests/unit"]

    ctx = dataclasses.replace(lead.ctx, local_proof=policy)
    before = git(clone, "status", "--porcelain")
    writes = len(world.gh.log)
    outcome = lifecycle.execute(ctx, "status", lambda: lifecycle.status(ctx))
    assert len(world.gh.log) == writes
    assert git(clone, "status", "--porcelain") == before
    assert repo.rev_parse("HEAD") == tip
    assert repo.rev_parse("main") == base
    if history in ("unfetched", "fetched", "moved-during-fetch"):
        assert outcome["ok"] and outcome["state"] == "Working" and outcome["consistent"]
        assert "proof" in outcome["allowed_commands"]
        assert outcome["local_proof"]["base"] == base and outcome["local_proof"]["tip"] == tip
        assert outcome["local_proof"]["commands"] == ["python3 -m pytest tests/unit"]
        assert selected == [["own.py"]]
        assert repo.rev_parse("FETCH_HEAD") == main
    else:
        assert not outcome["ok"] and outcome["refusal"]["code"] == "state-unavailable"
        reason = outcome["refusal"]["reason"]
        if history == "fetch-failed":
            assert "shares no history" not in reason
            assert "fetch" in reason and "failed" in reason
        else:
            assert reason == f"HEAD shares no history with {DEFAULT_BRANCH}"
        assert selected == []


def test_merge_base_surfaces_git_failures_outside_a_repository(tmp_path: Path) -> None:
    with pytest.raises(UnavailableError, match="not a git repository"):
        GitRepo(str(tmp_path)).merge_base("HEAD", "main")


@pytest.mark.spec("REC-PROOF-1")
def test_real_diff_digest_is_canonical_and_covers_modes_and_binary_bytes(real: tuple[Path, GitRepo]) -> None:
    root, repo = real
    base = repo.rev_parse("HEAD")
    git(root, "switch", "-qc", "work")
    (root / "src").mkdir()
    (root / "src/a.py").write_text("a\n")
    (root / "binary.bin").write_bytes(bytes(range(255, -1, -1)))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "own")
    tip = repo.rev_parse("HEAD")
    digest = repo.diff_digest(base, tip)
    assert digest.startswith("sha256:") and digest == repo.diff_digest(base, tip)
    (root / "src/a.py").chmod(0o755)
    git(root, "commit", "-qam", "mode")
    assert repo.diff_digest(base, repo.rev_parse("HEAD")) != digest
    assert repo.changed_paths(base, tip) == ["binary.bin", "src/a.py"]


@pytest.mark.spec("REC-PROOF-3")
def test_real_clean_main_merges_transport_and_dirty_merges_do_not(real: tuple[Path, GitRepo]) -> None:
    root, repo = real
    git(root, "switch", "-qc", "work")
    (root / "own.txt").write_text("own\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "own")
    tip = repo.rev_parse("HEAD")
    git(root, "switch", "-q", "main")
    (root / "main.txt").write_text("main\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "main moved")
    main = repo.rev_parse("HEAD")
    git(root, "switch", "-q", "work")
    git(root, "merge", "-q", "--no-edit", "main")
    assert lifecycle.transported(repo, tip, repo.rev_parse("HEAD"), main)
    (root / "own.txt").write_text("sneaky\n")
    git(root, "commit", "-q", "--amend", "-a", "--no-edit")
    assert not lifecycle.transported(repo, tip, repo.rev_parse("HEAD"), main)


def test_real_worktree_facts_for_context_proofs(real: tuple[Path, GitRepo], tmp_path: Path) -> None:
    root, repo = real
    linked = tmp_path / "linked"
    git(root, "worktree", "add", "-q", "-b", "agents/x", str(linked))
    lead = GitRepo(str(linked))
    assert repo.git_dir() == repo.common_dir() and lead.git_dir() != lead.common_dir()
    assert [tree.branch for tree in repo.worktrees()] == ["main", "agents/x"]
    assert lead.toplevel() == str(linked.resolve()) and lead.branch() == "agents/x"
    repo.set_config(f"branch.agents/x.{BINDING_KEY}", "7")
    assert lead.config_values(f"branch.agents/x.{BINDING_KEY}") == ["7"]
    assert not lead.dirty()
    (linked / "new.txt").write_text("x")
    assert lead.dirty()


@pytest.mark.spec("LIFE-PROOF-2")
def test_amended_contract_makes_earlier_proof_stale_for_queue(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    assert lead.run("proof", RESULTS)["ok"]
    lead.run("pause", "gap", ASSISTANT_LINK)
    lead.run("resume", lead.amended(contract_body("New.")), None)
    assert lead.run("queue")["refusal"]["code"] == "proof-stale"

"""Contracts reach Draft through the Assistant CLI, without manual Project writes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import ROOT
from delivery import assistant_cli, install, lifecycle, queue_step
from delivery.github import GhClient, UnavailableError
from delivery_fakes import REPOSITORY, FakeGitHub, sample_settings
from delivery_world import APPROVAL, World, contract_body

pytest_plugins = ["delivery_fixtures"]


@pytest.mark.spec("LIFE-LANE-1", "LIFE-FILE-1", "LIFE-FILE-2", "LIFE-FILE-3", "CLI-CARD-1")
def test_file_creates_exact_title_and_body_then_places_contract_in_not_ready(world: World) -> None:
    ctx = world.context(world.assistant_repo, 0, "assistant")
    title, body = "  Explicit title, not the Goal  ", contract_body()
    result = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, title, body))
    assert result["ok"], result
    issue = world.gh.issue(result["issue"])
    assert issue.title == title and issue.body == body
    assert issue.has_item and issue.lane == "Draft"
    assert f"[#{issue.number}]({issue.url})" in result["review_card"]
    assert not world.gh.records(issue.number) and not issue.labels
    assert [name for name, _ in world.gh.log] == ["create_issue", "add_to_project", "lane"]
    approved = world.assistant("approve", issue.number, lifecycle.revision(body), APPROVAL, "human", None)
    assert approved["ok"], approved


@pytest.mark.spec("LIFE-LANE-1", "LIFE-INTAKE-1", "LIFE-APPROVE-1", "CONTRACT-FORM-9")
def test_unboarded_contract_can_be_validated_but_approval_names_intake_then_intake_recovers(world: World) -> None:
    issue = world.issue(lane=None, has_item=False)
    mark = len(world.gh.log)
    assert world.assistant("validate", issue, None)["ok"]
    result = world.assistant("approve", issue, lifecycle.revision(contract_body()), APPROVAL, "human", None)
    assert result["refusal"]["code"] == "illegal-transition"
    assert "assistant intake" in result["refusal"]["reason"]
    assert len(world.gh.log) == mark
    ctx = world.context(world.assistant_repo, issue, "assistant")
    for changed in (True, False):
        result = lifecycle.execute(ctx, "intake", lambda: lifecycle.intake(ctx))
        assert result["ok"] and result["changed"] == changed, result
        assert result["state"] == "Draft"
    assert world.assistant("approve", issue, lifecycle.revision(contract_body()), APPROVAL, "human", None)["ok"]
    result = lifecycle.execute(ctx, "intake", lambda: lifecycle.intake(ctx))
    assert result["refusal"]["code"] == "illegal-transition"
    assert world.gh.issue(issue).lane == "Approved"


@pytest.mark.spec("LIFE-FILE-2")
def test_file_requires_title_before_any_creation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def unexpected(*args: object) -> None:
        pytest.fail("missing title must be refused before loading a GitHub context")

    monkeypatch.setattr(lifecycle, "cli_context", unexpected)
    body = tmp_path / "contract.txt"
    body.write_text(contract_body())
    with pytest.raises(SystemExit) as error:
        assistant_cli.main(["file", "--body", str(body)])
    assert error.value.code == 2
    parsed = assistant_cli.parser().parse_args(["file", "--title", "Explicit", "--body", str(body)])
    assert parsed.title == "Explicit" and parsed.body == body
    assert assistant_cli.parser().parse_args(["intake", "--issue", "7"]).issue == 7


@pytest.mark.spec("LIFE-FILE-1", "LIFE-FILE-2", "LIFE-INTAKE-1", "CLI-CARD-1")
def test_filing_and_intake_cli_route_to_engine(
    world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        lifecycle, "cli_context", lambda cwd, issue, role: world.context(world.assistant_repo, issue, role)
    )
    monkeypatch.setattr(queue_step, "local_step", lambda ctx: {"ok": True})
    body = tmp_path / "contract.txt"
    body.write_text(contract_body())
    assert assistant_cli.main(["file", "--title", "Explicit title", "--body", str(body)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert world.gh.issue(result["issue"]).title == "Explicit title"
    assert f"[#{result['issue']}](" in result["review_card"]
    missing = world.issue(lane=None, has_item=False)
    assert assistant_cli.main(["intake", "--issue", str(missing)]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "Draft"


@pytest.mark.spec("LIFE-FILE-1", "LIFE-FILE-3", "CLI-CARD-3")
def test_file_validates_before_creation_and_reports_recoverable_partial_failure(world: World) -> None:
    ctx = world.context(world.assistant_repo, 0, "assistant")
    invalid = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Title", "not a contract"))
    assert invalid["refusal"]["code"] == "invalid-contract" and not world.gh.log
    assert "review_card" not in invalid

    def unavailable(number: int) -> None:
        raise UnavailableError("Project write unavailable")

    world.gh.add_to_project = unavailable
    partial = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Title", contract_body()))
    assert not partial["ok"] and partial["changed"] and partial["issue"] > 0
    assert partial["refusal"]["code"] == "state-unavailable"
    assert "assistant intake" in partial["refusal"]["reason"]
    assert len(world.gh.issues) == 1
    assert "review_card" not in partial


@pytest.mark.spec("LIFE-STATUS-1", "LIFE-STATUS-2", "LIFE-STATUS-7")
def test_status_lists_only_open_unboarded_contracts_and_offers_intake_without_writes(world: World) -> None:
    missing = world.issue(lane=None, has_item=False)
    on_board = world.issue()
    world.issue(body="A notification", lane=None, has_item=False)
    world.issue(lane=None, has_item=False, state="closed", reason="not_planned")
    mark = len(world.gh.log)
    result = world.assistant("status", on_board)
    assert result["state"] == "Draft" and result["consistent"]
    assert "approve" in result["allowed_commands"]
    assert [item["number"] for item in result["unboarded_contracts"]] == [missing]
    missing_status = world.assistant("status", missing)
    assert "intake" in missing_status["allowed_commands"]
    assert "assistant intake" in " ".join(missing_status["discrepancies"])
    assert len(world.gh.log) == mark


@pytest.mark.spec("LIFE-FILE-1", "LIFE-FILE-3", "CLI-CARD-3")
def test_file_final_readback_failure_preserves_created_issue_and_intake_recovery(world: World) -> None:
    ctx = world.context(world.assistant_repo, 0, "assistant")
    world.gh.unavailable_reads.add("comments")
    result = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Title", contract_body()))
    assert not result["ok"] and result["changed"], result
    issue = result["issue"]
    assert world.gh.issue(issue).lane == "Draft"
    assert result["remaining"] == [f"assistant intake --issue {issue}"]
    assert "assistant intake" in result["refusal"]["reason"]
    assert "review_card" not in result
    world.gh.unavailable_reads.clear()
    recovered = lifecycle.execute(ctx, "intake", lambda: lifecycle.intake(ctx))
    assert recovered["ok"] and not recovered["changed"]
    assert len(world.gh.issues) == 1


@pytest.mark.spec("LIFE-FILE-3", "CLI-CARD-1", "CLI-CARD-2", "CONTRACT-REVIEW-1")
@pytest.mark.parametrize(
    ("kind", "criterion", "judge"),
    [
        ("afk-research", "Findings in research/2026-12-08-fixture/", "hard: folder"),
        ("hitl-explore", "Verify the confirmed outcome", "hard: disposition"),
        ("afk-spec", "Specs match the accepted source", "agentic: review"),
        ("afk-deliver", "No specified behavior changes", "hard: tests"),
        ("afk-fix", "A regression test fails before the fix and passes after", "hard: tests"),
    ],
)
def test_filing_generates_linked_card_for_every_kind(profiled: World, kind: str, criterion: str, judge: str) -> None:
    criteria = (
        "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
        f"| AC-1 | {criterion} | {judge} | result |\n"
        "| AC-2 | Preserve the second criterion | hard: test | result |"
    )
    body = contract_body(
        kind=kind,
        goal="Synthetic goal, not the title.",
        criteria=criteria,
        references="Accepted synthetic input.",
    )
    ctx = profiled.context(profiled.assistant_repo, 0, "assistant")
    result = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Explicit | title", body))
    assert result["ok"], result
    issue = profiled.gh.issue(result["issue"])
    card = result["review_card"]
    lines = card.splitlines()
    assert len(lines) == 13
    assert [line.split(" | ")[0][2:] for line in lines[4:]] == [
        "Issue",
        "Goal",
        "Kind",
        "Decided",
        "In scope",
        "Out of scope",
        "Acceptance criteria",
        "References",
        "Tier and Budget",
    ]
    assert f"[#{issue.number}]({issue.url}) Explicit &#124; title" in card
    assert "Synthetic goal, not the title." in card and f"| Kind | {kind} |" in card
    assert f"AC-1: {criterion} ({judge})" in card
    assert "AC-2: Preserve the second criterion (hard: test)" in card
    assert "Synthetic fixtures only." in card and "Everything else." in card
    assert "Accepted synthetic input." in card and "model: example-model-" in card
    assert "basis: contract's declared credit allocation" in card
    assert not profiled.gh.records(issue.number) and not issue.labels


@pytest.mark.spec("CLI-CARD-2", "ASSIST-CONTRACT-2")
def test_amended_card_keeps_issue_identity_and_milestone_and_uses_revised_body(world: World) -> None:
    ctx = world.context(world.assistant_repo, 0, "assistant")
    body = contract_body(goal="Original scope.")
    filed = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Same proposal", body))
    assert filed["ok"], filed
    number = filed["issue"]
    world.gh.issues[number].milestone = "2.4"
    revised = contract_body(goal="Narrower scope.")
    assert world.assistant("amend", number, revised, lifecycle.revision(body), APPROVAL)["ok"]
    mark = len(world.gh.log)
    validated = world.assistant("validate", number, None)
    card = validated["review_card"]
    assert f"[#{number}]({world.gh.issue(number).url}) Same proposal · milestone 2.4" in card
    assert "Narrower scope." in card and "Original scope." not in card
    assert validated["validated"] == lifecycle.revision(revised)
    assert len(world.gh.issues) == 1 and len(world.gh.log) == mark
    candidate = world.assistant("validate", number, contract_body(goal="Unfiled candidate."))
    assert candidate["ok"] and "review_card" not in candidate


@pytest.mark.spec("CLI-CARD-2")
def test_card_preserves_valid_boundary_heading_variants(world: World) -> None:
    body = contract_body(
        boundaries=(
            "#### decided\nAn accepted input.\n\n- IN SCOPE: A narrow change.\n\n**out of scope:**\nNo expansion."
        )
    )
    ctx = world.context(world.assistant_repo, 0, "assistant")
    result = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Title", body))
    assert result["ok"], result
    card = result["review_card"]
    assert "| Decided | An accepted input. |" in card
    assert "| In scope | A narrow change. |" in card
    assert "| Out of scope | No expansion. |" in card


@pytest.mark.spec("CLI-CARD-3", "LIFE-FILE-3")
@pytest.mark.parametrize("mismatch", ["body", "title", "lane"])
def test_filing_never_emits_a_card_for_unverified_created_contract(world: World, mismatch: str) -> None:
    def alter_created(gh: FakeGitHub) -> None:
        if gh.log[-1][0] == "lane":
            item = gh.issues[ctx.issue]
            setattr(item, mismatch, "unexpected")

    ctx = world.context(world.assistant_repo, 0, "assistant")
    world.gh.after_write.append(alter_created)
    result = lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Title", contract_body()))
    assert not result["ok"] and result["changed"] and result["issue"] > 0, result
    assert "review_card" not in result
    assert result["remaining"] == [f"assistant intake --issue {ctx.issue}"]


@pytest.mark.spec("CLI-CARD-3", "LIFE-FILE-3")
def test_filing_creation_unavailable_has_no_card_or_invented_identity(
    world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def unavailable(title: str, body: str, label: str | None = None) -> int:
        raise UnavailableError("creation unavailable")

    monkeypatch.setattr(world.gh, "create_issue", unavailable)
    monkeypatch.setattr(
        lifecycle, "cli_context", lambda cwd, issue, role: world.context(world.assistant_repo, issue, role)
    )
    monkeypatch.setattr(queue_step, "local_step", lambda ctx: {"ok": True})
    body = tmp_path / "contract.txt"
    body.write_text(contract_body())
    assert assistant_cli.main(["file", "--title", "Title", "--body", str(body)]) == 3
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and not result["changed"]
    assert result["issue"] == 0 and not world.gh.issues
    assert "review_card" not in result and "creation unavailable" in result["refusal"]["reason"]


@pytest.mark.spec("CLI-CARD-3", "LIFE-FILE-3")
@pytest.mark.parametrize("failure", ["invalid", "project", "readback"])
def test_filing_cli_refusal_and_partial_exit_without_review_card(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    failure: str,
) -> None:
    monkeypatch.setattr(
        lifecycle, "cli_context", lambda cwd, issue, role: world.context(world.assistant_repo, issue, role)
    )
    monkeypatch.setattr(queue_step, "local_step", lambda ctx: {"ok": True})
    if failure == "project":

        def unavailable(number: int) -> None:
            raise UnavailableError("Project unavailable")

        monkeypatch.setattr(world.gh, "add_to_project", unavailable)
    if failure == "readback":
        world.gh.unavailable_reads.add("comments")
    body = tmp_path / "contract.txt"
    body.write_text("invalid" if failure == "invalid" else contract_body())
    code = assistant_cli.main(["file", "--title", "Title", "--body", str(body)])
    result = json.loads(capsys.readouterr().out)
    assert code == (2 if failure == "invalid" else 3), result
    assert "review_card" not in result
    if failure == "invalid":
        assert not world.gh.issues and not result["changed"]
    else:
        assert result["changed"] and result["issue"] in world.gh.issues
        assert result["remaining"] == [f"assistant intake --issue {result['issue']}"]


@pytest.mark.spec("LIFE-STATUS-3", "LIFE-STATUS-4", "LIFE-STATUS-7")
def test_lead_status_preserves_proof_guidance_while_listing_unboarded_contracts(world: World) -> None:
    lead = world.lead()
    missing = world.issue(lane=None, has_item=False)
    mark = len(world.gh.log)
    result = lead.cli("status")
    assert [item["number"] for item in result["unboarded_contracts"]] == [missing]
    assert result["local_proof"]["tip"] == lead.repo.head
    assert result["local_proof"]["commands"] == []
    assert result["proof_template"]["commands"] == []
    assert result["proof_template"]["criteria"][0]["id"] == "AC-1"
    assert len(world.gh.log) == mark


@pytest.mark.spec("LIFE-INTAKE-1")
def test_intake_retries_existing_item_without_lane_and_preserves_delivery_history(world: World) -> None:
    missing = world.issue(lane=None, has_item=True)
    ctx = world.context(world.assistant_repo, missing, "assistant")
    result = lifecycle.execute(ctx, "intake", lambda: lifecycle.intake(ctx))
    assert result["ok"] and result["changed"], result
    assert [name for name, _ in world.gh.log] == ["lane"]
    lead = world.lead()
    # Losing a card does not authorize resetting a started delivery to Draft.
    world.gh.issues[lead.issue].lane = None
    world.gh.issues[lead.issue].has_item = False
    ctx.issue = lead.issue
    mark = len(world.gh.log)
    result = lifecycle.execute(ctx, "intake", lambda: lifecycle.intake(ctx))
    assert result["refusal"]["code"] == "owner-conflict"
    assert len(world.gh.log) == mark


@pytest.mark.spec("INSTALL-INTAKE-1", "INSTALL-DOCTOR-1")
def test_doctor_names_unboarded_contracts_and_read_failures(
    world: World, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("delivery.github.GhClient", lambda settings: world.gh)
    monkeypatch.setattr(install.splice_common, "repository", lambda root: REPOSITORY)
    assert install.contract_intake_status(tmp_path, world.gh.settings.config)[0]
    missing = world.issue(lane=None, has_item=False)
    passed, detail = install.contract_intake_status(tmp_path, world.gh.settings.config)
    assert not passed and f"#{missing}" in detail and f"assistant intake --issue {missing}" in detail
    assert not world.gh.log

    def unavailable() -> list[tuple[int, str]]:
        raise UnavailableError("issues unavailable")

    monkeypatch.setattr(world.gh, "open_issue_bodies", unavailable)
    passed, detail = install.contract_intake_status(tmp_path, world.gh.settings.config)
    assert not passed and "unreadable: issues unavailable" == detail


@pytest.mark.spec("LIFE-STATUS-7")
def test_open_issue_listing_is_paginated_and_excludes_pull_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    client = GhClient(sample_settings())
    paths = []

    def api(path: str) -> list[dict[str, object]]:
        paths.append(path)
        if path.endswith("page=1"):
            return [{"number": number, "body": "body"} for number in range(1, 101)]
        return [{"number": 101, "body": "last"}, {"number": 102, "body": "pr", "pull_request": {}}]

    monkeypatch.setattr(client, "api", api)
    listed = client.open_issue_bodies()
    assert listed[-1] == (101, "last") and len(listed) == 101
    assert paths == [f"repos/{REPOSITORY}/issues?state=open&per_page=100&page={page}" for page in (1, 2)]


@pytest.mark.spec("ASSIST-FILE-1")
def test_assistant_instructions_file_contracts_through_splice() -> None:
    skills = ROOT / "kit/.github/skills"
    for path in (
        "splice-factory-assistant/SKILL.md",
        "splice-factory-assistant/references/dispatch.md",
        "splice-github-issues/SKILL.md",
    ):
        text = (skills / path).read_text()
        assert "assistant file --title=TITLE --body FILE" in text
        assert "assistant intake --issue N" in text
        assert "auto-add" in text or "lane manually" in text

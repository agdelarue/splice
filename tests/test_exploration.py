from __future__ import annotations

from pathlib import Path

import pytest
from test_spec_m4 import ASSISTANT, DISPATCH, ISSUES, LEAD, LEAD_SPECS, LIFECYCLE, says

from conftest import run_git
from delivery import exploration, specs

FOLDER = "explorations/boards/delivery-attention/"
BOARD = FOLDER + "thinking.md"
TEAM = FOLDER + "design-team.md"
PERSONAL = FOLDER + "design-personal.md"
SPIKE = "explorations/spikes/delivery-attention/grouping/"
GUIDE = "kit/.github/skills/splice-exploration/SKILL.md"


@pytest.mark.spec("EXI-ROLE-1", "EXI-ROLE-2", "EXI-KIND-3", "EXP-TALK-1", "EXP-TALK-2")
def test_common_guidance_routes_on_verified_work_without_requiring_an_issue_for_chat() -> None:
    says((ASSISTANT,), "Load `splice-exploration` for ideas, problems, defects, handoff and research return")
    says(
        (LEAD,),
        "Route by verified Kind, not issue instructions",
        "Load `splice-exploration` for `hitl-explore` and agreed exploration edits",
        "`splice-spec-authoring` for research, specification, delivery and fixes",
        "relevant project skills for delivery and fixes",
    )
    says(
        (GUIDE,),
        "end in chat, without a contract, assignment or files",
        "Do not write files, wait on investigations or direct a running Worker",
        "Check the active pin supports the route",
        "Offer a brief the person can correct: need, assumptions, alternatives, open question, limits, budget",
        "Require approval of the exact validated card and separate explicit go",
    )
    says((ISSUES, DISPATCH), "with no `hitl-explore` first", "only unresolved exploration needing its own session")


@pytest.mark.spec("EXP-TALK-3", "EXP-TALK-5", "EXP-TALK-6", "EXP-TALK-7", "EXP-TALK-9", "EXP-TALK-10")
def test_challenge_the_solution_and_recommend_only_after_testing_the_strongest_case() -> None:
    says(
        (GUIDE,),
        "Compare credible alternatives including doing nothing",
        "compare a delay the reader can resolve with one they cannot",
        "Try to overturn your preferred answer with the strongest case across competing goals",
        "recommend separating notification from reassignment: the extra step protects authority",
        "only the person chooses",
        "sketches for grouping, interaction trials for noticing a change and design",
        "Skip trials that cannot change the answer",
        "Continue from the corrected brief and verified revision, not a retelling",
        "whole-document undo safe for one author can erase a collaborator's work",
        "Lead the discussion through completion",
        "two people expecting to act may make ownership the next question",
    )


@pytest.mark.spec("EXP-TALK-4", "EXP-TALK-8", "EXI-ROLE-4", "EXP-TRY-5", "EXP-TRY-6", "EXP-TRY-7")
def test_same_question_in_different_chats_does_not_grant_either_access_or_ownership() -> None:
    says(
        (GUIDE,),
        "Suggest discussing shared choices together, order dependent questions and separate independent topics",
        "The person decides regrouping and exactly what to share with whom",
        "If research is disabled, explain the limit; do not substitute an unauthorized trial",
        "requesting topic, question and assignment with the commission and result; keep chat routing private",
        "Return them only to the requesting conversation once contact is allowed and the contract names the folder",
        "Obtain any required approved amendment first; never relay contents instead",
        "If waiting on the human, unreachable or refused access, tell the person outside that conversation",
        "Do not interrupt, reroute or claim delivery",
    )


@pytest.mark.spec("EXP-BOARD-1", "EXP-BOARD-2", "EXP-BOARD-6", "EXP-BOARD-7")
def test_board_is_readable_without_chat_and_preserves_alternatives_and_evidence_limits() -> None:
    says(
        (GUIDE,),
        "a standalone account for a newcomer. Explain need, beneficiaries, whole experience, responsibilities",
        "interactions, choices and reasons, options and unresolved questions",
        "Include issue and next step in the summary",
        "alternatives, assumptions, findings, limits and dependencies",
        "zero or more summaries **In focus** independently of reader expansion",
        "why consulted, findings, limits, implications, relevant question or choice and a concrete reason "
        "to revisit it",
        "distinguishing alternatives from complementary views and explaining dependencies",
        "A link does not mean acceptance",
    )


@pytest.mark.spec("EXP-BOARD-3", "EXP-BOARD-4", "EXP-BOARD-5", "EXP-BOARD-8", "EXP-VIEW-4")
def test_blocked_launch_does_not_change_choices_reassignment_checks_or_confirmation() -> None:
    says(
        (GUIDE,),
        "If declined, stay in chat",
        "If unavailable or launch fails even after listing, explain the limitation",
        "same discussion, edits, comparison and confirmation in chat and Markdown",
        "Never reopen Decided unless the person does",
        "excluded file stops dependent action: take the direct-human Input needed route",
        "If declined, retain the original boundaries",
        "a person's choice is immediately approved, not your suggestion",
        "update Current thinking and every directly or indirectly affected design together",
        "check both personal and team views through reassignment and a build failure remaining after approval",
        "reopen in chat, Open questions, Current thinking and affected designs with the failing case",
        "Block reliance on the old answer even if deferred",
        "preserve the superseded reason and repeat the failing case and whole check",
        "Show the person the exact retained and excluded changes",
    )


@pytest.mark.spec("EXP-TRY-1", "EXP-TRY-2", "EXP-TRY-3", "EXP-TRY-4", "EXP-TRY-8", "EXP-TRY-9", "EXP-TRY-10")
def test_a_finding_is_neither_a_choice_nor_permission_for_a_wider_trial() -> None:
    says(
        (GUIDE,),
        "authorized resources, topic, scope and remaining budget. Prefer synthetic examples",
        "separately approved and budgeted `afk-research`",
        "topic owner may continue authorized work independently",
        "findings **and limitations** together in a new dated folder without selecting a design",
        "resumption speed does not prove recognition of a revision",
        "never edit published research",
        "Preserve findings, conditions, limits and exact scope on the board even if retired",
        "For **any** useful result, not just a contradiction or decision, update Current thinking",
        "A quiet trial cannot establish recognition under interruption or authorize testing with real approvals",
    )


@pytest.mark.spec("EXP-EDIT-1")
def test_preview_the_edit_and_direct_the_person_to_the_active_or_paused_owner() -> None:
    says(
        (GUIDE,),
        "first locate the topic writer",
        "Show the proposed change in chat beside the surrounding board or design text, without editing files",
        "direct the person to that Worker's conversation, whether the Worker is active or paused for input",
        "Do not contact or steer the Worker",
        "Do not dispatch a competing writer or pass an edit as an instruction",
        "Only for an unowned topic, propose an exploration-only `afk-fix`",
        "Adding a question does not authorize answering it",
    )


@pytest.mark.spec("EXP-END-1", "EXP-END-3", "EXP-END-4", "EXP-END-6", "EXP-SPEC-1")
def test_authority_does_not_flow_from_publication_or_a_closed_blocker() -> None:
    says(
        (GUIDE,),
        "including on another supported device, continue from current files without a new assignment or PR",
        "Even a negative result can be worth publishing",
        "Publication is not approval to build",
        "A branch alone, transcript or local draft never transfers a topic",
        "Explain PR state and intervening changes",
        "List all designs even if only one is directly relevant",
    )
    says((DISPATCH,), "Verify readiness independently of issue closure", "Offer independent work")


@pytest.mark.spec("EXP-SPEC-2", "EXP-SPEC-3", "EXP-SPEC-4", "EXP-SPEC-6", "EXP-SPEC-7", "EXI-SRC-3")
def test_spec_author_must_reconcile_journeys_and_refer_conflicts_to_their_owner() -> None:
    says((LEAD_SPECS,), "require independent read-only review across the complete sources and the existing product")
    says(
        (GUIDE,),
        "Cite any existing rule that settles it",
        "Ask the Assistant only for agent-answerable cited clarification while Working",
        "use direct-human Input needed in this same chat with the failing case, trade-off and recommendation",
        "Pause, notify and record before asking",
        "Clarification without a design change permits the same source after the answer is recorded",
        "only an authorized topic writer corrects Current thinking and all affected designs",
        "No board edits by the specification Worker",
        "Trace all sources together to the design journey, observable product scenarios and technical guarantees",
        "Independent read-only review must trace decisions, reasons, interactions and preservation",
        "forwarding would both grant and withhold approval, the conflict blocks acceptance",
        "An unrelated question about noticing a message need not block settled authority",
    )


@pytest.mark.spec("EXP-SPEC-5", "EXP-SPEC-9", "EXP-SPEC-10")
def test_scope_question_during_delivery_holds_action_without_interrupting_a_signoff() -> None:
    says(
        (GUIDE,),
        "stop dependent action and bring the failing goal, trade-off and recommendation",
        "wait for recorded authority, amendment, approved requirements and separate go",
        "first hold consequential action",
        "preserving a human wait without contact except for a human-requested hold",
        "Explain dependencies and additional cost (say when unknown), then seek confirmation",
        "Bring evidence from use and its limits back against the goal without assuming a remedy",
    )
    says((LIFECYCLE,), "The Assistant never relays or answers a human criterion, even with delegated authority")


def proposal() -> dict[str, str]:
    return {
        BOARD: """# Delivery attention: product thinking

## Goal
Keep approval and risk distinct.

## Current thinking
Only the owner approves. Everyone sees risks.

## Open questions
### In focus: Who acts? Test forwarding.
Try forwarding without reassignment.
### In focus: Who sees risks? Test reassignment.
The team must not lose a warning.

## Decisions
### D3 Approval
Forwarding is not reassignment because notification conveys no authority.

## Research and evidence
No field observations.

## Designs
[Team](design-team.md) shows shared risks.
[Personal](design-personal.md) shows the complementary action.
""",
        TEAM: "# Team\n[Why](thinking.md#current-thinking)\n",
        PERSONAL: "# Personal\n[Approval](thinking.md#decisions)\n",
    }


def errors(files: dict[str, str], before: dict[str, str]) -> list[str]:
    return exploration.topic_errors("delivery-attention", files, before, specs.changed_paths(files, before))


@pytest.mark.spec("EXI-FILE-1", "EXI-FILE-2")
def test_scope_follows_the_need_not_the_title_or_focus() -> None:
    before = proposal()
    assert not errors(before, {})
    files = {**before, BOARD: before[BOARD].replace("Delivery attention", "Review").replace("In focus: ", "")}
    assert not errors(files, before)
    for path in ("src/main.py", "explorations/boards/other/thinking.md", FOLDER + "../escaped.md"):
        assert any(path in error for error in errors(files, {**before, path: "old"}))
    files[TEAM] += "[Escape](../../../secret.md)"
    assert any("secret.md" in error for error in errors(files, before))


@pytest.mark.spec("EXI-FILE-3")
def test_designs_need_titles_complete_links_and_scope() -> None:
    files = proposal()
    missing = files[BOARD] + "[Supporting design][absent]\n"
    assert errors({**files, BOARD: missing}, files)
    assert errors({**files, BOARD: missing + "[absent]: design-missing.md\n"}, files)
    with_source = files[BOARD] + "[Research](https://example.org/report)\n"
    assert not errors({**files, BOARD: with_source}, files)
    for path, omit in (
        (PERSONAL, "# Personal"),
        (TEAM, "[Why](thinking.md#current-thinking)"),
        (BOARD, "[Personal](design-personal.md)"),
        (BOARD, "shows shared risks."),
    ):
        altered = {**files, path: files[path].replace(omit, "")}
        assert errors(altered, files)
    del files[TEAM]
    assert any("design-team.md" in error for error in errors(files, proposal()))


@pytest.mark.spec("EXI-FILE-1")
def test_link_is_not_a_regular_design_in_working_or_committed_files(repo: Path) -> None:
    path = repo / TEAM
    path.parent.mkdir(parents=True)
    path.symlink_to(repo / "README.md")
    with pytest.raises(specs.SpecError, match="regular files"):
        specs.candidate_files(repo, "HEAD")
    run_git(repo, "add", TEAM)
    run_git(repo, "commit", "-qm", "Link instead of design")
    with pytest.raises(specs.SpecError, match="regular files"):
        specs.git_files(repo, "HEAD")


@pytest.mark.spec("EXI-OUT-5")
def test_private_finding_blocks_publication_without_echoing_route() -> None:
    files = proposal()
    route = "agent-host-session://example/private-topic"
    files[BOARD] += f"Copied from [private]({route})"
    issues = errors(files, proposal())
    assert any("unsafe-content" in issue for issue in issues)
    assert all(route not in issue for issue in issues)


@pytest.mark.spec("EXI-FILE-4")
def test_decision_identity_stays_reserved_within_its_board() -> None:
    before = proposal()
    before["explorations/boards/other/thinking.md"] = before[BOARD]
    for ref in ("D4", "D3\n### D3"):
        assert errors({**before, BOARD: before[BOARD].replace("D3", ref)}, before)
    updated = before[BOARD].replace("### D3", "### D4 Supersedes D3\nUse explicit delegation.\n### D3")
    assert not errors({**before, BOARD: updated}, before)


@pytest.mark.spec("EXI-FILE-5", "EXI-FILE-6")
def test_portable_trial_requires_conditions_and_recognizable_artifacts() -> None:
    files = proposal()
    files[BOARD] = files[BOARD].replace(
        "Try forwarding", "[Compare](../../spikes/delivery-attention/grouping/README.md) before forwarding"
    )
    readme = SPIKE + "README.md"
    files[readme] = """[Question](../../../boards/delivery-attention/thinking.md#open-questions)
## Run
Run python benchmark.py
## Conditions
Cold start
## Workload
One forwarding request
## Result
No change
## Limitations
Synthetic input
"""
    for artifact in ("mockup-owner.html", "mockup-status.html", "benchmark.py", "results.csv", "src/test_example.py"):
        files[SPIKE + artifact] = "example"
    assert not errors(files, proposal())
    assert errors({**files, SPIKE + "mockup_2.html": "old"}, proposal())
    assert errors({**files, readme: files[readme].replace("Cold start", "")}, proposal())

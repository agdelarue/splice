"""Spec proof for the Delivery Lead's working rules in the shipped instruction text: the `hitl-` working mode, attempts
that wait on a question, and oracles never weakened to pass the attempt that weakened them."""

from __future__ import annotations

import pytest

from conftest import ROOT

LEAD = "kit/.github/skills/splice-delivery-lead/SKILL.md"
WORKING = "kit/.github/skills/splice-delivery-lead/references/working.md"
LIFECYCLE = "kit/.github/skills/splice-delivery-workflow/references/lifecycle.md"


def says(paths: tuple[str, ...], *phrases: str) -> None:
    """Every phrase appears in the shipped instruction files, whatever their line wrapping. SPLICE's instructions are
    SPLICE-owned files, installed in every repository from the kit (`kit/.github/`)."""
    assert all(path.startswith("kit/.github/") for path in paths), paths
    text = " ".join(" ".join((ROOT / path).read_text(encoding="utf-8").split()) for path in paths)
    assert [phrase for phrase in phrases if " ".join(phrase.split()) not in text] == []


@pytest.mark.spec("LEAD-HITL-1", "LEAD-HITL-2")
def test_a_hitl_lead_talks_in_plain_chat_one_topic_at_a_time() -> None:
    says(
        (LEAD, WORKING, LIFECYCLE),
        "`hitl-` in plain chat with the human, one topic at a time with your view and reason",
        "talk with the human in plain chat, one topic at a time, each with your view and the reason; keep blocking "
        "questions for the direct-human sequence",
        "use native question forms only for the five direct-human cases in Input needed, however simple or complex the "
        "choice",
        "In plain chat: a conversation, one topic at a time, each with your view and reason.",
        "Use native question forms only for the five direct-human cases in Input needed, whatever the choice's "
        "complexity.",
    )


@pytest.mark.spec("LEAD-HITL-3", "LEAD-HITL-5")
def test_a_hitl_lead_takes_every_decision_from_the_human_and_keeps_decided_closed() -> None:
    says(
        (LEAD, WORKING, LIFECYCLE),
        "every decision theirs, never reopening a Decided boundary unless they do",
        "Every decision comes from the human, never from your own answer or a sub-agent review: only the named "
        "human's own comment accepts a decision record.",
        "Never reopen a Decided boundary unless the human does.",
        "never reopen a Decided boundary unless the human does.",
    )


@pytest.mark.spec("LEAD-HITL-6")
def test_a_hitl_lead_uses_the_afk_routes_to_the_assistant() -> None:
    says(
        (WORKING, LIFECYCLE),
        "Use the same routes as an `afk-` Lead: cited clarifications from the Assistant while Working (a preference "
        "the human already recorded), the Assistant notification before your form, and your completion report; never "
        "ask the Assistant to invent the human's preference.",
        "Clarifications, notifications and your completion report reach the Assistant as for `afk-`",
    )


@pytest.mark.spec("LEAD-PERSIST-6")
def test_a_pending_question_is_no_failed_attempt() -> None:
    says(
        (WORKING,),
        "A pending question is not a failed attempt: an attempt waiting on an answer from the human or the Assistant "
        "does not count toward reframing.",
    )


@pytest.mark.spec("LEAD-ORACLE-1")
def test_the_lead_never_weakens_an_oracle_to_pass_the_same_attempt() -> None:
    says(
        (WORKING,),
        "never weaken a test, oracle or pass bar mid-attempt and benefit from it in the same attempt.",
        "proof binds to your own diff, so the correction makes earlier proof stale and the criteria are proven again "
        "against it.",
        "A criterion's pass bar changes only through an amendment.",
    )

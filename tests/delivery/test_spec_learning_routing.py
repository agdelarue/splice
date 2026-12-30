"""SPLICE-owned learnings: `fix_owner: splice`, the digest's own section, and entries that reappear until the human
reports them to SPLICE or rejects them."""

from __future__ import annotations

from typing import Any

import pytest

from conftest import ROOT
from delivery import digest, lifecycle
from delivery.github import Comment
from delivery_world import DECIDE, LEARNING, Lead, World

pytest_plugins = ["delivery_fixtures"]

SPLICE_ENTRY = {**LEARNING, "category": "harness", "what": "The gate needed a canary", "fix_owner": "splice"}


def closed(world: World, entries: list[dict[str, str]]) -> Lead:
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    assert lead.close(entries)["ok"]
    return lead


def outcome(world: World, issue: int, entry: int, result: str, source: str) -> dict[str, Any]:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return lifecycle.execute(ctx, "learning-outcome", lambda: lifecycle.learning_outcome(ctx, entry, result, source))


class Comments:
    """The repository-wide comments read the digest makes, over the fake GitHub."""

    def __init__(self, world: World) -> None:
        self.gh = world.gh

    def repository_comments(self, _since: str | None = None) -> list[tuple[int, Comment]]:
        return [(number, comment) for number in self.gh.issues for comment in self.gh.comments(number)]


def rendered(world: World, included: list[int]) -> str:
    trusted = world.gh.settings.trusted_authors
    records = {number: digest.recorded(world.gh, number, trusted) for number in included}  # type: ignore[arg-type]
    return digest.render("octo/app", included, records, digest.splice_items(Comments(world), trusted))  # type: ignore[arg-type]


@pytest.mark.spec("LEARN-SPLICE-1")
@pytest.mark.parametrize("owner", ["SPLICE core", "SPLICE", "skills/splice-delivery-lead", "splice.py engine"])
def test_close_refuses_splice_core_named_another_way(world: World, owner: str) -> None:
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    refused = lead.close([{**SPLICE_ENTRY, "fix_owner": owner}])
    assert refused["refusal"]["code"] == "invalid-learnings" and "exactly `splice`" in refused["refusal"]["reason"]
    assert not [r for r in world.gh.records(lead.issue) if r["kind"] == "learnings"]
    assert lead.close([{**LEARNING, "fix_owner": ".splice/config.json"}, SPLICE_ENTRY])["ok"]
    rules = " ".join((ROOT / LIFECYCLE).read_text().split())
    assert "exactly `splice` when only a change to SPLICE itself would fix it" in rules


@pytest.mark.spec("LEARN-SPLICE-2")
def test_the_digest_lists_splice_entries_in_their_own_section(world: World) -> None:
    lead = closed(world, [LEARNING, SPLICE_ENTRY])
    body = rendered(world, [lead.issue])
    core = body.split("## SPLICE core", 1)[1].split("\n## ", 1)[0]
    assert f"#{lead.issue} SPLICE entry 1 (harness): The gate needed a canary" in core
    assert "**Not yet reported**." in core and "SPLICE core: 1 (1 not yet reported)" in body
    assert "## harness" not in body and "The unit suite waited on a stub" in body.split("## slow-or-flaky", 1)[1]
    assert "never made by editing SPLICE's files here" in core and "drafts an issue for SPLICE's repository" in core
    assert "afk-research" not in core


@pytest.mark.spec("LEARN-SPLICE-3", "LEARN-SPLICE-4", "CLI-REFUSE-1")
def test_unsettled_splice_entries_reappear_until_an_outcome_is_recorded(world: World) -> None:
    earlier = closed(world, [SPLICE_ENTRY, {**SPLICE_ENTRY, "what": "Second idea"}])
    later = closed(world, [LEARNING])
    body = rendered(world, [later.issue])
    assert body.count("(from an earlier digest)") == 2 and f"#{earlier.issue} SPLICE entry 2" in body
    link = "https://github.com/agdelarue/splice/issues/9"
    for elsewhere in ("https://github.com/octo/app/issues/9", "https://github.com/agdelarue/splice/pull/9", "reported"):
        refused = outcome(world, earlier.issue, 1, "reported", elsewhere)
        assert (
            refused["refusal"]["code"] == "invalid-learnings"
            and "agdelarue/splice/issues/<number>" in (refused["refusal"]["reason"])
        )
    assert outcome(world, earlier.issue, 1, "reported", link)["ok"]
    again = outcome(world, earlier.issue, 1, "reported", link)
    assert again["ok"] and not again["changed"]
    for refused in (
        outcome(world, earlier.issue, 1, "rejected", "Not worth it"),
        outcome(world, earlier.issue, 3, "rejected", "No such entry"),
    ):
        assert refused["refusal"]["code"] == "invalid-learnings"
    assert outcome(world, earlier.issue, 2, "rejected", "The human decided it is project-specific")["ok"]
    assert "## SPLICE core" not in rendered(world, [later.issue])
    shown = rendered(world, [earlier.issue, later.issue])
    assert f"Reported: {link}." in shown and "Rejected: The human decided it is project-specific." in shown
    recorded = next(r for r in world.gh.records(earlier.issue) if r["kind"] == "learning-outcome")
    assert recorded["outcome"]["source"] == link
    # Records an earlier release wrote with another link stay readable: only writing requires the SPLICE issue.
    earlier_release = {**recorded, "outcome": {**recorded["outcome"], "source": "https://example.test/report"}}
    assert lifecycle.check_record(earlier_release, earlier.issue)


INSTRUCTIONS = "kit/.github/instructions/splice.instructions.md"
LIFECYCLE = "kit/.github/skills/splice-delivery-workflow/references/lifecycle.md"
DISPATCH = "kit/.github/skills/splice-factory-assistant/references/dispatch.md"


def says(path: str, *rules: str) -> None:
    assert path.startswith("kit/.github/")  # SPLICE's instructions are SPLICE-owned files, installed from the kit
    text = " ".join((ROOT / path).read_text().split())
    assert [rule for rule in rules if rule not in text] == []


@pytest.mark.spec("LEARN-CONTRIB-1")
def test_no_role_proposes_or_makes_an_in_place_edit_of_splices_files() -> None:
    says(
        INSTRUCTIONS,
        "Never propose or make an in-place edit of SPLICE-owned files (`.github/skills/splice-*`, "
        "`.github/workflows/splice-*.yml`, the SPLICE Factory Assistant agent, this file, "
        "`.github/ISSUE_TEMPLATE/splice-contract.yml`) or of the logic of SPLICE's jobs",
        "CI rejects such edits anyway. A fix only SPLICE can make is a learning with `fix_owner: splice`",
    )
    says(
        LIFECYCLE,
        "Never propose or make an in-place edit of SPLICE-owned files",
        "describe the change SPLICE needs in the entry's `fix`, generic and free of project names or data",
    )
    says(
        DISPATCH,
        "Learnings improve the project layer only: never propose or make an in-place edit of SPLICE core's files",
        "| A change to SPLICE core | Never a local contract.",
    )


@pytest.mark.spec("LEARN-CONTRIB-2")
def test_a_splice_issue_is_proposed_only_when_sound_generic_and_constitutional_after_checking_splice() -> None:
    says(
        DISPATCH,
        "propose to the human filing an issue directly on SPLICE's repository",
        "only when the improvement is sound, generic (useful to any SPLICE repository, not this project's need) and "
        "consistent with SPLICE's constitution",
        "SPLICE's latest default branch (the change is not already there), its open issues (no duplicate) and its "
        "[constitution]",
        "When it fails a criterion, say which and let the human reject it",
        "An `afk-research` contract studies it first only when the human asks for deeper study.",
        "Meanwhile, offer a project-layer adaptation if one fits without contradicting the core.",
    )
    text = (ROOT / DISPATCH).read_text()
    assert "Only when the human asks: an `afk-research` contract that checks it" not in text


@pytest.mark.spec("LEARN-CONTRIB-3")
def test_the_draft_is_free_of_project_details_and_filed_only_on_the_humans_go() -> None:
    says(
        DISPATCH,
        "Draft the issue: the problem, its evidence, the proposed change and the constitution principles it serves, "
        "with no project-specific names, data or private details.",
        "file it with `gh issue create --repo` only on the human's explicit go for it, then record its link on the "
        "learning (`learning-outcome --entry K --result reported --source SPLICE-ISSUE-LINK`) so it stops reappearing.",
    )


@pytest.mark.spec("LEARN-CONTRIB-4")
def test_reported_splice_behavior_stays_out_of_unrelated_issue_notes() -> None:
    says(
        DISPATCH,
        "When a human flags suboptimal SPLICE behavior, discuss it in chat; never post a general note on an unrelated "
        "issue.",
        "Keep required records on the issues they concern; do not move or replace them to report the SPLICE behavior.",
    )


@pytest.mark.spec("LEARN-CONTRIB-5")
def test_reported_splice_behavior_links_a_match_or_proposes_a_dedicated_issue() -> None:
    says(
        DISPATCH,
        "Search SPLICE's issues for a matching ticket; link a match, or propose a dedicated issue if none matches.",
    )


@pytest.mark.spec("LEARN-CONTRIB-6")
def test_a_dedicated_splice_issue_is_filed_only_on_explicit_approval_and_its_link_returned() -> None:
    says(
        DISPATCH,
        "file it with `gh issue create --repo` only on the human's explicit go for it",
        "Return its link to the human.",
        "Discussion alone is not approval to file.",
    )


@pytest.mark.spec("LEARN-CONTRIB-7")
def test_filing_approval_does_not_authorize_dispatch() -> None:
    says(
        DISPATCH,
        "Discussion or approval to file the SPLICE issue never authorizes a Lead dispatch.",
    )


@pytest.mark.spec("LEARN-SPLICE-5", "CLI-REFUSE-1")
@pytest.mark.parametrize(
    "fix",
    [
        "Shorten the rule in .github/skills/splice-delivery-lead/SKILL.md",
        "Add a line to .github/instructions/splice.instructions.md",
        "Add a field to splice-contract.yml",
    ],
)
def test_close_refuses_a_fix_targeting_a_splice_owned_file_unless_owned_by_splice(world: World, fix: str) -> None:
    lead = world.lead(DECIDE)
    record = lead.decide()
    assert lead.cli("complete", lifecycle.revision(world.gh.issues[lead.issue].body), record)["ok"]
    refused = lead.close([{**LEARNING, "fix": fix, "fix_owner": "project instructions"}])
    assert refused["refusal"]["code"] == "invalid-learnings"
    assert "which always equals the pinned release: name fix_owner exactly `splice`" in refused["refusal"]["reason"]
    assert not [r for r in world.gh.records(lead.issue) if r["kind"] == "learnings"]
    assert lead.close([{**LEARNING, "fix": fix, "fix_owner": "splice"}])["ok"]

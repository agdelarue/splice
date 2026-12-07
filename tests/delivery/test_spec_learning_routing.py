"""SPLICE-owned learnings: `fix_owner: splice`, the digest's own section, and entries that reappear until the human
reports them to SPLICE or rejects them."""

from __future__ import annotations

from typing import Any

import pytest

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
    assert lead.close([{**LEARNING, "fix_owner": ".github/splice/config.json"}, SPLICE_ENTRY])["ok"]


@pytest.mark.spec("LEARN-SPLICE-2")
def test_the_digest_lists_splice_entries_in_their_own_section(world: World) -> None:
    lead = closed(world, [LEARNING, SPLICE_ENTRY])
    body = rendered(world, [lead.issue])
    core = body.split("## SPLICE core", 1)[1].split("\n## ", 1)[0]
    assert f"#{lead.issue} SPLICE entry 1 (harness): The gate needed a canary" in core
    assert "**Not yet reported**." in core and "SPLICE core: 1 (1 not yet reported)" in body
    assert "## harness" not in body and "The unit suite waited on a stub" in body.split("## slow-or-flaky", 1)[1]


@pytest.mark.spec("LEARN-SPLICE-3", "LEARN-SPLICE-4", "CLI-REFUSE-1")
def test_unsettled_splice_entries_reappear_until_an_outcome_is_recorded(world: World) -> None:
    earlier = closed(world, [SPLICE_ENTRY, {**SPLICE_ENTRY, "what": "Second idea"}])
    later = closed(world, [LEARNING])
    body = rendered(world, [later.issue])
    assert body.count("(from an earlier digest)") == 2 and f"#{earlier.issue} SPLICE entry 2" in body
    link = "https://github.com/agdelarue/splice/issues/9"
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

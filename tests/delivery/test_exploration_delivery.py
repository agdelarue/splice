"""Full contract-to-acceptance paths against the synthetic GitHub and Git repository."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from test_exploration import BOARD, PERSONAL, SPIKE, TEAM, proposal

from delivery import exploration, lifecycle
from delivery_fakes import QUEUE_LABEL
from delivery_world import ASSISTANT_LINK, BOUNDARIES, RESULTS, Lead, World, contract_body

pytest_plugins = ["delivery_fixtures"]
HEADER = "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
BRIEF = {"topic": "delivery-attention", "limits": "Synthetic mockups", "endings": ["publish", "keep-nothing"]}


def explore(**changes) -> str:
    return contract_body(
        kind="hitl-explore",
        boundaries=BOUNDARIES + "\nExploration: " + json.dumps(BRIEF | changes),
        criteria=HEADER + "| AC-1 | Review either ending | hard: disposition | Exact confirmation and checks |",
    )


def results(lead: Lead) -> dict:
    report = lead.run("status")["proof_template"]
    report["criteria"][0].update(verdict="pass", evidence=["Walkthrough of warning after reassignment"])
    review = report["exploration"]
    if "confirmation" in review:
        review["confirmation"].update(authority="human", summary="The person confirmed this comparison and exclusions.")
    if review["topic"]:
        review.update(
            walkthrough="The assigned reviewer acts; warnings remain visible after reassignment.",
            affected=review["retained"],
            designs=[] if review["ending"] == "keep-nothing" else sorted([TEAM, PERSONAL]),
        )
    return report


def publish(world: World) -> Lead:
    lead = world.lead(explore())
    # The synthetic Git graph identifies commits by parents and content. Give the squash a distinct identity.
    lead.commit(**{BOARD: "Draft\n"})
    lead.commit(**proposal())
    lead.prove(results(lead))
    assert lead.run("queue")["ok"]
    return lead


def source(lead: Lead) -> dict:
    observed = lifecycle.observe(lead.world.gh, lead.issue)
    return {
        "issue": lead.issue,
        "pr": lead.pr,
        "commit": lead.repo.head,
        "board": BOARD,
        "designs": [TEAM, PERSONAL],
        "state": lead.world.gh.pull(lead.pr).state,
        "changes": "None since review.",
        "authority": observed.proof.url,
        "decisions": ["D3"],
    }


def specification(pin: dict, extra: str = "") -> str:
    return contract_body(
        kind="afk-spec",
        criteria=HEADER + "| AC-1 | Spec matches all designs and guarantees | agentic: independent | walkthrough |",
        references="Board source: " + json.dumps(pin) + extra,
    )


@pytest.mark.spec("EXI-ROLE-3", "EXP-EDIT-1")
def test_reservation_excludes_the_second_writer_until_release(world: World) -> None:
    first, second = world.issue(explore()), world.issue(explore())
    world.approve(first)
    world.approve(second)
    lead = world.dispatch(first)
    assert world.assistant("dispatch", second)["refusal"]["code"] == "owner-conflict"
    assert lead.run("start")["ok"]
    assert lead.run("pause", "Need a decision", ASSISTANT_LINK)["ok"]
    assert world.assistant("dispatch", second)["refusal"]["code"] == "owner-conflict"
    assert world.assistant("shelve", first, "Investigate a different trade-off.")["ok"]
    assert world.assistant("dispatch", second)["ok"]


@pytest.mark.spec("EXI-OUT-1", "EXI-OUT-6", "EXP-END-1", "EXI-FILE-8")
def test_every_published_change_and_exclusion_needs_its_own_confirmation(world: World) -> None:
    lead = world.lead(explore())
    lead.commit(**proposal())
    for change in (
        {"confirmation": {}},
        {"ending": "keep-nothing"},
        {"excluded": ["second comparison"]},
        {"retained": [BOARD]},
        {"designs": [TEAM]},
        {"reopened": ["D3"], "relied_on": ["D3"]},
        {"affected": [BOARD, TEAM, "excluded.md"]},
    ):
        report = results(lead)
        report["exploration"].update(change)
        assert lead.run("proof", report)["refusal"]["code"] == "invalid-plan"
    report = results(lead)
    lead.commit(**{TEAM: proposal()[TEAM] + "One more warning.\n"})
    assert lead.run("proof", report)["refusal"]["code"] == "invalid-plan"
    lead.prove(results(lead))
    assert lead.run("complete", lifecycle.revision(explore()))["refusal"]["code"] == "not-evidence-only"


@pytest.mark.spec("EXI-OUT-3", "EXP-END-2", "EXI-OUT-6")
def test_no_pr_cannot_suppress_failure_or_leave_ignored_assignment_files(world: World, monkeypatch) -> None:
    lead = world.lead(explore())
    report = results(lead)
    report["commands"] = [{"command": "make check", "failed": 1}]
    assert lead.run("proof", report)["refusal"]["code"] == "invalid-plan"
    lead.prove(results(lead))
    assert lead.run("queue")["refusal"]["code"] == "no-pr-kind"
    monkeypatch.setattr(lead.repo, "ignored", lambda paths: SPIKE.startswith(paths))
    assert lead.run("complete", lifecycle.revision(explore()))["refusal"]["code"] == "dirty-worktree"
    assert world.gh.issue(lead.issue).lane == "Working"


@pytest.mark.spec("EXI-OUT-2", "EXI-OUT-7", "EXI-OUT-8", "EXP-END-5")
@pytest.mark.parametrize("promoted", [False, True])
def test_behind_publication_releases_and_promotes_ordinary_work(world: World, promoted: bool) -> None:
    first = publish(world)
    second = world.lead()
    assert second.deliver()["ok"]
    if promoted:
        world.step()
        assert world.gh.authorized_ci() == {first.pr}
        world.gh.finish(first.pr)
    world.gh.advance_main(unrelated="other")
    world.step()
    assert world.gh.issue(first.issue).lane == "Working"
    pull = world.gh.pull(first.pr)
    assert pull.draft and QUEUE_LABEL not in pull.labels and pull.head_sha == first.repo.head
    assert world.gh.authorized_ci() == {second.pr}
    assert world.gh.pull(second.pr).head_sha != second.repo.head


@pytest.mark.spec("EXI-OUT-2", "EXI-OUT-7", "EXI-OUT-8")
def test_changed_exclusion_invalidates_same_head_even_after_promotion(world: World) -> None:
    lead = publish(world)
    world.step()
    observed = lifecycle.observe(world.gh, lead.issue)
    proof = observed.proof
    proof.data["exploration"]["excluded"] = ["changed exclusions"]
    comments = world.gh.comments_by_issue[lead.issue]
    world.gh.comments_by_issue[lead.issue] = [
        replace(c, body=lifecycle.format_record(proof.data)) if c.url == proof.url else c for c in comments
    ]
    world.gh.finish(lead.pr)
    world.step()
    assert world.gh.issue(lead.issue).lane == "Working"
    assert world.gh.pull(lead.pr).draft
    assert not world.gh.authorized_ci()


@pytest.mark.spec("EXI-OUT-4", "EXI-SRC-1", "EXI-SRC-2", "EXP-END-3", "EXP-SPEC-1")
def test_specification_reads_the_whole_reviewed_pr_not_the_squash_or_tip(world: World) -> None:
    lead = publish(world)
    shared = source(lead)
    assert world.assistant("validate", world.issue(specification(shared)), None)["ok"]
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    accepted = lifecycle.observe(world.gh, lead.issue).latest("acceptance")
    assert lead.repo.head != world.gh.main_sha()
    assert accepted.data["integration"].endswith(world.gh.main_sha())
    assert all(lead.repo.head in ref for ref in accepted.data["published"])
    pin = source(lead)
    for invalid in (
        {"designs": [TEAM]},
        {"commit": world.gh.main_sha()},
        {"board": TEAM},
        {"issue": lead.issue + 10},
        {"authority": accepted.url},
        {"decisions": ["D99"]},
    ):
        assert not world.assistant("validate", world.issue(specification(pin | invalid)), None)["ok"]
    world.gh.advance_main(unrelated="Later change")
    writer = world.lead(specification(pin))
    writer.commit(docs__entry_md="A synthetic journey")
    writer.prove(results(writer))
    world.gh.advance_main(**{BOARD: proposal()[BOARD] + "\nReopened D3\n"})
    assert writer.run("queue")["refusal"]["code"] == "invalid-plan"


@pytest.mark.spec("EXI-KIND-4", "EXI-KIND-5", "EXP-EDIT-2", "EXI-FILE-8")
def test_agreed_edit_proves_only_exact_text_on_the_frozen_source(world: World) -> None:
    lead = publish(world)
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    pin = source(lead)
    addition = "Try forwarding without reassignment.\nAlso check the substitute."
    edit = {
        "topic": BRIEF["topic"],
        "authority": "The person requested the extra question.",
        "files": {"thinking.md": {"before": "Try forwarding without reassignment.", "after": addition}},
    }
    body = contract_body(
        kind="afk-fix",
        boundaries=BOUNDARIES + "\nExploration edit: " + json.dumps(edit),
        references="Board source: " + json.dumps(pin),
        criteria=HEADER + "| AC-1 | Exact agreement and preserved references | hard: exploration-edit | diff |",
    )
    assert not world.assistant("validate", world.issue(body.replace("Exploration edit:", "Defect:")), None)["ok"]
    writer = world.lead(body)
    writer.commit(**{BOARD: proposal()[BOARD] + "\nAn invented decision.\n"})
    assert not writer.run("proof", results(writer))["ok"]
    writer.commit(**{BOARD: proposal()[BOARD].replace(edit["files"]["thinking.md"]["before"], addition)})
    writer.prove(results(writer))
    world.gh.advance_main(**{TEAM: proposal()[TEAM] + "A conflicting edit\n"})
    assert not writer.run("queue")["ok"]
    ordinary = world.lead()
    ordinary.commit(**{BOARD: "Unauthorized"})
    assert not ordinary.run("proof", RESULTS)["ok"]
    assert not ordinary.run("proof", results(writer))["ok"]


@pytest.mark.spec("EXI-FILE-7", "EXI-FILE-5", "EXP-TRY-2", "EXP-TRY-8")
def test_choosing_only_the_grouping_survives_replacement_and_retirement(world: World) -> None:
    lead = world.lead(explore())
    artifact = SPIKE + "mockup.html"
    sha = lead.commit(**{artifact: '<h1 id="grouping">Owner</h1>\n'})
    lead.push()
    url = f"https://github.com/{world.gh.settings.repository}/blob/{sha}/{artifact}#grouping"
    board = proposal()[BOARD].replace(
        "## Research",
        f"### D4 Group by owner\n[Grouping]({url}) reduces searching; color was not tested.\n\n## Research",
    )
    for invalid in (url.split("#")[0], url.replace(sha, "main"), url.replace("grouping", "missing")):
        with pytest.raises(ValueError):
            exploration.historical_parts(world.gh, lead.repo, BRIEF["topic"], board.replace(url, invalid))
    lead.commit(**{artifact: "<h1>Changed</h1>\n"})
    exploration.historical_parts(world.gh, lead.repo, BRIEF["topic"], board)
    previous = lead.repo.head
    lead.repo.head = world.objects.commit(
        (previous,), {**world.objects.files(world.gh.main_sha()), **proposal(), BOARD: board}
    )
    lead.prove(results(lead))
    assert not exploration.topic_errors(BRIEF["topic"], {**proposal(), BOARD: board}, {}, [BOARD])
    assert exploration.topic_errors(BRIEF["topic"], proposal(), {BOARD: board}, [BOARD])
    assert lead.run("queue")["ok"]


@pytest.mark.spec("EXP-SPEC-7", "EXP-SPEC-8", "EXI-SRC-4", "EXI-SRC-2", "EXI-KIND-4")
def test_answer_needs_a_complete_corrected_source_then_retest_by_the_same_spec_worker(world: World) -> None:
    first = publish(world)
    world.step()
    world.gh.finish(first.pr)
    world.step()
    initial = source(first)
    writer = world.lead(specification(initial))
    identity = writer.identity
    writer.commit(docs__journey_md="Check two releases.")
    stale = results(writer)
    assert writer.run("pause", "The two releases need a decision.", ASSISTANT_LINK)["ok"]
    assert writer.notify()["ok"]
    assert writer.respond("Keep approval separate per release.", "required")["ok"]
    assert not writer.run("resume", lifecycle.revision(specification(initial)))["ok"]
    owner = world.lead(
        explore().replace("### References\nNone.", "### References\nBoard source: " + json.dumps(initial))
    )
    updated = proposal()
    updated[BOARD] = updated[BOARD].replace("Only the owner", "For each release only the owner")
    updated[BOARD] = updated[BOARD].replace(
        "## Research", "### D4 Separate releases\nDo not conflate approvals.\n\n## Research"
    )
    updated[PERSONAL] += "One approval per release.\n"
    updated[TEAM] += "Show both outstanding approvals.\n"
    owner.commit(**updated)
    owner.prove(results(owner))
    assert owner.run("queue")["ok"]
    world.step()
    world.gh.finish(owner.pr)
    world.step()
    corrected = source(owner)
    corrected["decisions"] += ["D4"]
    case = "\nRetest: Two releases share the change"
    response = lifecycle.observe(world.gh, writer.issue).latest("answer")
    for invalid in (specification(corrected), specification(corrected | {"designs": [TEAM]}, case)):
        refused = world.assistant(
            "amend", writer.issue, invalid, lifecycle.revision(specification(initial)), response.url
        )
        assert not refused["ok"]
    revision = writer.amended(specification(corrected, case))
    assert writer.run("resume", revision)["ok"] and writer.identity == identity
    assert not writer.run("proof", stale)["ok"]
    fresh = results(writer)
    assert not writer.run("proof", fresh)["ok"]
    fresh["exploration"]["retest"] = "Two distinct approvals remain visible through reassignment."
    writer.prove(fresh)

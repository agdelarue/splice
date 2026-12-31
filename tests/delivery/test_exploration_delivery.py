"""Full contract-to-acceptance paths against the synthetic GitHub and Git repository."""

from __future__ import annotations

import json
import random
import struct
import zlib
from dataclasses import replace

import pytest
from test_exploration import BOARD, PERSONAL, SPIKE, TEAM, proposal

from conftest import run_git
from delivery import exploration, lifecycle
from delivery.contract import parse_contract
from delivery.github import GitRepo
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
        if review["retained"]:
            review["decision_states"] = dict.fromkeys(review["decision_states"], "settled")
            review["consistency"] = {
                "verdict": "pass",
                "assessments": {
                    path: {
                        "impact": "affected" if path in review["retained"] else "unaffected",
                        "evidence": "Shared risk remains visible." if path == TEAM else "Only the owner can act.",
                    }
                    for path in review["designs"]
                },
            }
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


@pytest.mark.spec("EXI-OUT-2", "EXI-OUT-5", "EXI-OUT-6")
def test_a_clean_tip_cannot_publish_an_unsafe_earlier_draft(world: World) -> None:
    lead = world.lead(explore())
    route = "agent-host-session://example/private-topic"
    draft = lead.commit(**{BOARD: route})
    lead.commit(**proposal())
    report = results(lead)
    assert draft in report["exploration"]["confirmation"]["commits"]
    refused = lead.run("proof", report)
    assert "unsafe-content" in refused["refusal"]["reason"]
    assert route not in str(refused)
    assert not lead.run("queue")["ok"]
    assert not world.gh.pulls and draft not in world.gh.branches.values()


@pytest.mark.spec("EXI-OUT-5")
@pytest.mark.parametrize("path", [BOARD, SPIKE + "data/notes.txt", SPIKE + "assets/untyped"])
def test_real_git_rejects_unreadable_intermediate_board_even_with_a_clean_tip(repo, path) -> None:
    base = run_git(repo, "rev-parse", "HEAD")
    board = repo / path
    board.parent.mkdir(parents=True)
    board.write_bytes(b"# caf\xe9\nagent-host-session://example/private-topic\n")
    run_git(repo, "add", path)
    run_git(repo, "commit", "-qm", "Draft")
    board.write_text(proposal()[BOARD])
    run_git(repo, "commit", "-qam", "Clean tip")
    checkout = GitRepo(str(repo))
    with pytest.raises(ValueError, match="unreadable text"):
        exploration.check_history(
            checkout, base, checkout.publication_commits(base, "HEAD"), [path], parse_contract(explore()).exploration
        )


@pytest.mark.spec("EXI-SRC-2", "EXP-END-4", "EXI-FILE-4")
def test_supersession_must_agree_with_assessed_state_and_reliance(world: World) -> None:
    writer = world.lead(explore())
    files = proposal()
    files[BOARD] = files[BOARD].replace(
        "## Research", "### D4 Forwarding supersedes D3\nChange authority.\n\n## Research"
    )
    writer.commit(**files)
    report = results(writer)
    review = report["exploration"]
    review["relied_on"] = ["D3"]
    assert not writer.run("proof", report)["ok"]
    review["decision_states"]["D3"] = "superseded"
    assert not writer.run("proof", report)["ok"]
    review["relied_on"] = ["D4"]
    writer.prove(report)


@pytest.mark.spec("EXI-FILE-8", "EXI-SRC-2", "EXP-END-4")
@pytest.mark.parametrize("example", ["```markdown\n## Decisions\n### D3 Example\n```", "~~~\n## Decisions\n~~~"])
def test_fenced_examples_cannot_replace_visible_decisions_in_proof_or_handoff(world: World, example: str) -> None:
    writer = world.lead(explore())
    files = proposal()
    files[BOARD] = files[BOARD].replace(
        "## Research", "### D4 Forwarding supersedes D3\nOnly explicit assignments change authority.\n\n## Research"
    )
    files[BOARD] += "\n" + example + "\n"
    writer.commit(**files)
    report = results(writer)
    review = report["exploration"]
    assert set(review["decision_states"]) == {"D3", "D4"}
    assert not writer.run("proof", report)["ok"]
    review["decision_states"]["D3"] = "superseded"
    writer.prove(report)
    assert writer.run("queue")["ok"]
    world.step()
    world.gh.finish(writer.pr)
    world.step()
    pin = source(writer)
    for decisions in ([], ["D3"], ["D3", "D4"]):
        denied = world.issue(specification(pin | {"decisions": decisions}))
        assert not world.assistant("validate", denied, None)["ok"]
    valid = specification(pin | {"decisions": ["D4"], "independent": {"D3": "Replaced by D4."}})
    assert world.assistant("validate", world.issue(valid), None)["ok"]


@pytest.mark.spec("EXI-FILE-6", "EXI-OUT-5")
def test_png_pixels_do_not_become_paths_but_text_metadata_is_screened(repo) -> None:
    def chunk(kind: bytes, value: bytes) -> bytes:
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))

    rng = random.Random(0)
    rows = b"".join(b"\0" + bytes(224 + rng.randrange(16) for _ in range(512 * 3)) for _ in range(512))
    header = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 512, 512, 8, 2, 0, 0, 0))
    path = SPIKE + "mockup.png"
    image = repo / path
    image.parent.mkdir(parents=True)
    checkout = GitRepo(str(repo))

    def check(level: int, metadata: bytes = b"") -> None:
        base = checkout.rev_parse("HEAD")
        image.write_bytes(header + metadata + chunk(b"IDAT", zlib.compress(rows, level)) + chunk(b"IEND", b""))
        run_git(repo, "add", path)
        run_git(repo, "commit", "-qm", "Synthetic mockup")
        exploration.check_history(
            checkout, base, checkout.publication_commits(base, "HEAD"), [path], parse_contract(explore()).exploration
        )

    check(0)
    check(6)
    route = b"agent-host-session://example/private-topic"
    for metadata in (
        chunk(b"tEXt", b"Note\0" + route),
        chunk(b"zTXt", b"Note\0\0" + zlib.compress(route)),
        chunk(b"iTXt", b"Note\0\1\0en\0Note\0" + zlib.compress(route)),
    ):
        with pytest.raises(ValueError, match="unsafe-content"):
            check(6, metadata)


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
        {"decisions": []},
    ):
        assert not world.assistant("validate", world.issue(specification(pin | invalid)), None)["ok"]
    world.gh.advance_main(unrelated="Later change")
    writer = world.lead(specification(pin))
    writer.commit(docs__entry_md="A synthetic journey")
    writer.prove(results(writer))
    world.gh.advance_main(**{BOARD: proposal()[BOARD] + "\nReopened D3\n"})
    assert writer.run("queue")["refusal"]["code"] == "invalid-plan"
    omitted = specification(pin | {"decisions": []})
    assert not world.assistant("validate", world.issue(omitted), None)["ok"]
    independent = specification(pin | {"decisions": [], "independent": {"D3": "Only measure rendering."}})
    assert world.assistant("validate", world.issue(independent), None)["ok"]


@pytest.mark.spec("EXI-SRC-2", "EXP-BOARD-5", "EXP-END-4")
@pytest.mark.parametrize("reopened", [True, False])
def test_later_review_not_word_order_controls_reliance_on_an_earlier_decision(world: World, reopened: bool) -> None:
    first = publish(world)
    world.step()
    world.gh.finish(first.pr)
    world.step()
    pin = source(first)
    successor = world.lead(
        explore().replace("### References\nNone.", "### References\nBoard source: " + json.dumps(pin))
    )
    original = proposal()[BOARD]
    finding = "D3 is reopened; do not rely on it." if reopened else "The color is still undecided."
    text = original.replace("## Current thinking", "## Current thinking\n" + finding)
    text = text.replace(
        "## Open questions", "## Open questions\n### Who can approve?" if reopened else "## Open questions"
    )
    successor.commit(**{BOARD: text})
    review = results(successor)
    if reopened:
        review["exploration"]["reopened"] = ["D3"]
        assert not successor.run("proof", review)["ok"]
        review["exploration"]["decision_states"]["D3"] = "reopened"
    successor.prove(review)
    assert successor.run("queue")["ok"]
    world.step()
    world.gh.finish(successor.pr)
    world.step()
    assert world.assistant("validate", world.issue(specification(pin)), None)["ok"] is not reopened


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
    clean = writer.repo.head
    writer.commit(**{BOARD: proposal()[BOARD] + "\nAn invented decision.\n"})
    assert not writer.run("proof", results(writer))["ok"]
    exact = proposal()[BOARD].replace(edit["files"]["thinking.md"]["before"], addition)
    writer.commit(**{BOARD: exact})
    assert "intermediate content" in writer.run("proof", results(writer))["refusal"]["reason"]
    writer.repo.head = clean
    writer.commit(**{BOARD: exact})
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
    linked = board.replace("## Research", "[Trial](../../spikes/delivery-attention/grouping/README.md)\n\n## Research")
    readme = (
        "[Decision](../../../boards/delivery-attention/thinking.md#decisions)\n"
        "## Open\nHTML\n## Conditions\nSynthetic\n## Result\nLess searching\n## Limitations\nColor untested\n"
    )
    lead.commit(**{**proposal(), BOARD: linked, SPIKE + "README.md": readme, artifact: "<h1>Changed</h1>\n"})
    exploration.historical_parts(world.gh, lead.repo, BRIEF["topic"], board)
    lead.prove(results(lead))
    assert lead.run("queue")["ok"]
    world.step()
    world.gh.finish(lead.pr)
    world.step()
    pin = source(lead)
    pin["decisions"].append("D4")
    owner = world.lead(explore().replace("### References\nNone.", "### References\nBoard source: " + json.dumps(pin)))
    after = world.objects.files(owner.repo.head)
    del after[artifact], after[SPIKE + "README.md"]
    owner.repo.head = world.objects.commit((owner.repo.head,), after)
    assert not owner.run("proof", results(owner))["ok"]  # stale local link
    for broken in (board.replace(url, url.split("#")[0]), board.replace("color was not tested", "all approved")):
        owner.commit(**{BOARD: broken})
        assert not owner.run("proof", results(owner))["ok"]
    owner.commit(**{BOARD: board})
    owner.prove(results(owner))
    assert owner.run("queue")["ok"]


@pytest.mark.spec("EXI-FILE-8", "EXP-EDIT-2", "EXP-BOARD-4", "EXP-BOARD-8")
def test_a_required_second_design_cannot_be_omitted_or_added_without_amendment(world: World) -> None:
    initial = proposal()
    initial[TEAM] += "Hide the warning after reassignment.\n"
    first = world.lead(explore())
    first.commit(**initial)
    first.prove(results(first))
    assert first.run("queue")["ok"]
    world.step()
    world.gh.finish(first.pr)
    world.step()
    updated = initial[BOARD].replace("Everyone sees risks.", "Keep the warning in both views after reassignment.")
    updated = updated.replace("## Research", "### D4 Keep warnings\nReassignment must not hide a risk.\n\n## Research")
    edit = {
        "topic": BRIEF["topic"],
        "authority": "Keep warnings visible after reassignment.",
        "files": {"thinking.md": {"before": initial[BOARD], "after": updated}},
    }
    body = contract_body(
        kind="afk-fix",
        boundaries=BOUNDARIES + "\nExploration edit: " + json.dumps(edit),
        references="Board source: " + json.dumps(source(first)),
        criteria=HEADER + "| AC-1 | Compare the whole update | hard: exploration-edit | agreement |",
    )
    writer = world.lead(body)
    writer.commit(**{BOARD: updated})
    check = results(writer)
    review = check["exploration"]
    review["walkthrough"] = "The team warning is still hidden."
    review["relied_on"] = ["D4"]
    consistency = review.pop("consistency")
    assert not writer.run("proof", check)["ok"]
    review["consistency"] = consistency
    consistency["verdict"] = "fail"
    assert not writer.run("proof", check)["ok"]
    consistency["verdict"] = "pass"
    consistency["assessments"][TEAM]["impact"] = "affected"
    assert not writer.run("proof", check)["ok"]
    review["affected"] = [BOARD, TEAM]
    assert not writer.run("proof", check)["ok"]
    writer.commit(**{TEAM: initial[TEAM].replace("Hide", "Show")})
    assert not writer.run("proof", results(writer))["ok"]


@pytest.mark.spec("EXP-SPEC-7", "EXP-SPEC-8", "EXI-SRC-4", "EXI-SRC-2", "EXI-KIND-4")
def test_answer_needs_a_complete_corrected_source_then_retest_by_the_same_spec_worker(world: World) -> None:
    first = publish(world)
    world.step()
    world.gh.finish(first.pr)
    world.step()
    earlier = source(first)
    second = world.lead(
        explore().replace("### References\nNone.", "### References\nBoard source: " + json.dumps(earlier))
    )
    second.commit(**{BOARD: proposal()[BOARD].replace("Delivery attention", "Review attention")})
    second.prove(results(second))
    assert second.run("queue")["ok"]
    world.step()
    world.gh.finish(second.pr)
    world.step()
    initial = source(second)
    writer = world.lead(specification(initial))
    identity = writer.identity
    writer.commit(docs__journey_md="Check two releases.")
    stale = results(writer)
    assert writer.run("pause", "The two releases need a decision.", ASSISTANT_LINK)["ok"]
    assert writer.notify()["ok"]
    assert writer.respond("Keep approval separate per release.", "required")["ok"]
    assert not writer.run("resume", lifecycle.revision(specification(initial)))["ok"]
    response = lifecycle.observe(world.gh, writer.issue).latest("answer")
    case = "\nRetest: Two releases share the change"
    backwards = world.assistant(
        "amend", writer.issue, specification(earlier, case), lifecycle.revision(specification(initial)), response.url
    )
    assert not backwards["ok"] and "reviewed after" in backwards["refusal"]["reason"]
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
    correction = results(owner)
    correction["exploration"]["corrects"] = response.url
    owner.prove(correction)
    assert owner.run("queue")["ok"]
    world.step()
    world.gh.finish(owner.pr)
    world.step()
    corrected = source(owner)
    corrected["decisions"] += ["D4"]
    for invalid in (
        specification(initial, "\nClarification: Separate releases."),
        specification(initial, case),
        specification(corrected),
        specification(corrected | {"designs": [TEAM]}, case),
    ):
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

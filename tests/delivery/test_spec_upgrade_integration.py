"""One informed SPLICE upgrade: recorded interface mappings carried into generated notes, the upgrade's spec-check
allowance and its independent interface-only proof review, informed approval with a deferred go, explicit completion
that advances only a safe primary checkout, and the handoff to the next Factory Assistant."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_ci import HEAD, OLD, REPO, config, preview, promote_gh, release

from conftest import ROOT, run_git
from delivery import ci, common, contract, interfaces, lifecycle, specs
from delivery import release as splice_release
from delivery.common import BlockedError
from delivery.github import GitRepo
from delivery_fakes import DEFAULT_BRANCH, primary_checkout
from delivery_world import APPROVAL, ASSISTANT_LINK, World, contract_body
from test_specs import PRODUCT, TECHNICAL, python_test, spec

pytest_plugins = ["delivery_fixtures"]

UPGRADE_LABEL = "splice-upgrade"
TEMPLATE = ROOT / "kit/.github/skills/splice-setup/references/upgrade.md"
DEPENDENCIES = "kit/.github/skills/splice-factory-assistant/references/dependencies.md"
DISPATCH = "kit/.github/skills/splice-factory-assistant/references/dispatch.md"
CARD = "kit/.github/skills/splice-factory-assistant/references/contract-review-card.md"
AGENT = "kit/.github/agents/splice-factory-assistant.agent.md"
LEAD_SPECS = "kit/.github/skills/splice-delivery-lead/references/specs.md"
NOTES = "https://example.test/splice/releases/v1.5.0"
REPLY = "agent-host-session://human/upgrade-reply"
# The decision summary of the human\'s go to start when idle, never their words.
GO = "The human authorized starting this upgrade once the factory is idle."
OLD_COMMAND, NEW_COMMAND = "splice.py lead watch", "splice.py lead follow"
HOOK = "scripts/install-hook.sh"
CONFIG = ".splice/config.json"


def upgrade_body(target: str = "1.5.0", notes: str | None = NOTES) -> str:
    """The fixed upgrade template with only its bracketed parts filled; `notes` None says they were unavailable."""
    text = TEMPLATE.read_text().split("```markdown\n", 1)[1].split("```", 1)[0]
    values = {
        "target": target,
        "pinned": "1.4.0",
        "Why now: the release notes' relevant changes.": "Adopt the renamed delivery command.",
        "link": "https://example.test/approval",
        "credits": "400",
    }
    filled = re.sub(r"\[([^\]]+)\]", lambda match: values[match[1]], text)
    filled = filled.replace(f"Release notes 1.4.0..{target}: https://example.test/approval", "")
    reference = f"Release notes 1.4.0..{target}: {notes}" if notes else f"Release notes 1.4.0..{target}: unavailable"
    return filled.replace("- ; the Dependency Dashboard", f"- {reference}; the Dependency Dashboard")


def requirement(command: str, rid: str = "RPT-EXAMPLE-1") -> str:
    return f"""### {rid}: Outcome

WHEN a delivery merges, the system SHALL report its outcome through `{command}`.

#### Scenario: accepted event

Given a merged delivery,
When its Lead runs `{command}`,
Then its outcome is reported.
"""


def project(command: str = OLD_COMMAND, technical: str | None = None) -> dict[str, str]:
    """A project integrating with a SPLICE command: an implemented product spec and its marked test, an approved
    technical spec and a hook installer, each naming `command` (`technical` overrides the technical spec's)."""
    return {
        PRODUCT: spec(status="implemented", requirement=requirement(command)),
        TECHNICAL: spec(
            kind="technical-spec",
            requirement=requirement(technical or command, "RPT-TECH-1"),
            implements=("RPT-EXAMPLE-1",),
        ),
        "tests/test_outcome.py": python_test("RPT-EXAMPLE-1"),
        HOOK: f'#!/bin/sh\npython3 .github/skills/splice-cli/scripts/{command} --issue "$1"\n',
        CONFIG: json.dumps({"schemaVersion": 1, "spliceVersion": "1.4.0"}) + "\n",
    }


def criteria(body: str) -> list[dict[str, Any]]:
    gates = contract.validate_contract(body).gates
    return [
        {"id": g.criterion, "verdict": "pass", "subject": g.inputs, "evidence": ["https://example.test/log/ok"]}
        for g in gates
    ]


def interface_only(*features: str, evidence: str = "https://example.test/review/independent") -> list[dict[str, Any]]:
    return [{"feature": feature, "verdict": "interface-only", "evidence": [evidence]} for feature in features]


def upgrade_review(**change: Any) -> dict[str, Any]:
    review = {
        "verdict": "interface-only",
        "notes": [NOTES],
        "mappings": [{"old": OLD_COMMAND, "new": NEW_COMMAND}],
        "behavior": "Every edit only renames the command; reporting outcomes is unchanged.",
        "evidence": ["https://example.test/review/independent"],
    }
    return {**review, **change}


def refusal(outcome: dict[str, Any]) -> str:
    assert not outcome["ok"], outcome
    return str(outcome["refusal"]["code"])


# Recording interface mappings and generated release notes -------------------------------------------------------


def splice_source(command: str = "watch", key: str = "statusPrefix", record: list[dict[str, str]] | None = None):
    """A minimal SPLICE source: a command, a configuration key, a workflow input and a hook file."""
    files = {
        interfaces.MANIFEST: '{"name": "splice", "version": "1.5.0"}\n',
        interfaces.ENTRY: 'COMMANDS = {\n    "lead": ("delivery.lead_cli", "main"),\n}\n',
        f"{interfaces.CLI}/scripts/delivery/lead_cli.py": f'commands.add_parser("{command}")\n',
        f"{interfaces.CLI}/scripts/delivery/install.py": 'HOOK = "post-checkout"\n',
        interfaces.CONFIG_TEMPLATE: f'{{"delivery": {{"{key}": "splice/delivery"}}, "trusted": [{{{{AUTHORS}}}}]}}\n',
        "kit/.github/workflows/splice-gate.yml": (
            "on:\n  workflow_call:\n    inputs:\n      runs-on:\n        type: string\n"
        ),
    }
    if record is not None:
        files[interfaces.RECORD] = json.dumps({"schema": 1, "changes": record})
    return files


RENAME = {"old": "splice.py lead watch", "new": "splice.py lead follow", "adaptation": "Call lead follow."}


@pytest.mark.spec("DEP-SPLICE-6")
def test_a_delivery_renaming_a_project_facing_command_records_its_mapping() -> None:
    before = splice_source(record=[])
    assert "splice.py lead watch" in interfaces.inventory(before)
    assert {"config delivery.statusPrefix", "workflow splice-gate.yml input runs-on", "hook post-checkout"} <= (
        interfaces.inventory(before)
    )
    renamed = splice_source("follow", record=[RENAME])
    assert interfaces.check(renamed, before) == ([RENAME], [])
    report = specs.report(renamed, before, specs.LAYOUT)
    assert report["interface changes"] == [RENAME] and report["errors"] == []
    added = splice_source(record=[])
    added[f"{interfaces.CLI}/scripts/delivery/lead_cli.py"] += 'commands.add_parser("follow")\n'
    assert interfaces.check(added, before) == ([], [])


@pytest.mark.spec("DEP-SPLICE-6")
def test_a_delivery_changing_a_configuration_key_without_its_mapping_is_reported() -> None:
    before = splice_source(record=[])
    unrecorded = splice_source(key="statusContext", record=[])
    _added, errors = interfaces.check(unrecorded, before)
    assert errors == [
        "project-facing interface 'config delivery.statusPrefix' is removed or renamed without a recorded old-to-new "
        f"mapping in {interfaces.RECORD}"
    ]
    assert errors[0] in specs.report(unrecorded, before, specs.LAYOUT)["errors"]
    edited = splice_source("follow", record=[{**RENAME, "adaptation": "Changed later."}])
    assert any("was edited or removed" in e for e in interfaces.check(edited, splice_source(record=[RENAME]))[1])
    ordinary = {path: text for path, text in unrecorded.items() if path != interfaces.MANIFEST}
    assert interfaces.check(ordinary, {k: v for k, v in before.items() if k != interfaces.MANIFEST}) == ([], [])


FOUR = [
    {"old": "hook post-checkout.pre-splice", "new": "hook post-checkout.local", "adaptation": "Rename the hook."},
    {"old": "config delivery.statusPrefix", "new": "config delivery.statusContext", "adaptation": "Rename the key."},
    {"old": "workflow splice-gate.yml input needs", "new": "workflow splice-gate.yml input jobs", "adaptation": "x"},
    RENAME,
]


def record_at(gh: Any, sha: str, entries: list[dict[str, str]]) -> None:
    text = json.dumps({"schema": 1, "changes": entries})
    gh.routes[f"repos/{REPO}/contents/{interfaces.RECORD}?ref={sha}"] = {
        "content": base64.b64encode(text.encode()).decode()
    }


@pytest.mark.spec("DEP-SPLICE-3")
def test_generated_release_notes_carry_every_mapping_recorded_since_the_previous_release() -> None:
    earlier = {"old": "skill splice-old", "new": "skill splice-new", "adaptation": "Released before."}
    gh = promote_gh([release("v0.1.0", OLD), preview("v0.2.0-preview.1", HEAD)])
    record_at(gh, OLD, [earlier])
    record_at(gh, HEAD, [earlier, *FOUR])
    result = ci.promote(gh, config(), "v0.2.0-preview.1", "minor", 11)
    assert result["state"] == "promoted"
    (published,) = gh.writes("/releases")
    assert published["generate_release_notes"] is False  # generated before publishing, then checked
    body = published["body"]
    assert all(f"| {item['old']} | {item['new']} |" in body for item in FOUR)
    assert "skill splice-old" not in body


@pytest.mark.spec("DEP-SPLICE-3")
def test_a_failed_record_read_publishes_nothing() -> None:
    """A read that merely failed is not an absent record: promotion stops before its tag, so a retry generates the
    notes with every mapping."""
    gh = promote_gh([release("v0.1.0", OLD), preview("v0.2.0-preview.1", HEAD)])
    record_at(gh, OLD, [])
    gh.routes[f"repos/{REPO}/contents/{interfaces.RECORD}?ref={HEAD}"] = BlockedError(
        f"GitHub {interfaces.RECORD} failed (exit 1): HTTP 502"
    )
    with pytest.raises(BlockedError, match="HTTP 502"):
        ci.promote(gh, config(), "v0.2.0-preview.1", "minor", 11)
    assert gh.posted == []
    record_at(gh, HEAD, FOUR)
    assert ci.promote(gh, config(), "v0.2.0-preview.1", "minor", 11)["state"] == "promoted"
    (published,) = gh.writes("/releases")
    assert all(f"| {item['old']} | {item['new']} |" in published["body"] for item in FOUR)


@pytest.mark.spec("DEP-SPLICE-3")
def test_generated_notes_never_omit_a_recorded_mapping() -> None:
    """Notes are generated from the deliveries' records, so a recorded mapping can only be omitted by a release that
    publishes no notes from them: the generated section always carries each one."""
    section = interfaces.notes_section(json.dumps({"schema": 1, "changes": FOUR}), None)
    assert [line for line in section.splitlines() if line.startswith("| ") and "Old" not in line] == [
        f"| {item['old']} | {item['new']} | {item['adaptation']} |" for item in FOUR
    ]
    without_command = section.replace(f"| {RENAME['old']} | {RENAME['new']} | {RENAME['adaptation']} |\n", "")
    assert without_command != section
    assert (
        interfaces.notes_section(json.dumps({"schema": 1, "changes": FOUR}), json.dumps({"schema": 1, "changes": FOUR}))
        == ""
    )


# The fixed upgrade template ---------------------------------------------------------------------------------------


@pytest.mark.spec("DEP-SPLICE-4", "DEP-SPLICE-5")
def test_the_upgrade_template_covers_every_affected_reference_under_an_independent_complete_review() -> None:
    body = upgrade_body()
    parsed = contract.validate_contract(body)
    scope = " ".join(parsed.fields["boundaries"].split("**In scope**", 1)[1].split("**Out of scope**", 1)[0].split())
    assert (
        "Adapting every affected project configuration, workflow, code, test and spec reference, including references "
        "this diff would not otherwise touch, to the documented old-to-new interface changes of every release after "
        "1.4.0 up to 1.5.0, while preserving the project's intended behavior." in scope
    )
    review = next(gate for gate in parsed.gates if gate.criterion == "AC4")
    assert review.evaluator.startswith("agentic: independent read-only review")
    assert "every affected configuration, workflow, code, test and spec reference, outside the diff included" in (
        review.inputs
    )
    assert "follows a documented old-to-new interface mapping" in review.inputs
    assert "intended product behavior is preserved" in review.inputs
    assert "spec text included" in review.inputs
    found = contract.splice_upgrade(parsed)
    assert found == contract.SpliceUpgrade("1.4.0", "1.5.0", NOTES, True) and found.adapts_specs


# The spec-check allowance -----------------------------------------------------------------------------------------


def checked(after: dict[str, str], before: dict[str, str], body: str) -> dict[str, Any]:
    """The contract-aware report, its errors limited to those the contract adds (these fixtures carry no indexes)."""
    report = specs.report(after, before, specs.LAYOUT, body)
    plain = specs.report(after, before, specs.LAYOUT)["errors"]
    return {**report, "errors": [error for error in report["errors"] if error not in plain]}


def renamed(base: dict[str, str]) -> dict[str, str]:
    return {**base, PRODUCT: base[PRODUCT].replace(OLD_COMMAND, NEW_COMMAND)}


@pytest.mark.spec("SPEC-UPGRADE-1", "CHECK-UPGRADE-1", "CONTRACT-CHANGE-6", "CHECK-KIND-1")
def test_an_upgrade_spec_edit_naming_a_documented_replacement_is_a_review_candidate() -> None:
    before = project()
    after = {**renamed(before), TECHNICAL: before[TECHNICAL].replace(OLD_COMMAND, NEW_COMMAND)}
    report = checked(after, before, upgrade_body())
    assert report["errors"] == []
    assert report["interface adaptation candidates"] == [f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting"]
    assert report["splice upgrade"] == {
        "pinned": "1.4.0",
        "target": "1.5.0",
        "release notes": NOTES,
        "spec adaptations": True,
    }


@pytest.mark.spec("SPEC-UPGRADE-1", "CHECK-UPGRADE-1", "CONTRACT-CHANGE-6", "CHECK-KIND-1")
def test_the_allowance_needs_a_whole_release_upgrade_naming_its_release_notes() -> None:
    before = project()
    after = {**before, TECHNICAL: before[TECHNICAL].replace(OLD_COMMAND, NEW_COMMAND)}
    ordinary = contract_body(goal="Rename the delivery command in our specs.")
    dependency = contract_body(goal="Update the npm ecosystem's pending updates.")
    for body in (ordinary, dependency, upgrade_body(notes=None)):
        (error,) = checked(after, before, body)["errors"]
        assert "structure-only may change only headings, Status lines and added frontmatter" in error
        assert TECHNICAL in error
    unavailable = checked(after, before, upgrade_body(notes=None))
    assert unavailable["interface adaptation candidates"] == []
    assert unavailable["splice upgrade"]["spec adaptations"] is False


@pytest.mark.spec("CONTRACT-CHANGE-6", "CHECK-KIND-1", "CHECK-UPGRADE-4")
def test_an_upgrade_adapts_a_marked_test_only_while_keeping_its_requirements() -> None:
    before = {**project(), "tests/test_outcome.py": python_test("RPT-EXAMPLE-1").replace("event", "watch_event")}
    kept = {**before, "tests/test_outcome.py": python_test("RPT-EXAMPLE-1").replace("event", "follow_event")}
    assert checked(kept, before, upgrade_body())["errors"] == []
    (ordinary,) = checked(kept, before, contract_body())["errors"]
    assert "no-spec must not change spec-marked tests" in ordinary
    dropped = {**before, "tests/test_outcome.py": "def test_outcome():\n    assert follow_event\n"}
    errors = checked(dropped, before, upgrade_body())["errors"]
    assert "an upgrade's test adaptations must keep proving their requirements; no test marks RPT-EXAMPLE-1" in errors


@pytest.mark.spec("CHECK-UPGRADE-4", "CONTRACT-CHANGE-6")
def test_the_allowance_keeps_feature_statuses_and_implemented_test_proof() -> None:
    before = {path: text for path, text in project().items() if not path.startswith("tests/")}
    after = renamed(before)
    errors = specs.report(after, before, specs.LAYOUT, upgrade_body())["errors"]
    assert f"{PRODUCT}: RPT-EXAMPLE-1 newly/changed implemented requirement has no test marker" in errors
    listed = specs.report(renamed(project()), project(), specs.LAYOUT, upgrade_body())
    assert [item["feature"] for item in listed["changed implemented features"]] == [f"{PRODUCT}#reporting"]


@pytest.mark.spec("CONTRACT-CHANGE-6", "CHECK-KIND-1")
def test_existing_rewording_and_unnumbered_cleanup_stay_eligible_with_their_reviews() -> None:
    built = {PRODUCT: spec(status="implemented"), "tests/test_outcome.py": python_test("RPT-EXAMPLE-1")}
    reworded = {**built, PRODUCT: built[PRODUCT].replace("report its outcome", "publish its outcome")}
    report = checked(reworded, built, contract_body())
    assert report["errors"] == [] and report["changed implemented features"][0]["feature"] == f"{PRODUCT}#reporting"
    unnumbered = {PRODUCT: spec(status="implemented", requirement="The report report stays available.\n")}
    cleaned = {PRODUCT: spec(status="implemented", requirement="The report stays available.\n")}
    report = checked(cleaned, unnumbered, contract_body())
    assert report["errors"] == [] and report["changed unnumbered features"] == [
        {"feature": f"{PRODUCT}#reporting", "status": "implemented"}
    ]
    assert "interface adaptation candidates" not in report


# The interface-only proof review ----------------------------------------------------------------------------------


def upgrade_lead(world: World, body: str | None = None) -> Any:
    world.gh.advance_main(**project())
    return world.lead(body or upgrade_body(), labels={UPGRADE_LABEL})


def results(body: str, reviews: list[dict[str, Any]] | None = None, review: Any = None) -> dict[str, Any]:
    value: dict[str, Any] = {"criteria": criteria(body), "spec_reviews": reviews or []}
    if review is not None:
        value["upgrade_review"] = review
    return value


MIRRORS = [
    {"feature": f"{PRODUCT}#reporting", "verdict": "mirrors", "evidence": ["https://example.test/review/independent"]}
]


def adapt(lead: Any, *, hook: bool = True, technical: bool = True, target: str = "1.5.0") -> None:
    base = project()
    files = renamed(base)
    if technical:
        files[TECHNICAL] = base[TECHNICAL].replace(OLD_COMMAND, NEW_COMMAND)
    if hook:
        files[HOOK] = base[HOOK].replace(OLD_COMMAND, NEW_COMMAND)
    lead.commit(**{**files, CONFIG: base[CONFIG].replace("1.4.0", target)})


@pytest.mark.spec("EXI-PIN-2", "EXP-ADOPT-3", "EXP-ADOPT-4")
@pytest.mark.parametrize("rollback", [False, True])
def test_new_unreserved_work_stops_an_already_proven_format_transition(world: World, rollback: bool) -> None:
    target = "0.39.0" if rollback else "1.5.0"
    body = upgrade_body(target)
    if not rollback:
        body = body.replace("1.4.0", "0.39.0")
    lead = upgrade_lead(world, body)
    adapt(lead, target=target)
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    lead.prove(results(body, reviews, upgrade_review()))
    assert lead.run("queue")["ok"]
    world.step()
    late = None

    def after_premerge(gh: Any) -> None:
        nonlocal late
        if gh.log[-1] != ("status", (lead.repo.head, gh.settings.premerge_context, "success")):
            return
        gh.after_write.remove(after_premerge)
        if rollback:
            late = world.issue(contract_body(kind="hitl-explore"))
            world.approve(late)
        else:
            gates = (
                "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
                "| AC-1 | Accept the decision record | human: @alice | comment |"
            )
            late = world.issue(contract_body(kind="hitl-decide", criteria=gates))

    world.gh.after_write.append(after_premerge)
    world.gh.finish(lead.pr)
    world.step()
    assert late is not None
    assert world.gh.pull(lead.pr).draft and world.gh.issue(lead.issue).lane == "Working"
    assert world.gh.issue(late).lane == ("Approved" if rollback else "Draft")
    assert not world.gh.authorized_ci()


@pytest.mark.spec("EXI-PIN-2")
@pytest.mark.parametrize("change", ["legacy", "revision", "proof"])
def test_cutover_rechecks_its_authority_after_premerge(world: World, change: str) -> None:
    from delivery_world import legacy_body

    body = upgrade_body().replace("1.4.0", "0.39.1-preview.1")
    lead = upgrade_lead(world, body)
    adapt(lead)
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    lead.prove(results(body, reviews, upgrade_review()))
    assert lead.run("queue")["ok"]
    world.step()
    main = world.gh.main_sha()

    def after_premerge(gh: Any) -> None:
        if gh.log[-1] != ("status", (lead.repo.head, gh.settings.premerge_context, "success")):
            return
        gh.after_write.remove(after_premerge)
        if change == "legacy":
            legacy = legacy_body(outcome="evidence").replace(" Outcome", "  Outcome ##").replace("\n", "\r\n")
            assert contract.declared_outcome(contract.parse_contract(legacy, DEFAULT_BRANCH)) == "evidence"
            world.issue(legacy)
        elif change == "revision":
            gh.issues[lead.issue].body = body.replace("## Goal\n", "## Goal\n\nChanged goal.\n")
            assert gh.issues[lead.issue].body != body
        else:
            comments = gh.comments_by_issue[lead.issue]
            comments.remove(next(c for c in comments if '"kind":"proof"' in c.body))

    world.gh.after_write.append(after_premerge)
    world.gh.finish(lead.pr)
    world.step()
    assert after_premerge not in world.gh.after_write
    assert world.gh.main_sha() == main
    assert world.gh.pull(lead.pr).draft and world.gh.issue(lead.issue).lane == "Working"


@pytest.mark.spec("EXI-PIN-2")
def test_inventory_rechecks_dependencies_and_legacy_work(world: World) -> None:
    from delivery import adoption
    from delivery.github import UnavailableError
    from delivery_world import legacy_body

    body = upgrade_body().replace("1.4.0", "0.39.1-preview.1")
    other = world.issue()
    dependent = world.issue()
    world.approve(dependent)
    initial = adoption.upgrade_inventory(world.gh, body, 0)
    world.gh.issues[dependent].blocked_by = (other,)
    assert adoption.upgrade_inventory(world.gh, body, 0) != initial
    world.gh.issues[dependent].labels.add(world.gh.settings.taken_label)
    with pytest.raises(ValueError, match="active assignment"):
        adoption.upgrade_inventory(world.gh, body, 0)
    world.gh.issues[dependent].labels.clear()
    world.gh.unavailable_reads.add("open_issue_bodies")
    with pytest.raises(UnavailableError):
        adoption.upgrade_inventory(world.gh, body, 0)
    world.gh.unavailable_reads.clear()
    old = world.issue(legacy_body(outcome="evidence"))
    with pytest.raises(ValueError, match=f"#{old}"):
        adoption.upgrade_inventory(world.gh, body, 0)


@pytest.mark.spec("UPGRADE-GUIDE-4")
def test_skipped_releases_require_both_mappings_across_the_project(world: World) -> None:
    first = {"old": "reportMode", "new": "outputMode", "adaptation": "Keep the selected mode."}
    second = {"old": "report-job.yml", "new": "output-job.yml", "adaptation": "Keep all job inputs."}
    previous = None
    for changes in ([first], [first, second]):
        current = json.dumps({"schema": 1, "changes": changes})
        notes = interfaces.notes_section(current, previous)
        assert all(value in notes for value in changes[-1].values())
        previous = current
    workflow = ".github/workflows/custom.yml"
    test = "tests/test_outcome.py"
    base = project("reportMode with report-job.yml")
    base[CONFIG] = json.dumps({**json.loads(base[CONFIG]), "reportMode": "compact"})
    base[workflow] = "jobs:\n  custom:\n    uses: ./.github/workflows/report-job.yml\n    with:\n      mode: compact\n"
    base[HOOK] = 'echo "$reportMode"\n'
    base[test] += '    assert config["reportMode"] == "compact"\n'
    world.gh.advance_main(**base)
    target = "1.6.0"
    latest = NOTES.replace("1.5.0", target)
    body = upgrade_body(target, latest)
    lead = world.lead(body, labels={UPGRADE_LABEL})
    mappings = [{"old": entry["old"], "new": entry["new"]} for entry in (first, second)]
    review = upgrade_review(notes=[NOTES, latest], mappings=mappings, behavior="Compact reporting preserved.")
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    proof = results(body, reviews, review)
    lead.commit(**{CONFIG: base[CONFIG].replace("1.4.0", target)})
    stale = lead.run("proof", proof)
    assert refusal(stale) == "spec-review-missing"
    assert all(path in stale["refusal"]["reason"] for path in (CONFIG, workflow, HOOK, test, PRODUCT, TECHNICAL))
    updated = {
        path: text.replace("reportMode", "outputMode").replace("report-job.yml", "output-job.yml")
        for path, text in base.items()
    }
    updated[CONFIG] = updated[CONFIG].replace("1.4.0", target)
    lead.commit(**updated)
    lead.prove(proof)


@pytest.mark.spec("SPEC-UPGRADE-2", "CHECK-UPGRADE-3")
def test_an_upgrade_without_its_interface_only_review_is_refused(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    adapt(lead)
    candidates = interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    missing = lead.run("proof", results(body, MIRRORS + candidates))
    assert refusal(missing) == "spec-review-missing" and "interface-only review" in str(missing)
    unreviewed = lead.run("proof", results(body, MIRRORS, upgrade_review()))
    assert refusal(unreviewed) == "spec-review-missing"
    assert f"{PRODUCT}#reporting is an interface adaptation candidate without an interface-only verdict" in str(
        unreviewed
    )


@pytest.mark.spec(
    "SPEC-UPGRADE-2", "CHECK-UPGRADE-2", "CHECK-UPGRADE-3", "CHECK-UPGRADE-4", "DEP-SPLICE-4", "DEP-SPLICE-5"
)
def test_a_review_of_edited_files_only_misses_a_stale_reference_outside_the_diff(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    adapt(lead, hook=False)
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    stale = lead.run("proof", results(body, reviews, upgrade_review()))
    assert refusal(stale) == "spec-review-missing"
    assert f"'{OLD_COMMAND}' (now '{NEW_COMMAND}') is still referenced, outside the diff included, by {HOOK}" in str(
        stale
    )
    adapt(lead)
    lead.prove(results(body, reviews, upgrade_review()))


@pytest.mark.spec("CHECK-UPGRADE-2", "CHECK-UPGRADE-3", "DEP-SPLICE-5")
def test_an_untouched_spec_naming_the_old_command_fails_completeness(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    adapt(lead, technical=False)
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting")
    stale = lead.run("proof", results(body, reviews, upgrade_review()))
    assert refusal(stale) == "spec-review-missing" and TECHNICAL in stale["refusal"]["reason"]
    retained = upgrade_review(
        mappings=[{"old": OLD_COMMAND, "new": NEW_COMMAND, "retained": [{"path": TECHNICAL, "reason": "x"}]}]
    )
    lead.prove(results(body, reviews, retained))


@pytest.mark.spec("CHECK-UPGRADE-3", "SPEC-UPGRADE-2")
def test_a_partial_or_non_interface_only_review_is_refused(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    adapt(lead)
    partial = lead.run("proof", results(body, MIRRORS + interface_only(f"{PRODUCT}#reporting"), upgrade_review()))
    assert refusal(partial) == "spec-review-missing"
    assert f"{TECHNICAL}#reporting is an interface adaptation candidate" in partial["refusal"]["reason"]
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    changed = lead.run("proof", results(body, reviews, upgrade_review(verdict="behavior-change")))
    assert refusal(changed) == "spec-review-missing" and "only interface-only" in changed["refusal"]["reason"]
    unsupported = lead.run("proof", results(body, reviews, upgrade_review(mappings=[])))
    assert refusal(unsupported) == "spec-review-missing"
    assert "spec edits without a documented interface mapping are unsupported" in unsupported["refusal"]["reason"]
    unfounded = lead.run("proof", results(body, reviews, upgrade_review(behavior="")))
    assert refusal(unfounded) == "spec-review-missing" and "behavior is preserved" in unfounded["refusal"]["reason"]


@pytest.mark.spec("CHECK-UPGRADE-3")
def test_no_spec_edit_is_not_a_completeness_finding(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    base = project()
    lead.commit(**{HOOK: base[HOOK].replace(OLD_COMMAND, NEW_COMMAND), CONFIG: base[CONFIG].replace("1.4", "1.5")})
    assert refusal(lead.run("proof", results(body))) == "spec-review-missing"
    stale = lead.run("proof", results(body, review=upgrade_review()))
    assert refusal(stale) == "spec-review-missing"
    assert PRODUCT in stale["refusal"]["reason"] and TECHNICAL in stale["refusal"]["reason"]


@pytest.mark.spec("CHECK-UPGRADE-3", "SPEC-UPGRADE-2", "UPGRADE-GUIDE-3")
def test_unavailable_notes_allow_filing_but_not_unverified_adaptations(world: World) -> None:
    body = upgrade_body(notes=None)
    assert contract.validate_contract(body).fields["kind"] == "afk-deliver"
    assert contract.splice_upgrade(contract.validate_contract(body)).notes is None
    lead = upgrade_lead(world, body)
    adapt(lead)
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    unverified = lead.run("proof", results(body, reviews, upgrade_review(notes=[])))
    assert refusal(unverified) == "spec-review-missing" and "its mappings are unverified" in str(unverified)


@pytest.mark.spec("CHECK-UPGRADE-4", "SPEC-UPGRADE-2")
def test_one_review_may_give_both_findings_but_neither_replaces_the_other(world: World) -> None:
    body = upgrade_body()
    lead = upgrade_lead(world, body)
    adapt(lead)
    candidates = interface_only(
        f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting", evidence="https://example.test/review/one"
    )
    without_mirrors = lead.run("proof", results(body, candidates, upgrade_review()))
    assert refusal(without_mirrors) == "spec-review-missing"
    assert "was implemented and its text changed: it needs a review verdict" in str(without_mirrors)
    one = [{"feature": f"{PRODUCT}#reporting", "verdict": "mirrors", "evidence": ["https://example.test/review/one"]}]
    lead.prove(results(body, one + candidates, upgrade_review(evidence=["https://example.test/review/one"])))
    proof = world.gh.records(lead.issue)[-1]
    assert proof["kind"] == "proof"


@pytest.mark.spec("SPEC-UPGRADE-1")
def test_ordinary_deliveries_keep_their_existing_review_rules(world: World) -> None:
    world.gh.advance_main(**project())
    lead = world.lead()
    lead.commit(**{HOOK: project()[HOOK].replace(OLD_COMMAND, NEW_COMMAND)})
    body = world.gh.issues[lead.issue].body
    stray = lead.run("proof", results(body, review=upgrade_review()))
    assert refusal(stray) == "spec-review-missing" and "only for a whole-release SPLICE upgrade" in str(stray)
    malformed = lead.run("proof", results(body, interface_only(f"{PRODUCT}#reporting")))
    assert refusal(malformed) == "spec-review-missing"
    lead.prove(results(body))


# Informed approval and the deferred go ----------------------------------------------------------------------------


def approved_upgrade(world: World, body: str | None = None, source: str = APPROVAL) -> int:
    issue = world.issue(body or upgrade_body(), labels={UPGRADE_LABEL})
    revision = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("validate", issue, None)["ok"]
    assert world.assistant("approve", issue, revision, source, "human", None)["ok"]
    return issue


def authorize(world: World, issue: int, source: str = GO) -> dict[str, Any]:
    ctx = world.context(world.assistant_repo, issue, "assistant")
    return lifecycle.execute(ctx, "authorize", lambda: lifecycle.authorize(ctx, source, ASSISTANT_LINK))


@pytest.mark.spec("ASSIST-CONTRACT-2", "ASSIST-UPGRADE-7", "CONTRACT-APPROVE-2", "GATE-GO-1", "REC-UPGRADE-2")
@pytest.mark.parametrize("upgrade", [False, True], ids=["ordinary-contract", "tier-and-budget-upgrade"])
@pytest.mark.parametrize(
    "instruction", ["explicit amend-and-dispatch", "approval with edits to an approve-and-start offer"]
)
def test_precise_amendment_and_go_need_no_second_human_turn(world: World, upgrade: bool, instruction: str) -> None:
    from test_spec_m4 import says

    says(
        (CARD,),
        instruction,
        "verify all and only the specified edits",
        "record approval and dispatch go against that exact validated revision",
        "receipt, not another approval question",
        "Dispatch as soon as eligible without another human turn",
    )
    body = upgrade_body().replace("standard, 400", "critical, 400") if upgrade else contract_body(kind="hitl-spec")
    issue = world.issue(body, labels={UPGRADE_LABEL} if upgrade else set())
    old = lifecycle.revision(body)
    revised = body.replace("high, 500", "high, 450").replace("critical, 400", "standard, 250")
    assert revised != body
    assert world.assistant("amend", issue, revised, old, APPROVAL)["ok"]
    validated = world.assistant("validate", issue, None)
    assert validated["ok"]
    revision = validated["validation"]["revision"]
    assert revision == lifecycle.revision(revised) != old
    summary = f"The human approved the specified edits and dispatch through {instruction}."
    assert world.assistant("approve", issue, revision, APPROVAL, "human", None, None, summary)["ok"]
    if upgrade:
        assert authorize(world, issue, summary)["ok"]
    assert world.assistant("dispatch", issue)["ok"]
    records = world.gh.records(issue)
    approval = next(r for r in records if r["kind"] == "approval")
    reservation = next(r for r in records if r.get("dispatch", {}).get("phase") == "reservation")
    assert approval["contract"] == reservation["contract"] == revision
    assert approval["approval"]["summary"] == summary
    if upgrade:
        go = next(r["dispatch"] for r in records if r.get("dispatch", {}).get("phase") == "authorization")
        assert go["revision"] == revision and go["target"] == "1.5.0" and go["source"] == summary


@pytest.mark.spec("ASSIST-CONTRACT-2", "ASSIST-UPGRADE-7", "GATE-GO-1")
@pytest.mark.parametrize(
    "safeguard",
    [
        "Edits alone or approval alone grant no dispatch",
        "ambiguous, missing, extra, stale or invalid",
        "A separate hold still applies",
        "A different upgrade target requires fresh informed review",
        "Contract approval never authorizes applying an installation preview or passing a human sign-off",
    ],
)
def test_amend_and_dispatch_guidance_preserves_consent_boundaries(safeguard: str) -> None:
    from test_spec_m4 import says

    says((CARD,), safeguard)


@pytest.mark.spec("ASSIST-CONTRACT-2", "ASSIST-UPGRADE-7", "GATE-GO-1")
def test_precise_amendments_do_not_reuse_stale_or_invalid_approval(world: World) -> None:
    issue = approved_upgrade(world)
    old = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("shelve", issue, "The human requested precise tier and budget edits.")["ok"]
    invalid = upgrade_body().replace("standard, 400", "standard, invalid")
    assert refusal(world.assistant("amend", issue, invalid, old, APPROVAL)) == "invalid-contract"
    assert lifecycle.revision(world.gh.issues[issue].body) == old
    revised = upgrade_body().replace("standard, 400", "standard, 250")
    assert world.assistant("amend", issue, revised, old, APPROVAL)["ok"]
    assert refusal(world.assistant("approve", issue, old, APPROVAL, "human", None)) == "revision-mismatch"
    assert refusal(world.assistant("dispatch", issue)) == "illegal-transition"
    revision = lifecycle.revision(revised)
    assert world.assistant("approve", issue, revision, APPROVAL, "human", None)["ok"]
    assert world.assistant("status", issue)["upgrade_go"]["authorized"] is False
    assert not any(r.get("dispatch", {}).get("phase") == "reservation" for r in world.gh.records(issue))


@pytest.mark.spec("UPGRADE-GUIDE-1", "UPGRADE-GUIDE-2", "UPGRADE-GUIDE-3")
@pytest.mark.parametrize("target", ["1.5.0-preview.2", "1.3.0"])
def test_guided_request_and_repeat(world: World, target: str) -> None:
    world.gh.advance_main(**project())
    before = world.gh.branches.copy()

    def file(version: str) -> dict[str, Any]:
        ctx = world.context(world.assistant_repo, 0, "assistant")
        body = upgrade_body(version, notes=None)
        return lifecycle.execute(ctx, "file", lambda: lifecycle.file_contract(ctx, "Move SPLICE", body))

    assert refusal(file("1.4.0")) == "invalid-contract"
    assert not world.gh.issues
    result = file(target)
    assert result["ok"], result
    number = result["issue"]
    issue = world.gh.issue(number)
    assert issue.labels == {UPGRADE_LABEL} and issue.lane == "Draft"
    assert target in result["review_card"] and "unavailable" in result["review_card"]
    assert contract.splice_upgrade(contract.validate_contract(issue.body)) == contract.SpliceUpgrade(
        "1.4.0", target, None, True
    )
    writes = world.gh.log.copy()
    repeat = file(target)
    assert refusal(repeat) == "invalid-contract" and f"#{number}" in repeat["refusal"]["reason"]
    assert not authorize(world, number)["ok"]
    assert world.gh.log == writes and not world.gh.records(number)
    assert world.gh.branches == before and not world.gh.pulls and list(world.gh.issues) == [number]


@pytest.mark.spec("REC-UPGRADE-1", "ASSIST-UPGRADE-7", "PRIV-ROUTE-2")
def test_one_reply_records_approval_and_the_go_as_two_sourced_decisions(world: World) -> None:
    issue = approved_upgrade(world)
    assert "authorize" in world.assistant("status", issue)["allowed_commands"]
    authorized = authorize(world, issue)
    assert authorized["ok"] and authorized["upgrade_go"]["authorized"] is True
    approval, go = [r for r in world.gh.records(issue) if r["kind"] in {"approval", "dispatch"}]
    # One reply: two distinct decisions, each with its own decision summary, with no reply or chat route published.
    assert (approval["approval"]["source"], approval["approval"]["authority"]) == ("session", "human")
    assert approval["approval"]["summary"] != GO
    reply = GO
    chat = go["dispatch"]["assistant"]
    assert world.resolved(chat, issue, "assistant") == ASSISTANT_LINK
    assert go["dispatch"] == {
        "phase": "authorization",
        "revision": lifecycle.revision(world.gh.issues[issue].body),
        "assistant": chat,
        "source": reply,
        "target": "1.5.0",
    }
    assert "agent-host-session" not in json.dumps(world.gh.records(issue))
    assert REPLY not in json.dumps(world.private_files())
    assert authorize(world, issue)["changed"] is False
    status = world.assistant("status", issue)
    assert status["upgrade_go"]["source"] == reply and status["upgrade_go"]["eligible"] is True
    assert world.gh.settings.taken_label not in world.gh.issues[issue].labels


@pytest.mark.spec("REC-UPGRADE-2", "ASSIST-UPGRADE-7", "UPGRADE-GUIDE-3")
def test_approval_alone_or_a_changed_proposal_holds_no_go(world: World) -> None:
    busy = world.lead()
    issue = approved_upgrade(world)
    assert world.assistant("status", issue)["upgrade_go"]["authorized"] is False
    observed = lifecycle.observe(world.gh, issue)
    other = lifecycle.new_record(
        "dispatch",
        issue=issue,
        actor="assistant",
        owner=None,
        contract=observed.revision,
        source="Approved",
        target="Approved",
        operation=world.new_id(),
        dispatch={
            "phase": "authorization",
            "revision": observed.revision,
            "assistant": ASSISTANT_LINK,
            "source": REPLY,
            "target": "1.6.0",
        },
    )
    world.gh.comment(issue, lifecycle.format_record(other))
    assert world.assistant("status", issue)["upgrade_go"]["authorized"] is False
    assert authorize(world, issue)["ok"]
    assert refusal(world.assistant("dispatch", issue)) == "upgrade-not-idle"
    assert world.assistant("shelve", issue, "The human decided to shelve this for now.")["ok"]
    new = upgrade_body(target="1.6.0")
    old = lifecycle.revision(world.gh.issues[issue].body)
    assert world.assistant("amend", issue, new, old, APPROVAL)["ok"]
    assert world.assistant("approve", issue, lifecycle.revision(new), APPROVAL, "human", None)["ok"]
    world.gh.issues[busy.issue].lane = "Done"
    assert world.assistant("status", issue)["upgrade_go"]["authorized"] is False
    assert all(record.get("dispatch", {}).get("phase") != "reservation" for record in world.gh.records(issue))


@pytest.mark.spec("REC-UPGRADE-3", "ASSIST-UPGRADE-8", "ASSIST-UPGRADE-11")
def test_a_blocked_go_survives_eligibility_checks_without_reserving(world: World) -> None:
    busy = world.lead()
    issue = approved_upgrade(world)
    assert authorize(world, issue)["ok"]
    for _check in range(2):
        refused = world.assistant("dispatch", issue)
        assert refusal(refused) == "upgrade-not-idle"
        status = world.assistant("status", issue)
        assert status["upgrade_go"]["authorized"] is True and status["upgrade_go"]["blockers"] == [busy.issue]
        assert status["upgrade_go"]["eligible"] is False
        assert "reservation" not in json.dumps(world.gh.records(issue))
    world.gh.issues[busy.issue].lane = "Done"
    assert world.assistant("status", issue)["upgrade_go"]["eligible"] is True
    assert world.assistant("dispatch", issue)["ok"]
    assert world.assistant("status", issue)["upgrade_go"]["authorized"] is False


@pytest.mark.spec("REC-UPGRADE-3", "ASSIST-UPGRADE-16")
def test_held_ordinary_work_gets_no_go_from_records(world: World) -> None:
    held = world.issue()
    world.approve(held)
    status = world.assistant("status", held)
    assert "upgrade_go" not in status and "authorize" not in status["allowed_commands"]
    ctx = world.context(world.assistant_repo, held, "assistant")
    refused = lifecycle.execute(ctx, "authorize", lambda: lifecycle.authorize(ctx, REPLY, ASSISTANT_LINK))
    assert refusal(refused) == "illegal-transition"


# Explicit completion and the safe primary checkout ----------------------------------------------------------------


def completion(world: World, issue: int, repo: Any) -> dict[str, Any]:
    ctx = world.context(repo, issue, "assistant")
    try:
        return lifecycle.complete_upgrade(ctx, ASSISTANT_LINK)
    except lifecycle.RefusalError as error:
        return lifecycle.cli_failure("complete-upgrade", issue, error)


def merged_upgrade(world: World, target: str = "1.5.0") -> tuple[Any, Any]:
    """A merged upgrade with the primary checkout still at 1.4.0."""
    world.gh.advance_main(**project())
    checkout = primary_checkout(world.objects, world.trees)
    checkout.head = world.gh.branches[DEFAULT_BRANCH]
    checkout.remote_branches = world.gh.branches
    notes = NOTES.replace("1.5.0", target)
    issue = approved_upgrade(world, upgrade_body(target, notes))
    assert authorize(world, issue)["ok"]
    lead = world.dispatch(issue)
    assert lead.run("start")["ok"]
    body = world.gh.issues[issue].body
    adapt(lead, target=target)
    lead.push()
    lead.prove(
        results(
            body,
            MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting"),
            upgrade_review(notes=[notes]),
        )
    )
    assert lead.run("queue")["ok"]
    assert lead.cli("watch")["state"] == "Done"
    return lead, checkout


@pytest.mark.spec("UPGRADE-GUIDE-5")
def test_rollback_handoff(world: World) -> None:
    lead, checkout = merged_upgrade(world, "1.3.0")
    assert lead.close()["ok"] and len(world.gh.pulls) == 1
    done = completion(world, lead.issue, checkout)
    assert done["checkout"]["outcome"] == "advanced"
    assert "1.4.0 to 1.3.0" in done["private"]["handoff_prompt"]
    assert done["private"]["references"][done["final_action"]["archive_chat"]] == lead.owner


@pytest.mark.spec(
    "ASSIST-UPGRADE-12",
    "PIN-COMPLETE-3",
    "INSTALL-COMPLETE-1",
    "INSTALL-COMPLETE-3",
    "ASSIST-UPGRADE-14",
    "PRIV-ROUTE-9",
)
def test_the_outgoing_assistant_completes_the_upgrade_from_its_older_checkout(world: World) -> None:
    lead, checkout = merged_upgrade(world)
    early = completion(world, lead.issue, checkout)
    assert early["ok"] and "final_action" not in early and "completion-unreported" in early["flags"]
    assert early["checkout"]["outcome"] == "advanced" and early["changed"] is True
    assert checkout.head == world.gh.branches[DEFAULT_BRANCH]
    assert lead.close()["ok"]
    done = completion(world, lead.issue, checkout)
    assert done["private"]["references"][done["final_action"]["archive_chat"]] == lead.owner
    assert done["checkout"]["outcome"] == "current" and done["changed"] is False
    assert done["handoff"]["previous"] == "1.4.0" and done["handoff"]["new"] == "1.5.0"
    assert ASSISTANT_LINK not in json.dumps({k: v for k, v in done.items() if k != "private"})
    assert "agent-host-session" not in json.dumps(world.gh.records(lead.issue))
    assert done["private"]["handoff_prompt"] == (
        f"SPLICE was upgraded from 1.4.0 to 1.5.0. The previous Assistant chat is here: {ASSISTANT_LINK}. "
        "Read its available context, archive it, and resume work."
    )


@pytest.mark.spec("PIN-COMPLETE-3", "INSTALL-COMPLETE-2", "INSTALL-COMPLETE-3", "ASSIST-UPGRADE-12")
def test_an_unsafe_checkout_still_completes_and_reports_recovery(world: World) -> None:
    lead, checkout = merged_upgrade(world)
    assert lead.close()["ok"]
    before = checkout.head
    checkout.is_dirty = True
    unsafe = completion(world, lead.issue, checkout)
    assert unsafe["ok"] and unsafe["private"]["references"][unsafe["final_action"]["archive_chat"]] == lead.owner
    assert unsafe["checkout"]["outcome"] == "untouched" and unsafe["checkout"]["condition"].startswith("dirty")
    assert "Keep your local work yourself" in unsafe["checkout"]["recovery"] and unsafe["changed"] is False
    assert "start a new Factory Assistant chat" in unsafe["checkout"]["recovery"]
    assert checkout.head == before


@pytest.mark.spec("PIN-COMPLETE-1")
def test_completion_is_only_for_a_merged_splice_upgrade(world: World) -> None:
    ordinary = world.lead()
    assert ordinary.deliver()["ok"] and ordinary.cli("watch")["state"] == "Done"
    assert refusal(completion(world, ordinary.issue, world.assistant_repo)) == "illegal-transition"
    waiting = approved_upgrade(world)
    assert refusal(completion(world, waiting, world.assistant_repo)) == "illegal-transition"


def clone(tmp_path: Path, origin: Path, name: str) -> Path:
    work = tmp_path / name
    run_git(tmp_path, "clone", "-q", str(origin), str(work))
    for key, value in (("user.email", "t@example.com"), ("user.name", "T"), ("commit.gpgsign", "false")):
        run_git(work, "config", key, value)
    return work


def advanced_remote(repo: Path, tmp_path: Path) -> str:
    """Another checkout merges an upgrade into origin/main; `repo` stays behind. Returns the new remote head."""
    other = clone(tmp_path, repo / "../origin.git", "other")
    (other / "pinned.txt").write_text("1.5.0\n")
    run_git(other, "add", ".")
    run_git(other, "commit", "-qm", "Upgrade")
    run_git(other, "push", "-q", "origin", "main")
    return run_git(other, "rev-parse", "HEAD")


@pytest.mark.spec("INSTALL-COMPLETE-1", "PIN-COMPLETE-2", "INSTALL-COMPLETE-3")
def test_a_clean_checkout_strictly_behind_fast_forwards_without_a_merge(repo: Path, tmp_path: Path) -> None:
    remote = advanced_remote(repo, tmp_path)
    before = run_git(repo, "rev-parse", "HEAD")
    outcome = lifecycle.advance_checkout(GitRepo(str(repo)), "main")
    assert outcome["outcome"] == "advanced" and outcome["recovery"] is None
    assert run_git(repo, "rev-parse", "HEAD") == remote
    assert run_git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()[1:] == [before]
    again = lifecycle.advance_checkout(GitRepo(str(repo)), "main")
    assert again["outcome"] == "current" and again["condition"] is None


@pytest.mark.spec("INSTALL-COMPLETE-2", "PIN-COMPLETE-2", "INSTALL-COMPLETE-3")
@pytest.mark.parametrize("state", ["dirty", "staged", "untracked", "other-branch", "detached", "ahead", "diverged"])
def test_an_unsafe_checkout_is_left_untouched(repo: Path, tmp_path: Path, state: str) -> None:
    advanced_remote(repo, tmp_path)
    if state == "dirty":
        (repo / "README.md").write_text("local work\n")
    elif state == "staged":
        (repo / "README.md").write_text("staged work\n")
        run_git(repo, "add", "README.md")
    elif state == "untracked":
        (repo / "notes.txt").write_text("local notes\n")
    elif state == "other-branch":
        run_git(repo, "switch", "-q", "-c", "topic")
    elif state == "detached":
        run_git(repo, "switch", "-q", "--detach")
    else:
        if state == "ahead":
            run_git(repo, "pull", "-q", "--ff-only", "origin", "main")
        (repo / "local.txt").write_text("local commit\n")
        run_git(repo, "add", ".")
        run_git(repo, "commit", "-qm", "Local")
    head, status = run_git(repo, "rev-parse", "HEAD"), run_git(repo, "status", "--porcelain")
    outcome = lifecycle.advance_checkout(GitRepo(str(repo)), "main")
    assert outcome["outcome"] == "untouched" and outcome["recovery"]
    assert outcome["condition"].startswith({"staged": "dirty", "untracked": "dirty"}.get(state, state))
    assert (run_git(repo, "rev-parse", "HEAD"), run_git(repo, "status", "--porcelain")) == (head, status)
    assert run_git(repo, "stash", "list") == ""


@pytest.mark.spec("PIN-COMPLETE-2", "INSTALL-COMPLETE-3")
def test_an_unreadable_remote_head_leaves_the_checkout_untouched(repo: Path) -> None:
    run_git(repo, "remote", "set-url", "origin", str(repo / "missing.git"))
    head = run_git(repo, "rev-parse", "HEAD")
    outcome = lifecycle.advance_checkout(GitRepo(str(repo)), "main")
    assert outcome["outcome"] == "untouched" and outcome["condition"].startswith("remote-unavailable")
    assert run_git(repo, "rev-parse", "HEAD") == head


@pytest.mark.spec("PIN-COMPLETE-1", "PIN-COMPLETE-3")
def test_only_explicit_completion_runs_on_an_older_checkout(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from test_release import installed
    from test_upgrade_release import merge_pin, set_pin

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv(common.DISPATCHED, raising=False)
    installed(repo)
    current = json.loads((repo / CONFIG).read_text())["spliceVersion"]
    newer = "99.0.0"
    merge_pin(repo, newer)
    run_git(repo, "reset", "-q", "--hard", "HEAD~1")
    set_pin(repo, current)
    head, tracking = run_git(repo, "rev-parse", "HEAD"), run_git(repo, "rev-parse", "origin/main")
    with pytest.raises(common.BlockedError, match="pull main and start a new chat"):
        splice_release.dispatch("assistant", ["--issue", "5", "status", "--target", str(repo)])
    with pytest.raises(common.BlockedError, match="pull main and start a new chat"):
        splice_release.dispatch("doctor", ["--target", str(repo)])
    assert splice_release.dispatch("assistant", ["--issue", "5", "complete-upgrade", "--target", str(repo)]) is None
    with pytest.raises(common.VersionSkewError):
        common.load_config(repo, required=True)
    assert common.load_config(repo, required=True, pinned=False)["spliceVersion"] == current
    assert (run_git(repo, "rev-parse", "HEAD"), run_git(repo, "rev-parse", "origin/main")) == (head, tracking)


# The disposable end-to-end upgrade ----------------------------------------------------------------------------------


@pytest.mark.spec("DEP-SPLICE-3", "DEP-SPLICE-6", "ASSIST-UPGRADE-7", "ASSIST-UPGRADE-11", "PIN-COMPLETE-3")
def test_a_recorded_rename_flows_from_delivery_to_a_safe_handoff(world: World) -> None:
    before = splice_source(record=[])
    delivered = splice_source("follow", record=[RENAME])
    recorded, errors = interfaces.check(delivered, before)
    assert errors == [] and recorded == [RENAME]
    notes = interfaces.notes_section(delivered[interfaces.RECORD], before[interfaces.RECORD])
    assert f"| {OLD_COMMAND} | {NEW_COMMAND} |" in notes
    busy = world.lead()
    world.gh.advance_main(**project())
    checkout = primary_checkout(world.objects, world.trees)
    checkout.head, checkout.remote_branches = world.gh.branches[DEFAULT_BRANCH], world.gh.branches
    issue = approved_upgrade(world)
    assert authorize(world, issue)["ok"]
    assert refusal(world.assistant("dispatch", issue)) == "upgrade-not-idle"
    assert busy.deliver()["ok"] and busy.cli("watch")["state"] == "Done"
    assert world.assistant("status", issue)["upgrade_go"]["eligible"] is True
    lead = world.dispatch(issue)
    assert lead.run("start")["ok"]
    body = world.gh.issues[issue].body
    reviews = MIRRORS + interface_only(f"{PRODUCT}#reporting", f"{TECHNICAL}#reporting")
    adapt(lead, hook=False)
    assert refusal(lead.run("proof", results(body, reviews, upgrade_review()))) == "spec-review-missing"
    adapt(lead)
    lead.push()
    lead.prove(results(body, reviews, upgrade_review()))
    assert lead.run("queue")["ok"] and lead.cli("watch")["state"] == "Done"
    assert lead.close()["ok"]
    checkout.is_dirty = True
    unsafe = completion(world, issue, checkout)
    assert unsafe["checkout"]["outcome"] == "untouched"
    assert unsafe["private"]["references"][unsafe["final_action"]["archive_chat"]] == lead.owner
    checkout.is_dirty = False
    done = completion(world, issue, checkout)
    assert done["checkout"]["outcome"] == "advanced" and "1.4.0 to 1.5.0" in done["private"]["handoff_prompt"]


# The Factory Assistant's instructions -----------------------------------------------------------------------------


def says(paths: tuple[str, ...], *phrases: str) -> None:
    text = " ".join(" ".join((ROOT / path).read_text(encoding="utf-8").split()) for path in paths)
    assert [phrase for phrase in phrases if " ".join(phrase.split()) not in text] == []


@pytest.mark.spec("UPGRADE-GUIDE-1", "UPGRADE-GUIDE-2", "UPGRADE-GUIDE-3", "UPGRADE-GUIDE-4")
def test_upgrade_guide_stops_before_proposal_without_a_choice() -> None:
    guide = "kit/.github/skills/splice-upgrade/SKILL.md"
    says((DEPENDENCIES,), "../../splice-upgrade/SKILL.md", "including when the host lacks slash discovery")
    says(
        (guide,),
        "show only newer eligible stable releases",
        "an unavailable listing from no newer eligible release. In either case stop",
        "Even with one option, wait for an exact choice",
        "an invalid or unsupported target or the current pin",
        "refusal or cancellation, leave the pin and backlog alone and grant no start",
        "Show an existing upgrade's number and card instead of duplicating it",
        "reverse order and mapping direction on rollback",
        "Absent profiles stay off without a tuning question",
        "../splice-setup/references/upgrade.md",
        "../splice-factory-assistant/references/dependencies.md#splice-itself",
    )


@pytest.mark.spec("ASSIST-UPGRADE-5")
def test_release_information_accompanies_the_approval_request() -> None:
    says(
        (DEPENDENCIES,),
        "ask for approval in one message holding its CLI-generated review card and the release notes since the "
        "pinned release, breaking changes highlighted, or an explicit statement that those notes are unavailable",
        "Unavailable notes need no separate acknowledgment and waive no upgrade proof",
    )


@pytest.mark.spec("ASSIST-UPGRADE-6")
def test_a_young_requested_release_discloses_early_adoption() -> None:
    says(
        (DEPENDENCIES,),
        "When the requested release is younger than the dashboard's 7-day hold, state its age and explain that "
        "approving this upgrade includes early adoption of that release; ask for no second waiver.",
        "The dashboard's hold and its exception for SPLICE's releases in SPLICE's own repository are unchanged.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-7")
def test_one_reply_may_approve_and_authorize_starting() -> None:
    says(
        (DEPENDENCIES,),
        "explicitly offer one reply approving this issue's exact revision and target release and authorizing its "
        "start when idle",
        "record each with that reply as its source",
        "Naming a release before review, or a reply approving alone, authorizes no start.",
        "A changed revision or target otherwise returns through validation and review; "
        "the earlier go never carries over",
        "hold it under the re-discussion rule",
    )
    says((DISPATCH,), "A SPLICE upgrade's go may be given ahead, in the reply approving it")


@pytest.mark.spec("ASSIST-UPGRADE-8", "ASSIST-UPGRADE-9")
def test_new_ordinary_starts_wait_while_existing_work_finishes() -> None:
    says(
        (DEPENDENCIES,),
        "name them without reserving or starting the upgrade, steering their deliveries or starting ordinary work "
        "around them: hold every new ordinary dispatch and let existing work finish",
        "Flag a blocker needing the human once, pointing to that Lead's question and leaving the delivery with its "
        "owner; do not prompt again on later checks.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-10")
def test_mandatory_exceptions_survive_the_wait() -> None:
    says(
        (DEPENDENCIES,),
        "`ci-full-failure` repairs and malware and KEV security contracts dispatch on pickup and are reported, and "
        "the upgrade waits until all blocking work, theirs included, finishes",
        "Nothing else dispatches once the upgrade is reserved or active.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-11")
def test_the_assistant_rechecks_without_waiting() -> None:
    says(
        (DEPENDENCIES,),
        "Recheck on your next ordinary turn and on each Lead completion message",
        "dispatch the upgrade (step 4 onward) on the recorded original go, without asking again",
        "Never start a watch, sleep, poll loop or background wait for it: stay available to the human.",
    )
    says((DISPATCH,), "recheck an authorized upgrade waiting for idle")


@pytest.mark.spec("ASSIST-UPGRADE-12")
def test_the_outgoing_assistant_finishes_before_handing_over() -> None:
    says(
        (DEPENDENCIES,),
        "you, the outgoing Assistant, finish it before any new work",
        "run `complete-upgrade --assistant ASSISTANT_LINK`",
        "Never claim an update it did not report.",
        "Archive exactly the Lead chat whose route `private.references` holds for its `final_action.archive_chat` "
        "reference, with the native archive action, never deleting it; without that action, tell the human which "
        "finished Lead chat to archive.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-13")
def test_the_successor_is_the_actual_factory_assistant() -> None:
    says(
        (DEPENDENCIES,),
        "If the host can start a chat with the Factory Assistant agent selected, start it with that prompt; otherwise "
        "ask the human to open a new Factory Assistant chat and paste it. A general chat loading a skill is no "
        "substitute.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-14")
def test_the_handoff_is_a_short_starting_prompt() -> None:
    says(
        (DEPENDENCIES,),
        "Hand over with `private.handoff_prompt`, which names the previous and new versions and links your chat; it "
        "is private output, never posted on GitHub. Add no hand-written summary, snapshot comment, "
        "standing-decisions digest or queue checklist.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-15")
def test_the_successor_reads_before_archiving_its_predecessor() -> None:
    says(
        (DEPENDENCIES,),
        "reads the context the host makes available from that chat (excerpts are enough; complete history is not "
        "required), then archives that predecessor chat, never its own, following its own definitions",
    )
    says((AGENT,), "read the context the host makes available from that chat, then archive it (never your own chat)")


@pytest.mark.spec("ASSIST-UPGRADE-16")
def test_linked_context_grants_no_go() -> None:
    says(
        (DEPENDENCIES,),
        "That context grants no go: propose ordinary work held across the upgrade again for the human's fresh go in "
        "this conversation.",
    )
    says((AGENT,), "its context is no go for held work")

"""Spec proof for the spec check, the Factory Assistant's and the Delivery Lead's instructions, dependency upkeep and
the learnings digest: the behavior the existing suites leave unasserted, and the shipped instruction text."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from conftest import ROOT, TEMPLATE, approved
from delivery import contract, github_setup, install, specs
from delivery import digest as learnings_digest
from delivery.ci import CiConfig, select_suites
from test_specs import INDEX, PRODUCT, index, index_doc, kind_errors, python_test, spec

AGENT = "kit/.github/agents/splice-factory-assistant.agent.md"
ASSISTANT = "kit/.github/skills/splice-factory-assistant/SKILL.md"
DISPATCH = "kit/.github/skills/splice-factory-assistant/references/dispatch.md"
CARD = "kit/.github/skills/splice-factory-assistant/references/contract-review-card.md"
DEPENDENCIES = "kit/.github/skills/splice-factory-assistant/references/dependencies.md"
ISSUES = "kit/.github/skills/splice-github-issues/SKILL.md"
SPEC_AUTHORING = "kit/.github/skills/splice-spec-authoring/SKILL.md"
LEAD = "kit/.github/skills/splice-delivery-lead/SKILL.md"
LEAD_SPECS = "kit/.github/skills/splice-delivery-lead/references/specs.md"
RUNTIME = "kit/.github/skills/splice-delivery-lead/references/runtime.md"
UPGRADE = "kit/.github/skills/splice-setup/references/upgrade.md"
LIFECYCLE = "kit/.github/skills/splice-delivery-workflow/references/lifecycle.md"
WORKFLOW = "kit/.github/skills/splice-delivery-workflow/SKILL.md"
CLI = "kit/.github/skills/splice-cli/SKILL.md"
BLOCK = "kit/.github/instructions/splice.instructions.md"
COMMAND_GUIDANCE = (
    ASSISTANT,
    DISPATCH,
    CARD,
    DEPENDENCIES,
    LEAD,
    LEAD_SPECS,
    RUNTIME,
    WORKFLOW,
    LIFECYCLE,
    ISSUES,
    CLI,
    BLOCK,
)


def says(paths: tuple[str, ...], *phrases: str) -> None:
    """Every phrase appears in the shipped instruction files, whatever their line wrapping. SPLICE's instructions are
    SPLICE-owned files, installed in every repository from the kit (`kit/.github/`)."""
    assert all(path.startswith("kit/.github/") for path in paths), paths
    text = " ".join(" ".join((ROOT / path).read_text(encoding="utf-8").split()) for path in paths)
    assert [phrase for phrase in phrases if " ".join(phrase.split()) not in text] == []


@pytest.mark.spec("CONTRACT-TIER-6", "CONTRACT-TIER-7")
def test_contract_form_and_writing_guidance_explain_complexity_and_write_canonical_tiers() -> None:
    form = yaml.safe_load((ROOT / "kit/.github/ISSUE_TEMPLATE/splice-contract.yml").read_text())
    help_text = next(item["attributes"]["description"] for item in form["body"] if item.get("id") == "tier_budget")
    for path in (ISSUES, DISPATCH):
        guidance = " ".join((ROOT / path).read_text().split())
        for text in (help_text, guidance):
            assert all(word in text for word in ("routine", "standard", "critical", "low-complexity", "low-risk"))
            assert "usual features and fixes" in text
            assert all(phrase in text for phrase in ("key decisions", "hard problems", "high stakes"))
    says(
        (DISPATCH,),
        "Every new or amended contract fills Tier and Budget with its canonical name",
        "Use only canonical names when writing an amendment; never set or check reasoning effort",
    )


def contract_body(kind: str, criterion: str, judge: str) -> str:
    return (
        f"### Goal\nDeliver it.\n\n### Kind\n{kind}\n\n### Boundaries\n**Decided:**\n- None\n\n**In scope:**\n- x\n\n"
        "**Out of scope:**\n- y\n\n### Acceptance criteria\n"
        "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"
        f"| AC-1 | {criterion} | {judge} | link |\n\n### References\nNone.\n\n### Tier and Budget\nmedium, 600\n"
    )


# The spec check ----------------------------------------------------------------------------------------------------


def errors_of(text: str, path: str = PRODUCT) -> list[str]:
    return specs.catalog({path: text}, changed=[path]).errors


@pytest.mark.spec("CHECK-DOC-3", "SPEC-DOC-8")
def test_one_title_and_no_coverage_tables() -> None:
    assert any("one H1" in error for error in errors_of(spec().replace("# Reports", "# Reports\n\n# Other")))
    coverage = errors_of(spec() + "\n## Specification Coverage\n\n| ID | Test |\n|---|---|\n")
    assert coverage == [
        f"{PRODUCT}: document lifecycle headers and coverage tables are forbidden (a changed document "
        "follows the spec schema)"
    ]


@pytest.mark.spec("CHECK-REQ-1")
def test_a_status_line_occurs_once_and_never_in_an_index() -> None:
    twice = errors_of(spec().replace("Status: approved", "Status: approved\nStatus: approved"))
    assert any("exactly once immediately after its heading" in error for error in twice)
    in_index = errors_of(index(body="\n## Section\nStatus: approved\n"), INDEX)
    assert any("invalid feature status" in error for error in in_index)


@pytest.mark.spec("CHECK-REQ-2", "SPEC-DOC-3")
def test_requirements_sit_in_features_and_ids_are_unique_across_documents() -> None:
    loose = errors_of(spec().replace("## Reporting\nStatus: approved\n", "## Purpose\n"))
    assert any("must belong to a status-bearing feature" in error for error in loose)
    other = "docs/product-specs/export/other.md"
    files = {PRODUCT: spec(), other: spec().replace("# Reports", "# Other")}
    assert specs.catalog(files).errors == [f"{PRODUCT}: duplicate requirement RPT-EXAMPLE-1"]


@pytest.mark.spec("CHECK-REQ-3")
def test_a_requirement_holds_exactly_one_obligation() -> None:
    two = spec().replace(
        "WHEN an event occurs, the system SHALL report its outcome.", "The system SHALL a. It SHALL b."
    )
    assert errors_of(two) == [f"{PRODUCT}: RPT-EXAMPLE-1: converted requirement needs exactly one SHALL sentence"]


@pytest.mark.spec("SPEC-CONF-4", "CHECK-OUT-1")
def test_the_report_lists_an_unchanged_unproven_backlog_without_failing() -> None:
    files = {
        INDEX: index_doc("Documentation", "project", ("Product specs", "product-specs/README.md", "Tree.")),
        "docs/product-specs/README.md": index_doc(
            "Product specs", "project", ("Export", "export/README.md", "Domain.")
        ),
        "docs/product-specs/export/README.md": index_doc(
            "Export", "export", ("Reports", "reports.md", "The documented behavior.")
        ),
        PRODUCT: spec(status="implemented"),
    }
    report = specs.report(files, files, specs.Layout("docs", "project"))
    assert list(report) == [
        "counts",
        "implemented, unproven",
        "unread markers",
        "legacy documents",
        "design alignment",
        "changed implemented features",
        "changed unnumbered features",
        "errors",
    ]
    assert report["errors"] == [] and report["counts"]["implemented"] == 1
    assert report["implemented, unproven"] == [
        {"document": PRODUCT, "feature": "Reporting", "requirements": ["RPT-EXAMPLE-1"]}
    ]


@pytest.mark.spec("CHECK-OUT-1")
def test_unreadable_input_prints_an_error_and_exits_1(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(repo)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    assert specs.main(["--base", "", "--contract", str(repo / "missing.md")]) == 1
    assert set(json.loads(capsys.readouterr().out)) == {"error"}


@pytest.mark.spec("SPEC-RUN-2")
def test_a_contract_check_reports_the_kind_and_changes_it_does_not_allow() -> None:
    before = {INDEX: index("acme"), "src/app.py": "a = 1\n"}
    files = {**before, "src/app.py": "a = 2\n"}
    body = contract_body("afk-spec", "The spec matches its source", "agentic: review")
    report = specs.report(files, before, specs.Layout("docs", "acme"), body)
    assert report["classification"] == {"kind": "afk-spec"}
    assert report["errors"] == ["afk-spec may change only docs/** and the root README design entry: src/app.py"]


@pytest.mark.spec("CHECK-KIND-1")
def test_afk_deliver_with_requirement_ids_must_finish_them_implemented() -> None:
    approved = {PRODUCT: spec()}
    assert kind_errors("afk-deliver", approved, approved, ("RPT-EXAMPLE-1",)) == [
        "RPT-EXAMPLE-1: delivered feature must finish implemented"
    ]
    delivered = {PRODUCT: spec(status="implemented"), "tests/test_reports.py": python_test("RPT-EXAMPLE-1")}
    assert kind_errors("afk-deliver", delivered, approved, ("RPT-EXAMPLE-1",)) == []


@pytest.mark.spec("SPEC-CONFIG-2")
def test_the_research_root_is_configurable_and_off_refuses_research_contracts() -> None:
    lab = specs.Layout("docs", "acme", "lab")
    assert specs.research_errors({"lab/notes.md": "n\n"}, {}, lab) == [
        "lab/notes.md: lab/ holds only README.md and lab/<date>-<slug>/ folders"
    ]
    assert specs.research_errors({"research/notes.md": "n\n"}, {}, lab) == []
    assert specs.layout_from({"research": None}, "acme").research is None
    body = contract_body("afk-research", "Findings in research/2026-01-01-cache-speed/", "agentic: review")
    assert contract.validate_contract(body, "main").fields["kind"] == "afk-research"
    with pytest.raises(contract.ContractError, match="needs the research rules on"):
        contract.validate_contract(body, "main", research_root=None)


def installed(repo: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    assert (
        approved(
            install.install_main,
            [
                "--target",
                str(repo),
                "--commit",
                "c" * 40,
                "--apply",
                "--status-prefix",
                "splice/delivery",
                "--issue-binding-key",
                "splice-issue",
            ],
        )
        == 0
    )
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    capsys.readouterr()
    return repo


@pytest.mark.spec("SPEC-ADOPT-5", "SPEC-RES-4")
def test_install_seeds_the_indexes_and_the_research_rules_but_no_constitution(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = installed(repo, capsys)
    for path in ("docs/README.md", "docs/product-specs/README.md", "docs/technical-specs/README.md"):
        assert (target / path).is_file(), path
    assert not (target / "docs/constitution.md").exists()
    rules = " ".join((target / "research/README.md").read_text().split())
    for phrase in (
        "Research is dated input, never authority.",
        "Each piece of research is one folder, `research/<date>-<slug>/`",
        "Files under `research/` are never edited.",
        "An entire dated folder may be discarded, but deleting only part of an existing folder is not allowed.",
        "Agents read a research folder only when their contract names it.",
    ):
        assert phrase in rules


@pytest.mark.spec("SPEC-RUN-4")
def test_the_seeded_test_plan_runs_the_spec_check_for_docs_and_unmapped_paths(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = installed(repo, capsys)
    ci = CiConfig(json.loads((target / ".splice/config.json").read_text()))
    assert "specs" in select_suites(["docs/product-specs/reports/export.md"], ci)["suites"]
    assert "specs" in select_suites(["src/unmapped.py"], ci)["suites"]
    assert select_suites(["research/2026-01-01-cache-speed/report.md"], ci)["selected"] == []
    gate = yaml.safe_load((target / ".github/workflows/pr-merge.yml").read_text())["jobs"]["gate"]
    assert "specs" in gate["needs"]


# Dependency upkeep -------------------------------------------------------------------------------------------------


@pytest.mark.spec("DEP-DETECT-1")
@pytest.mark.parametrize("apply", [False, True])
def test_alerts_setup_enables_alerts_and_disables_automatic_fix_pull_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], apply: bool
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "alerts_enabled", lambda _repo: False)

    def gh(*args: str, **_kwargs: object) -> object:
        calls.append(args)
        return {"enabled": True}

    monkeypatch.setattr(github_setup, "gh", gh)
    assert github_setup.alerts(tmp_path, apply=apply) == 0
    expected = [
        ("api", "repos/octo/app/vulnerability-alerts", "--method", "PUT"),
        ("api", "repos/octo/app/automated-security-fixes", "--method", "DELETE"),
    ]
    assert calls == [("api", "repos/octo/app/automated-security-fixes"), *(expected if apply else [])]
    assert json.loads(capsys.readouterr().out)["applied"] is apply


def renovate() -> dict[str, object]:
    return json.loads((TEMPLATE / ".github/renovate.json").read_text())


@pytest.mark.spec("DEP-DASH-1")
def test_the_dashboard_runs_daily_and_on_demand_and_cannot_open_pull_requests() -> None:
    text = (TEMPLATE / ".github/workflows/dependency-dashboard.yml").read_text()
    caller = yaml.safe_load(
        text.replace("{{SPLICE_REPOSITORY}}", "octo/splice")
        .replace("{{SPLICE_VERSION}}", "1.2.3")
        .replace("{{RUNS_ON}}", "x")
    )
    assert set(caller[True]) == {"schedule", "workflow_dispatch"} and len(caller[True]["schedule"]) == 1
    assert caller[True]["schedule"][0]["cron"].split()[2:] == ["*", "*", "*"]
    assert caller["permissions"] == {"contents": "read"}
    job = caller["jobs"]["dashboard"]
    assert job["permissions"] == {"contents": "read", "issues": "write", "pull-requests": "read"}
    assert job["uses"] == "./.github/workflows/splice-dependency-dashboard.yml"
    reusable = yaml.safe_load((ROOT / "kit/.github/workflows/splice-dependency-dashboard.yml").read_text())
    assert reusable["permissions"] == {"contents": "read", "issues": "write", "pull-requests": "read"}
    steps = reusable["jobs"]["dashboard"]["steps"]
    run = next(step for step in steps if step.get("run", "").startswith("npx --yes renovate@"))
    assert run["env"]["RENOVATE_DRY_RUN"] == "lookup"
    assert json.loads(run["env"]["RENOVATE_FORCE"]) == {
        "minimumReleaseAgeBehaviour": "timestamp-required",
        "internalChecksFilter": "strict",
    }
    assert run["env"]["RENOVATE_MINIMUM_RELEASE_AGE"] == "7 days"
    assert any(step.get("run", "").endswith('dependencies --renovate-log "$RENOVATE_LOG_FILE"') for step in steps)
    assert steps[-1]["if"] == "always()" and steps[-1]["run"] == 'rm -f -- "$RENOVATE_LOG_FILE"'
    config = renovate()
    assert config["dependencyDashboard"] is True and config["dependencyDashboardApproval"] is True


@pytest.mark.spec("DEP-DASH-2")
def test_the_dashboard_holds_back_releases_younger_than_seven_days() -> None:
    seeded = renovate()
    own = json.loads((ROOT / ".github/renovate.json").read_text())

    def age(config: dict[str, object], package: str) -> str:
        result = config["minimumReleaseAge"]
        for rule in config["packageRules"]:
            if package in rule["matchPackageNames"]:
                result = rule.get("minimumReleaseAge", result)
        return result

    assert age(own, "agdelarue/splice") == "0 days"
    for package in ("pytest", "actions/checkout", "agdelarue/other"):
        assert age(own, package) == "7 days"
    assert age(seeded, "{{SPLICE_REPOSITORY}}") == "7 days"
    assert age(seeded, "pytest") == "7 days"


@pytest.mark.spec("DEP-DASH-5")
def test_the_dashboard_tracks_the_splice_pin_as_one_grouped_update() -> None:
    config = renovate()
    (manager,) = config["customManagers"]
    assert manager["datasourceTemplate"] == "github-releases"
    assert manager["depNameTemplate"] == "{{SPLICE_REPOSITORY}}"
    (rule,) = config["packageRules"]
    assert rule == {**rule, "matchPackageNames": ["{{SPLICE_REPOSITORY}}"], "groupName": "SPLICE"}


@pytest.mark.spec("DEP-DASH-6")
def test_the_dashboard_lists_releases_newer_than_a_preview_release_pin() -> None:
    config = renovate()
    (manager,) = config["customManagers"]
    (pattern,) = manager["matchStrings"]
    python = re.compile(pattern.replace("(?<", "(?P<"))
    for pin in ("1.3.0-preview.2", "1.2.0"):
        found = python.search(json.dumps({"schemaVersion": 1, "spliceVersion": pin}, indent=2))
        assert found is not None and found["currentValue"] == pin
    assert manager["versioningTemplate"] == "semver"
    (rule,) = config["packageRules"]
    assert rule["allowedVersions"] == "!/-preview\\./"  # releases only: 1.3.0 is listed, never another preview
    allowed = re.compile(rule["allowedVersions"][2:-1])
    assert allowed.search("1.3.0-preview.3") and not allowed.search("1.3.0")


# The learnings digest ----------------------------------------------------------------------------------------------


class Source:
    """One completed issue without learnings and no digest yet."""

    repo = "octo/app"

    def __init__(self) -> None:
        self.created: list[tuple[str, str, list[str]]] = []

    def closed_issues(self) -> list[dict[str, object]]:
        return [{"number": 1, "state": "closed", "state_reason": "completed", "labels": []}]

    def open_digests(self, _label: str) -> list[dict[str, object]]:
        return []

    def comments(self, _number: int) -> list[object]:
        return []

    def repository_comments(self, _since: str | None = None) -> list[object]:
        return []

    def labels(self) -> set[str]:
        return {"learnings-digest", "learnings-collected"}

    def create_issue(self, title: str, body: str, labels: list[str]) -> dict[str, object]:
        self.created.append((title, body, labels))
        return {"number": 2, "html_url": "https://github.com/octo/app/issues/2"}

    def add_label(self, _number: int, _label: str) -> None:
        pass

    def issue_body(self, _number: int) -> str:
        return self.created[-1][1]


@pytest.mark.spec("LEARN-DIGEST-3")
def test_the_digest_is_a_mechanical_notification_with_no_lane() -> None:
    source = Source()
    settings = learnings_digest.Digest("learnings-digest", "learnings-collected", frozenset({"octo"}))
    assert learnings_digest.digest(source, settings)["state"] == "created"
    ((_title, body, labels),) = source.created
    assert "A notification, not a contract: no lane, approval or dispatch." in " ".join(body.split())
    assert labels == ["learnings-digest", "learnings-collected"]
    steps = yaml.safe_load((ROOT / "kit/.github/workflows/splice-learnings.yml").read_text())["jobs"]["digest"]["steps"]
    assert [step.get("uses", "").split("@")[0] for step in steps[:-1]] == ["actions/checkout"]
    assert steps[-1]["run"] == "python3 .github/skills/splice-cli/scripts/splice.py learnings $DRY_RUN"


# Instructions: specs -----------------------------------------------------------------------------------------------


@pytest.mark.spec("SPEC-DOC-9")
def test_the_assistant_offers_a_constitution_with_the_human() -> None:
    says(
        (DISPATCH,),
        "When no constitution exists yet, offer to draft `docs/constitution.md` with the human",
        "`afk-spec` from accepted intent, with an index line in `docs/README.md`; offer `hitl-explore` only for "
        "unresolved questions needing their own conversation, or `hitl-spec` for live shaping.",
    )


@pytest.mark.spec("SPEC-RUN-3")
def test_the_lead_runs_the_spec_check_on_the_exact_body_before_proof() -> None:
    says(
        (LEAD, LEAD_SPECS),
        "Produce what the contract's Kind outputs per [references/specs.md](references/specs.md)",
        "specs --contract FILE` (FILE: the exact issue body) before proof and cite its output",
    )


@pytest.mark.spec("SPEC-RES-5", "LEAD-EDGE-5", "LEAD-EDGE-6")
def test_the_lead_reads_named_research_only_and_checks_unproven_features_and_drift() -> None:
    says(
        (LEAD_SPECS,),
        "Read a research folder only when your contract names it.",
        "Before changing an implemented feature with unproven requirements, verify it against code and tests. If they "
        "disagree, ask the Assistant for existing authority while Working; use the direct-human sequence when "
        "resolving it needs changed intent or expanded boundaries.",
        "Resolve or explicitly record drift in the area you touch; unaddressed drift blocks completion.",
    )


# Instructions: the Factory Assistant -------------------------------------------------------------------------------


@pytest.mark.spec("ASSIST-ROLE-1")
def test_the_assistant_never_steers_a_delivery() -> None:
    says((ASSISTANT,), "never steer delivery or touch its code, branches, PRs, CI or queue")


@pytest.mark.spec("ASSIST-ROLE-2")
def test_agent_guidance_uses_the_host_file_tool_for_file_text() -> None:
    says(
        (BLOCK, ASSISTANT, ISSUES),
        "Write text intended for files with the host's file tool, not shell heredocs or expansions.",
    )


@pytest.mark.spec("ASSIST-ROLE-3")
def test_agent_guidance_runs_splice_commands_as_plain_calls() -> None:
    says(
        (BLOCK, ASSISTANT, DISPATCH, LEAD, WORKFLOW, CLI),
        "Run each `splice.py` command as one plain call with literal arguments; read its JSON result before the next "
        "call. Never chain commands through shell variables, command substitution or pipelines.",
    )


@pytest.mark.spec("ASSIST-ROLE-3")
def test_splice_command_examples_do_not_use_shell_composition() -> None:
    unsafe_shell = re.compile(r"\$\(|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|<<|\s\|\s")
    for path in COMMAND_GUIDANCE:
        text = (ROOT / path).read_text(encoding="utf-8")
        examples = re.findall(r"```[^\n]*\n(.*?)```", text, re.DOTALL)
        examples.extend(re.findall(r"`[^`\n]*splice\.py[^`\n]*`", text))
        for example in examples:
            if "splice.py" in example:
                assert unsafe_shell.search(example) is None, (path, example)


@pytest.mark.spec("ASSIST-DOCTOR-1", "ASSIST-DOCTOR-2")
def test_the_assistant_runs_doctor_silently_and_walks_failures_one_step_at_a_time() -> None:
    says(
        (AGENT,),
        "At the start of every chat, silently run `python3 .github/skills/splice-cli/scripts/splice.py doctor` from "
        "the primary checkout",
        "if all checks pass, say nothing about it",
        "when a check fails, load splice-setup and say what is missing in plain words",
        "For a missing Board grouped by Status, preview `github-setup project` and apply it yourself only on the "
        "human's explicit approval of all proposed changes",
        "every other fix is a contract a Lead delivers",
        "File it as an ordinary repair contract; never file a Finalize SPLICE setup contract after installation",
        "If `version-pin` says this checkout's SPLICE is older than the default branch's pin, ask the human to "
        "pull the default branch and start a new chat, filing nothing",
    )
    says((ASSISTANT,), "on `version-skew`, tell the human to pull the default branch and start a new chat")


@pytest.mark.spec("ASSIST-INTAKE-1")
def test_the_assistant_classifies_each_request_to_pick_the_kind() -> None:
    says(
        (DISPATCH,),
        "At intake, classify each request first: **spec text the human wants to shape themselves** with a Lead, a "
        "**decision**",
        "a **defect** (something broken needing a narrow fix or small behavior correction, whether or not a "
        "requirement already covers it) or a **redesign or new feature**",
        "spec text the human shapes is a `hitl-spec` (no `hitl-explore` first, even while something is undecided), "
        "a dedicated exploration a `hitl-explore`, a defect an `afk-fix`, a redesign or new feature an `afk-spec` "
        "(then `afk-deliver`), or an "
        "`afk-deliver` when it touches no specified behavior; missing evidence first is an `afk-research`",
        "| Something broken needing a narrow fix or small behavior correction, with its reproduction and no undecided "
        "product choice | `afk-fix`, including requirements added and proven in the same pull request when the "
        "correction lacks one |",
    )


@pytest.mark.spec("ASSIST-INTAKE-2", "ASSIST-INTAKE-3")
def test_the_assistant_reconciles_duplicates_and_leaves_unplanned_backlog_alone() -> None:
    says(
        (ISSUES,),
        "Search for the same goal first; reconcile work already fixed or obsolete instead of filing a duplicate. "
        "Rework stays on its issue.",
        "Leave unplanned backlog unchanged until it is selected.",
    )


@pytest.mark.spec("ASSIST-INTAKE-4")
def test_the_assistant_closes_duplicates_and_not_planned_issues_in_one_pass() -> None:
    says(
        (DISPATCH, ISSUES),
        "| Issue found duplicate, or decided not planned | Close it now per [Close without delivery]",
        "Do it in one pass, never waiting for the original",
        "a duplicate takes the original's",
        "Remove its item from the delivery Project",
        "`status` then reports the terminal `Closed, not delivered` state",
    )


@pytest.mark.spec("ASSIST-CONTRACT-1", "ASSIST-CONTRACT-2")
def test_the_assistant_writes_verifies_and_validates_every_contract() -> None:
    says(
        (ISSUES, DISPATCH, CARD),
        "Only the Factory Assistant writes contracts; the human never writes one.",
        "**Verify existing-state claims before approval.** When a contract describes existing behavior, find each "
        "named part in the code",
        "Validate the exact body with `splice.py assistant --issue N validate`",
        "A requested change means fixing the contract, validating again and showing the card again",
    )


@pytest.mark.spec("ASSIST-FILE-1", "ASSIST-FILE-2", "ASSIST-CONTRACT-3", "ASSIST-CONTRACT-4")
@pytest.mark.parametrize("path", [ASSISTANT, CARD])
def test_contract_review_is_filed_generated_plain_chat_without_forms(path: str) -> None:
    says(
        (path,),
        "every Kind",
        "Draft",
        "CLI-generated",
        "plain chat text",
        "not an Assistant-authored proposal",
        "Never present an unfiled contract as a proposal or review card",
        "question or user-input forms for contract review, approval, requested changes or dispatch go",
    )


@pytest.mark.spec("ASSIST-CONTRACT-5")
@pytest.mark.parametrize("path", [ASSISTANT, CARD])
def test_forms_are_only_for_small_multiple_choice_decisions_outside_contract_review(path: str) -> None:
    says(
        (path,),
        "Forms are permitted only for quick, small decisions outside contract review suited to multiple-choice options",
        "prefer plain chat otherwise",
        "form concerning an issue must name and link that issue",
    )


@pytest.mark.spec("ASSIST-CONTRACT-6", "CONTRACT-CHANGE-5")
def test_delivery_contract_guidance_keeps_status_change_in_scope_without_wording_changes() -> None:
    guidance = (
        "When drafting or reviewing an `afk-deliver` contract naming requirement IDs, include each delivered "
        "feature's approved-to-implemented status-line change in scope and keep requirement and scenario wording "
        "changes outside the default scope."
    )
    for path in (DISPATCH, ISSUES, SPEC_AUTHORING):
        says((path,), guidance)


@pytest.mark.spec("CONTRACT-REVIEW-2", "CONTRACT-REVIEW-3", "CONTRACT-REVIEW-4", "ASSIST-CONTRACT-2")
@pytest.mark.spec("BUDGET-PROFILE-2")
def test_contract_replies_preserve_sources_issue_identity_and_separate_dispatch_go() -> None:
    says(
        (CARD,),
        "Record every approval, requested change, hold, rejection and dispatch go on the same issue",
        "lifecycle checkpoint or an issue decision comment stating the decision with its authority and a decision "
        "summary (what the human decided, its effect and the reason given, in your words, never theirs)",
        "the issue never quotes the reply or names the chat, and no copy of the reply is kept in private local state "
        "either",
        "Approval alone never authorizes dispatch",
        "explicit go for that issue in the current conversation",
        "use `amend` on the same issue under the existing amendment safeguards",
        "validate the revised exact body",
        "present its updated generated card",
        "Keep its issue number and link",
        "an earlier reply does not approve a revised contract unless it explicitly approves those specified edits",
        "A hold keeps a newly filed proposal in Draft, without approval or dispatch; record the hold and its decision "
        "summary.",
        "A rejection closes that same issue as not planned with the reason and its decision summary",
        "removes its delivery Project item",
        "Closed, not delivered, never Done",
    )
    says(
        (DISPATCH,),
        "Record every human approval, change request, hold, rejection and dispatch go on the same issue",
        "with its authority and a decision summary",
        "no copy of the reply or its chat link is kept in a public record or in private local state.",
        "Present the generated issue-linked card in plain chat too",
        "Approval never dispatches",
    )
    says(
        (ASSISTANT,),
        "Record each human reply (approval, changes, hold, rejection or go) on the same issue with its authority and "
        "a decision summary (what was decided, its effect and the reason given, in your words, never theirs), keeping "
        "no copy of the reply or its chat link anywhere",
    )


@pytest.mark.spec("ASSIST-DISPATCH-1", "LIFE-DISPATCH-5")
def test_the_assistant_creates_one_visible_lead_chat_and_records_it() -> None:
    says(
        (DISPATCH,),
        "Create one visible native Lead chat (`create_session` in the current session, `worktree: true`) with the "
        "prompt below, on the `model` dispatch printed when the repository configures execution profiles",
        "Use exactly the `lead_chat_name` returned by `dispatch --assistant` as the created chat's name",
        "`dispatch --lead LEAD_LINK` with the chat link the host returned",
        "Deliver <GitHub issue URL> (contract revision <revision>)",
        "start --token=<token>",
        "Originating Assistant: <exact Assistant link from get_current_session>",
    )
    for path in (ROOT / "kit/.github").rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        guidance = text.split("---", 2)[-1] if text.startswith("---") else text
        if "create_session" in guidance:
            assert "`lead_chat_name`" in guidance, path


@pytest.mark.spec("ASSIST-DISPATCH-2")
def test_dispatch_assigns_the_established_next_release_milestone_only_when_needed() -> None:
    says(
        (DISPATCH,),
        "Before any Lead reservation (ordinary dispatch, a retry or an automatic pickup)",
        "If it is missing or mismatched, assign the selected issue to the exact next-release milestone",
        "leave an already-correct milestone unchanged",
        '`gh issue edit ISSUE --milestone "NEXT RELEASE"`',
    )


@pytest.mark.spec("ASSIST-DISPATCH-3")
def test_dispatch_verifies_the_exact_milestone_before_reserving_a_lead() -> None:
    says(
        (DISPATCH,),
        "Before running `dispatch --assistant`, verify the exact milestone on GitHub",
        "`gh issue view ISSUE --json milestone`",
        "This applies to ordinary dispatches, retries and automatic pickup exceptions",
    )


@pytest.mark.spec("ASSIST-DISPATCH-4")
def test_unclear_or_unverifiable_milestones_block_dispatch_without_guessing() -> None:
    says(
        (DISPATCH,),
        "If the established next release is unclear or GitHub cannot confirm the exact assignment, report the blocker "
        "and do not dispatch",
        "Never guess the next release from related issues or change the milestone of an unselected issue",
    )


@pytest.mark.spec("ASSIST-SUPERVISE-1", "ASSIST-SUPERVISE-3")
def test_the_assistant_chases_missing_reports_and_triages_runner_failures() -> None:
    says(
        (DISPATCH,),
        "Read `status` for `pause-unreported` and `completion-unreported`; chase missing reports without steering "
        "or messaging a Lead waiting on the human.",
        "| Open `ci-runner-failure` issue | A repository cause becomes an ordinary contract you write; a runner or "
        "host cause goes to the human. Close it once no longer relevant |",
    )


@pytest.mark.spec("ASSIST-SUPERVISE-2")
def test_the_assistant_relays_completions_and_archives_exactly_the_offered_chat() -> None:
    says(
        (DISPATCH,),
        "| Completion message from a Lead | Relay it to the human.",
        'returns `final_action: {"archive_chat": REF}` | Archive exactly the Lead chat whose route '
        "`private.references[REF]` holds, with the host's native archive action",
        "Never delete it: the human does, from Done. With `archive_by_human`",
        "tell the human which chat to archive by its name, choosing none yourself",
    )


@pytest.mark.spec("ASSIST-AVAIL-1")
def test_the_assistant_agent_allows_no_sub_agents() -> None:
    text = (ROOT / AGENT).read_text()
    meta = yaml.safe_load(text.split("---\n", 2)[1])
    assert meta["agents"] == [] and "agent" not in meta["tools"]
    says((ASSISTANT,), "Stay available: use no sub-agents")
    says((BLOCK,), "frames bigger exploratory work or monitoring as an issue for a Lead")


@pytest.mark.spec("ASSIST-AVAIL-2")
def test_the_assistant_never_waits() -> None:
    says(
        (ASSISTANT, AGENT),
        "never wait, only short bounded checks (no `gh run watch`, sleep, poll loops, long `timeout` commands or "
        "background shells); frame longer monitoring as an `afk-research` contract",
        "Never wait on long tasks: frame monitoring as an `afk-research` contract or check again next turn.",
        "Blocking native forms are only for your own decisions needing the human.",
    )


@pytest.mark.spec("ASSIST-SUPERVISE-4", "ASSIST-SUPERVISE-5", "ASSIST-SUPERVISE-6", "ASSIST-SUPERVISE-7")
def test_the_assistant_answers_clarifications_and_points_to_waiting_leads() -> None:
    says(
        (ASSISTANT, DISPATCH),
        "Working Leads ask you clarifications: answer from the contract and its References, approved specs or the "
        "human's recorded decisions, citing the source, never changing the contract.",
        "say it needs the Lead's direct-human question; never authorize a contract change as a clarification",
        "A Lead needing the human notifies you with only the issue and its chat link before opening its own native "
        "form: point the human to that Lead, never re-ask its question",
        "Draw the human's attention only to that Lead, with its link.",
        "Never re-ask its question in a form of yours, answer it for the human or collect the answer elsewhere",
        "amend only from the answer it recorded, leaving resume to it.",
        "Amend from that recorded answer while the issue stays in Input needed",
        "Never ask the human the Lead's question again; the same Lead resumes on the amended revision",
        "They are your own decisions, never a question relayed from a Lead.",
        "Never use question or user-input forms for contract review, approval, requested changes or dispatch go.",
    )


@pytest.mark.spec("ASSIST-TRIAGE-1", "LEARN-TRIAGE-1")
def test_the_assistant_triages_the_learnings_digest_as_a_notification() -> None:
    says(
        (DISPATCH, ISSUES),
        "Propose to the human duplicate groupings, the fixes worth making with their owning source",
        "and rough size, and an order",
        "Draft contracts only for the fixes the human chooses",
        "until its SPLICE issue is filed or the human rejects it",
        "For each proposed fix, cite the recorded evidence it rests on and state how certain it is (measured, "
        "observed once or suspected).",
        "Never edit it",
        "the learnings digest and the dependency dashboard are notifications, not contracts: no lane, no contract, no "
        "`agent-*` label; never approved or dispatched",
    )


@pytest.mark.spec("ASSIST-TRIAGE-2")
def test_the_assistant_files_no_local_contract_for_splice_core() -> None:
    says(
        (DISPATCH,),
        "| A change to SPLICE core | Never a local contract. Meanwhile, offer a project-layer adaptation if one fits "
        "without contradicting the core. Then [contribute it to SPLICE](#contributing-to-splice) |",
        "never propose or make an in-place edit of SPLICE core's files",
    )


@pytest.mark.spec("ASSIST-UPGRADE-1", "ASSIST-UPGRADE-2")
def test_the_assistant_upgrades_splice_on_the_humans_go_and_migrates_open_contracts() -> None:
    says(
        (DEPENDENCIES, DISPATCH),
        "show the release notes between the pinned and the target release",
        # The notes come from SPLICE's repository: unreadable, they are said to be unavailable and the upgrade goes on.
        "when you can read them; when you cannot (SPLICE's repository unreachable), say the notes are unavailable and "
        "go on without them.",
        "On the human's go, file one whole-release contract (no partial adoption) from the",
        "labelled `splice-upgrade`",
        "tell the human which issues it waits for",
        "After a SPLICE upgrade to the contract form, rewrite every open contract into the new form through a normal "
        "amendment; never change completed contracts.",
    )


@pytest.mark.spec("ASSIST-UPGRADE-3", "ASSIST-UPGRADE-4")
def test_the_assistant_upgrades_to_a_preview_release_and_installs_nothing_else() -> None:
    says(
        (DEPENDENCIES,),
        "When the human asks to upgrade SPLICE to a preview release `v<version>-preview.<n>`, file the same "
        "whole-release contract from the upgrade template naming that preview release (its Lead runs `splice.py "
        "upgrade <version>-preview.<n> --apply`), dispatched like any SPLICE upgrade.",
        "when the human asks to install SPLICE from anything else, such as a branch, a commit or another tag, say "
        "that only releases and preview releases can be installed and file no upgrade contract for it.",
    )
    says((UPGRADE,), "Target release [target] (a release `X.Y.Z` or a preview release `X.Y.Z-preview.N`)")


# Instructions: the Delivery Lead -----------------------------------------------------------------------------------


@pytest.mark.spec("LEAD-ROLE-1", "LEAD-ROLE-2")
def test_the_lead_owns_one_issue_and_answers_no_permission_prompts() -> None:
    says(
        (LEAD, BLOCK),
        "Own one assigned issue; never edit contracts or start Leads.",
        "A Lead never edits contracts, creates issues or starts Leads; on a contract question it asks the Assistant "
        "for a cited clarification while Working, or asks the human through Input needed when the contract must "
        "change.",
        "Never answer permission prompts.",
    )


@pytest.mark.spec("LEAD-PERSIST-1", "LEAD-PERSIST-2", "LEAD-PERSIST-3", "LEAD-PERSIST-4", "LEAD-PERSIST-5")
def test_the_lead_persists_per_cause() -> None:
    says(
        (BLOCK, "kit/.github/skills/splice-delivery-lead/references/working.md"),
        "A pending question is not a failed attempt",
        "count failed attempts per cause; a fixed failure followed by a different one is progress.",
        "After three failed attempts at the same cause, reframe and try a materially different approach",
        "with a short chat note (what failed, the new framing, the new approach)",
        "escalate only when no approach fits the contract's boundaries. Failures alone never justify stopping or "
        "asking the human.",
        "New tools, sessions or sub-agents don't reset the count.",
        "A safety conflict stops the work immediately.",
    )


@pytest.mark.spec("LEAD-GROUND-1", "LEAD-GROUND-2", "LEAD-GROUND-3", "LEAD-GROUND-4", "LEAD-GROUND-5")
def test_the_lead_engineers_from_evidence() -> None:
    says(
        (BLOCK,),
        "Name the revision or environment when it affects a conclusion.",
        "Test a hypothesis before scaling a remedy, and never implement a speculative fix as if its cause were known.",
        "Reproduce representatively: reruns, bigger budgets or new sessions never replace diagnosis.",
        "Justify numbers (budgets, timeouts, thresholds) with measurements or documented policy, stating units, "
        "workload, environment, sample scope and headroom.",
        "Withdraw disproved claims at their source, and correct the instructions and records built on them.",
    )


@pytest.mark.spec("LEAD-VOCAB-1", "LEAD-ISSUE-1")
def test_new_states_need_an_owner_and_credentials_stay_closed() -> None:
    says(
        (BLOCK,),
        "New fields, statuses, reason codes or transitions need an owning spec or fixture",
        "print credentials, widen permissions or bypass missing authentication.",
    )


@pytest.mark.spec("LEAD-ISSUE-2", "LEAD-ISSUE-3")
def test_issue_evidence_is_linked_honestly_and_never_raw() -> None:
    says(
        (ISSUES, BLOCK),
        "Use commit-pinned links for evidence; say so when a revision is unpublished, and never invent a link.",
        "Never put raw transcripts or logs, secrets, credentials, personal data or real customer/account identifiers "
        "in an issue.",
        "timing and progress stay in the Lead's chat.",
    )


@pytest.mark.spec("LEAD-RUNTIME-1", "LEAD-RUNTIME-2", "LEAD-RUNTIME-3")
def test_the_lead_knows_its_runtime_limits() -> None:
    says(
        (LEAD, RUNTIME),
        "Resume only on the recorded answer ([runtime](references/runtime.md))",
        "`general-purpose` sub-agents inherit your model; `explore` and `task` sub-agents don't, so pass them your "
        "model or do the work yourself.",
        "Credentials, real data and host capacity are not isolated between parallel Leads.",
        "A watcher or observer finishing never authorizes resume. Human waits need their recorded answer; a delivery "
        "hold separately needs explicit authorization for that hold and current revision.",
    )


@pytest.mark.spec("LEAD-EDGE-1", "LEAD-EDGE-2", "LEAD-EDGE-3", "LEAD-EDGE-4", "LIFE-PAUSE-7")
def test_the_lead_pauses_only_at_its_contracts_edge_and_reports_in_the_users_terms() -> None:
    says(
        (LIFECYCLE, LEAD),
        "In either mode, use the direct-human sequence only for one of five direct-human cases: a clear need to "
        "change intent "
        "(`intent-change`), a boundary needing expansion (`boundary-expansion`), inability to converge on a solution "
        "after trials (`cannot-converge`), Budget beyond any existing delegation (`budget-beyond-delegation`) or a "
        "`human:` sign-off (`human-signoff`).",
        "Repeated failures with another defensible approach inside the contract are no case: keep diagnosing under "
        "the persistence rules.",
        "states the decision in the user's terms (what they would notice, not the mechanism), the real options, each "
        "with your view and a reason, and your recommendation, with no internal jargon.",
        "If one option is indefensible there is no decision: it is a defect to fix within the contract.",
        "The public pause reason stays a short summary of the decision needed that passes the publication check; the "
        "question and its options stay only in your chat.",
        "Then record it: `report --body FILE --notification REF`, FILE containing that attention-only notification, "
        "REF attesting the message already sent; the record attests it by the recorded Assistant route reference and "
        "nothing of the message is stored.",
        "pause, notify your originating Assistant (only the issue and your chat link, with no question content) "
        "and record it, "
        "then open the blocking native question form in this chat.",
        "If the message could not be sent, say so and stop there: never open the form or claim the Assistant was "
        "notified.",
        "When `report` or `status` offers `final_action.open_form` (Input needed observed; a pause requested in "
        "Merging waits for the queue to release and apply it), rename to `Input needed #N <title>`, then open the "
        "blocking native question form in your own chat",
    )


@pytest.mark.spec("LEAD-EDGE-7", "LEAD-EDGE-8", "LEAD-EDGE-9", "LEAD-EDGE-10")
def test_the_lead_clarifies_while_running_and_asks_the_human_about_the_contract_impact() -> None:
    says(
        (LEAD, LIFECYCLE),
        "Ask your Assistant only for cited clarifications answerable from existing authority by agent-to-agent "
        "message while Working, with no pause or form",
        "Its cited answer never amends the contract; work inside the contract with it.",
        "record the human's answer by a decision summary before any amendment or resume",
        "no copy of their reply is kept on the issue or locally",
        "The decision summary states what the human decided, its effect and the reason given, in your words, never "
        "theirs",
        "The form states the problem with your contract and asks whether a contract update, a workaround inside the "
        "contract or a clarification applies",
        "offering only real options consistent with named-human sign-off and safety.",
        "send a contract-changing one to the Assistant for amendment.",
        "send the recorded answer's link to the Assistant for amendment and stay in Input needed.",
    )


@pytest.mark.spec("LEAD-EDGE-7", "LIFE-PAUSE-9")
@pytest.mark.parametrize("path", [LEAD, LIFECYCLE, BLOCK])
def test_human_only_choices_never_take_the_agent_clarification_route(path: str) -> None:
    says(
        (path,),
        "A question only the human can decide, including a choice between or a change of Decided points, goes "
        "straight to the direct-human sequence, never first to the Assistant as a clarification.",
    )


@pytest.mark.spec("CONTRACT-DEFECT-1")
def test_spec_authoring_does_not_send_a_human_only_spec_choice_to_the_assistant_first() -> None:
    says(
        (SPEC_AUTHORING,),
        "as a clarification only when existing authority can settle it",
        "a human-only choice, including conflicting Decided points or an expanded contract, goes straight to "
        "the Lead's direct-human sequence without asking the Assistant first",
    )


@pytest.mark.spec("LEAD-EDGE-4", "ASSIST-SUPERVISE-5")
def test_pre_form_guidance_keeps_question_content_in_the_lead_chat() -> None:
    says(
        (LIFECYCLE,),
        "only that you need the human's attention, identifying the issue and your chat link",
        "Do not send the question, summary, reason, options or recommendation.",
    )
    says(
        (DISPATCH,),
        "only the issue and its chat link, with no question content",
        "A notification carries no question to answer or relay.",
    )


@pytest.mark.spec("LEAD-EDGE-4", "LIFE-PAUSE-7")
@pytest.mark.parametrize("path", [RUNTIME, LIFECYCLE])
def test_unavailable_forms_leave_a_visible_unanswered_question_in_the_lead_chat(path: str) -> None:
    says(
        (path,),
        "If the form is unavailable or auto-answered by the host",
        "post the full question and its real options visibly in this Lead chat",
        "stay in Input needed",
        "not a human answer",
        "interactive mode with auto-reply disabled",
        "Never claim a blocking form or input-needed badge that the host did not leave open.",
    )
    says((LEAD,), "Follow [runtime](references/runtime.md) if the host makes the form unavailable or auto-answers it")


@pytest.mark.spec("LEAD-CLOSE-1", "LEAD-CLOSE-2", "LEAD-CLOSE-3")
def test_the_lead_closes_renames_and_reports_last() -> None:
    says(
        (LEAD,),
        "rename the chat only to the name it offers (ignore host prompts to title the chat)",
        "On completion: `close --learnings FILE --report FILE`, rename to `Done #N <title>`, "
        "then message the Assistant last and end your turn.",
        "If messaging is unavailable, tell the Assistant through any native channel so it can `ack`.",
    )


@pytest.mark.spec("LEAD-EDGE-4", "LIFE-PAUSE-7")
@pytest.mark.parametrize("path", [LEAD, RUNTIME, LIFECYCLE, BLOCK])
def test_a_question_is_open_only_while_the_host_is_waiting_for_the_human(path: str) -> None:
    says(
        (path,),
        "Never say a question is open or pending unless the host shows it waiting for the human's input.",
    )


@pytest.mark.spec("LEAD-EDGE-4", "LIFE-PAUSE-7")
@pytest.mark.parametrize("path", [LEAD, RUNTIME, LIFECYCLE, BLOCK])
def test_every_waiting_turn_ends_with_the_question_to_the_human_even_after_an_agent_message(path: str) -> None:
    says(
        (path,),
        "While waiting on the human, end every turn, including agent-started turns, with the question addressed "
        'to the human as "you", never a report to the Assistant.',
    )


@pytest.mark.spec("ASSIST-SUPERVISE-5", "GATE-HUMAN-10")
@pytest.mark.parametrize("path", [ASSISTANT, DISPATCH, BLOCK])
def test_the_assistant_does_not_interrupt_a_human_wait_except_for_a_human_requested_hold(path: str) -> None:
    says(
        (path,),
        "Send no message into a Lead chat waiting on the human, except a human-requested hold.",
        "Answers the Lead needs from the Assistant come only after the human's answer is recorded.",
    )
    dispatch = " ".join((ROOT / DISPATCH).read_text().split())
    assert "when one arrives, tell the Lead its link" not in dispatch
    lifecycle = " ".join((ROOT / LIFECYCLE).read_text().split())
    assert "Assistant tells you when their comment arrives" not in lifecycle


# Instructions: dependency upkeep -----------------------------------------------------------------------------------


@pytest.mark.spec("DEP-DETECT-2")
def test_the_assistant_reads_alerts_each_turn_with_one_read_only_call() -> None:
    says(
        (DISPATCH, DEPENDENCIES),
        "| Dependency upkeep, SPLICE upgrades included | Follow [dependencies.md](dependencies.md) |",
        "## Each turn: alerts",
        "One read-only call: `gh api --paginate 'repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100'`",
        "For alerts no open security issue names, file or amend security issues per the unit above",
    )


@pytest.mark.spec("DEP-DASH-3", "DEP-DASH-4")
def test_the_dashboard_is_a_notification_read_fresh_before_upgrade_review() -> None:
    says(
        (ISSUES, DEPENDENCIES),
        "the learnings digest and the dependency dashboard are notifications, not contracts: no lane, no contract, no "
        "`agent-*` label; never approved or dispatched.",
        "Read the Dependency Dashboard issue. If it was last updated more than 2 days ago, report that to the human "
        "before reviewing upgrade contracts",
    )


@pytest.mark.spec("DEP-CONTRACT-1", "DEP-CONTRACT-2", "DEP-CONTRACT-3")
def test_every_dependency_change_is_an_ordinary_contract_in_its_unit() -> None:
    says(
        (DEPENDENCIES,),
        "is an ordinary `afk-deliver` contract in the contract form, delivered by a Lead through the queue",
        "Its required criterion states that no specified behavior changes. Label every dependency issue "
        "`dependencies`, security issues also `security`. Never edit dependencies yourself.",
        "Malware and KEV alerts: one issue per triage. Other fixable critical, high and medium alerts: one issue per "
        "triage. Low alerts join their ecosystem's next upgrade issue. A fix needing a major or a replacement gets its "
        "own issue",
        "Review the automatically filed Draft contract per ecosystem: every pending patch, minor, digest and major "
        "update in it, plus its held items",
    )


@pytest.mark.spec("DEP-CONTRACT-4", "DEP-CONTRACT-5", "DEP-CONTRACT-6")
def test_dependency_proof_and_holds() -> None:
    says(
        (DEPENDENCIES,),
        "Before merge: the advisory no longer applies to the PR head's locks (an audit or scanner the repository "
        "runs), or a recorded waiver",
        "The ecosystem's tests pass on the updated lock; each major's upgrade-guide items are addressed in the PR; "
        "holds are recorded in the PR",
        "A major whose breaking changes need separate product or data work is held with the human's agreement: the PR "
        "records the item, its reason and, where published, the current version's support end date.",
        "Check the held items recorded in earlier upgrade PRs, nearest support end first",
    )


@pytest.mark.spec("DEP-SEC-1", "DEP-SEC-2", "DEP-SEC-3")
def test_security_handling_times_approval_and_malware() -> None:
    says(
        (DEPENDENCIES,),
        "| Malware | Human notified at triage; package removed within 1 day |",
        "| Listed in CISA KEV | 7 days |",
        "| Critical (CVSS ≥ 9.0) | 14 days |",
        "| High (CVSS 7.0–8.9) or unscored | 30 days |",
        "| Medium | 90 days |",
        "| Low | 180 days,",
        "You alone for malware and KEV contracts (`--authority assistant`, citing the alert); the human for every "
        "other contract, replacement and waiver (`--authority human`)",
        "Notify the human at once. They identify every machine and image that installed the package and rotate "
        "credentials it could read; record their containment on the issue",
    )


@pytest.mark.spec("DEP-SPLICE-1", "DEP-SPLICE-2")
def test_a_splice_upgrade_is_one_whole_release_contract() -> None:
    says(
        (DEPENDENCIES, UPGRADE),
        "`splice.py upgrade [target] --apply` in the Lead's worktree writes SPLICE's files, its reusable workflows "
        "included, the pin and its commit, and rewrites remote SPLICE workflow calls to local ones",
        "adapting the project layer to the breaking changes the release notes list",
        "adapting project tests that read the installed SPLICE files while preserving the requirements they prove",
        "Before merge, `splice.py doctor` runs the default branch's engine",
        "`release-tags` while immutable releases are off by decision",
        "`version-pin` for the worktree's target release against the default branch's pin",
        "`upgrade-release`, whose target-release checks `lead proof` and `lead queue` themselves run and enforce",
        "whether the upgrade's SPLICE files, pin and workflow calls are correct is decided by the target release's "
        "own checks, never by criteria on the default branch engine's checks of them",
        "diagnostics caused by the upgrade's authorized configuration migrations that the old engine cannot "
        "recognize; each such diagnostic is explained with its migration and target-release evidence",
        "Every other check passes",
        "target-release setup and doctor run only after merge and are not pre-merge criteria",
        "The project's tests pass on the upgraded worktree",
        "every local command of its test plan",
        "No specified behavior changes",
    )
    template = (ROOT / UPGRADE).read_text().split("```markdown\n", 1)[1].split("```", 1)[0]
    scope = " ".join(template.split("**In scope**", 1)[1].split("**Out of scope**", 1)[0].split())
    assert "Adapting project tests that read the installed SPLICE files" in scope
    assert "preserving the requirements they prove" in scope
    assert "target-release setup and doctor run only after merge and are not pre-merge criteria" in scope
    doctor = next(gate for gate in contract.validate_contract(template).gates if gate.criterion == "AC2")
    assert "default branch's engine" in doctor.pass_rule
    assert "authorized configuration migrations that the old engine cannot recognize" in doctor.pass_rule
    assert "each such diagnostic is explained with its migration and target-release evidence" in doctor.pass_rule
    assert "Every other check passes" in doctor.pass_rule
    assert "`upgrade-release`, whose target-release checks `lead proof` and `lead queue`" in doctor.pass_rule


def test_upgrade_template_opens_with_title_introduction_and_intact_lane_guidance() -> None:
    opening = (ROOT / UPGRADE).read_text().split("```markdown\n", 1)[0]
    paragraphs = opening.strip().split("\n\n")
    assert paragraphs[0] == "# SPLICE upgrade: the contract template"
    assert paragraphs[1].startswith("An upgrade moves the repository to another SPLICE release")
    assert paragraphs[2].startswith("For the Draft-to-Done lane migration, preview")
    assert paragraphs[2].endswith("They are never aliases or a reason for a direct default-branch edit.")
    assert opening.count(": the contract template") == 1


@pytest.mark.spec("INSTALL-UPGRADE-1", "DEP-SPLICE-1", "DEP-SPLICE-2")
def test_filling_only_the_upgrade_templates_brackets_yields_a_valid_contract() -> None:
    text = (ROOT / UPGRADE).read_text().split("```markdown\n", 1)[1].split("```", 1)[0]
    replacements = {
        "target": "1.5.0",
        "pinned": "1.4.0",
        "Why now: the release notes' relevant changes.": "Adopt the published upgrade fixes.",
        "link": "https://example.test/approval",
        "credits": "400",
    }
    filled = re.sub(r"\[([^\]]+)\]", lambda match: replacements[match[1]], text)
    parsed = contract.validate_contract(filled)
    assert parsed.fields["kind"] == "afk-deliver"
    assert len(parsed.gates) == 4


LIFECYCLE_KINDS = "kit/.github/skills/splice-delivery-workflow/references/lifecycle.md"
FORM = "kit/.github/ISSUE_TEMPLATE/splice-contract.yml"


@pytest.mark.spec("CONTRACT-OVERVIEW-1")
def test_spec_contracts_state_their_overview_part_in_boundaries() -> None:
    says(
        (ISSUES,),
        "Every spec contract states its design part in its existing Boundaries",
        "or `none` when the human chooses no new design material; it never adds a contract section or Kind",
    )
    says((DISPATCH,), "State the contract's design part in its existing Boundaries, `none` when the human chooses")
    says((FORM,), "A spec contract states its design part here")


@pytest.mark.spec("CONTRACT-OVERVIEW-2")
def test_an_overview_part_of_none_never_waives_alignment() -> None:
    says(
        (ISSUES, SPEC_AUTHORING),
        "`none` excludes new design material but never waives updating or confirming pages already covering a "
        "changed product or technical spec",
    )
    says((FORM,), "none never waives aligning pages covering a changed spec")


@pytest.mark.spec("LEAD-OVERVIEW-1")
def test_the_lead_reviews_every_covering_page_in_proof() -> None:
    says(
        (LEAD_SPECS,),
        "for any change touching product or technical specs, validate every covering design page the spec check "
        "lists under `design alignment` (the root README entry page included)",
        "update it in the same PR, or state in proof that it still holds, citing the page",
        "a feature no design page describes needs no new page",
    )


@pytest.mark.spec("ASSIST-OVERVIEW-1", "ASSIST-OVERVIEW-2")
def test_the_assistant_discusses_the_overview_and_the_human_chooses_new_material() -> None:
    says(
        (DISPATCH,),
        "When framing a `hitl-explore`, drafting an `afk-spec` or framing a `hitl-spec`, discuss with the human what, "
        "if anything, belongs in the design",
        "generally only big changes do",
        "Add a new feature to the design only when the human chooses to include it",
    )


@pytest.mark.spec("CONTRACT-KIND-4")
def test_a_spec_shaping_contract_states_its_area_and_goal_not_the_spec_content() -> None:
    says(
        (DISPATCH,),
        "A `hitl-spec` contract states the area (the spec documents or features in play) in its Boundaries and the "
        "aim in its Goal, never the spec content or the requirements' wording: the human shapes those in the Lead's "
        "chat.",
    )
    says(
        (ISSUES,),
        "its contract states the area (the spec documents or features in play) and the goal, never the spec content, "
        "which is shaped in the Lead's chat",
    )
    says((FORM,), "the contract states the area and goal, not the spec content")


@pytest.mark.spec("CONTRACT-ROUTE-4")
def test_the_human_shaping_spec_text_gets_a_hitl_spec_with_no_decide_first() -> None:
    says(
        (DISPATCH,),
        "| Spec text the human wants to shape themselves, live with a Lead | `hitl-spec` (Tier `critical`), with no "
        "`hitl-explore` first, then `afk-deliver` or `afk-fix` for the approved requirements it leaves |",
        "Only unresolved exploration needing its own session becomes a `hitl-explore`, unless the human shapes the "
        "spec text themselves in a `hitl-spec`.",
        "after a `hitl-spec`, `afk-deliver` or `afk-fix` contracts for the approved requirements it leaves",
    )
    says(
        (ISSUES,),
        "When the human wants to shape the spec text themselves, file a `hitl-spec`, with no `hitl-explore` first, "
        "whatever is still undecided",
        "Its code follows in `afk-deliver` or `afk-fix` contracts for the approved requirements it leaves.",
    )
    says((BLOCK,), "`hitl-spec` → `afk-deliver` when the human shapes the spec text themselves with a Lead")


@pytest.mark.spec("LEAD-SHAPE-1")
def test_the_spec_shaping_lead_edits_specs_as_the_human_directs() -> None:
    says(
        (LEAD_SPECS,),
        "`hitl-spec` work: edit the spec files in your worktree as the human directs in your chat, one topic at a "
        "time, showing each result; their direction is the source, with no decision record or prior `hitl-explore`.",
    )


@pytest.mark.spec("LEAD-SHAPE-2")
def test_the_spec_shaping_lead_pauses_before_editing_outside_its_area() -> None:
    says(
        (LEAD_SPECS,),
        "if the human's direction reaches specs outside the area it states, leave them unchanged and use the "
        "direct-human Input needed sequence so the Assistant amends the contract first.",
    )


@pytest.mark.spec("LEAD-SHAPE-3", "LEAD-SHAPE-4")
def test_shaped_features_are_approved_and_changed_built_features_follow_their_review_verdict() -> None:
    says(
        (LEAD_SPECS,),
        "Author each new feature, and each changed feature that was not `implemented`, `approved`, the human's "
        "acceptance being its approval.",
        "A changed feature that was `implemented` stays `implemented` on a `mirrors` review verdict and returns to "
        "`approved` on a `differs` verdict: its code follows in an `afk-deliver` or `afk-fix` contract.",
    )


@pytest.mark.spec("CONTRACT-CHANGE-10")
def test_spec_contracts_keep_mirrored_features_implemented_and_set_differing_ones_approved() -> None:
    says(
        (LEAD_SPECS,),
        "authored or changed features `approved`, except that a changed `implemented` feature stays "
        "`implemented` on a `mirrors` review verdict",
        "`mirrors` (the text still mirrors the code: the feature may stay `implemented`) or `differs` (it describes "
        "different behavior: it must not be `implemented`)",
    )
    says(
        (SPEC_AUTHORING,),
        "`differs`: it describes different behavior, and the feature must not be `implemented` (`approved`, its code "
        "following in a delivery)",
    )


@pytest.mark.spec("LEAD-SHAPE-5")
def test_the_spec_shaping_lead_proves_then_asks_for_acceptance_then_queues() -> None:
    says(
        (LEAD_SPECS,),
        "When the human ends the shaping, commit the spec changes, prove every other criterion on that head (the spec "
        "check with `--contract` included), then ask the account the `human:` criterion names to accept the final "
        "spec diff on that proven head, citing the commit. Queue only once proof cites that account's own "
        "acceptance of that head; a spec change after it needs a new acceptance.",
    )


@pytest.mark.spec("SPEC-RUN-3")
def test_every_spec_touching_lead_including_spec_shaping_loads_the_spec_rules() -> None:
    says(
        (LEAD_SPECS,),
        "Load the `splice-spec-authoring` skill whenever your Kind is `hitl-spec`, `afk-spec`, `afk-deliver` or "
        "`afk-fix`",
        "The other criteria and the spec check with `--contract` on a committed head",
    )


@pytest.mark.spec("CONTRACT-OVERVIEW-1")
def test_a_spec_shaping_contract_states_its_overview_part() -> None:
    says(
        (DISPATCH,),
        "When framing a `hitl-explore`, drafting an `afk-spec` or framing a `hitl-spec`, discuss with the human what, "
        "if anything, belongs in the design",
        "State the contract's design part in its existing Boundaries, `none` when the human chooses no new design "
        "material",
    )


@pytest.mark.spec("SPEC-OVERVIEW-3", "SPEC-OVERVIEW-5")
def test_overview_authors_describe_today_and_correct_the_overview_in_the_same_pr() -> None:
    says(
        (SPEC_AUTHORING,),
        "Describe how the software works today; label anything not yet built as planned, never as available.",
        "keep each affected spec level consistent in the same pull request, correcting the design where it "
        "disagrees with a product or technical spec",
    )


@pytest.mark.spec("CONTRACT-CHANGE-3")
def test_every_kind_table_allows_afk_spec_the_root_readme_entry() -> None:
    says((ISSUES, LIFECYCLE_KINDS), "except the root README its design index declares as the design's entry page")
    says((LEAD_SPECS,), "and the root README its design index declares as the design's entry page")
    says((SPEC_AUTHORING,), "`afk-spec`: changes only the specs root and the root README design entry")

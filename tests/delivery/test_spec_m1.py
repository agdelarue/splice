"""Requirement proofs for installation, doctor, contracts, human gates, configuration and pinned execution that the
existing suites leave implicit, and the rules the shipped skills give the Factory Assistant and the Delivery Lead."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_install import COMMIT, doctor_checks, release_source, run

from conftest import ROOT, VERSION, approved, command, run_git
from delivery import clean as splice_clean
from delivery import common as splice_common
from delivery import github_setup, install, lifecycle, release, specs
from delivery.ci import CiConfig
from delivery.common import DEFAULTS, BlockedError
from delivery.github import Settings
from delivery_fakes import REPOSITORY
from delivery_world import (
    ASSISTANT_LINK,
    CRITERIA,
    LEGACY_RESULTS,
    SUBJECT,
    World,
    contract_body,
    legacy_body,
)
from test_specs import OLD_SPEC, PRODUCT, TECHNICAL, spec, structured

pytest_plugins = ["delivery_fixtures"]

SKILLS = ROOT / "kit/.github/skills"


def pin(repo: Path, version: str) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True, exist_ok=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": version}))


# Pinned execution.


# Configuration file.


@pytest.mark.spec("CONFIG-FILE-1")
def test_an_unknown_schema_version_stops_every_command_naming_the_file(repo: Path) -> None:
    pin(repo, VERSION)
    (repo / ".splice/config.json").write_text(json.dumps({"schemaVersion": 2, "spliceVersion": VERSION}))
    before = run_git(repo, "status", "--porcelain")
    ran = subprocess.run(
        [sys.executable, *command("lead"), "--issue", "7", "status"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env={"PATH": "/usr/bin:/bin", "HOME": str(repo), "GH_TOKEN": "unused"},
    )
    refusal = json.loads(ran.stdout)["refusal"]
    assert ran.returncode == 3 and refusal["code"] == "state-unavailable"
    assert ".splice/config.json" in refusal["reason"] and "schemaVersion 1" in refusal["reason"]
    assert run_git(repo, "status", "--porcelain") == before
    with pytest.raises(BlockedError, match="schemaVersion 1"):
        splice_common.load_config(repo)


@pytest.mark.spec("CONFIG-FILE-2")
def test_the_file_is_merged_over_the_defaults_objects_recursively_lists_whole() -> None:
    config = splice_common.merged_config({"labels": {"queued": "in-ci"}, "ci": {"alwaysJobs": ["scope", "lint"]}})
    settings = Settings.from_config(config, REPOSITORY)
    assert settings.queue_label == "in-ci" and settings.ready_label == DEFAULTS["labels"]["ready"]
    assert config["labels"]["fullFailure"] == DEFAULTS["labels"]["fullFailure"]
    assert CiConfig(config).always_jobs == ("scope", "lint")
    assert config["ci"]["gateJob"] == DEFAULTS["ci"]["gateJob"]
    assert DEFAULTS["ci"]["alwaysJobs"] == ["scope"]


def ci_config(**ci: Any) -> CiConfig:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update(ci)
    return CiConfig(data)


@pytest.mark.spec("CONFIG-CI-2")
@pytest.mark.parametrize(
    ("setting", "value"),
    [
        ("fullRunIntervalHours", 0),
        ("revertAfterMinutes", True),
        ("revertAfterMinutes", 1.5),
        ("scopeCommand", " "),
        ("scopeCommand", ["tools/scope"]),
    ],
)
def test_scalar_ci_settings_are_refused_naming_the_setting(setting: str, value: object) -> None:
    with pytest.raises(BlockedError, match=f"ci.{setting}"):
        ci_config(**{setting: value})


@pytest.mark.spec("CONFIG-CI-3", "INSTALL-DOCTOR-5")
@pytest.mark.parametrize("runner", [[], "", ["self-hosted", ""], 7])
def test_an_invalid_runner_setting_is_refused_by_install_and_failed_by_doctor(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, runner: object
) -> None:
    run(repo, capsys, "--apply")
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["ci"]["runsOn"] = runner
    config_path.write_text(json.dumps(config))
    check = doctor_checks(repo, capsys, monkeypatch)["workflow-runners"]
    assert check["ok"] is False and "ci.runsOn" in str(check["detail"])
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply"]) == 2
    assert "ci.runsOn" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.spec("CONFIG-SUITE-4")
@pytest.mark.parametrize(
    ("suite", "key"),
    [
        ({"jobs": ["e2e"], "stages": ["pr"], "skippable": ["lint"]}, "skippable"),
        ({"jobs": ["e2e"], "stages": ["pr"], "exemptWhenTargeted": ["lint"]}, "exemptWhenTargeted"),
        ({"jobs": ["e2e"], "stages": ["pr"], "junit": {"lint": ["results"]}}, "junit"),
        ({"jobs": ["e2e"], "stages": ["pr"], "junit": {"e2e": []}}, "junit"),
    ],
)
def test_job_references_outside_the_suite_are_refused(suite: dict[str, Any], key: str) -> None:
    with pytest.raises(BlockedError, match=re.escape(f"ci.suites.e2e.{key}")):
        ci_config(suites={"e2e": suite}, areas={}, areaRules=[])


@pytest.mark.spec("CONFIG-SUITE-6")
@pytest.mark.parametrize(
    ("ci", "says"),
    [
        ({"suites": {"unit": {"jobs": ["unit"], "stages": ["pr"]}}, "fullOnlySuites": ["unit"]}, "not fullOnlySuites"),
        ({"suites": {"unit": {"jobs": ["unit"], "stages": ["pr"]}}, "localCommands": {"unit": "make"}}, "fullOnly"),
        ({"suites": {"unit": ["unit"]}, "localCommands": {"load": "make load"}}, "unknown suite"),
        ({"suites": {"unit": ["unit"]}, "localCommands": {"unit": " "}}, "ci.localCommands"),
    ],
)
def test_job_list_settings_name_only_job_list_suites(ci: dict[str, Any], says: str) -> None:
    with pytest.raises(BlockedError, match=says):
        ci_config(**ci, areas={}, areaRules=[])
    assert "local" in ci_config(suites={"unit": ["unit"]}, localCommands={"unit": "make"}).plan["unit"].stages


@pytest.mark.spec("CONFIG-CLEAN-1", "INSTALL-DOCTOR-9")
@pytest.mark.parametrize("value", [" ", "", 7])
def test_a_blank_cleanup_command_stops_the_sweep_and_fails_doctor(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, value: object
) -> None:
    config = copy.deepcopy(DEFAULTS)
    config["cleanup"] = {"command": value}
    with pytest.raises(splice_clean.SweepError, match="cleanup.command must be a shell command or null"):
        splice_clean.Sweep(repo, object(), config=config, processes=lambda _path: [], repository="octo/app")
    run(repo, capsys, "--apply")
    config_path = repo / ".splice/config.json"
    data = json.loads(config_path.read_text())
    data["cleanup"] = {"command": value}
    config_path.write_text(json.dumps(data))
    check = doctor_checks(repo, capsys, monkeypatch)["cleanup"]
    assert check == {"check": "cleanup", "ok": False, "detail": "cleanup.command must be a shell command or null"}


# Install and doctor.


def gh_online(
    monkeypatch: pytest.MonkeyPatch, labels: list[str], *, required: tuple[bool, str] = (True, "requires the gate")
) -> None:
    """gh authenticated, listing `labels`; the required-check and usage-field reads answered directly."""
    real = subprocess.run

    def fake(argv: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        if argv[:3] == ["gh", "auth", "status"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:3] == ["gh", "label", "list"]:
            return subprocess.CompletedProcess(argv, 0, json.dumps([{"name": name} for name in labels]), "")
        if argv[0] == "gh":
            return subprocess.CompletedProcess(argv, 1, "", "")
        return real(argv, *args, **kwargs)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(install.subprocess, "run", fake)
    monkeypatch.setattr(install.splice_common, "repository", lambda _root: REPOSITORY)
    monkeypatch.setattr(install, "required_check_status", lambda _root, _config: required)
    monkeypatch.setattr(github_setup, "usage_field_status", lambda _config: (True, "every usage field is present"))
    monkeypatch.setattr(
        github_setup,
        "project_status",
        lambda config: (
            (True, "Delivery (#4) https://example.test/4")
            if config.get("project")
            else (False, "not configured; preview github-setup project")
        ),
    )
    monkeypatch.setattr("delivery.github.GhClient.open_issue_bodies", lambda _self: [])


def online_doctor(repo: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, dict[str, Any]]]:
    code = install.doctor(repo)
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    return code, {record["check"]: record for record in records if "check" in record}


@pytest.mark.spec("INSTALL-DOCTOR-1", "INSTALL-DOCTOR-14", "INSTALL-INTAKE-1", "CLI-TOOL-2")
def test_doctor_reports_one_line_per_check_and_exits_1_on_a_missing_label(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(release.SOURCE, str(source))
    run(repo, capsys, "--apply", commit=sha)
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["delivery"]["trustedAuthors"] = ["alice"]
    config["project"] = {"id": "P_1", "statusField": {"id": "F", "options": {}}}
    config["ci"]["suites"]["checks"] = {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "make test"}
    config_path.write_text(json.dumps(config))
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-qm", "splice")
    all_labels = [config["labels"].get(key, name) for key, name in install.DEFAULT_LABELS.items()]
    gh_online(monkeypatch, all_labels)
    code, checks = online_doctor(repo, capsys)
    assert code == 0 and all(check["ok"] for check in checks.values()), {
        name: check for name, check in checks.items() if not check["ok"]
    }
    with monkeypatch.context() as intake_patch:
        intake_patch.setattr(
            install, "contract_intake_status", lambda _root, _config: (False, "#7: run assistant intake --issue 7")
        )
        code, checks = online_doctor(repo, capsys)
        assert code == 1
        assert checks["contract-intake"] == {
            "check": "contract-intake",
            "ok": False,
            "detail": "#7: run assistant intake --issue 7",
        }
        assert [name for name, check in checks.items() if not check["ok"]] == ["contract-intake"]
    gh_online(monkeypatch, [name for name in all_labels if name != "queued-for-ci"])
    code, checks = online_doctor(repo, capsys)
    assert code == 1 and checks["labels"] == {"check": "labels", "ok": False, "detail": "missing: queued-for-ci"}
    assert [name for name, check in checks.items() if not check["ok"]] == ["labels"]
    assert all(set(check) == {"check", "ok", "detail"} for check in checks.values())
    assert run_git(repo, "status", "--porcelain") == ""
    del config["project"]
    config_path.write_text(json.dumps(config))
    _, checks = online_doctor(repo, capsys)
    assert checks["project"]["ok"] is False and "not configured" in checks["project"]["detail"]


@pytest.mark.spec("INSTALL-DOCTOR-15")
def test_doctor_without_gh_auth_skips_the_checks_that_read_github(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert checks["gh-auth"] == {"check": "gh-auth", "ok": False, "detail": "run gh auth login"}
    assert not {"labels", "required-check", "usage-fields"} & set(checks)


@pytest.mark.spec("INSTALL-DOCTOR-10")
def test_doctor_fails_trusted_authors_until_a_login_is_listed(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config_path = repo / ".splice/config.json"
    config = json.loads(config_path.read_text())
    config["delivery"]["trustedAuthors"] = []
    config_path.write_text(json.dumps(config))
    check = doctor_checks(repo, capsys, monkeypatch)["trusted-authors"]
    assert check["ok"] is False and "gh logins" in str(check["detail"])
    config["delivery"]["trustedAuthors"] = ["alice"]
    config_path.write_text(json.dumps(config))
    assert doctor_checks(repo, capsys, monkeypatch)["trusted-authors"]["ok"] is True


@pytest.mark.spec("INSTALL-DOCTOR-13")
def test_doctor_checks_the_seeded_upkeep_and_spec_check(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert all(checks[name]["ok"] for name in ("dependency-upkeep", "specs"))
    (repo / ".github/renovate.json").unlink()
    workflow = repo / ".github/workflows/pr-merge.yml"
    workflow.write_text(workflow.read_text().replace("splice-specs.yml", "splice-specs-removed.yml"))
    checks = doctor_checks(repo, capsys, monkeypatch)
    assert (
        checks["dependency-upkeep"]["ok"] is False and ".github/renovate.json" in checks["dependency-upkeep"]["detail"]
    )
    assert checks["specs"]["ok"] is False and "the Spec check job" in checks["specs"]["detail"]


@pytest.mark.spec("INSTALL-TEAM-1")
def test_teammates_need_only_the_repository_and_the_installer_is_trusted(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install, "trusted_author", lambda: json.dumps("alice"))
    run(repo, capsys, "--apply")
    assert not (repo / ".github/copilot").exists()  # no plugin to recommend: SPLICE comes with the checkout
    assert (repo / ".github/agents/splice-factory-assistant.agent.md").is_file()
    assert json.loads((repo / ".splice/config.json").read_text())["delivery"]["trustedAuthors"] == ["alice"]


@pytest.mark.spec("INSTALL-TOOL-2")
def test_install_adds_no_wrapper_for_splice(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    makefile = "test:\n\tpytest\n\nlint:\n\truff check .\n"
    (repo / "Makefile").write_text(makefile)
    run(repo, capsys, "--apply")
    assert (repo / "Makefile").read_text() == makefile
    written = [
        path
        for path in repo.rglob("*")
        if path.is_file()
        and ".git" not in path.relative_to(repo).parts
        and not splice_common.owned(path.relative_to(repo).as_posix())
    ]
    assert not [path for path in written if path.suffix in {".sh", ".py"} or path.name in {"splice", "justfile"}]
    assert not [path for path in written if path.stat().st_mode & 0o111]
    # The project's own workflows run no SPLICE code; only SPLICE's installed reusable workflows do.
    steps = [
        line
        for path in (repo / ".github/workflows").glob("*.yml")
        if not splice_common.owned(path.relative_to(repo).as_posix())
        for line in path.read_text().splitlines()
    ]
    assert not [line for line in steps if "run:" in line and "splice" in line]


# GitHub setup.


def setup_target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, list[tuple[tuple[str, ...], Any]]]:
    kit = tmp_path / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": VERSION}))
    sent: list[tuple[tuple[str, ...], Any]] = []

    def gh(*args: str, data: Any = None, cwd: Path | None = None) -> Any:
        sent.append((args, data))
        return [] if args[:2] == ("api", "repos/octo/app/rulesets") and len(args) == 2 else {"node_id": "R_1"}

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", gh)
    monkeypatch.setattr(github_setup, "gate_workflow_present", lambda *_args: None)
    return tmp_path, sent


@pytest.mark.spec("INSTALL-SETUP-3")
def test_the_ruleset_requires_the_gate_only_once_the_default_branch_runs_it(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    run(repo, capsys, "--apply")
    config = json.loads((repo / ".splice/config.json").read_text())
    sent: list[tuple[str, ...]] = []
    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kwargs: sent.append(args) or [])
    with pytest.raises(github_setup.SetupError, match="origin/main has no .github/workflows/pr-merge.yml calling"):
        github_setup.ruleset(repo, apply=True)
    assert sent == []
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "Wire SPLICE")
    run_git(repo, "push", "-q", "origin", "main")
    github_setup.gate_workflow_present(repo, config, "main")  # the wiring merged: requiring the gate is allowed


def lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.mark.spec("INSTALL-START-1", "INSTALL-START-2")
def test_alerts_and_a_project_with_other_lanes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    target, sent = setup_target(tmp_path, monkeypatch)
    monkeypatch.setattr(github_setup, "alerts_enabled", lambda _repo: False)
    monkeypatch.setattr(
        github_setup,
        "gh",
        lambda *args, **kwargs: (
            {"enabled": True}
            if args == ("api", "repos/octo/app/automated-security-fixes")
            else sent.append((args, kwargs.get("data"))) or {"node_id": "R_1"}
        ),
    )
    assert github_setup.alerts(target, apply=False) == 0 and sent == []
    preview = lines(capsys)[0]
    assert preview["dependabotAlerts"]["action"] == "enable" and preview["applied"] is False
    assert github_setup.alerts(target, apply=True) == 0
    assert [args for args, _ in sent] == [
        ("api", "repos/octo/app/vulnerability-alerts", "--method", "PUT"),
        ("api", "repos/octo/app/automated-security-fixes", "--method", "DELETE"),
    ]
    capsys.readouterr()
    queries: list[str] = []

    def graphql(query: str, **_variables: object) -> dict[str, Any]:
        queries.append(query)
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
        if "items(first:100" in query:
            return {"node": {"items": {"nodes": [], "pageInfo": {"hasNextPage": False}}}}
        if "views(first:100" in query:
            return {"node": {"views": {"nodes": [], "pageInfo": {"hasNextPage": False}}}}
        options = [{"id": "o1", "name": "Todo"}, {"id": "o2", "name": "Done"}]
        return {
            "user": {
                "projectV2": {
                    "id": "P_4",
                    "number": 4,
                    "title": "Delivery",
                    "url": "u",
                    "field": {"id": "F", "options": options},
                }
            }
        }

    monkeypatch.setattr(github_setup, "graphql", graphql)
    with pytest.raises(github_setup.SetupError, match="omit the Project number"):
        github_setup.project(target, apply=True, number=4, title="t")
    assert lines(capsys) == []
    assert not any(query.lstrip().startswith("mutation") for query in queries)
    assert "project" not in json.loads((target / ".splice/config.json").read_text())


def required(rulesets: list[dict[str, Any]], classic: list[str]) -> Any:
    return lambda *_args, **_kwargs: {"rulesets": rulesets, "classic": classic}


@pytest.mark.spec("INSTALL-ADOPT-7")
@pytest.mark.parametrize("apply", [False, True])
def test_organization_rulesets_and_classic_protection_are_reported_never_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], apply: bool
) -> None:
    from delivery import wiring

    target, sent = setup_target(tmp_path, monkeypatch)
    organization = {"id": 3, "source": "Organization", "contexts": ["security-scan"]}
    monkeypatch.setattr(wiring, "required_checks", required([organization], ["build"]))
    assert github_setup.ruleset(target, apply=apply) == 0
    reported = [line for line in lines(capsys) if line["action"] == "report"]
    assert reported[0]["ruleset"] == 3 and "organization admin" in reported[0]["note"]
    assert reported[1]["requires"] == ["build"] and "classic branch protection" in reported[1]["note"]
    assert not any("rulesets/3" in " ".join(args) for args, _ in sent)
    assert not any("protection" in " ".join(args) for args, _ in sent)


@pytest.mark.spec("INSTALL-ADOPT-8")
def test_without_a_repository_ruleset_splice_creates_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from delivery import wiring

    target, sent = setup_target(tmp_path, monkeypatch)
    monkeypatch.setattr(wiring, "required_checks", required([], []))
    assert github_setup.ruleset(target, apply=False) == 0
    assert lines(capsys)[-1]["action"] == "create" and not [data for _, data in sent if data]
    assert github_setup.ruleset(target, apply=True) == 0
    args, body = sent[-1]
    assert args[1:4] == ("repos/octo/app/rulesets", "--method", "POST")
    assert body["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"] and body["enforcement"] == "active"
    rules = {rule["type"]: rule.get("parameters") for rule in body["rules"]}
    assert set(rules) == {"deletion", "non_fast_forward", "pull_request", "required_status_checks"}
    assert rules["pull_request"]["allowed_merge_methods"] == ["squash"]
    checks = rules["required_status_checks"]
    assert checks["strict_required_status_checks_policy"] is True
    assert [check["context"] for check in checks["required_status_checks"]] == [DEFAULTS["ci"]["gateJob"]]


# Contracts.

HEADER = "| AC | Criterion | Judged by | Evidence |\n|---|---|---|---|\n"


@pytest.mark.spec("CONTRACT-FORM-1")
def test_contract_sections_must_be_the_six_in_order(world: World) -> None:
    issue = world.issue()
    body = contract_body()
    references = "### References\nNone.\n\n"
    swapped = body.replace(references, "").replace("### Acceptance criteria", references + "### Acceptance criteria")
    refused = world.assistant("validate", issue, swapped)
    assert refused["refusal"]["code"] == "invalid-contract" and "out of order" in refused["refusal"]["reason"]
    assert "Goal, Kind, Boundaries, Acceptance criteria, References, Tier and Budget" in refused["refusal"]["reason"]
    escalation = body.replace("### Acceptance criteria", "### Escalation\nAsk first.\n\n### Acceptance criteria")
    refused = world.assistant("validate", issue, escalation)
    assert refused["refusal"]["code"] == "invalid-contract"
    assert "Escalation is not a contract section" in refused["refusal"]["reason"]
    mixed = body.replace("### Kind", "## Kind")
    assert world.assistant("validate", issue, mixed)["refusal"]["code"] == "invalid-contract"
    assert world.assistant("validate", issue, body.replace("### ", "## "))["ok"]


@pytest.mark.spec("CONTRACT-FORM-4")
def test_an_approved_old_form_contract_still_proves_and_queues(world: World) -> None:
    lead = world.lead(legacy_body(), legacy=True)
    assert lead.run("status")["ok"]
    lead.commit(src__legacy_py="x = 1\n")
    lead.push()
    lead.prove(LEGACY_RESULTS)
    queued = lead.run("queue")
    assert queued["ok"] and queued["state"] == "Merging", queued


def kind_errors(kind: str, ids: tuple[str, ...], files: dict[str, str], before: dict[str, str]) -> list[str]:
    return specs.kind_change_errors(kind, ids, specs.catalog(files), specs.catalog(before), files, before)


@pytest.mark.spec("CONTRACT-CHANGE-5")
def test_a_delivered_feature_must_finish_implemented() -> None:
    approved = {PRODUCT: spec()}
    errors = kind_errors("afk-deliver", ("RPT-EXAMPLE-1",), approved, approved)
    assert errors and all("must finish implemented" in error for error in errors)
    assert kind_errors("afk-deliver", ("RPT-EXAMPLE-1",), {PRODUCT: spec(status="implemented")}, approved) == []


@pytest.mark.spec("CONTRACT-CHANGE-6")
def test_a_no_behavior_change_delivery_may_only_add_spec_structure() -> None:
    before = {TECHNICAL: OLD_SPEC}
    assert kind_errors("afk-deliver", (), {TECHNICAL: structured(OLD_SPEC)}, before) == []
    reworded = {TECHNICAL: structured(OLD_SPEC).replace("escapes delimiters", "quotes delimiters")}
    (error,) = kind_errors("afk-deliver", (), reworded, before)
    assert error.endswith(TECHNICAL) and "only headings, Status lines and added frontmatter" in error
    built = {PRODUCT: spec(status="implemented")}
    mirrored = {PRODUCT: built[PRODUCT].replace("report its outcome", "publish its outcome")}
    assert kind_errors("afk-deliver", (), mirrored, built) == []
    assert specs.changed_implemented_features(specs.catalog(mirrored), specs.catalog(built))
    demoted = {PRODUCT: mirrored[PRODUCT].replace("Status: implemented", "Status: approved")}
    (error,) = kind_errors("afk-deliver", (), demoted, built)
    assert error.endswith(PRODUCT)


# Human gates.


@pytest.mark.spec("GATE-HUMAN-3")
def test_a_review_pause_waits_in_needs_input_naming_the_criterion_and_account(world: World) -> None:
    body = contract_body(criteria=CRITERIA + "\n| AC-3 | The sample is approved | human: @alice | sample review |")
    lead = world.lead(body)
    assert lead.run("pause", "Review", ASSISTANT_LINK, None, "AC-1")["refusal"]["code"] == "invalid-plan"
    assert world.gh.issues[lead.issue].lane == "Working"
    paused = lead.run("pause", "Human review of AC-3 by @alice", ASSISTANT_LINK, None, "AC-3")
    assert paused["ok"] and paused["state"] == "Input needed"
    assert world.gh.issues[lead.issue].lane == "Input needed"
    record = world.gh.records(lead.issue)[-1]
    assert record["kind"] == "pause" and record["contract"] == lifecycle.revision(body)
    assert record["review"]["criterion"] == "AC-3" and "alice" in record["review"]["login"]
    assert SUBJECT in body


# Instructions the shipped skills give the Factory Assistant and the Delivery Lead.


def skill(*paths: str) -> str:
    """The shipped skill text, whitespace collapsed so a rule reads the same across line breaks."""
    return " ".join(re.sub(r"\s+", " ", (SKILLS / path).read_text(encoding="utf-8")) for path in paths)


ASSISTANT = "splice-factory-assistant/SKILL.md"
DISPATCH = "splice-factory-assistant/references/dispatch.md"
CARD = "splice-factory-assistant/references/contract-review-card.md"
DEPENDENCIES = "splice-factory-assistant/references/dependencies.md"
LEAD = "splice-delivery-lead/SKILL.md"
LEAD_SPECS = "splice-delivery-lead/references/specs.md"
LIFECYCLE = "splice-delivery-workflow/references/lifecycle.md"
ISSUES = "splice-github-issues/SKILL.md"
SETUP = "splice-setup/SKILL.md"
CLI = "splice-cli/SKILL.md"

RULES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "INSTALL-ADOPT-9": (
        (SETUP,),
        (
            "**Adopting a repository with existing CI.** Walk these with the human, one previewed step at a time:",
            "Inventory the existing workflows and jobs",
            "`splice.py plan --propose`: draft suites, stages and area rules",
            "under scope control",
            "Set `ci.runsOn` to the repository's runner labels",
            "`github-setup ruleset`: the preview updates the existing ruleset",
            "On GitHub's explicit plan-limit 403, keep the warning: setup remains supported without a ruleset.",
            "`splice.py plan --explain` (or `--explain PATH ...`): review with the human",
            "`doctor` until every check passes; then the wiring PR's own CI run, through `gate / CI gate`, is the "
            "end-to-end proof",
        ),
    ),
    "INSTALL-TEAM-4": (
        (ASSISTANT, CLI),
        (
            "on `version-skew`, tell the human to pull the default branch and start a new chat",
            "pull the default branch and start a new chat, so the instructions and the code are the pinned release's. "
            "Never work around a skew.",
        ),
    ),
    "INSTALL-UPGRADE-1": (
        (DEPENDENCIES,),
        (
            "file one whole-release contract (no partial adoption) from the [upgrade "
            "template](../../splice-setup/references/upgrade.md), labelled `splice-upgrade`",
            "After it merges, tell everyone working here to pull the default branch and start a new chat (an older "
            "checkout is refused)",
        ),
    ),
    "INSTALL-TOOL-1": (
        (SETUP,),
        (
            "`splice.py` is run only by the SPLICE framework (the installer, Factory Assistant, Leads, "
            "the per-clone Git hook and "
            "the reusable workflows), never by the human: never ask them to run it",
        ),
    ),
    "CONTRACT-APPROVE-2": (
        (ASSISTANT, CARD),
        (
            "Approve `afk-research`, `hitl-explore` and `hitl-spec` contracts only on the human's go to their "
            "[contract review card]",
            "For `afk-research`, `hitl-explore` and `hitl-spec`, require the human's approving chat reply for the "
            "exact validated revision.",
            "the contract in summarized form, on one screen",
            "Chat output only, never an issue comment.",
            "On a go, `approve --contract REV --source session --summary TEXT --authority human`, `session` because "
            "the human decided in this chat and TEXT the approval's decision summary.",
            *(
                f"| {row} |"
                for row in (
                    "Issue",
                    "Goal",
                    "Kind",
                    "Decided",
                    "In scope",
                    "Out of scope",
                    "Acceptance criteria",
                    "References",
                    "Tier and Budget",
                )
            ),
        ),
    ),
    "CONTRACT-TIER-5": (
        (DISPATCH,),
        (
            "the Budget within the Tier's range from the item's estimated complexity and the recorded `usage` of "
            "comparable deliveries",
            "Explain the Budget, and any value outside the range, in the review card or your message; keep that "
            "rationale out of the contract",
        ),
    ),
    "CONTRACT-ROUTE-1": (
        (DISPATCH, ISSUES),
        (
            "a redesign or new feature an `afk-spec` (then `afk-deliver`)",
            "`afk-spec`, citing that source in References",
            "a merged `afk-spec` leads to `afk-deliver` contracts for its approved requirement IDs",
            "a merged `hitl-spec` to `afk-deliver` or `afk-fix` contracts for the approved requirements it leaves",
            "or code truth, when the human does not shape the spec text | `afk-spec`, citing that source",
            "A redesign or new feature goes `afk-spec` → `afk-deliver`, the `afk-spec` citing its accepted source in "
            "References (the human's request, an approved PRD, an accepted research recommendation, a reviewed board)",
        ),
    ),
    "CONTRACT-ROUTE-2": (
        (DISPATCH, ISSUES),
        (
            "a **decision** (something about what the product should do is still undecided, with no spec text the "
            "human shapes)",
            "with no spec text the human shapes | `hitl-explore` (Tier `critical`); publication does not authorize "
            "specification or building |",
            "a dedicated exploration a `hitl-explore`",
            "a completed `hitl-explore` is not permission to specify or build; offer `afk-spec` only from "
            "accepted sources",
            "only unresolved exploration needing its own session goes `hitl-explore` first",
        ),
    ),
    "CONTRACT-ROUTE-3": (
        (DISPATCH, ISSUES, LEAD_SPECS, LIFECYCLE),
        (
            "a **defect** (something broken needing a narrow fix or small behavior correction, whether or not a "
            "requirement already covers it)",
            "`afk-fix`, including requirements added and proven in the same pull request when the correction lacks one",
            "A narrow fix or small behavior correction with no undecided product choice uses `afk-fix`",
            "IDs added by the fix's own PR",
            "The requirement → named scenario → passing spec-marked test mapping is criterion `evidence`",
            "restored-ID checks stay unchanged",
        ),
    ),
    "CONTRACT-DEFECT-1": (
        (LEAD, LEAD_SPECS),
        (
            "never edit a spec on your own authority",
            "A spec defect (wrong, missing or contradictory): ask the Assistant for a cited clarification while "
            "Working only when existing authority can settle it",
            "when the correction needs changed intent, expanded boundaries or a choice between Decided points, "
            "go straight to the direct-human sequence without asking the Assistant first",
            "Never fix a spec on your own authority.",
        ),
    ),
    "CONTRACT-DEFECT-2": (
        (DISPATCH, LIFECYCLE),
        (
            "A spec defect (wrong, missing or contradictory) whose correction expands the delivery contract: amend "
            "from the human answer recorded in the paused Lead's chat, so the authorized spec fix rides in that PR. "
            "File a `hitl-explore` the work waits on (native blocked-by) only when the fix needs an undecided product "
            "decision in its own session.",
            "The Assistant amends the contract from your recorded answer to cover the spec fix, then fix the spec in "
            "the same PR.",
        ),
    ),
    "CONTRACT-BOUND-1": (
        (ISSUES, LIFECYCLE),
        (
            "Boundaries are also the escalation rule: anything outside them, or a goal the Lead can't reach within "
            "them, pauses it",
            "In either mode, use the direct-human sequence only for one of five direct-human cases",
            "a boundary needing expansion (`boundary-expansion`), inability to converge on a solution after trials "
            "(`cannot-converge`)",
        ),
    ),
    "CONTRACT-BOUND-2": (
        (LEAD, ISSUES),
        (
            "never reopening a Decided boundary unless they do",
            "the Lead builds on them and never reopens them unless the human does",
        ),
    ),
    "CONTRACT-BOUND-3": (
        (LIFECYCLE, ISSUES),
        (
            "delegate only to sub-agents that inherit your model, unless the contract's Boundaries allow a separate "
            "model",
            "A separate model session (a named model) is a permission, so it goes in Boundaries",
        ),
    ),
    "GATE-JUDGE-4": (
        (ISSUES,),
        (
            "| `agentic:` | An independent reviewer in a separate read-only context, with a rubric fixed in advance |",
            "The builder never judges its own work.",
        ),
    ),
    "GATE-HUMAN-8": (
        (LIFECYCLE,),
        (
            "`pause --review AC-n --case human-signoff`",
            "Run the direct-human sequence (the recorded Assistant link is not a request to relay it).",
            "If @login is the account your `gh` runs as, they are the human in your chat: ask them in your native form",
            "on their answer, post their sign-off of that exact commit as their own reply on the issue, a public "
            "statement of their decision rather than a transcript of the form answer, noting it came from your chat "
            "without a chat link, then record their answer by its decision summary citing that comment in `evidence`.",
            "Otherwise post the question on the issue, mentioning @login",
            "no proxy answer counts as their sign-off",
        ),
    ),
    "GATE-HUMAN-9": (
        (ASSISTANT, DISPATCH),
        (
            "Never relay or answer a human criterion; only point the human to the waiting Lead.",
            "Never relay or answer the criterion, even under a delegation or autopilot",
        ),
    ),
    "GATE-HUMAN-10": (
        (DISPATCH,),
        (
            "For each one waiting on a human criterion whose @login is not the human you work with, read new comments "
            "on its issue from that account; do not message the Lead before its human answer is recorded. Tell the "
            "human, as an FYI, who is holding what",
            "Send no message into a Lead chat waiting on the human, except a human-requested hold.",
        ),
    ),
    "GATE-DECIDE-3": (
        (LIFECYCLE,),
        (
            "It holds the topic and goal; numbered decisions (desired behavior, what not how, each with its reason); "
            "rejected options with reasons; what is not decided; the facts relied on, cited (research folders "
            "included); the specs it affects; and the earlier records it supersedes.",
        ),
    ),
    "GATE-GO-1": (
        (ASSISTANT, DISPATCH),
        (
            "Dispatch only on the human's explicit go for that issue in this conversation",
            "Contract approval, Approved and earlier blanket or standing delegations never authorize a new dispatch.",
        ),
    ),
    "GATE-GO-2": (
        (DISPATCH,),
        (
            "Exceptions, dispatched on pickup and reported to the human each time: `ci-full-failure` contracts",
            "approve it yourself, at low priority, then dispatch",
            "malware and KEV security contracts when the repository opted into [dependency upkeep]",
        ),
    ),
    "GATE-GO-3": ((DISPATCH,), ("Amending one still needs the human's go",)),
    "GATE-GO-4": (
        (DISPATCH,),
        (
            "When the human starts discussing an issue that is dispatched, about to be dispatched or being amended, "
            "first ask its running Lead to hold consequential action (a request, not steering) or hold the dispatch "
            "or amendment; then ask, and act only on explicit confirmation",
            "Answer the exploration without changing the contract; a confirmed need for expansion goes to that Lead's "
            "direct-human question. An acknowledged hold stays in Input needed without a question; a citation never "
            "authorizes resume",
        ),
    ),
    "GATE-GO-5": (
        (ASSISTANT, DISPATCH),
        ("Questions aren't decisions.", "Answer a question, exploration or thinking aloud; never act on it."),
    ),
    "GATE-DELEG-1": (
        (DISPATCH,),
        (
            "for a stated scope, in an explicit message in this chat",
            "That message is the source of every decision you make under it: cite its link only in private chat",
            "in public records state it by a decision summary of the delegation's scope (`--delegation SCOPE`, for "
            'example "technical choices inside contracts under #40"), never the message\'s words or link.',
            "approve with `--authority delegated-assistant --delegation SCOPE`.",
        ),
    ),
    "GATE-DELEG-2": (
        (DISPATCH,),
        (
            "Human intervention stays with the Lead: point the human to the waiting Lead's form instead of relaying "
            "or re-asking its question.",
            "Amend from that recorded answer while the issue stays in Input needed",
        ),
    ),
    "GATE-DELEG-3": (
        (DISPATCH,),
        (
            "Never under a delegation, unless the human named that exact power: starting new work (the explicit go "
            "per dispatch still applies), changing scope, authority, product intent, safety or real-data boundaries, "
            "or acting on an issue the human is discussing.",
            "A technical delegation is no permission to expand scope: point to the Lead's direct-human scope question.",
        ),
    ),
    "GATE-DELEG-4": ((DISPATCH,), ("Tell the human what you decided under a delegation in your next reply.",)),
}


def test_the_setup_skill_walks_adoption_one_previewed_step_at_a_time() -> None:
    paths, rules = RULES["INSTALL-ADOPT-9"]
    text = skill(*paths)
    assert all(rule in text for rule in rules), [rule for rule in rules if rule not in text]


@pytest.mark.spec("INSTALL-TEAM-4", "INSTALL-UPGRADE-1", "INSTALL-TOOL-1")
@pytest.mark.parametrize("rid", ["INSTALL-TEAM-4", "INSTALL-UPGRADE-1", "INSTALL-TOOL-1"])
def test_the_skills_name_who_updates_and_never_hand_splice_to_the_human(rid: str) -> None:
    paths, rules = RULES[rid]
    text = skill(*paths)
    assert all(rule in text for rule in rules), [rule for rule in rules if rule not in text]


CONTRACT_RULES = [
    "CONTRACT-APPROVE-2",
    "CONTRACT-TIER-5",
    "CONTRACT-ROUTE-1",
    "CONTRACT-ROUTE-2",
    "CONTRACT-ROUTE-3",
    "CONTRACT-DEFECT-1",
    "CONTRACT-DEFECT-2",
    "CONTRACT-BOUND-1",
    "CONTRACT-BOUND-2",
    "CONTRACT-BOUND-3",
]


@pytest.mark.spec(
    "CONTRACT-APPROVE-2",
    "CONTRACT-TIER-5",
    "CONTRACT-ROUTE-1",
    "CONTRACT-ROUTE-2",
    "CONTRACT-ROUTE-3",
    "CONTRACT-DEFECT-1",
    "CONTRACT-DEFECT-2",
    "CONTRACT-BOUND-1",
    "CONTRACT-BOUND-2",
    "CONTRACT-BOUND-3",
)
@pytest.mark.parametrize("rid", CONTRACT_RULES)
def test_the_skills_carry_the_contract_rules(rid: str) -> None:
    paths, rules = RULES[rid]
    text = skill(*paths)
    assert all(rule in text for rule in rules), [rule for rule in rules if rule not in text]


def test_no_skill_files_a_decision_for_a_decided_spec_fix() -> None:
    """A spec defect is an amendment of the paused contract; a `hitl-explore` comes first only when undecided."""
    text = skill(ISSUES, DISPATCH, LEAD_SPECS, LIFECYCLE)
    assert "the Assistant files a `hitl-explore` contract the fix waits on." not in text


GATE_RULES = [
    "GATE-JUDGE-4",
    "GATE-HUMAN-8",
    "GATE-HUMAN-9",
    "GATE-HUMAN-10",
    "GATE-DECIDE-3",
    "GATE-GO-1",
    "GATE-GO-2",
    "GATE-GO-3",
    "GATE-GO-4",
    "GATE-GO-5",
    "GATE-DELEG-1",
    "GATE-DELEG-2",
    "GATE-DELEG-3",
    "GATE-DELEG-4",
]


@pytest.mark.spec(
    "GATE-JUDGE-4",
    "GATE-HUMAN-8",
    "GATE-HUMAN-9",
    "GATE-HUMAN-10",
    "GATE-DECIDE-3",
    "GATE-GO-1",
    "GATE-GO-2",
    "GATE-GO-3",
    "GATE-GO-4",
    "GATE-GO-5",
    "GATE-DELEG-1",
    "GATE-DELEG-2",
    "GATE-DELEG-3",
    "GATE-DELEG-4",
)
@pytest.mark.parametrize("rid", GATE_RULES)
def test_the_skills_carry_the_human_gate_rules(rid: str) -> None:
    paths, rules = RULES[rid]
    text = skill(*paths)
    assert all(rule in text for rule in rules), [rule for rule in rules if rule not in text]

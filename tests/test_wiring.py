"""Adoption wiring: doctor's checks that a repository's PR Merge workflow and default-branch rules are wired to SPLICE,
the ruleset setup step adopting an existing ruleset, and the `plan --explain` dry run."""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from conftest import VERSION
from delivery import github_setup, plan, wiring
from delivery.ci import CiConfig
from delivery.common import DEFAULTS

GATE = "gate / CI gate"
SUITES = {
    "unit": {"jobs": ["unit"], "stages": ["local", "pr", "full"], "local": "make unit"},
    "browser": {"jobs": ["vm", "vm-2"], "stages": ["pr", "full"], "skippable": ["vm-2"]},
    "image": {"jobs": ["image"], "stages": ["full"]},
}


def ci(**extra: Any) -> CiConfig:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update(
        {
            "suites": SUITES,
            "areas": {"api": ["unit"], "web": ["browser"], "docs": []},
            "areaRules": [
                {"area": "docs", "paths": ["*.md"]},
                {"area": "api", "paths": ["api/"]},
                {"area": "web", "paths": ["web/**/*.ts"]},
                {"paths": ["api/*.lock"], "add": ["image"]},
            ],
            **extra,
        }
    )
    data["spliceVersion"] = VERSION
    return CiConfig(data)


def job(name: str, *, needs: str = "scope", condition: str | None = None, ref: str | None = None) -> str:
    condition = f"contains(fromJSON(needs.scope.outputs.suites), '{name}')" if condition is None else condition
    checkout = "      - uses: actions/checkout@v4\n" + (f"        with:\n          ref: {ref}\n" if ref else "")
    return (
        f"  {name}:\n    needs: {needs}\n" + (f"    if: {condition}\n" if condition else "") + "    runs-on: x\n"
        "    steps:\n" + checkout + "      - run: make\n"
    )


SCOPE = "  scope:\n    uses: o/splice/.github/workflows/splice-scope.yml@v1\n"
CANDIDATE = "${{ inputs.ref || github.sha }}"


def workflow(*jobs: str, gate: str = "[scope, unit, vm, vm-2, image]") -> str:
    gate_job = f"  gate:\n    needs: {gate}\n    uses: o/splice/.github/workflows/splice-gate.yml@v1\n"
    return "on: pull_request\njobs:\n" + SCOPE + "".join(jobs) + gate_job


WIRED = workflow(
    job("unit", condition="contains(fromJSON(needs.scope.outputs.suites), 'unit')", ref=CANDIDATE),
    job("vm", condition="contains(fromJSON(needs.scope.outputs.suites), 'browser')", ref=CANDIDATE),
    job("vm-2", needs="[scope, vm]", condition="needs.vm.outputs.second == 'true'", ref=CANDIDATE),
    job("image", condition="contains(fromJSON(needs.scope.outputs.suites), 'image')", ref=CANDIDATE),
)


def test_a_wired_workflow_passes_every_wiring_check(tmp_path: Path) -> None:
    plan_ = ci()
    assert wiring.gate_needs(plan_, WIRED)[0] is True
    assert wiring.scope_control(plan_, WIRED) == (True, "every suite job runs only when scope selects it")
    assert wiring.candidate_checkout(plan_, WIRED)[0] is True
    assert wiring.plan_references(plan_, WIRED, tmp_path)[0] is True


@pytest.mark.spec("INSTALL-ADOPT-1")
def test_the_gate_must_need_every_suite_job() -> None:
    ok, detail = wiring.gate_needs(ci(), WIRED.replace("needs: [scope, unit, vm, vm-2, image]", "needs: [scope, unit]"))
    assert not ok and "missing from the gate's needs (the gate refuses every run): image, vm, vm-2" in detail
    ok, detail = wiring.gate_needs(ci(), workflow(job("unit")))
    assert not ok and "suite jobs not in the workflow: image, vm, vm-2" in detail


@pytest.mark.spec("INSTALL-ADOPT-2")
def test_every_suite_job_runs_only_when_scope_selects_its_suite() -> None:
    text = workflow(
        job("unit", condition=""),
        job("vm", condition="contains(fromJSON(needs.scope.outputs.suites), 'e2e')"),
        job("vm-2", needs="vm", condition="always()"),
        job("image", needs="unit"),
    )
    ok, detail = wiring.scope_control(ci(), text)
    assert not ok
    assert "unit runs on every PR" in detail and "'unit'" in detail
    assert "vm tests unknown suites e2e" in detail
    # A declared skippable job may skip on its own condition; image reaches scope through unit.
    assert "vm-2" not in detail and "image" not in detail
    ok, detail = wiring.scope_control(ci(), workflow(job("unit", needs="other")))
    assert not ok and "unit does not need scope" in detail


@pytest.mark.spec("INSTALL-ADOPT-3")
def test_suite_jobs_check_out_the_exact_candidate() -> None:
    text = workflow(
        job("unit", ref=CANDIDATE),
        job("vm", ref="${{ needs.scope.outputs.candidate }}"),
        job("vm-2"),
        job("image", ref="${{ github.head_ref }}"),
    )
    ok, detail = wiring.candidate_checkout(ci(), text)
    assert not ok and "vm-2 checks out the event's commit" in detail and "image checks out" in detail
    assert "unit" not in detail and "vm " not in detail


@pytest.mark.spec("INSTALL-ADOPT-4")
def test_the_plan_names_only_real_jobs_and_commands(tmp_path: Path) -> None:
    without = WIRED[: WIRED.index("  vm-2:")] + WIRED[WIRED.index("  image:") :]
    ok, detail = wiring.plan_references(ci(scopeCommand="tools/scope --json"), without, tmp_path)
    assert not ok and "browser.skippable names jobs missing from the workflow: vm-2" in detail
    assert "ci.scopeCommand `tools/scope` not found" in detail
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/scope").write_text("")
    assert wiring.plan_references(ci(scopeCommand="tools/scope"), WIRED, tmp_path)[0] is True


@pytest.mark.parametrize(
    ("rulesets", "classic", "ok", "says"),
    [
        ([[GATE]], [], True, "requires exactly"),
        ([["CI gate"]], [], False, "does not require 'gate / CI gate'"),
        ([[GATE, "CI gate"]], [], False, "also requires 'CI gate'"),
        ([], [], False, "merges are unprotected"),
        ([[GATE]], ["build"], False, "also requires 'build'"),
    ],
)
@pytest.mark.spec("INSTALL-ADOPT-5")
def test_the_default_branch_requires_exactly_the_gate(
    rulesets: list[list[str]], classic: list[str], ok: bool, says: str
) -> None:
    found = {
        "rulesets": [{"id": i, "source": "Repository", "contexts": c} for i, c in enumerate(rulesets)],
        "classic": classic,
    }
    passed, detail = wiring.required_check(GATE, found)
    assert passed is ok and says in detail
    assert wiring.required_check(GATE, None)[0] is False


@pytest.mark.parametrize(
    "error",
    [
        "gh: Resource not accessible by personal access token (HTTP 403)",
        "gh: Bad credentials (HTTP 401)",
        "gh: Not Found (HTTP 404)",
        "gh: API rate limit exceeded (HTTP 403)",
        "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 500)",
    ],
)
@pytest.mark.spec("INSTALL-ADOPT-5")
def test_other_rules_read_failures_are_not_plan_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: str
) -> None:
    monkeypatch.setattr(
        wiring.subprocess, "run", lambda args, **_kwargs: subprocess.CompletedProcess(args, 1, "", error)
    )
    found = wiring.required_checks("octo/app", "main", cwd=tmp_path)
    ok, detail = wiring.required_check(GATE, found)
    assert ok is False and "gh auth and repository access" in detail


@pytest.mark.parametrize("apply", [False, True])
@pytest.mark.spec("INSTALL-ADOPT-8", "INSTALL-ADOPT-12")
def test_ruleset_setup_warns_without_writes_when_the_plan_lacks_rulesets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], apply: bool
) -> None:
    config = tmp_path / ".splice/config.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"spliceVersion": VERSION}))
    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gate_workflow_present", lambda *_args: None)
    requested: list[list[str]] = []

    def command(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        requested.append(args)
        return subprocess.CompletedProcess(
            args, 1, "", "gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)"
        )

    monkeypatch.setattr(wiring.subprocess, "run", command)
    assert github_setup.ruleset(tmp_path, apply=apply) == 0
    (record,) = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert record["warning"] is True and record["applied"] is False
    assert "plan" in record["detail"] and "GitHub does not enforce" in record["detail"]
    assert [args for args in requested if args[0] == "gh"] == [["gh", "api", "repos/octo/app/rules/branches/main"]]


@pytest.mark.spec("CI-GATE-2")
@pytest.mark.spec("INSTALL-ADOPT-6", "INSTALL-START-1")
def test_the_ruleset_step_updates_the_existing_ruleset_instead_of_adding_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / ".splice/config.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"spliceVersion": VERSION, "defaultBranch": "main", "ci": {"gateJob": GATE}}))
    existing = {
        "id": 9,
        "name": "protect main",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [{"actor_id": 1}],
        "rules": [
            {"type": "deletion"},
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": "CI gate"}],
                },
            },
        ],
    }
    rules = [
        {"type": "required_status_checks", "ruleset_id": 9, "ruleset_source_type": "Repository", **existing["rules"][1]}
    ]
    sent: list[tuple[tuple[str, ...], Any]] = []

    def gh(*args: str, data: Any = None, cwd: Path | None = None) -> Any:
        sent.append((args, data))
        return existing if args[1] == "repos/octo/app/rulesets/9" else []

    monkeypatch.setattr(github_setup, "gate_workflow_present", lambda *_args: None)

    def gh_json(*args: str, cwd: Path | None = None) -> Any:
        return rules if args[1].endswith("/rules/branches/main") else None

    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", gh)
    monkeypatch.setattr(wiring, "gh_json", gh_json)
    assert github_setup.ruleset(tmp_path, apply=False) == 0
    (preview,) = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert preview["ruleset"] == "protect main" and preview["was"] == ["CI gate"] and preview["action"] == "update"
    assert preview["added"] == ["non_fast_forward", "pull_request"] and not any(d for _, d in sent)
    assert github_setup.ruleset(tmp_path, apply=True) == 0
    (args, body) = sent[-1]
    assert args[1:4] == ("repos/octo/app/rulesets/9", "--method", "PUT")
    assert body["name"] == "protect main" and body["bypass_actors"] == [{"actor_id": 1}]
    checks = next(rule for rule in body["rules"] if rule["type"] == "required_status_checks")["parameters"]
    assert checks["required_status_checks"] == [{"context": GATE, "integration_id": github_setup.GITHUB_ACTIONS_APP_ID}]
    assert not any(args[1] == "repos/octo/app/rulesets" for args, _ in sent)


@pytest.mark.spec("PLAN-SHOW-2")
@pytest.mark.spec("CLI-TOOL-4")
def test_plan_explain_shows_what_each_sample_path_selects() -> None:
    plan_ = ci()
    samples = plan.default_samples(plan_)
    assert [sample["path"] for sample in samples] == [
        "README.md",
        plan.UNMAPPED_SAMPLE,
        "example.md",
        "api/example",
        "web/a/example.ts",
        "api/example.lock",
    ]
    shown = {item["path"]: item for item in plan.explain(plan_, samples)["samples"]}
    assert shown["README.md"]["area"] == "docs" and shown["README.md"]["pr"] == {"suites": [], "jobs": []}
    unmapped = shown[plan.UNMAPPED_SAMPLE]
    assert unmapped["area"] == "unmapped" and unmapped["full"]["jobs"] == ["image", "unit", "vm", "vm-2"]
    api = shown["api/example"]
    assert api["pr"] == {"suites": ["unit"], "jobs": ["unit"]} and api["local"] == [
        {"suite": "unit", "command": "make unit"}
    ]
    web = shown["web/a/example.ts"]
    assert web["area"] == "web" and web["pr"]["jobs"] == ["vm", "vm-2"] and web["local"] == []
    lock = shown["api/example.lock"]
    assert lock["area"] == "api" and lock["pr"]["suites"] == ["unit"]
    assert lock["full"] == {"suites": ["unit", "image"], "jobs": ["image", "unit"]}
    assert plan.explain(plan_, [])["full_run"]["suites"] == ["unit", "browser", "image"]

"""The test plan: suites with stages, selection by changed paths, per-suite CI verdicts, local narrowing, the plan a
Lead reads before proof, and the draft plan setup proposes from existing workflows."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from conftest import ENTRY, ROOT, VERSION, run_git
from delivery import plan
from delivery.ci import CiConfig, aggregate, exact_suites, select_suites
from delivery.common import DEFAULTS, BlockedError

SUITES = {
    "unit": {"jobs": ["unit"], "stages": ["local", "pr", "full"], "local": "make unit"},
    "lint": {"jobs": ["lint"], "stages": ["pr", "full"]},
    "browser": {"jobs": ["vm"], "stages": ["local", "full"], "local": "npx playwright test {files}", "narrow": "x"},
    "scale": {"jobs": ["vm"], "stages": ["full"]},
    "audit": {"jobs": ["audit"], "stages": ["pr", "full"]},
}
AREAS = {"backend": ["unit", "lint"], "web": ["lint", "browser"], "docs": []}
RULES = [
    {"area": "docs", "paths": ["docs/"]},
    {"area": "backend", "paths": ["api/"]},
    {"area": "web", "paths": ["web/"]},
    {"paths": ["*.lock", "api/uv.lock"], "add": ["audit"]},
]


def config(**ci: Any) -> dict[str, Any]:
    data = copy.deepcopy(DEFAULTS)
    data["ci"].update({"suites": SUITES, "areas": AREAS, "areaRules": RULES, **ci})
    data["spliceVersion"] = VERSION
    return data


@pytest.mark.spec("EXI-ISO-2")
def test_spikes_preserve_project_checks_and_mixed_engine_gate() -> None:
    ci = CiConfig(json.loads((ROOT / ".splice/config.json").read_text()))
    trial = "explorations/spikes/export/format/src/test_example.py"
    alone = select_suites([trial], ci)
    assert alone["local"] == ["check"]
    assert set(alone["suites"]) >= {"check", "specs"}
    mixed = select_suites([trial, "kit/.github/skills/splice-cli/scripts/splice.py"], ci)
    assert set(mixed["suites"]) >= {"check", "specs", "canary"}
    assert mixed["local"] == ["check"]


@pytest.mark.spec("EXI-ISO-1", "EXI-ISO-2")
def test_narrowing_cannot_substitute_a_spike_for_a_selected_product_test(tmp_path: Path) -> None:
    suites = copy.deepcopy(SUITES)
    suites["browser"]["narrow"] = "echo ./explorations/spikes/notice/mock/src/sample.test.ts"
    with pytest.raises(BlockedError, match="selected a spike"):
        plan.local_commands(CiConfig(config(suites=suites)), str(tmp_path), ["web/app.ts"], "base", "head", None)


@pytest.mark.spec("PLAN-SUITE-1", "PLAN-SELECT-2")
def test_stages_select_suites_per_stage_and_rules_add_suites_beyond_the_area() -> None:
    ci = CiConfig(config())
    assert ci.pr_suites == ("unit", "lint", "audit") and ci.full_suites == tuple(SUITES)
    assert ci.local_suites == ("unit", "browser") and ci.shared_jobs == {"vm": ("browser", "scale")}
    lock = select_suites(["api/uv.lock"], ci)
    assert lock["selected"] == ["unit", "lint", "audit"] and lock["suites"] == ["unit", "lint", "audit"]
    assert lock["local"] == ["unit"]
    web = select_suites(["web/app.ts"], ci)
    assert web["suites"] == ["lint"] and web["local"] == ["browser"]
    assert select_suites(["docs/a.md"], ci)["selected"] == []
    assert select_suites(["unmapped.txt"], ci)["selected"] == list(SUITES)
    assert exact_suites("", ci) == list(SUITES)


@pytest.mark.parametrize(
    ("suite", "reason"),
    [
        ({"jobs": ["x"], "stages": []}, "stages"),
        ({"jobs": ["x"], "stages": ["nightly"]}, "stages"),
        ({"stages": ["pr"]}, "no jobs"),
        ({"jobs": ["x"], "stages": ["local", "pr"]}, "local command"),
        ({"jobs": ["x"], "stages": ["pr"], "local": "make x"}, "local command"),
        ({"stages": ["local"], "local": "make {files}"}, "narrow"),
        ({"jobs": ["x"], "stages": ["pr"], "narrow": "pick"}, "narrow"),
        ({"jobs": ["x"], "stages": ["pr"], "when": "always"}, "object with"),
    ],
)
@pytest.mark.spec("PLAN-SUITE-2")
@pytest.mark.spec("CONFIG-SUITE-1", "CONFIG-SUITE-2", "CONFIG-SUITE-3")
def test_an_incomplete_suite_is_refused(suite: dict[str, Any], reason: str) -> None:
    with pytest.raises(BlockedError, match=reason):
        CiConfig(config(suites={"s": suite}, areas={}, areaRules=[]))


def needs(suites: list[str], **jobs: dict[str, Any]) -> dict[str, Any]:
    wired = {job: {"result": "skipped"} for job in ("unit", "lint", "vm", "audit")}
    return {"scope": {"result": "success", "outputs": {"suites": json.dumps(suites)}}, **wired, **jobs}


@pytest.mark.spec("PLAN-VERDICT-1")
def test_the_gate_reads_a_shared_jobs_verdict_per_suite() -> None:
    ci = CiConfig(config())
    ran = {"result": "success", "outputs": {"verdicts": json.dumps({"browser": "pass", "scale": "fail"})}}
    aggregate(needs(["browser"], vm=ran), ci)
    with pytest.raises(BlockedError, match="vm reports fail for suite scale"):
        aggregate(needs(["browser", "scale"], vm=ran), ci)
    with pytest.raises(BlockedError, match="vm reports no verdict for suite browser"):
        aggregate(needs(["browser"], vm={"result": "success", "outputs": {}}), ci)
    with pytest.raises(BlockedError, match="did not succeed: vm"):
        aggregate(needs(["browser"], vm={**ran, "result": "failure"}), ci)


@pytest.mark.spec("PLAN-NARROW-1", "PLAN-NARROW-3", "PLAN-SELECT-3")
def test_local_commands_narrow_to_what_the_projects_selector_prints(tmp_path: Path) -> None:
    selector = tmp_path / "pick.sh"
    selector.write_text('test "$SPLICE_SUITE" = browser && grep "^web/" | sed "s,^web/,tests/," ; true\n')
    suites = {
        **SUITES,
        "browser": {**SUITES["browser"], "narrow": f"sh {selector}"},
        "smoke": {"stages": ["local"], "local": "unused", "narrow": "echo 'make smoke'"},
    }
    ci = CiConfig(config(suites=suites, areas={**AREAS, "web": ["lint", "browser", "smoke"]}))
    commands = plan.local_commands(ci, str(tmp_path), ["web/a b.ts", "api/x.py"], "b" * 40, "c" * 40, 7)
    assert commands == [
        {"suite": "unit", "command": "make unit"},
        {"suite": "browser", "command": "npx playwright test 'tests/a b.ts'"},
        {"suite": "smoke", "command": "make smoke"},
    ]
    assert plan.local_commands(ci, str(tmp_path), [], "b" * 40, None, 7) == []
    seen = tmp_path / "seen.json"
    context = {
        "stages": ["local"],
        "local": "x",
        "narrow": f'printf \'%s\\n%s\' "$SPLICE_AREAS" "$SPLICE_SUITES" > {seen}',
    }
    ci = CiConfig(config(suites={**suites, "smoke": context}, areas={**AREAS, "web": ["lint", "smoke"]}))
    plan.local_commands(ci, str(tmp_path), ["web/a.ts", "api/x.py", "misc"], "b" * 40, None, 7)
    areas, selected = seen.read_text().splitlines()
    assert json.loads(areas) == {"api/x.py": "backend", "misc": "unmapped", "web/a.ts": "web"}
    assert json.loads(selected) == ["unit", "lint", "browser", "scale", "audit", "smoke"]
    failing = {**suites, "smoke": {"stages": ["local"], "local": "x", "narrow": "exit 3"}}
    ci = CiConfig(config(suites=failing, areas={**AREAS, "web": ["smoke"]}))
    with pytest.raises(BlockedError, match="smoke.narrow exited 3"):
        plan.local_commands(ci, str(tmp_path), ["web/a.ts"], "b" * 40, None, 7)


@pytest.mark.spec("PLAN-LOCAL-2")
def test_recorded_results_count_only_for_the_exact_head_and_base() -> None:
    result = {"command": "make unit", "head": "h", "base": "b", "passed": 2, "failed": 0}
    assert plan.missing_results(["make unit"], [result], "b", "h") == []
    for stale in ({**result, "head": "x"}, {**result, "base": "x"}, {**result, "failed": 1}, {**result, "passed": 0}):
        assert plan.missing_results(["make unit"], [stale], "b", "h")


@pytest.mark.spec("PLAN-SHOW-1", "PLAN-SELECT-4")
@pytest.mark.spec("CLI-TOOL-4")
def test_splice_plan_shows_the_lead_its_local_commands_and_pr_checks(repo: Path) -> None:
    kit = repo / ".splice"
    kit.mkdir(parents=True)
    data = config()
    data["ci"]["suites"] = {**SUITES, "browser": {**SUITES["browser"], "narrow": "echo 'npx playwright test'"}}
    data["ci"]["suites"]["browser"]["local"] = "npx playwright test"
    (kit / "config.json").write_text(json.dumps({key: data[key] for key in ("schemaVersion", "spliceVersion", "ci")}))
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "plan")
    run_git(repo, "push", "origin", "main")
    run_git(repo, "checkout", "-b", "work")
    (repo / "api").mkdir()
    (repo / "api/uv.lock").write_text("lock\n")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "lock")
    ran = subprocess.run([sys.executable, str(ENTRY), "plan"], cwd=repo, capture_output=True, text=True, check=False)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    shown = json.loads(ran.stdout)
    assert "warning" not in shown
    assert shown["local"] == [{"suite": "unit", "command": "make unit"}]
    assert shown["pr"] == {"suites": ["unit", "lint", "audit"], "jobs": ["audit", "lint", "unit"]}
    assert shown["head"] == run_git(repo, "rev-parse", "HEAD") and shown["base"] == run_git(repo, "rev-parse", "main")
    (entry,) = shown["proof_commands"]
    assert entry == {
        **shown["local"][0],
        "head": shown["head"],
        "base": shown["base"],
        "passed": 0,
        "failed": 0,
        "duration_seconds": 0,
    }
    (repo / "notes.txt").write_text("scratch\n")
    ran = subprocess.run([sys.executable, str(ENTRY), "plan"], cwd=repo, capture_output=True, text=True, check=False)
    shown = json.loads(ran.stdout)
    assert shown["untracked"] == ["notes.txt"] and "1 untracked file(s) are not in the plan" in shown["warning"]


@pytest.mark.spec("PLAN-SHOW-3")
def test_setup_proposes_a_test_plan_from_the_existing_workflows(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "web.yml").write_text(
        "name: Web\non:\n  pull_request:\n    paths:\n      - 'web/**'\n      - package.json\n  push:\n"
        "    branches: [main]\njobs:\n  web-test:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@v4\n      - run: npm ci\n      - run: npm test\n"
    )
    (workflows / "nightly.yml").write_text(
        "name: Nightly\non:\n  schedule:\n    - cron: '0 3 * * *'\njobs:\n  scale:\n    runs-on: big\n"
        "    steps:\n      - run: make scale\n"
    )
    (workflows / "pr-merge.yml").write_text(
        "name: PR Merge\non:\n  pull_request:\njobs:\n  scope:\n"
        "    uses: agdelarue/splice/.github/workflows/splice-scope.yml@v1.0.0\n"
    )
    proposed = plan.propose(tmp_path)
    assert proposed["proposal"]["suites"] == {
        "scale": {"jobs": ["scale"], "stages": ["full"]},
        "web-test": {"jobs": ["web-test"], "stages": ["pr", "full"]},
    }
    assert proposed["proposal"]["areas"] == {"web": ["web-test"]}
    assert proposed["proposal"]["areaRules"] == [{"area": "web", "paths": ["web/", "package.json"]}]
    assert any("candidate local command `npm test`" in note for note in proposed["notes"])


@pytest.mark.spec("PLAN-SHOW-3")
def test_proposal_excludes_control_and_splice_jobs(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    controls = "".join(
        f"  {job}:\n    runs-on: ubuntu-latest\n    steps:\n      - run: make test\n"
        for job in ("scope", "gate", "select", "tag-preview", "dashboard", "digest")
    )
    (workflows / "tests.yml").write_text(
        "on: [pull_request, push]\njobs:\n"
        + controls
        + "  remote-splice:\n    uses: agdelarue/splice/.github/workflows/splice-specs.yml@v1.0.0\n"
        "  local-splice:\n    uses: ./.github/workflows/splice-specs.yml\n"
        "  publish:\n    runs-on: ubuntu-latest\n    steps:\n      - run: ./publish.sh\n"
        "  unit:\n    runs-on: ubuntu-latest\n    steps:\n      - run: make unit\n"
    )
    proposed = plan.propose(tmp_path)
    assert proposed["proposal"]["suites"] == {"unit": {"jobs": ["unit"], "stages": ["pr", "full"]}}


@pytest.mark.spec("PLAN-SHOW-3", "PLAN-SHOW-4")
def test_proposal_preserves_grouping_in_both_directions_and_across_workflows(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "pr.yml").write_text(
        "on:\n  pull_request:\n    paths: ['src/**', 'tests/**']\njobs:\n"
        "  unit-a:\n    if: contains(needs.scope.outputs.suites, 'python-unit')\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: pytest tests/a\n"
        "  unit-b:\n    if: ${{ contains(fromJSON(needs.scope.outputs.suites), 'python-unit') }}\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: pytest tests/b\n"
        "  tests:\n    if: >-\n"
        "      contains(fromJSON(needs.scope.outputs.suites), 'unit') ||\n"
        "      contains(fromJSON(needs.scope.outputs.suites), 'integration')\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: make test\n"
        "        if: contains(needs.scope.outputs.suites, 'not-a-job-condition')\n"
    )
    (workflows / "nightly.yml").write_text(
        "on:\n  schedule:\n    - cron: '0 3 * * *'\njobs:\n"
        "  unit-nightly:\n    if: contains(needs.scope.outputs.suites, 'python-unit')\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: pytest tests/nightly\n"
        "  scale:\n    runs-on: ubuntu-latest\n    steps:\n      - run: make scale\n"
    )
    proposed = plan.propose(tmp_path)["proposal"]
    assert proposed["suites"] == {
        "python-unit": {"jobs": ["unit-nightly", "unit-a", "unit-b"], "stages": ["pr", "full"]},
        "scale": {"jobs": ["scale"], "stages": ["full"]},
        "unit": {"jobs": ["tests"], "stages": ["pr", "full"]},
        "integration": {"jobs": ["tests"], "stages": ["pr", "full"]},
    }
    assert proposed["areas"] == {"pr": ["python-unit", "unit", "integration"]}
    assert proposed["areaRules"] == [{"area": "pr", "paths": ["src/", "tests/"]}]


@pytest.mark.spec("PLAN-SHOW-5")
@pytest.mark.parametrize(
    "command",
    ["pytest tests/unit", "uv run pytest --cov=src --cov-report=xml", "npm test", "make test"],
)
def test_proposal_uses_tests_instead_of_later_telemetry_and_reports(tmp_path: Path, command: str) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        "on: pull_request\njobs:\n  unit:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - run: npm ci\n"
        f"      - run: {command}\n"
        "      - name: Test telemetry\n        run: python tools/telemetry.py --suite unit\n"
        "      - name: Test report\n        run: python tools/report.py tests/unit\n"
        "      - run: python tools/report.py --tests tests/unit\n"
        "      - run: python tools/record_ci.py tests/unit\n"
        "      - run: echo pytest tests/unit\n"
        "      - run: playwright show-report\n"
        "      - name: Record test results\n        run: python tools/record_ci.py tests/unit\n"
    )
    candidates = [note for note in plan.propose(tmp_path)["notes"] if "candidate local command" in note]
    assert len(candidates) == 1
    assert f"candidate local command `{command}`" in candidates[0]


@pytest.mark.spec("PLAN-SHOW-5")
def test_proposal_reads_named_and_block_test_steps_without_treating_setup_as_tests(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        "on: [pull_request]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - name: Install dependencies\n        run: npm ci\n"
        "      - name: Run tests\n        run: ./ci/run.sh\n"
        "      - run: |\n          export MODE=unit\n          python3 -m pytest tests/unit\n"
        "      - run: python tools/telemetry.py\n"
    )
    candidates = [note for note in plan.propose(tmp_path)["notes"] if "candidate local command" in note]
    assert len(candidates) == 2
    assert "candidate local command `./ci/run.sh`" in candidates[0]
    assert "candidate local command `export MODE=unit\npython3 -m pytest tests/unit`" in candidates[1]


@pytest.mark.spec("PLAN-SHOW-6")
@pytest.mark.parametrize(
    ("setting", "runner"),
    [
        ("ubuntu-latest", "ubuntu-latest"),
        ("'windows-latest'", "windows-latest"),
        ("ubuntu-latest # hosted runner", "ubuntu-latest"),
        ("'host # label' # comment", "host # label"),
        ("[self-hosted, linux, x64]", ["self-hosted", "linux", "x64"]),
        ("[self-hosted, linux, x64] # runner pool", ["self-hosted", "linux", "x64"]),
        ("\n      - self-hosted\n      - linux\n      - x64", ["self-hosted", "linux", "x64"]),
    ],
)
def test_proposal_preserves_hosted_and_self_hosted_runners(
    tmp_path: Path, setting: str, runner: str | list[str]
) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        f"on: [pull_request]\njobs:\n  unit:\n    runs-on: {setting}\n    steps:\n      - run: pytest\n"
    )
    assert plan.propose(tmp_path)["proposal"]["runsOn"] == runner


@pytest.mark.spec("PLAN-SHOW-6")
@pytest.mark.parametrize("second", ["windows-latest", "${{ matrix.os }}"])
def test_proposal_notes_runners_it_cannot_resolve_to_one_setting(tmp_path: Path, second: str) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        "on: [pull_request]\njobs:\n  unit:\n    runs-on: ubuntu-latest\n    steps:\n      - run: pytest\n"
        f"  integration:\n    runs-on: {second}\n    steps:\n      - run: make integration\n"
    )
    proposed = plan.propose(tmp_path)
    assert "runsOn" not in proposed["proposal"]
    assert any("choose ci.runsOn by hand" in note for note in proposed["notes"])


@pytest.mark.spec("PLAN-SHOW-7", "PLAN-SHOW-3")
def test_proposal_command_notes_code_based_selection_and_writes_nothing(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        "on: [pull_request]\njobs:\n  scope:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - run: python scripts/scope.py\n"
        "  unit:\n    if: contains(needs.scope.outputs.suites, 'unit')\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: pytest tests/unit\n"
    )
    before = {str(path.relative_to(tmp_path)): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    ran = subprocess.run(
        [sys.executable, str(ENTRY), "plan", "--propose", "--target", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stdout + ran.stderr
    proposed = json.loads(ran.stdout)
    assert proposed["proposal"]["areaRules"] == []
    assert proposed["proposal"]["suites"] == {"unit": {"jobs": ["unit"], "stages": ["pr", "full"]}}
    assert any(
        "calls repository code for suite selection without workflow path filters" in note for note in proposed["notes"]
    )
    after = {str(path.relative_to(tmp_path)): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    assert after == before


@pytest.mark.spec("PLAN-SHOW-4", "PLAN-SHOW-7")
def test_proposal_does_not_invent_negated_membership_or_code_based_path_selection(tmp_path: Path) -> None:
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "tests.yml").write_text(
        "on: [pull_request]\njobs:\n  scope:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hello\n"
        "  tests:\n    if: ${{ ! contains(needs.scope.outputs.suites, 'integration') }}\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: pytest\n"
    )
    proposed = plan.propose(tmp_path)
    assert proposed["proposal"]["suites"] == {"tests": {"jobs": ["tests"], "stages": ["pr", "full"]}}
    assert any("negated suite condition" in note for note in proposed["notes"])
    assert not any("path-based" in note for note in proposed["notes"])


@pytest.mark.spec("PLAN-VERDICT-2", "PLAN-VERDICT-3")
def test_the_gate_accepts_declared_skips_covered_siblings_and_targeted_exemptions() -> None:
    suites = {
        "browser": {
            "jobs": ["lane-1", "lane-2", "coverage"],
            "stages": ["full"],
            "skippable": ["lane-2"],
            "exemptWhenTargeted": ["coverage"],
        },
        "unit": {"jobs": ["unit", "unit-extra"], "stages": ["pr", "full"]},
    }
    ci = CiConfig(config(suites=suites, areas={}, areaRules=[]))
    ok, skipped, failed = {"result": "success"}, {"result": "skipped"}, {"result": "failure"}

    def gate(selected: list[str], *, targeted: bool = False, **jobs: dict[str, Any]) -> None:
        wired = {job: skipped for job in ("lane-1", "lane-2", "coverage", "unit", "unit-extra")}
        scope = {"suites": json.dumps(selected), "targeted": "true" if targeted else "false"}
        aggregate({"scope": {"result": "success", "outputs": scope}, **wired, **jobs}, ci)

    gate(["browser"], **{"lane-1": ok, "coverage": ok})  # lane-2 may skip
    with pytest.raises(BlockedError, match="did not succeed: lane-2"):
        gate(["browser"], **{"lane-1": ok, "lane-2": {"result": "cancelled"}, "coverage": ok})
    with pytest.raises(BlockedError, match="did not succeed: coverage"):
        gate(["browser"], **{"lane-1": ok})
    gate(["browser"], targeted=True, **{"lane-1": ok, "coverage": failed})  # not required on a targeted run
    with pytest.raises(BlockedError, match="did not succeed: unit-extra"):
        gate(["unit"], unit=ok)
    covering = {"result": "success", "outputs": {"verdicts": json.dumps({"unit": "pass"})}}
    gate(["unit"], unit=covering)  # a sibling's verdict covers the suite, so unit-extra may skip
    with pytest.raises(BlockedError, match="unit reports fail for suite unit"):
        gate(
            ["unit"],
            unit={"result": "success", "outputs": {"verdicts": json.dumps({"unit": "fail"})}},
            **{"unit-extra": ok},
        )

"""Spec proofs strengthened for the migration review: spec-check markers past regular-expression literals, the
full-failure reporter that cannot report, and the Assistant's learnings triage proposals."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
import yaml
from test_ci import REPO, failure_gh
from test_spec_m4 import DISPATCH, LEAD, LEAD_SPECS, SPEC_AUTHORING, says

from conftest import ROOT, VERSION, run_git
from delivery import ci as splice_ci
from delivery import specs
from test_specs import python_test

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.spec("CHECK-MARK-1", "CHECK-MARK-2", "CHECK-MARK-3")
def test_a_marker_inside_a_regular_expression_literal_is_unread_and_later_titles_still_count() -> None:
    script = "web/src/outcome.test.ts"
    text = """expect(text).toMatch(/it("[spec:FAKE-1]")/);
const pattern = /[spec:FAKE-2]/g;
describe("[spec:RPT-EXAMPLE-2] outcomes", () => {
  it("[spec:RPT-EXAMPLE-3] reports", () => expect(pattern.test(report(event))).toBe(false));
});
"""
    files = {script: text, "tests/test_outcome.py": python_test("RPT-EXAMPLE-1")}
    assert specs.test_markers(files) == {
        "RPT-EXAMPLE-1": {"tests/test_outcome.py"},
        "RPT-EXAMPLE-2": {script},
        "RPT-EXAMPLE-3": {script},
    }
    assert specs.unread_test_markers(files) == [
        f"{script}:{line}: unread [spec: text (not a literal test-title marker)" for line in (1, 2)
    ]
    with pytest.raises(specs.SpecError, match="literal strings"):
        specs.test_markers({"tests/test_outcome.py": python_test("RPT-1").replace("'RPT-1'", "PREFIX + '-1'")})


@pytest.fixture
def reporter(repo: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The sample repository with an installed config as the working directory, as the Report job checks it out."""
    directory = repo / ".splice"
    directory.mkdir(parents=True)
    (directory / "config.json").write_text(json.dumps({"schemaVersion": 1, "spliceVersion": VERSION}))
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "kit")
    run_git(repo, "push", "-q", "origin", "main")
    monkeypatch.chdir(repo)
    for name in ("GITHUB_EVENT_PATH", "GITHUB_EVENT_NAME", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    return repo


@pytest.mark.parametrize("refused", ["/issues", "/comments"])
@pytest.mark.spec("QUEUE-REPORT-1")
def test_a_full_failure_reporter_that_cannot_report_fails_its_run(
    reporter: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path, refused: str
) -> None:
    open_issue = {"number": 8, "html_url": f"https://github.com/{REPO}/issues/8"}
    gh, _, head = failure_gh(reporter, issues=[open_issue] if refused == "/comments" else [])
    gh.fail_posts = {refused}
    monkeypatch.setattr(splice_ci, "Gh", lambda _repo: gh)
    monkeypatch.setattr(splice_ci, "repository", lambda: REPO)
    assert splice_ci.main(["full-failure", "--ref", head, "--run", "7", "--attempt", "1"]) == 2
    out = capsys.readouterr().out
    assert "::error title=Full CI run 7 failed and was not reported::" in out and "HTTP 403" in out
    assert set(json.loads(out.splitlines()[-1])) == {"blocked"} and gh.writes(refused) == []
    assert "Full CI run 7 failed and was not reported" in (tmp_path / "summary.md").read_text()
    # The reusable workflow runs the reporter as a plain step, so its nonzero exit fails the Report job and the run.
    workflow = yaml.safe_load((ROOT / "kit/.github/workflows/splice-full-failure.yml").read_text())
    (job,) = [job for job in workflow["jobs"].values() if any(s.get("id") == "report" for s in job["steps"])]
    (step,) = [step for step in job["steps"] if step.get("id") == "report"]
    assert "ci full-failure" in step["run"] and "||" not in step["run"] and ";" not in step["run"]
    assert "continue-on-error" not in job and "continue-on-error" not in step


@pytest.mark.spec("LEARN-TRIAGE-1")
def test_the_assistant_cites_evidence_and_uncertainty_for_each_proposed_fix() -> None:
    says(
        (DISPATCH,),
        "For each proposed fix, cite the recorded evidence it rests on and state how certain it is (measured, "
        "observed once or suspected).",
        "Draft contracts only for the fixes the human chooses",
    )


@pytest.mark.spec("LEAD-CLOSE-4", "ASSIST-SUPERVISE-8", "SPEC-RUN-6")
def test_unnumbered_cleanup_guidance_and_conversion_gaps_reach_the_human() -> None:
    says(
        (SPEC_AUTHORING,),
        "Keep its Status line and status: add no requirement IDs, tests or implementation-status assessment.",
        "the independent read-only reviewer compares old and new meaning",
        "Any edit changing a behavior's meaning converts that feature to numbered requirements, "
        "one SHALL sentence each",
        "with named scenarios matched to existing tests by marking them",
        "It stays `implemented` only when every requirement has a passing marked test and its text mirrors the code",
        "otherwise it is `approved`",
        "A new feature still needs requirement IDs; a legacy document still needs structure conversion first",
    )
    says(
        (LEAD_SPECS,),
        '"verdict": "cleanup"',
        "adding no requirement IDs, tests or implementation-status assessment",
        "otherwise leave it `approved`",
    )
    says(
        (LEAD,),
        "The completion report names every formerly unnumbered feature converted and left `approved`, "
        "every requirement without a passing marked test and any code or spec misalignment found (or explicitly none)",
    )
    says(
        (DISPATCH,),
        "relay the named features, requirements without a passing marked test and any code or spec misalignment",
        "offer follow-up work bringing them to `implemented`, filing that contract only on the human's go",
    )

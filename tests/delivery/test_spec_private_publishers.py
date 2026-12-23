"""Every other publisher applies the publication check: workflows and tool commands, earlier content withheld by
source link, installer and upgrade output, approved setup previews, credentials and Git attribution
(docs/product-specs/factory/public-records.md, docs/technical-specs/factory/private-state.md)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_ci import HEAD, OLD, REPO, config, failure_gh, preview, promote_gh, release
from test_init_procedure import DOCTOR, PASSED, GitHub, installer, results
from test_install import doctor_checks, release_source
from test_learnings import COLLECTED, ENTRY, FakeSource, issue, learnings_comment
from test_spec_upgrade_integration import record_at

from conftest import VERSION, approved, preview_of, run_git
from delivery import ci, dependencies, digest, github_setup, install, interfaces, publication
from delivery import common as ci_common
from delivery import release as splice_release
from delivery.common import BlockedError
from delivery.learnings import SPLICE_OWNER

HOME_PATH = "/home/someone/work/app/notes.md"
ROUTE = "agent-host-session://lead/secret-chat"
TOKEN = "ghp_" + "A1b2C3d4" * 5
SETTINGS = digest.Digest("learnings-digest", COLLECTED, frozenset({"octo"}))


def lines(output: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


# Workflows and tool commands ------------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-OUT-1")
def test_release_notes_whose_mapping_names_a_workstation_path_create_no_release() -> None:
    gh = promote_gh([release("v0.1.0", OLD), preview("v0.2.0-preview.1", HEAD)])
    record_at(gh, OLD, [])
    mapping = {"old": "skill splice-old", "new": "skill splice-new", "adaptation": f"See {HOME_PATH}."}
    record_at(gh, HEAD, [mapping])
    with pytest.raises(BlockedError) as refused:
        ci.promote(gh, config(), "v0.2.0-preview.1", "minor", 11)
    assert "changes[0].adaptation (local-path)" in str(refused.value) and HOME_PATH not in str(refused.value)
    assert gh.posted == []  # neither the tag nor the release
    # The spec check reports the mapping when a delivery records it, long before a release.
    files = {
        interfaces.MANIFEST: json.dumps({"name": "splice"}),
        interfaces.RECORD: json.dumps({"schema": 1, "changes": [mapping]}),
    }
    added, errors = interfaces.check(files, {**files, interfaces.RECORD: json.dumps({"schema": 1, "changes": []})})
    assert any("adaptation fails the publication check (local-path)" in error for error in errors)
    assert not any(HOME_PATH in error for error in errors) and added == []  # the spec check never prints it


@pytest.mark.spec("PRIV-OUT-1", "PRIV-OUT-2")
def test_generated_release_notes_withhold_a_copied_title_by_its_pull_request() -> None:
    gh = promote_gh([release("v0.1.0", OLD), preview("v0.2.0-preview.1", HEAD)])
    record_at(gh, OLD, [])
    record_at(gh, HEAD, [])
    pull = f"https://github.com/{REPO}/pull/9"
    generated = f"## What's Changed\n* Fix {HOME_PATH} by @octo in {pull}\n* Add docs by @octo in {pull}0\n"
    original = gh._write
    gh._write = lambda path, data: {"body": generated} if path.endswith("/generate-notes") else original(path, data)
    ci.promote(gh, config(), "v0.2.0-preview.1", "minor", 11)
    (published,) = gh.writes("/releases")
    assert published["generate_release_notes"] is False and HOME_PATH not in published["body"]
    assert f"* `withheld:local-path` ([source]({pull}))" in published["body"] and "Add docs" in published["body"]


@pytest.mark.spec("PRIV-OUT-1")
def test_workflow_outputs_and_github_setup_requests_are_checked_before_they_are_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outputs = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    with pytest.raises(publication.UnsafeContent, match=r"outputs.suites \(local-path\)"):
        ci._output({"suites": f'["{HOME_PATH}"]'})
    assert not outputs.exists()
    sent: list[Any] = []
    monkeypatch.setattr(github_setup.subprocess, "run", lambda *args, **_kwargs: sent.append(args))
    with pytest.raises(github_setup.SetupError, match=r"request.args\[3\] \(local-path\)") as refused:
        github_setup.gh("label", "create", "x", HOME_PATH)
    assert sent == [] and HOME_PATH not in str(refused.value)
    monkeypatch.setattr(ci_common.subprocess, "run", lambda *args, **_kwargs: sent.append(args))
    with pytest.raises(BlockedError, match=r"request.data.labels\[0\] \(chat-route\)"):
        ci_common.Gh(REPO).api(f"repos/{REPO}/issues", {"title": "Digest", "labels": [ROUTE]})
    assert sent == []
    # An earlier recorded mapping edited away is named by its index, never by its text.
    mapping = {"old": HOME_PATH, "new": "x", "adaptation": "y"}
    before = {
        interfaces.MANIFEST: json.dumps({"name": "splice"}),
        interfaces.RECORD: json.dumps({"schema": 1, "changes": [mapping]}),
    }
    after = {**before, interfaces.RECORD: json.dumps({"schema": 1, "changes": []})}
    _added, errors = interfaces.check(after, before)
    assert any("recorded mapping 0 (changes[0])" in error for error in errors)
    assert not any(HOME_PATH in error for error in errors)


@pytest.fixture
def kit(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The sample repository with an installed config, as the working directory, outside GitHub Actions."""
    (repo / ".splice").mkdir()
    config = {"schemaVersion": 1, "spliceVersion": VERSION, "ci": {"suites": {"checks": ["test"]}}}
    (repo / ".splice/config.json").write_text(json.dumps(config))
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-qm", "kit")
    run_git(repo, "push", "-q", "origin", "main")
    monkeypatch.chdir(repo)
    for name in ("GITHUB_STEP_SUMMARY", "GITHUB_EVENT_PATH", "GITHUB_EVENT_NAME", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(name, raising=False)
    return repo


@pytest.mark.spec("PRIV-OUT-1", "PUBCHECK-4")
def test_a_full_run_failure_contract_withholds_a_copied_name_by_its_run(kit: Path) -> None:
    gh, _base, head = failure_gh(kit)
    jobs = gh.routes[f"repos/{REPO}/actions/runs/7/attempts/1/jobs"]["jobs"]
    jobs.append({"name": f"validate / Tests in {HOME_PATH}", "conclusion": "failure"})
    ci.full_failure(gh, ci.CiConfig(ci.load_config(kit)), head, 7, 1)
    (issue_body,) = [data["body"] for path, data in gh.posted if path.endswith("/issues")]
    assert HOME_PATH not in issue_body and "/work/app" not in issue_body
    assert f"`withheld:local-path` ([source](https://github.com/{REPO}/actions/runs/7))" in issue_body


@pytest.mark.spec("PRIV-OUT-1")
def test_annotations_step_summaries_and_tool_output_never_echo_a_refused_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    ci.annotate("error", "Promote failed", f"cannot read {HOME_PATH} via {ROUTE}")
    shown = capsys.readouterr().out + summary.read_text()
    assert HOME_PATH not in shown and ROUTE not in shown
    assert "withheld:local-path" in shown and "withheld:chat-route" in shown
    # A command result keeps its useful parts; one failing value is refused by field and category only.
    assert publication.safe_result({"state": "created", "issue": f"https://github.com/{REPO}/issues/4"}) == {
        "state": "created",
        "issue": f"https://github.com/{REPO}/issues/4",
    }
    refused = publication.safe_result({"state": "blocked", "reason": f"see {HOME_PATH}"})
    assert refused == {
        "ok": False,
        "refusal": "unsafe-content",
        "findings": [{"field": "reason", "category": "local-path"}],
    }


@pytest.mark.spec("PRIV-OUT-1")
def test_dependency_lookup_failing_the_check_is_refused_before_the_dashboard_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    writes: list[str] = []

    class Source:
        repo = REPO

        def _pages(self, _path: str) -> list[dict[str, Any]]:
            return []

        def create_issue(self, *_args: Any) -> dict[str, Any]:
            writes.append("create")
            return {"html_url": "x", "number": 1}

    class Context:
        settings = type("S", (), {"repository": REPO, "default_branch": "main"})()

    monkeypatch.setattr(dependencies.lifecycle, "cli_context", lambda *_args: Context())
    monkeypatch.setattr(dependencies.lifecycle, "assistant_checkout", lambda _ctx: None)
    monkeypatch.setattr(dependencies, "GitHubSource", lambda _gh: Source())
    monkeypatch.setattr(dependencies, "lookup", lambda *_args: {})
    line = f"- `left-pad`: `1.0.0` -> `1.1.0` (minor; `{HOME_PATH}`)"
    monkeypatch.setattr(dependencies, "updates", lambda *_args: ({}, [line]))
    monkeypatch.setattr(dependencies.release, "repository", lambda: "agdelarue/splice")
    assert dependencies.main(["--renovate-log", str(tmp_path / "log")]) == 1
    out = capsys.readouterr().out
    assert writes == [] and HOME_PATH not in out
    assert json.loads(out)["error"].startswith("unsafe-content") and "notification (local-path)" in out


# Earlier content withheld, not republished ---------------------------------------------------------------------------


def completed(*comments: Any, number: int = 1) -> FakeSource:
    return FakeSource(issues=[issue(number)], comments_by_issue={number: list(comments)})


def source_link(comment: Any) -> str:
    return str(comment.url)


@pytest.mark.spec("PRIV-OUT-2", "PUBCHECK-4")
def test_a_reviewed_entry_failing_the_check_is_withheld_by_its_source_and_stays_unresolved() -> None:
    project = {**ENTRY, "evidence": HOME_PATH}
    core = {**ENTRY, "what": "Lead quoted a path", "evidence": HOME_PATH, "fix_owner": SPLICE_OWNER}
    comment = learnings_comment(1, [project, core])
    source = completed(comment)
    result = digest.digest(source, SETTINGS)
    (body,) = [item["body"] for item in source.issues if item["number"] == 2]
    placeholder = f"`withheld:local-path` ([source]({source_link(comment)}))"
    assert f"- #1: {placeholder}" in body and f"- #1 SPLICE entry 1: {placeholder}. **Not yet reported**." in body
    assert HOME_PATH not in body and ENTRY["what"] not in body
    assert result["state"] == "created" and ("add", 1, COLLECTED) in source.writes
    # The SPLICE entry stays unresolved: the next digest carries it again by its source.
    source.issues.append(issue(3))
    again = digest.digest(source, SETTINGS)
    assert again["state"] == "updated"
    (body,) = [item["body"] for item in source.issues if item["number"] == 2]
    assert f"- #1 SPLICE entry 1: {placeholder}. **Not yet reported**." in body


@pytest.mark.spec("PRIV-OUT-2")
def test_an_unreviewed_legacy_entry_quoting_a_human_reply_is_withheld_unreviewed() -> None:
    quoted = {**ENTRY, "what": 'The human replied "go ahead, but only on Tuesdays"'}
    comment = learnings_comment(1, [quoted], reviewed=False)
    assert publication.findings(quoted, publication.local_facts()) == []  # it passes every engine category
    source = completed(comment)
    digest.digest(source, SETTINGS)
    (body,) = [item["body"] for item in source.issues if item["number"] == 2]
    assert f"`withheld:unreviewed` ([source]({source_link(comment)}))" in body and "Tuesdays" not in body


@pytest.mark.spec("PRIV-OUT-2")
def test_issues_are_collected_only_after_the_published_digest_reads_back() -> None:
    source = completed(learnings_comment(1, [ENTRY]))
    source.issue_body = lambda _number: "edited by someone else"  # type: ignore[method-assign]
    with pytest.raises(digest.DigestError, match="did not read back"):
        digest.digest(source, SETTINGS)
    assert not [write for write in source.writes if write[0] == "add"]
    # A dry run renders the same placeholders and writes nothing.
    held = completed(learnings_comment(1, [{**ENTRY, "what": ROUTE}]))
    preview_body = digest.digest(held, SETTINGS, dry_run=True)["body"]
    assert "`withheld:chat-route`" in preview_body and ROUTE not in preview_body and held.writes == []


@pytest.mark.spec("PUBCHECK-4")
def test_a_digest_entry_holding_a_chat_route_shows_only_its_placeholder() -> None:
    comment = learnings_comment(1, [{**ENTRY, "what": f"Asked in {ROUTE}"}])
    source = completed(comment)
    digest.digest(source, SETTINGS)
    (body,) = [item["body"] for item in source.issues if item["number"] == 2]
    assert f"- #1: `withheld:chat-route` ([source]({source_link(comment)}))" in body
    assert ROUTE not in body and "Asked in" not in body and ENTRY["evidence"] not in body


# Installer, setup, doctor and upgrade output -------------------------------------------------------------------------


def install_files(repo: Path) -> None:
    keys = ["--status-prefix", "splice/delivery", "--issue-binding-key", "splice-issue"]
    assert approved(install.install_main, ["--target", str(repo), "--commit", "c" * 40, "--apply", *keys]) == 0


@pytest.mark.spec("PRIV-OUT-3")
def test_setup_and_doctor_under_the_home_directory_print_repository_relative_paths_only(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HOME", str(repo.parent))
    install_files(repo)
    assert approved(install.setup_main, ["--target", str(repo), "--apply"]) == 0
    hooks = repo / ".git/hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "post-checkout").write_text("#!/bin/sh\ngit worktree prune\n")
    output = capsys.readouterr().out
    checks = doctor_checks(repo, capsys, monkeypatch)
    shown = output + json.dumps(checks)
    assert str(repo) not in shown and str(repo.parent) not in shown
    assert publication.findings(lines(output), publication.local_facts(str(repo))) == []
    assert any(line.get("path") == ".github/workflows/pr-merge.yml" for line in lines(output))


@pytest.mark.spec("PRIV-OUT-3")
def test_installer_diagnostics_quote_command_output_only_through_the_releases_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = installer(monkeypatch)
    missing = tmp_path / "someone" / "private-project"
    assert module.main(["--target", str(missing)]) == 1
    out = capsys.readouterr().out
    assert str(missing) not in out and "details withheld" in out


@pytest.mark.spec("PRIV-OUT-3")
def test_a_rejected_installer_version_is_not_echoed(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(splice_release.SOURCE, str(source))
    GitHub(tmp_path, monkeypatch)
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo), "--version", HOME_PATH]) == 1
    out = capsys.readouterr().out
    assert "✗ 1.4" in out and HOME_PATH not in out


@pytest.mark.spec("PRIV-OUT-3")
def test_the_installer_checks_its_setup_pull_request_text_before_pushing(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = installer(monkeypatch)
    install_files(repo)
    init = module.Init(root=repo, args=None, state={"version": "1.2.3", "commit": "c" * 40})
    body = module.pr_body(init)
    assert module.publication_problem(init, {"title": "Install SPLICE 1.2.3", "body": body}) is None
    assert str(repo) not in body and ".splice/config.json" in body
    problem = module.publication_problem(init, {"title": "x", "body": f"Installed from {repo}/kit"})
    assert problem is not None and "body (local-path)" in problem and str(repo) not in problem


# Approved previews ---------------------------------------------------------------------------------------------------


def previewed(main: Any, argv: list[str], capsys: pytest.CaptureFixture[str]) -> str:
    assert main(argv) == 0
    digest_value = preview_of(capsys.readouterr().out)
    assert digest_value is not None
    return digest_value


@pytest.mark.spec("PRIV-SETUP-1")
def test_a_late_configuration_change_after_approval_stops_with_a_new_preview(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    capsys.readouterr()
    args = ["--target", str(repo)]
    shown = previewed(install.setup_main, args, capsys)
    config = repo / ".splice/config.json"
    data = json.loads(config.read_text())
    data["ci"]["runsOn"] = "self-hosted"
    config.write_text(json.dumps(data, indent=2) + "\n")
    assert install.setup_main([*args, "--apply", "--preview", shown]) == 1
    output = lines(capsys.readouterr().out)
    summary = output[-1]
    assert summary["refusal"] == "preview-stale" and summary["preview"] != shown
    assert summary["summary"] == "preview (rerun with --apply)"
    assert not (repo / ".github/workflows/pr-merge.yml").exists() and not any(line["applied"] for line in output[:-1])
    # Approving the new preview applies it.
    assert install.setup_main([*args, "--apply", "--preview", summary["preview"]]) == 0
    assert "self-hosted" in (repo / ".github/workflows/pr-merge.yml").read_text()


@pytest.mark.spec("PRIV-SETUP-1")
def test_a_resumed_setup_writes_only_the_remaining_approved_steps(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    capsys.readouterr()
    args = ["--target", str(repo)]
    shown = previewed(install.setup_main, args, capsys)
    # Interrupted after its first approved step: one seeded file written with the approved bytes.
    root = install.check_target(repo)
    values = install.config_values(root, branch=None, test_command=None, profiles=None)
    config = json.loads((repo / ".splice/config.json").read_text())
    values.update(SPLICE_VERSION=str(config["spliceVersion"]), SPLICE_COMMIT=str(config.get("spliceCommit") or ""))
    first = next(
        action
        for action in install.setup_actions(root, install.templates_of(root), values)
        if action["action"] == "create"
    )
    install.apply_files(root, [first])
    written = repo / first["path"]
    stamp = written.stat().st_mtime_ns
    assert install.setup_main([*args, "--apply", "--preview", shown]) == 0
    output = lines(capsys.readouterr().out)
    assert output[-1]["summary"] == "applied"
    assert written.stat().st_mtime_ns == stamp and written.read_text() == first["content"]
    assert (repo / ".github/workflows/pr-merge.yml").is_file()


@pytest.mark.spec("PRIV-SETUP-1")
def test_a_deletion_or_overwrite_the_preview_did_not_show_is_never_applied(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    capsys.readouterr()
    args = ["--target", str(repo), "--commit", "d" * 40]
    shown = previewed(install.install_main, args, capsys)
    late = repo / ".github/skills/splice-cli/late-notes.md"
    late.write_text("mine\n")  # a late file the release would remove as not part of it
    assert install.install_main([*args, "--apply", "--preview", shown]) == 1
    assert lines(capsys.readouterr().out)[-1]["refusal"] == "preview-stale" and late.read_text() == "mine\n"
    late.unlink()
    skill = repo / ".github/skills/splice-cli/SKILL.md"
    original = skill.read_text()
    skill.write_text(original + "my edit\n")  # an overwrite of bytes the preview did not show
    assert install.install_main([*args, "--apply", "--preview", shown]) == 1
    assert skill.read_text() == original + "my edit\n"
    skill.write_text(original)
    # A recorded preview edited after the approval no longer has the approved digest, so it authorizes nothing.
    stored = install.previews_folder(repo) / f"{shown.removeprefix('sha256:')}.json"
    text = stored.read_text()
    stored.write_text(text.replace('"after": null', '"after": "0"', 1) if '"after": null' in text else "{}")
    assert install.install_main([*args, "--apply", "--preview", shown]) == 1
    stored.write_text(text)
    assert install.install_main([*args, "--apply", "--preview", shown]) == 0


@pytest.mark.spec("PRIV-SETUP-1", "UPGRADE-GUIDE-5")
def test_an_upgrade_applies_only_the_previewed_release_and_checkout(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-qm", "SPLICE")
    source, sha = release_source(tmp_path)
    monkeypatch.setenv(splice_release.SOURCE, str(source))
    version = json.loads((source / "kit/.github/skills/splice-cli/version.json").read_text())["version"]
    args = [version, "--target", str(repo)]
    assert install.upgrade_main([*args, "--apply"]) == 1  # no approved preview: nothing is written
    stale = lines(capsys.readouterr().out)[-1]
    assert stale["refusal"] == "preview-stale" and stale["spliceCommit"] == sha
    shown = previewed(install.upgrade_main, args, capsys)
    (repo / ".splice/config.json").write_text((repo / ".splice/config.json").read_text().replace("splice-issue", "x"))
    assert install.upgrade_main([*args, "--apply", "--preview", shown]) == 1
    assert lines(capsys.readouterr().out)[-1]["refusal"] == "preview-stale"
    run_git(repo, "checkout", "--", ".splice/config.json")
    # Interrupted after writing part of the approved release: the same approval resumes it.
    capsys.readouterr()
    real = subprocess.run

    def interrupted(command: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if "install" in command and "--apply" in command:
            (repo / ".splice/config.json").write_text((repo / ".splice/config.json").read_text().replace("c" * 40, sha))
            raise subprocess.TimeoutExpired(command, 600)
        return real(command, *args, **kwargs)

    monkeypatch.setattr(install.subprocess, "run", interrupted)
    with pytest.raises(subprocess.TimeoutExpired):
        install.upgrade_main([*args, "--apply", "--preview", shown])
    monkeypatch.setattr(install.subprocess, "run", real)
    assert install.upgrade_main([*args, "--apply", "--preview", shown]) == 0
    assert json.loads((repo / ".splice/config.json").read_text())["spliceCommit"] == sha


@pytest.mark.spec("PRIV-SETUP-1")
def test_the_installer_publishes_only_the_approved_setup_branch_and_keeps_late_changes(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv(splice_release.SOURCE, str(source))
    github = GitHub(tmp_path, monkeypatch)
    module = installer(monkeypatch)
    assert module.main(["--target", str(repo), "--no-profiles"]) == 2
    capsys.readouterr()
    # A late, unstaged change after the summary: approval does not cover it, so nothing is pushed and it stays.
    (repo / "notes.txt").write_text("my private notes\n")
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 1
    out = capsys.readouterr().out
    assert any(line.startswith("? 2.6") for line in results(out, "2.6"))
    assert run_git(repo, "ls-remote", "origin", "splice/setup") == "" and github.state["pr"]["state"] is None
    assert (repo / "notes.txt").read_text() == "my private notes\n"
    # A late commit on the setup branch is not the summarized content either: a new summary is shown.
    (repo / "notes.txt").unlink()
    (repo / "extra.txt").write_text("late\n")
    run_git(repo, "add", "extra.txt")
    run_git(repo, "commit", "-qm", "late")
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 2
    assert run_git(repo, "ls-remote", "origin", "splice/setup") == ""
    # Approving the new summary submits and merges exactly that content.
    approved_head = run_git(repo, "rev-parse", "HEAD")
    github.update(checks=[PASSED])
    module = installer(monkeypatch, doctor=DOCTOR)
    assert module.main(["--target", str(repo), "--continue", "--approve"]) == 0
    (merge,) = [call for call in github.state["calls"] if call[:2] == ["pr", "merge"]]
    assert merge[merge.index("--match-head-commit") + 1] == approved_head


# Credentials and Git attribution -------------------------------------------------------------------------------------


@pytest.mark.spec("PRIV-SETUP-3")
def test_doctor_names_a_remote_embedding_a_token_without_printing_it(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    url = f"https://{TOKEN}@github.com/octo/app.git"
    run_git(repo, "remote", "set-url", "origin", url)
    run_git(repo, "remote", "add", "mirror", "ssh://git@github.com/octo/app.git")
    capsys.readouterr()
    check = doctor_checks(repo, capsys, monkeypatch)["remote-credentials"]
    assert check["ok"] is False and "remote origin embeds a credential" in str(check["detail"])
    assert "mirror" not in str(check["detail"]) and TOKEN not in json.dumps(check) and url not in json.dumps(check)
    # SPLICE's own fetches name SPLICE's repository plainly and sign in through gh's credential helper.
    monkeypatch.delenv(splice_release.SOURCE, raising=False)
    assert splice_release.source_url("agdelarue/splice") == "https://github.com/agdelarue/splice.git"
    assert splice_release.fetch_auth("https://github.com/agdelarue/splice.git")[-1].endswith("!gh auth git-credential")


def doctor_output(repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> str:
    """Doctor's printed lines with `gh` unavailable."""
    real = subprocess.run

    def gh_offline(command: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if command[0] == "gh":
            return subprocess.CompletedProcess(command, 1, "", "")
        return real(command, *args, **kwargs)

    monkeypatch.setattr(install.subprocess, "run", gh_offline)
    install.doctor(repo)
    return capsys.readouterr().out


@pytest.mark.spec("PRIV-SETUP-4")
def test_doctor_reports_a_personal_author_address_without_printing_or_changing_it(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    install_files(repo)
    run_git(repo, "config", "user.email", "jane.doe@example.org")
    global_config = Path(repo.parent / "gitconfig")
    global_config.write_text("[user]\n\temail = jane.doe@example.org\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(global_config))
    before = (repo / ".git/config").read_text(), global_config.read_text()
    capsys.readouterr()
    output = doctor_output(repo, capsys, monkeypatch)
    (attribution,) = [line for line in lines(output) if line.get("recommendation") == "git-attribution"]
    assert attribution["enabled"] is False and "is not a GitHub no-reply address" in attribution["detail"]
    assert "git config user.email ID+LOGIN@users.noreply.github.com" in attribution["detail"]
    assert "jane.doe" not in output and before == ((repo / ".git/config").read_text(), global_config.read_text())
    run_git(repo, "config", "user.email", "1+jane@users.noreply.github.com")
    assert install.attribution(repo)[0] is True


@pytest.mark.spec("PRIV-SETUP-5")
def test_privacy_guidance_labels_edit_history_and_sent_notifications_as_platform_limits() -> None:
    guidance = install.privacy_guidance()["safeguards"]
    kinds = {item["safeguard"]: item["kind"] for item in guidance}
    assert {item["kind"] for item in guidance} == {"engine control", "human review", "platform limit"}
    edits = [text for text in kinds if "edit history" in text]
    sent = [text for text in kinds if "notifications" in text and "already sent" in text]
    assert edits and sent and all(kinds[text] == "platform limit" for text in edits + sent)
    assert kinds[next(text for text in kinds if text.startswith("the publication check"))] == "engine control"
    assert kinds[next(text for text in kinds if text.startswith("agents and you review"))] == "human review"

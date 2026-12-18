from __future__ import annotations

import copy
import json
import subprocess
from typing import Any

import pytest
from test_ci import (
    BASE,
    HEAD,
    OLD,
    REPO,
    RUNS,
    FakeGh,
    config,
    full_run,
    preview,
    promote_gh,
    release,
    reusable,
    validated,
    workflow,
)

from delivery import ci, common, install
from delivery import release_ready as ready
from delivery.common import DEFAULTS, BlockedError
from delivery.github import Settings

PREVIEW = "v0.1.0-preview.2"
ISSUES = f"repos/{REPO}/issues"
ISSUE = f"{ISSUES}/42"
SUBJECT = {"version": "v0.1.0", "preview": PREVIEW, "commit": HEAD, "run": 5}


def settings(authors: list[str] | None = None) -> Settings:
    data = copy.deepcopy(DEFAULTS)
    data["delivery"]["trustedAuthors"] = authors or []
    return Settings.from_config(data, REPO)


def notification(subject: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "number": 42,
        "body": ready.body(FakeGh(), subject or SUBJECT),
        "state": "open",
        "user": {"login": "github-actions[bot]", "type": "Bot"},
    }


def event(author: str = "octo", text: str = "/promote") -> dict[str, Any]:
    return {
        "action": "created",
        "sender": {"login": "not-the-author"},
        "issue": notification(),
        "comment": {
            "body": text,
            "user": {"login": author, "type": "User"},
            "html_url": f"https://github.com/{REPO}/issues/42#issuecomment-1",
        },
    }


def github() -> FakeGh:
    gh = promote_gh([preview(PREVIEW, HEAD)])
    gh.routes.update({ISSUES + "?state=all": [], ISSUE: notification()})
    return gh


@pytest.mark.spec("CI-APPROVED-1", "CI-APPROVED-2", "CI-APPROVED-3", "WF-APPROVED-1", "WF-APPROVED-6")
def test_first_qualifying_preview_opens_one_linked_notification_without_a_delivery() -> None:
    gh = github()
    assert ready.notify(gh, config(), 5) == {"state": "created", "issue": 42}
    (written,) = gh.writes("/issues")
    assert ready.identity(written["body"]) == SUBJECT
    for link in (
        f"https://github.com/{REPO}/releases/tag/{PREVIEW}",
        f"https://github.com/{REPO}/commit/{HEAD}",
        f"https://github.com/{REPO}/actions/runs/5",
        "exactly `/promote`",
    ):
        assert link in written["body"]
    assert set(written) == {"title", "body"}
    assert [path for path, _ in gh.posted] == [ISSUES]


@pytest.mark.spec("CI-APPROVED-1", "WF-APPROVED-1")
def test_newer_preview_updates_same_issue_and_repeated_or_older_events_never_downgrade() -> None:
    gh = github()
    old = {**SUBJECT, "preview": "v0.1.0-preview.1", "commit": OLD, "run": 4}
    gh.tags.append(preview(old["preview"], OLD, 4))
    gh.routes.update({f"{RUNS}/4": full_run(4, OLD), f"{RUNS}/4/jobs?filter=latest": validated()})
    gh.routes[ISSUES + "?state=all"] = [notification(old)]
    assert ready.notify(gh, config(), 5) == {"state": "updated", "issue": 42}
    assert ready.identity(gh.writes("/42")[0]["body"]) == SUBJECT
    gh.routes[ISSUES + "?state=all"] = [notification()]
    for run in (5, 4, 5):
        assert ready.notify(gh, config(), run) == {"state": "unchanged", "issue": 42}
    assert len(gh.posted) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"display_title": f"Targeted CI {HEAD}"},
        {"conclusion": "failure"},
        {"conclusion": "cancelled"},
        {"status": "in_progress"},
        {"repository": {"full_name": "other/repo"}},
    ],
)
@pytest.mark.spec("CI-APPROVED-1")
def test_nonqualifying_runs_neither_open_nor_supersede_notifications(change: dict[str, Any]) -> None:
    gh = github()
    gh.routes[f"{RUNS}/5"].update(change)
    assert ready.notify(gh, config(), 5)["state"] == "skipped"
    assert gh.posted == []


@pytest.mark.spec("CI-APPROVED-1")
def test_full_run_without_a_preview_and_failed_validation_jobs_do_not_notify() -> None:
    gh = github()
    gh.tags = []
    assert ready.notify(gh, config(), 5)["state"] == "skipped"
    gh.tags = [preview(PREVIEW, HEAD)]
    gh.routes[f"{RUNS}/5/jobs?filter=latest"] = validated(conclusion="failure")
    with pytest.raises(BlockedError, match="no preview qualifies yet"):
        ready.notify(gh, config(), 5)
    assert gh.posted == []


@pytest.mark.spec("CI-APPROVED-1", "WF-APPROVED-1")
def test_untargeted_dispatch_notifies_the_validated_candidate_not_the_dispatch_head() -> None:
    gh = github()
    gh.routes[f"{RUNS}/5"].update(event="workflow_dispatch", head_sha=OLD)
    assert ready.notify(gh, config(), 5)["state"] == "created"
    assert ready.identity(gh.writes("/issues")[0]["body"]) == SUBJECT


@pytest.mark.parametrize(
    "author,authors", [("octo", []), ("maintainer", ["maintainer"]), ("MAINTAINER", ["maintainer"])]
)
@pytest.mark.spec("CI-COMMENT-1", "CI-COMMENT-5", "CI-COMMENT-6", "WF-APPROVED-2", "WF-APPROVED-4", "WF-APPROVED-5")
def test_trusted_human_releases_the_named_commit_and_records_the_result_before_closing(
    author: str, authors: list[str]
) -> None:
    gh = github()
    request = event(author)
    result = ready.promote(gh, config(), settings(authors), request, 11)
    assert result["version"] == "v0.1.0" and result["commit"] == HEAD
    assert gh.writes("/git/tags")[0]["object"] == HEAD
    assert gh.writes("/releases") == [
        {"tag_name": "v0.1.0", "name": "v0.1.0", "generate_release_notes": False, "body": ""}
    ]
    comment = gh.writes("/comments")[0]["body"]
    for value in (author, request["comment"]["html_url"], PREVIEW, HEAD, "/tree/v0.1.0", "/releases/tag/v0.1.0"):
        assert value in comment
    assert gh.posted[-1] == (ISSUE, {"state": "closed", "state_reason": "completed"})
    assert gh.posted[-2][0] == ISSUE + "/comments"
    assert not any("rerun" in path or "dispatch" in path or "project" in path for path, _ in gh.posted)


@pytest.mark.parametrize(
    "text", ["/bless", "please /promote", "/promote now", " /promote", "/promote ", "/promote\n", "/PROMOTE"]
)
@pytest.mark.spec("WF-APPROVED-2")
def test_only_the_exact_whole_text_promote_is_a_request(text: str) -> None:
    gh = github()
    assert ready.promote(gh, config(), settings(), event(text=text), 11)["state"] == "ignored"
    assert gh.posted == [] and gh.calls == []


@pytest.mark.parametrize("other", ["ordinary", "pull_request", "closed", "edited", "forged", "human_authored"])
@pytest.mark.spec("WF-APPROVED-2")
def test_other_issues_pull_requests_and_noncreation_events_are_ignored(other: str) -> None:
    gh, request = github(), event()
    if other == "ordinary":
        request["issue"]["body"] = "Ordinary issue mentioning /promote"
    elif other == "pull_request":
        request["issue"]["pull_request"] = {}
    elif other == "closed":
        request["issue"]["state"] = "closed"
    elif other == "forged":
        request["issue"]["user"]["login"] = "stranger"
    elif other == "human_authored":
        request["issue"]["user"] = {"login": "octo", "type": "User"}
    else:
        request["action"] = "edited"
    assert ready.promote(gh, config(), settings(), request, 11)["state"] == "ignored"
    assert gh.posted == [] and gh.calls == []


@pytest.mark.parametrize("bot", [False, True])
@pytest.mark.spec("CI-COMMENT-2", "CI-COMMENT-4", "WF-APPROVED-2")
def test_untrusted_or_bot_comment_author_is_visibly_refused_even_when_sender_is_trusted(bot: bool) -> None:
    gh, request = github(), event("octo" if bot else "stranger")
    request["sender"]["login"] = "octo"
    if bot:
        request["comment"]["user"]["type"] = "Bot"
    with pytest.raises(BlockedError, match="not a trusted human"):
        ready.promote(gh, config(), settings(), request, 11)
    assert [path for path, _ in gh.posted] == [ISSUE + "/comments"]
    assert "not a trusted human" in gh.writes("/comments")[0]["body"]


@pytest.mark.parametrize("failure", ["qualification", "version", "stale", "identity"])
@pytest.mark.spec("CI-COMMENT-3", "CI-COMMENT-4", "WF-APPROVED-3", "WF-APPROVED-4")
def test_existing_promote_refusals_and_identity_mismatches_are_visible_and_leave_issue_open(failure: str) -> None:
    gh, request = github(), event()
    configuration = config()
    if failure == "qualification":
        gh.routes[f"{RUNS}/5/jobs?filter=latest"] = validated(conclusion="failure")
    elif failure == "version":
        configuration = config(versionFiles=[{"path": "plugin.json", "key": "version"}])
        gh.routes[f"repos/{REPO}/contents/plugin.json?ref={HEAD}"] = {"content": "eyJ2ZXJzaW9uIjogIjAuMC4wIn0="}
    elif failure == "stale":
        gh.tags.append(release("v0.2.0", OLD))
    else:
        request["issue"] = notification({**SUBJECT, "commit": BASE})
    with pytest.raises(BlockedError):
        ready.promote(gh, configuration, settings(), request, 11)
    assert [path for path, _ in gh.posted] == [ISSUE + "/comments"]
    reason = gh.writes("/comments")[0]["body"]
    assert "Release refused:" in reason
    if failure == "qualification":
        assert "no preview qualifies yet" in reason
    if failure == "version":
        assert "plugin" in reason and ci.issue_text("0.0.0") in reason


@pytest.mark.parametrize("race", ["new_tag", "updated_issue", "closed_issue", "last_read"])
@pytest.mark.spec("CI-COMMENT-3", "CI-COMMENT-4", "WF-APPROVED-3")
def test_superseded_request_never_releases_the_old_or_replacement_preview(race: str) -> None:
    gh = github()
    new = {**SUBJECT, "preview": "v0.1.0-preview.3", "commit": OLD, "run": 6}
    gh.routes.update({f"{RUNS}/6": full_run(6, OLD), f"{RUNS}/6/jobs?filter=latest": validated()})
    if race in {"new_tag", "last_read"}:
        if race == "new_tag":
            gh.tags.append(preview(new["preview"], OLD, 6))
        else:

            def releases(_page: int) -> list[Any]:
                gh.tags.append(preview(new["preview"], OLD, 6))
                return []

            gh.routes[f"repos/{REPO}/releases"] = releases
    elif race == "updated_issue":
        gh.routes[ISSUE] = notification(new)
    else:
        gh.routes[ISSUE] = {**notification(), "state": "closed"}
    with pytest.raises(BlockedError, match="changed|superseded"):
        ready.promote(gh, config(), settings(), event(), 11)
    assert [path for path, _ in gh.posted] == [ISSUE + "/comments"]


@pytest.mark.spec("CI-COMMENT-6", "WF-APPROVED-5")
def test_publication_or_success_comment_failure_never_closes_notification() -> None:
    for suffix in ("/releases", "/comments"):
        gh = github()
        gh.fail_posts.add(suffix)
        with pytest.raises(BlockedError, match="HTTP 403"):
            ready.promote(gh, config(), settings(), event(), 11)
        assert gh.writes("/42") == []


@pytest.mark.parametrize("refused", [False, True])
@pytest.mark.spec("CI-COMMENT-4", "CI-COMMENT-5", "CI-COMMENT-6", "WF-APPROVED-5")
def test_release_only_token_never_authenticates_issue_writes(refused: bool) -> None:
    issues, publisher = github(), github()
    publisher.fail_posts.update({"/comments", "/42"})
    issues.fail_posts.update({"/git/tags", "/git/refs", "/releases"})
    if refused:
        publisher.fail_posts.add("/releases")
        with pytest.raises(BlockedError, match="HTTP 403"):
            ready.promote(issues, config(), settings(), event(), 11, publisher=publisher)
        assert issues.writes("/comments") and not issues.writes("/42")
    else:
        assert ready.promote(issues, config(), settings(), event(), 11, publisher=publisher)["state"] == "promoted"
        assert issues.writes("/comments") and issues.writes("/42")
    assert all("/issues" not in path for path, _ in publisher.posted)
    assert all("/issues" in path for path, _ in issues.posted)


@pytest.mark.spec("CI-COMMENT-7", "WF-APPROVED-2", "WF-APPROVED-6", "WF-RUN-3")
def test_seeded_callers_and_reusables_keep_manual_promote_and_minimum_permissions() -> None:
    caller = workflow("preview-release-promote.yml")
    assert caller["on"] == {"issue_comment": {"types": ["created"]}}
    job = caller["jobs"]["promote"]
    assert "github.event.comment.body == '/promote'" in job["if"]
    assert job["permissions"] == {"contents": "write", "actions": "read", "issues": "write"}
    assert caller["concurrency"] == workflow("preview-release-manual-promote.yml")["concurrency"]
    manual = workflow("preview-release-manual-promote.yml")
    assert set(manual["on"]["workflow_dispatch"]["inputs"]) == {"preview", "bump"}
    assert manual["jobs"]["promote"]["uses"] == "./.github/workflows/splice-release-promote.yml"
    notify = workflow("preview-release-check.yml")["jobs"]["notify"]
    assert notify["permissions"] == {"contents": "read", "actions": "read", "issues": "write"}
    assert "conclusion == 'success'" in notify["if"]
    for name, permissions in (
        ("splice-release-ready.yml", notify["permissions"]),
        ("splice-promote.yml", job["permissions"]),
    ):
        data = reusable(name)
        assert data["permissions"] == permissions
        job = next(iter(data["jobs"].values()))
        checkout = job["steps"][0]["with"]
        assert checkout["ref"] == "${{ github.event.repository.default_branch }}"
        assert checkout["persist-credentials"] is False
        command = job["steps"][-1]["run"]
        assert "lead " not in command and "assistant " not in command
    assert install.WORKFLOWS / "preview-release-promote.yml" in install.SEEDED
    step_env = reusable("splice-promote.yml")["jobs"]["promote"]["steps"][-1]["env"]
    assert step_env == {"GH_TOKEN": "${{ github.token }}", "SPLICE_RELEASE_TOKEN": "${{ secrets.release_token }}"}


@pytest.mark.parametrize("action", ["release-ready", "promote"])
def test_ci_entry_points_use_the_configured_engine_and_report_refusals(
    action: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = github()
    monkeypatch.setattr(ci, "load_config", lambda **_: copy.deepcopy(DEFAULTS))
    monkeypatch.setattr(ci, "repository", lambda: REPO)
    monkeypatch.setattr(ci, "Gh", lambda _: gh)
    monkeypatch.setattr(ci, "_event", lambda: event())
    assert ci.main([action, "--run", "5"]) == 0
    assert json.loads(capsys.readouterr().out)["state"] in {"created", "promoted"}


def test_ci_promote_uses_the_release_client_only_for_publication(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    issues, publisher = github(), github()
    monkeypatch.setattr(ci, "load_config", lambda **_: copy.deepcopy(DEFAULTS))
    monkeypatch.setattr(ci, "repository", lambda: REPO)
    monkeypatch.setattr(ci, "_event", lambda: event())
    monkeypatch.setenv("SPLICE_RELEASE_TOKEN", "synthetic-release-only")
    clients: list[dict[str, Any]] = []

    def client(_repo: str, **kwargs: Any) -> FakeGh:
        clients.append(kwargs)
        return publisher if kwargs else issues

    monkeypatch.setattr(ci, "Gh", client)
    assert ci.main(["promote", "--run", "11"]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "promoted"
    assert clients == [{}, {"token": "synthetic-release-only"}]
    assert issues.writes("/comments") and not publisher.writes("/comments")
    assert publisher.writes("/releases") and not issues.writes("/releases")


def test_github_api_token_override_does_not_change_the_job_client_or_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GH_TOKEN", "synthetic-job-token")
    calls: list[dict[str, Any]] = []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(kwargs)
        return subprocess.CompletedProcess(args, 0, stdout="{}", stderr="")

    monkeypatch.setattr(common.subprocess, "run", run)
    common.Gh(REPO, token="synthetic-release-only").api("test")
    common.Gh(REPO).api("test")
    assert calls[0]["env"]["GH_TOKEN"] == "synthetic-release-only"
    assert calls[1]["env"] is None
    assert common.os.environ["GH_TOKEN"] == "synthetic-job-token"

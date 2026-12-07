"""Runner host outage: an unclaimed cancellation that only registered, offline self-hosted runners could serve keeps
the holder's slot, reruns the same run and reports the attempt once; `status` and `watch` report `ci-host-offline`.
Any other cancellation, including GitHub-hosted jobs no registered runner covers, releases as before."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING, Any

import pytest

from delivery import github
from delivery.github import GhClient, Runner, UnavailableError
from delivery.queue_step import OUTAGE_MARKER
from delivery_fakes import REPOSITORY, SETTINGS, SLOT_CONTEXT
from delivery_world import ASSISTANT_LINK, Lead, World

if TYPE_CHECKING:
    from delivery.github import Run
    from delivery_fakes import FakeGitHub

pytest_plugins = ["delivery_fixtures"]
LABELS = ("self-hosted", "ci-host")
RUNNER_FAILURE = SETTINGS.runner_failure_label
REWORK = {"proof", "queue", "complete", "resume", "start"}


def in_ci(world: World) -> set[int]:
    return world.gh.authorized_ci()


def lane(world: World, lead: Lead) -> str | None:
    return world.gh.issues[lead.issue].lane


def queued(world: World) -> list[Lead]:
    leads = []
    for index in range(2):
        lead = world.lead()
        assert lead.deliver(**{f"src__f{lead.issue}_py": f"{index}\n"})["ok"]
        leads.append(lead)
    return leads


def last_release(world: World, lead: Lead) -> dict[str, Any]:
    return next(r for r in reversed(world.gh.records(lead.issue)) if r["kind"] == "release")


def holder(world: World, lead: Lead) -> Run:
    return max((run for run in world.gh.run_list if run.pr == lead.pr), key=lambda run: run.id)


def runner_issues(world: World) -> list[int]:
    return [number for number, _body in world.gh.runner_failures()]


def reports(world: World, run: Run, attempt: int) -> int:
    marker = f"<!-- ci-host-offline run={run.id} attempt={attempt} -->"
    bodies = [item.body for item in world.gh.issues.values()]
    bodies += [comment.body for comments in world.gh.comments_by_issue.values() for comment in comments]
    return sum(marker in body for body in bodies)


def slot(world: World, lead: Lead) -> str:
    return world.gh.status_by_sha[world.gh.pulls[lead.pr].head_sha][SLOT_CONTEXT].state


def outage(world: World, *labels: str) -> tuple[Lead, Lead, Run]:
    """Two queued PRs; the first holds the slot when its only registered runner goes offline and GitHub cancels its
    run."""
    world.gh.runner_list.append(Runner(frozenset(LABELS), online=False))
    first, second = queued(world)
    world.step()
    run = world.gh.host_outage(first.pr, *(labels or LABELS))
    return first, second, run


@pytest.mark.spec("CI-LANE-7", "QUEUE-OUTAGE-1")
def test_an_unclaimed_cancellation_with_only_offline_runners_keeps_the_slot_reruns_and_reports(world: World) -> None:
    first, second, run = outage(world)
    outcome = world.step()
    rerun = holder(world, first)
    assert rerun.id == run.id and rerun.attempt == 2 and rerun.status == "queued"
    assert lane(world, first) == "Merging" and slot(world, first) == "pending" and not world.gh.pulls[first.pr].draft
    assert in_ci(world) == {first.pr} and world.gh.pulls[second.pr].draft and lane(world, second) == "Merging"
    assert not [r for r in world.gh.records(first.issue) if r["kind"] == "release"]
    (issue,) = runner_issues(world)
    assert OUTAGE_MARKER in world.gh.issues[issue].body and RUNNER_FAILURE in world.gh.issues[issue].labels
    assert world.gh.issues[issue].lane is None and reports(world, run, 1) == 1
    assert outcome["state"] == "ci" and outcome["holder"] == {"pr": first.pr, "run": run.id}
    assert outcome["waiting"] == {
        "code": "ci-host-offline",
        "labels": sorted(LABELS),
        "since": run.created_at,
        "run": run.url,
    }


def test_a_repeated_step_finds_the_rerun_and_report_already_present(world: World) -> None:
    first, _second, run = outage(world)
    world.step()
    writes = len(world.gh.log)
    for _ in range(3):
        outcome = world.step()
        assert outcome["waiting"]["code"] == "ci-host-offline" and not outcome["actions"]
    assert len(world.gh.log) == writes and holder(world, first).attempt == 2
    assert reports(world, run, 1) == 1 and len(runner_issues(world)) == 1 and in_ci(world) == {first.pr}


@pytest.mark.spec("CI-LANE-7", "QUEUE-OUTAGE-1")
def test_each_cancelled_attempt_comments_once_on_the_open_outage_issue(world: World) -> None:
    first, _second, run = outage(world)
    world.step()
    world.gh.host_outage(first.pr, *LABELS)  # the rerun waited too
    world.step()
    world.step()
    (issue,) = runner_issues(world)
    assert holder(world, first).attempt == 3 and reports(world, run, 1) == reports(world, run, 2) == 1
    assert len(world.gh.comments_by_issue[issue]) == 1
    assert world.step()["waiting"]["since"] == run.created_at  # the outage started with the first attempt's jobs


def test_an_open_outage_issue_gets_the_comment_before_any_other_runner_failure_issue(world: World) -> None:
    other = world.gh.add_issue("Runner refresh failed", "refresh", lane=None, labels={RUNNER_FAILURE})
    earlier = world.gh.add_issue("Runner host offline", f"{OUTAGE_MARKER}\nearlier", lane=None, labels={RUNNER_FAILURE})
    first, _second, run = outage(world)
    world.step()
    world.step()
    assert runner_issues(world) == [other, earlier] and holder(world, first).attempt == 2
    assert [reports(world, run, 1), len(world.gh.comments_by_issue[earlier])] == [1, 1]
    assert not world.gh.comments_by_issue[other]


def test_another_open_runner_failure_issue_alone_gets_the_comment(world: World) -> None:
    other = world.gh.add_issue("Runner refresh failed", "refresh", lane=None, labels={RUNNER_FAILURE})
    _first, _second, run = outage(world)
    world.step()
    assert runner_issues(world) == [other] and len(world.gh.comments_by_issue[other]) == 1
    assert reports(world, run, 1) == 1


def test_a_crash_after_the_report_reruns_on_the_next_step_without_a_second_report(world: World) -> None:
    first, _second, run = outage(world)
    world.gh.crash_after = 0
    with pytest.raises(UnavailableError, match="injected crash after create_issue"):
        world.step()
    assert holder(world, first).attempt == 1 and slot(world, first) == "pending"
    world.step()
    assert holder(world, first).attempt == 2 and reports(world, run, 1) == 1 and len(runner_issues(world)) == 1


@pytest.mark.parametrize(
    ("cause", "registered"),
    [
        ("claimed", [Runner(frozenset(LABELS), False)]),
        ("online", [Runner(frozenset(LABELS), False), Runner(frozenset(LABELS), True)]),
        ("online-superset", [Runner(frozenset({*LABELS, "x64"}), True)]),
        ("github-hosted", []),
        ("uncovered", [Runner(frozenset({"self-hosted", "gpu"}), False)]),
    ],
)
@pytest.mark.spec("QUEUE-OUTAGE-1")
def test_any_other_cancellation_still_releases(world: World, cause: str, registered: list[Runner]) -> None:
    first, second = queued(world)
    world.step()
    world.gh.runner_list = registered
    labels = ("ubuntu-latest",) if cause == "github-hosted" else LABELS
    world.gh.host_outage(first.pr, *labels, claimed=cause == "claimed")
    outcome = world.step()
    assert lane(world, first) == "Running" and last_release(world, first)["refusal"]["code"] == "ci-not-passed"
    assert holder(world, first).attempt == 1 and not runner_issues(world) and in_ci(world) == {second.pr}
    assert "waiting" not in outcome


def test_an_online_runner_with_other_labels_does_not_end_the_outage(world: World) -> None:
    world.gh.runner_list.append(Runner(frozenset({"self-hosted", "other"}), True))
    first, _second, _run = outage(world)
    world.step()
    assert lane(world, first) == "Merging" and holder(world, first).attempt == 2


@pytest.mark.parametrize("moment", ["at-cancellation", "while-rerun-waits"])
def test_a_pause_request_still_releases(world: World, moment: str) -> None:
    first, second, _run = outage(world)
    if moment == "while-rerun-waits":
        world.step()
    first.run("pause", "human pause", ASSISTANT_LINK)
    world.step()
    assert lane(world, first) == "Needs input" and last_release(world, first)["refusal"]["code"] == "pause-requested"
    assert holder(world, first).status == "completed" and in_ci(world) == {second.pr}


def test_the_host_returning_ends_the_report_and_the_rerun_merges(world: World) -> None:
    first, second, run = outage(world)
    world.step()
    world.gh.runner_back(run.id)
    outcome = world.step()
    assert "waiting" not in outcome and outcome["holder"] == {"pr": first.pr, "run": run.id}
    world.gh.finish(first.pr)
    world.step()
    assert lane(world, first) == "Completed" and in_ci(world) == {second.pr}


@pytest.mark.spec("CI-LANE-7")
def test_status_reports_ci_host_offline_and_offers_no_rework_command(world: World) -> None:
    first, _second, run = outage(world)
    assert first.run("status")["waiting"] is None  # cancelled, not yet decided by a step
    world.step()
    status = first.run("status")
    assert status["state"] == "Merging" and status["phase"] == "ci" and status["consistent"]
    assert status["waiting"] == {
        "code": "ci-host-offline",
        "labels": sorted(LABELS),
        "since": run.created_at,
        "run": run.url,
    }
    assert not REWORK & set(status["allowed_commands"])
    world.gh.runner_back(run.id)
    assert first.run("status")["waiting"] is None


@pytest.mark.spec("CI-LANE-7")
def test_watch_reports_ci_host_offline_and_offers_no_rework_command(world: World) -> None:
    world.on_poll = lambda _gh: None  # the host stays offline
    world.gh.runner_list.append(Runner(frozenset(LABELS), online=False))
    first, second = queued(world)
    world.step()
    run = world.gh.host_outage(first.pr, *LABELS)
    watched = first.cli("watch")
    assert watched["ok"] and watched["command"] == "watch" and watched["state"] == "Merging"
    assert watched["phase"] == "ci" and watched["waiting"]["code"] == "ci-host-offline"
    assert watched["waiting"]["labels"] == sorted(LABELS) and watched["waiting"]["since"] == run.created_at
    assert not REWORK & set(watched["allowed_commands"]) and "final_action" not in watched
    assert holder(world, first).attempt == 2 and reports(world, run, 1) == 1

    def host_returns(gh: FakeGitHub) -> None:
        if gh.run(run.id).status == "queued":
            gh.runner_back(run.id)
        gh.finish_active()

    world.on_poll = host_returns
    waiting = second.cli("watch")  # another PR's outage is queue waiting: this watch continues to its own merge
    assert waiting["state"] == "Completed" and "waiting" not in waiting and lane(world, first) == "Completed"


# The real GitHub client -----------------------------------------------------------------------------------------


def fake_gh(monkeypatch: pytest.MonkeyPatch, responses: dict[str, Any]) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []

    def run(args: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        path, method = args[2].removeprefix(f"repos/{REPOSITORY}/"), args[args.index("--method") + 1]
        calls.append((method, path))
        key = path.split("&per_page")[0].split("?per_page")[0]
        status, body = responses[key]
        code = 0 if status < 400 else 1
        return subprocess.CompletedProcess(args, code, f"HTTP/2.0 {status} X\n\n{json.dumps(body)}", "")

    monkeypatch.setattr(github.subprocess, "run", run)
    return calls


def test_gh_client_reads_jobs_runners_failure_issues_and_reruns(monkeypatch: pytest.MonkeyPatch) -> None:
    job = {"status": "completed", "created_at": "2026-11-09T00:00:00Z"}
    calls = fake_gh(
        monkeypatch,
        {
            "actions/runs/7/attempts/2/jobs": (
                200,
                {
                    "jobs": [
                        {**job, "name": "test", "conclusion": "cancelled", "runner_name": None, "labels": list(LABELS)},
                        {**job, "name": "scope", "conclusion": "success", "runner_name": "GitHub Actions 3"},
                    ]
                },
            ),
            "actions/runners": (
                200,
                {
                    "runners": [
                        {"status": "offline", "labels": [{"name": name} for name in LABELS]},
                        {"status": "online", "labels": [{"name": "self-hosted"}, {"name": "other"}]},
                    ]
                },
            ),
            f"issues?state=open&labels={RUNNER_FAILURE}": (
                200,
                [
                    {"number": 12, "body": OUTAGE_MARKER},
                    {"number": 11, "body": None},
                    {"number": 13, "pull_request": {}},
                ],
            ),
            "actions/runs/7/rerun": (201, {}),
            "issues": (201, {"number": 14}),
        },
    )
    client = GhClient(SETTINGS)
    unit, scope = client.jobs(7, 2)
    assert (unit.conclusion, unit.runner, unit.labels) == ("cancelled", "", frozenset(LABELS))
    assert (scope.runner, scope.labels) == ("GitHub Actions 3", frozenset())
    assert client.runners() == [
        Runner(frozenset(LABELS), False),
        Runner(frozenset({"self-hosted", "other"}), True),
    ]
    assert client.runner_failures() == [(11, ""), (12, OUTAGE_MARKER)]
    client.rerun(7)
    assert client.create_issue("title", "body", RUNNER_FAILURE) == 14
    assert ("POST", "actions/runs/7/rerun") in calls and ("POST", "issues") in calls


@pytest.mark.parametrize("status", [403, 404])
def test_runners_the_account_may_not_list_read_as_none_registered(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    fake_gh(monkeypatch, {"actions/runners": (status, {"message": "Resource not accessible"})})
    assert GhClient(SETTINGS).runners() == []


def test_gh_client_runs_carry_their_attempt() -> None:
    item = {
        "id": 7,
        "html_url": "u",
        "head_sha": "a" * 40,
        "status": "queued",
        "event": "pull_request",
        "path": SETTINGS.pr_workflow.path,
        "run_attempt": 3,
    }
    assert GhClient(SETTINGS)._run(item).attempt == 3
    assert GhClient(SETTINGS)._run({**item, "run_attempt": None}).attempt == 1

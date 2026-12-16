"""The dashboard detects only; real lifecycle filing and amendments own its Draft work."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from delivery import dependencies, lifecycle
from delivery.common import BlockedError
from delivery.contract import validate_contract
from delivery.github import UnavailableError
from delivery_world import World

pytest_plugins = ["delivery_fixtures"]
NOW = datetime(2026, 12, 10, tzinfo=UTC)
DASHBOARD = "https://github.com/example-owner/example-repo/issues/11"


def package(name: str = "actions/checkout", days: int = 8, **update: object) -> dict[str, object]:
    return {
        "depName": name,
        "currentValue": "v4",
        "updates": [
            {
                "newValue": "v5",
                "updateType": "major",
                "releaseTimestamp": (NOW - timedelta(days=days)).isoformat(),
                **update,
            }
        ],
    }


def detected() -> dict[str, list[str]]:
    pending, _ = dependencies.updates(
        {"github-actions": [{"packageFile": ".github/workflows/test.yml", "deps": [package()]}]},
        "example/splice",
        "example-owner/example-repo",
        NOW,
    )
    return pending


def ctx(world: World) -> lifecycle.Context:
    return world.context(world.assistant_repo, 0, "assistant")


@pytest.mark.spec("DEP-DASH-1", "DEP-CONTRACT-1", "DEP-CONTRACT-3", "DEP-CONTRACT-7", "WF-NOTIFY-1")
def test_detection_without_release_planning_files_one_draft_per_ecosystem_and_never_starts_work(world: World) -> None:
    pending = {**detected(), "npm": ["- `example`: `1` -> `2` (major; `package.json`)"]}
    results = dependencies.maintain(ctx(world), pending, [], DASHBOARD)
    assert len(results) == 2
    assert {issue.title for issue in world.gh.issues.values()} == {
        "Upgrade github-actions dependencies",
        "Upgrade npm dependencies",
    }
    for issue in world.gh.issues.values():
        assert issue.has_item and issue.lane == "Draft" and issue.labels == {"dependencies"}
        contract = validate_contract(issue.body, "trunk")
        assert contract.fields["kind"] == "afk-deliver"
        assert "No specified behavior changes" in issue.body
        assert "delivers through the CI lane" in issue.body
        assert not world.gh.records(issue.number)
    assert not world.gh.pulls and not world.gh.run_list
    assert set(name for name, _ in world.gh.log) <= {"create_issue", "add_to_project", "lane", "add_label"}


@pytest.mark.spec("DEP-CONTRACT-3")
def test_repeated_detection_is_unchanged_and_changed_draft_uses_an_amendment(world: World) -> None:
    context = ctx(world)
    dependencies.maintain(context, detected(), [], DASHBOARD)
    number = context.issue
    assert dependencies.maintain(context, detected(), [], DASHBOARD) == [{"issue": number, "state": "unchanged"}]
    changed = {"github-actions": ["- `actions/checkout`: `v4` -> `v6` (major; `test.yml`)"]}
    result = dependencies.maintain(context, changed, [], DASHBOARD)[0]
    assert result["ok"] and result["changed"]
    assert len(world.gh.issues) == 1 and "`v6`" in world.gh.issue(number).body
    assert [record["kind"] for record in world.gh.records(number)] == ["amendment"]
    assert world.gh.issue(number).lane == "Draft"


@pytest.mark.spec("DEP-CONTRACT-3", "DEP-CONTRACT-7")
@pytest.mark.parametrize("lane", ["Approved", "Working", "Input needed", "Merging"])
def test_beyond_draft_only_proposes_the_change_without_bypassing_amendment_rules(world: World, lane: str) -> None:
    context = ctx(world)
    dependencies.maintain(context, detected(), [], DASHBOARD)
    number = context.issue
    old = world.gh.issue(number).body
    world.gh.issues[number].lane = lane
    changed = {"github-actions": ["- `actions/checkout`: `v4` -> `v6` (major; `test.yml`)"]}
    for _ in range(2):
        assert dependencies.maintain(context, changed, [], DASHBOARD) == [
            {"issue": number, "state": "amendment-required"},
        ]
    assert len(world.gh.comments(number)) == 1
    assert world.gh.issue(number).body == old and world.gh.issue(number).lane == lane
    assert len(world.gh.issues) == 1 and not world.gh.pulls and not world.gh.run_list


@pytest.mark.spec("DEP-CONTRACT-3")
def test_new_updates_after_completed_upgrade_file_a_new_draft(world: World) -> None:
    context = ctx(world)
    dependencies.maintain(context, detected(), [], DASHBOARD)
    world.gh.issues[context.issue].state = "closed"
    world.gh.issues[context.issue].lane = "Done"
    dependencies.maintain(context, detected(), [], DASHBOARD)
    assert len(world.gh.issues) == 2 and world.gh.issue(context.issue).lane == "Draft"


@pytest.mark.spec("DEP-CONTRACT-6", "DEP-CONTRACT-3")
def test_held_items_from_latest_upgrade_pr_carry_forward_nearest_support_end_first(world: World) -> None:
    pulls = [
        {
            "title": dependencies.title("github-actions"),
            "merged_at": "2026-12-01",
            "body": "## Summary\n\nDone\n\n### Held items\n\n"
            "- action-later: breaking product change; support end 2028-01-01\n"
            "- action-soon: data migration; support end 2027-01-01\n\n## Other\nNot a hold.\n",
        }
    ]
    context = ctx(world)
    dependencies.maintain(context, detected(), pulls, DASHBOARD)
    text = world.gh.issue(context.issue).body
    assert text.index("action-soon") < text.index("action-later")
    assert "data migration" in text and "Not a hold" not in text
    pulls.append(
        {"title": dependencies.title("github-actions"), "merged_at": "2026-12-02", "body": "### Held items\n\nNone.\n"}
    )
    assert dependencies.held_items(pulls, "github-actions") == "None."


@pytest.mark.spec("DEP-DASH-1", "DEP-DASH-2", "DEP-DASH-5")
def test_no_updates_and_release_age_and_splice_exception(world: World) -> None:
    assert dependencies.updates({}, "example/splice", "example/app", NOW) == ({}, [])
    packages = {
        "github-actions": [
            {
                "packageFile": "test.yml",
                "deps": [package(days=1), package("actions/setup-node", days=7)],
            }
        ]
    }
    pending, listed = dependencies.updates(packages, "example/splice", "example/app", NOW)
    assert len(pending["github-actions"]) == len(listed) == 1 and "setup-node" in listed[0]
    pin = package("example/splice", days=1)
    pin["datasource"] = "github-releases"
    files = {"custom.regex": [{"packageFile": ".splice/config.json", "deps": [pin]}]}
    assert dependencies.updates(files, "example/splice", "example/app", NOW) == ({}, [])
    pending, listed = dependencies.updates(files, "example/splice", "example/splice", NOW)
    assert not pending and len(listed) == 1
    dependencies.maintain(ctx(world), pending, [], DASHBOARD)
    assert not world.gh.issues and not world.gh.log


def test_failed_boarding_is_explicit_and_retry_recovers_the_same_issue(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = ctx(world)
    add = world.gh.add_to_project

    def fail(_number: int) -> None:
        raise UnavailableError("Project token cannot write")

    monkeypatch.setattr(world.gh, "add_to_project", fail)
    with pytest.raises(lifecycle.PartialWriteError, match="recover with assistant intake"):
        dependencies.maintain(context, detected(), [], DASHBOARD)
    monkeypatch.setattr(world.gh, "add_to_project", add)
    dependencies.maintain(context, detected(), [], DASHBOARD)
    assert len(world.gh.issues) == 1 and world.gh.issue(context.issue).lane == "Draft"


def test_reads_pinned_renovate_json_records_and_rejects_missing_or_ambiguous_lookup(tmp_path: Path) -> None:
    path = tmp_path / "renovate.jsonl"
    record = {"repository": "example/app", "msg": "packageFiles with updates", "config": {}}
    path.write_text(json.dumps(record) + "\n")
    assert dependencies.lookup(path, "example/app") == {}
    with pytest.raises(BlockedError, match="Expected one"):
        dependencies.lookup(path, "example/other")
    path.write_text((json.dumps(record) + "\n") * 2)
    with pytest.raises(BlockedError, match="Expected one"):
        dependencies.lookup(path, "example/app")


def test_python_managers_sharing_one_manifest_family_are_one_contract() -> None:
    managers = {
        manager: [{"packageFile": filename, "deps": [package("pytest")]}]
        for manager, filename in [("pep621", "pyproject.toml"), ("pip_requirements", "requirements.txt")]
    }
    pending, _ = dependencies.updates(managers, "example/splice", "example/app", NOW)
    assert list(pending) == ["python"] and len(pending["python"]) == 2


@pytest.mark.spec("DEP-CONTRACT-3", "DEP-DASH-2")
def test_digest_updates_use_renovate_age_check_and_digest_identity(world: World) -> None:
    dep = {
        "depName": "example/image",
        "currentValue": "1.0",
        "currentDigest": "sha256:old",
        "updates": [{"updateType": "digest", "newValue": "1.0", "newDigest": "sha256:first"}],
    }
    files = {"dockerfile": [{"packageFile": "Dockerfile", "deps": [dep]}]}
    pending, _ = dependencies.updates(files, "example/splice", "example/app", NOW)
    assert "sha256:old" in pending["dockerfile"][0] and "sha256:first" in pending["dockerfile"][0]
    context = ctx(world)
    dependencies.maintain(context, pending, [], DASHBOARD)
    dep["updates"][0]["newDigest"] = "sha256:second"
    changed, _ = dependencies.updates(files, "example/splice", "example/app", NOW)
    dependencies.maintain(context, changed, [], DASHBOARD)
    assert "sha256:second" in world.gh.issue(context.issue).body and len(world.gh.issues) == 1
    dep["updates"][0]["pendingChecks"] = True
    assert dependencies.updates(files, "example/splice", "example/app", NOW) == ({}, [])


@pytest.mark.spec("DEP-DASH-7")
def test_untrusted_publisher_is_refused_before_any_contract_writes(world: World) -> None:
    world.gh.login = "renovate[bot]"
    world.gh.author = "renovate[bot]"
    with pytest.raises(BlockedError, match="SPLICE_PROJECT_TOKEN"):
        dependencies.maintain(ctx(world), detected(), [], DASHBOARD)
    assert not world.gh.log and not world.gh.issues


@pytest.mark.spec("DEP-DASH-7")
@pytest.mark.parametrize("existing", [False, True], ids=["filing", "refresh"])
def test_account_read_403_refuses_with_project_token_guidance_without_contract_writes(
    world: World, monkeypatch: pytest.MonkeyPatch, existing: bool
) -> None:
    context = ctx(world)
    if existing:
        dependencies.maintain(context, detected(), [], DASHBOARD)
    before = {number: issue.body for number, issue in world.gh.issues.items()}
    writes = list(world.gh.log)

    def forbidden() -> str:
        raise UnavailableError("GitHub GET user failed (HTTP 403: Resource not accessible by integration)")

    monkeypatch.setattr(world.gh, "viewer", forbidden)
    with pytest.raises(BlockedError, match="Draft filing and amendment require SPLICE_PROJECT_TOKEN"):
        dependencies.maintain(context, detected(), [], DASHBOARD)
    assert {number: issue.body for number, issue in world.gh.issues.items()} == before
    assert world.gh.log == writes


@pytest.mark.spec("DEP-CONTRACT-3")
def test_refresh_preserves_reviewed_content_and_removes_disappeared_updates(world: World) -> None:
    context = ctx(world)
    dependencies.maintain(context, detected(), [], DASHBOARD)
    number = context.issue
    world.gh.issues[number].body = (
        world.gh.issue(number)
        .body.replace("routine, 25", "standard, 150")
        .replace("### Held items\n\nNone.", "### Held items\n\n- human-agreed hold: reason; support end 2027-01-01")
    )
    dependencies.maintain(context, {}, [], DASHBOARD)
    updated = world.gh.issue(number).body
    assert "### Pending updates\n\nNone." in updated and "standard, 150" in updated
    assert "human-agreed hold: reason; support end 2027-01-01" in updated
    assert len(world.gh.issues) == 1


@pytest.mark.spec("DEP-DASH-1", "WF-NOTIFY-1")
def test_workflow_command_reads_lookup_and_ignores_stray_dashboard_ticks(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class Source:
        repo = world.gh.settings.repository
        dashboard = {
            "number": 11,
            "title": "Dependency Dashboard",
            "html_url": DASHBOARD,
            "body": "- [x] create every PR",
        }
        bodies: list[str] = []

        def __init__(self, _github: object) -> None:
            pass

        def _pages(self, path: str) -> list[dict[str, object]]:
            return [] if "/pulls?" in path else [self.dashboard]

        def edit_body(self, number: int, text: str) -> None:
            assert number == 11
            self.bodies.append(text)

    monkeypatch.setattr(lifecycle, "cli_context", lambda *_args: ctx(world))
    monkeypatch.setattr(dependencies, "GitHubSource", Source)
    monkeypatch.setattr(dependencies.release, "repository", lambda: "example/splice")
    files = {"github-actions": [{"packageFile": "test.yml", "deps": [package(days=365)]}]}
    path = tmp_path / "lookup.jsonl"
    path.write_text(json.dumps({"repository": Source.repo, "msg": "packageFiles with updates", "config": files}) + "\n")
    assert dependencies.main(["--renovate-log", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert len(world.gh.issues) == 1 and next(iter(world.gh.issues.values())).lane == "Draft"
    assert "actions/checkout" in Source.bodies[0] and "[x]" not in Source.bodies[0]
    assert not world.gh.pulls and not world.gh.run_list

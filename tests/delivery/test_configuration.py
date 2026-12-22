"""Repository facts come from the kit configuration and origin, never from constants: trusted authors, labels,
status contexts, Project lane IDs, the CI workflow, the default branch, the merge-freeze interface and the CLIs."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest

import delivery
from conftest import VERSION, command, run_git
from delivery import common as splice_common
from delivery import lifecycle
from delivery.github import LANES, Comment, GhClient, Settings, UnavailableError, remote_matches
from delivery_fakes import (
    DEFAULT_BRANCH,
    REPOSITORY,
    FakeGitHub,
    Objects,
    sample_config,
    sample_settings,
)
from delivery_world import ASSISTANT_LINK, RESULTS, World, make_world

pytest_plugins = ["delivery_fixtures"]


@pytest.mark.spec("CONFIG-DELIVERY-1", "CONFIG-DELIVERY-2")
def test_settings_map_every_configured_fact() -> None:
    config = sample_config()
    config["labels"] = dict(
        config["labels"], ready="ready-now", taken="owned", queued="in-queue", fullFailure="red", runnerFailure="down"
    )
    config["delivery"] = {"trustedAuthors": [], "statusPrefix": "acme/flow/"}
    config["ci"] = dict(
        config["ci"],
        workflow=".github/workflows/pr.yaml",
        workflowAliases=[".github/workflows/old.yml"],
        gateJob="Gate",
    )
    config["issueBindingKey"] = "acme-issue"
    settings = Settings.from_config(config, "acme/widgets")
    assert settings.trusted_authors == frozenset({"acme"})
    assert (
        settings.ready_label,
        settings.taken_label,
        settings.queue_label,
        settings.failure_label,
        settings.runner_failure_label,
    ) == ("ready-now", "owned", "in-queue", "red", "down")
    assert (settings.queue_context, settings.slot_context, settings.premerge_context) == (
        "acme/flow/queue",
        "acme/flow/slot",
        "acme/flow/premerge",
    )
    assert (settings.pr_workflow.path, settings.pr_workflow.aliases, settings.ci_gate) == (
        ".github/workflows/pr.yaml",
        (".github/workflows/old.yml",),
        "Gate",
    )
    assert (settings.default_branch, settings.binding_key) == (DEFAULT_BRANCH, "acme-issue")
    assert (settings.owner, settings.name) == ("acme", "widgets")


def test_configured_trusted_authors_replace_the_repository_owner() -> None:
    config = sample_config()
    config["delivery"] = dict(config["delivery"], trustedAuthors=["release-bot", " "])
    assert Settings.from_config(config, REPOSITORY).trusted_authors == frozenset({"release-bot"})


@pytest.mark.parametrize("repository", ["", "owner", "owner/name/extra", "owner name/x"])
def test_settings_need_an_exact_owner_and_name(repository: str) -> None:
    with pytest.raises(UnavailableError):
        Settings.from_config(sample_config(), repository)


@pytest.mark.parametrize(
    "project",
    [
        None,
        {},
        {"id": "PVT_project"},
        {"id": "PVT_project", "statusField": {"id": "F"}},
        {"id": "PVT_project", "statusField": {"id": "F", "options": {"Approved": "o"}}},
    ],
)
@pytest.mark.spec("CONFIG-DELIVERY-3")
def test_missing_or_incomplete_project_is_unavailable_naming_the_setup_step(project: dict[str, Any] | None) -> None:
    settings = Settings.from_config(sample_config(project=project), REPOSITORY)
    with pytest.raises(UnavailableError, match="project step"):
        settings.lane_field()


def test_remote_matching_uses_the_configured_repository() -> None:
    assert remote_matches(f"git@github.com:{REPOSITORY}.git", REPOSITORY)
    assert remote_matches(f"https://github.com/{REPOSITORY}", REPOSITORY)
    assert not remote_matches("https://github.com/example-owner/example-repoX", REPOSITORY)
    assert not remote_matches("https://github.com/example-owner/example.repo", "example-owner/example-repo")


# The real GitHub client: queries and paths come from Settings ---------------------------------------------------


def lane_node(project: str, field: str, option: str, name: str) -> dict[str, Any]:
    value = {"name": name, "optionId": option, "field": {"id": field}}
    return {
        "id": "ITEM",
        "project": {"id": project},
        "fieldValues": {"nodes": [{}, value], "pageInfo": {"hasNextPage": False}},
    }


def issue_payload(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    page = {"hasNextPage": False}
    return {
        "repository": {
            "issue": {
                "number": 7,
                "url": "u",
                "title": "t",
                "body": "b",
                "state": "OPEN",
                "labels": {"nodes": [{"name": "agent-ready"}], "pageInfo": page},
                "blockedBy": {"nodes": [], "pageInfo": page},
                "subIssues": {"nodes": [], "pageInfo": page},
                "projectItems": {"nodes": nodes, "pageInfo": page},
            }
        }
    }


def test_client_reads_the_lane_by_configured_project_field_and_option_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = sample_settings()
    project, field, options = settings.lane_field()
    calls: list[dict[str, Any]] = []
    nodes = [
        lane_node("OTHER", field, options["Approved"], "Approved"),
        lane_node(project, field, options["Merging"], "Merging"),
    ]

    def graphql(_self: GhClient, query: str, **variables: Any) -> dict[str, Any]:
        calls.append(variables)
        return issue_payload(nodes)

    monkeypatch.setattr(GhClient, "graphql", graphql)
    issue = GhClient(settings).issue(7)
    assert issue.lane == "Merging" and issue.state == "open"
    assert calls == [{"owner": "example-owner", "name": "example-repo", "number": 7}]
    nodes.append(lane_node(project, field, options["Approved"], "Approved"))
    with pytest.raises(UnavailableError, match="several"):
        GhClient(settings).issue(7)


@pytest.mark.parametrize(
    ("reason", "items", "expected"),
    [
        ("NOT_PLANNED", [], ("not_planned", None, False)),
        ("DUPLICATE", [("OTHER", "Approved"), ("PVT_project", None)], ("duplicate", None, True)),
        (None, [("PVT_project", "Working")], (None, "Working", True)),
    ],
)
def test_client_reads_the_close_reason_and_project_item_presence(
    monkeypatch: pytest.MonkeyPatch, reason: str | None, items: list[tuple[str, str | None]], expected: tuple[Any, ...]
) -> None:
    settings = sample_settings()
    _project, field, options = settings.lane_field()
    empty = {"nodes": [], "pageInfo": {"hasNextPage": False}}
    nodes = [
        lane_node(project, field, options[lane], lane)
        if lane
        else {"id": "I", "project": {"id": project}, "fieldValues": empty}
        for project, lane in items
    ]
    payload = issue_payload(nodes)
    payload["repository"]["issue"].update(state="CLOSED", stateReason=reason)
    monkeypatch.setattr(GhClient, "graphql", lambda *_args, **_kwargs: payload)
    issue = GhClient(settings).issue(7)
    assert (issue.reason, issue.lane, issue.has_item) == expected


def test_client_writes_the_lane_with_configured_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = sample_settings()
    project, field, options = settings.lane_field()
    calls: list[dict[str, Any]] = []

    def graphql(_self: GhClient, query: str, **variables: Any) -> dict[str, Any]:
        calls.append(variables)
        if "mutation" in query:
            return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": "ITEM"}}}
        page = {"hasNextPage": False}
        items = {"nodes": [{"id": "ITEM", "project": {"id": project}}], "pageInfo": page}
        return {"repository": {"issue": {"projectItems": items}}}

    monkeypatch.setattr(GhClient, "graphql", graphql)
    GhClient(settings).set_lane(7, "Working")
    assert calls[-1] == {"project": project, "item": "ITEM", "field": field, "option": options["Working"]}


def test_client_without_a_project_reads_no_lane(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GhClient, "graphql", lambda *_args, **_kwargs: pytest.fail("queried without a project"))
    client = GhClient(Settings.from_config(sample_config(project=None), REPOSITORY))
    for read in (
        lambda: client.issue(7),
        lambda: client.set_lane(7, "Working"),
        lambda: client.lane_issues("Approved"),
    ):
        with pytest.raises(UnavailableError, match="project step"):
            read()


def test_client_paths_use_the_configured_repository_branch_and_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    config = sample_config()
    config["ci"] = dict(config["ci"], workflow=".github/workflows/pr.yaml")
    settings = Settings.from_config(config, "acme/widgets")
    paths: list[tuple[str, Any]] = []

    def api(_self: GhClient, path: str, data: Any = None, **_kwargs: Any) -> Any:
        paths.append((path, data))
        if path.endswith("/pulls"):
            return {"number": 3}
        return {"object": {"sha": "a" * 40}, "workflow_runs": []}

    monkeypatch.setattr(GhClient, "api", api)
    monkeypatch.setattr(GhClient, "pull", lambda _self, number: number)
    client = GhClient(settings)
    assert client.main_sha() == "a" * 40
    client.runs("b" * 40)
    client.create_pull("7", "t", "Closes #7\n")
    client.remove_label(7, "queued for ci")
    assert paths[0][0] == f"repos/acme/widgets/git/ref/heads/{DEFAULT_BRANCH}"
    assert paths[1][0] == f"repos/acme/widgets/actions/runs?head_sha={'b' * 40}&event=pull_request&per_page=100&page=1"
    assert paths[2] == (
        "repos/acme/widgets/pulls",
        {"head": "7", "base": DEFAULT_BRANCH, "title": "t", "body": "Closes #7\n", "draft": True},
    )
    assert paths[3][0] == "repos/acme/widgets/issues/7/labels/queued%20for%20ci"


# The merge freeze is computed by splice_ci --------------------------------------------------------------------------


def fake_splice_ci(monkeypatch: pytest.MonkeyPatch, outcome: Any) -> list[tuple[Any, ...]]:
    calls: list[tuple[Any, ...]] = []

    class CiConfig:
        def __init__(self, config: dict[str, Any]) -> None:
            self.config = config

    def full_failure_freeze(github: Any, issues: list[dict[str, Any]], ci: CiConfig) -> Any:
        calls.append((github, issues, ci))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    module = types.ModuleType("delivery.ci")
    module.CiConfig = CiConfig  # type: ignore[attr-defined]
    module.full_failure_freeze = full_failure_freeze  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "delivery.ci", module)
    monkeypatch.setattr(delivery, "ci", module, raising=False)
    return calls


def failure_items(monkeypatch: pytest.MonkeyPatch, items: list[dict[str, Any]]) -> list[str]:
    paths: list[str] = []

    def pages(_self: GhClient, path: str, key: str | None = None) -> list[dict[str, Any]]:
        paths.append(path)
        return items

    monkeypatch.setattr(GhClient, "_pages", pages)
    return paths


def test_freeze_passes_open_failure_issues_oldest_first_to_splice_ci(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_splice_ci(monkeypatch, {"number": 12, "createdAt": "2026-01-01T00:00:00Z"})
    paths = failure_items(
        monkeypatch,
        [
            {"number": 15, "created_at": "2026-02-01T00:00:00Z"},
            {"number": 13, "created_at": "2026-01-01T00:00:00Z", "pull_request": {}},
            {"number": 12, "created_at": "2026-01-01T00:00:00Z"},
        ],
    )
    settings = sample_settings()
    frozen = GhClient(settings).freeze()
    assert frozen is not None and (frozen.issue, frozen.since) == (12, "2026-01-01T00:00:00Z")
    assert paths == [f"repos/{REPOSITORY}/issues?state=open&labels={settings.failure_label}"]
    ((github, issues, ci),) = calls
    assert isinstance(github, splice_common.Gh) and github.repo == REPOSITORY
    assert issues == [
        {"number": 12, "createdAt": "2026-01-01T00:00:00Z"},
        {"number": 15, "createdAt": "2026-02-01T00:00:00Z"},
    ]
    assert ci.config is settings.config


def test_freeze_without_failure_issues_asks_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_splice_ci(monkeypatch, None)
    failure_items(monkeypatch, [])
    assert GhClient(sample_settings()).freeze() is None and calls == []


def test_unreadable_freeze_state_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_splice_ci(monkeypatch, splice_common.BlockedError("scheduled runs unreadable"))
    failure_items(monkeypatch, [{"number": 12, "created_at": "2026-01-01T00:00:00Z"}])
    with pytest.raises(UnavailableError, match="scheduled runs unreadable"):
        GhClient(sample_settings()).freeze()


# The engine honours configured authors, labels and contexts ------------------------------------------------------


def test_configured_trusted_author_runs_the_whole_delivery(tmp_path: Path) -> None:
    config = sample_config()
    config["delivery"] = {"trustedAuthors": ["release-bot"], "statusPrefix": "acme/flow"}
    config["labels"] = dict(config["labels"], queued="in-queue", ready="ready-now")
    world = make_world(tmp_path)
    world.gh.settings = Settings.from_config(config, REPOSITORY)
    world.gh.login = world.gh.author = "release-bot"
    lead = world.lead()
    assert "ready-now" in world.gh.issues[lead.issue].labels
    assert lead.deliver()["ok"]
    world.step()
    assert world.gh.pulls[lead.pr].labels == {"in-queue"}
    assert set(world.gh.status_by_sha[world.gh.pulls[lead.pr].head_sha]) == {"acme/flow/queue", "acme/flow/slot"}
    world.gh.finish(lead.pr)
    world.step()
    assert world.gh.issues[lead.issue].lane == "Done" and world.gh.pulls[lead.pr].state == "merged"


@pytest.mark.spec("REC-TRUST-1")
def test_marked_comments_of_an_untrusted_account_are_ignored_not_records_or_discrepancies(world: World) -> None:
    lead = world.lead()
    before = lead.run("status")
    good = world.gh.comments_by_issue[lead.issue][-1]
    world.gh.comments_by_issue[lead.issue].append(Comment(99999, "u", good.body, "example-owner-bot", good.created_at))
    world.gh.comments_by_issue[lead.issue].append(Comment(99998, "u", good.body + "x", "drive-by", good.created_at))
    outcome = lead.run("status")
    assert outcome["consistent"] and outcome["state"] == before["state"]


@pytest.mark.spec("REC-TRUST-2")
def test_a_record_writing_command_refuses_an_untrusted_login_up_front(world: World) -> None:
    lead = world.lead()
    records = list(world.gh.records(lead.issue))
    world.gh.login = "release-bot"
    value = lead.cli("pause", "human pause", ASSISTANT_LINK)
    assert not value["ok"] and value["refusal"]["code"] == "untrusted-author"
    assert "release-bot" in value["refusal"]["reason"] and "queue_step" not in value
    assert world.gh.records(lead.issue) == records


# Optional local-proof policy ----------------------------------------------------------------------------------------


def test_cli_context_requires_no_local_proof_command(world: World) -> None:
    lead = world.lead()
    ctx = lead.ctx
    assert ctx.local_proof is None and ctx.check_commands is None
    lead.commit(src__a_py="a\n")
    lead.push()
    assert lead.run("proof", RESULTS)["ok"]
    assert world.gh.records(lead.issue)[-1]["commands"] == []
    assert lead.run("queue")["ok"]


def plan_config() -> dict[str, Any]:
    config = sample_config()
    config["ci"] = {
        **config["ci"],
        "suites": {
            "unit": {"jobs": ["unit"], "stages": ["local", "pr", "full"], "local": "python3 -m pytest tests/unit"},
            "lint": {"jobs": ["lint"], "stages": ["pr", "full"]},
            "image": {"jobs": ["vm"], "stages": ["full"]},
        },
        "areas": {"docs": [], "code": ["unit", "lint"]},
        "areaRules": [{"area": "docs", "paths": ["docs/"]}, {"area": "code", "paths": ["src/"]}],
    }
    return config


def test_the_test_plan_requires_each_local_command_passed_for_the_exact_diff(tmp_path: Path) -> None:
    world = make_world(tmp_path, sample_settings(plan_config()))
    lead = world.lead()
    empty = lead.cli("status")["local_proof"]
    assert empty["commands"] == [] and empty["enforced"] is True  # an empty own diff requires nothing
    lead.commit(docs__guide_md="a\n")
    assert lead.cli("status")["local_proof"]["commands"] == []  # docs select no local suite
    lead.commit(src__a_py="a\n")
    status = lead.cli("status")
    command = "python3 -m pytest tests/unit"
    assert status["local_proof"]["commands"] == [command]
    (entry,) = status["proof_template"]["commands"]
    lead.push()
    refused = lead.run("proof", RESULTS)
    assert refused["refusal"]["code"] == "invalid-plan" and command in refused["refusal"]["reason"]
    passed = {**entry, "passed": 3}
    elsewhere = {**passed, "head": "0" * 40}
    refused = lead.run("proof", {**RESULTS, "commands": [elsewhere]})
    assert refused["refusal"]["code"] == "invalid-plan" and "no passing result" in refused["refusal"]["reason"]
    assert lead.run("proof", {**RESULTS, "commands": [passed]})["ok"]
    assert lead.run("queue")["ok"]


def test_a_repository_local_proof_policy_is_enforced_when_installed(world: World) -> None:
    lead = world.lead()
    lead.commit(src__a_py="a\n")
    lead.push()
    lead.prove()
    seen: list[tuple[list[str], list[Any]]] = []

    def check(required: list[str], results: list[Any]) -> list[str]:
        seen.append((required, results))
        return [f"no passing result for {command}" for command in required]

    ctx = lead.ctx
    ctx.local_proof = lambda paths, _base, _tip, _issue: ["python3 -m pytest", "extra"] if paths else []
    ctx.check_commands = check
    refused = lifecycle.execute(ctx, "queue", lambda: lifecycle.queue(ctx))
    assert refused["refusal"]["code"] == "proof-missing"
    assert "no passing result for extra" in refused["refusal"]["reason"]
    assert seen == [(["python3 -m pytest", "extra"], [])]
    refused = lifecycle.execute(ctx, "proof", lambda: lifecycle.proof(ctx, RESULTS))
    assert refused["refusal"]["code"] == "invalid-plan"


# The installed CLIs read configuration once and report it ------------------------------------------------------------


def run_cli(cwd: Path, script: str, *argv: str) -> tuple[int, dict[str, Any]]:
    completed = subprocess.run(
        [sys.executable, *command(script), *argv],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env={"PATH": "/usr/bin:/bin", "HOME": str(cwd), "GH_TOKEN": "unused"},
    )
    return completed.returncode, json.loads(completed.stdout)


@pytest.mark.spec("CONFIG-FILE-3")
def test_cli_in_a_checkout_without_the_kit_is_unavailable(repo: Path) -> None:
    code, value = run_cli(repo, "assistant.py", "--issue", "7", "status")
    assert code == 3 and value["refusal"]["code"] == "state-unavailable"
    assert "config.json is missing" in value["refusal"]["reason"]


@pytest.mark.spec("CONFIG-TIER-1")
def test_validate_names_tier_without_a_model(repo: Path) -> None:
    run_git(repo, "remote", "set-url", "origin", f"https://github.com/{REPOSITORY}.git")
    config = sample_config(spliceVersion=VERSION, executionProfiles={"tiers": {"routine": {}}})
    (repo / ".splice").mkdir(parents=True)
    (repo / ".splice/config.json").write_text(json.dumps(config) + "\n")
    code, value = run_cli(repo, "assistant.py", "--issue", "7", "validate")
    assert code == 3 and "tier 'routine' needs a model" in value["refusal"]["reason"]


def test_cli_without_a_configured_project_is_unavailable_naming_the_setup_step(repo: Path) -> None:
    run_git(repo, "remote", "set-url", "origin", f"https://github.com/{REPOSITORY}.git")
    config = {**copy.deepcopy(splice_common.DEFAULTS), "spliceVersion": VERSION}
    (repo / ".splice").mkdir(parents=True)
    (repo / ".splice/config.json").write_text(json.dumps(config) + "\n")
    code, value = run_cli(repo, "status.py", "--issue", "7", "--role", "assistant")
    assert code == 3 and value["refusal"]["code"] == "state-unavailable"
    assert "project step" in value["refusal"]["reason"]


def test_fake_github_serves_the_settings_protocol() -> None:
    gh = FakeGitHub(Objects(), "0" * 40)
    assert gh.settings.default_branch == DEFAULT_BRANCH and set(LANES) == set(gh.settings.lane_field()[2])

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
        {"id": "PVT_project", "statusField": {"id": "F", "options": {"Ready": "o"}}},
    ],
)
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
                "projectItems": {"nodes": nodes, "pageInfo": page},
            }
        }
    }


def test_client_reads_the_lane_by_configured_project_field_and_option_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = sample_settings()
    project, field, options = settings.lane_field()
    calls: list[dict[str, Any]] = []
    nodes = [lane_node("OTHER", field, options["Ready"], "Ready"), lane_node(project, field, options["Merging"], "x")]

    def graphql(_self: GhClient, query: str, **variables: Any) -> dict[str, Any]:
        calls.append(variables)
        return issue_payload(nodes)

    monkeypatch.setattr(GhClient, "graphql", graphql)
    issue = GhClient(settings).issue(7)
    assert issue.lane == "Merging" and issue.state == "open"
    assert calls == [{"owner": "example-owner", "name": "example-repo", "number": 7}]
    nodes.append(lane_node(project, field, options["Ready"], "Ready"))
    with pytest.raises(UnavailableError, match="several"):
        GhClient(settings).issue(7)


@pytest.mark.parametrize(
    ("reason", "items", "expected"),
    [
        ("NOT_PLANNED", [], ("not_planned", None, False)),
        ("DUPLICATE", [("OTHER", "Ready"), ("PVT_project", None)], ("duplicate", None, True)),
        (None, [("PVT_project", "Running")], (None, "Running", True)),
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
    GhClient(settings).set_lane(7, "Running")
    assert calls[-1] == {"project": project, "item": "ITEM", "field": field, "option": options["Running"]}


def test_client_without_a_project_reads_no_lane(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GhClient, "graphql", lambda *_args, **_kwargs: pytest.fail("queried without a project"))
    client = GhClient(Settings.from_config(sample_config(project=None), REPOSITORY))
    for read in (lambda: client.issue(7), lambda: client.set_lane(7, "Running"), lambda: client.lane_issues("Ready")):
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
    assert world.gh.issues[lead.issue].lane == "Completed" and world.gh.pulls[lead.pr].state == "merged"


def test_checkpoints_by_an_untrusted_author_are_discrepancies(world: World) -> None:
    lead = world.lead()
    good = world.gh.comments_by_issue[lead.issue][-1]
    world.gh.comments_by_issue[lead.issue].append(Comment(99999, "u", good.body, "example-owner-bot", good.created_at))
    outcome = lead.run("status")
    assert not outcome["consistent"] and "trusted" in outcome["discrepancies"][0]


def test_queue_step_refuses_a_login_outside_the_trusted_authors(world: World) -> None:
    lead = world.lead()
    world.gh.login = "release-bot"
    value = lead.cli("pause", "human pause", ASSISTANT_LINK)
    assert value["ok"] and value["queue_step"]["refusal"]["code"] == "wrong-context"
    assert "release-bot" in value["queue_step"]["refusal"]["reason"]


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


def test_configured_local_commands_of_the_selected_suites_are_required(tmp_path: Path) -> None:
    config = sample_config()
    config["ci"] = {
        **config["ci"],
        "suites": {"unit": ["unit"], "docs-lint": ["docs"]},
        "areas": {"docs": ["docs-lint"], "code": ["unit"]},
        "areaRules": [{"area": "docs", "paths": ["docs/"]}, {"area": "code", "paths": ["src/"]}],
        "localCommands": {"unit": "python3 -m pytest tests/unit", "docs-lint": "python3 -m docs_check"},
    }
    world = make_world(tmp_path, sample_settings(config))
    lead = world.lead()
    empty = lead.cli("status")["local_proof"]
    assert empty["commands"] == [] and empty["enforced"] is True  # an empty own diff selects nothing
    lead.commit(src__a_py="a\n")
    status = lead.cli("status")
    assert status["local_proof"]["commands"] == ["python3 -m pytest tests/unit"]
    assert status["proof_template"]["commands"] == [
        {"command": "python3 -m pytest tests/unit", "passed": 0, "failed": 0, "duration_seconds": 0}
    ]
    lead.push()
    refused = lead.run("proof", RESULTS)
    assert (
        refused["refusal"]["code"] == "invalid-plan" and "python3 -m pytest tests/unit" in refused["refusal"]["reason"]
    )
    passed = {"command": "python3 -m pytest tests/unit", "passed": 3, "failed": 0, "duration_seconds": 2}
    assert lead.run("proof", {**RESULTS, "commands": [passed]})["ok"]


def test_local_proof_checks_are_selected_by_the_changed_paths(tmp_path: Path) -> None:
    config = sample_config()
    config["localProof"] = {
        "checks": [{"command": "npm test", "paths": ["web/"]}, {"command": "make lint", "paths": ["src/*_py"]}],
        "selector": None,
    }
    world = make_world(tmp_path, sample_settings(config))
    lead = world.lead()
    lead.commit(web__app_js="a\n")
    assert lead.cli("status")["local_proof"]["commands"] == ["npm test"]
    lead.commit(src__a_py="a\n")
    assert lead.cli("status")["local_proof"]["commands"] == ["npm test", "make lint"]


def test_the_projects_selector_chooses_among_the_declared_commands(tmp_path: Path) -> None:
    config = sample_config()
    checks = [{"command": "npm test", "paths": ["web/"]}, {"command": "make lint"}]
    selector = 'test "$SPLICE_ISSUE" = 7 && grep -q "^web/" && echo "npm test" || true'
    config["localProof"] = {"checks": checks, "selector": selector}
    settings = sample_settings(config)
    root = str(tmp_path)
    assert lifecycle.configured_commands(settings, root, ["web/a.js", "x"], "b" * 40, None, 7) == ["npm test"]
    assert lifecycle.configured_commands(settings, root, ["src/a.py"], "b" * 40, None, 7) == []
    assert lifecycle.configured_commands(settings, root, [], "b" * 40, None, 7) == []
    config["localProof"]["selector"] = "echo 'rm -rf /'"
    with pytest.raises(UnavailableError, match="undeclared commands: rm -rf /"):
        lifecycle.configured_commands(sample_settings(config), root, ["web/a.js"], "b" * 40, None, 7)
    config["localProof"]["selector"] = "exit 4"
    with pytest.raises(UnavailableError, match="exited 4"):
        lifecycle.configured_commands(sample_settings(config), root, ["web/a.js"], "b" * 40, None, 7)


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


def test_cli_in_a_checkout_without_the_kit_is_unavailable(repo: Path) -> None:
    code, value = run_cli(repo, "assistant.py", "--issue", "7", "status")
    assert code == 3 and value["refusal"]["code"] == "state-unavailable"
    assert "config.json is missing" in value["refusal"]["reason"]


def test_cli_without_a_configured_project_is_unavailable_naming_the_setup_step(repo: Path) -> None:
    run_git(repo, "remote", "set-url", "origin", f"https://github.com/{REPOSITORY}.git")
    config = {**copy.deepcopy(splice_common.DEFAULTS), "spliceVersion": VERSION}
    (repo / ".github/splice").mkdir(parents=True)
    (repo / ".github/splice/config.json").write_text(json.dumps(config) + "\n")
    code, value = run_cli(repo, "status.py", "--issue", "7", "--role", "assistant")
    assert code == 3 and value["refusal"]["code"] == "state-unavailable"
    assert "project step" in value["refusal"]["reason"]


def test_fake_github_serves_the_settings_protocol() -> None:
    gh = FakeGitHub(Objects(), "0" * 40)
    assert gh.settings.default_branch == DEFAULT_BRANCH and set(LANES) == set(gh.settings.lane_field()[2])

from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_install import COMMIT, RECORD_KEYS, release_source, setup_config

from conftest import ROOT, TEMPLATE, approved, run_git
from delivery import github_setup as setup
from delivery import install


def records(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.mark.spec(
    "CLI-SETUP-1",
    "INSTALL-START-4",
    "INSTALL-START-5",
    "INSTALL-START-9",
    "CLI-SETUP-2",
    "INSTALL-PROJECT-3",
    "CLI-SETUP-7",
)
@pytest.mark.parametrize(
    "linked_count,number,apply", [(0, None, False), (1, None, False), (3, None, False), (1, 4, False), (1, 4, True)]
)
def test_release_previews_labels_new_project_and_board_before_configuration_exists(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    linked_count: int,
    number: int | None,
    apply: bool,
) -> None:
    source, sha = release_source(tmp_path)
    monkeypatch.setenv("SPLICE_SOURCE", str(source))
    binary = tmp_path / "bin"
    binary.mkdir()
    calls = tmp_path / "calls.jsonl"
    monkeypatch.setenv("SETUP_CALLS", str(calls))
    monkeypatch.setenv("SETUP_LINKED_COUNT", str(linked_count))
    shim = binary / "gh"
    shim.write_text(
        """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["SETUP_CALLS"], "a") as out:
    out.write(json.dumps(args) + "\\n")
if args[:2] == ["api", "user"]:
    print("alice")
elif args[:2] == ["repo", "view"]:
    print(json.dumps({"nameWithOwner": "octo/app"}))
elif args[:2] == ["pr", "list"]:
    print("[]")
elif args[:2] == ["api", "repos/octo/app"]:
    print(json.dumps({"node_id": "R_1"}))
elif args[:2] == ["api", "repos/octo/app/labels?per_page=100"]:
    print("[[]]")
elif "/issues?state=all" in args[1]:
    print("[]")
elif args[:2] == ["api", "graphql"]:
    request = json.load(sys.stdin)
    query = request["query"]
    assert "mutation" not in query
    if "repositoryOwner" in query:
        data = {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
    elif "projectsV2(" in query:
        data = {"repository": {"projectsV2": {"nodes":
            [{"number": i + 4, "owner": {"login": "octo"}} for i in range(int(os.environ["SETUP_LINKED_COUNT"]))]}}}
    elif "projectV2(number:" in query:
        data = {"user": {"projectV2": {"id": "P_4", "title": "Earlier process", "number": 4,
            "url": "https://example.test/4", "field": {"id": "F",
            "options": [{"id": name, "name": name} for name in ["Todo", "Doing", "Done"]]}}}}
    else:
        raise SystemExit("existing Project must not be inspected: " + query)
    print(json.dumps({"data": data}))
else:
    raise SystemExit("unexpected gh call: " + repr(args))
"""
    )
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(binary) + os.pathsep + os.environ["PATH"])
    before = run_git(repo, "status", "--porcelain")
    # The fetched release's previews before any configuration exists, as /splice-init runs them for a numbered
    # reinstall at step 2.1 and as `github-setup` previews a new Project.
    entry = source / "kit/.github/skills/splice-cli/scripts/splice.py"
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    preview = subprocess.run(
        [sys.executable, str(entry), "install", "--target", str(repo), "--commit", sha],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )
    assert preview.returncode == 0, preview.stdout + preview.stderr
    configuration = next(
        json.loads(line)["configuration"] for line in preview.stdout.splitlines() if '"configuration"' in line
    )
    stdout, code = preview.stdout, 0
    for step in (["project", *(["--number", str(number)] if number is not None else [])], ["labels"]):
        result = subprocess.run(
            [sys.executable, str(entry), "github-setup", *step, "--target", str(repo)]
            + ["--proposed-config", json.dumps(configuration), *(["--apply"] if apply else [])],
            capture_output=True,
            text=True,
            env=environment,
            check=False,
        )
        stdout, code = stdout + result.stdout, result.returncode
        if code:
            break
    result = subprocess.CompletedProcess([], code, stdout, "")
    if number is not None:
        assert result.returncode == 2, result.stdout + result.stderr
        assert "omit the Project number" in result.stdout or "only for a preview" in result.stdout
        assert run_git(repo, "status", "--porcelain") == before
        assert not (repo / ".splice").exists()
        assert run_git(repo, "branch", "--show-current") == "main"
        assert run_git(repo, "branch", "--list", "splice/setup") == ""
        requests = [json.loads(line) for line in calls.read_text().splitlines()]
        assert all("--method" not in request and "/labels" not in request[1] for request in requests)
        return
    assert result.returncode == 0, result.stdout + result.stderr
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    keys = [line for line in lines if "recordKey" in line]
    assert {line["recordKey"]: line["proposed"] for line in keys} == {
        "delivery.statusPrefix": "splice/delivery",
        "issueBindingKey": "splice-issue",
    }
    assert all("question" not in line for line in keys)
    assert any(line.get("path") == ".splice/config.json" for line in lines)
    assert any(line.get("label") == "agent-intake" and line["action"] == "create" for line in lines)
    assert any(line.get("project") == "SPLICE - app" and line["action"] == "create" for line in lines)
    assert any(line.get("view") == "Board" and line["action"] == "create" for line in lines)
    assert all(not line.get("applied", False) for line in lines)
    assert run_git(repo, "status", "--porcelain") == before
    assert not (repo / ".splice").exists()
    assert run_git(repo, "branch", "--show-current") == "main"
    assert all("--method" not in json.loads(line) for line in calls.read_text().splitlines())


@pytest.mark.spec("INSTALL-START-3", "CONFIG-ADOPT-1", "CONFIG-ADOPT-3")
def test_install_infers_observed_keys_previews_then_explicitly_persists_on_approval(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run_git(repo, "config", "branch.agents/work.acme-issue", "7")
    monkeypatch.setattr(install.splice_common, "repository", lambda _root: "octo/app")
    queries = []

    def gh(*args: str, **_kwargs: Any) -> Any:
        queries.append(args)
        if args[:2] == ("pr", "list"):
            return [{"headRefOid": "a" * 40}]
        return [[{"context": f"acme/delivery/{suffix}"} for suffix in ("queue", "slot", "premerge")]]

    monkeypatch.setattr(setup, "gh", gh)
    assert install.install_main(["--target", str(repo), "--commit", COMMIT]) == 0
    preview = records(capsys)
    assert {line["recordKey"]: line["proposed"] for line in preview if "recordKey" in line} == {
        "delivery.statusPrefix": "acme/delivery",
        "issueBindingKey": "acme-issue",
    }
    assert not (repo / ".splice").exists()
    assert approved(install.install_main, ["--target", str(repo), "--commit", COMMIT, "--apply"]) == 0
    records(capsys)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["delivery"]["statusPrefix"] == "acme/delivery" and config["issueBindingKey"] == "acme-issue"
    assert any("/statuses?per_page=100" in args[1] for args in queries if args[0] == "api")
    assert run_git(repo, "config", "branch.agents/work.acme-issue") == "7"


@pytest.mark.spec("INSTALL-START-3", "INSTALL-START-11", "CONFIG-ADOPT-2", "CONFIG-ADOPT-3", "CONFIG-ADOPT-4")
@pytest.mark.parametrize(
    "prefixes,bindings",
    [
        (["acme/delivery", "other/delivery"], ["acme-issue"]),
        (["acme/delivery"], ["acme-issue", "other-issue"]),
        (["acme/delivery", "other/delivery"], ["acme-issue", "other-issue"]),
        (["acme/delivery"], ["acme-issue"]),
        (["acme/delivery"], []),
        ([], ["acme-issue"]),
        ([], []),
    ],
)
def test_record_keys_default_without_history_preserve_single_candidates_and_ask_only_for_competing_candidates(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    prefixes: list[str],
    bindings: list[str],
) -> None:
    for binding in bindings:
        run_git(repo, "config", f"branch.agents/work.{binding}", "7")
    monkeypatch.setattr(install.splice_common, "repository", lambda _root: "octo/app")
    monkeypatch.setattr(
        setup,
        "gh",
        lambda *args, **_kw: (
            ([{"headRefOid": "a" * 40}] if prefixes else [])
            if args[:2] == ("pr", "list")
            else [[{"context": f"{prefix}/queue"} for prefix in prefixes]]
        ),
    )
    args = ["--target", str(repo), "--commit", COMMIT]
    assert install.install_main(args) == 0
    preview = records(capsys)
    keys = {line["recordKey"]: line for line in preview if "recordKey" in line}
    expected = {
        "delivery.statusPrefix": prefixes[0] if len(prefixes) == 1 else None if prefixes else "splice/delivery",
        "issueBindingKey": bindings[0] if len(bindings) == 1 else None if bindings else "splice-issue",
    }
    assert {key: line["proposed"] for key, line in keys.items()} == expected
    assert keys["delivery.statusPrefix"]["candidates"] == sorted(prefixes)
    assert keys["issueBindingKey"]["candidates"] == sorted(bindings)
    questions = {line["recordKey"] for line in preview if "question" in line}
    assert not (repo / ".splice").exists() and run_git(repo, "status", "--porcelain") == ""
    assert ("delivery.statusPrefix" in questions) == (len(prefixes) > 1)
    assert ("issueBindingKey" in questions) == (len(bindings) > 1)
    if questions:
        assert approved(install.install_main, [*args, "--apply"]) == 2
        assert "resolve record keys" in records(capsys)[-1]["error"]
        assert not (repo / ".splice").exists() and run_git(repo, "status", "--porcelain") == ""
        assert approved(install.install_main, [*args, "--apply", *RECORD_KEYS]) == 0
        expected = {"delivery.statusPrefix": "splice/delivery", "issueBindingKey": "splice-issue"}
    else:
        assert approved(install.install_main, [*args, "--apply"]) == 0
    records(capsys)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["delivery"]["statusPrefix"] == expected["delivery.statusPrefix"]
    assert config["issueBindingKey"] == expected["issueBindingKey"]


@pytest.mark.spec("CONFIG-ADOPT-3", "INSTALL-START-3")
def test_setup_persists_approved_keys_only_on_apply(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup_config(repo)
    shutil.copytree(TEMPLATE, repo / install.TEMPLATES_PATH)  # setup seeds from SPLICE's installed templates
    before = (repo / ".splice/config.json").read_text()
    args = ["--target", str(repo), "--status-prefix", "acme/delivery", "--issue-binding-key", "acme-issue"]
    assert install.setup_main(args) == 0
    records(capsys)
    assert (repo / ".splice/config.json").read_text() == before
    assert approved(install.setup_main, [*args, "--apply"]) == 0
    records(capsys)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["issueBindingKey"] == "acme-issue" and config["delivery"]["statusPrefix"] == "acme/delivery"


@pytest.mark.spec("CLI-SETUP-1")
@pytest.mark.parametrize("installed,apply", [(False, True), (True, False)])
def test_proposed_configuration_cannot_authorize_writes_or_override_an_installation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    installed: bool,
    apply: bool,
) -> None:
    if installed:
        setup_config(tmp_path)
    monkeypatch.setattr(setup, "gh", lambda *_args, **_kw: pytest.fail("must refuse before GitHub access"))
    assert (
        setup.main(
            [
                "labels",
                "--target",
                str(tmp_path),
                "--proposed-config",
                '{"schemaVersion": 1}',
                *(["--apply"] if apply else []),
            ]
        )
        == 2
    )
    assert "only for a preview before installation" in records(capsys)[0]["error"]


class ProjectAPI:
    def __init__(self, *, board: bool = False, kind: str = "User") -> None:
        self.board = board
        self.kind = kind
        self.queries: list[tuple[str, dict[str, Any]]] = []
        self.requests: list[tuple[tuple[str, ...], dict[str, Any] | None]] = []
        self.selected: list[int] = []
        self.workflow_enabled: bool | None = False
        self.current = {
            "id": "P_4",
            "title": "Delivery",
            "number": 4,
            "url": "https://example.test/4",
            "field": {
                "id": "F",
                "options": [{"id": f"o{i}", "name": name} for i, (name, _, _) in enumerate(setup.LANES)],
            },
            "fields": {
                "nodes": [
                    {**field, "id": field["name"], "options": [{"name": option} for option in field.get("options", [])]}
                    for field in setup.profile_fields({})
                ],
                "pageInfo": {"hasNextPage": False},
            },
        }

    def view(self) -> dict[str, Any]:
        # Recorded GitHub response shape (2026-12-09); IDs are synthetic.
        return {
            "id": "V_2",
            "name": "Board",
            "layout": "BOARD_LAYOUT",
            "verticalGroupByFields": {"nodes": [{"id": "F", "name": "Status"}]},
        }

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        self.queries.append((query, variables))
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": self.kind, "id": "U_1"}}
        if "items(first:100" in query:
            return {"node": {"items": {"nodes": [], "pageInfo": {"hasNextPage": False}}}}
        if "projectsV2(first:2)" in query:
            return {"repository": {"projectsV2": {"nodes": [{"number": 4, "owner": {"login": "octo"}}]}}}
        if "workflows(first:100" in query:
            if self.workflow_enabled is None:
                raise setup.SetupError("Project workflows unreadable")
            return {
                "node": {
                    "url": self.current["url"],
                    "workflows": {
                        "nodes": [
                            {
                                "name": "Auto-add sub-issues to project",
                                "enabled": self.workflow_enabled,
                                "number": 4,
                            }
                        ],
                        "pageInfo": {"hasNextPage": False},
                    },
                }
            }
        if "views(first:100" in query:
            return {
                "node": {"views": {"nodes": [self.view()] if self.board else [], "pageInfo": {"hasNextPage": False}}}
            }
        if "ProjectV2View" in query:
            return {"node": self.view()}
        if "projectV2(number" in query:
            self.selected.append(variables["number"])
            return {"user" if self.kind == "User" else "organization": {"projectV2": self.current}}
        if "createProjectV2(input:" in query:
            self.current = copy.deepcopy(self.current)
            self.current.update(id="P_5", number=5, url="https://example.test/5", title=variables["title"])
            self.current["field"]["options"] = [{"id": "todo", "name": "Todo"}]
            return {"createProjectV2": {"projectV2": {"number": 5}}}
        if "updateProjectV2Field(" in query:
            self.current["field"]["options"] = [
                {**option, "id": f"new-{i}"} for i, option in enumerate(variables["options"])
            ]
            return {"updateProjectV2Field": {"projectV2Field": {"id": "F"}}}
        if "mutation" in query:
            return {}
        return {"node": self.current}

    def gh(self, *args: str, data: dict[str, Any] | None = None, **_kwargs: Any) -> Any:
        self.requests.append((args, data))
        if args[:2] == ("api", "graphql"):
            assert data is not None
            query = data["query"]
            if "verticalGroupByFields" in query and "... on ProjectV2FieldCommon" not in query:
                # GitHub's 2026-12-09 response, with query-specific paths and locations omitted.
                return {
                    "errors": [
                        {
                            "extensions": {
                                "code": "selectionMismatch",
                                "nodeName": "ProjectV2FieldConfiguration",
                            },
                            "message": "Selections can't be made directly on unions "
                            "(see selections on ProjectV2FieldConfiguration)",
                        }
                    ]
                }
            return {"data": self.graphql(query, **data["variables"])}
        if args[1] == "repos/octo/app":
            return {"node_id": "R_1"}
        if "/issues?state=all" in args[1]:
            return []
        if "/fields?" in args[1]:
            return [[{"id": 457475270, "node_id": "F", "name": "Status", "data_type": "single_select"}]]
        assert args[1].endswith("/views") and "--method" in args
        self.board = True
        return {
            "id": 54162802,
            "number": 2,
            "node_id": "V_2",
            "name": "Board",
            "layout": "board",
            "vertical_group_by": [457475270],
        }

    def bind(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(setup, "repo_of", lambda _root: "octo/app")
        monkeypatch.setattr(setup, "gh", self.gh)


def assert_workflow_guidance(lines: list[dict[str, Any]], url: str, expected: bool) -> None:
    guidance = [line for line in lines if line.get("recommendation") == "auto-add-sub-issues"]
    assert bool(guidance) is expected
    if not expected:
        assert "Auto-add sub-issues to project" not in json.dumps(lines)
    if expected:
        assert len(guidance) == 1
        detail = guidance[0]["detail"]
        assert "Auto-add sub-issues to project" in detail
        assert "turn off" in detail and "Workflows" in detail and url in detail
        assert "aren't contracts" in detail and "outside the delivery lanes" in detail


@pytest.mark.spec("INSTALL-START-10")
@pytest.mark.parametrize("enabled", [True, False, None], ids=["enabled", "disabled", "unreadable"])
@pytest.mark.parametrize("board", [False, True], ids=["created-board", "existing-board"])
@pytest.mark.parametrize("mode", ["new", "maintenance", "reinstall"])
def test_project_apply_advises_without_writing_workflows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    enabled: bool | None,
    board: bool,
    mode: str,
) -> None:
    target = setup_config(tmp_path, project={"number": 4} if mode == "maintenance" else None)
    api = ProjectAPI(board=board)
    api.workflow_enabled = enabled
    api.bind(monkeypatch)
    code = setup.main(
        ["project", "--target", str(target), "--apply", *(["--number", "4"] if mode == "reinstall" else [])]
    )
    if mode == "reinstall" and not board:
        assert code == 2
        assert "omit the Project number" in records(capsys)[-1]["error"]
        assert not any("mutation" in query for query, _ in api.queries)
        assert all("--method" not in args for args, _ in api.requests)
        return
    assert code == 0
    assert api.board is (board or mode != "reinstall")
    suffix = "/workflows" if enabled is None else "/workflows/4"
    assert_workflow_guidance(records(capsys), api.current["url"] + suffix, api.board and enabled is not False)
    assert not any("mutation" in query and "Workflow" in query for query, _ in api.queries)
    assert not any("/workflows" in args[1] and "--method" in args for args, _ in api.requests)


@pytest.mark.spec("INSTALL-START-10")
@pytest.mark.parametrize("enabled", [True, False, None], ids=["enabled", "disabled", "unreadable"])
def test_doctor_workflow_recommendation_never_changes_readiness(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    enabled: bool | None,
) -> None:
    api = ProjectAPI(board=True)
    setup_config(
        repo,
        project={
            "id": "P_4",
            "url": api.current["url"],
            "statusField": {
                "id": "F",
                "options": {option["name"]: option["id"] for option in api.current["field"]["options"]},
            },
        },
    )
    api.bind(monkeypatch)
    real = subprocess.run

    def command(args: list[str], **kwargs: Any) -> Any:
        if args[:3] == ["gh", "auth", "status"]:
            return subprocess.CompletedProcess(args, 0, "", "")
        if args[:3] == ["gh", "label", "list"]:
            labels = [{"name": name} for name in install.DEFAULT_LABELS.values()]
            return subprocess.CompletedProcess(args, 0, json.dumps(labels), "")
        return real(args, **kwargs)

    monkeypatch.setattr(install.subprocess, "run", command)
    monkeypatch.setattr(install, "required_check_status", lambda *_args: (True, "configured"))
    monkeypatch.setattr(install, "contract_intake_status", lambda *_args: (True, "none"))
    monkeypatch.setattr(setup, "usage_field_status", lambda *_args: (True, "configured"))
    install.git_hook(repo)
    baseline_code = install.doctor(repo)
    baseline = records(capsys)
    api.queries.clear()
    api.requests.clear()
    api.workflow_enabled = enabled
    assert install.doctor(repo) == baseline_code
    shown = records(capsys)
    assert_workflow_guidance(shown, api.current["url"] + "/workflows/4", enabled is True)
    assert [line for line in shown if "check" in line or "finalize-setup" in line] == [
        line for line in baseline if "check" in line or "finalize-setup" in line
    ]
    assert not any("mutation" in query for query, _ in api.queries)
    assert all("--method" not in args for args, _ in api.requests)
    assert any("workflows(first:100" in query for query, _ in api.queries)


@pytest.mark.spec("INSTALL-START-10")
def test_workflow_guidance_paginates_and_links_the_workflows_page_without_a_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cursors = []

    def graphql(query: str, **variables: Any) -> dict[str, Any]:
        assert "mutation" not in query
        cursors.append(variables["cursor"])
        return {
            "node": {
                "url": "https://example.test/4",
                "workflows": {
                    "nodes": []
                    if variables["cursor"] is None
                    else [{"name": "Auto-add sub-issues to project", "enabled": True}],
                    "pageInfo": {"hasNextPage": variables["cursor"] is None, "endCursor": "next"},
                },
            }
        }

    monkeypatch.setattr(setup, "graphql", graphql)
    guidance = setup.auto_add_subissues_guidance({"id": "P_4"}, setup=True)
    assert guidance is not None
    assert_workflow_guidance([guidance], "https://example.test/4/workflows", True)
    assert cursors == [None, "next"]


@pytest.mark.spec("INSTALL-PROJECT-1", "INSTALL-PROJECT-2", "INSTALL-START-5", "CLI-SETUP-6")
@pytest.mark.parametrize("board", [False, True])
def test_numbered_reinstall_records_existing_ids_without_project_or_record_writes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    board: bool,
) -> None:
    target = setup_config(tmp_path)
    original_config = (target / ".splice/config.json").read_bytes()
    api = ProjectAPI(board=board)
    api.bind(monkeypatch)
    before = copy.deepcopy(api.current)
    for apply in (False, True):
        code = setup.main(["project", "--number", "4", "--target", str(target), *(["--apply"] if apply else [])])
        shown = records(capsys)
        if not board:
            assert code == 2
            assert "omit the Project number" in shown[-1]["error"]
            assert (target / ".splice/config.json").read_bytes() == original_config
        else:
            assert code == 0
            assert any(line.get("project") == before["url"] and line["action"] == "use" for line in shown)
        assert not any("view" in line for line in shown)
        assert api.current == before
        assert not any("mutation" in query or "items(" in query for query, _ in api.queries)
        assert any("views(" in query for query, _ in api.queries)
        assert all("--method" not in args and "/issues" not in args[1] for args, _ in api.requests)
        if not apply:
            assert (target / ".splice/config.json").read_bytes() == original_config
    if not board:
        return
    configured = json.loads((target / ".splice/config.json").read_text())["project"]
    assert configured == {
        "owner": "octo",
        "number": 4,
        "id": before["id"],
        "url": before["url"],
        "statusField": {
            "id": before["field"]["id"],
            "options": {option["name"]: option["id"] for option in before["field"]["options"]},
        },
    }


@pytest.mark.spec("INSTALL-PROJECT-3", "CLI-SETUP-7")
@pytest.mark.parametrize("defect", ["lanes", "missing-status", "missing-field", "field-type", "field-options"])
@pytest.mark.parametrize("apply", [False, True])
def test_non_splice_numbered_project_is_refused_before_any_write(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    defect: str,
    apply: bool,
) -> None:
    target = setup_config(tmp_path)
    original_config = (target / ".splice/config.json").read_bytes()
    api = ProjectAPI()
    if defect == "lanes":
        api.current["field"]["options"] = [{"id": name, "name": name} for name in ("Todo", "Doing", "Done")]
    elif defect == "missing-status":
        api.current["field"] = None
    elif defect == "missing-field":
        api.current["fields"]["nodes"].pop()
    elif defect == "field-type":
        api.current["fields"]["nodes"][0]["dataType"] = "TEXT"
    else:
        api.current["fields"]["nodes"][0]["options"] = [{"name": "low"}]
    api.bind(monkeypatch)
    before = copy.deepcopy(api.current)
    assert setup.main(["project", "--number", "4", "--target", str(target), *(["--apply"] if apply else [])]) == 2
    assert "omit the Project number" in records(capsys)[-1]["error"]
    assert api.current == before and (target / ".splice/config.json").read_bytes() == original_config
    assert not any("mutation" in query or "items(" in query or "views(" in query for query, _ in api.queries)
    assert all("--method" not in args and "/issues" not in args[1] for args, _ in api.requests)


@pytest.mark.spec(
    "INSTALL-INIT-2",
    "INSTALL-PROJECT-1",
    "INSTALL-START-4",
    "INSTALL-START-5",
    "INSTALL-START-9",
    "CLI-SETUP-2",
)
def test_new_project_apply_leaves_the_existing_board_and_history_uninspected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = setup_config(tmp_path)
    api = ProjectAPI()
    api.current["field"]["options"] = [{"id": "custom", "name": "Custom process lane"}]
    existing = api.current
    before = copy.deepcopy(existing)
    api.bind(monkeypatch)
    assert setup.main(["project", "--target", str(target), "--apply"]) == 0
    result = records(capsys)
    assert any(line.get("name") == "SPLICE - app" and line["action"] == "created" for line in result)
    assert existing == before
    assert api.selected == [5, 5]
    assert not any("projectsV2(first:" in query or "items(" in query for query, _ in api.queries)
    assert not any("/issues" in args[1] for args, _ in api.requests)
    assert [option["name"] for option in api.current["field"]["options"]] == [name for name, _, _ in setup.LANES]
    config = json.loads((target / ".splice/config.json").read_text())
    assert config["project"]["id"] == "P_5" and config["project"]["number"] == 5
    assert api.board


@pytest.mark.spec("INSTALL-START-5", "INSTALL-DOCTOR-14", "CLI-SETUP-1", "CLI-SETUP-2")
def test_existing_status_board_preview_replays_github_union_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = ProjectAPI(board=True)
    api.bind(monkeypatch)
    result = setup.main(
        ["project", "--number", "4", "--target", str(tmp_path), "--proposed-config", '{"schemaVersion": 1}']
    )
    preview = records(capsys)
    assert not any("error" in line for line in preview), preview
    assert result == 0
    assert not any("view" in line for line in preview)
    assert any(line.get("project") == api.current["url"] for line in preview)
    assert setup.project_status(
        {
            "project": {
                "id": "P_4",
                "statusField": api.current["field"]
                | {"options": {option["name"]: option["id"] for option in api.current["field"]["options"]}},
            }
        }
    ) == (
        True,
        "Delivery (#4) https://example.test/4",
    )
    assert not (tmp_path / ".splice").exists()
    assert not any("mutation" in query for query, _ in api.queries)
    assert all("--method" not in args for args, _ in api.requests)


@pytest.mark.spec("BUDGET-USAGE-13", "INSTALL-START-1")
def test_tier_migration_preview_reports_each_field_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = ProjectAPI(board=True)
    monkeypatch.setattr(setup, "has_status_board", lambda *_args: True)
    tier = next(field for field in api.current["fields"]["nodes"] if field["name"] == "Tier")
    tier["options"] = [
        {"id": name, "name": name, "color": "GRAY", "description": ""} for name in ("low", "medium", "high")
    ]
    api.bind(monkeypatch)
    original = api.graphql

    def graphql(query: str, **variables: Any) -> dict[str, Any]:
        if 'fieldValueByName(name:"Tier")' in query:
            return {
                "node": {
                    "items": {
                        "nodes": [{"id": "I_1", "fieldValueByName": {"optionId": "medium", "name": "medium"}}],
                        "pageInfo": {"hasNextPage": False, "endCursor": "MQ"},
                    }
                }
            }
        return original(query, **variables)

    monkeypatch.setattr(api, "graphql", graphql)
    assert setup.project(tmp_path, apply=False, number=None, title="SPLICE", config={"project": {"number": 4}}) == 0
    preview = records(capsys)
    fields = [line["field"] for line in preview if "field" in line]
    assert len(fields) == len(set(fields)), preview
    shown = next(line for line in preview if line.get("field") == "Tier")
    assert shown["action"] == "migrate"
    assert [option["name"] for option in shown["options"]] == ["routine", "standard", "critical"]
    assert [(item["from"], item["to"]) for item in shown["selections"]] == [("medium", "standard")]
    assert all(not line.get("applied", False) for line in preview)
    assert not any("mutation" in query for query, _ in api.queries)
    assert all("--method" not in args for args, _ in api.requests)


@pytest.mark.spec("INSTALL-START-4", "INSTALL-START-9", "CLI-SETUP-2")
@pytest.mark.parametrize("explicit,recorded,expected", [(None, None, None), (7, None, 7), (None, 8, 8)])
def test_new_project_is_proposed_without_overriding_explicit_or_recorded_selection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    explicit: int | None,
    recorded: int | None,
    expected: int | None,
) -> None:
    target = setup_config(tmp_path, project={"number": recorded} if recorded else None)
    before = (target / ".splice/config.json").read_bytes()
    api = ProjectAPI(board=True)
    api.bind(monkeypatch)
    assert (
        setup.main(
            [
                "project",
                "--target",
                str(target),
                *(["--number", str(explicit)] if explicit is not None else []),
            ]
        )
        == 0
    )
    assert api.selected == ([expected] if expected is not None else [])
    preview = records(capsys)
    if expected is None:
        assert any(line.get("project") == "SPLICE - app" and line["action"] == "create" for line in preview)
    else:
        assert any(line.get("name") == "Delivery" and line["number"] == 4 for line in preview)
    assert not any("projectsV2(first:" in query for query, _ in api.queries)
    assert not any("mutation" in query for query, _ in api.queries)
    assert all("--method" not in args for args, _ in api.requests)
    assert (target / ".splice/config.json").read_bytes() == before


@pytest.mark.spec("INSTALL-START-9")
def test_project_cli_preserves_an_explicit_title(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = ProjectAPI()
    api.bind(monkeypatch)
    assert (
        setup.main(
            [
                "project",
                "--target",
                str(tmp_path),
                "--title",
                "Custom delivery board",
                "--proposed-config",
                '{"schemaVersion": 1}',
            ]
        )
        == 0
    )
    preview = records(capsys)
    assert any(line.get("project") == "Custom delivery board" and line["action"] == "create" for line in preview)


@pytest.mark.spec("INSTALL-START-9")
def test_installer_project_step_creates_the_repository_specific_title(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    installer_path = ROOT / "installer/skills/splice-init/scripts/splice_init.py"
    module_spec = importlib.util.spec_from_file_location("splice_init", installer_path)
    assert module_spec is not None and module_spec.loader is not None
    installer = importlib.util.module_from_spec(module_spec)
    monkeypatch.setitem(sys.modules, "splice_init", installer)
    module_spec.loader.exec_module(installer)
    target = setup_config(tmp_path)
    api = ProjectAPI()
    api.bind(monkeypatch)
    commands: list[tuple[str, ...]] = []

    def release(_self: Any, *args: str, entry: Path | None = None) -> tuple[int, str]:
        commands.append(args)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = setup.main(list(args[1:]))
        return code, out.getvalue()

    monkeypatch.setattr(installer.Init, "splice", release)
    monkeypatch.setattr(installer.Init, "commit", lambda *_args: None)
    monkeypatch.setattr(installer.Init, "on_setup_branch", lambda *_args: None)
    monkeypatch.setattr(installer.Init, "require_clean", lambda *_args: None)
    init = installer.Init(root=target, args=None, state={"version": "1.0.0", "options": {}})
    installer.project(init)
    assert all("--title" not in command for command in commands)
    shown = capsys.readouterr().out.splitlines()
    assert shown[0] == (
        "✓ 2.4 Project: previewed a new Project SPLICE - app with the six delivery lanes, usage fields and a Board "
        "with Status columns"
    )
    assert shown[1].startswith("✓ 2.4 Project: created SPLICE - app (#")


@pytest.mark.spec("INSTALL-START-5", "CLI-SETUP-3")
@pytest.mark.parametrize("kind", ["User", "Organization"])
def test_board_is_previewed_then_created_by_rest_and_independently_read_back_with_graphql(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    target = setup_config(tmp_path, project={"number": 4})
    api = ProjectAPI(kind=kind)
    api.bind(monkeypatch)
    assert setup.project(target, apply=False, number=None, title="SPLICE") == 0
    assert not api.board and not any("--method" in args for args, _ in api.requests)
    assert any(line.get("view") == "Board" and line["action"] == "create" for line in records(capsys))
    assert setup.project(target, apply=True, number=None, title="SPLICE") == 0
    records(capsys)
    writes = [(args, data) for args, data in api.requests if "--method" in args]
    scope = "users" if kind == "User" else "orgs"
    assert len(writes) == 1 and writes[0][0][1] == f"{scope}/octo/projectsV2/4/views"
    assert writes[0][1] == {"name": "Board", "layout": "board", "vertical_group_by": [457475270]}
    assert any("ProjectV2View" in query and variables == {"view": "V_2"} for query, variables in api.queries)
    assert setup.project(target, apply=True, number=None, title="SPLICE") == 0
    records(capsys)
    assert len([args for args, _ in api.requests if "--method" in args]) == 1


@pytest.mark.spec("INSTALL-START-5", "CLI-SETUP-3")
def test_board_readback_mismatch_is_an_explicit_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = ProjectAPI()
    api.bind(monkeypatch)
    monkeypatch.setattr(
        api,
        "view",
        lambda: {
            "name": "Board",
            "layout": "BOARD_LAYOUT",
            "verticalGroupByFields": {"nodes": [{"id": "OTHER"}]},
        },
    )
    with pytest.raises(setup.SetupError, match="Board readback"):
        setup.ensure_board(api.current, "octo", "User", apply=True)


@pytest.mark.spec("INSTALL-START-5", "INSTALL-DOCTOR-14")
def test_a_same_named_board_with_other_columns_does_not_hide_a_paginated_status_board(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cursors = []

    def graphql(_query: str, **variables: Any) -> Any:
        cursors.append(variables["cursor"])
        if variables["cursor"] is None:
            return {
                "node": {
                    "views": {
                        "nodes": [
                            {
                                "name": "Board",
                                "layout": "BOARD_LAYOUT",
                                "verticalGroupByFields": {"nodes": [{"id": "OTHER"}]},
                            },
                        ],
                        "pageInfo": {"hasNextPage": True, "endCursor": "next"},
                    }
                }
            }
        return {
            "node": {
                "views": {
                    "nodes": [
                        {
                            "name": "Delivery lanes",
                            "layout": "BOARD_LAYOUT",
                            "verticalGroupByFields": {"nodes": [{"id": "F"}]},
                        },
                    ],
                    "pageInfo": {"hasNextPage": False},
                }
            }
        }

    monkeypatch.setattr(setup, "graphql", graphql)
    assert setup.has_status_board("P_4", "F")
    assert cursors == [None, "next"]


@pytest.mark.spec("INSTALL-DOCTOR-14", "INSTALL-DOCTOR-19")
@pytest.mark.parametrize("board", [False, True])
def test_doctor_identifies_the_project_and_reports_missing_status_board(
    monkeypatch: pytest.MonkeyPatch,
    board: bool,
) -> None:
    api = ProjectAPI(board=board)
    api.bind(monkeypatch)
    passed, detail = setup.project_status(
        {
            "project": {
                "id": "P_4",
                "statusField": {
                    "id": "F",
                    "options": {option["name"]: option["id"] for option in api.current["field"]["options"]},
                },
            }
        }
    )
    assert passed is board and "Delivery (#4) https://example.test/4" in detail
    if not board:
        assert "no Board view grouped by Status" in detail and "github-setup project" in detail
    assert not any("mutation" in query for query, _ in api.queries)
    assert all(args[:2] == ("api", "graphql") for args, _ in api.requests)


@pytest.mark.spec("INSTALL-DOCTOR-14", "INSTALL-DOCTOR-19")
def test_doctor_outputs_the_observed_project_identity_and_board_failure(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = ProjectAPI()
    setup_config(
        repo,
        project={
            "id": "P_4",
            "statusField": {
                "id": "F",
                "options": {option["name"]: option["id"] for option in api.current["field"]["options"]},
            },
        },
    )
    api.bind(monkeypatch)
    real = subprocess.run

    def command(args: list[str], **kwargs: Any) -> Any:
        if args[:3] == ["gh", "auth", "status"]:
            return subprocess.CompletedProcess(args, 0, "", "")
        if args[:3] == ["gh", "label", "list"]:
            return subprocess.CompletedProcess(args, 0, "[]", "")
        return real(args, **kwargs)

    monkeypatch.setattr(install.subprocess, "run", command)
    monkeypatch.setattr(install, "required_check_status", lambda *_args: (True, "configured"))
    monkeypatch.setattr(install, "contract_intake_status", lambda *_args: (True, "none"))
    monkeypatch.setattr(setup, "usage_field_status", lambda *_args: (True, "configured"))
    assert install.doctor(repo) == 1
    checks = {line["check"]: line for line in records(capsys) if "check" in line}
    assert checks["project"] == {
        "check": "project",
        "ok": False,
        "detail": "Delivery (#4) https://example.test/4: no Board view grouped by Status; preview github-setup project",
    }


@pytest.mark.spec("INSTALL-START-6", "CLI-SETUP-4")
def test_label_preview_reports_only_actual_metadata_differences_and_apply_skips_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = setup_config(tmp_path)
    writes = []
    labels = [
        {"name": name, "color": color.upper(), "description": description}
        for name, color, description in setup.LABELS.values()
    ]
    labels[0]["description"] = "previous description"
    labels.pop()

    def gh(*args: str, **_kwargs: Any) -> Any:
        if "--slurp" in args:
            return [labels]
        writes.append(args)
        return {}

    monkeypatch.setattr(setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(setup, "gh", gh)
    for apply in (False, True):
        assert setup.labels(target, apply=apply) == 0
        lines = {line["label"]: line for line in records(capsys)}
        assert lines["agent-ready"]["action"] == "unchanged"
        assert lines["agent-intake"]["changes"] == {
            "description": {
                "current": "previous description",
                "proposed": setup.LABELS["intake"][2],
            }
        }
        assert lines["splice-upgrade"]["action"] == "create"
        assert len(writes) == (2 if apply else 0)


@pytest.mark.spec("INSTALL-START-7", "CLI-SETUP-5")
@pytest.mark.parametrize("enabled,fixes", [(True, False), (False, True)])
def test_alerts_read_both_settings_and_only_apply_real_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    enabled: bool,
    fixes: bool,
) -> None:
    calls = []
    monkeypatch.setattr(setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(setup, "alerts_enabled", lambda _repo: enabled)

    def gh(*args: str, **_kwargs: Any) -> Any:
        calls.append(args)
        return {"enabled": fixes}

    monkeypatch.setattr(setup, "gh", gh)
    for apply in (False, True):
        calls.clear()
        assert setup.alerts(tmp_path, apply=apply) == 0
        shown = records(capsys)[0]
        assert shown["dependabotAlerts"]["action"] == ("unchanged" if enabled else "enable")
        assert shown["automatedSecurityFixes"]["action"] == ("disable" if fixes else "unchanged")
        assert calls[0] == ("api", "repos/octo/app/automated-security-fixes")
        assert len(calls) == (3 if apply and not enabled else 1)


@pytest.mark.spec("CLI-SETUP-5", "INSTALL-START-7")
@pytest.mark.parametrize("status,expected", [(204, True), (404, False), (403, None)])
def test_alerts_http_read_distinguishes_disabled_from_permission_failure(
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    expected: bool | None,
) -> None:
    monkeypatch.setattr(
        setup.subprocess,
        "run",
        lambda *_args, **_kw: subprocess.CompletedProcess(
            [],
            0 if status == 204 else 1,
            f"HTTP/2.0 {status}\r\n\r\n",
            "permission denied" if status == 403 else "",
        ),
    )
    if expected is None:
        with pytest.raises(setup.SetupError, match="cannot read Dependabot alerts"):
            setup.alerts_enabled("octo/app")
    else:
        assert setup.alerts_enabled("octo/app") is expected


@pytest.mark.spec("INSTALL-START-8", "ASSIST-DOCTOR-2")
def test_assistant_guidance_requires_preview_and_approval_for_its_board_repair() -> None:
    guidance = (ROOT / "kit/.github/skills/splice-factory-assistant/references/dispatch.md").read_text()
    assert "no Board view grouped by Status" in guidance
    assert "preview `github-setup project`" in guidance
    assert "only on the human's explicit approval" in guidance
    assert "`github-setup project --apply` itself" in guidance
    assert "without approval, create nothing" in guidance
    assert "Other repairs still follow the normal contract rules" in guidance

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_install import COMMIT, RECORD_KEYS, release_source, setup_config

from conftest import ROOT, run_git
from delivery import github_setup as setup
from delivery import install
from delivery import lane_migration as migration


def records(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.mark.spec("INSTALL-INIT-1", "CLI-SETUP-1", "INSTALL-START-4", "INSTALL-START-5", "CLI-SETUP-2")
@pytest.mark.parametrize("other_lanes", [False, True])
def test_installer_previews_files_labels_linked_project_and_board_before_configuration_exists(
    repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    other_lanes: bool,
) -> None:
    source, _sha = release_source(tmp_path)
    monkeypatch.setenv("SPLICE_SOURCE", str(source))
    binary = tmp_path / "bin"
    binary.mkdir()
    calls = tmp_path / "calls.jsonl"
    monkeypatch.setenv("SETUP_CALLS", str(calls))
    monkeypatch.setenv("SETUP_OTHER_LANES", "1" if other_lanes else "0")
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
    elif "projectsV2(first:2)" in query:
        data = {"repository": {"projectsV2": {"nodes": [{"number": 4, "owner": {"login": "octo"}}]}}}
    elif "views(first:100" in query:
        data = {"node": {"views": {"nodes": [{"id": "V_1", "name": "Table", "layout": "TABLE_LAYOUT",
            "verticalGroupByFields": {"nodes": []}}], "pageInfo": {"hasNextPage": False}}}}
    elif "items(first:100" in query:
        data = {"node": {"items": {"nodes": [], "pageInfo": {"hasNextPage": False}}}}
    else:
        lanes = ["Draft", "Approved", "Working", "Input needed", "Merging", "Done"]
        if os.environ["SETUP_OTHER_LANES"] == "1":
            lanes = ["Todo", "Done"]
        data = {"user": {"projectV2": {"id": "P_4", "title": "Delivery", "number": 4,
            "url": "https://example.test/4", "field": {"id": "F",
            "options": [{"id": str(i), "name": lane} for i, lane in enumerate(lanes)]}}}}
    print(json.dumps({"data": data}))
else:
    raise SystemExit("unexpected gh call: " + repr(args))
"""
    )
    shim.chmod(0o755)
    monkeypatch.setenv("PATH", str(binary) + os.pathsep + os.environ["PATH"])
    before = run_git(repo, "status", "--porcelain")
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "installer/skills/splice-init/scripts/splice_init.py"),
            "--target",
            str(repo),
            *RECORD_KEYS,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    lines = [json.loads(line) for line in result.stdout.splitlines()]
    assert any(line.get("path") == ".splice/config.json" for line in lines)
    assert any(line.get("label") == "agent-intake" and line["action"] == "create" for line in lines)
    assert any(line.get("project") == "https://example.test/4" and line["name"] == "Delivery" for line in lines)
    assert any(line.get("view") == "Board" and line["action"] == "create" for line in lines)
    assert all(not line.get("applied", False) for line in lines)
    assert run_git(repo, "status", "--porcelain") == before
    assert not (repo / ".splice").exists()
    assert run_git(repo, "branch", "--show-current") == "main"
    assert all("--method" not in json.loads(line) for line in calls.read_text().splitlines())
    if other_lanes:
        preview = next(line["laneAdoption"] for line in lines if "laneAdoption" in line)
        assert [(lane["source"], lane["target"]) for lane in preview["lanes"]] == [("Todo", None), ("Done", "Done")]
        lane_map = tmp_path / "lanes.json"
        lane_map.write_text('{"Todo": "Draft", "Done": "Done"}\n')
        approved = subprocess.run(
            [
                sys.executable,
                str(ROOT / "installer/skills/splice-init/scripts/splice_init.py"),
                "--target",
                str(repo),
                "--lane-map",
                str(lane_map),
                *RECORD_KEYS,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert approved.returncode == 0, approved.stdout + approved.stderr
        assert not (repo / ".splice").exists()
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
    assert install.install_main(["--target", str(repo), "--commit", COMMIT, "--apply"]) == 0
    records(capsys)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["delivery"]["statusPrefix"] == "acme/delivery" and config["issueBindingKey"] == "acme-issue"
    assert any("/statuses?per_page=100" in args[1] for args in queries if args[0] == "api")
    assert run_git(repo, "config", "branch.agents/work.acme-issue") == "7"


@pytest.mark.spec("INSTALL-START-3", "CONFIG-ADOPT-2", "CONFIG-ADOPT-3")
@pytest.mark.parametrize(
    "prefixes,bound",
    [
        (["acme/delivery", "other/delivery"], True),
        (["acme/delivery"], False),
        ([], False),
    ],
)
def test_unresolved_keys_are_asked_and_block_writes_until_explicitly_resolved(
    repo: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    prefixes: list[str],
    bound: bool,
) -> None:
    if bound:
        run_git(repo, "config", "branch.agents/work.acme-issue", "7")
    monkeypatch.setattr(install.splice_common, "repository", lambda _root: "octo/app")
    monkeypatch.setattr(
        setup,
        "gh",
        lambda *args, **_kw: (
            [{"headRefOid": "a" * 40}]
            if args[:2] == ("pr", "list")
            else [[{"context": f"{prefix}/queue"} for prefix in prefixes]]
        ),
    )
    args = ["--target", str(repo), "--commit", COMMIT]
    assert install.install_main(args) == 0
    preview = records(capsys)
    questions = {line["recordKey"] for line in preview if "question" in line}
    assert ("delivery.statusPrefix" in questions) == (len(prefixes) != 1)
    assert ("issueBindingKey" in questions) is not bound
    assert install.install_main([*args, "--apply"]) == 2
    assert "resolve record keys" in records(capsys)[-1]["error"]
    assert not (repo / ".splice").exists() and run_git(repo, "status", "--porcelain") == ""
    assert install.install_main([*args, "--apply", *RECORD_KEYS]) == 0
    records(capsys)
    config = json.loads((repo / ".splice/config.json").read_text())
    assert config["delivery"]["statusPrefix"] == "splice/delivery" and config["issueBindingKey"] == "splice-issue"


@pytest.mark.spec("CONFIG-ADOPT-3", "INSTALL-START-3")
def test_setup_persists_approved_keys_only_on_apply(
    repo: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup_config(repo)
    before = (repo / ".splice/config.json").read_text()
    args = ["--target", str(repo), "--status-prefix", "acme/delivery", "--issue-binding-key", "acme-issue"]
    assert install.setup_main(args) == 0
    records(capsys)
    assert (repo / ".splice/config.json").read_text() == before
    assert install.setup_main([*args, "--apply"]) == 0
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
        if "views(first:100" in query:
            return {
                "node": {"views": {"nodes": [self.view()] if self.board else [], "pageInfo": {"hasNextPage": False}}}
            }
        if "ProjectV2View" in query:
            return {"node": self.view()}
        if "projectV2(number" in query:
            self.selected.append(variables["number"])
            return {"user" if self.kind == "User" else "organization": {"projectV2": self.current}}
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


@pytest.mark.spec("INSTALL-START-5", "INSTALL-DOCTOR-14", "CLI-SETUP-1", "CLI-SETUP-2")
def test_existing_status_board_preview_replays_github_union_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    api = ProjectAPI(board=True)
    api.bind(monkeypatch)
    result = setup.main(["project", "--target", str(tmp_path), "--proposed-config", '{"schemaVersion": 1}'])
    preview = records(capsys)
    assert not any("error" in line for line in preview), preview
    assert result == 0
    assert next(line for line in preview if line.get("view") == "Board")["action"] == "unchanged"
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
    assert setup.project(tmp_path, apply=False, number=4, title="SPLICE", config={}) == 0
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


@pytest.mark.spec("INSTALL-START-4", "CLI-SETUP-2")
@pytest.mark.parametrize("explicit,recorded,expected", [(None, None, 4), (7, None, 7), (None, 8, 8)])
def test_one_linked_project_is_proposed_without_overriding_explicit_or_recorded_selection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    explicit: int | None,
    recorded: int | None,
    expected: int,
) -> None:
    target = setup_config(tmp_path, project={"number": recorded} if recorded else None)
    before = (target / ".splice/config.json").read_bytes()
    api = ProjectAPI()
    api.bind(monkeypatch)
    assert setup.project(target, apply=False, number=explicit, title="SPLICE") == 0
    assert api.selected == [expected]
    assert any(line.get("name") == "Delivery" and line["number"] == 4 for line in records(capsys))
    assert not any("mutation" in query for query, _ in api.queries)
    assert all("--method" not in args for args, _ in api.requests)
    assert (target / ".splice/config.json").read_bytes() == before


@pytest.mark.spec("INSTALL-START-5", "CLI-SETUP-3")
@pytest.mark.parametrize("kind", ["User", "Organization"])
def test_board_is_previewed_then_created_by_rest_and_independently_read_back_with_graphql(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    target = setup_config(tmp_path)
    api = ProjectAPI(kind=kind)
    api.bind(monkeypatch)
    assert setup.project(target, apply=False, number=None, title="SPLICE") == 0
    assert not api.board and not any("--method" in args for args, _ in api.requests)
    assert any(line.get("view") == "Board" and line["action"] == "create" for line in records(capsys))
    digest = migration.preview(api.current, "octo/app", {}, {})["confirmation"]
    assert setup.project(target, apply=True, number=None, title="SPLICE", confirmation=digest) == 0
    records(capsys)
    writes = [(args, data) for args, data in api.requests if "--method" in args]
    scope = "users" if kind == "User" else "orgs"
    assert len(writes) == 1 and writes[0][0][1] == f"{scope}/octo/projectsV2/4/views"
    assert writes[0][1] == {"name": "Board", "layout": "board", "vertical_group_by": [457475270]}
    assert any("ProjectV2View" in query and variables == {"view": "V_2"} for query, variables in api.queries)
    digest = migration.preview(api.current, "octo/app", {}, {})["confirmation"]
    assert setup.project(target, apply=True, number=None, title="SPLICE", confirmation=digest) == 0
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

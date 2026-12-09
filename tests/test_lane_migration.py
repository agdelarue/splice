from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from delivery import common, github_setup, lifecycle
from delivery import lane_migration as migration
from delivery.github import Comment, Settings, UnavailableError, _lane


def record(source: str, target: str, *, issue: int = 1, kind: str = "approval", **extension: Any) -> str:
    data = lifecycle.new_record(
        kind,
        issue=issue,
        actor="assistant",
        owner=None,
        contract="sha256:" + "a" * 64,
        source="Draft",
        target="Approved",
        operation="00000000-0000-0000-0000-000000000001",
        approval={
            "revision": "sha256:" + "a" * 64,
            "decision": "approved",
            "authority": "human",
            "source": "synthetic decision",
            "delegation": None,
        },
        **extension,
    )
    data.update({"from": source, "to": target, "reason": "Ready Running Completed"})
    # Deliberately noncanonical formatting and escaped strings: migration must not reserialize the object.
    return lifecycle.MARKER + "\n```json\n" + json.dumps(data, indent=2) + "\n```\n"


class Board:
    def __init__(self, names: list[str]) -> None:
        self.project = {
            "id": "P",
            "field": {
                "id": "F",
                "options": [
                    {"id": str(index), "name": name, "color": "BLUE", "description": "retained"}
                    for index, name in enumerate(names)
                ],
            },
        }
        self.cards = [
            {
                "id": f"C{index}",
                "content": {"number": index + 10, "repository": {"nameWithOwner": "octo/app"}},
                "fieldValueByName": {"optionId": option["id"], "name": option["name"]},
            }
            for index, option in enumerate(self.project["field"]["options"])
        ]
        self.comments: list[dict[str, Any]] = []
        self.writes: list[tuple[str, Any]] = []
        self.pages: list[Any] = []

    def comment(self, body: str, *, issue: int = 1) -> dict[str, Any]:
        comment = {
            "id": len(self.comments) + 100,
            "issue": issue,
            "body": body,
            "user": {"login": "octo"},
            "html_url": f"https://example.test/issues/{issue}#comment-{len(self.comments) + 100}",
        }
        self.comments.append(comment)
        return comment

    def gh(self, *args: str, data: dict[str, Any] | None = None, **_kwargs: Any) -> Any:
        endpoint = args[1]
        if "/issues/comments/" in endpoint:
            comment = next(item for item in self.comments if str(item["id"]) == endpoint.rsplit("/", 1)[-1])
            if "--method" in args:
                self.writes.append(("comment", comment["id"]))
                comment["body"] = data["body"]
            return copy.deepcopy(comment)
        if endpoint.endswith("/issues?state=all&per_page=100"):
            # Include an open and a closed issue on distinct pages.
            return [[{"number": 1, "state": "open"}], [{"number": 2, "state": "closed"}]]
        if "/comments?" in endpoint:
            issue = int(endpoint.split("/issues/")[1].split("/")[0])
            return [[copy.deepcopy(item)] for item in self.comments if item["issue"] == issue]
        raise AssertionError(args)

    def graphql(self, query: str, **variables: Any) -> dict[str, Any]:
        if "items(first:100" in query:
            cursor = variables["cursor"]
            self.pages.append(cursor)
            visible = (
                self.cards
                if "archivedStates:[ARCHIVED,NOT_ARCHIVED]" in query
                else [card for card in self.cards if not card.get("isArchived")]
            )
            cards = visible[:1] if cursor is None else visible[1:]
            return {
                "node": {
                    "items": {
                        "nodes": copy.deepcopy(cards),
                        "pageInfo": {
                            "hasNextPage": cursor is None and len(visible) > 1,
                            "endCursor": "next",
                        },
                    }
                }
            }
        if "updateProjectV2ItemFieldValue" in query:
            self.writes.append(("selection", variables["item"]))
            card = next(card for card in self.cards if card["id"] == variables["item"])
            option = next(option for option in self.project["field"]["options"] if option["id"] == variables["option"])
            card["fieldValueByName"] = {"optionId": option["id"], "name": option["name"]}
            return {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": card["id"]}}}
        if "updateProjectV2Field" in query:
            options = [{**option, "id": option.get("id", "new-" + option["name"])} for option in variables["options"]]
            assert len({option["name"] for option in options}) == len(options)
            for card in self.cards:
                value = card["fieldValueByName"]
                if value:
                    saved = next(option for option in options if option["id"] == value["optionId"])
                    value["name"] = saved["name"]
            self.project["field"]["options"] = options
            self.writes.append(("options", copy.deepcopy(options)))
            return {"updateProjectV2Field": {"projectV2Field": {"id": "F", "options": copy.deepcopy(options)}}}
        raise AssertionError(query)

    def bind(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(github_setup, "gh", self.gh)
        monkeypatch.setattr(github_setup, "graphql", self.graphql)

    def plan(self, mapping: dict[str, str | None]) -> dict[str, Any]:
        return migration.preview(self.project, "octo/app", {}, mapping)


@pytest.mark.spec("REC-MIGRATE-1", "REC-MIGRATE-2", "REC-MIGRATE-4", "CLI-ADOPT-5", "INSTALL-MAP-6")
def test_record_migration_replaces_only_schema_lane_value_spans() -> None:
    body = record("Ready", "Completed")
    # Nested quoted content is not a schema-defined lane field and must survive unchanged.
    body = body.replace('"reason":', '"payload": {"from": "Running", "Ready": "Completed"},\n  "reason":')
    expected = body.replace('"from": "Ready"', '"from": "Approved"').replace('"to": "Completed"', '"to": "Done"')
    updated, sources = migration.record_edit(body, migration.UPGRADE_LANES)
    assert updated == expected and sources == {"Ready", "Completed"}
    assert migration.record_edit(updated, migration.UPGRADE_LANES) == (expected, set())
    escaped = body.replace('"Ready"', '"Rea\\u0064y"', 1)
    assert migration.record_edit(escaped, migration.UPGRADE_LANES)[0] == expected


@pytest.mark.spec(
    "INSTALL-LANES-1",
    "INSTALL-LANES-3",
    "INSTALL-LANES-4",
    "INSTALL-LANES-6",
    "REC-MIGRATE-3",
    "CLI-ADOPT-1",
    "INSTALL-MAP-5",
)
def test_upgrade_preview_then_in_place_apply_preserves_all_ids_and_closed_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    board = Board(list(migration.UPGRADE_LANES))
    board.bind(monkeypatch)
    board.comment(record("Ready", "Running"))
    board.comment(record("Completed", "Completed", issue=2), issue=2)
    before = copy.deepcopy((board.project, board.cards, board.comments))
    plan = board.plan(migration.UPGRADE_LANES)
    assert plan["affected_comments"] == 2 and board.writes == []
    assert plan["lanes"][0]["cards"] == 1 and board.pages == [None, "next"]
    assert sum(lane["comments"] for lane in plan["lanes"]) == 3
    assert (board.project, board.cards, board.comments) == before
    migration.confirm(plan, plan["confirmation"])
    ids = migration.apply(plan, board.project)
    assert ids == dict(zip(common.LANES, (str(index) for index in range(6)), strict=True))
    assert [card["fieldValueByName"]["optionId"] for card in board.cards] == [str(index) for index in range(6)]
    for previous, comment in zip(before[2], board.comments, strict=True):
        assert comment == {**previous, "body": migration.record_edit(previous["body"], migration.UPGRADE_LANES)[0]}
        lifecycle.parse_record(
            Comment(comment["id"], comment["html_url"], comment["body"], "octo", ""),
            comment["issue"],
            frozenset({"octo"}),
        )
    board.writes.clear()
    repeated = board.plan(migration.UPGRADE_LANES)
    assert repeated["affected_comments"] == 0
    migration.apply(repeated, board.project)
    assert board.writes == []


@pytest.mark.spec(
    "INSTALL-MAP-2", "INSTALL-MAP-3", "INSTALL-MAP-4", "INSTALL-MAP-8", "CLI-ADOPT-2", "CLI-ADOPT-3", "CLI-ADOPT-6"
)
def test_adoption_resolves_questions_binds_go_to_exact_counts_and_moves_before_removal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    board = Board(["Todo", "Waiting for supplier", "Done"])
    board.cards += [{**copy.deepcopy(board.cards[0]), "id": "extra"}]
    board.comment(record("Todo", "Waiting for supplier"))
    board.bind(monkeypatch)
    unresolved = board.plan({})
    assert [(lane["target"], lane["cards"]) for lane in unresolved["lanes"]] == [(None, 2), (None, 1), ("Done", 1)]
    with pytest.raises(github_setup.SetupError, match="unresolved"):
        migration.confirm(unresolved, unresolved["confirmation"])
    mapping = {"Todo": "Draft", "Waiting for supplier": "Draft", "Done": "Done"}
    plan = board.plan(mapping)
    assert [lane["comments"] for lane in plan["lanes"]] == [1, 1, 0]
    assert plan["affected_comments"] == 1
    board.cards.append({**copy.deepcopy(board.cards[1]), "id": "changed-since-go"})
    changed = board.plan(mapping)
    with pytest.raises(github_setup.SetupError, match="human go required"):
        migration.confirm(changed, plan["confirmation"])
    assert board.writes == []
    migration.confirm(changed, changed["confirmation"])
    migration.require_idle(changed, "octo/app")
    options = migration.apply(changed, board.project)
    assert options["Draft"] == "0" and options["Done"] == "2"
    assert [action for action, _ in board.writes][:3] == ["selection", "selection", "options"]
    assert all(card["fieldValueByName"] for card in board.cards)
    assert sum(card["fieldValueByName"]["name"] == "Draft" for card in board.cards) == 4
    board.writes.clear()
    again = board.plan(mapping)
    assert again["affected_comments"] == 0
    migration.apply(again, board.project)
    assert board.writes == []


@pytest.mark.spec("INSTALL-MAP-2", "INSTALL-MAP-4", "CLI-ADOPT-1", "CLI-ADOPT-3")
def test_archived_cards_are_counted_and_moved_before_their_source_option_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    board = Board(["Todo", "Backlog", "Done"])
    board.cards[1]["isArchived"] = True
    board.bind(monkeypatch)
    plan = board.plan({"Todo": "Draft", "Backlog": "Draft", "Done": "Done"})
    assert [lane["cards"] for lane in plan["lanes"]] == [1, 1, 1]
    migration.require_idle(plan, "octo/app")
    migration.apply(plan, board.project)
    assert board.cards[1]["fieldValueByName"]["name"] == "Draft"
    assert board.cards[1]["isArchived"] is True
    assert board.writes[0] == ("selection", "C1")


@pytest.mark.spec("INSTALL-MAP-2", "INSTALL-MAP-8", "CLI-ADOPT-6")
def test_current_lane_names_keep_their_meanings_instead_of_becoming_reapplied_source_aliases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    board = Board(["Todo", "Draft"])
    board.bind(monkeypatch)
    with pytest.raises(github_setup.SetupError, match="current lane Draft maps to itself"):
        board.plan({"Todo": "Draft", "Draft": "Approved"})
    assert board.writes == []
    mapping = {"Todo": "Draft", "Draft": "Draft"}
    plan = board.plan(mapping)
    migration.apply(plan, board.project)
    board.writes.clear()
    migration.apply(board.plan(mapping), board.project)
    assert board.writes == []


@pytest.mark.spec("INSTALL-LANES-2", "INSTALL-MAP-7", "CLI-ADOPT-4")
@pytest.mark.parametrize(
    "lane,reserved", [("Working", False), ("Input needed", False), ("Merging", False), ("Approved", True)]
)
def test_migration_refuses_all_other_activity_and_only_upgrade_exempts_itself(
    monkeypatch: pytest.MonkeyPatch,
    lane: str,
    reserved: bool,
) -> None:
    board = Board([lane])
    board.bind(monkeypatch)
    if reserved:
        body = record("Approved", "Approved", issue=10)
        data = json.loads(body.split("```json\n")[1].split("\n```")[0])
        data.update(
            kind="dispatch",
            dispatch={
                "phase": "reservation",
                "revision": data["contract"],
                "assistant": "agent-host-session://assistant",
                "token": "sha256:" + "b" * 64,
                "supersedes": None,
            },
        )
        board.comment(lifecycle.format_record(data), issue=10)
        # Include issue 10 in the synthetic repository's paginated issue listing.
        original = board.gh
        monkeypatch.setattr(
            github_setup,
            "gh",
            lambda *args, **kwargs: (
                [[{"number": 10}]] if args[1].endswith("/issues?state=all&per_page=100") else original(*args, **kwargs)
            ),
        )
    plan = board.plan({})
    with pytest.raises(github_setup.SetupError, match="upgrade-not-idle: active issues #10"):
        migration.require_idle(plan, "octo/app")
    assert board.writes == []
    migration.require_idle(plan, "octo/app", except_issue=10)


@pytest.mark.spec("CONFIG-MIGRATE-1", "INSTALL-LANES-7", "INSTALL-LANES-9", "PIN-INSTALL-4")
def test_additive_upgrade_keys_keep_old_engine_ids_without_touching_unrelated_configuration() -> None:
    options = {name: str(index) for index, name in enumerate(migration.UPGRADE_LANES)}
    original = {"project": {"id": "P", "statusField": {"id": "F", "options": options}}, "unrelated": {"retained": True}}
    text = json.dumps(original)
    updated = migration.additive_config(text)
    result = json.loads(updated)
    assert result["unrelated"] == original["unrelated"]
    assert all(result["project"]["statusField"]["options"][name] == option for name, option in options.items())
    assert all(
        result["project"]["statusField"]["options"][target] == options[source]
        for source, target in migration.UPGRADE_LANES.items()
    )
    assert migration.additive_config(updated) == updated
    cleaned = copy.deepcopy(result)
    for source, target in migration.UPGRADE_LANES.items():
        if source != target:
            del cleaned["project"]["statusField"]["options"][source]
    merged = common.merged_config(cleaned)
    assert Settings.from_config(merged, "octo/app").lane_field()[2] == {
        target: options[source] for source, target in migration.UPGRADE_LANES.items()
    }


@pytest.mark.spec("CONFIG-DELIVERY-4", "REC-FORMAT-8", "INSTALL-MAP-9", "LIFE-LANE-4")
def test_readers_reject_old_names_even_when_leftover_configuration_ids_match() -> None:
    config = copy.deepcopy(common.DEFAULTS)
    config["project"] = {
        "id": "P",
        "statusField": {
            "id": "F",
            "options": {
                **{lane: str(index) for index, lane in enumerate(common.LANES)},
                "Running": "conflict",
            },
        },
    }
    settings = Settings.from_config(config, "octo/app")
    assert "Running" not in settings.lane_field()[2]
    del config["project"]["statusField"]["options"]["Working"]
    with pytest.raises(UnavailableError, match="Working"):
        Settings.from_config(config, "octo/app").lane_field()
    with pytest.raises(ValueError):
        lifecycle.parse_record(Comment(1, "url", record("Running", "Completed"), "octo", ""), 1, frozenset({"octo"}))
    node = {"fieldValues": {"nodes": [{"field": {"id": "F"}, "optionId": "2", "name": "Running"}]}}
    with pytest.raises(UnavailableError, match="Invalid Status"):
        _lane(node, "F", {"Working": "2"})


@pytest.mark.spec("INSTALL-DOCTOR-14", "INSTALL-LANES-8", "INSTALL-MAP-1")
def test_doctor_names_differing_options_and_ignored_keys_without_migrating(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    board = Board(list(common.LANES))
    node = {**board.project, "title": "Delivery", "number": 4, "url": "https://example.test/4"}
    monkeypatch.setattr(github_setup, "graphql", lambda *_args, **_kwargs: {"node": node})
    monkeypatch.setattr(github_setup, "has_status_board", lambda *_args: True)
    config = {
        "project": {
            "id": "P",
            "statusField": {
                "id": "F",
                "options": {
                    **{option["name"]: option["id"] for option in node["field"]["options"]},
                    "Running": "ignored",
                },
            },
        }
    }
    passed, detail = github_setup.project_status(config)
    assert passed and "ignored leftover" in detail and "Running" in detail and "ordinary cleanup contract" in detail
    node["field"]["options"][0]["name"] = "Todo"
    passed, detail = github_setup.project_status(config)
    assert not passed and "Todo" in detail and "github-setup project" in detail
    assert board.writes == []

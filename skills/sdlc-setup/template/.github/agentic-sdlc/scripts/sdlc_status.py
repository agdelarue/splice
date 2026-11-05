#!/usr/bin/env python3
"""Read or write an issue's delivery lane (GitHub Project Status) with readback. Grants no authority."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from sdlc_common import LANES, BlockedError, Gh, load_config, repository

ITEMS = """query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){
issue(number:$number){id number state stateReason labels(first:50){nodes{name}}
projectItems(first:50,includeArchived:true){nodes{id isArchived project{id}
fieldValueByName(name:"Status"){... on ProjectV2ItemFieldSingleSelectValue{name}}}}}}}"""


def _project(config: dict[str, Any]) -> dict[str, Any]:
    project = config.get("project")
    if not isinstance(project, dict) or not project.get("id") or not isinstance(project.get("statusField"), dict):
        raise BlockedError("No GitHub Project is configured; run the sdlc-setup skill's project step")
    options = project["statusField"].get("options", {})
    missing = [lane for lane in LANES if lane not in options]
    if missing:
        raise BlockedError(f"Project Status field lacks lanes: {', '.join(missing)}")
    return project


def read(github: Gh, project: dict[str, Any] | None, number: int) -> dict[str, Any]:
    issue = github.graphql(ITEMS, owner=github.owner, name=github.name, number=number)["repository"]["issue"]
    if issue is None:
        raise BlockedError(f"Issue #{number} not found")
    item = None
    if project is not None:
        items = [node for node in issue["projectItems"]["nodes"] if node["project"]["id"] == project["id"]]
        item = items[0] if items else None
    return {
        "issue": number,
        "issueId": issue["id"],
        "state": issue["state"],
        "stateReason": issue["stateReason"],
        "labels": sorted(label["name"] for label in issue["labels"]["nodes"]),
        "item": item["id"] if item else None,
        "archived": bool(item and item["isArchived"]),
        "lane": ((item or {}).get("fieldValueByName") or {}).get("name"),
    }


def set_lane(github: Gh, project: dict[str, Any], number: int, lane: str) -> dict[str, Any]:
    if lane not in LANES:
        raise BlockedError(f"Unknown lane {lane!r}; use one of: {', '.join(LANES)}")
    current = read(github, project, number)
    if current["archived"]:
        raise BlockedError("The Project item is archived; a deliberate archive is not overwritten")
    item = current["item"]
    if item is None:
        item = github.graphql(
            """mutation($project:ID!,$content:ID!){addProjectV2ItemById(input:{projectId:$project,contentId:$content})
            {item{id}}}""",
            project=project["id"],
            content=current["issueId"],
        )["addProjectV2ItemById"]["item"]["id"]
    github.graphql(
        """mutation($project:ID!,$item:ID!,$field:ID!,$option:String!){updateProjectV2ItemFieldValue(input:{
        projectId:$project,itemId:$item,fieldId:$field,value:{singleSelectOptionId:$option}}){projectV2Item{id}}}""",
        project=project["id"],
        item=item,
        field=project["statusField"]["id"],
        option=project["statusField"]["options"][lane],
    )
    after = read(github, project, number)
    if after["lane"] != lane:
        raise BlockedError(f"Lane readback shows {after['lane']!r}, not {lane!r}")
    return {key: after[key] for key in ("issue", "lane", "state", "labels")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("get", "set"))
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--status", choices=LANES)
    args = parser.parse_args(argv)
    try:
        config = load_config(required=True)
        github = Gh(repository())
        if args.action == "get":
            project = config.get("project") if isinstance(config.get("project"), dict) else None
            result = read(github, project, args.issue)
            result.pop("issueId")
        else:
            if args.status is None:
                raise BlockedError("set requires --status")
            result = set_lane(github, _project(config), args.issue, args.status)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (BlockedError, KeyError, ValueError, OSError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

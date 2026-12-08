"""Prepare GitHub for SPLICE: agent labels, a Project with the six delivery lanes, a default-branch ruleset
requiring the CI gate, and Dependabot alerts for dependency upkeep. Every subcommand previews unless --apply."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from delivery import common as splice_common

CONFIG = splice_common.CONFIG_PATH
LANES = (
    ("Not ready", "GRAY", "Details or approval unresolved"),
    ("Ready", "BLUE", "Defined, approved and selected"),
    ("Running", "YELLOW", "Owning Delivery Lead executing; no PR yet"),
    ("Needs input", "RED", "Genuine human wait or blocker"),
    ("Merging", "PURPLE", "PR open: CI, repair, merge"),
    ("Completed", "GREEN", "Outcome and required gates verified"),
)
# Config key: (default name, color, description).
LABELS = {
    "intake": ("agent-intake", "ededed", "New work contract awaiting Factory Assistant intake"),
    "ready": ("agent-ready", "0e8a16", "Approved and selected for agent delivery"),
    "taken": ("agent-taken", "fbca04", "Reserved: a Delivery Lead was or is being started"),
    "queued": ("queued-for-ci", "1d76db", "Proven PR in the delivery queue; only the queue step adds or removes it"),
    "fullFailure": ("ci-full-failure", "b60205", "Full CI failed on the default branch; contract for the fix"),
    "runnerFailure": (
        "ci-runner-failure",
        "d93f0b",
        "Self-hosted CI runners offline; a notification for the Factory Assistant, not a contract",
    ),
    "dependencies": ("dependencies", "0366d6", "Dependency security or upgrade work"),
    "security": ("security", "b60205", "Security fix with a handling deadline"),
    "learningsDigest": (
        "learnings-digest",
        "fbca04",
        "Closure-learnings notification for Factory Assistant triage; not a contract",
    ),
    "learningsCollected": (
        "learnings-collected",
        "c5def5",
        "Closure learnings already aggregated into a learnings digest",
    ),
    "upgrade": ("splice-upgrade", "5319e7", "SPLICE upgrade contract: dispatched only when the factory is idle, alone"),
}
# Project fields a Lead's usage record mirrors, with or without execution profiles: (name, data type).
PROFILE_FIELDS = (
    ("Tier", "SINGLE_SELECT"),
    ("Model", "TEXT"),
    ("Effort", "TEXT"),
    ("Budget", "NUMBER"),
    ("AI credits used", "NUMBER"),
    ("Agent-min", "NUMBER"),
    ("Elapsed min", "NUMBER"),
    ("Resource coverage", "SINGLE_SELECT"),
)
# The usage record's coverage (complete or partial), as the lifecycle writes it to the Project.
COVERAGE_OPTIONS = ("Complete", "Partial")
RULESET_NAME = "splice default branch"
GITHUB_ACTIONS_APP_ID = 15368


class SetupError(RuntimeError):
    """GitHub could not be prepared safely."""


def gh(*args: str, data: dict[str, Any] | None = None, cwd: Path | None = None) -> Any:
    result = subprocess.run(
        ["gh", *args],
        input=json.dumps(data) if data is not None else None,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise SetupError(f"gh {' '.join(args[:2])} failed: {(result.stderr or result.stdout).strip()}")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def graphql(query: str, **variables: Any) -> dict[str, Any]:
    response = gh("api", "graphql", "--input", "-", data={"query": query, "variables": variables})
    if response.get("errors"):
        raise SetupError(f"GraphQL errors: {response['errors']}")
    return dict(response["data"])


def repo_of(target: Path) -> str:
    return str(gh("repo", "view", "--json", "nameWithOwner", cwd=target)["nameWithOwner"])


def load_config(target: Path) -> dict[str, Any]:
    path = target / CONFIG
    if not path.is_file():
        raise SetupError(f"{CONFIG} is missing; install SPLICE with /splice-init first")
    config = dict(json.loads(path.read_text(encoding="utf-8")))
    splice_common.check_pin(config, target)
    return config


def labels(target: Path, *, apply: bool) -> int:
    repo = repo_of(target)
    names = load_config(target).get("labels", {})
    existing = {label["name"] for label in gh("label", "list", "--repo", repo, "--limit", "200", "--json", "name")}
    for key, (default, color, description) in LABELS.items():
        name = names.get(key, default)
        action = "update" if name in existing else "create"
        if apply:
            gh("label", "create", name, "--repo", repo, "--color", color, "--description", description, "--force")
        print(json.dumps({"label": name, "action": action, "applied": apply}))
    return 0


def alerts(target: Path, *, apply: bool) -> int:
    """Dependency upkeep detection: Dependabot alerts on, its automatic fix PRs off (fixes arrive as contracts)."""
    repo = repo_of(target)
    if apply:
        gh("api", f"repos/{repo}/vulnerability-alerts", "--method", "PUT")
        gh("api", f"repos/{repo}/automated-security-fixes", "--method", "DELETE")
    print(json.dumps({"dependabotAlerts": "enable", "automatedSecurityFixes": "disable", "applied": apply}))
    return 0


OWNER = """query($login:String!){repositoryOwner(login:$login){__typename id}}"""
FIELDS = """id number url title field(name:"Status"){... on ProjectV2SingleSelectField{id options{id name}}}
fields(first:100){nodes{... on ProjectV2FieldCommon{id name dataType} ... on ProjectV2SingleSelectField{options{name}}}
pageInfo{hasNextPage}}"""


def profile_fields(config: dict[str, Any]) -> list[dict[str, Any]]:
    """The Project fields the usage record mirrors, with single-select options: the configured tiers, else the
    default tiers low, medium and high."""
    from delivery.contract import DEFAULT_TIERS

    profiles = config.get("executionProfiles")
    tiers = DEFAULT_TIERS if profiles is None else profiles.get("tiers") if isinstance(profiles, dict) else None
    if not isinstance(tiers, dict) or not tiers:
        raise SetupError('executionProfiles must be null or {"tiers": {name: {"model": ...}}}')
    options = {"Tier": [str(name) for name in tiers], "Resource coverage": list(COVERAGE_OPTIONS)}
    return [
        {"name": name, "dataType": kind, **({"options": options[name]} if name in options else {})}
        for name, kind in PROFILE_FIELDS
    ]


def usage_field_status(config: dict[str, Any]) -> tuple[bool, str]:
    """doctor's `usage-fields`: the configured Project has every usage field with its type and options."""
    project = config.get("project")
    if not isinstance(project, dict) or not project.get("id"):
        return False, "no Project configured (see the project check)"
    query = """query($project:ID!){node(id:$project){... on ProjectV2{fields(first:100){nodes{
      ... on ProjectV2FieldCommon{name dataType} ... on ProjectV2SingleSelectField{options{name}}}
      pageInfo{hasNextPage}}}}}"""
    try:
        plan = plan_fields(profile_fields(config), existing_fields(graphql(query, project=project["id"])["node"] or {}))
    except (SetupError, KeyError, TypeError) as error:
        return False, f"the Project's fields are unreadable: {error}"
    problems = [
        f"{item['name']} is missing" if item["action"] == "create" else f"{item['name']} {item['note']}"
        for item in plan
        if item["action"] != "unchanged"
    ]
    if problems:
        return False, "; ".join(
            problems
        ) + " (usage records skip them; github-setup project --apply creates missing ones)"
    return True, "every usage field is present"


def plan_fields(wanted: list[dict[str, Any]], existing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What to do for each wanted field given the Project's fields: create it, keep it, or report a mismatch (never
    changed here: replacing options or a type would clear values already set)."""
    current = {str(field["name"]): field for field in existing if field.get("name")}
    plan = []
    for field in wanted:
        found = current.get(field["name"])
        if found is None:
            plan.append({**field, "action": "create"})
        elif found.get("dataType") != field["dataType"]:
            note = f"is {found.get('dataType')}, not {field['dataType']}; values of this field are skipped"
            plan.append({"name": field["name"], "action": "mismatch", "note": note})
        elif missing := [
            name for name in field.get("options", []) if name not in {o["name"] for o in found["options"]}
        ]:
            note = f"lacks options {', '.join(missing)}; add them in the Project settings"
            plan.append({"name": field["name"], "action": "mismatch", "note": note})
        else:
            plan.append({"name": field["name"], "action": "unchanged"})
    return plan


def ensure_fields(project_id: str, plan: list[dict[str, Any]], *, apply: bool) -> None:
    """Create the planned missing fields (with --apply) and print one line per field."""
    for item in plan:
        if apply and item["action"] == "create":
            options = [{"name": name, "color": "GRAY", "description": ""} for name in item.get("options", [])]
            graphql(
                """mutation($project:ID!,$name:String!,$type:ProjectV2CustomFieldType!,
                $options:[ProjectV2SingleSelectFieldOptionInput!]){createProjectV2Field(input:{projectId:$project,
                dataType:$type,name:$name,singleSelectOptions:$options}){
                projectV2Field{... on ProjectV2FieldCommon{id}}}}""",
                project=project_id,
                name=item["name"],
                type=item["dataType"],
                options=options or None,
            )
        shown = {key: value for key, value in item.items() if key in {"name", "action", "note", "options"}}
        print(json.dumps({"field": shown.pop("name"), **shown, "applied": apply and item["action"] == "create"}))


def _project(login: str, kind: str, number: int) -> dict[str, Any]:
    root = "user" if kind == "User" else "organization"
    data = graphql(
        f"query($login:String!,$number:Int!){{{root}(login:$login){{projectV2(number:$number){{{FIELDS}}}}}}}",
        login=login,
        number=number,
    )
    project = (data.get(root) or {}).get("projectV2")
    if project is None:
        raise SetupError(f"Project {number} not found for {login}")
    return dict(project)


def existing_fields(project: dict[str, Any]) -> list[dict[str, Any]]:
    fields = project.get("fields") or {"nodes": [], "pageInfo": {"hasNextPage": False}}
    if fields["pageInfo"]["hasNextPage"]:
        raise SetupError("The Project has more than 100 fields; its fields cannot be checked")
    return [{**node, "options": node.get("options") or []} for node in fields["nodes"] if node.get("name")]


def project(target: Path, *, apply: bool, number: int | None, title: str, replace: bool, new: bool = False) -> int:
    repo = repo_of(target)
    login = repo.split("/", 1)[0]
    owner = graphql(OWNER, login=login)["repositoryOwner"]
    repository_id = gh("api", f"repos/{repo}")["node_id"]
    created = False
    settings = load_config(target)
    recorded = settings.get("project")
    wanted_fields = profile_fields(settings)
    if number is None and isinstance(recorded, dict) and recorded.get("number"):
        if new:
            print(json.dumps({"project": recorded.get("url"), "action": "replace-recorded", "applied": apply}))
        else:
            number = int(recorded["number"])
    if number is None:
        if not apply:
            print(json.dumps({"project": title, "action": "create", "owner": login, "applied": False}))
            print(json.dumps({"statusOptions": [lane for lane, _, _ in LANES], "action": "set", "applied": False}))
            ensure_fields("", plan_fields(wanted_fields, []), apply=False)
            return 0
        made = graphql(
            """mutation($owner:ID!,$title:String!,$repo:ID!){createProjectV2(input:{ownerId:$owner,title:$title,
            repositoryId:$repo}){projectV2{number}}}""",
            owner=owner["id"],
            title=title,
            repo=repository_id,
        )
        number = int(made["createProjectV2"]["projectV2"]["number"])
        created = True
    current = _project(login, owner["__typename"], number)
    field = current.get("field")
    if not field:
        raise SetupError("The Project has no single-select Status field")
    names = [option["name"] for option in field["options"]]
    wanted = [lane for lane, _, _ in LANES]
    if names != wanted:
        if not (created or replace):
            print(
                json.dumps(
                    {
                        "project": current["url"],
                        "statusOptions": names,
                        "action": "blocked",
                        "reason": "Status options differ; rerun with --replace-status-options to replace them "
                        "(existing item statuses using removed options are cleared)",
                    }
                )
            )
            return 1
        if apply:
            graphql(
                """mutation($field:ID!,$options:[ProjectV2SingleSelectFieldOptionInput!]){updateProjectV2Field(
                input:{fieldId:$field,singleSelectOptions:$options}){
                projectV2Field{... on ProjectV2SingleSelectField{id}}}}""",
                field=field["id"],
                options=[{"name": lane, "color": color, "description": text} for lane, color, text in LANES],
            )
            current = _project(login, owner["__typename"], number)
    print(json.dumps({"project": current["url"], "action": "created" if created else "use", "applied": apply}))
    if not apply:
        print(
            json.dumps({"statusOptions": wanted, "action": "set" if names != wanted else "unchanged", "applied": False})
        )
        ensure_fields(current["id"], plan_fields(wanted_fields, existing_fields(current)), apply=False)
        return 0
    if not created:
        graphql(
            """mutation($project:ID!,$repo:ID!){linkProjectV2ToRepository(input:{projectId:$project,repositoryId:$repo})
            {repository{id}}}""",
            project=current["id"],
            repo=repository_id,
        )
    options = {option["name"]: option["id"] for option in current["field"]["options"]}
    if [name for name in options] != wanted:
        raise SetupError(f"Status options readback mismatch: {list(options)}")
    config = load_config(target)
    config["project"] = {
        "owner": login,
        "number": number,
        "id": current["id"],
        "url": current["url"],
        "statusField": {"id": current["field"]["id"], "options": options},
    }
    (target / CONFIG).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"config": str(CONFIG), "action": "project recorded", "applied": True}))
    ensure_fields(current["id"], plan_fields(wanted_fields, existing_fields(current)), apply=True)
    return 0


def splice_rules(gate: str) -> list[dict[str, Any]]:
    """The default-branch rules SPLICE relies on: no deletion or force push, PRs merged by squash, the gate required."""
    return [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {
            "type": "pull_request",
            "parameters": {
                "required_approving_review_count": 0,
                "dismiss_stale_reviews_on_push": False,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_review_thread_resolution": False,
                "allowed_merge_methods": ["squash"],
            },
        },
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": True,
                "required_status_checks": [{"context": gate, "integration_id": GITHUB_ACTIONS_APP_ID}],
            },
        },
    ]


def adopted(existing: dict[str, Any], gate: str) -> tuple[dict[str, Any], list[str]]:
    """An existing ruleset requiring exactly the gate: its required checks are replaced, its other rules kept, and
    SPLICE's rules it lacks added. Returns the body to PUT and the rule types added."""
    wanted = splice_rules(gate)
    rules, added = [], []
    for rule in existing.get("rules") or []:
        if rule.get("type") == "required_status_checks":
            parameters = {**(rule.get("parameters") or {}), **wanted[-1]["parameters"]}
            rule = {"type": "required_status_checks", "parameters": parameters}
        rules.append(rule)
    present = {rule.get("type") for rule in rules}
    for rule in wanted:
        if rule["type"] not in present:
            rules.append(rule)
            added.append(str(rule["type"]))
    keys = ("name", "target", "enforcement", "conditions", "bypass_actors")
    return {**{key: existing[key] for key in keys if key in existing}, "rules": rules}, added


TAG_RULESET_NAME = "splice release tags"


def tag_ruleset_body() -> dict[str, Any]:
    """Release and preview tags (`v*`) are created once and never moved or deleted; creating them stays allowed, so
    preview tagging and bless keep working."""
    return {
        "name": TAG_RULESET_NAME,
        "target": "tag",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
        "rules": [{"type": "update"}, {"type": "deletion"}],
    }


def release_protection(target: Path, repo: str, *, apply: bool) -> None:
    """For a repository holding SPLICE's source: the `v*` tag ruleset and GitHub immutable releases, created or
    updated in place."""
    rulesets = [item for item in gh("api", f"repos/{repo}/rulesets") if item.get("name") == TAG_RULESET_NAME]
    action = "update" if rulesets else "create"
    if apply:
        if rulesets:
            gh(
                "api",
                f"repos/{repo}/rulesets/{rulesets[0]['id']}",
                "--method",
                "PUT",
                "--input",
                "-",
                data=tag_ruleset_body(),
            )
        else:
            gh("api", f"repos/{repo}/rulesets", "--method", "POST", "--input", "-", data=tag_ruleset_body())
    print(
        json.dumps(
            {
                "ruleset": TAG_RULESET_NAME,
                "tags": "v*",
                "refuses": ["update", "deletion"],
                "action": action,
                "applied": apply,
            }
        )
    )
    enabled = bool(gh("api", f"repos/{repo}/immutable-releases").get("enabled"))
    if apply and not enabled:
        gh("api", f"repos/{repo}/immutable-releases", "--method", "PUT")
    print(
        json.dumps(
            {
                "immutableReleases": "enable",
                "action": "unchanged" if enabled else "enable",
                "applied": apply and not enabled,
            }
        )
    )


def release_tag_status(target: Path, repo: str) -> tuple[bool, str]:
    """doctor's `release-tags` for a repository holding SPLICE's source: the tag ruleset refuses updating and deleting
    `v*` tags, and immutable releases are on."""
    problems = []
    found = [item for item in gh("api", f"repos/{repo}/rulesets") if item.get("name") == TAG_RULESET_NAME]
    detail = gh("api", f"repos/{repo}/rulesets/{found[0]['id']}") if found else {}
    rules = {rule.get("type") for rule in detail.get("rules") or []}
    includes = ((detail.get("conditions") or {}).get("ref_name") or {}).get("include") or []
    if (
        not found
        or detail.get("target") != "tag"
        or detail.get("enforcement") != "active"
        or "refs/tags/v*" not in includes
        or not {"update", "deletion"} <= rules
        or "creation" in rules
    ):
        problems.append(f"no active `{TAG_RULESET_NAME}` ruleset refusing update and deletion of v* tags")
    if not gh("api", f"repos/{repo}/immutable-releases").get("enabled"):
        problems.append("immutable releases are off")
    if problems:
        return False, "; ".join(problems) + " (splice.py github-setup ruleset previews the fix)"
    return True, "v* tags cannot be moved or deleted; releases are immutable"


def gate_workflow_present(target: Path, config: dict[str, Any], branch: str) -> None:
    """Requiring the gate before the default branch runs it would block every merge, the one wiring it included: the
    PR workflow calling SPLICE's gate must be on origin/<default branch> first."""
    workflow = str((config.get("ci") or {}).get("workflow") or splice_common.DEFAULTS["ci"]["workflow"])
    shown = subprocess.run(
        ["git", "-C", str(target), "show", f"origin/{branch}:{workflow}"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if shown.returncode or "/.github/workflows/splice-gate.yml@" not in shown.stdout:
        raise SetupError(
            f"origin/{branch} has no {workflow} calling SPLICE's gate yet: merge the workflow wiring first (fetch "
            "origin if it already merged), then require the gate"
        )


def ruleset(target: Path, *, apply: bool) -> int:
    """Require exactly the gate on the default branch. An existing repository ruleset that requires status checks is
    updated in place (never a second ruleset): its required checks become the gate. Otherwise SPLICE's ruleset is
    created or updated. Organization rulesets and classic branch protection are reported, never changed here."""
    from delivery import wiring

    repo = repo_of(target)
    config = load_config(target)
    gate = config.get("ci", {}).get("gateJob", splice_common.DEFAULTS["ci"]["gateJob"])
    branch = str(config.get("defaultBranch") or splice_common.DEFAULTS["defaultBranch"])
    gate_workflow_present(target, config, branch)
    found = wiring.required_checks(repo, branch, cwd=target) or {"rulesets": [], "classic": []}
    for other in found["rulesets"]:
        if other["source"] != "Repository" and set(other["contexts"]) != {gate}:
            note = "an organization ruleset: ask an organization admin to require only the gate"
            print(json.dumps({"ruleset": other["id"], "requires": other["contexts"], "action": "report", "note": note}))
    if set(found["classic"]) - {gate}:
        note = "classic branch protection: remove these required checks in the repository's branch settings"
        print(json.dumps({"protection": branch, "requires": found["classic"], "action": "report", "note": note}))
    owned = [other for other in found["rulesets"] if other["source"] == "Repository"]
    if owned:
        for other in owned:
            current = gh("api", f"repos/{repo}/rulesets/{other['id']}")
            body, added = adopted(current, gate)
            changed = set(other["contexts"]) != {gate} or bool(added)
            if apply and changed:
                gh("api", f"repos/{repo}/rulesets/{other['id']}", "--method", "PUT", "--input", "-", data=body)
            record = {
                "ruleset": current.get("name", other["id"]),
                "requiredCheck": gate,
                "was": other["contexts"],
                "added": added,
                "action": "update" if changed else "unchanged",
                "applied": apply and changed,
            }
            print(json.dumps(record))
        if splice_common.splice_source(target):
            release_protection(target, repo, apply=apply)
        return 0
    body = {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": splice_rules(gate),
    }
    existing = [item for item in gh("api", f"repos/{repo}/rulesets") if item.get("name") == RULESET_NAME]
    action = "update" if existing else "create"
    if apply:
        if existing:
            gh("api", f"repos/{repo}/rulesets/{existing[0]['id']}", "--method", "PUT", "--input", "-", data=body)
        else:
            gh("api", f"repos/{repo}/rulesets", "--method", "POST", "--input", "-", data=body)
    print(json.dumps({"ruleset": RULESET_NAME, "requiredCheck": gate, "action": action, "applied": apply}))
    if splice_common.splice_source(target):
        release_protection(target, repo, apply=apply)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="splice.py github-setup", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("labels", "project", "ruleset", "alerts"):
        command = sub.add_parser(name)
        command.add_argument("--target", type=Path, default=Path.cwd())
        command.add_argument("--apply", action="store_true")
        if name == "project":
            command.add_argument("--number", type=int, help="Use this existing Project instead of creating one")
            command.add_argument("--title", default="SPLICE")
            command.add_argument("--replace-status-options", action="store_true")
            command.add_argument("--new", action="store_true", help="Create a new Project even if one is recorded")
    args = parser.parse_args(argv)
    try:
        target = args.target.resolve()
        # Refuses a missing configuration or a SPLICE version other than the repository's pin before any GitHub call.
        load_config(target)
        if args.command == "labels":
            return labels(target, apply=args.apply)
        if args.command == "project":
            return project(
                target,
                apply=args.apply,
                number=args.number,
                title=args.title,
                replace=args.replace_status_options,
                new=args.new,
            )
        if args.command == "alerts":
            return alerts(target, apply=args.apply)
        return ruleset(target, apply=args.apply)
    except (SetupError, splice_common.BlockedError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"error": str(error)}))
        return 2

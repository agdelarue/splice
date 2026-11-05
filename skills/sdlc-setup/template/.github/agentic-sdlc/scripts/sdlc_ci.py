#!/usr/bin/env python3
"""PR scope selection, the aggregate CI gate, premerge proof and exact-commit release controls."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sdlc_common import BlockedError, Gh, commit, load_config, repository


class CiConfig:
    """Validated view of the `ci` configuration section."""

    def __init__(self, config: dict[str, Any]) -> None:
        ci = config["ci"]
        self.default_branch = str(config["defaultBranch"])
        self.workflow = str(ci["workflow"])
        self.gate_job = str(ci["gateJob"])
        self.always_jobs = tuple(ci["alwaysJobs"])
        self.suites: dict[str, tuple[str, ...]] = {name: tuple(jobs) for name, jobs in ci["suites"].items()}
        release_only = set(ci.get("releaseOnlySuites", []))
        if not self.suites or any(not jobs for jobs in self.suites.values()):
            raise BlockedError("ci.suites must map each suite name to at least one job")
        if release_only - self.suites.keys():
            raise BlockedError("ci.releaseOnlySuites names an unknown suite")
        self.pr_suites = tuple(suite for suite in self.suites if suite not in release_only)
        self.areas: dict[str, tuple[str, ...]] = {}
        for area, suites in ci["areas"].items():
            expanded = self.pr_suites if "*" in suites else tuple(suites)
            if set(expanded) - set(self.pr_suites):
                raise BlockedError(f"ci.areas.{area} names an unknown or release-only suite")
            self.areas[area] = expanded
        self.rules: tuple[tuple[str, tuple[str, ...]], ...] = tuple(
            (str(rule["area"]), tuple(rule["paths"])) for rule in ci["areaRules"]
        )
        unknown = {area for area, _ in self.rules} - self.areas.keys()
        if unknown:
            raise BlockedError(f"ci.areaRules uses undefined areas: {', '.join(sorted(unknown))}")

    @property
    def all_jobs(self) -> frozenset[str]:
        return frozenset({*self.always_jobs, *(job for jobs in self.suites.values() for job in jobs)})


def changed_paths(raw: str) -> list[str]:
    """Paths from `git diff --name-status -z`, including both sides of renames and copies."""
    fields = raw.split("\0")
    if fields[-1] != "":
        raise BlockedError("Incomplete NUL-delimited diff")
    paths: list[str] = []
    index = 0
    while index < len(fields) - 1:
        status = fields[index]
        if not re.fullmatch(r"(?:[ACDMRTUXB]|[RC]\d+)", status):
            raise BlockedError("Unknown diff status; scope cannot be established")
        count = 2 if status[0] in "RC" else 1
        names = fields[index + 1 : index + 1 + count]
        if len(names) != count or any(not name for name in names):
            raise BlockedError("Incomplete diff entry")
        paths.extend(names)
        index += count + 1
    return paths


def _matches(path: str, pattern: str) -> bool:
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if any(char in pattern for char in "*?["):
        return fnmatch.fnmatchcase(path, pattern)
    return path == pattern


def path_area(path: str, ci: CiConfig) -> str | None:
    """First matching area for a plain relative path, or None when unmapped."""
    if path.startswith("/") or any(part in {"", ".", ".."} for part in path.split("/")):
        return None
    for area, patterns in ci.rules:
        if any(_matches(path, pattern) for pattern in patterns):
            return area
    return None


def select_suites(paths: list[str], ci: CiConfig) -> dict[str, Any]:
    """Areas touched, the PR suites they select (in configured order); unmapped or empty selects every PR suite."""
    by_area: dict[str, list[str]] = {}
    for path in paths:
        by_area.setdefault(path_area(path, ci) or "unmapped", []).append(path)
    if not paths:
        by_area["unmapped"] = []
    selected = {suite for area in by_area for suite in ci.areas.get(area, ci.pr_suites)}
    return {"areas": by_area, "suites": [suite for suite in ci.pr_suites if suite in selected]}


def scope(event: dict[str, Any], release_ref: str, ci: CiConfig) -> dict[str, str]:
    if release_ref:
        target = commit(release_ref)
        if git_output("cat-file", "-t", target) != "commit":
            raise BlockedError("Release candidate is not a commit")
        git_output("merge-base", "--is-ancestor", target, f"origin/{ci.default_branch}")
        return {
            "mode": "release",
            "suites": json.dumps(list(ci.suites)),
            "areas": "[]",
            "candidate": target,
            "base": "",
            "summary": f"### CI scope: release\n\nSuites: {', '.join(ci.suites)}\n",
        }
    pr = event.get("pull_request")
    if not isinstance(pr, dict) or pr["base"]["ref"] != ci.default_branch:
        raise BlockedError(f"Expected a {ci.default_branch}-targeted PR or an explicit release commit")
    base, head = commit(pr["base"]["sha"]), commit(pr["head"]["sha"])
    raw = subprocess.run(
        ["git", "diff", "--name-status", "-z", "--find-renames", f"{base}...{head}", "--"],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout
    selection = select_suites(changed_paths(raw), ci)
    suites = selection["suites"]
    mode = "full" if suites == list(ci.pr_suites) else "scoped" if suites else "docs"
    return {
        "mode": mode,
        "suites": json.dumps(suites),
        "areas": json.dumps(sorted(selection["areas"])),
        "candidate": head,
        "base": base,
        "summary": scope_summary(selection, mode, ci),
    }


def scope_summary(selection: dict[str, Any], mode: str, ci: CiConfig) -> str:
    lines = [
        f"### CI scope: {mode}",
        "",
        f"Suites: {', '.join(selection['suites']) or 'none (always-run checks only)'}",
        "",
        "| Area | Files | Suites | Examples |",
        "|---|---|---|---|",
    ]
    for area, paths in sorted(selection["areas"].items()):
        suites = ", ".join(ci.areas.get(area, ci.pr_suites)) or "-"
        examples = ", ".join(f"`{path}`" for path in paths[:3]) + (", ..." if len(paths) > 3 else "")
        lines.append(f"| {area} | {len(paths)} | {suites} | {examples} |")
    return "\n".join(lines) + "\n"


def aggregate(needs: dict[str, Any], ci: CiConfig) -> None:
    """Fail unless every always-run job and every job of every selected suite succeeded."""
    missing_wiring = sorted(ci.all_jobs - needs.keys())
    if missing_wiring:
        raise BlockedError(f"The gate job does not depend on configured jobs: {', '.join(missing_wiring)}")
    try:
        suites = json.loads(needs.get("scope", {}).get("outputs", {}).get("suites", ""))
    except json.JSONDecodeError:
        suites = None
    if not isinstance(suites, list) or any(suite not in ci.suites for suite in suites):
        raise BlockedError("Scope output is missing or invalid")
    required = set(ci.always_jobs)
    for suite in suites:
        required |= set(ci.suites[suite])
    failed = sorted(name for name in required if needs.get(name, {}).get("result") != "success")
    if failed:
        raise BlockedError(f"Required CI jobs did not succeed: {', '.join(failed)}")


def git_output(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, text=True, capture_output=True, timeout=60).stdout.strip()


def run_subject(run: dict[str, Any], pr_number: int) -> tuple[str, str]:
    """Candidate and tested base recorded in the immutable run name `CI <pr> <head> <base>`."""
    match = re.fullmatch(rf"CI {pr_number} ([a-f0-9]{{40}}) ([a-f0-9]{{40}})", run.get("display_title", ""))
    if match is None or match[1] != run.get("head_sha"):
        raise BlockedError("CI run has no matching immutable candidate/base subject")
    return match[1], match[2]


def pr_run(github: Gh, ci: CiConfig, pr_number: int, run_id: int) -> tuple[dict[str, Any], dict[str, Any]]:
    pr = github.api(f"repos/{github.repo}/pulls/{pr_number}")
    run = github.api(f"repos/{github.repo}/actions/runs/{run_id}")
    if (
        pr["base"]["repo"]["full_name"].lower() != github.repo.lower()
        or pr["base"]["ref"] != ci.default_branch
        or (pr["head"]["repo"] or {}).get("full_name", "").lower() != github.repo.lower()
        or run["event"] != "pull_request"
        or run["path"].split("@", 1)[0] != ci.workflow
        or run.get("head_branch") != pr["head"]["ref"]
    ):
        raise BlockedError("Run is not this repository's PR CI for this pull request")
    run_subject(run, pr_number)
    return pr, run


def references_issue(github: Gh, issue: int, pr_number: int) -> bool:
    """True when the PR closes exactly the issue, or names it with a canonical `Refs #N` line."""
    data = github.graphql(
        """query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){
        pullRequest(number:$number){body closingIssuesReferences(first:20){
        nodes{number repository{nameWithOwner}}}}}}""",
        owner=github.owner,
        name=github.name,
        number=pr_number,
    )["repository"]["pullRequest"]
    refs = data["closingIssuesReferences"]["nodes"]
    if refs:
        if (
            len(refs) != 1
            or refs[0]["number"] != issue
            or refs[0]["repository"]["nameWithOwner"].lower() != github.repo.lower()
        ):
            raise BlockedError("A PR may close only its assigned issue, never a parent, child or another issue")
        return True
    return re.search(rf"(?m)^Refs #{issue}(?=[\s.]|$)", data.get("body") or "") is not None


def premerge(github: Gh, ci: CiConfig, pr_number: int, run_id: int) -> dict[str, str]:
    pr, run = pr_run(github, ci, pr_number, run_id)
    tip = github.api(f"repos/{github.repo}/git/ref/heads/{ci.default_branch}")["object"]["sha"]
    candidate, tested_base = run_subject(run, pr_number)
    jobs = github.api(f"repos/{github.repo}/actions/runs/{run_id}/jobs?filter=latest&per_page=100")
    gates = [job for job in jobs["jobs"] if job["name"] == ci.gate_job]
    if (
        pr["state"] != "open"
        or pr["draft"]
        or pr["head"]["sha"] != run["head_sha"]
        or candidate != pr["head"]["sha"]
        or tested_base != tip
        or run["status"] != "completed"
        or run["conclusion"] != "success"
        or jobs["total_count"] != len(jobs["jobs"])
        or len(gates) != 1
        or gates[0]["conclusion"] != "success"
    ):
        raise BlockedError(
            "Merge requires an open ready PR whose current head passed the CI gate against the current "
            f"{ci.default_branch}; update the branch and rerun CI if {ci.default_branch} moved"
        )
    return {"candidate": commit(pr["head"]["sha"]), "testedBase": commit(tip)}


def _tag(tag: str) -> str:
    if tag and (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", tag) or ".." in tag or tag.endswith((".", ".lock"))):
        raise BlockedError("Release tag must be a simple immutable tag name")
    return tag


def release_candidate(github: Gh, ci: CiConfig, sha: str, tag: str) -> str:
    commit(sha)
    _tag(tag)
    comparison = github.api(f"repos/{github.repo}/compare/{sha}...{ci.default_branch}")
    if comparison["status"] not in {"ahead", "identical"}:
        raise BlockedError(f"Selected release commit is not reachable from {ci.default_branch}")
    return sha


def publish_release(github: Gh, ci: CiConfig, sha: str, validated: str, tag: str) -> dict[str, Any]:
    if not tag or commit(sha) != commit(validated):
        raise BlockedError("Publication requires a tag and the exact successful full-CI candidate")
    release_candidate(github, ci, sha, tag)
    refs = github.api(f"repos/{github.repo}/git/matching-refs/tags/{tag}")
    matching = [ref for ref in refs if ref["ref"] == f"refs/tags/{tag}"]
    if len(matching) > 1 or (
        matching and (matching[0]["object"].get("type") != "commit" or matching[0]["object"].get("sha") != sha)
    ):
        raise BlockedError("Existing release tag does not point directly to the validated commit")
    page = 1
    while True:
        releases = github.api(f"repos/{github.repo}/releases?per_page=100&page={page}")
        existing = [release for release in releases if release["tag_name"] == tag]
        if existing:
            if not matching:
                raise BlockedError("Existing release has no verified exact-commit tag")
            return {"state": "already-published", "candidate": sha, "url": existing[0]["html_url"]}
        if len(releases) < 100:
            break
        page += 1
    if not matching:
        github.api(f"repos/{github.repo}/git/refs", {"ref": f"refs/tags/{tag}", "sha": sha})
    published = github.api(
        f"repos/{github.repo}/releases",
        {"tag_name": tag, "target_commitish": sha, "name": tag, "generate_release_notes": True},
    )
    return {"state": "published", "candidate": sha, "url": published["html_url"]}


def _output(values: dict[str, str]) -> None:
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write("".join(f"{key}={value}\n" for key, value in values.items()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("scope", "aggregate", "premerge", "release-candidate", "publish"))
    parser.add_argument("--ref", default="", help="Exact release commit (scope, release-candidate, publish)")
    parser.add_argument("--tag", default="")
    parser.add_argument("--validated-ref", default="")
    parser.add_argument("--issue", type=int, help="Assigned issue (premerge)")
    parser.add_argument("--pr", type=int)
    parser.add_argument("--run", type=int, help="Workflow run id (premerge)")
    args = parser.parse_args(argv)
    try:
        config = load_config(required=True)
        ci = CiConfig(config)
        if args.action == "scope":
            result: dict[str, Any] = scope(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()), args.ref, ci)
            summary = result.pop("summary", "")
            _output(result)
            if summary and os.environ.get("GITHUB_STEP_SUMMARY"):
                with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as step_summary:
                    step_summary.write(summary)
        elif args.action == "aggregate":
            aggregate(json.loads(os.environ["CI_NEEDS"]), ci)
            result = {"state": "passed"}
        elif args.action == "release-candidate":
            result = {"candidate": release_candidate(Gh(repository()), ci, args.ref, args.tag)}
            _output(result)
        elif args.action == "publish":
            result = publish_release(Gh(repository()), ci, args.ref, args.validated_ref, args.tag)
        else:
            if args.pr is None or args.run is None or args.issue is None:
                raise BlockedError("premerge requires --issue, --pr and --run")
            from sdlc_contract import ContractError, validate_contract

            github = Gh(repository())
            result = premerge(github, ci, args.pr, args.run)
            issue = github.api(f"repos/{github.repo}/issues/{args.issue}")
            try:
                contract = validate_contract(issue.get("body") or "", ci.default_branch)
            except ContractError as error:
                raise BlockedError(f"Issue #{args.issue} contract is invalid: {error}") from error
            if not references_issue(github, args.issue, args.pr):
                raise BlockedError("The PR neither closes nor canonically references (Refs #N) the assigned issue")
            record = {
                **result,
                "pr": args.pr,
                "run": args.run,
                "contract": contract.revision,
                "observedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            github.record(args.issue, "ci-premerge", record)
            result = record
        print(json.dumps(result, sort_keys=True))
        return 0
    except (BlockedError, KeyError, ValueError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"blocked": str(error)}))
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

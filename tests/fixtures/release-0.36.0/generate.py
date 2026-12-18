"""Generate records.json: delivery histories written by SPLICE 0.36.0's own engine over its own test fakes.

Run from a checkout of this repository: extract the release, then run this script against that tree:

    mkdir -p /tmp/splice-0.36.0 && git archive v0.36.0 | tar -x -C /tmp/splice-0.36.0
    python3 tests/fixtures/release-0.36.0/generate.py /tmp/splice-0.36.0 > tests/fixtures/release-0.36.0/records.json

Every value is synthetic: the fake checkouts' paths, the fake chat links and the example quotes. Each scenario is the
complete fake GitHub state (issues, pull requests, comments, branches and the tiny commit graph) at the point 0.36.0
leaves it, for the current release's tests to continue from.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any


def setup(tree: Path) -> None:
    for path in (tree / "kit/.github/skills/splice-cli/scripts", tree / "tests/delivery", tree / "tests"):
        sys.path.insert(0, str(path))


def dump(world: Any) -> dict[str, Any]:
    gh = world.gh

    def plain(value: Any) -> Any:
        data = dataclasses.asdict(value)
        return {key: sorted(item) if isinstance(item, set) else item for key, item in data.items()}

    return {
        "issues": [plain(issue) for issue in gh.issues.values()],
        "pulls": [plain(pull) for pull in gh.pulls.values()],
        "comments": {
            str(number): [dataclasses.asdict(c) for c in items] for number, items in gh.comments_by_issue.items()
        },
        "branches": gh.branches,
        "commits": {sha: [list(parents), files] for sha, (parents, files) in gh.objects.commits.items()},
        "config": gh.objects.config,
        "number": gh.number,
        "comment_id": gh.comment_id,
        "clock": gh.clock,
        "fields": {str(number): values for number, values in gh.fields.items()},
    }


def scratch_dir(root: str, name: str) -> Path:
    path = Path(root) / name
    path.mkdir()
    return path


def upgrade_body(tree: Path) -> str:
    text = (tree / "kit/.github/skills/splice-setup/references/upgrade.md").read_text()
    text = text.split("```markdown\n", 1)[1].split("```", 1)[0]
    values = {
        "target": "0.37.0",
        "pinned": "0.36.0",
        "Why now: the release notes' relevant changes.": "Adopt the privacy release.",
        "link": "https://example.test/approval",
        "credits": "500",
    }
    return re.sub(r"\[([^\]]+)\]", lambda match: values[match[1]], text)


def main(tree: Path) -> None:
    setup(tree)
    from delivery import contract, lifecycle
    from delivery_world import ASSISTANT_LINK, LEARNING, SESSION, make_world, profiled_settings

    scenarios: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as scratch:
        # A delivery 0.36.0 completed and closed: path owner, chat links, a quoted answer and detailed usage.
        world = make_world(scratch_dir(scratch, "done"), profiled_settings())
        lead = world.lead()
        assert lead.run(
            "pause", "Scope question", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand the scope?"
        )["ok"]
        assert lead.notify()["ok"]
        assert lead.respond("Stay inside the scope.", "none")["ok"]
        assert lead.run("resume", lifecycle.revision(world.gh.issues[lead.issue].body))["ok"]
        assert lead.deliver()["ok"]
        assert lead.cli("watch")["state"] == "Done"
        assert lead.close([LEARNING], "Delivered.")["ok"]
        scenarios["done"] = {"issue": lead.issue, "lead_chat": lead.owner, **dump(world)}

        # A SPLICE upgrade started under 0.36.0, paused at a Budget check at 300 AI credits, amended to a Budget of 700,
        # resumed and accepted:
        # Done, not yet closed; its Lead closes under the new release.
        world = make_world(scratch_dir(scratch, "upgrade"), profiled_settings())
        body = upgrade_body(tree)
        label = world.gh.settings.upgrade_label
        issue = world.issue(body, labels={label})
        world.approve(issue)
        lead = world.dispatch(issue)
        assert lead.run("start")["ok"]
        world.session = replace(SESSION, credits_used=300.0)
        estimate = {"completion_pct": 40, "remaining_credits": 150}
        assert lead.run("pause", "Budget check", ASSISTANT_LINK, estimate)["ok"]
        body = body.replace("standard, 500", "standard, 700")
        resumed = lead.run("resume", lead.amended(body, "Raise the Budget to 700."))
        assert resumed["ok"], resumed
        lead.commit(**{".splice/config.json": '{"spliceVersion": "0.37.0"}\n'})
        lead.push()
        gates = contract.validate_contract(body).gates
        results = {
            "criteria": [
                {"id": g.criterion, "verdict": "pass", "subject": g.inputs, "evidence": ["log://upgrade"]}
                for g in gates
            ]
        }
        lead.prove(results)
        queued = lead.run("queue")
        assert queued["ok"], queued
        assert lead.cli("watch")["state"] == "Done"
        scenarios["upgrade"] = {"issue": issue, "lead_chat": lead.owner, **dump(world)}

        # A direct-human pause 0.36.0 recorded with its Lead chat and question, before any report: Input needed.
        world = make_world(scratch_dir(scratch, "paused"), profiled_settings())
        lead = world.lead()
        paused = lead.run(
            "pause", "Scope question", ASSISTANT_LINK, None, None, "boundary-expansion", "Expand the scope?"
        )
        assert paused["ok"], paused
        scenarios["paused"] = {"issue": lead.issue, "lead_chat": lead.owner, **dump(world)}
    print(json.dumps({"release": "0.36.0", "scenarios": scenarios}, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())

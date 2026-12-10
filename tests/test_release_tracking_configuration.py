from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from conftest import ROOT


def test_preview_release_success_runs_release_ready_notification() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/preview-release-check.yml").read_text())
    workflow["on"] = workflow.pop(True)
    pin = json.loads((ROOT / ".splice/config.json").read_text())["spliceVersion"]
    notify = workflow["jobs"]["notify"]

    assert "github.event.workflow_run.conclusion == 'success'" in notify["if"]
    assert notify["uses"] == f"agdelarue/splice/.github/workflows/splice-release-ready.yml@v{pin}"


def test_renovate_tracks_preview_splice_pins_but_excludes_preview_updates() -> None:
    config = json.loads((ROOT / ".github/renovate.json").read_text())
    manager = config["customManagers"][0]
    preview_pin = '{"spliceVersion": "0.34.0-preview.1"}'
    pattern = manager["matchStrings"][0].replace("(?<currentValue>", "(?P<currentValue>")
    match = re.search(pattern, preview_pin)
    rule = next(rule for rule in config["packageRules"] if "agdelarue/splice" in rule["matchPackageNames"])
    allowed_versions = rule["allowedVersions"]

    assert match is not None and match["currentValue"] == "0.34.0-preview.1"
    assert allowed_versions.startswith("!/")
    assert re.search(allowed_versions[2:-1], match["currentValue"])

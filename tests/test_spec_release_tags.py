"""Protected release tags in a repository holding SPLICE's source: the tag ruleset, immutable releases, doctor's
`release-tags` check, and tag writes limited to creation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_ci import HEAD, REPO, FakeGh

from conftest import ROOT
from delivery import common, github_setup
from delivery.ci import create_tag


class Api:
    """`gh api` over an in-memory repository: rulesets and the immutable-releases setting."""

    def __init__(self, rulesets: list[dict[str, Any]] | None = None, immutable: bool = False) -> None:
        self.rulesets = {item["id"]: item for item in rulesets or []}
        self.immutable = immutable
        self.writes: list[tuple[str, str]] = []

    def __call__(self, *args: str, data: dict[str, Any] | None = None, cwd: Path | None = None) -> Any:
        path, method = args[1], args[args.index("--method") + 1] if "--method" in args else "GET"
        if method != "GET":
            self.writes.append((method, path))
        if path.endswith("/immutable-releases"):
            if method == "PUT":
                self.immutable = True
            return {"enabled": self.immutable, "enforced_by_owner": False}
        if path.endswith("/rulesets"):
            if method == "POST":
                self.rulesets[7] = {**(data or {}), "id": 7}
                return self.rulesets[7]
            return [{"id": key, "name": item["name"]} for key, item in self.rulesets.items()]
        key = int(path.rsplit("/", 1)[1])
        if method == "PUT":
            self.rulesets[key] = {**(data or {}), "id": key}
        return self.rulesets[key]


@pytest.mark.spec("CI-TAGS-1")
def test_setup_protects_v_tags_and_enables_immutable_releases(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    api = Api()
    monkeypatch.setattr(github_setup, "gh", api)
    github_setup.release_protection(ROOT, "octo/splice", apply=False)
    assert api.writes == [] and '"action": "create"' in capsys.readouterr().out
    github_setup.release_protection(ROOT, "octo/splice", apply=True)
    (created,) = api.rulesets.values()
    assert created["target"] == "tag" and created["conditions"]["ref_name"]["include"] == ["refs/tags/v*"]
    assert [rule["type"] for rule in created["rules"]] == ["update", "deletion"] and api.immutable
    stale = Api([{**github_setup.tag_ruleset_body(), "id": 3, "rules": [{"type": "deletion"}]}], immutable=True)
    monkeypatch.setattr(github_setup, "gh", stale)
    github_setup.release_protection(ROOT, "octo/splice", apply=True)
    assert stale.writes == [("PUT", "repos/octo/splice/rulesets/3")]
    assert [rule["type"] for rule in stale.rulesets[3]["rules"]] == ["update", "deletion"]


@pytest.mark.spec("CI-TAGS-2")
def test_doctor_release_tags_needs_the_ruleset_and_immutable_releases(monkeypatch: pytest.MonkeyPatch) -> None:
    good = {**github_setup.tag_ruleset_body(), "id": 3}
    for rulesets, immutable, ok, says in (
        ([good], True, True, "cannot be moved or deleted"),
        ([good], False, False, "immutable releases are off"),
        ([], True, False, "no active `splice release tags` ruleset"),
        ([{**good, "rules": [*good["rules"], {"type": "creation"}]}], True, False, "ruleset"),
        ([{**good, "enforcement": "evaluate"}], True, False, "ruleset"),
    ):
        monkeypatch.setattr(github_setup, "gh", Api(rulesets, immutable))
        passed, detail = github_setup.release_tag_status(ROOT, "octo/splice")
        assert passed is ok and says in detail


@pytest.mark.spec("CI-TAGS-2")
def test_only_a_repository_holding_splice_source_gets_the_check(tmp_path: Path) -> None:
    assert common.splice_source(ROOT)
    manifest = tmp_path / "kit/.github/skills/splice-cli/version.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"name": "my-app", "version": "9.9.9"}))
    assert not common.splice_source(tmp_path)
    manifest.write_text(json.dumps({"name": "splice", "version": "9.9.9"}))
    assert common.splice_source(tmp_path)
    installed = tmp_path / "adopter/.github/skills/splice-cli/version.json"  # SPLICE installed, not its source
    installed.parent.mkdir(parents=True)
    installed.write_text(json.dumps({"name": "splice", "version": "9.9.9"}))
    assert not common.splice_source(tmp_path / "adopter")


@pytest.mark.spec("CI-TAGS-3")
def test_tagging_only_creates_a_tag_object_and_its_ref() -> None:
    gh = FakeGh({})
    create_tag(gh, "v0.27.0-preview.1", HEAD, "Preview")
    assert [path for path, _ in gh.posted] == [f"repos/{REPO}/git/tags", f"repos/{REPO}/git/refs"]
    assert gh.posted[1][1]["ref"] == "refs/tags/v0.27.0-preview.1"
    source = (ROOT / "kit/.github/skills/splice-cli/scripts/delivery/ci.py").read_text()
    assert 'method="PATCH"' not in source and 'method="DELETE"' not in source and "force" not in source

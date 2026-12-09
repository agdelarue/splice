from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ENTRY, ROOT, VERSION

NAME = re.compile(r"^[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?$")


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    assert match, f"{path} has no frontmatter"
    values = {}
    for line in match[1].splitlines():
        key, _, value = line.partition(":")
        values[key.strip()] = value.strip().strip('"')
    return values


def test_manifest_follows_agent_plugins_1_0() -> None:
    manifest = json.loads((ROOT / "installer/plugin.json").read_text())
    assert manifest["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    allowed = {
        "$schema",
        "name",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "keywords",
        "extensions",
    }
    assert set(manifest) <= allowed
    assert NAME.match(manifest["name"]) and "--" not in manifest["name"]
    marketplace = json.loads((ROOT / ".github/plugin/marketplace.json").read_text())
    entry = marketplace["plugins"][0]
    assert entry["name"] == manifest["name"] == marketplace["name"]
    assert entry["version"] == manifest["version"] == marketplace["metadata"]["version"]


@pytest.mark.spec("INSTALL-INIT-5")
def test_the_installer_plugin_holds_only_its_manifest_and_the_init_skill() -> None:
    files = sorted(
        path.relative_to(ROOT / "installer").as_posix()
        for path in (ROOT / "installer").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    )
    assert files == ["plugin.json", "skills/splice-init/SKILL.md", "skills/splice-init/scripts/splice_init.py"]
    marketplace = json.loads((ROOT / ".github/plugin/marketplace.json").read_text())
    assert marketplace["plugins"][0]["source"] == "./installer"
    skill = (ROOT / "installer/skills/splice-init/SKILL.md").read_text()
    assert "--project-number N" in skill and "the agent labels and the delivery Project" in skill


def test_skills_are_discoverable() -> None:
    skills = sorted(
        path
        for folder in (ROOT / "kit/.github/skills", ROOT / "installer/skills")
        for path in folder.iterdir()
        if path.is_dir()
    )
    assert skills
    for skill in skills:
        meta = frontmatter(skill / "SKILL.md")
        assert meta["name"] == skill.name
        assert 40 <= len(meta["description"]) <= 1024


def test_agents_reference_existing_agents_and_skills() -> None:
    agents = {path: frontmatter(path) for path in (ROOT / "kit/.github/agents").glob("*.agent.md")}
    names = {meta["name"] for meta in agents.values()}
    assert names == {"SPLICE Factory Assistant"}
    skills = {path.name for path in (ROOT / "kit/.github/skills").iterdir()}
    for path, meta in agents.items():
        listed = [item.strip() for item in meta.get("agents", "[]").strip("[]").split(",") if item.strip()]
        assert set(listed) <= names
        assert "Delivery Lead" not in listed, "Delivery Lead is a skill-defined role, not an agent"
        for skill in re.findall(r"`([a-z][a-z-]+)` skill", path.read_text()):
            assert skill in skills, f"{path.name} references unknown skill {skill}"
    for skill_file in (ROOT / "kit/.github/skills").glob("*/SKILL.md"):
        for skill in re.findall(r"`([a-z][a-z-]+)` skill", skill_file.read_text()):
            assert skill in skills, f"{skill_file} references unknown skill {skill}"


def test_relative_markdown_links_resolve() -> None:
    for doc in ROOT.rglob("*.md"):
        if ".git" in doc.parts:
            continue
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", doc.read_text()):
            if re.match(r"[a-z]+:", target) or target.startswith("{"):
                continue
            assert (doc.parent / target).exists(), f"{doc.relative_to(ROOT)} -> {target}"


def tracked_files() -> list[Path]:
    output = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [ROOT / line for line in output.splitlines() if (ROOT / line).is_file()]


# The source project's names never appear in this repository, this guard included: it holds only the SHA-256 digests
# of the forbidden terms (lowercase), and flags any word or identifier part that starts with one of them.
FORBIDDEN_DIGESTS = frozenset(
    {
        "7d50f20853334a3098a0e7389adfc0a56755c7df9606af98c97ccf7aad34ebaa",
        "faa2a9bdcc837728fffdebbca0ada344aca67ebe6aa54836d298377820590de2",
        "8368e1ace1f25a6c05d2b6929a0c4e66d66bb428c9b59a8a94cf39da653b25c3",
        "dcfe74ebfe0df65745d83e179343c188faf2bf1b395d9bada5ba56e243fdddf5",
        "8b3ed8af70bd3b1d283fdbd462a4bc22044c6d1877fac90ed56cf8d7e5c80423",
    }
)
FORBIDDEN_LENGTHS = (4, 6, 9, 10)


def forbidden_words(
    text: str, digests: frozenset[str] = FORBIDDEN_DIGESTS, lengths: tuple[int, ...] = FORBIDDEN_LENGTHS
) -> set[str]:
    """The words of `text` (lowercased, split at every non-alphanumeric character, so identifiers split at `_`, `-`
    and `.`) that start with a forbidden term."""
    found = set()
    for word in set(re.findall(r"[a-z0-9]+", text.lower())):
        if any(hashlib.sha256(word[:n].encode()).hexdigest() in digests for n in lengths if len(word) >= n):
            found.add(word)
    return found


def test_the_trace_guard_flags_words_and_identifier_parts_starting_with_a_forbidden_term() -> None:
    digests = frozenset({hashlib.sha256(b"zorblat").hexdigest()})
    text = "The Zorblat app, ZORBLAT_TOKEN, zorblatDB and docs/zorblat-specs; zorbla and xzorblat pass."
    assert forbidden_words(text, digests, (7,)) == {"zorblat", "zorblatdb"}


def test_no_source_application_traces() -> None:
    offenders = {
        str(path.relative_to(ROOT)): sorted(words)
        for path in tracked_files()
        if (words := forbidden_words(path.read_text(errors="ignore")))
    }
    assert offenders == {}


def test_text_files_end_with_one_newline() -> None:
    for path in tracked_files():
        data = path.read_bytes()
        if not data or b"\0" in data:
            continue
        assert data.endswith(b"\n") and not data.endswith(b"\n\n"), path.relative_to(ROOT)


def test_project_setup_reuses_recorded_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from delivery import github_setup

    kit = tmp_path / ".splice"
    kit.mkdir(parents=True)
    (kit / "config.json").write_text(
        json.dumps({"schemaVersion": 1, "spliceVersion": VERSION, "project": {"number": 4, "url": "u"}})
    )
    calls: list[str] = []
    monkeypatch.setattr(github_setup, "repo_of", lambda _target: "octo/app")
    monkeypatch.setattr(github_setup, "gh", lambda *args, **_kw: [] if "/issues?" in args[1] else {"node_id": "R_1"})

    def graphql(query: str, **variables: object) -> dict:
        calls.append(query.split("(", 1)[0].split("{", 1)[0].strip())
        if "repositoryOwner" in query:
            return {"repositoryOwner": {"__typename": "User", "id": "U_1"}}
        if "items(first:100" in query:
            return {"node": {"items": {"nodes": [], "pageInfo": {"hasNextPage": False}}}}
        lanes = [{"id": f"o{i}", "name": lane} for i, (lane, _, _) in enumerate(github_setup.LANES)]
        project = {"id": "P_4", "number": 4, "url": "u", "title": "Delivery", "field": {"id": "F", "options": lanes}}
        return {"user": {"projectV2": project}}

    monkeypatch.setattr(github_setup, "graphql", graphql)
    monkeypatch.setattr(github_setup, "has_status_board", lambda *_args: True)
    assert github_setup.project(tmp_path, apply=False, number=None, title="t") == 0
    assert not any(call.startswith("mutation") for call in calls)


def test_work_contract_doc_examples_validate() -> None:
    from delivery.contract import classification, declared_kind, validate_contract
    from delivery.specs import catalog

    doc = (ROOT / "docs/work-contract.md").read_text()
    full = re.search(r"### A feature, in full\n\n```markdown\n(.*?)```", doc, flags=re.DOTALL)[1]
    assert len(validate_contract(full).gates) == 5
    feature = re.search(r"```markdown\n(## CSV export\n.*?)```", (ROOT / "docs/specs.md").read_text(), re.DOTALL)[1]
    header = 'type: product-spec\ndomain: reports\nsummary: "Report export."\nimplements: []\ndepends_on: []'
    specs = catalog({"docs/product-specs/reports/export.md": f"---\n{header}\n---\n\n# Export\n\n{feature}"})
    assert specs.errors == []
    assert classification(validate_contract(full), specs).summary == {"kind": "afk-deliver"}
    criteria = re.search(r"### Acceptance criteria\n\n(.*?)\n\n### References", full, flags=re.DOTALL)[1]
    kinds = {"Research": "afk-research", "Decision": "hitl-decide", "Spec": "afk-spec", "Fix": "afk-fix"}
    tables = dict(re.findall(r"(?m)^### (Research|Decision|Spec|Fix)\n\n```markdown\n((?:\|.*\n)+)```", doc))
    assert set(tables) == set(kinds)
    for name, table in tables.items():
        body = full.replace(criteria, table.strip()).replace("### Kind\n\nafk-deliver", f"### Kind\n\n{kinds[name]}")
        body = body.replace("medium, 600", "high, 600")
        assert declared_kind(validate_contract(body)) == kinds[name]


def test_no_task_agent_role_or_supporting_tasks() -> None:
    pattern = re.compile(r"task[ -]agent|supporting[ -]tasks?", re.IGNORECASE)
    offenders = [
        str(path.relative_to(ROOT))
        for path in tracked_files()
        if path.name != "test_plugin.py" and pattern.search(path.read_text(errors="ignore"))
    ]
    assert offenders == []


@pytest.mark.spec("ASSIST-AVAIL-1")
def test_assistant_uses_no_sub_agents() -> None:
    agent = ROOT / "kit/.github/agents/splice-factory-assistant.agent.md"
    meta = frontmatter(agent)
    assert meta["agents"] == "[]"
    assert "agent," not in meta["tools"].replace(" ", "") + ","
    assert (
        "Read `.github/instructions/splice.instructions.md`, then load splice-factory-assistant." in agent.read_text()
    )
    assert "use no sub-agents" in (ROOT / "kit/.github/skills/splice-factory-assistant/SKILL.md").read_text()


def test_role_definitions_stay_thin() -> None:
    for path, limit in (
        (ROOT / "kit/.github/agents/splice-factory-assistant.agent.md", 2),
        (ROOT / "kit/.github/skills/splice-delivery-lead/SKILL.md", 12),
        (ROOT / "kit/.github/skills/splice-factory-assistant/SKILL.md", 12),
        (ROOT / "kit/.github/skills/splice-delivery-workflow/SKILL.md", 6),
    ):
        body = path.read_text().split("---\n", 2)[2]
        assert len([line for line in body.splitlines() if line.strip()]) <= limit, path


def test_every_splice_command_named_in_skills_and_docs_exists() -> None:
    sys.path.insert(0, str(ENTRY.parent))
    from splice import COMMANDS

    skills = ROOT / "kit/.github/skills"
    texts = [path.read_text() for path in (*skills.glob("*/SKILL.md"), *skills.glob("*/references/*.md"))]
    texts += [path.read_text() for path in (*ROOT.glob("docs/*.md"), ROOT / "README.md", ROOT / "DECK.md")]
    texts += [(ROOT / "kit/.github/instructions/splice.instructions.md").read_text()]
    named = {match for text in texts for match in re.findall(r"splice\.py ([a-z][a-z-]*)", text)}
    assert named and named <= set(COMMANDS), named - set(COMMANDS)
    stale = re.compile(r"\.github/splice/scripts/\w|\b(?:lead|assistant|status|splice_ci|splice_specs|install)\.py\b")
    assert [text[:60] for text in texts if stale.search(text)] == []

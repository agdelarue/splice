"""SPLICE's project-facing interfaces and their recorded old-to-new mappings (DEP-SPLICE-6, DEP-SPLICE-3).

A delivery to SPLICE's source that removes or renames an interface a project may integrate with (a command, an
option, a configuration key, a reusable workflow or its inputs, outputs and secrets, a seeded template, a skill, the
agent, the instructions, the contract form or a hook file) records each change and the adaptation projects need in
`interface-changes.json`, in the same diff. The spec check reports an interface the diff removes without a recorded
mapping, so discovery never waits for release time, and promotion carries the mappings recorded since the previous
release into the generated release notes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

from delivery import publication

KIT = "kit/.github"
CLI = f"{KIT}/skills/splice-cli"
RECORD = f"{CLI}/interface-changes.json"
ENTRY = f"{CLI}/scripts/splice.py"
MANIFEST = f"{CLI}/version.json"
CONFIG_TEMPLATE = f"{CLI}/templates/.splice/config.json"
ENTRY_KEYS = ("old", "new", "adaptation")


def splice_source(files: Mapping[str, str]) -> bool:
    """Whether these files are SPLICE's own source, whose kit projects install."""
    try:
        return json.loads(files.get(MANIFEST, "")).get("name") == "splice"
    except (ValueError, AttributeError):
        return False


def _commands(files: Mapping[str, str]) -> tuple[set[str], dict[str, list[str]]]:
    """`splice.py` commands, and each delivery module's commands."""
    modules: dict[str, list[str]] = {}
    names = set()
    for name, module in re.findall(r'^\s+"([a-z][\w-]*)": \("delivery\.(\w+)",', files.get(ENTRY, ""), re.M):
        names.add(f"splice.py {name}")
        modules.setdefault(module, []).append(name)
    return names, modules


def _workflow_interface(name: str, text: str) -> set[str]:
    """A reusable workflow and the inputs, outputs and secrets of its `workflow_call` trigger."""
    found = {f"workflow {name}"}
    lines = text.splitlines()
    for index, line in enumerate(lines):
        trigger = re.fullmatch(r"(\s*)workflow_call:\s*", line)
        if trigger is None:
            continue
        depth, section = len(trigger[1]), None
        for inner in lines[index + 1 :]:
            if not inner.strip() or inner.lstrip().startswith("#"):
                continue
            indent = len(inner) - len(inner.lstrip())
            if indent <= depth:
                break
            key = re.fullmatch(r"\s*([\w-]+):.*", inner)
            if key is None:
                continue
            if section is None or indent <= section[0]:
                section = (indent, key[1])
            elif indent == section[0] + 2 and section[1] in {"inputs", "outputs", "secrets"}:
                found.add(f"workflow {name} {section[1][:-1]} {key[1]}")
    return found


def _config_keys(text: str) -> set[str]:
    """Dotted keys of the seeded configuration template, its `{{PLACEHOLDER}}` values aside."""
    try:
        data = json.loads(re.sub(r"\{\{[A-Z_]+\}\}", "null", text))
    except ValueError:
        return set()
    keys: set[str] = set()

    def walk(value: object, prefix: str) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                keys.add(f"config {prefix}{key}")
                walk(item, f"{prefix}{key}.")

    walk(data, "")
    return keys


def inventory(files: Mapping[str, str]) -> set[str]:
    """The project-facing interfaces SPLICE's source at these files offers, one identifier each."""
    names, modules = _commands(files)
    for module, commands in modules.items():
        text = files.get(f"{CLI}/scripts/delivery/{module}.py", "")
        prefix = "splice.py " + "|".join(sorted(commands))
        names |= {f"{prefix} {sub}" for sub in re.findall(r'add_parser\(\s*"([\w-]+)"', text)}
        names |= {f"{prefix} {option}" for option in re.findall(r'add_argument\(\s*"(--[\w-]+)"', text)}
    names |= _config_keys(files.get(CONFIG_TEMPLATE, ""))
    for path, text in files.items():
        workflow = re.fullmatch(rf"{re.escape(KIT)}/workflows/(splice-[\w-]+\.ya?ml)", path)
        if workflow:
            names |= _workflow_interface(workflow[1], text)
        elif path.startswith(f"{CLI}/templates/"):
            names.add(f"template {path.removeprefix(f'{CLI}/templates/')}")
        elif path.startswith(f"{KIT}/extensions/splice-exploration/"):
            names.add(f"extension {path.removeprefix(f'{KIT}/extensions/')}")
        elif skill := re.fullmatch(rf"{re.escape(KIT)}/skills/(splice-[\w-]+)/SKILL\.md", path):
            names.add(f"skill {skill[1]}")
        elif re.fullmatch(rf"{re.escape(KIT)}/(agents|instructions|ISSUE_TEMPLATE)/[^/]+", path):
            names.add(path.removeprefix(f"{KIT}/").replace("/", " ", 1))
    hooks = files.get(f"{CLI}/scripts/delivery/install.py", "")
    names |= {f"hook {hook}" for hook in re.findall(r'"(post-checkout(?:\.[\w-]+)?)"', hooks)}
    return names


def entries(text: str | None) -> list[dict[str, str]]:
    """The recorded mappings; ValueError when the record is malformed."""
    if text is None:
        return []
    data = json.loads(text)
    changes = data.get("changes") if isinstance(data, dict) and data.get("schema") == 1 else None
    if not isinstance(changes, list) or not all(
        isinstance(item, dict)
        and set(item) == set(ENTRY_KEYS)
        and all(isinstance(item[key], str) and item[key].strip() for key in ENTRY_KEYS)
        for item in changes
    ):
        raise ValueError(f'{RECORD} must be {{"schema": 1, "changes": [{{"old", "new", "adaptation"}}]}}')
    return changes


def check(files: Mapping[str, str], before: Mapping[str, str]) -> tuple[list[dict[str, str]], list[str]]:
    """(the mappings this diff records, the errors): on SPLICE's source, every interface the diff removes needs a
    recorded mapping naming it as `old`, and recorded mappings are never edited or removed."""
    if not splice_source(files) or not splice_source(before):
        return [], []
    try:
        now, earlier = entries(files.get(RECORD)), entries(before.get(RECORD))
    except ValueError as error:
        return [], [str(error)]
    errors = [
        f"{RECORD}: recorded mapping {index} (changes[{index}]) was edited or removed"
        for index, item in enumerate(earlier)
        if item not in now
    ]
    added = [item for item in now if item not in earlier]
    # Release notes publish every recorded mapping, so each one passes the publication check when recorded; a failing
    # one is reported by field and category and never shown.
    facts = publication.local_facts()
    unsafe = [item for item in added if publication.findings(item, facts)]
    errors += [
        f"{RECORD}: {finding['field']} fails the publication check ({finding['category']})"
        for finding in publication.findings({"changes": {str(now.index(item)): item for item in unsafe}}, facts)
    ]
    added = [item for item in added if item not in unsafe]
    recorded = {item["old"] for item in now}
    removed = sorted(inventory(before) - inventory(files))
    errors += [
        f"project-facing interface {name!r} is removed or renamed without a recorded old-to-new mapping in {RECORD}"
        for name in removed
        if name not in recorded
    ]
    return added, errors


def notes_section(current: str | None, previous: str | None) -> str:
    """The generated release notes' section carrying every mapping recorded since the previous release; empty when
    none was recorded."""
    known = entries(previous)
    added = [item for item in entries(current) if item not in known]
    if not added:
        return ""
    publication.require(added, "changes")

    def cell(value: str) -> str:
        return " ".join(value.split()).replace("|", "\\|")

    rows = "\n".join(f"| {cell(i['old'])} | {cell(i['new'])} | {cell(i['adaptation'])} |" for i in added)
    return f"## Project-facing interface changes\n\n| Old | New | Adaptation |\n|---|---|---|\n{rows}\n"

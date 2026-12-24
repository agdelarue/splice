"""The publication check every publisher applies before content becomes a public record (PUBCHECK-1..5).

One function walks the complete content with the field path of each string, including nested JSON values and copied
earlier values, and reports `{field, category}` findings without any of the failing text. It recognizes the engine
categories below and passes everything else, usage measurements, `https` links and absolute paths outside a personal
home directory included (PUBCHECK-3); private contacts in prose, unrelated project references, raw logs and quoted
human questions or replies remain the authoring agent's review. A command result's `private` section is private output
and is not checked. Workflows and tool commands refuse failing new content (`require`), publish an earlier entry
failing the check as its source-linked `withheld:<category>` placeholder (`withheld`) and print diagnostics naming only
categories (`screened`) (PRIV-OUT-1..3).
"""

from __future__ import annotations

import getpass
import json
import os
import re
import socket
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

UNSAFE = "unsafe-content"
CATEGORIES = (
    "local-path",
    "chat-route",
    "local-identity",
    "credential",
    "private-contact",
    "terminal-control",
)
# The result section a local command hands only to its local caller (PRIV-PUB-8).
PRIVATE = "private"
# The usage measurements a usage record of schema 2 (an earlier release's Budget accounting only) left out; they are
# public like every other measurement (PRIV-USAGE-1).
USAGE_DETAIL = frozenset({"model", "models_used", "model_calls", "tokens", "active_min", "elapsed_min"})
# The chat-link placeholder the history repair writes, valid wherever a chat link is (REPAIR-7, PUBCHECK-3).
WITHHELD_ROUTE = re.compile(r"agent-host-session://withheld/[0-9a-f]{32}")
_URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s<>()\[\]`'\"]*")
_ALLOWED_SCHEMES = frozenset({"https", "http", "mailto"})
_USERINFO = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s/@]+@")
_TOKENS = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})\b")
# A path under a personal home directory: `/home/<name>` (a hosted runner's `/home/runner` aside), `/Users/<name>`,
# `/root` or a drive-letter `\Users\<name>`; other absolute paths (`/usr/bin/python3`, `/tmp/check.log`) pass.
_PERSONAL = (
    r"(?<![\w.~:/-])(?:/home/(?!runner(?![\w.-]))[\w.-]+|/Users/[\w.-]+|/root)(?=[/\s<>()\[\]`'\"]|$)"
    r"|(?<![\w])[A-Za-z]:[\\/]Users[\\/][^\\/\s]+"
)
_ABSOLUTE = re.compile(_PERSONAL)
_PERSONAL_SPAN = re.compile(rf"(?:{_PERSONAL})[^\s<>()\[\]`'\"]*")
_HOME = re.compile(r"(?<![\w])~[\\/]")
_FILE_URI = re.compile(r"\bfile:", re.IGNORECASE)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_NOREPLY = "@users.noreply.github.com"
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_HOLDER = re.compile(r"\S+@\S+:\d+")


@dataclass(frozen=True)
class Locals:
    """The workstation facts the check refuses: home directory, clone path, host and user names, and every chat route
    the private local state recorded."""

    home: str = ""
    clone: str = ""
    hostname: str = ""
    user: str = ""
    routes: frozenset[str] = field(default_factory=frozenset)


def local_facts(clone: str = "", routes: Iterable[str] = ()) -> Locals:
    """This workstation's facts, read from the environment."""
    try:
        user = getpass.getuser()
    except (KeyError, OSError):
        user = ""
    return Locals(
        home=os.environ.get("HOME") or str(Path.home()),
        clone=clone,
        hostname=socket.gethostname(),
        user=user,
        routes=frozenset(routes),
    )


def _string_findings(text: str, facts: Locals) -> list[str]:
    found: list[str] = []
    if _CONTROL.search(text) or "\x1b" in text:
        found.append("terminal-control")
    if _USERINFO.search(text) or _TOKENS.search(text):
        found.append("credential")
    if any(route and route in text for route in facts.routes):
        found.append("chat-route")
    for match in _URL.finditer(text):
        scheme = match[0].split(":", 1)[0].lower()
        if scheme not in _ALLOWED_SCHEMES and scheme != "file" and not WITHHELD_ROUTE.fullmatch(match[0]):
            found.append("chat-route")
            break
    outside = _URL.sub(" ", text)
    if (
        _FILE_URI.search(text)
        or _ABSOLUTE.search(outside)
        or _HOME.search(outside)
        or (len(facts.home) > 1 and facts.home in text)
        or (len(facts.clone) > 1 and facts.clone in text)
    ):
        found.append("local-path")
    identity = False
    if facts.hostname and facts.hostname != "localhost":
        identity = re.search(rf"(?<![\w.-]){re.escape(facts.hostname)}(?![\w-])", text) is not None
    if facts.user and not identity:
        user = re.escape(facts.user)
        identity = re.search(rf"[\\/]{user}(?:[\\/]|$)|(?<![\w.-]){user}@", text) is not None
    if identity:
        found.append("local-identity")
    if any(not email.lower().endswith(_NOREPLY) for email in _EMAIL.findall(text)):
        found.append("private-contact")
    return list(dict.fromkeys(found))


def findings(content: Any, facts: Locals, path: str = "") -> list[dict[str, str]]:
    """Every `{field, category}` the content fails, in content order; the result never holds the failing text."""
    found: list[dict[str, str]] = []

    def walk(value: Any, where: str, parent: str | None) -> None:
        if isinstance(value, dict):
            for key in sorted(value, key=str):
                name = f"{where}.{key}" if where else str(key)
                if key in {"pid", "process"} and isinstance(value[key], int):
                    found.append({"field": name, "category": "local-identity"})
                    continue
                if key == "holder" and isinstance(value[key], str) and _HOLDER.fullmatch(value[key]):
                    found.append({"field": name, "category": "local-identity"})
                    continue
                walk(value[key], name, str(key))
        elif isinstance(value, list | tuple):
            for index, item in enumerate(value):
                walk(item, f"{where}[{index}]", parent)
        elif isinstance(value, str):
            found.extend(
                {"field": where or "content", "category": category} for category in _string_findings(value, facts)
            )

    walk(content, path, None)
    return found


def result_findings(value: dict[str, Any], facts: Locals) -> list[dict[str, str]]:
    """A command result's findings outside its private section."""
    return findings({key: item for key, item in value.items() if key != PRIVATE}, facts)


# Every other publisher: workflows and tool commands (PRIV-OUT-1..3, PUBCHECK-4).


def described(found: list[dict[str, str]]) -> str:
    """The findings as `field (category)` text, never the failing content."""
    return ", ".join(f"{item['field']} ({item['category']})" for item in found)


class UnsafeContent(RuntimeError):
    """New content failed the publication check; nothing of it was written. The message names only field paths and
    categories (PUBCHECK-2)."""

    def __init__(self, found: list[dict[str, str]]) -> None:
        self.findings = found
        super().__init__(f"{UNSAFE}: content failed the publication check: {described(found)}; nothing was written")


def require(content: Any, path: str = "content", facts: Locals | None = None) -> None:
    """Refuse content about to be sent or printed when any of it fails the check (PUBCHECK-1)."""
    found = findings(content, facts or local_facts(), path)
    if found:
        raise UnsafeContent(found)


def categories(text: str, facts: Locals | None = None) -> list[str]:
    """The categories one copied value fails, in check order; empty when it passes."""
    return _string_findings(text, facts or local_facts())


_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~])?")
_FILE_SPAN = re.compile(r"\bfile:\S*", re.IGNORECASE)
_HOME_SPAN = re.compile(r"(?<![\w])~[\\/]\S*")


def _occurrences(text: str, value: str) -> list[tuple[int, int]]:
    found, start = [], text.find(value)
    while value and start >= 0:
        found.append((start, start + len(value)))
        start = text.find(value, start + 1)
    return found


def spans(text: str, facts: Locals | None = None) -> list[tuple[int, int, str]]:
    """The failing spans of one string, in text order, overlapping spans merged under the category of the one that
    starts first (the longer on a tie): what the separately authorized history repair replaces with
    `withheld:<category>`, leaving every other byte (PRIV-REPAIR-7)."""
    facts = facts or local_facts()
    found: list[tuple[int, int, str]] = []
    found += [(m.start(), m.end(), "terminal-control") for m in _ANSI.finditer(text)]
    found += [(m.start(), m.end(), "terminal-control") for m in _CONTROL.finditer(text)]
    for match in _URL.finditer(text):
        scheme = match[0].split(":", 1)[0].lower()
        if _USERINFO.match(text, match.start()):
            found.append((match.start(), match.end(), "credential"))
        elif scheme not in _ALLOWED_SCHEMES and scheme != "file" and not WITHHELD_ROUTE.fullmatch(match[0]):
            found.append((match.start(), match.end(), "chat-route"))
    found += [(m.start(), m.end(), "credential") for m in _TOKENS.finditer(text)]
    found += [(s, e, "chat-route") for route in facts.routes for s, e in _occurrences(text, route)]
    outside = _URL.sub(lambda match: " " * len(match[0]), text)
    for pattern, where in ((_FILE_SPAN, text), (_PERSONAL_SPAN, outside), (_HOME_SPAN, outside)):
        found += [(m.start(), m.end(), "local-path") for m in pattern.finditer(where)]
    for value in (facts.home, facts.clone):
        if len(value) > 1:
            found += [(s, e, "local-path") for s, e in _occurrences(text, value)]
    if facts.hostname and facts.hostname != "localhost":
        host = re.compile(rf"(?<![\w.-]){re.escape(facts.hostname)}(?![\w-])")
        found += [(m.start(), m.end(), "local-identity") for m in host.finditer(text)]
    if facts.user:
        user = re.escape(facts.user)
        for pattern in (rf"[\\/]{user}(?=[\\/]|$)", rf"(?<![\w.-]){user}@"):
            found += [(m.start(), m.end(), "local-identity") for m in re.finditer(pattern, text)]
    found += [
        (m.start(), m.end(), "private-contact") for m in _EMAIL.finditer(text) if not m[0].lower().endswith(_NOREPLY)
    ]
    merged: list[tuple[int, int, str]] = []
    for start, end, category in sorted(found, key=lambda span: (span[0], -span[1])):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]), merged[-1][2])
        else:
            merged.append((start, end, category))
    return merged


def withhold_spans(text: str, facts: Locals | None = None) -> str:
    """The text with each failing span replaced by `withheld:<category>`."""
    for start, end, category in reversed(spans(text, facts)):
        text = text[:start] + f"withheld:{category}" + text[end:]
    return text


def holds_token(text: str) -> bool:
    """Whether the text holds a token in a format GitHub documents for its tokens."""
    return _TOKENS.search(text) is not None


def withheld(category: str, source: str) -> str:
    """The placeholder a publisher writes in place of a whole earlier entry that fails the check (`<category>`) or
    predates it and the author's review (`unreviewed`), linking the record it stays discoverable at (PUBCHECK-4)."""
    return f"`withheld:{category}` ([source]({source}))"


def screened(text: str, facts: Locals | None = None) -> str:
    """A diagnostic or copied external value as it may be printed or published: itself when it passes, otherwise
    `withheld:<category>` naming only what failed, never any of the text."""
    found = categories(text, facts)
    return text if not found else " ".join(f"withheld:{category}" for category in found)


def safe_result(value: dict[str, Any], facts: Locals | None = None) -> dict[str, Any]:
    """A tool command's printed result: itself when its public part passes, else an `unsafe-content` refusal naming
    only field paths and categories (PRIV-PUB-6)."""
    found = result_findings(value, facts or local_facts())
    if not found:
        return value
    return {"ok": False, "refusal": UNSAFE, "findings": found}


def screened_value(value: Any, facts: Locals | None = None) -> Any:
    """A report line with each string failing the check replaced by its categories, keeping its shape; a `private`
    section stays with the local caller unchanged."""
    facts = facts or local_facts()
    if isinstance(value, dict):
        return {key: item if key == PRIVATE else screened_value(item, facts) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [screened_value(item, facts) for item in value]
    if isinstance(value, str):
        return screened(value, facts)
    return value


def dumps(value: Any, **options: Any) -> str:
    """One printed report line of setup, install, upgrade, doctor or GitHub setup: JSON whose strings pass the check
    (PRIV-OUT-3)."""
    return json.dumps(screened_value(value), **options)

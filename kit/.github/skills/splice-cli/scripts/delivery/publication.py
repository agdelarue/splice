"""The publication check every publisher applies before content becomes a public record (PUBCHECK-1..3).

One function walks the complete content with the field path of each string, including nested JSON values and copied
earlier values, and reports `{field, category}` findings without any of the failing text. It recognizes the engine
categories below and passes everything else; private contacts in prose, unrelated project references and raw logs
remain the authoring agent's review. A command result's `private` section is private output and is not checked.
"""

from __future__ import annotations

import getpass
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
    "usage-detail",
    "terminal-control",
)
# The result section a local command hands only to its local caller (PRIV-PUB-8).
PRIVATE = "private"
# Usage fields that stay in private local state; a public usage record or Project mirror outside a verified private
# Project never carries them.
USAGE_DETAIL = frozenset({"model", "models_used", "model_calls", "tokens", "active_min", "elapsed_min"})
_URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s<>()\[\]`'\"]*")
_ALLOWED_SCHEMES = frozenset({"https", "http", "mailto"})
_USERINFO = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s/@]+@")
_TOKENS = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})\b")
_ABSOLUTE = re.compile(r"(?<![\w.~:/-])/[^\s/<>()\[\]`'\"]+/[^\s<>()\[\]`'\"]+")
_DRIVE = re.compile(r"(?<![\w])[A-Za-z]:[\\/][^\s]")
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
        if scheme not in _ALLOWED_SCHEMES and scheme != "file":
            found.append("chat-route")
            break
    outside = _URL.sub(" ", text)
    if (
        _FILE_URI.search(text)
        or _ABSOLUTE.search(outside)
        or _DRIVE.search(outside)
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
                if parent == "usage" and key in USAGE_DETAIL:
                    found.append({"field": name, "category": "usage-detail"})
                    continue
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

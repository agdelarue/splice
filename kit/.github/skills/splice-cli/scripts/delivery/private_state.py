"""The clone's private local state: host-private operational facts SPLICE keeps off GitHub, shared by the clone's
worktrees, never authority and never a lifecycle fact.

It lives in `splice/private/` inside the Git common directory and holds exactly three kinds of JSON file (PRIV-LOCAL-1):
host bindings (assignment ID to issue, the worktree's absolute Git directory and branch; route references to issue,
kind `assistant` or `lead` and the chat route; this clone's queue lease IDs), the history repair's preview and
journal, and preview-only usage detail by acceptance awaiting restoration. It stores no lane, decision, other usage
measurement, human reply, question, option, sent message or other conversation content: state an earlier release
wrote of those kinds is deleted the first time a command opens the store (PSTATE-STORE-4). Public records cite a
chat route only by its random reference; a missing or unreadable fact grants nothing.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
import stat
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

UNAVAILABLE = "private-state-unavailable"
ASSIGNMENT = re.compile(r"asg_[0-9a-f]{32}")
LEASE = re.compile(r"lease_[0-9a-f]{32}")
REFERENCE = re.compile(r"private:[0-9a-f]{32}")
LEGACY_OWNER = re.compile(r"legacy:[1-9][0-9]*")
# What a private reference stands for: only a chat route, of the originating Assistant or of the Lead; a reference
# resolves only for its own issue and kind.
KINDS = frozenset({"assistant", "lead"})
ROUTE_KINDS = KINDS
# The route kinds an earlier release named, read as the current ones.
RENAMED_KINDS = {"assistant-chat": "assistant", "lead-chat": "lead"}
# Conversation copies an earlier release kept as private references, deleted on first open, by the kind reported.
REDUCED_KINDS = {
    "human-reply": "reply",
    "answer": "reply",
    "authorization": "reply",
    "question": "question",
    "notification": "message",
    "delegation": "delegation",
}
# A stored repair preview of this release; any other holds the original bytes an earlier release kept.
PREVIEW_VERSION = 2
# This clone's most recent lease IDs kept to recognize its own lease in diagnostics; a lease lives 900 s, so a step
# per command never needs more than a few of them.
LEASES_KEPT = 256


class PrivateStateError(Exception):
    """The private local state cannot be written or verified: nothing that refers to it may be published."""


def _token(prefix: str) -> str:
    """16 bytes of the operating system's secure random source, as 32 lowercase hex digits."""
    return prefix + secrets.token_hex(16)


def new_assignment() -> str:
    return _token("asg_")


def new_lease() -> str:
    return _token("lease_")


def new_reference() -> str:
    return _token("private:")


def inside_work_tree(path: Path) -> bool:
    """Whether Git treats `path` as part of a working tree (where it could be tracked); unreadable counts as inside."""
    probe = path if path.is_dir() else path.parent
    while not probe.exists():
        probe = probe.parent
    try:
        out = subprocess.run(
            ["git", "-C", str(probe), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return out.returncode == 0 and out.stdout.strip() == "true"


class PrivateState:
    """The private store at `directory`; `inside_work_tree` is the location check (injectable for tests)."""

    def __init__(self, directory: Path, *, inside: Callable[[Path], bool] = inside_work_tree) -> None:
        self.directory = directory
        self._inside = inside
        # The counts by kind of earlier conversation copies this instance deleted on first open (PSTATE-STORE-4).
        self.reduced: dict[str, int] = {}
        self._reduced = False

    @classmethod
    def for_common_dir(cls, common_dir: str) -> PrivateState:
        return cls(Path(common_dir).resolve() / "splice" / "private")

    # Location and permissions.

    def _owner_only(self, path: Path, mask: int) -> bool:
        info = path.stat()
        return info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & mask == 0

    def _verify(self) -> None:
        if self._inside(self.directory):
            raise PrivateStateError("the private state location is inside a working tree, where Git could track it")
        if not self._owner_only(self.directory, 0o077):
            raise PrivateStateError("the private state directory is not restricted to the current user")
        for entry in self.directory.iterdir():
            if not self._owner_only(entry, 0o077):
                raise PrivateStateError(f"private state file {entry.name} is not restricted to the current user")

    def _present(self) -> bool:
        try:
            self.directory.lstat()
        except FileNotFoundError:
            return False
        except OSError as error:
            raise PrivateStateError("cannot verify the private state location") from error
        return True

    def _ensure(self) -> None:
        try:
            if not self._present():
                if self._inside(self.directory):
                    raise PrivateStateError(
                        "the private state location is inside a working tree, where Git could track it"
                    )
                self.directory.mkdir(parents=True, mode=0o700)
                self.directory.chmod(0o700)
            self._verify()
        except OSError as error:
            raise PrivateStateError(f"the private state is unavailable: {error.strerror or error}") from error

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._ensure()
        try:
            descriptor = os.open(self.directory / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        except OSError as error:
            raise PrivateStateError(f"the private state is unavailable: {error.strerror or error}") from error
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX)
                if not self._reduced:
                    self._reduce()
                yield
            finally:
                os.close(descriptor)
        except OSError as error:
            raise PrivateStateError("cannot access locked private state") from error

    # Reduction of earlier state (PSTATE-STORE-4, PRIV-LOCAL-2).

    def _reduce(self) -> None:
        """Delete every conversation copy and repair original an earlier release stored, reading the store back,
        before any other write; host bindings and preview-only usage detail stay."""
        counts: dict[str, int] = {}
        references = self._read("references.json")
        kept: dict[str, Any] = {}
        for key, entry in references.items():
            kind = entry.get("kind") if isinstance(entry, dict) else None
            if not isinstance(kind, str):
                raise PrivateStateError("invalid private reference")
            if kind in KINDS:
                kept[key] = entry
            elif kind in RENAMED_KINDS:
                kept[key] = {**entry, "kind": RENAMED_KINDS[kind]}
            else:
                name = REDUCED_KINDS.get(str(kind), "other")
                counts[name] = counts.get(name, 0) + 1
        if kept != references:
            self._write("references.json", kept)
        previews = self._read("repair-previews.json")
        current = {
            digest: preview
            for digest, preview in previews.items()
            if isinstance(preview, dict) and preview.get("version") == PREVIEW_VERSION
        }
        if len(current) != len(previews):
            counts["repair-original"] = len(previews) - len(current)
            self._write("repair-previews.json", current)
        self.reduced = counts
        self._reduced = True

    def reduce(self) -> dict[str, int]:
        """Open the store, reducing earlier state first; the counts deleted by kind, never their content. An absent
        store has nothing to reduce and is not created."""
        if not self._reduced and self._present():
            with self._locked():
                pass
        return dict(self.reduced)

    def take_reduced(self) -> dict[str, int]:
        """The counts deleted by the reduction, once: what one command result reports."""
        reduced, self.reduced = self.reduced, {}
        return reduced

    # JSON files.

    def _read(self, name: str, *, required: bool = False) -> dict[str, Any]:
        path = self.directory / name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            if required:
                raise PrivateStateError(f"private state file {name} missing on readback") from error
            return {}
        except (OSError, UnicodeError, ValueError) as error:
            raise PrivateStateError(f"private state file {name} is unreadable") from error
        if not isinstance(data, dict):
            raise PrivateStateError(f"private state file {name} is not an object")
        return data

    def _write(self, name: str, data: dict[str, Any]) -> None:
        path = self.directory / name
        temporary = self.directory / f".{name}.{secrets.token_hex(4)}"
        text = json.dumps(data, sort_keys=True, indent=1) + "\n"
        try:
            descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(temporary, path)
        except OSError as error:
            temporary.unlink(missing_ok=True)
            raise PrivateStateError(f"the private state is unavailable: {error.strerror or error}") from error
        if self._read(name, required=True) != json.loads(text):
            raise PrivateStateError(f"private state file {name} did not read back intact")

    def _update(self, name: str, change: Callable[[dict[str, Any]], Any]) -> Any:
        """Read, change and write one file under the store lock, verifying the readback."""
        with self._locked():
            data = self._read(name)
            value = change(data)
            self._write(name, data)
            return value

    def _lookup(self, name: str) -> dict[str, Any]:
        """A read for resolution, after the reduction of earlier state: an absent or unreadable store resolves
        nothing."""
        try:
            self.reduce()
            return self._read(name)
        except PrivateStateError:
            return {}

    # Assignments.

    def assignment(self, issue: int, reservation: str, git_dir: str, branch: str) -> str:
        """The assignment of this reservation in this exact worktree and branch, drawing a new ID only when none was
        written before; written and read back before any public record names it."""

        def change(data: dict[str, Any]) -> str:
            wanted = {"issue": issue, "reservation": reservation, "git_dir": git_dir, "branch": branch}
            for key, entry in data.items():
                if entry == wanted:
                    return key
            key = new_assignment()
            data[key] = wanted
            return key

        return str(self._update("assignments.json", change))

    def assignments(self, issue: int, git_dir: str, branch: str) -> list[str]:
        """The assignment IDs recorded for this issue in exactly this worktree Git directory and branch."""
        self.reduce()
        entries = self._read("assignments.json")
        if not all(isinstance(entry, dict) for entry in entries.values()):
            raise PrivateStateError("invalid private assignment")
        return sorted(
            key
            for key, entry in entries.items()
            if entry.get("issue") == issue and entry.get("git_dir") == git_dir and entry.get("branch") == branch
        )

    # Private references.

    def reference(self, issue: int, kind: str, value: Any, *, reuse: bool = False) -> str:
        """A private reference standing for `value`, written and read back before it is published; `reuse` returns
        the reference already recorded for the same issue, kind and value (one human reply cited by two decisions)."""
        if kind not in KINDS:
            raise ValueError(f"unknown private reference kind {kind}")

        def change(data: dict[str, Any]) -> str:
            wanted = {"issue": issue, "kind": kind, "value": value}
            if reuse:
                for key, entry in sorted(data.items()):
                    if entry == wanted:
                        return key
            key = new_reference()
            data[key] = wanted
            return key

        return str(self._update("references.json", change))

    def resolve(self, reference: object, issue: int, kind: str) -> Any:
        """The value of a reference recorded for this issue and kind; None (unresolved) for any other."""
        if not isinstance(reference, str) or REFERENCE.fullmatch(reference) is None:
            return None
        entry = self._lookup("references.json").get(reference)
        if not isinstance(entry, dict) or entry.get("issue") != issue:
            return None
        if RENAMED_KINDS.get(str(entry.get("kind")), entry.get("kind")) != kind or kind not in KINDS:
            return None
        return entry.get("value")

    def route(self, reference: object, issue: int, kind: str) -> str | None:
        """The chat route a reference stands for, when it resolves."""
        value = self.resolve(reference, issue, kind)
        if isinstance(value, dict):
            value = value.get("route")
        return value if isinstance(value, str) else None

    def routes(self) -> frozenset[str]:
        """Every chat route this clone recorded, for the publication check."""
        found = set()
        for entry in self._lookup("references.json").values():
            value = entry.get("value") if isinstance(entry, dict) else None
            if isinstance(value, dict):
                value = value.get("route")
            if isinstance(value, str) and entry.get("kind") in KINDS | set(RENAMED_KINDS):
                found.add(value)
        return frozenset(found)

    # Expiry by the cleanup sweep (PSTATE-STORE-5, PRIV-LOCAL-3).

    def forget(self, issues: set[int] | frozenset[int]) -> None:
        """Delete these issues' assignment bindings and route references; preview-only usage detail and any repair
        journal stay."""

        def drop(data: dict[str, Any]) -> None:
            for key in [key for key, entry in data.items() if isinstance(entry, dict) and entry.get("issue") in issues]:
                del data[key]

        if not issues or not self.directory.exists():
            return
        self._update("assignments.json", drop)
        self._update("references.json", drop)

    # Preview-only usage detail: an earlier release's closure kept it here while its public record published only
    # Budget accounting; it stays until repair verifies its restoration or applies its decline (PSTATE-STORE-6).

    def record_usage(self, event: str, detail: dict[str, Any]) -> None:
        def change(data: dict[str, Any]) -> None:
            data[event] = detail

        self._update("usage.json", change)

    def usage(self, event: str) -> dict[str, Any] | None:
        value = self._lookup("usage.json").get(event)
        return value if isinstance(value, dict) else None

    def held_usage(self) -> dict[str, dict[str, Any]]:
        """Every held detail by its acceptance URL."""
        self.reduce()
        return {key: value for key, value in self._read("usage.json").items() if isinstance(value, dict)}

    def drop_usage(self, event: str) -> None:
        """Delete one acceptance's held detail, once settled."""

        def change(data: dict[str, Any]) -> None:
            data.pop(event, None)

        self._update("usage.json", change)

    # Queue lease IDs.

    def remember_lease(self, lease: str) -> None:
        def change(data: dict[str, Any]) -> None:
            kept = [item for item in data.get("leases", []) if item != lease][-(LEASES_KEPT - 1) :]
            data["leases"] = [*kept, lease]

        self._update("leases.json", change)

    def owns_lease(self, lease: str) -> bool:
        return lease in self._lookup("leases.json").get("leases", [])

    # The history repair's previews and journal (REPAIR-1, REPAIR-3).

    def save_preview(self, digest: str, preview: dict[str, Any]) -> None:
        """A repair preview by its digest, replacing every earlier one (PRIV-REPAIR-15): its items, whose plans carry
        only replacement values, and its mappings; never an original span (PRIV-REPAIR-2)."""

        def change(data: dict[str, Any]) -> None:
            data.clear()
            data[digest] = {**preview, "version": PREVIEW_VERSION}

        self._update("repair-previews.json", change)

    def preview(self, digest: str) -> dict[str, Any] | None:
        self.reduce()
        value = self._read("repair-previews.json").get(digest)
        return value if isinstance(value, dict) else None

    def previews(self) -> dict[str, dict[str, Any]]:
        """The stored repair preview by its digest, at most the latest: its mappings carry one placeholder per original
        chat route and each start checkpoint's original owner into the next preview and run (REPAIR-7)."""
        if not self.directory.exists():
            return {}
        self.reduce()
        return {key: value for key, value in self._read("repair-previews.json").items() if isinstance(value, dict)}

    def journal(self, digest: str, key: str, step: str, entry: dict[str, Any] | None = None) -> None:
        """Persist one text's `intent` before its edit or its `verified` readback after, with only its URL, id,
        original and replacement digests and plan (`entry`); refuses when unwritten (REPAIR-3)."""

        def change(data: dict[str, Any]) -> None:
            item = data.setdefault(digest, {}).setdefault(key, {"steps": []})
            item.update(entry or {})
            if step not in item["steps"]:
                item["steps"].append(step)

        self._update("repair-journal.json", change)

    def journaled(self, digest: str | None = None) -> dict[str, Any]:
        """The journal of one preview by text: its entry and the steps recorded; every preview's without a digest."""
        self.reduce()
        if digest is None:
            return self._read("repair-journal.json") if self.directory.exists() else {}
        value = self._read("repair-journal.json").get(digest)
        return value if isinstance(value, dict) else {}

"""Private runtime preferences. Format selection belongs to this release, never directory discovery."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import platform
import secrets
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from delivery import common, tier_guide
from delivery.contract import DEFAULT_TIERS
from delivery.tier_guide import Settings


def unique(pairs: list[tuple[str, Any]]) -> Settings:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate preference key")
    return result


def validate(group: str, values: Settings) -> Settings:
    if not isinstance(values, dict) or values.keys() - DEFAULT_TIERS.keys():
        raise ValueError("Expected only routine, standard or critical overrides")
    for tier, value in values.items():
        if group == "models":
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{tier} needs a nonblank model ID")
            value.encode("utf-8")
        elif (
            not isinstance(value, dict)
            or value.keys() != {"minimum", "maximum"}
            or not all(type(n) is int for n in value.values())
            or not 0 < value["minimum"] <= value["maximum"]
        ):
            raise ValueError(f"{tier} needs positive whole credits, minimum <= maximum")
    return values


@dataclass(frozen=True)
class Format:
    version: int
    decode: Callable[[Any], Settings] = lambda data: data
    encode: Callable[[Settings], Any] = lambda values: values
    source: Format | None = None


FORMATS = {"models": Format(1), "budgets": Format(1)}
FILE = "settings.json"


def location() -> Path:
    problem = common.platform_problem()
    if problem:
        raise ValueError(problem)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        raise ValueError("Personal settings are unavailable in automation")
    base = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if platform.system() == "Darwin":
        base = Path.home() / "Library/Application Support"
    elif not base.is_absolute():
        base = Path.home() / ".config"
    if not base.is_absolute() or ".." in base.parts:
        raise ValueError("Choose an absolute configuration home without parent traversal")
    return base / "splice/preferences"


def _exists(fd: int, name: str) -> bool:
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def _outside_git(fd: int) -> None:
    if _exists(fd, ".git") or (_exists(fd, "HEAD") and (_exists(fd, "objects") or _exists(fd, "commondir"))):
        raise ValueError("Choose a configuration home outside Git")


@contextmanager
def directory(path: Path, *, create: bool = False) -> Iterator[int]:
    """Walk without following links; keep reads and replacements relative to checked descriptors."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    base = location().parent.parent
    fd = os.open("/", flags)
    try:
        for i, part in enumerate(path.parts[1:], 1):
            _outside_git(fd)
            if part == ".git":
                raise ValueError("Choose a configuration home outside Git")
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            own = info.st_uid == os.geteuid()
            if not own and (info.st_uid != 0 or i >= len(base.parts) - 1):
                raise ValueError("Unsafe directory owner")
            if info.st_mode & 0o022 and not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
                raise ValueError("Unsafe writable ancestor")
            if i >= len(base.parts) and (info.st_mode & 0o077 or not info.st_mode & stat.S_IXUSR):
                raise ValueError("Private directories require mode 0700")
        _outside_git(fd)
        yield fd
    finally:
        os.close(fd)


def folder(group: str, fmt: Format) -> Path:
    return location() / group / str(fmt.version)


def read(group: str, fmt: Format) -> tuple[Settings, str | None]:
    try:
        with directory(folder(group, fmt)) as fd:
            if not stat.S_ISREG(os.stat(FILE, dir_fd=fd, follow_symlinks=False).st_mode):
                raise ValueError("Expected a private regular file")
            file = os.open(FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(file, "rb") as stream:
                info = os.fstat(file)
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                    or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077
                    or not info.st_mode & stat.S_IRUSR
                ):
                    raise ValueError("Expected a private regular file")
                raw = stream.read()
    except FileNotFoundError:
        return {}, None
    try:
        values = validate(group, fmt.decode(json.loads(raw.decode(), object_pairs_hook=unique)))
    except (ValueError, RecursionError) as error:
        raise ValueError(f"Invalid {group}; correct the file and refresh /splice-preferences") from error
    return values, hashlib.sha256(raw).hexdigest()


def effective_model(tier: str, shared: str) -> str:
    if tier not in DEFAULT_TIERS:
        return shared
    return str(read("models", FORMATS["models"])[0].get(tier, shared))


def replace(fd: int, content: bytes) -> None:
    temporary = f".{secrets.token_hex(16)}.tmp"
    file = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd)
    try:
        with os.fdopen(file, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(file)
        os.replace(temporary, FILE, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(temporary, dir_fd=fd)
        except FileNotFoundError:
            pass


def comparison(
    config: Settings,
    group: str | None = None,
    *,
    edits: Settings | None = None,
    clear: tuple[str, ...] = (),
    importing: bool = False,
) -> Settings:
    defaults = tier_guide.shared(config)
    result: Settings = {"pin": [config["spliceVersion"], config["spliceCommit"]], "defaults": defaults}
    for name, fmt in FORMATS.items():
        field = name.removesuffix("s")
        row: Settings = {"format": fmt.version, "destination": str(folder(name, fmt) / FILE)}
        result[name] = row
        try:
            current, original = read(name, fmt)
        except (ValueError, OSError) as error:
            message = f"{name} unavailable: restore private ownership and access or correct the file, then refresh"
            if name == group:
                raise ValueError(message) from error
            row["error"] = message
            continue
        current = {tier: value for tier, value in current.items() if tier in defaults}
        proposed = current.copy()
        if original is None and fmt.source:
            try:
                imported, source = read(name, fmt.source)
            except (ValueError, OSError):
                row["import_error"] = "Restore or correct the older settings before importing"
            else:
                if source is not None:
                    row["import_format"] = fmt.source.version
                    if importing and name == group:
                        proposed = {tier: value for tier, value in imported.items() if tier in defaults}
                        row["source_revision"] = source
        if name == group:
            if importing:
                if original is not None or not fmt.source or edits is not None or clear:
                    raise ValueError("Import requires a supported source and absent destination, separately")
                if "source_revision" not in row:
                    raise ValueError("No import source; inherit without writing")
                row["source_revision"] = source
            else:
                changes = validate(name, {} if edits is None else edits)
                if (changes.keys() | set(clear)) - defaults.keys() or changes.keys() & set(clear):
                    raise ValueError("Select each supported tier once")
                proposed.update(changes)
                for tier in clear:
                    proposed.pop(tier, None)
        row["revision"] = original
        row["current"] = current
        row["proposed"] = proposed
        row["effective"] = {}
        for tier, shared in defaults.items():
            active = field != "model" or shared[field] is not None
            personal = active and tier in proposed
            row["effective"][tier] = {
                "value": proposed[tier] if personal else shared[field],
                "source": "inactive"
                if not active
                else "personal"
                if personal
                else "shared"
                if shared["model"]
                else "default",
            }
    if group and (importing or result[group]["current"] != result[group]["proposed"]):
        result["group"] = group
        result["preview"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result


def save(refresh: Callable[[], Settings], confirmation: str, verified: list[str]) -> Settings:
    shown = refresh()
    if shown.get("preview") != confirmation:
        raise ValueError("Conflict: refresh the preview and confirm again")
    group = shown["group"]
    row = shown[group]
    values = row["proposed"]
    if group == "models" and any(
        model not in verified for tier, model in values.items() if row["current"].get(tier) != model
    ):
        raise ValueError("Verify selected model access again before confirming")
    # One lock across formats also serializes source edits against first-use imports.
    with directory(location(), create=True) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        view = refresh()
        if view != shown:
            raise ValueError("Conflict: refresh the preview and confirm again")
        fmt = FORMATS[group]
        stored, revision = read(group, fmt)
        if revision != row["revision"]:
            raise ValueError("Conflict: refresh the preview and confirm again")
        values = {tier: value for tier, value in stored.items() if tier not in view["defaults"]} | values
        content = (json.dumps(fmt.encode(values), sort_keys=True) + "\n").encode()
        with directory(folder(group, fmt), create=True) as fd:
            replace(fd, content)
        return {"saved": group}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", nargs="?", choices=FORMATS)
    parser.add_argument("--set", help="Literal JSON object of selected tier overrides")
    parser.add_argument("--clear", action="append", default=[], choices=DEFAULT_TIERS)
    parser.add_argument("--import", dest="importing", action="store_true")
    parser.add_argument("--confirm", help="Exact preview digest approved for this group")
    parser.add_argument("--verified-model", action="append", default=[], help="Selected ID just verified by the host")
    args = parser.parse_args(argv)
    try:
        if not args.group and (args.set is not None or args.clear or args.importing or args.confirm is not None):
            raise ValueError("Select one group")

        edits = json.loads(args.set, object_pairs_hook=unique) if args.set is not None else None
        if args.set is not None and not isinstance(edits, dict):
            raise ValueError("Provide an object of selected overrides")

        def refresh() -> Settings:
            config = common.load_config(required=True)
            if os.environ.get(common.DISPATCHED):
                default, branch = common.default_config(common.repo_root(), config)
                if default is None:
                    raise ValueError(f"Cannot read the pinned defaults on origin/{branch}")
                config = common.merged_config(default)
            return comparison(
                config,
                args.group,
                edits=edits,
                clear=tuple(args.clear),
                importing=args.importing,
            )

        result = refresh() if args.confirm is None else save(refresh, args.confirm, args.verified_model)
        print(json.dumps({"private": result}))
        return 0
    except (common.BlockedError, ValueError, OSError, RecursionError) as error:
        print(json.dumps({"private": {"error": f"{error}; check private settings and refresh /splice-preferences"}}))
        return 2

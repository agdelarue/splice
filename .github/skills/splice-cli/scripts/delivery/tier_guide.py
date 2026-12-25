"""Private host-facing selection and the shared-only part of a tier contract."""

from __future__ import annotations

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from delivery.common import CONFIG_PATH
from delivery.contract import DEFAULT_TIERS, canonical_tier, tiers

if TYPE_CHECKING:
    from delivery.github import Repo

PATH = CONFIG_PATH.as_posix()
MARKER = "Shared Lead defaults: "
PREFERENCES = {
    "routine": ("fast", ("gpt-6-luna", "claude-haiku-4.5")),
    "standard": ("balanced", ("gpt-6.1-sol", "claude-sonnet-5")),
    "critical": ("high-capability", ("gpt-6.3-astra", "claude-opus-5.5")),
}
Settings = dict[str, Any]
Discover = Callable[[], set[str] | None]


@dataclass(frozen=True)
class RootCatalog:
    """One live root read, bound to the calling host rather than a standalone catalog."""

    host: str
    agents: list[dict[str, Any]]
    current: bool


def host_models(
    native: Discover,
    read_root: Callable[[], RootCatalog | None],
    *,
    host: str,
    provider: str,
) -> set[str] | None:
    available = native()
    if available is not None:
        return available
    snapshot = read_root()
    if snapshot is None or not host or not provider or snapshot.host != host or snapshot.current is not True:
        return None
    if not isinstance(snapshot.agents, list) or any(not isinstance(agent, dict) for agent in snapshot.agents):
        raise ValueError("Current host model discovery returned an invalid agent catalog; refresh access")
    agents = [agent for agent in snapshot.agents if agent.get("provider") == provider]
    if not agents:
        return None
    if len(agents) != 1 or not isinstance(agents[0].get("models"), list):
        raise ValueError("Current host model discovery returned an invalid provider catalog; refresh access")
    models = agents[0]["models"]
    if any(
        not isinstance(model, dict)
        or not isinstance(model.get("id"), str)
        or not model["id"]
        or model["id"] != model["id"].strip()
        or model.get("policyState") not in (None, "enabled", "disabled", "unconfigured")
        for model in models
    ):
        raise ValueError("Current host model discovery returned an invalid model catalog; refresh access")
    if len({model["id"] for model in models}) != len(models):
        raise ValueError("Current host model discovery returned duplicate model IDs; refresh access")
    return {
        model["id"]
        for model in models
        if model.get("provider") == provider and model.get("policyState") in (None, "enabled", "unconfigured")
    }


def suggestions(discover: Discover) -> dict[str, str]:
    available = discover()
    if not available:
        reason = "Discovery unavailable" if available is None else "No available models"
        raise ValueError(f"{reason}; check signed-in profile access and refresh or verify an exact ID individually")
    result = {}
    for name, (purpose, choices) in PREFERENCES.items():
        match = next((model for model in choices if model in available), None)
        result[name] = (
            f"{match}: available {purpose} preference"
            if match
            else f"No documented {purpose} match; choose an available ID explicitly"
        )
    return result


def shared(config: Settings) -> Settings:
    known = tiers(config.get("executionProfiles"))
    if known is None:
        return {
            name: {"model": None, "budget": {"minimum": low, "maximum": high}}
            for name, (low, high) in DEFAULT_TIERS.items()
        }
    return {
        name: {
            "model": tier.model,
            "budget": {"minimum": tier.budget_range[0], "maximum": tier.budget_range[1]} if tier.budget_range else None,
        }
        for name, tier in known.items()
        if name in DEFAULT_TIERS
    }


def apply_selection(config: Settings, selection: Settings) -> Settings:
    """Patch the original keys, not the normalized dispatch view (which drops effort)."""
    current = shared(config)
    result = deepcopy(config)
    if config.get("executionProfiles") is None:
        if selection.keys() != DEFAULT_TIERS.keys() or not all(
            isinstance(row, dict) and row.keys() == {"model", "budget"} for row in selection.values()
        ):
            raise ValueError("Activation requires explicit models and ranges for all three tiers")
        result["executionProfiles"] = {"tiers": {name: {} for name in DEFAULT_TIERS}}
    entries = {canonical_tier(k): v for k, v in result["executionProfiles"]["tiers"].items()}
    for name, edits in selection.items():
        if name not in current or not isinstance(edits, dict) or not edits or edits.keys() - {"model", "budget"}:
            raise ValueError("Select only a supported tier's model or budget")
        if "model" in edits:
            model = edits["model"]
            if not isinstance(model, str) or not model or model != model.strip():
                raise ValueError(f"{name} needs an exact model ID")
            entries[name]["model"] = model
        if "budget" in edits:
            span = edits["budget"]
            if not isinstance(span, dict) or span.keys() != {"minimum", "maximum"}:
                raise ValueError(f"{name} needs both minimum and maximum")
            entries[name]["budget"] = {**(entries[name].get("budget") or {}), **span}
    tiers(result["executionProfiles"])
    return result


@dataclass(frozen=True)
class Preview:
    pin: tuple[str, str]
    current: Settings
    proposed: Settings
    effective: Settings
    changes: Settings
    destination: str = f"{PATH} executionProfiles (shared); budgets in AI credits"


def preview(
    config: Settings,
    selection: Settings,
    discover: Discover,
    *,
    verify: Callable[[str], bool] | None = None,
    models: dict[str, str] | None = None,
    budgets: Settings | None = None,
) -> Preview:
    current = shared(config)
    proposed = shared(apply_selection(config, selection)) if selection else current
    available = discover()
    changes: Settings = {}
    effective: Settings = {}
    for name, row in proposed.items():
        if "model" in selection.get(name, {}) and row["model"] not in (available or set()):
            if available is not None or verify is None or not verify(row["model"]):
                raise ValueError(f"{name} model not verified; refresh access and choose again")
        effective[name] = {}
        for key, overrides in (("model", models or {}), ("budget", budgets or {})):
            old, new = current[name][key], row[key]
            if old != new or (config.get("executionProfiles") is None and selection):
                changes.setdefault(name, {})[key] = [old, new]
            personal = name in overrides and (key != "model" or new is not None)
            source = "personal" if personal else "shared" if row["model"] else "default"
            effective[name][key] = {"value": overrides[name] if personal else new, "source": source}
    return Preview((config["spliceVersion"], config["spliceCommit"]), current, proposed, effective, changes)


def confirm(shown: Preview, refresh: Callable[[], Preview], *, accepted: bool, role: str) -> str | None:
    if not accepted or not shown.changes:
        return None
    if role != "assistant":
        raise ValueError("Confirm with the SPLICE Factory Assistant")
    if refresh() != shown:
        raise ValueError("Preview changed; compare again and renew confirmation")
    return MARKER + json.dumps({"pin": shown.pin, "changes": shown.changes}, sort_keys=True)


def _unique(pairs: list[tuple[str, Any]]) -> Settings:
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate keys in shared defaults or configuration")
    return values


def install_profiles(spec: str) -> Settings:
    """Activate a complete selection, refusing ambiguous JSON before it can become shared."""
    selection = json.loads(spec, object_pairs_hook=_unique)
    return apply_selection({}, selection)["executionProfiles"]


def proposal(body: str) -> Settings | None:
    lines = [line.removeprefix(MARKER) for line in body.splitlines() if line.startswith(MARKER)]
    if not lines:
        return None
    if len(lines) != 1:
        raise ValueError("Expected one shared defaults proposal")
    data = json.loads(lines[0], object_pairs_hook=_unique)
    if not isinstance(data, dict) or data.keys() != {"pin", "changes"} or not isinstance(data["changes"], dict):
        raise ValueError("Invalid shared defaults proposal")
    return data


def read_config(repo: Repo, sha: str) -> Settings:
    config = json.loads(repo.files(sha, (PATH,)).get(PATH, ""), object_pairs_hook=_unique)
    if not isinstance(config, dict):
        raise ValueError("Expected a repository configuration object")
    return config


def overlap(request: Settings, other: Settings) -> bool:
    for name, fields in request["changes"].items():
        existing = other["changes"].get(name, {})
        if not isinstance(existing, dict):
            raise ValueError("Malformed outstanding tier proposal; review before filing")
        if fields.keys() & existing.keys():
            return True
    return False


def expected(config: Settings, request: Settings) -> Settings:
    if request["pin"] != [config.get("spliceVersion"), config.get("spliceCommit")]:
        raise ValueError("Repository pin changed; renew review")
    current = shared(config)
    selection: Settings = {}
    for name, fields in request["changes"].items():
        if name not in current or not isinstance(fields, dict) or not fields:
            raise ValueError("Invalid tier selection")
        for key, pair in fields.items():
            if key not in current[name] or not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("Expected old and new model or range")
            if json.dumps(pair[0], sort_keys=True) != json.dumps(current[name][key], sort_keys=True):
                raise ValueError(f"{name} {key} changed; renew review")
            if pair[0] == pair[1] and config.get("executionProfiles") is not None:
                raise ValueError("Unchanged selection")
            selection.setdefault(name, {})[key] = pair[1]
    if not selection:
        raise ValueError("No changes selected")
    return apply_selection(config, selection)


def check_delivery(repo: Repo, body: str, base: str, tip: str, main: str) -> None:
    request = proposal(body)
    if request is None:
        return
    if main != base:
        expected(read_config(repo, main), request)
    wanted = expected(read_config(repo, base), request)
    if repo.changed_paths(base, tip) != [PATH] or json.dumps(read_config(repo, tip), sort_keys=True) != json.dumps(
        wanted, sort_keys=True
    ):
        raise ValueError(f"Only the reviewed {PATH} tier edits are allowed")

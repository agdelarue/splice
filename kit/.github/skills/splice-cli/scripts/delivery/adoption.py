"""Project-owned format conversion and live checks at the Exploration release boundary."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from delivery import common, exploration, specs
from delivery.contract import ContractError, declared_kind, is_contract_form, parse_contract, splice_upgrade

if TYPE_CHECKING:
    from delivery.github import GitHub


def supports(pin: str) -> bool:
    return common.version_key(common.release_version(pin)) >= common.version_key("0.40.0")


def require_outgoing_gate(root: Path, config: dict[str, Any], target: str) -> None:
    """Target install is also called by the old upgrader, whose queue owns the final recheck."""
    if not supports(target):
        return
    default, _ = common.default_config(root, config)
    for origin in (default, config):
        if origin and origin.get("project") and not supports(origin.get(common.PIN_KEY, "")):
            raise ValueError(
                "A compatible outgoing queue must recheck unreserved Draft and Approved work through integration. "
                "Upgrade the checking path before adopting Exploration."
            )


def inventory(gh: GitHub, target: bool, own: int | None = None) -> dict[str, Any]:
    """Include unreserved and unboarded contracts. A missing read must never mean an empty inventory."""
    from delivery.lifecycle import observe

    work = {}
    if not target:
        for number in gh.lane_issues("Done"):
            prior = observe(gh, number, [])
            if prior.malformed or any("exploration" in record.data for record in prior.records):
                raise ValueError(f"Target cannot verify earlier delivery records on #{number}")
    for number, body in gh.open_issue_bodies():
        if number == own or not (is_contract_form(body) or re.search(r"(?m)^#{2,3} Outcome$", body)):
            continue
        current = observe(gh, number, [])
        if current.issue.body != body or current.malformed or current.contract is None:
            raise ValueError(f"Cannot verify outstanding contract #{number}")
        if own is None and gh.settings.upgrade_label in current.issue.labels and splice_upgrade(current.contract):
            continue
        kind = declared_kind(current.contract)
        if current.reservation or current.owner or current.issue.lane in {"Working", "Merging", "Input needed"}:
            raise ValueError(f"Wait for active assignment #{number} before cutover")
        if target:
            incompatible = (
                kind == "hitl-decide"
                or (current.contract.form == "legacy" and current.contract.fields.get("outcome") == "evidence")
                or "overview-specs/" in body
                or "Status: proposed" in body
            )
        else:
            incompatible = bool(current.contract.exploration or "design-specs/" in body or "Board source:" in body)
        if incompatible:
            raise ValueError(f"Outstanding #{number} ({current.issue.lane}) needs reconciliation before cutover")
        work[str(number)] = {
            "lane": current.issue.lane,
            "revision": current.revision,
            "dependencies": list(current.issue.blocked_by),
            "records": exploration.digest([record.data for record in current.records]),
        }
    return work


def upgrade_inventory(gh: GitHub, body: str, own: int) -> str | None:
    try:
        upgrade = splice_upgrade(parse_contract(body, research_root=gh.settings.specs.research))
    except ContractError:
        return None
    if not upgrade or supports(upgrade.pinned) == supports(upgrade.target):
        return None
    return exploration.digest(inventory(gh, supports(upgrade.target), own))


def design_actions(root: Path, config: dict[str, Any], domain: str) -> list[dict[str, Any]]:
    """Preview the entire mapping before any write. Never turn a proposed feature into accepted intent."""
    layout = specs.layout_from(config, domain)
    target = replace(layout, page_type=specs.DESIGN)
    old = f"{layout.root}/overview-specs/"
    if not (root / layout.root).exists():
        return []
    if (root / old).is_symlink() or (root / target.overview).is_symlink():
        raise ValueError("A spec tree cannot be converted through a symlink")
    has_old = (root / old).is_dir() and any((root / old).iterdir())
    if has_old and (root / target.overview).exists():
        raise ValueError(f"Competing trees or collision: {old} and {target.overview}")
    before = specs.git_files(root)
    drafts = [
        path
        for path, text in before.items()
        if layout.managed(path, text) and re.search(r"(?m)^Status: proposed$", specs.unfenced(text))
    ]
    if drafts:
        raise ValueError("Resolve drafts separately before conversion: " + ", ".join(drafts))
    if not has_old:
        return []
    files = dict(before)
    actions: list[dict[str, Any]] = []
    for path, text in before.items():
        if common.owned(path):
            continue
        moved = path.startswith(old)
        destination = target.overview + path[len(old) :] if moved else path
        if not moved and "overview-specs/" not in text and "overview alignment" not in text:
            continue
        if layout.research and path.startswith(layout.research + "/"):
            raise ValueError(f"Immutable research reference needs separate reconciliation: {path}")
        original = root / path
        if original.resolve() != original or not original.is_file():
            raise ValueError(f"Non-regular conversion input: {path}")
        if (
            not path.endswith(".md")
            and not text.startswith("\0binary-sha256:")
            and ("overview-specs/" in text or "overview alignment" in text)
        ):
            raise ValueError(f"Review inbound reference or coverage consumer before conversion: {path}")
        if path.endswith(".md"):
            text = text.replace("overview-specs/", "design-specs/").replace("overview alignment", "design alignment")
            if moved:
                text = re.sub(r"(?m)^type: (['\"]?)overview-spec\1$", "type: design-spec", text, count=1)
            data = text.encode("utf-8")
        else:
            data = original.read_bytes()
        if moved:
            del files[path]
        files[destination] = text
        actions.append(
            {
                "path": destination,
                "action": "create" if moved else "update",
                "kind": "design",
                "data": data,
                "mode": original.stat().st_mode & 0o777,
                "from": path,
            }
        )
    actions.extend({"path": path, "kind": "design", "action": "remove"} for path in before if path.startswith(old))
    for selected in [layout, target] if config.get("spliceVersion") else [target]:
        checked = specs.report(files, before, selected)
        if checked["errors"]:
            raise ValueError(f"Incompatible {selected.page_type} checker: " + "; ".join(checked["errors"]))
    prior = specs.catalog(before, replace(layout, page_type=specs.OVERVIEW))
    converted = specs.catalog(files, target)
    covered = {
        key: {page.replace(old, target.overview, 1) for page in pages} for key, pages in prior.coverage().items()
    }
    if prior.requirements.keys() != converted.requirements.keys() or covered != converted.coverage():
        raise ValueError("Conversion changed requirement identity or page coverage")
    return actions

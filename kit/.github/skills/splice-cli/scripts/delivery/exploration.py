"""Exploration topic inventory and Markdown checks, shared by spec and delivery checks."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urlsplit

from delivery import publication

if TYPE_CHECKING:
    from delivery.contract import Gate, WorkContract
    from delivery.github import GitHub, Repo

ROOTS = ("explorations/boards/", "explorations/spikes/")
NAME = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
DESIGN = rf"design-{NAME}\.md"
ARTIFACT = (
    rf"README\.md|mockup(?:-{NAME})?\.(?:html|svg|png)|(?:prototype|benchmark)\.[a-zA-Z0-9]+"
    r"|results\.csv|(?:src|assets|data)/.+"
)
SECTIONS = ("Goal", "Current thinking", "Open questions", "Decisions", "Research and evidence")
LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\n]+)\)")
REFERENCE = re.compile(r"\[([^\]\n]+)\]\[([^\]\n]*)\]")
DEFINITION = re.compile(r"(?m)^ {0,3}\[([^\]\n]+)\]:[ \t]+(\S+)")
ENDINGS = {"publish", "keep-nothing"}


@dataclass(frozen=True)
class Scope:
    topic: str | None
    endings: tuple[str, ...]
    edits: dict[str, dict[str, str]]
    sources: tuple[dict[str, Any], ...]
    correction: str | None

    @property
    def folder(self) -> str:
        return f"explorations/boards/{self.topic}/"

    @property
    def roots(self) -> tuple[str, str]:
        return self.folder, f"explorations/spikes/{self.topic}/"


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated key in Exploration contract")
    return result


def _rows(text: str, label: str) -> list[dict[str, Any]]:
    rows = []
    for line in text.splitlines():
        if line.startswith(label + ":"):
            row = json.loads(line.removeprefix(label + ":").strip(), object_pairs_hook=_object)
            if not isinstance(row, dict):
                raise ValueError(f"{label} needs a JSON object")
            rows.append(row)
    return rows


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _names(value: object) -> bool:
    return isinstance(value, list) and all(_text(v) for v in value) and len(set(value)) == len(value)


def scope(fields: Mapping[str, str], gates: Sequence[Gate]) -> Scope | None:
    """Typed lines inside the six sections; the edit exception is never inferred from prose."""
    kind = fields["kind"]
    limits, refs = fields["boundaries"], fields["references"]
    topics = _rows(limits, "Exploration")
    edits = _rows(limits, "Exploration edit")
    sources = _rows(refs, "Board source")
    checks = {gate.evaluator for gate in gates}
    if kind != "hitl-explore" and not (topics or edits or sources or "hard: exploration-edit" in checks):
        if kind == "afk-spec" and "explorations/boards/" in refs:
            raise ValueError("Board-based specification needs fixed Board source entries")
        return None
    topic = None
    endings: list[str] = []
    changes: dict[str, dict[str, str]] = {}
    if kind == "hitl-explore" and len(topics) == 1 and not edits:
        row = topics[0]
        topic, endings = row.get("topic"), row.get("endings")
        if (
            set(row) != {"topic", "limits", "endings"}
            or not _text(row["limits"])
            or not _names(endings)
            or not endings
            or not set(endings) <= ENDINGS
            or "hard: disposition" not in checks
        ):
            raise ValueError("Exploration needs limits, permitted endings and a hard: disposition criterion")
    elif kind == "afk-fix" and len(edits) == 1 and not topics:
        row = edits[0]
        topic, changes = row.get("topic"), row.get("files")
        if (
            set(row) != {"topic", "authority", "files"}
            or not _text(row["authority"])
            or "hard: exploration-edit" not in checks
            or not isinstance(changes, dict)
            or not changes
            or len(sources) != 1
        ):
            raise ValueError("Exploration edit needs authority, fixed source, agreed files and hard: exploration-edit")
        for name, change in changes.items():
            if (
                not re.fullmatch(rf"thinking\.md|{DESIGN}", name)
                or not isinstance(change, dict)
                or set(change) != {"before", "after"}
                or not _text(change["before"])
                or not isinstance(change["after"], str)
                or change["before"] == change["after"]
            ):
                raise ValueError(f"{name}: agree one exact before/after text replacement in an existing topic file")
    elif kind != "afk-spec" or topics or edits or not sources:
        raise ValueError("Expected one Exploration for hitl-explore, one Exploration edit for afk-fix or spec sources")
    if kind != "afk-spec" and (not isinstance(topic, str) or not re.fullmatch(NAME, topic)):
        raise ValueError("Exploration needs one stable lowercase topic")
    seen = set()
    for source in sources:
        if (
            set(source) - {"independent"}
            != {"issue", "pr", "commit", "board", "designs", "state", "changes", "authority", "decisions"}
            or not all(type(source[key]) is int and source[key] > 0 for key in ("issue", "pr"))
            or not all(_text(source[key]) for key in ("commit", "board", "state", "changes", "authority"))
            or not re.fullmatch(r"[0-9a-f]{40}", source["commit"])
            or source["state"] not in {"merged", "open", "closed"}
            or not _names(source["designs"])
            or not _names(source["decisions"])
            or not isinstance(source.get("independent", {}), dict)
            or not all(_text(reason) for reason in source.get("independent", {}).values())
            or not re.fullmatch(rf"explorations/boards/{NAME}/thinking\.md", source["board"])
            or source["board"] in seen
            or (topic and source["board"] != f"explorations/boards/{topic}/thinking.md")
        ):
            raise ValueError("Expected one fixed Board source per topic with issue, PR, commit, state and authority")
        seen.add(source["board"])
    correction = re.findall(r"(?m)^Retest: (.+)$", refs)
    if len(correction) > 1 or (correction and (kind != "afk-spec" or not correction[0].strip())):
        raise ValueError("Retest names the original failing case for one corrected specification")
    return Scope(topic, tuple(endings), changes, tuple(sources), correction[0] if correction else None)


def edit_errors(scope: Scope, files: Mapping[str, str], before: Mapping[str, str], paths: list[str]) -> list[str]:
    expected = {scope.folder + name: change for name, change in scope.edits.items()}
    if set(expected) != set(paths):
        return ["Exploration edit differs from agreed files: " + ", ".join(sorted(set(expected) ^ set(paths)))]
    errors = []
    for path, change in expected.items():
        text = before.get(path, "")
        if text.count(change["before"]) != 1 or files.get(path) != text.replace(change["before"], change["after"]):
            errors.append(f"{path}: not the exact agreed edit")
    return errors


def digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_paths(
    scope: Scope | None, files: Mapping[str, str], before: Mapping[str, str], paths: list[str]
) -> list[str]:
    if not scope or not scope.topic:
        return [f"{p}: outside authorized exploration" for p in paths if p.startswith(ROOTS)]
    if not paths and "keep-nothing" in scope.endings:
        return []
    if not scope.edits and "publish" not in scope.endings:
        return ["Keep nothing permits no repository changes"]
    errors = topic_errors(scope.topic, files, before, paths)
    if scope.edits:
        errors.extend(edit_errors(scope, files, before, paths))
    if scope.folder + "thinking.md" in before and not scope.sources:
        errors.append("An existing topic needs its reviewed Board source")
    return errors


def decision_ids(board: str) -> list[str]:
    return re.findall(r"(?m)^(?:### |- )?(D[1-9]\d*)\b", sections(board).get("Decisions", ""))


def decision_blocks(board: str) -> dict[str, str]:
    entries = re.split(r"(?m)^(?:### |- )?(D[1-9]\d*)\b", sections(board).get("Decisions", ""))
    return {ref: text.strip() for ref, text in zip(entries[1::2], entries[2::2], strict=True)}


def supersessions(board: str) -> dict[str, set[str]]:
    return {
        ref: set(re.findall(r"\bsupersedes\s+(D[1-9]\d*)\b", block, re.I))
        for ref, block in decision_blocks(board).items()
    }


def decision_preserved(original: str, current: str, topic: str) -> bool:
    """The live README shortcut may disappear. Neither the choice nor its fixed part citation may disappear."""
    shortcut = re.compile(rf"\.\./\.\./spikes/{re.escape(topic)}/{NAME}/README\.md(?:#[^\s]+)?")

    def without_shortcuts(block: str) -> str:
        kept = LINK.sub(lambda match: "" if shortcut.fullmatch(match[2]) else match[0], block)
        return " ".join(kept.split())

    prior = without_shortcuts(original)
    return bool(prior) and without_shortcuts(current).startswith(prior)


def historical_parts(gh: GitHub, repo: Repo, topic: str, board: str) -> None:
    """A selected fragment is a durable citation, not a link to the current version of a trial."""
    from delivery.specs import heading_anchors

    prefix = f"https://github.com/{gh.settings.repository}/blob/"
    for ref, block in decision_blocks(board).items():
        for _, href in LINK.findall(block):
            if "spikes/" not in href or href.split("#")[0].endswith("/README.md"):
                continue
            sha, _, part = href.removeprefix(prefix).partition("/")
            path, _, fragment = part.partition("#")
            if not (
                href.startswith(prefix)
                and re.fullmatch(r"[0-9a-f]{40}", sha)
                and canonical(path)
                and path.startswith(f"explorations/spikes/{topic}/")
                and fragment
            ):
                raise ValueError(f"{ref}: cite the exact selected part at a fixed, accessible revision")
            gh.commit_tree(sha)
            repo.fetch(sha)
            text = repo.files(sha, (path,)).get(path)
            if not text:
                raise ValueError(f"{ref}: missing historical artifact")
            line = re.fullmatch(r"L([1-9]\d*)(?:-L([1-9]\d*))?", fragment)
            if line and int(line[1]) <= int(line[2] or line[1]) <= len(text.splitlines()):
                continue
            if path.endswith(".md") and fragment in heading_anchors(text):
                continue
            if not re.search(rf"""\bid=["']{re.escape(fragment)}["']""", text):
                raise ValueError(f"{ref}: missing historical part {fragment}")


def current_states(gh: GitHub, repo: Repo, main: str, board: str) -> dict[str, str]:
    """Read the last integrated board's reviewed state, never infer a choice from the wording of a question."""
    from delivery.lifecycle import read_records

    sha = repo.last_change(main, board)
    pull = gh.integrated_pull(sha) if sha else None
    if (
        not pull
        or pull.merge_commit != sha
        or pull.state != "merged"
        or pull.base_ref != gh.settings.default_branch
        or len(pull.closing_issues) != 1
    ):
        raise ValueError(f"{board}: cannot verify later decision state; reconcile the source")
    issue = pull.closing_issues[0]
    records, malformed = read_records(gh.comments(issue), issue, gh.settings.trusted_authors)
    for record in reversed(records):
        if record.kind != "acceptance" or record.data.get("pr") != pull.number:
            continue
        review = record.data.get("exploration")
        if (
            not malformed
            and isinstance(review, dict)
            and record.data.get("integration") == f"https://github.com/{gh.settings.repository}/commit/{sha}"
            and review.get("head") == pull.head_sha
            and review.get("topic") == board.split("/")[2]
            and review.get("contract") == record.contract
            and isinstance(review.get("decision_states"), dict)
        ):
            return review["decision_states"]
    raise ValueError(f"{board}: missing verified decision state at the later revision")


def check_sources(gh: GitHub, repo: Repo, scope: Scope, main: str) -> None:
    from delivery.lifecycle import read_records

    for source in scope.sources:
        board, sha = source["board"], source["commit"]
        topic = board.split("/")[2]
        folder = posixpath.dirname(board) + "/"
        pull = gh.pull(source["pr"])
        number = source["issue"]
        if (
            number not in pull.closing_issues
            or pull.base_ref != gh.settings.default_branch
            or pull.state != source["state"]
            or pull.url != f"https://github.com/{gh.settings.repository}/pull/{pull.number}"
            or sha not in gh.pull_commits(pull.number)
        ):
            raise ValueError(f"{board}: verify repository, issue, PR membership, merge state and exact head history")
        records, malformed = read_records(gh.comments(number), number, gh.settings.trusted_authors)
        proof = next((record for record in records if record.url == source["authority"]), None)
        if malformed or not proof or proof.kind != "proof":
            raise ValueError(f"{board}: missing recorded review authority")
        reviewed = proof.data.get("exploration", {})
        if (
            reviewed.get("topic") != topic
            or reviewed.get("ending") not in {"publish", "edit"}
            or reviewed.get("head") != sha
            or reviewed.get("contract") != proof.contract
            or not any(
                r.kind == "queue"
                and r.data["proof"] == proof.url
                and r.data["pr"] == pull.number
                and r.contract == proof.contract
                and r.data.get("review") == digest(proof.data)
                and r.data["subject"]["head"] == sha
                for r in records
            )
        ):
            raise ValueError(f"{board}: not the reviewed topic revision of this PR")
        repo.fetch(f"refs/pull/{pull.number}/head")
        if repo.rev_parse("FETCH_HEAD") != pull.head_sha or not repo.is_ancestor(sha, pull.head_sha):
            raise ValueError(f"{board}: inaccessible reviewed revision")
        paths = (folder, f"explorations/spikes/{topic}/")
        files = repo.files(sha, paths)
        problems = topic_errors(topic, files, {}, list(files))
        designs = sorted(path for path in files if path.startswith(folder) and path != board)
        if problems or sorted(source["designs"]) != designs or designs != reviewed.get("designs"):
            raise ValueError(f"{board}: incomplete reviewed designs: " + "; ".join(problems))
        if not sections(files[board])["Current thinking"].strip():
            raise ValueError(f"{board}: missing Current thinking")
        historical_parts(gh, repo, topic, files[board])
        current = repo.files(main, paths)
        if scope.edits and files != current:
            raise ValueError(f"{board}: agreed edit is stale; reconcile with the person")
        required = set(source["decisions"])
        independent = set(source.get("independent", {}))
        if required & independent or required | independent != set(decision_ids(files[board])):
            raise ValueError(f"{board}: account for every decision relied on or explain its independence")
        if not required:
            continue
        recorded = reviewed.get("decision_states", {})
        if not isinstance(recorded, dict) or any(recorded.get(ref) != "settled" for ref in required):
            raise ValueError(f"{board}: unavailable or reopened decision")
        if pull.head_sha != sha and repo.files(pull.head_sha, (board,)).get(board) != files[board]:
            raise ValueError(f"{board}: changed PR board needs a verified current review")
        if current.get(board) == files[board] or (board not in current and pull.state != "merged"):
            continue
        latest = current_states(gh, repo, main, board)
        later = decision_blocks(current.get(board, ""))
        earlier = decision_blocks(files[board])
        for ref in required:
            if latest.get(ref) != "settled" or not decision_preserved(earlier[ref], later.get(ref, ""), topic):
                raise ValueError(f"{board}: {ref} needs reconciliation")


def subject(contract: WorkContract, base: str, head: str, paths: list[str]) -> dict[str, Any]:
    scope = contract.exploration
    assert scope
    return {
        "topic": scope.topic,
        "contract": contract.revision,
        "base": base,
        "head": head,
        "retained": sorted(paths),
        "ending": "edit" if scope.edits else "specify" if not scope.topic else "publish" if paths else "keep-nothing",
    }


def review_template(contract: WorkContract, base: str, head: str, paths: list[str], repo: Repo) -> dict[str, Any]:
    scope = contract.exploration
    assert scope
    review = subject(contract, base, head, paths)
    if scope.topic:
        review["commits"] = repo.publication_commits(base, head)
    review["excluded"] = []
    if scope.endings:
        review["confirmation"] = {**review, "authority": "", "summary": ""}
    if scope.topic:
        review.update(designs=[], reopened=[], relied_on=[], affected=[], walkthrough="")
        if paths:
            review["consistency"] = {"verdict": "", "assessments": {}}
            board = scope.folder + "thinking.md"
            review["decision_states"] = dict.fromkeys(decision_ids(repo.files(head, (board,)).get(board, "")), "")
    if scope.sources:
        review["sources"] = list(scope.sources)
    if scope.correction:
        review.update(case=scope.correction, retest="")
    return review


def verify_review(
    contract: WorkContract,
    report: Any,
    base: str,
    head: str,
    paths: list[str],
    files: Mapping[str, str],
    commits: list[str],
) -> None:
    scope = contract.exploration
    assert scope
    expected = subject(contract, base, head, paths)
    if scope.topic:
        expected["commits"] = commits
    if not isinstance(report, dict) or any(report.get(k) != v for k, v in expected.items()):
        raise ValueError("Review must bind the exact contract, ending, base, head and retained paths")
    if not _names(report.get("excluded")) or set(paths).intersection(report["excluded"]):
        raise ValueError("Review the actual exclusions separately from the retained changes")
    if scope.endings:
        confirmation = report.get("confirmation")
        if (
            expected["ending"] not in scope.endings
            or not isinstance(confirmation, dict)
            or not _text(confirmation.get("summary"))
            or confirmation
            != {**expected, "excluded": report["excluded"], "authority": "human", "summary": confirmation["summary"]}
        ):
            raise ValueError("Fresh human confirmation of the exact disposition and exclusions is required")
    if scope.topic:
        designs = sorted(p for p in files if p.startswith(scope.folder) and p != scope.folder + "thinking.md")
        if (
            report.get("designs") != designs
            or not _text(report.get("walkthrough"))
            or not all(_names(report.get(k)) for k in ("reopened", "relied_on", "affected"))
            or set(report["reopened"]).intersection(report["relied_on"])
            or not set(report["affected"]).issubset(paths)
        ):
            raise ValueError("Check every affected design together; never rely on a reopened decision")
        if expected["ending"] != "keep-nothing":
            check = report.get("consistency")
            if not isinstance(check, dict) or check.get("verdict") != "pass":
                raise ValueError("Resolve or reopen conflicts and repeat the whole-design consistency check")
            assessed = check.get("assessments")
            if not isinstance(assessed, dict) or set(assessed) != set(designs):
                raise ValueError("Assess every design, including indirect effects and unaffected designs")
            for path, assessment in assessed.items():
                if (
                    not isinstance(assessment, dict)
                    or not _text(assessment.get("evidence"))
                    or assessment.get("impact") not in {"affected", "unaffected"}
                ):
                    raise ValueError(f"{path}: missing assessment or unresolved conflict")
                affected = assessment["impact"] == "affected"
                if affected != (path in report["affected"]) or affected != (path in paths):
                    raise ValueError(f"{path}: required update missing or outside agreement; amend before applying")
            board = files[scope.folder + "thinking.md"]
            ids = set(decision_ids(board))
            replaced = set().union(*supersessions(board).values())
            states = report.get("decision_states")
            if (
                not isinstance(states, dict)
                or set(states) != ids
                or not all(value in ("settled", "reopened", "superseded") for value in states.values())
                or {ref for ref in ids if states[ref] == "reopened"} != set(report["reopened"])
                or {ref for ref in ids if states[ref] == "superseded"} != replaced
                or any(states.get(ref) != "settled" for ref in report["relied_on"])
            ):
                raise ValueError("Review every decision state; rely only on settled decisions")
    if scope.sources and report.get("sources") != list(scope.sources):
        raise ValueError("Review the complete fixed source set")
    if scope.correction and (report.get("case") != scope.correction or not _text(report.get("retest"))):
        raise ValueError("Retest the original failing case against the amended source")


def _png_text(kind: bytes, payload: bytes) -> list[str]:
    key, separator, text = payload.partition(b"\0")
    if not key or not separator:
        raise ValueError("Malformed PNG text keyword")
    fields = [key.decode("latin-1")]
    compressed = kind == b"zTXt"
    if kind == b"iTXt":
        if text[:2] not in {b"\0\0", b"\1\0"}:
            raise ValueError("Invalid PNG international text compression")
        compressed = text[0] == 1
        language, translated, text = text[2:].split(b"\0", 2)
        fields.extend((language.decode("ascii"), translated.decode()))
    elif compressed:
        if not text.startswith(b"\0"):
            raise ValueError("Invalid PNG text compression")
        text = text[1:]
    if compressed:
        # Match Pillow's documented PNG text limits without adding a dependency to the installed CLI.
        stream = zlib.decompressobj()
        try:
            text = stream.decompress(text, 1024 * 1024 + 1)
        except zlib.error as error:
            raise ValueError("Unreadable PNG text") from error
        if not stream.eof or stream.unused_data or len(text) > 1024 * 1024:
            raise ValueError("Incomplete or oversized PNG text")
    fields.append(text.decode("utf-8" if kind == b"iTXt" else "latin-1"))
    return fields


def png_metadata(raw: bytes) -> list[str]:
    """Screen text chunks, not arbitrary byte sequences in compressed pixels."""
    offset = len(b"\x89PNG\r\n\x1a\n")
    fields: list[str] = []
    size = 0
    pixels = False
    while offset + 12 <= len(raw):
        length = int.from_bytes(raw[offset : offset + 4], "big")
        kind = raw[offset + 4 : offset + 8]
        end = offset + 8 + length
        if end + 4 > len(raw) or zlib.crc32(raw[offset + 4 : end]) != int.from_bytes(raw[end : end + 4], "big"):
            raise ValueError("Invalid PNG chunk")
        if offset == 8 and (kind != b"IHDR" or length != 13):
            raise ValueError("Missing PNG header")
        if kind in {b"tEXt", b"zTXt", b"iTXt"}:
            values = _png_text(kind, raw[offset + 8 : end])
            size += sum(map(len, values))
            if size > 64 * 1024 * 1024:
                raise ValueError("Oversized PNG metadata")
            fields.extend(values)
        if kind == b"IDAT":
            pixels = True
        if kind == b"IEND":
            if length or not pixels or end + 4 != len(raw):
                raise ValueError("Invalid PNG ending")
            return fields
        offset = end + 4
    raise ValueError("Truncated PNG")


def check_history(repo: Repo, base: str, commits: list[str], paths: list[str], scope: Scope) -> None:
    """A push exposes intermediate snapshots and commit messages, even when the PR will be squashed."""
    facts = publication.local_facts(repo.toplevel())
    for sha in commits:
        changes = repo.changed_paths(base, sha)
        if set(changes) - set(paths):
            raise ValueError(f"{sha}: intermediate changes outside the reviewed publication")
        contents = repo.files(sha, tuple(changes)) if changes else {}
        text = []
        for path, value in contents.items():
            if value.startswith("\0binary-sha256:"):
                raw = repo.blob(sha, path)
                if not path.lower().endswith(".png") or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError(f"{sha}: unreadable text in publication history; UTF-8 required")
                text.extend(png_metadata(raw))
            else:
                text.append(value)
        findings = publication.findings([repo.commit_message(sha), *changes, *text], facts)
        if findings:
            raise ValueError(f"{sha}: unsafe-content ({findings[0]['category']}) in publication history")
        if scope.edits and edit_errors(scope, contents, repo.files(base, scope.roots), changes):
            raise ValueError(f"{sha}: intermediate content outside the exact agreed edit")


def verify(
    gh: GitHub, repo: Repo, contract: WorkContract, result: Mapping[str, Any], base: str, head: str, main: str
) -> None:
    scope = contract.exploration
    paths = repo.changed_paths(base, head)
    if scope is None:
        if "exploration" in result:
            raise ValueError("Exploration evidence cannot replace ordinary proof")
        problems = check_paths(None, {}, {}, paths)
        if problems:
            raise ValueError("; ".join(problems))
        return
    check_sources(gh, repo, scope, main)
    files = repo.files(head, scope.roots) if scope.topic else {}
    before = repo.files(base, scope.roots) if scope.topic else {}
    problems = check_paths(scope, files, before, paths)
    if problems:
        raise ValueError("; ".join(problems))
    if scope.topic and not paths and base != head:
        raise ValueError("Keep nothing requires no assignment commits")
    if scope.topic and paths:
        board = scope.folder + "thinking.md"
        earlier = before.get(board, "")
        if set(decision_ids(files[board])) - set(decision_ids(earlier)) and (
            sections(files[board])["Current thinking"].strip() == sections(earlier).get("Current thinking", "").strip()
        ):
            raise ValueError("A new decision must also update Current thinking")
        historical_parts(gh, repo, scope.topic, files[board])
    if any(not isinstance(row, dict) or row.get("failed") != 0 for row in result.get("commands", [])):
        raise ValueError("Resolve failed required checks before confirming this ending")
    commits = repo.publication_commits(base, head) if scope.topic else []
    if scope.topic:
        check_history(repo, base, commits, paths, scope)
    verify_review(contract, result.get("exploration"), base, head, paths, files, commits)


def markdown(text: str) -> str:
    from delivery.specs import unfenced

    visible = unfenced(text)
    definitions = {key.casefold(): value.strip("<>") for key, value in DEFINITION.findall(visible)}

    def expand(match: re.Match[str]) -> str:
        target = definitions.get((match[2] or match[1]).casefold())
        if not target:
            raise ValueError("Missing Markdown reference definition")
        return f"[{match[1]}]({target})"

    return REFERENCE.sub(expand, visible)


def sections(text: str) -> dict[str, str]:
    # Proof templates, retained decisions and downstream source checks also read raw Git blobs.
    parts = re.split(r"(?m)^## ([^\n]+)$", markdown(text))
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def topic_errors(topic: str, files: Mapping[str, str], before: Mapping[str, str], changed: list[str]) -> list[str]:
    if not re.fullmatch(NAME, topic):
        return [f"Invalid exploration topic: {topic}"]
    folder = f"explorations/boards/{topic}/"
    spikes = f"explorations/spikes/{topic}/"
    board = folder + "thinking.md"
    errors = []
    facts = publication.local_facts()
    for path in changed:
        if not path.startswith((folder, spikes)) or not canonical(path):
            errors.append(f"{path}: outside authorized topic {topic}")
        elif path in files and not files[path].startswith("\0binary-sha256:"):
            for finding in publication.findings(files[path], facts):
                errors.append(f"{path}: unsafe-content ({finding['category']})")
    if errors:
        return errors
    if board not in files:
        return [*errors, f"{board}: missing board"]
    try:
        documents = {
            path: markdown(content)
            for path, content in files.items()
            if path.startswith((folder, spikes)) and path.endswith(".md")
        }
        prior = markdown(before.get(board, ""))
    except ValueError as error:
        return [f"{board}: {error}"]
    text = documents[board]
    titles = re.findall(r"(?m)^# (.*)$", text)
    if len(titles) != 1 or not re.fullmatch(r"\S.*: product thinking", titles[0]):
        errors.append(f"{board}: expected one title ending in ': product thinking'")
    parts = sections(text)
    if len(parts) != len(re.findall(r"(?m)^## ", text)):
        errors.append(f"{board}: repeated section")
    for section in SECTIONS:
        if section not in parts or (section in {"Goal", "Current thinking"} and not parts[section].strip()):
            errors.append(f"{board}: missing {section}")
    decisions = decision_ids(text)
    if len(decisions) != len(set(decisions)):
        errors.append(f"{board}: duplicate decision reference")
    current = decision_blocks(text)
    for ref, original in decision_blocks(prior).items():
        if ref not in decisions or not decision_preserved(original, current[ref], topic):
            errors.append(f"{board}: preserve earlier decision {ref}")
    for ref, replacements in supersessions(text).items():
        for replaced in replacements:
            if replaced not in current or ref == replaced:
                errors.append(f"{board}: {ref} cannot supersede {replaced}")

    trials = set()
    for path in files:
        if path.startswith(folder) and path != board:
            name = path.removeprefix(folder)
            if not re.fullmatch(DESIGN, name):
                errors.append(f"{path}: invalid design filename")
                continue
            if len(re.findall(r"(?m)^# \S.*$", documents[path])) != 1:
                errors.append(f"{path}: expected one design title")
            if not re.search(r"\]\((?:\./)?thinking\.md(?:#[^)]+)?\)", documents[path]):
                errors.append(f"{path}: missing link to thinking.md")
            entries = [
                line
                for line in parts.get("Designs", "").splitlines()
                if any(target.partition("#")[0] in (name, "./" + name) for _, target in LINK.findall(line))
            ]
            if not any(re.search(r"\w", LINK.sub("", line)) for line in entries):
                errors.append(f"{path}: Designs needs a relative link and scope description")
        elif path.startswith(spikes):
            experiment, _, artifact = path.removeprefix(spikes).partition("/")
            if not canonical(path) or not re.fullmatch(NAME, experiment) or not re.fullmatch(ARTIFACT, artifact):
                errors.append(f"{path}: invalid experiment or artifact name")
                continue
            trials.add(spikes + experiment + "/")
        if path.startswith((folder, spikes)) and path.endswith(".md"):
            errors.extend(link_errors(path, documents[path], files, folder, spikes))

    questions = parts.get("Open questions", "") + "\n" + parts.get("Decisions", "")
    for trial in sorted(trials):
        readme = trial + "README.md"
        relative = posixpath.relpath(readme, folder)
        if not any(target.split("#")[0] == relative for _, target in LINK.findall(questions)):
            errors.append(f"{readme}: link from a question or decision required")
        if readme not in files:
            errors.append(f"{readme}: missing trial instructions")
            continue
        backlink = posixpath.relpath(board, trial) + "#"
        if not any(target.startswith(backlink) for _, target in LINK.findall(documents[readme])):
            errors.append(f"{readme}: link back to the question or decision required")
        required = ["Conditions", "Result", "Limitations"]
        if any(path.startswith(trial + "benchmark.") for path in files):
            required.append("Workload")
        fields = sections(files[readme])
        if not any(fields.get(key, "").strip() for key in ("Open", "Run")):
            errors.append(f"{readme}: missing Open or Run instructions")
        errors.extend(f"{readme}: missing {key}" for key in required if not fields.get(key, "").strip())
    return errors


def canonical(path: str) -> bool:
    return "\\" not in path and ".." not in PurePosixPath(path).parts and str(PurePosixPath(path)) == path


def link_errors(path: str, text: str, files: Mapping[str, str], folder: str, spikes: str) -> list[str]:
    from delivery.specs import heading_anchors

    errors = []
    for _, href in LINK.findall(text):
        try:
            url = urlsplit(href)
        except ValueError:
            errors.append(f"{path}: invalid link")
            continue
        if url.scheme == "https" and url.hostname:
            continue
        name = unquote(url.path)
        target = posixpath.normpath(posixpath.join(posixpath.dirname(path), name)) if name else path
        if url.scheme or url.netloc or not target.startswith((folder, spikes)) or target not in files:
            errors.append(f"{path}: missing or out-of-topic link {href}")
        elif url.fragment and target.endswith(".md") and unquote(url.fragment) not in heading_anchors(files[target]):
            errors.append(f"{path}: missing Markdown anchor {href}")
    return errors

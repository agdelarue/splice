"""Run from repo root. Emit only operational columns, never text or session IDs."""

import csv
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent
CUT = "2026-12-31T19:21:26"


def table(name, header):
    writer = csv.writer((OUT / (name + ".csv")).open("w"), lineterminator="\n")
    writer.writerow(header.split())
    return writer.writerow


def pages(path, key=None):
    for page in range(1, 41):
        raw = subprocess.check_output(["gh", "api", "repos/agdelarue/splice/" + path + f"per_page=100&page={page}"])
        data = json.loads(raw)
        rows = data[key] if key else data
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError("page limit")


def public():
    ticket = table("tickets", "issue kind created closed merged")
    for i in pages("issues?state=all&direction=asc&sort=created&"):
        if i["created_at"] >= CUT:
            continue
        m = re.search(r"\b(?:hitl|afk)-(?:research|decide|spec|deliver|fix)\b", i["body"] or "")
        pr = i.get("pull_request")
        ticket(
            [
                i["number"],
                "PR" if pr else m[0] if m else "-",
                i["created_at"],
                i["closed_at"],
                (pr or {}).get("merged_at"),
            ]
        )
    records()
    workflows()


def records():
    record = table("records", "issue utc comment event revision case response")
    for i in pages("issues/comments?"):
        if i["created_at"] >= CUT:
            continue
        m = re.search(r"```json\s*(\{.*?\})\s*```", i["body"], re.S)
        r = {}
        if m and "delivery:" in i["body"][:80]:
            try:
                r = json.loads(m[1])
            except ValueError:
                r = {"kind": "unparsed"}
        kind = r.get("kind", "-")
        pause = r.get("intervention") or {}
        case = pause.get("case", "") if isinstance(pause, dict) else ""
        if not re.fullmatch("[a-z_-]+", kind + case):
            raise ValueError(i["id"])
        rev = re.match(r"sha256:([0-9a-f]{10})", str(r.get("contract")))
        record(
            [
                i["issue_url"].split("/")[-1],
                i["created_at"],
                i["id"],
                kind,
                rev[1] if rev else "",
                case,
                "resume" if (r.get("answer") or {}).get("response") else "",
            ]
        )


def workflows():
    run = table("actions", "run path issue created started updated attempt result")
    for i in pages("actions/runs?", "workflow_runs"):
        if i["created_at"] >= CUT:
            continue
        m = re.match(r"#(\d+) ", i["display_title"])
        run(
            [
                i["id"],
                i["path"].split("/")[-1],
                m[1] if m else "",
                i["created_at"],
                i["run_started_at"],
                i["updated_at"],
                i["run_attempt"],
                i["conclusion"] or i["status"],
            ]
        )


def epoch(t):
    return round(datetime.fromisoformat(t).timestamp() * 1000)


WORDS = set(
    """assistant lead ci start status validate approve authorize dispatch amend shelve ack
complete-upgrade close-parent learning-outcome learnings-review queue watch proof close pause report answer
resume complete intake file card preferences models budgets setup github-setup install upgrade clean plan
specs doctor dependencies usage learnings repair scope aggregate full-candidate preview-tag promote
promote-candidate release-ready full-failure failure-ready kit-check labels project ruleset alerts
gh git issue pr api graphql view list checkout branch push add commit log diff fetch rebase clone worktree
merge pull remote tag show run workflow repo auth search release rev-parse ls-remote create edit config
python python3 pytest uv make check test rg grep cat ls sed jq curl find head tail wc awk cd mkdir
chmod rm cp mv echo printf bash node npm which sort date pwd sleep for if env export xargs tar
splice-cli splice-config splice-delivery-lead splice-delivery-workflow splice-factory-assistant
splice-github-issues splice-preferences splice-setup splice-spec-authoring splice-upgrade splice-init
""".split()
)


def operation(cmd):
    m = re.search(r"(?:^|\s)\S*splice\.py\s+([\w-]+)(?:\s+--issue[= ]\d+)?(?:\s+([\w-]+))?", cmd)
    if m and m[1] in WORDS:
        return "splice." + m[1] + ("." + m[2] if m[2] in WORDS else "")
    words = re.sub(r"^git (?:--no-pager |-[C] \S+ )+", "git ", cmd.strip()).split()
    if not words:
        return "-"
    n = 3 if words[0] == "gh" else 2 if words[0] == "git" else 1
    return ".".join(w if w in WORDS else "?" for w in words[:n])


def sessions():
    emit = table("calls", "stream issue start_ms ms prep_ms op outcome signals repeat gap_ms components")
    prompts = table("candidates", "stream issue utc route")
    root = Path.home() / ".copilot/session-state"
    files = sorted(
        p for p in root.glob("*/workspace.yaml") if "repository: agdelarue/splice" in p.read_text().splitlines()
    )
    for index, path in enumerate(files):
        events = path.with_name("events.jsonl")
        if not events.exists():
            continue
        calls, shells, last, commands = {}, {}, {}, {}
        prev = turn = None
        subject = re.search(r"issues/(\d+)", path.read_text()[:1000])
        issue = subject[1] if subject and "Deliver https" in path.read_text()[:1000] else ""
        for line in events.open():
            e = json.loads(line)
            if e["timestamp"] >= CUT:
                continue
            t, d, kind = epoch(e["timestamp"]), e["data"], e["type"]
            if kind == "assistant.turn_start":
                turn = t
            if issue and kind == "assistant.message" and not d.get("toolRequests"):
                body = d.get("content", "")
                if re.search(r"\?|please (?:approve|confirm|choose)|need your|waiting for you", body, re.I):
                    prompts([index, issue, e["timestamp"], "chat"])
            if kind == "tool.execution_start":
                tool = d["toolName"]
                a = d.get("arguments") or {}
                if not isinstance(a, dict):
                    a = {}
                cmd = a.get("command", "") if tool == "bash" else ""
                m = re.search(r"--issue[= ](\d+)", cmd)
                number = m[1] if m else issue
                op = operation(cmd) if cmd else tool
                if issue and tool in ("ask_user", "send_message"):
                    if tool == "ask_user" or "?" in a.get("message", ""):
                        prompts([index, issue, e["timestamp"], tool])
                commands[d["toolCallId"]] = cmd
                if tool == "skill" and a.get("skill") in WORDS:
                    op += "." + a["skill"]
                key = cmd or (tool, str(a))
                prior = last.get(key) if cmd or a else None
                if cmd or a:
                    last[key] = t
                parts = [operation(s) for s in re.split(r"[;\n]|&&|\|\|? ", cmd) if s.strip()]
                calls[d["toolCallId"]] = (
                    number,
                    t,
                    t - turn if turn else "",
                    op,
                    prior,
                    t - prev if prev else "",
                    "+".join(parts) if len(parts) > 1 else "",
                )
            if kind != "tool.execution_complete":
                continue
            prev = t
            if d["toolCallId"] not in calls:
                emit([index, "", t, "", "", "unknown", "orphan"])
                continue
            number, start, prep, op, prior, gap, parts = calls.pop(d["toolCallId"])
            result = d.get("result") or {}
            text = str(result.get("content", ""))
            state = "ok" if d.get("success") else "failed"
            flags = []
            cmd = commands.pop(d["toolCallId"])
            if op == "read_bash" or cmd:
                sid = str((result.get("structuredContent") or {}).get("shellId", ""))
                match = re.findall(r"(?:exit code |exited with code )(-?\d+)", text)
                if op == "read_bash" and sid in shells:
                    number, start, prep, op, prior, gap, parts, cmd = shells[sid]
                    flags.append("joined")
                if "gh pr view" in cmd:
                    selector = re.search(r"gh pr view\s+(?:--repo \S+ )?(\d+)\b", cmd)
                    flags.append(
                        "issue-selector"
                        if selector and selector[1] == number
                        else "numeric"
                        if selector
                        else "implicit-or-ref"
                    )
                    if "GraphQL" in text:
                        flags.append("graphql")
                    if re.search(r"could not resolve to a pullrequest", text, re.I):
                        flags.append("unresolved")
                    if "2>/dev/null" in cmd:
                        flags.append("suppressed")
                if re.search(r"gh pr (?:view|list)", cmd):
                    flags.extend(
                        name
                        for name in (
                            "--head",
                            "headRefOid",
                            "headRefName",
                            "baseRefName",
                            "closingIssuesReferences",
                            "--state",
                        )
                        if name in cmd
                    )
                for topic in ("dependabot/alerts", "learnings-digest", "ci-runner-failure", "milestone", "--paginate"):
                    if "gh " in cmd and topic in cmd:
                        flags.append(topic)
                if op.startswith("gh.") and "--json" in cmd:
                    flags.append("fields")
                if op.startswith("splice.") and "--help" in cmd:
                    flags.append("help")
                if op.startswith("splice.") and "kit/.github/" in cmd:
                    flags.append("kit")
                if op in (
                    "splice.install",
                    "splice.repair",
                    "splice.setup",
                    "splice.upgrade",
                    "splice.clean",
                ) or op.startswith("splice.github-setup"):
                    if "--apply" in cmd:
                        flags.append("apply")
                if "splice.py" in cmd and "--lead " in cmd:
                    flags.append("bind")
                if match:
                    if int(match[-1]):
                        state = "exit" + match[-1]
                    if sid:
                        shells.pop(sid, None)
                elif "still running" in text or "background" in text:
                    if sid:
                        shells[sid] = (number, start, prep, op, prior, gap, parts, cmd)
                    state = "pending"
                elif state == "ok":
                    state = "unknown"
                for label, pattern in {
                    "field": "unknown json field|unknown field",
                    "syntax": "unknown flag|syntax error|invalid flag|unrecognized arguments|usage: gh",
                    "missing": "command not found|no such file or directory|modulenotfounderror",
                    "network": "http [45][0-9]{2}|rate limit exceeded|connection refused|timed out",
                    "absent": "no pull requests? found|could not resolve to a pull request",
                    "empty": r"(?m)^\s*\[\]\s*$",
                    "test": r"(?m)^FAILED |[1-9]\d* failed,",
                    "error": r"(?im)^(?:fatal:|error:|traceback |gh:|jq: error|mise error)",
                }.items():
                    if re.search(pattern, text, re.I):
                        flags.append(label)
                if op.startswith("splice."):
                    for s in text.splitlines():
                        if s.startswith("{") and '"ok":' in s:
                            try:
                                obj = json.loads(s)
                            except ValueError:
                                continue
                            if obj.get("command") != op.split(".")[-1]:
                                continue
                            if obj.get("ok") is True:
                                flags.append("verified")
                            for item in [obj, obj.get("queue_step") or {}]:
                                code = (item.get("refusal") or {}).get("code")
                                if code and re.fullmatch("[a-z-]+", code):
                                    flags.append(code)
                            if obj.get("queue_step"):
                                step = obj["queue_step"]
                                if step.get("ok") is False:
                                    flags.append("step-failed")
                                if step.get("state") in (
                                    "idle",
                                    "frozen",
                                    "waiting",
                                    "busy",
                                    "merged",
                                    "released",
                                    "promoted",
                                ):
                                    flags.append("step-" + step["state"])
                            if obj.get("state") in ("Done", "Working", "Merging", "Approved", "Draft", "Input needed"):
                                flags.append(obj["state"].replace(" ", "-"))
            emit(
                [
                    index,
                    number,
                    start,
                    t - start,
                    prep,
                    op,
                    state,
                    "+".join(flags),
                    start - prior if prior else "",
                    gap,
                    parts,
                ]
            )
        for number, start, prep, op, _prior, gap, parts in calls.values():
            emit([index, number, start, "", prep, op, "unfinished", "", "", gap, parts])


if __name__ == "__main__":
    if "sessions" in sys.argv:
        sessions()
    if "records" in sys.argv:
        records()
    if "public" in sys.argv:
        public()

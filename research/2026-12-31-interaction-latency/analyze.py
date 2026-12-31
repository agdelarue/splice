"""Derive tables solely from sanitized study inputs."""

import csv
import math
import statistics
from collections import Counter, defaultdict

from history import OUT, epoch, table


def rows(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def stats(samples):
    if not samples:
        return [""] * 5
    return [
        len(samples),
        sum(x < 1000 for x in samples),
        statistics.median(samples),
        sorted(samples)[math.ceil(len(samples) * 0.95) - 1] if len(samples) >= 20 else "",
        max(samples),
    ]


versions = {
    1796708884: "29",
    1796840267: "32",
    1796867780: "33",
    1796884167: "34",
    1796944440: "35",
    1796968535: "35.1",
    1797009754: "36p2",
    1797037018: "36",
    1797576758: "37p1",
    1798096503: "38",
    1798163384: "39",
}


def version(t):
    return next((v for k, v in reversed(versions.items()) if t >= k * 1000), "older")


groups = defaultdict(list)
records = rows("records")
calls = sorted(rows("calls"), key=lambda c: int(c["start_ms"]))
issues = {r["issue"]: r["kind"] for r in rows("tickets")}
stats_header = "n lt1000 median_ms p95_ms max_ms"
timeline = table("timing", "era operation " + stats_header + " prep_median_ms total_with_prep_le3000")
fail = table("exceptions", "stream issue start_ms operation outcome signals ms repeat_ms next_same_op_success_ms")
focus = table("focus", "issue start_ms operation outcome ms signals")
last = {}
exceptions = []
for c in reversed(calls):
    t = int(c["start_ms"])
    op = c["op"]
    i = c["issue"]
    state = c["outcome"]
    sig = c["signals"] or ""
    if state == "pending":
        continue
    key = c["stream"], i, op
    if i in ("344", "345", "350", "352", "354") and (
        op.startswith(("splice.", "gh.pr", "skill.")) or state != "ok" or op == "ask_user"
    ):
        focus([i, t, op, state, c["ms"], sig])
    if (
        state != "ok"
        or c["repeat"]
        or set(sig.split("+"))
        & set("error field syntax missing network absent empty test graphql state-unavailable unresolved".split())
    ):
        delay = last[key] - t if key in last else ""
        fail([c["stream"], i, t, op, state, sig, c["ms"], c["repeat"], delay])
        exceptions.append(c | {"next_success": delay})
    if state != "ok":
        continue
    ms = int(c["ms"])
    last[key] = t + ms
    if "help" in sig:
        continue
    if op.startswith(("splice.assistant.", "splice.lead.", "splice.status")) and "verified" not in sig:
        op += ":unverified"
    if "bind" in sig:
        op += ":bind"
    if "apply" in sig:
        op += ":apply"
    if "kit" in sig:
        op += ":kit"
    for era in ("all", version(t)):
        groups[era, op].append((ms, int(c["prep_ms"] or 0)))
for (era, op), pairs in sorted(groups.items()):
    timeline(
        [
            era,
            op,
            *stats([x for x, y in pairs]),
            statistics.median(y for x, y in pairs),
            sum(x + y <= 3000 for x, y in pairs),
        ]
    )

transitions = table("intervals", "issue era previous event start end ms")
pauses = table("pauses", "issue kind revision pause case answer seconds revision_at_answer")
prior = {}
pending = {}
intervals = defaultdict(list)
for r in records:
    i = r["issue"]
    event = r["event"]
    if event == "-":
        continue
    if r["response"] == "resume":
        event = "resume"
    if event == "pause":
        if i in pending:
            p = pending[i]
            pauses([i, issues[i], p["revision"], p["comment"], p["case"], "", "", ""])
        pending[i] = r
    if event in ("answer", "resume") and i in pending:
        p = pending.pop(i)
        pauses(
            [
                i,
                issues[i],
                p["revision"],
                p["comment"],
                p["case"],
                r["comment"],
                (epoch(r["utc"]) - epoch(p["utc"])) // 1000,
                r["revision"],
            ]
        )
    if i in prior:
        start, prev = prior[i]
        ms = epoch(r["utc"]) - epoch(start)
        transitions([i, version(epoch(start)), prev, event, start, r["utc"], ms])
        intervals[prev + ">" + event].append(ms)
    prior[i] = r["utc"], event
assert not pending
for a in rows("actions"):
    intervals[a["path"] + ":" + a["result"]].append(epoch(a["updated"]) - epoch(a["created"]))
for a in rows("fixture"):
    intervals["fake:" + a["action"] + ":" + a["backlog"]].append(float(a["ms"]))
summary = table("interval_stats", "pair " + stats_header)
for name, samples in sorted(intervals.items()):
    summary([name, *stats(samples)])

print("streams", len({c["stream"] for c in calls}), Counter(c["outcome"] for c in calls))
print("inputs", Counter(issues[i][:3] for i in {r["issue"] for r in records if r["event"] == "acknowledgement"}))


def union(spans):
    end = total = 0
    for start, stop in sorted(spans):
        total += max(0, stop - max(start, end))
        end = max(stop, end)
    return total


by_stream = table("spans", "stream lead_issue first_ms last_ms elapsed_ms sum_ms union_ms overlap_ms outside_ms")
errors = table(
    "patterns", "operation completed failed failed_ms next_success repeats empty diagnostic nested_step_failed"
)
for stream in sorted({c["stream"] for c in calls}, key=int):
    group = [c for c in calls if c["stream"] == stream and c["ms"] and c["outcome"] != "pending"]
    spans = [(int(c["start_ms"]), int(c["start_ms"]) + int(c["ms"])) for c in group]
    start, stop = min(a for a, b in spans), max(b for a, b in spans)
    elapsed = stop - start
    gross = sum(b - a for a, b in spans)
    covered = union(spans)
    by_stream(
        [
            stream,
            "+".join(sorted({c["issue"] for c in group if c["op"] == "splice.lead.start"})),
            start,
            stop,
            elapsed,
            gross,
            covered,
            gross - covered,
            elapsed - covered,
        ]
    )
for op in sorted({c["op"] for c in calls}):
    group = [c for c in calls if c["op"] == op and c["outcome"] not in ("pending", "unfinished", "unknown")]
    bad = [c for c in exceptions if c["op"] == op and c["outcome"].startswith(("failed", "exit"))]
    errors(
        [
            op,
            len(group),
            len(bad),
            sum(int(c["ms"]) for c in bad),
            sum(bool(c["next_success"]) for c in bad),
            sum(bool(c["repeat"]) for c in group),
            sum("empty" in c["signals"] for c in group),
            sum(
                bool(
                    set(c["signals"].split("+"))
                    & set("error field syntax missing network absent test unresolved".split())
                )
                for c in group
            ),
            sum("step-failed" in c["signals"] for c in group),
        ]
    )
assert sum(c["outcome"].startswith(("exit", "failed")) for c in exceptions) == sum(
    c["outcome"].startswith(("exit", "failed")) for c in calls
)

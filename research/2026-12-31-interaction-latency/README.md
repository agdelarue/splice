# How long until SPLICE knows the change worked?

Research for [#356](https://github.com/agdelarue/splice/issues/356), 31 December 2026.
This is evidence and options, not a decision, a new service guarantee or permission to skip a check.

**Start with status, not faster acknowledgments.** In 1,134 successful tool observations with a matching
lifecycle result, **0 finished in under one second**. Even among the 1,006 not joined to a later shell read,
zero did. In the 0.39 era it was 0/458. A fast receipt is possible; it doesn't mean the write was verified.
The largest structural opportunities are the repository-wide scan inside each status, the queue work on
nearly every mutation, and asking a model to rediscover identities that SPLICE already knows.

For human time, start elsewhere: of 502,499 seconds between 50 AFK pauses and their first answer records,
373,230 were one budget case (#287). These are elapsed windows, **not** hours of human work or guaranteed savings.
Most apparent shortcuts would have crossed a real boundary. See [case ledger](interruptions.md).

* [Operation map and controlled comparisons](operations.md) — including cold paths, failure and recovery.
* [Errors and PR checks](failures.md) — including errors behind successful outer exits.
* [Priorities and tests before adoption](options.md).

## Measured path

The study starts at `e55c76eb04fb6a7210024f9c563d4e5a83d27084`. The installed factory is 0.39.0,
pin `e83e78912e5678b48607ee8af45b29f7b91e52ff`. Comparing Git trees for installed and kit skills,
instructions and reusable workflows finds the same engine and jobs; only Assistant dispatch guidance differs
among skills. Kit adds #345 milestone verification and dedicated reporting, not a faster CLI. Seven
project workflows call the eleven reusable ones. Historical results below are not a benchmark of kit.

Seconds to observed successful result in the 0.39 era, not sums across a hypothetical serial delivery.
Tail is nearest-rank 95th percentile only for at least 20 results. Prep is median assistant-turn start to
tool start, **not** inference alone. Each row missed both the strict tool target and even a three-second
illustration of “a few” including prep (not a proposed definition). Watch includes external work.

| Operation | n | median | tail | worst | prep |
|---|---:|---:|---:|---:|---:|
| Assistant status |125|12.684|24.175|93.132|12.342|
| role-selecting status |71|13.124|21.222|71.572|7.984|
| card |23|1.779|2.345|6.481|3.788|
| validate |56|1.794|2.157|2.268|7.403|
| approve |12|21.309|–|35.357|6.976|
| reserve / bind |12 / 10|25.611 / 17.482|–|40.177 / 27.606|2.964 / 4.306|
| start |10|35.760|–|58.321|2.122|
| proof |16|19.300|–|27.884|2.808|
| queue |9|32.471|–|39.831|2.793|
| watch |9|296.545|–|326.785|2.745|
| close |10|31.253|–|37.175|2.842|

Lookup isn't the same as deciding to look. Across versions, Lead skill loads took a median 8 ms
(183/183 below one second), versus 1,892 ms prep. Tool search took 555 ms (137/167 below one second),
versus 4,858 ms prep. Native session creation returned in 2,123.5 ms median (11/60 below one second);
neither that receipt nor recording its route establishes Working. Compare `gh issue view` 438/498 below
one second, median 537 ms, with `gh issue edit` 1/10, median 1,312 ms. These are observed successful
tool envelopes, including compound commands; not isolated API or verified write timings.

## Five traces

[Focus calls](focus.csv) are in reverse start order. Join on issue to [records](records.csv),
[intervals](intervals.csv), [runs](actions.csv) and [stream spans](spans.csv). UTC timestamps below;
times in seconds. Record times are server publication, not command return. A queue record precedes
some of the writes. CI is **inside** the queue interval; do not add it again.

| Issue | first approval → acknowledgment | acknowledgment → proof | proof → queue | queue → acceptance or release | of that: before / run / after | acceptance → final report |
|---|---:|---:|---:|---:|---:|---:|
| #344 |1,879|836|25|296|39 / 208 / 49|50|
| #345 |122|1,254|63|332|73 / 217 / 42|56|
| #350 |124|1,697|26|305|48 / 225 / 32|62|
| #352 |169|805|33|311|63 / 194 / 54|94|
| #354 |182|49,799|29|337 to release|52 / 247 / 38|not accepted at cutoff|

* **#344**: shelved after first approval, amended, approved anew at 23:24:43. Reservation at 23:26:13
  superseded at 23:30:15, then bound and acknowledged. The 242-second gap is not 242 seconds of API
  execution (25.529 and 23.843 s calls). PR #346; suppressed numeric probe; watch reported Done
  **and** a failed queue step. Acceptance exists at 23:50:23; do not retry the merge.
* **#345**: amendment before approval; Lead started while binding was underway. Two missing `pytest`
  invocations and failed validation rounds are visible in stream 64; no failed role call needed to
  appear on the issue. PR #347 has two skipped events and one successful run. The long pre-run
  interval isn't all runner wait. This issue documents the missed milestone, not deployment of its fix.
* **#350**: two patch errors, one specs exit and two failed session creations precede proof.
  PR #351 lookup masked a numeric error. Compare 1,697 s to proof with 19.353 s for proof itself.
* **#352**: specs failed before passing, numeric probe masked again, PR #353. Invalid learnings cost
  20.248 s before the 37.175 s successful close. No second acceptance.
* **#354**: three pauses account for 42,781 s to first answers. Stream 28 has 28 failed tool
  envelopes including a rejected report; the last form lacks a completion but public answer and
  resume exist. Proof followed the third resume by 117 s. [Run 53021904294](https://github.com/agdelarue/splice/actions/runs/53021904294)
  failed Check and gate; watch succeeded as an observation of **Working**, not delivery
  ([release](https://github.com/agdelarue/splice/issues/354#issuecomment-8263082741)). Right-censored.

Across all eras 147 adjacent queue → acceptance pairs have median 233 s, tail 1,016 s, worst 7,531 s.
17 queue → release and four queue → pause pairs are separate. 167 successful PR workflow runs have
median 103 s, tail 220 s, worst 505 s; these are not matched populations, so subtracting medians is invalid.
See [all transition and workflow distributions](interval_stats.csv).

## Population, limitations and replay

Cut at 2026-12-31 19:21:26 UTC (exclusive by start/creation). This study's own delivery is not a sample.
Public metadata are as returned during collection, so later updates of earlier objects can appear.
Read all pages to exhaustion (100/page, ceiling 40 pages per endpoint). [Tickets](tickets.csv):
355 issues and PRs including 164 PRs. [Records](records.csv): 2,111 comments including 111 without a
parsed delivery event, 153 acknowledgments on 151 issues, 150 acceptances and 150 usage records.
Marker and JSON shape are evidence of publication, not independent authentication. Body edits, removed
objects, private journals, deleted chats and old rerun attempts cannot be reconstructed from these feeds.
`revision` is a ten-hex digest prefix, not an authority token. Kind uses first Kind-like reference in
current body as a screen; check individual revisions before acting.

Actions: 2,547 retained runs, 19 failed, 1 cancelled, 1,865 skipped, no attempt number over one.
This includes historical CI, tags and maintenance as well as the current layout. Run creation to update
is a proxy including scheduling, not CPU; start is retained separately. Job boundaries other than the
selected failure, per-request traces inside jobs, canceled-before-creation and deleted runs are unknown.
No conclusion about absence of retries inside runs.

Local repository index and workspace manifests: 72 matching sessions including this Lead; 71 prior
streams with tool data. Cloud repository query returned none. The native Done list nests archived chats
under the **parent's** creation date: confirmed #240–#282 examples under the December 12 Assistant and
all four completed focus Leads under the December 25 Assistant; filtering parents by delivery date alone
misses them. 51 distinct Lead starts, not 151; assume no local timing for the rest, not zero errors.
Review/trial chats without matching repository manifests have no separate tool timeline here.
Only repository-tagged operational events are used. No conversation transcripts, command arguments,
model lists or host/session identities are published. Stream numbers are arbitrary within this snapshot.

[Calls](calls.csv): start and duration in milliseconds, joined by tool ID, then shell handle within
stream for background work. Exclude pending rows; a joined duration includes time until the agent read
the result (e.g. #262 Assistant status 1,421.586 s), an upper bound on process time, not server latency.
16 distinct pending start keys have no matched final observation. `prep_ms` can include orchestration
and other work within a turn; `gap_ms` is from previous completion, not billable model time. Parallel
calls share prep. Spans show elapsed first start to last result, gross, interval union, overlap and
outside-tool residual per stream. Residual includes thinking, waiting, inactivity and missing events.
Don't add streams or overlapping windows. `ask_user` measures form occupancy, not attention.

[Timing](timing.csv) gives successful counts, strict `<1000 ms` count, median, tail, maximum, prep and
`<=3000 ms` paired count per recognized operation and default-branch era. Divide by n for each share;
missing row means no sample. Era bins use commit times of pin changes from Git, not proof of the running
binary (preview `p`, `39` means 0.39.0). `kit` and `apply` are command-text hints, not deployment claims.
`verified` requires matching JSON command and `ok:true` plus successful envelope for headline counts;
it verifies the requested CLI result, **not** every nested step or subsequent host action. Other exits
without matching JSON are not verified transitions. `:unverified` splits such role samples. Unrecognized
commands, help, compound snippets, historical formats and truncated output limit classification.

Recompute derived tables with `/usr/bin/python3 -B research/2026-12-31-interaction-latency/analyze.py`
from the root. In a disposable copy of this revision `probe.py` with the same interpreter and `-B`
regenerates the source indexes and synthetic measurements (then rerun analysis). Linux CPython 3.14.10;
no external writes. `history.py public` is a bounded authenticated read; `history.py sessions` requires
the same locally retained repository event set. These regenerate **inputs** only in a disposable copy;
changing retention, later edits, pagination races and ordinal renumbering can change results. Never
publish a refresh without a separate privacy review. No reliance on replaying a live mutation.

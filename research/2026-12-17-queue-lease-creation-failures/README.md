# Queue-lease creation failures

Research for [#249](https://github.com/agdelarue/splice/issues/249), 2026-12-17.
This is diagnostic input, not a selected fix or a change to lease policy.

## Result

**The cause of the two historical waits is unresolved.** A final read without a holder does not establish that
the ref was absent throughout the wait or that GitHub rejected every creation attempt. The original commands did
not retain their mutation responses. The contract's
[dispatch clarification](https://github.com/agdelarue/splice/issues/249#issuecomment-7817660271) explicitly
withdraws those stronger premises.

The measured new evidence narrows the question:

- **0 failed creations in 10 completed acquisition cycles** on six unique disposable refs in this repository:
  five direct `swap_lease` cycles and five real `github_lease` contexts, with three cycles reusing the same ref in
  each series. The earlier, aborted pilot also created and renewed successfully; it is not counted as a completed
  cycle. These small, serial, single-host samples are not a production failure-rate estimate.
- Creation from a zero `beforeOid`, renewal, deletion, and recreation after deletion all worked. Permanent lack
  of write permission, a universally invalid custom-ref namespace or zero-OID creation request, and deterministic
  failure merely because the same ref was just deleted are **not explanations of these measured sequences**.
  This does not exclude transient permission/service changes or a difference specific to the real ref.
- Five deliberately stale `beforeOid` updates in the completed direct series returned HTTP 200 **with GraphQL
  `errors`**, not a typed compare-and-swap-conflict message. All five preserved the newer commit and returned
  `None` from `swap_lease`. The pilot adds one matching case. Thus the client really does discard useful error
  evidence, and HTTP 200 alone does not establish a successful mutation. These are controlled stale-write
  failures, **not failed creations of an absent ref and not proof of a GitHub outage**.
- The diagnostic GraphQL `Repository.ref(qualifiedName: ...)` query returned `null` even while both REST reads
  returned the newly created custom ref. That query is **not a valid absence oracle for these observations**.
  It is not used by the production lease reader and does not explain the incident by itself.
- Ordinary REST ref reads and REST reads with a unique query parameter agreed at the captured acquisition-cycle
  snapshots. The prior-pilot cleanup had two mis-scoped ordinary reads, detailed below and excluded here. No
  stale REST readback, own-holder self-lockout, rate-limit response or acquisition retry occurred in the completed
  runs. Their absence in these samples does not rule them out in the original commands.

**Smallest missing check:** obtain the same failing invocation's ordered REST ref/commit reads, expected/new
OIDs, complete `updateRefs` response (including GraphQL errors), and immediate and confirming REST readbacks,
each timestamped with elapsed time and GitHub request ID. If the original trace is unavailable, the next
authorized reproduction needs that capture around an otherwise unchanged lease acquisition on a disposable ref.
In particular, correlate the *last attempted mutation* with its reads, rather than inferring the mutation's
outcome from the final no-holder string. No experiment here writes the real queue-lease ref, and this report
does not authorize doing so or choose a code change.

## Revisions and environment

- Research source baseline: `be05acd954b8b2b6eaff3b64787392cc01e75ce8`.
- Installed SPLICE: `0.36.0`, pin `ddf4e21fe2e18afc8afe8fdbb6f2545c65f51430`.
- Default-branch revision visible in workflow records around the incident:
  `9c68de2537d2cbf7267023636d6689706a8d6d40`, with the same installed pin.
- The incident-era installed files, research-baseline installed files, and research-baseline product files have
  identical SHA-256 digests:

  | File under `scripts/delivery/` | SHA-256 |
  |---|---|
  | `github.py` | `f33f145e17c209322eacf64b1455fbceb1c7b6d9d96cd92f418b65383c16dd61` |
  | `queue_step.py` | `fd53574c58fe699e35b43e2159f22ddabf8ae241b8f2ff2071243f00d3bf269a` |

  Verified with `git show REV:.github/skills/splice-cli/scripts/delivery/FILE | sha256sum` and `sha256sum` on
  both current copies. Each live result also records the product file digests.
- Linux, CPython `3.14.10`, `gh 2.108.0 (2026-12-16)`, the workstation's existing authenticated `gh`, and only
  `agdelarue/splice`. No credential was read or retained. This is not an isolated host, a multi-machine test,
  a different identity, or a measurement of GitHub's internal processing.
- All times below are UTC; elapsed measurements are monotonic wall-clock **seconds**, not simulated time.

## Retained evidence and measured sequences

| File | UTC interval | Requests | Scope and outcome |
|---|---|---:|---|
| [observations.json](observations.json) | 19:17:41.453-19:17:59.493 | 36 | Pilot: one successful create/renew and one rejected stale write; harness stopped on an invalid GraphQL absence assumption. Cleanup was not achieved by this run. |
| [observations-revised.json](observations-revised.json) | 19:18:27.152-19:20:26.480 | 228 | First removes the pilot ref, then five create/renew/stale-write/delete cycles over three unique refs; every final ordinary and unique-query REST read confirms absence. |
| [observations-contexts.json](observations-contexts.json) | 19:21:22.663-19:22:14.031 | 110 | Five unchanged `github_lease` acquisition/release contexts over three further unique refs; all entered and released; no queue body ran. |
| [historical-observations.json](historical-observations.json) | Selected incident records | n/a | Checkpoint timestamps and selected workflow response fields; these are not command timers or acquisition traces. |

There are **374 captured HTTP responses** across the three live runs, including expected REST 404s and GraphQL
error responses. These counts include setup, diagnostic reads and cleanup, not 374 independent acquisition trials.
Each event retains sequence, stage, method, path, request JSON, response status/body, stderr, selected headers
(including request ID, date and rate-limit fields), start time and elapsed seconds. Response author, committer,
verification, owner, organization and permissions fields are omitted to avoid retaining identity metadata.
Bodies are parsed JSON, not byte-for-byte HTTP transcripts; unselected headers are not retained.

### Direct swap series

For each of three fresh ref names: establish absence, call the unmodified `GhClient.swap_lease(None, holder)`,
observe the ref, renew from its returned SHA, attempt a stale update from the *previous* SHA, observe preservation
of the renewed SHA, delete using the observed current SHA, and observe absence immediately and after a one-second
sleep. On the first ref this entire cycle repeats three times. The other refs get one cycle each.
The sleep is an observation point, not a retry policy, deadline or proposed tuning value.

Evidence event numbers below refer to `observations-revised.json`:

| Sample/cycle | Creation mutation | Stale mutation | Release mutation | `swap_lease` elapsed, seconds |
|---|---:|---:|---:|---:|
| 0/0 | 16 | 32 | 43 | 3.598 |
| 0/1 | 54 | 70 | 81 | 3.282 |
| 0/2 | 92 | 108 | 119 | 3.497 |
| 1/0 | 140 | 156 | 167 | 3.239 |
| 2/0 | 188 | 204 | 215 | 3.489 |

Creation elapsed includes main/tree reads, commit creation, mutation and source readback. The repository node ID
was already loaded for the diagnostic queries, unlike a fresh production client's first swap; these values
therefore are not full cold-client or lifecycle-command timings.

For example, event 32 attempts `beforeOid=4eb56e47231e2ddb23567a7a948980990aa866e1` after event 26 renewed to
`b6a66b05feb2bb1f532bf3873d7504756cf7359a`. The GraphQL error is:

> Something went wrong while executing your query on 2026-12-17T19:18:44Z. Please include
> `B034:186AFA:4B2F6:4E473:6B243594` when reporting this issue.

Events 33-34 read the preserved newer ref/lease commit. The generic wording does not itself identify the cause;
the deliberately stale input and preserved ref are the evidence for the controlled stale-write outcome.

### Real acquisition contexts

The context series calls `github_lease` with the disposable client, runs only diagnostic snapshots inside the
acquired context, and exits normally. It does **not** call `local_step`, `QueueStep.step` or any lifecycle action.
No clock, sleep, lease timing, ownership logic, readback or transport behavior is replaced.

In `observations-contexts.json`, creation mutation events **9, 25, 41, 67, 93** all returned `data.updateRefs`;
release mutation events **16, 32, 48, 74, 100** did likewise. The corresponding entry times were
**3.654, 3.730, 3.810, 3.608, 3.603 seconds**. Entry includes acquisition API calls but excludes diagnostic
snapshots and release. This measures five uncontended entries, not a contention or renewal-thread benchmark.

### Pilot error, correction and cleanup

The pilot's event 8 created the ref and event 18 renewed it. Event 13's GraphQL query nevertheless returned
`{"data":{"node":{"ref":null}}}` between REST observations of the created SHA. The initial harness treated
that query as authoritative and raised `Acquired disposable ref disappeared before release`.
**That claim is withdrawn: REST still showed the renewed ref, including in the pilot's final snapshots.**
The initial cleanup also relied on that bad oracle and skipped deletion.

The corrected harness uses the unique-query REST observation as the expected OID for CAS cleanup, and requires
both REST observations to show absence. The revised run's events **1-8** capture the pilot ref's cleanup: event 5
performs the guarded delete, followed by the disposable ref's unique-query REST 404 at event 8. All six refs from
completed runs also have captured ordinary and unique-query final absence checks. A subsequent read-only
`gh api repos/agdelarue/splice/git/matching-refs/splice/research-249-` returned `[]`.
No experiment wrote `refs/splice/queue-lease` or ran a queue step.

Independent review found that the prior-pilot cleanup set the client's ref but not the source module's ref before
its two ordinary reads. Events **2 and 6** therefore read `refs/splice/queue-lease` and returned 404; they are not
pilot-cleanup evidence. Event 4 read the actual pilot ref and event 8 confirmed its absence after event 5's guarded
delete. The initial cleanup snapshot's ordinary/unique-query difference compares *different refs*, not cached
responses. The current harness binds the module ref before prior cleanup and refuses reads of other splice refs.
This corrects the earlier no-real-ref-read claim without altering the retained observations or acquisition counts.

The retained first JSON file is intentionally not rewritten to hide the failed harness assumption. The current
[probe.py](probe.py) is the corrected harness; only the context run records its script fingerprint.
The pilot and revised direct run predate that script version; repository formatting and the prior-cleanup
read-target correction were applied after capture. No live measurements were rerun for those corrections.

## Historical evidence and causal limits

The two successful dispatch checkpoints for #244 were read directly:

| Action | Checkpoint | Created UTC |
|---|---|---|
| Assistant reservation | [7811944061](https://github.com/agdelarue/splice/issues/244#issuecomment-7811944061) | 2026-12-17 16:00:18 |
| Lead registration | [7811991468](https://github.com/agdelarue/splice/issues/244#issuecomment-7811991468) | 2026-12-17 16:02:46 |

The **148-second spacing is not either command's duration**. Checkpoints record the action after the queue
attempt, not its API outcomes. The contract/Assistant clarification supplies the reported two approximately
two-minute waits with no holder named at each final read; it is not a captured mutation trace.

The workflow API query for runs created between `2026-12-17T15:55:00Z` and `2026-12-17T16:05:00Z` returned five
`Preview Release Comment Promote` runs, all `issue_comment`, completed/skipped. Selected response fields and run
links are retained in `historical-observations.json`. This bounded list supports neither attribution of the lock
attempts to workflows nor a claim that no other workstation command was running. The inspected lease source and
the governing [queue spec](../../docs/technical-specs/factory/ci-queue.md) place lease acquisition in the local
role-command path, not in these skipped runs.

The earlier [#42 research](../2026-12-08-lifecycle-command-latency/README.md) established a synthetic
own-holder/stale-readback path, not GitHub's historical response. [#45](https://github.com/agdelarue/splice/issues/45)
added a confirming own-holder read. That logic is present in the inspected source. The present samples do not
reproduce stale REST visibility and therefore neither reconfirm nor disprove a rare visibility failure.

Source trace at the baseline:

- [`GhClient.lease`](../../kit/.github/skills/splice-cli/scripts/delivery/github.py#L752) uses REST, returns absence
  for its tolerated 404, and reads the commit message for ownership/expiry.
- [`GhClient.swap_lease`](../../kit/.github/skills/splice-cli/scripts/delivery/github.py#L764) creates a commit,
  catches `UnavailableError` from `updateRefs`, and decides success from REST readback. The error response is not
  carried into the final result.
- [`github_lease`](../../kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L719) confirms an uncertain
  swap, recognizes its unique holder, and uses `another queue step` when the last read at the deadline is absent.
  That phrase is an output fallback, not an observed holder identity or proof of the preceding write outcome.

## Hypotheses, outcomes and remaining checks

| Hypothesis | What these captured responses establish | Still unknown / smallest discriminator |
|---|---|---|
| Credentials can never create this kind of ref, or zero `beforeOid` is always invalid | Creation and readback succeeded in every measured attempt | Incident-time credentials and any real-ref-specific restriction; retain the next failing mutation response |
| Deleting then recreating the same ref deterministically fails | Both three-cycle series recreated successfully twice on the same ref | Rare timing/history effects at the real name; capture another instrumented disposable sequence if needed |
| The production reader uses the GraphQL query that returned `null` | Source uses REST; REST and GraphQL disagreed in the pilot and subsequent runs | Why GraphQL omits these custom refs is unproven and unnecessary to infer production absence |
| Every HTTP 200 updateRefs succeeded | Six controlled stale writes returned GraphQL errors with HTTP 200 and retained the newer SHA | A generic error alone cannot distinguish CAS loss from service failure; correlate expected OID and readbacks |
| REST caching/readback lag caused the waits | No discrepancy at captured ordinary/unique-query REST snapshots; acquisition succeeded | Original response/readback pairs are missing; brief lag between these snapshots is not excluded |
| Real contention occurred, but the holder disappeared before the final read | Compatible with the original no-holder report; not reproduced here because the probe has one writer | A timestamped sequence spanning the failing invocation, not only its final read |
| #45's ownership confirmation is absent or guaranteed broken | Inspected source has it; five real uncontended contexts enter and release | Own-holder uncertainty under real delayed reads was not induced or observed |
| Rate limiting explains the two historical waits | No rate-limit response or retry in these experiments | Original status/headers/timing are missing; present samples cannot establish the historical cause |

No experiment here attempts concurrent takers, expiry takeover, process death, long-running renewal, or a full
120-second production refusal. Thus it does not measure contention prevalence, establish a universal consistency
guarantee, or justify changing polling/expiry/retry policy. No option or implementation is selected.

## Reproduction

The harness is standalone research, not imported by the product or test suite. Live execution requires explicit
`--live-disposable-refs` and a new output path. It fixes the repository, generates UUID-based names under
`refs/splice/research-249-`, guards mutations to the current disposable ref, and changes only the imported
module's `LEASE_REF` value in memory. It captures the actual `gh api --include` subprocess used by the unchanged
source client. No synthetic GitHub responses are injected.

```sh
/usr/bin/python3 research/2026-12-17-queue-lease-creation-failures/probe.py \
  --live-disposable-refs --output /tmp/queue-lease-swaps.json
/usr/bin/python3 research/2026-12-17-queue-lease-creation-failures/probe.py \
  --live-disposable-refs --mode contexts --output /tmp/queue-lease-contexts.json
```

`/usr/bin/python3` bypasses this host's `mise` shim, which refused the initial `python3 .../probe.py` invocation
before the script ran. The successful scripts use the system interpreter identified above. This is not a
SPLICE command workaround or a changed source runtime.

The direct completed run also supplied
`--cleanup-ref refs/splice/research-249-081f5697346048109f19394d5eecae02-0` to remove the known pilot ref first.
That option is restricted to this research namespace and uses compare-and-swap, not force deletion. Normal
reruns need no cleanup argument. A transport/cleanup failure raises and persists observations; inspect the named
disposable ref before any separately authorized cleanup.

## Authority and remaining gap

Only this new research folder changes. No specs, implementation, tests, workflows, installed factory files or pin
change. No feature is converted or left newly `approved`, and no requirement is delivered without a marked test.
The source's lack of mutation-error evidence is recorded, not repaired. No new code/spec behavior misalignment
is established by these experiments; #42's previously recorded wait-bound/renewal questions remain outside scope.
The unresolved gap is precisely the historical failing invocation's mutation/readback trace.

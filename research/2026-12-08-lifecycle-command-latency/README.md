# Lifecycle command latency

Research for [#42](https://github.com/agdelarue/splice/issues/42), 2026-12-08. This is diagnostic input,
not a queue repair, approved implementation, new waiting policy or performance target.

## Findings

1. A successful requested action and an unavailable queue step are independent results. The action starts
   **after** the queue attempt returns, not concurrently with it. Ordinary mutations can therefore appear
   silent during lease acquisition, queue work and action/readback. Eventual success does not explain the delay.
2. Self-lockout is reproducible in both the installed 0.29.0 engine and this checkout's product engine:
   a successful compare-and-swap followed by one stale immediate ref read returns "not acquired"; a subsequent
   read proves this invocation's unique holder owns the ref, but acquisition waits on itself and refuses.
   The acquired context was never entered, so its existing `finally` was never reached. This is **not**
   evidence of a missing `finally` or a failed release.
3. This mechanism explains the shape of the selected #39 self-held refusal, but synthetic readback lag is
   an injected condition, **not proof that GitHub served a stale ref in that command**. No production
   updateRefs response plus immediate readback pair was captured.
4. Genuine contention also reproduces, with a different holder; it is not interchangeable with self-lockout.
   Normal acquisition, expired-lease takeover, cleanup after queue-work failure, and independence of the
   requested action all pass the controls.
5. The configured 120-second acquisition wait is not a strict elapsed-time cap: synchronous reads can
   cross it before the deadline is checked. A deterministic held-lease case reaches 128 seconds with
   injected read costs. Rate-limited API calls can wait/retry separately; their diagnostic is on stderr.
   There is no measured production latency distribution or supported total-duration forecast here.

## Revisions, scope and method

- Source baseline: `a133ea1b4c68de60afa6b7c136e7951c4438344d`.
- Installed release: 0.29.0, peeled tag/pin commit `e3d63c66c27c51120589aed838b6bc1cefbf4059`.
  The annotated tag object itself is `d04f6f6cc5718cdd64768df97181e480827bfe39`, not the source commit.
- The inspected installed and product copies of `delivery/queue_step.py` and `delivery/github.py` are
  byte-identical. Their SHA-256 fingerprints are recorded in both result files. Conclusions about those
  functions apply to these revisions, not to an uninspected future main.
- Environment: Linux, CPython 3.14.10 for the retained experiment runs. Each engine has **one run of
  15 lifecycle cases and one transport case**, not 16 production samples. All durations in the results
  are deterministic **virtual seconds**, not wall-clock measurements or averages.
- Only this new research folder changes. No installed/product/test/spec/config/workflow files change.
  Selected GitHub records were read, never mutated for experiments. Normal delivery of #42 uses its
  authorized lifecycle separately.

The [offline harness](diagnose.py) executes the unmodified `GhClient.swap_lease`, `github_lease`,
`local_step`, `run_command` and actual lifecycle actions. Its synthetic API accepts only the expected
lease endpoint/query shapes and models atomic `beforeOid` comparison. An unmocked GitHub API call
fails closed. No `gh` process runs in the experiments. Git commands are limited to local repository
initialization, local remote configuration and source-revision inspection, with no fetch/push.

Assistant action cases use real disposable primary Git repositories and the existing synthetic GitHub
fixture. The Lead pause uses the existing in-memory linked-worktree fixture. `QueueStep.step` alone
is replaced with controlled work; its real outer context checks, lease and exception handling run.
This intentionally isolates acquisition from queue work; it does not benchmark reconciliation,
merge conflicts, PR promotion, the heartbeat or GitHub consistency. Existing test helpers are imported
by this standalone harness; product code and the project's test suite do not import the research.

Each action really writes and reads back its synthetic lifecycle record. A record write costs 11
injected seconds and the subsequent comments readback 13, making the action stage 24 seconds.
The optional queue workload costs 7 seconds; the held-lease slow-read case costs 7 seconds per REST
read. The transport case injects a 17-second Retry-After. These distinct illustrative inputs make
stage accounting falsifiable; they are not observed service costs, budgets, headroom or proposals.
Real sleeps for acquisition are replaced by virtual clock advancement. Short-lived heartbeat threads
are joined normally; no real lease-lifetime wait occurs.

## Governing contract and source trace

Links below pin the inspected product source and specifications to the baseline.

| Stage | Inspected implementation | Consequence |
|---|---|---|
| Context | [role entry](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L754), [CLI context](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/lifecycle.py#L3365) | Configuration/context and trusted-viewer reads precede the queue. Their selected production durations are unknown. |
| Acquisition | [github_lease](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L670) | Reads the ref and lease commit; absent/expired permits a CAS attempt. Other live holders wait. |
| CAS/readback | [swap_lease](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/github.py#L749) | Creates a lease commit, uses GraphQL updateRefs, then accepts only an immediate matching ref SHA. A mutation error is caught, but its readback still decides. |
| Acquisition retry | [acquisition loop](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L682) | After a nonmatching immediate read it re-reads, but does not recognize its own unique holder; it waits like a foreign taker. |
| Queue work | [QueueStep.step](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L552) | Fetch, main/failure/PR/Project reads, reconciliation, holder settlement and promotion can add work after acquisition. This does not poll CI to completion. |
| Release | [acquired-context cleanup](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L703) | Heartbeat starts only after successful acquisition; `finally` stops/joins it and attempts CAS release. |
| Action/readback | [run_command](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/queue_step.py#L775), [record_step](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/lifecycle.py#L1336) | Only after `local_step` returns does `execute` run the requested action and verify ordered writes. |
| Output | [emit](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/lifecycle.py#L3395), [API loop](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/kit/.github/skills/splice-cli/scripts/delivery/github.py#L454) | One final JSON result; ordinary in-flight stages print no progress. Rate limiting explicitly prints to stderr before sleeping/retrying. |

[CI queue authority](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/docs/technical-specs/factory/ci-queue.md):
QUEUE-STEP-1 serializes and releases steps; QUEUE-LEASE-1 takes absent/expired leases and bounds waiting
on live holders; QUEUE-LEASE-2 requires atomic beforeOid transitions and readback decisions;
QUEUE-LEASE-3 renews held leases. Configured values are 120 seconds waiting, 5 seconds polling,
900 seconds lifetime and 300 seconds renewal, not measured operation durations.

[Command-line authority](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/docs/technical-specs/factory/command-line.md):
CLI-RESULT-4 requires exactly one step before each mutation and independent action results.
CLI-RESULT-3 and CLI-RETRY-3 require explicit partial-write reporting and readback.
CLI-RESULT-5 makes status/validate read-only and step-free.
[Lifecycle authority](https://github.com/agdelarue/splice/blob/a133ea1b4c68de60afa6b7c136e7951c4438344d/docs/product-specs/factory/lifecycle.md)
keeps requested lane transitions, ownership and reporting obligations separate from queue progress.

## Selected production evidence

The original command results and bounded snapshots were captured by the originating Assistant, not
re-run here. Its supplied sanitized evidence is retained in [observations.json](observations.json),
with further removal of real holder nonces. The contract and that evidence record the outcomes below;
checkpoint times were independently read through `gh api` in this research. A checkpoint creation
time is **not** an operation start/end timer.

| #39 operation | Checkpoint (UTC, 2026-12-08) | Queue observation | What it establishes / does not establish |
|---|---|---|---|
| Amendment | [16:47:42](https://github.com/agdelarue/splice/issues/39#issuecomment-7524047349) | Lease contention reported separately from successful amendment | Waiting preceded a successful action. No captured per-stage elapsed measurement here. |
| Approval | [16:49:57](https://github.com/agdelarue/splice/issues/39#issuecomment-7524110644) | Lease contention reported separately from successful approval | Independent queue failure did not prevent approval; the 135-second checkpoint spacing is not approval duration. |
| Reservation | [16:52:43](https://github.com/agdelarue/splice/issues/39#issuecomment-7524187476) | Successful step released PR #40 for merge conflict | Queue work occurred, rather than only acquisition waiting. The 166-second checkpoint spacing does not allocate its stages. |
| Lead registration | [16:55:13](https://github.com/agdelarue/splice/issues/39#issuecomment-7524256613) | Observed still running after 112 seconds; completed with own-holder queue refusal | A bounded process/lease snapshot and final refusal matched the same invocation's process and unique holder. Not solely foreign contention; no CAS/immediate-readback trace proves why it happened. |

The registration's 112 seconds is a lower-bound observation in one selected command, not its final
duration, sample mean or an estimate of every dispatch. The final #39 status was Running/consistent.
The durable registration checkpoint records the requested action, not the queue-step payload.
Sanitized evidence omits login, host, PID, unique holder ID, start tokens and raw transcripts;
only equality of the observed holder identities is material.

The supplied command evidence also connects the #39 amendment/approval refusals to the earlier #30
amendment's holder A. That #30 command itself reported its own holder A, whereas #39 amendment B and
approval C reported **a different invocation** A. This is a second recorded own-holder case plus two
foreign-holder waits, not four self-lockouts. These are selected observations, not prevalence statistics.

At 16:54:15Z the registration's process E had elapsed 01:08, was sleeping in `hrtimer_nanosleep`,
and had no immediate child; the observed lease named E and displayed expiry 17:08:36.86Z. At 16:54:59Z
it had elapsed 01:52 in the same wait channel. That is consistent with polling sleep, but one process
snapshot cannot distinguish every sleep cause or attribute the preceding API time. Its observed lease
commit date 16:53:37Z is not a timestamp of successful acquisition acceptance by the Python context.

After E returned, #42's ordinary approval still reported E at approximately 17:06Z. At 17:08:16Z
E was absent and a separate ref snapshot still showed the earlier commit. The Assistant also reported
#42 reservation doing partial cancellation/release work around 17:07-17:08Z, **before that displayed
expiry**, and registration succeeding after it around 17:09Z. The pre-expiry work and observed ref
are not a complete ordered trace; ownership at the work boundary is unknown. This counter-observation
prevents claiming the displayed E ref continuously excluded every queue step until expiry. It could
require timestamp/read-consistency clarification, not a bypass or a new live experiment. We retain it
unresolved rather than forcing every observation into the synthetic stale-readback explanation.

The reservation was observed still running at 75 seconds. A UI background timer also showed 5m43s,
but its command/timer correlation was not established, so it is not used as an end-to-end measurement.

The [unproven-hypothesis clarification](https://github.com/agdelarue/splice/issues/42#issuecomment-7524415448)
explicitly calls for distinguishing a real CAS loss from successful CAS/stale immediate readback.
It authorizes neither a live-ref consistency probe nor a remedy.

Related records are **not a common-cause proof**:

- [#32 closure learning](https://github.com/agdelarue/splice/issues/32): a holder was absent when inspected;
  its lease expired at 16:19:44Z, and a later supported watch completed PR #36. This supports expiry recovery,
  not whether that holder crashed, self-locked or failed cleanup.
- [#33 closure learning](https://github.com/agdelarue/splice/issues/33): interrupted slot/ready writes,
  readback refusal, and a later reported rate-limit wait. These are separate recorded mechanisms,
  not evidence of #39's API response, rate limiting or lease cause.
- [#34 closure learning](https://github.com/agdelarue/splice/issues/34): three unavailable queue steps
  and a pending slot on a draft, later completed. The holder's reason for ending was explicitly unknown.
  Do not convert an absent process into a proven crash or missing-finally diagnosis.

## Deterministic results

Retained full sanitized traces: [installed-results.json](installed-results.json) and
[kit-results.json](kit-results.json). Both report **16 passed, 0 failed** with matching results.
`before_action_s` ends after the queue attempt/cleanup and excludes the action. Record write/readback
adds exactly 24 injected seconds in every lifecycle case.

| Synthetic case (one per engine unless stated) | Before action, seconds | Acquisition / cleanup | Interpretation |
|---|---:|---|---|
| Absent lease, immediate matching readback | 0 | Entered, released once | Normal acquisition control. |
| Expired lease, immediate matching readback | 0 | Entered, released once | Expiry takeover control. |
| Live foreign lease | 120 | Not entered; no release attempted | Intended contention wait; action still succeeds. |
| Real CAS loss to another holder | 120 | Not entered; no release attempted | Readback correctly identifies foreign ownership. |
| CAS installs ours, immediate readback stale (absent and expired initial ref: two cases) | 120 | Not entered; no release attempted; own live lease remains | Self-lockout reproduces. A subsequent invocation is blocked before expiry; takeover at virtual second 900 succeeds and releases. |
| Mutation response unavailable after commit, immediate readback matching | 0 | Entered, released once | Mutation response failure alone does not reproduce self-lockout; readback is decisive. |
| CAS installs ours, immediate readback raises unavailable | 0 | Not entered; no release attempted; own lease remains | Different uncertainty path: immediate unavailability, not a 120-second self-held refusal. |
| Foreign live lease; each REST read costs 7 seconds | 128 | Not entered; no release attempted | The deadline is checked after reads; not a hard wall-clock cap. |
| Acquired, queue work costs 7 seconds | 7 | Entered, released once | Post-acquisition work delays the action without contention. |
| Acquired, queue work costs 7 seconds then raises unavailable | 7 | Entered, released once | Existing `finally` works; queue failure still permits action. |
| Held lease before amend / reserve / register / Lead pause (four cases) | 120 each | Not entered; no release attempted | Representative real actions pass after the same foreign-lease refusal. |
| Synthetic HTTP 429 then 200, Retry-After 17 | 17 API wait, separate transport case | Not a lease case | Real API loop retries; emits stderr diagnostic. No production rate limit inferred. |

For the self-lockout cases, the first lifecycle invocation finishes at virtual second 144.
The lease installed at second 0 expires at second 900, so **756 seconds remain** in this fixture.
This arithmetic is not a claim that every affected command blocks the factory for a further 15 minutes.
Lease creation I/O, other elapsed work, takeover and renewal can change the remaining interval.

The slow-read 128-second trace consists of seven two-read lease observations (14 seconds each)
and six 5-second sleeps: `7 * 14 + 6 * 5 = 128`. An HTTP subprocess is individually limited to
30 seconds, but the client retry loop can span multiple subprocesses and sleeps. There is no
justified overall live latency bound derivable by adding 120 and one API timeout.

## Classification and smallest next work

These are evidence-backed classifications and bounded candidates, **not selected implementations**.

| Finding | Classification against existing authority | Smallest justified follow-on / unresolved check |
|---|---|---|
| Own-holder readback is treated as foreign after uncertain acquisition | Reproduced implementation defect in acquisition/readback lifecycle (QUEUE-LEASE-1/2, QUEUE-STEP-1); not a reason to change wait/expiry policy | An `afk-fix` can cover ownership-confirmed acquisition and cleanup with regressions for stale absent/expired readback, genuine CAS loss and another holder's lease. Preserve CAS, unique-invocation ownership evidence and foreign-holder safety. The exact reconciliation technique remains unselected; no broad retry or force-delete fix is justified. |
| Immediate readback error after a committed CAS leaves acquisition uncertain | Reproduced related failure path, but different from the selected self-held timeout | Include this case when scoping ownership reconciliation; never release an unproven foreign lease. If the desired behavior cannot be derived from existing requirements, obtain spec-first approval rather than invent a fallback. |
| Reads cross the documented wait bound | Confirmed implementation/documentation discrepancy against QUEUE-LEASE-1's literal "at most" bound | Before implementing, decide whether the existing limit covers active requests/rate-limit waits or only contention polling. A hard end-to-end deadline versus a polling budget has different behavior; resolve that boundary spec-first. Do not silently enlarge the bound. |
| Long action latency when queue work really runs | Required ordering under CLI-RESULT-4, not by itself a defect | If the human wants a nonblocking Assistant action, skipping/reordering queue work changes approved behavior and requires spec-first work. No such policy is selected here. |
| Silence while waiting, unclear expiry/stage in final refusal | Current single-final-JSON behavior; no inspected requirement mandates ordinary progress output | Stage/progress diagnostics or exposing expiry are policy/interface improvements requiring specified output semantics; not proof that the lease algorithm failed. No new fields/statuses are introduced here. |
| Production stale-ref cause | Unknown; synthetic possibility plus matching symptom is insufficient | The smallest missing evidence is the same invocation's CAS expected/new SHA, mutation outcome and timestamped immediate/subsequent ref readbacks. First use existing sanitized traces if retained. An instrumented disposable GitHub ref probe is a **live write**, requiring separate authorization, and cannot prove an old command's response retroactively. Never experiment on the queue ref. |
| Queue work apparently preceding an observed holder's expiry | Unresolved ordering/read-consistency evidence, not proof of overlapping steps | Correlate existing command start/end and lease read/mutation timestamps at the actual queue-work entry. If unavailable, record the limit; do not infer overlap, stale reads or successful takeover solely from separate snapshots. |
| Failed cleanup, dead holder, rate limit, API bottleneck as #39 cause | Not established by selected evidence | Require a captured release attempt/readback, process-exit evidence, rate-limit response/diagnostic, or stage/API timings respectively. Do not merge these explanations or prescribe larger retries/timeouts. |

The existing suite covers atomic-ref success/loss and lease serialization separately
(`tests/delivery/test_spec_in_repo.py` and `tests/delivery/test_local_queue.py`), but those selected
fixtures do not connect successful CAS, stale first readback and subsequent own-holder acquisition.
The research reproduction connects that boundary without changing or weakening any production oracle.

## Reproduction and validation

From the repository root, no GitHub credentials or access are needed for the experiments:

```sh
python3 research/2026-12-08-lifecycle-command-latency/diagnose.py --engine installed --output /tmp/splice-42-installed.json
python3 research/2026-12-08-lifecycle-command-latency/diagnose.py --engine kit --output /tmp/splice-42-kit.json
```

Both commands passed: 16 cases each, zero failures. The simulated rate-limit diagnostic on stderr is
expected; no real rate limit occurred. Omitting `--output` prints the same JSON without saving a file.
Never use `python -O`, which would disable the harness assertions.

Delivery validation additionally requires the exact-contract spec check, `splice.py plan` and its
required commands, `make check`, and an independent read-only review against AC1. Their final exact-head
results are recorded in the issue's proof rather than presented here as already-run checks.

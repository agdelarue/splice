# Errors that a final green checkpoint hides

[Patterns](patterns.csv) gives denominator, failed envelopes, cumulative failed milliseconds, later
success count, repeats, empty and diagnostic hits and failed queue steps for **every** operation.
[Exceptions](exceptions.csv) retains individual failures, signals and repeats. `next_same_op_success_ms`
is start to next successful envelope's completion in the same stream, issue bucket and operation;
not necessarily the same inputs, a successful transition, or causal recovery. Blank means not seen.
`repeat_ms` is start spacing of identical arguments in the stream, not proof the repeat was avoidable.
Read [calls](calls.csv) for component hints and parallelism. Shell component splitting is lexical,
not a shell interpreter; `?` masks unrecognized words. A command appearing in a script or example
may not have run. Leading operation owns the envelope; no double charging children.

17,485 tool rows = 16,921 classified completions + 559 pending observations + 3 unfinished + 2 unknown.
409 failures (312 nonzero shell exits plus 97 other tool failures), 333 with later same-operation success.
Gross failed time 46,505.574 s, **41,765.435** a single failed human form in #342. Remaining 4,740.139 s
is exposure, not recoverable time: it includes expected negative tests, overlap and delayed reads.
The 1,721 SPLICE-like completions include 48 failures (1,324.992 s, 40 later same-operation successes).
1,664 exact repeats across all classified completions. No assumption that repeated reads see unchanged state.

## Attribution and recovery

| Pattern | Evidence | Interpretation, next safe action |
|---|---|---|
| Hidden queue failure | 32/1,134 matching successes: 9 start, 5 queue, 4 proof, 4 pause, 3 report, 2 watch, 2 close, 2 dispatch, 1 approve. Just one in the 458 current-era successes. | Weak combined signal, not a failed outer action. Separate step from requested result; inspect next fresh status, not a blind replay. No per-step duration inside these envelopes. |
| Invalid learnings | 7/59 close, 127.810 s, all with later success. Includes twice on #277 and #352's first attempt. | Schema/tool feedback arrives after expensive prefix. Validate required category, owner and single-line payload locally; still revalidate against current authority before publication. |
| Publication and answer checks | 3/34 report, 47.148 s, unsafe content; 3/33 resume, 153.040 s, missing answer. All have later successes. | Expected safeguards. Summarize instead of copying, attest actual notification, record answer before resume. Historical guidance differences not necessarily agent error today. |
| Contract/proof | 3/60 file invalid, 83.589 s; 2/60 proof failures, 58.914 s (#125 requirement and #338 budget); specs 11/225, 38.901 s. | Check title/body/Kind, base IDs and spend first. Never weaken tests, substitute a review or treat a budget stop as transient. |
| State / infrastructure | Watch 5/57, 642.492 s (four unavailable #52; #85 illegal transition); #133 queue unavailable 25.349 s, #245 approval 55.835 s. | Check lane, remaining effects and exact run/ref. Coordinate missing shared ref, don't manufacture it. Availability alone cannot identify contention, permission, rate limit or stale read. |
| Repeated discovery | 244 successful matching Assistant status repeats, 4,283.177 s gross including delayed reads. 132 repeated Lead skill loads, no failed loads. | Per-turn and reload rules mandate work. Cache neither authority nor model access across turns. Optimize the calls, not compliance. |
| Local tools/tests | Direct pytest 3/3 missing (62 ms), uv 61/253 failed (449.864 s), make 12/71 (1,113.291 s), patch 10/834 (288 ms). | Existing project runner not always discovered; read Makefile first. Red-before-green can be deliberate. For unknown failures check the failing selector, revision and first failing step before retry. |
| Host/external | Session creation 7/67 (1.993 s), canvas 3/3 (45 ms), web fetch 22/298 (23.769 s), agent messaging via write_agent 12/30 (151 ms). | Receipts don't show work completed. Verify session existence before re-creation, exact provider and capability before launch, same-task validity before messaging. No attribution to a model or permissions without evidence. |
| Residual | Unknown-first-token 51/723 failed (1,776.178 s); all remaining families in patterns, including CLI reads, search, Git and UI. | Unattributed is not an external outage. Smallest check: instrument a disposable equivalent with per-child exit, endpoint family and monotonic start/end, no arguments or payloads. |

Empty-array line in 314 successful envelopes, including 208 `gh.api.?` and three `gh.pr.list`.
An empty successful alert query may be the desired result. Nine successful envelopes contain a syntax
marker, 20 an error prefix, 55 a failed-test marker, 33 a network marker, 22 a missing-resource marker;
these overlap and include displayed sources. Do not convert substring hits into failure rates. Shell
exit and structured nested refusals outrank text. Per-command pipe status, suppressed stderr, old
offloaded results and underlying retry counts are not generally recoverable.

## Submission check: branch `345` is not PR #345

Among 120 `gh pr view`-led completions, 25 failed (10.720 s). **19** used the issue number as PR
selector and explicitly failed resolution (7.450 s), five implicit/ref probes reported absence
(3.199 s), one other failed. Five more issue-number probes had **successful** envelopes: #340,
#350 and #352 still show unresolved GraphQL; #23 and #344 suppressed diagnostics with a list fallback
so the nested exit is unknown. Across these 24 issue-selector probes 11.411 s elapsed gross, not
including subsequent reasoning. Don't count a Python inspection of a command as another PR request.
No unknown-field marker established a historical field failure. A missing lookup is not proof that
queue failed. `lifecycle.queue` already has the PR and status exposes its identity; the Lead guidance
doesn't give a concrete post-submission selector recipe. That's a discoverability and tooling gap.

Read-only controls, `gh` 2.108.0, repository `agdelarue/splice` explicitly selected:

* `gh pr view --head 345` rejects the flag; `gh pr view --json notAField` rejects the field.
  `gh pr view 345 --json number,headRefName,headRefOid,state` is valid syntax but cannot resolve
  that pull request. `gh pr list --state all --head 345` finds #347. The same list on
  `splice-356-synthetic-no-such-head` returned `[]`. That demonstrates an empty result at read time,
  not global absence during an earlier write.
* `gh pr view 347 --json number,headRefName,headRefOid,baseRefName,state,isDraft,closingIssuesReferences`
  returned branch `345`, `992c60836a495e497dab1b446754764a03f71a34`, base main, merged,
  not draft, closing #345. It's the bound historical PR but **not** a current draft. `gh pr view`
  without selector depends on current branch/upstream and repository context; the local branch differs
  from the numbered remote branch. Never substitute the local name, a bare issue number or first hit.
* Prefer returned binding and verified remote SHA. If a lookup is required, enumerate the exact
  owner/head across states and pages, inspect actual PR number, same-repository head (check fork
  identity too), base, closing set, SHA and state expected **for that phase**. No duplicates. Incomplete,
  wrong or stale observations require a fresh authoritative read, not another creation. `probe.py`
  `selectors` exercises the simplified predicate, including missing fields, empty complete vs incomplete,
  stale bound absence, ambiguity, issue-as-PR and each identity mismatch. It isn't a new production verifier.

`uv run --with pytest --with pyyaml pytest tests/delivery/test_local_queue.py tests/delivery/test_lifecycle_commands.py -k 'lease or readback or lagging or queue_step or queued_remote_branch or unavailable_queue or branch_pr or status_never'`
passed 50 tests (152 deselected) against the study kit. These cover failure independence, uncertain
lease acquisition, release, stale reads and branch context; not every historical error is reproducible.

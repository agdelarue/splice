---
type: technical-spec
domain: factory
summary: "The single CI lane run by the local queue step, and the full runs, preview tags and promotion on the default branch."
implements: ["CI-LANE-1", "CI-LANE-2", "CI-LANE-3", "CI-LANE-4", "CI-LANE-5", "CI-LANE-6", "CI-LANE-7", "CI-LANE-8", "CI-FULL-1", "CI-FULL-3", "CI-FULL-4", "CI-BLESS-1", "CI-BLESS-2", "CI-FAIL-1", "LIFE-PROOF-3", "LIFE-PROOF-4", "LIFE-PROOF-5", "LIFE-PROOF-6", "LIFE-PR-1", "LIFE-PR-2", "LIFE-PAUSE-2"]
depends_on: ["docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/lifecycle.md", "docs/technical-specs/factory/delivery-records.md", "docs/technical-specs/factory/reusable-workflows.md"]
---

# CI queue

Leads implement and prove in parallel; only one PR runs CI at a time. The lane is code, the queue step, run in-process
by the role CLIs on the workstation with the human's authenticated `gh`: after the required checks, ordinary mutating
commands run one step before their own action, while `lead watch` repeats steps. No workflow, timer, daemon or agent
procedure runs it, and it uses no app or Project token. One step runs at a time per repository, under a lease held
on GitHub, so Leads on different worktrees and machines never interleave steps. A step reconciles GitHub state, settles partial writes and
unauthorized queue artifacts, merges or releases the PR holding the CI slot, then promotes the next eligible PR into
an empty slot. It never waits on a Lead and never polls CI to completion; a still-running authorized run occupies the
slot until a later step.

A step reports `{"schema": 1, "ok", "command": "queue-step", "state", "main", "actions"}` with `state` `idle`, `ci`,
`frozen` or `cancelling`, plus `holder` (`{pr, run}`), `waiting` or `freeze` when they apply; a refused or
unavailable step reports `ok` false with its refusal.

Full runs validate the default branch head separately, take no queue turn and never wait for PRs.

For planned `hitl-explore` publication, EXI-OUT-7 and EXI-OUT-8 in
[Exploration interfaces](exploration.md) override automatic head replacement in QUEUE-PROMOTE-1
and QUEUE-SETTLE-3. Stale confirmation at any stage, including QUEUE-PREMERGE-1, requires
release, not a new stamp, another run or a wait for review in the slot.

## Pull request body
Status: implemented

### QUEUE-BODY-1: Lead-authored body input

WHEN a Lead supplies `queue --body-file FILE`, the CLI SHALL read the UTF-8 body verbatim for a newly created pull request, refusing unreadable or empty input with `invalid-pr`.

The Lead inspects the repository's pull request template and fills it from the diff and passing validation.
Templates are Markdown files named `pull_request_template.md` (case-insensitive) in the repository root,
`.github/` or `docs/`, or Markdown files in their `PULL_REQUEST_TEMPLATE/` directories.
A template requires an authored body before the first push; without a template, an omitted body defaults to
`Closes #N` followed by a newline. Existing pull requests retain their descriptions.
GitHub readback verifies that the created draft closes only the assigned issue before any queue checkpoint or stamp;
an invalid closing reference is `invalid-pr`.

#### Scenario: authored body reaches creation

Given a template and a UTF-8 body file containing its filled sections and `Closes #N`,
When the Lead queues the proven delivery with that file,
Then the created draft has that exact body and closes only issue N.

#### Scenario: unreadable or empty body

Given a proven delivery and a missing, invalid UTF-8 or whitespace-only body file,
When the Lead queues with that file,
Then the CLI refuses with `invalid-pr` and does not push or create a pull request.

## Queue step
Status: implemented

The lease is the ref `refs/splice/queue-lease`, pointing to a commit whose message is the JSON
`{"holder": "<lease ID>", "expires": <epoch seconds>}`, the lease ID being fresh for each step and recorded in this
clone's private local state ([Private state and publication checks](private-state.md#identifiers-and-private-references)),
with no login, host or process identifier. A step takes the lease when the ref is absent or
expired, renews it every 300 seconds while the step runs, and deletes it when done. A lease expires 900 seconds after it is
taken or last renewed, so a holder that died never blocks
the queue; a step that cannot take the lease within 120 seconds, polling every 5 seconds, is `state-unavailable` and
the next command retries it. Both are design bounds, not measured step durations: the expiry only has to outlast a
step, and the wait only bounds how long a command blocks before reporting. GitHub's REST ref update is not a
compare and swap (a non-fast-forward update with `force` false was accepted on a custom ref in a live probe), so
the lease moves only through the GraphQL `updateRefs` mutation, whose `beforeOid` makes creating over an existing ref
or swapping from a stale commit fail.

### QUEUE-STEP-1: One step at a time per repository

WHEN a queue step runs, it SHALL hold the repository's queue lease on GitHub, the ref `refs/splice/queue-lease`, from before it reads GitHub state until its writes are read back, and release it afterwards.

#### Scenario: two Leads on two machines

Given two Leads on different workstations running `queue` at the same moment,
When both commands run their queue step,
Then the second step starts only after the first released the lease, and at most one PR is promoted.

### QUEUE-LEASE-1: Expired leases are taken over

WHEN a queue step finds the lease absent or past its expiry, it SHALL take it over, waiting for a live lease at most the wait bound before reporting the step unavailable.

#### Scenario: holder died

Given a lease whose holder's process died and whose expiry has passed,
When a Lead runs `queue`,
Then its step takes the lease and runs.

#### Scenario: live holder

Given a lease held by a running step that does not release it within the wait bound,
When another Lead runs `queue`,
Then its step reports `state-unavailable` naming the holder, and the next command retries the queue step.

### QUEUE-LEASE-2: Take and release compare and swap

WHEN a queue step takes or releases the lease, it SHALL move the ref only from the lease commit it read, through GitHub's GraphQL `updateRefs` with that commit as `beforeOid`, and decide the outcome by reading the ref back.

#### Scenario: two takers

Given an expired lease read by two queue steps at the same moment,
When both try to take it,
Then exactly one holds the lease and the other waits.

#### Scenario: late release

Given a step whose lease expired and was taken over by another step,
When the first step releases its lease,
Then the release fails to move the ref and the other step still holds the lease.

### QUEUE-LEASE-3: A held lease is renewed

WHILE a queue step holds the lease, it SHALL renew it by the same compare and swap every third of the lease's life,
moving its expiry a full lease ahead, and stop renewing once another step holds the ref.

#### Scenario: slow step

Given a queue step still running 14 minutes after taking a 15-minute lease,
When another Lead runs `queue`,
Then the lease has been renewed, so the second step waits instead of taking it over.

### QUEUE-STEP-2: Step context

IF the queue step runs outside a registered checkout of the configured repository, or with `gh` authenticated as a
login outside the trusted authors, THEN it SHALL refuse `wrong-context` before reading queue state.

#### Scenario: untrusted login

Given `gh` authenticated as `bot` and trusted authors `["acme"]`,
When a Lead runs `queue`,
Then `queue_step` reports `wrong-context` naming the trusted authors.

## Lease acquisition diagnostics
Status: implemented

### QUEUE-LEASE-4: Acquisition timeout reports the last observation

WHEN queue lease acquisition reaches the wait bound, the queue step SHALL report only the final lease observation: a live holder with its observed expiry, or unconfirmed acquisition with no observed live holder, without attributing an unobserved cause.

The refusal remains retryable `state-unavailable`, with the next command retrying the queue step.
Diagnostics use the existing reads only; an expired last observation may name its holder and expiry without
claiming it is live.

#### Scenario: no lease observed

Given the final acquisition read, swap readback and confirming read observe no lease,
When acquisition reaches the wait bound,
Then the refusal reports unconfirmed acquisition and no observed lease, not contention or its cause.

#### Scenario: expired lease observed

Given acquisition remains unconfirmed and the final read observes an expired lease,
When acquisition reaches the wait bound,
Then the refusal reports no observed live holder and the last observed holder and expiry without claiming ownership.

#### Scenario: live holder observed

Given the final read observes a live lease belonging to another invocation,
When acquisition reaches the wait bound,
Then the refusal names that holder and its observed expiry.

## Slot and entries
Status: implemented

### QUEUE-SLOT-1: One PR in CI

The queue step SHALL let at most one non-draft PR hold a pending `<prefix>/slot` status, and when it finds several,
return every one of them to a waiting stamped draft before promoting anything.

#### Scenario: two reservations found

Given two non-draft PRs each with a pending slot status,
When a queue step runs,
Then both are drafted with their slot status set to success, and at most one is promoted again.

### QUEUE-SLOT-2: Only stamped work waits

WHEN a queue step finds a queue label, a non-draft state or a success queue status on a PR whose issue is not in
Merging with a queue entry, and no `queue` command of that issue is still writing, it SHALL revoke them: queue status
`failure`, label removed, PR drafted, lane unchanged.

#### Scenario: hand-added label

Given a person adds the queue label to an unproven draft PR,
When the next queue step runs,
Then the label is removed and no CI run starts.

### QUEUE-SLOT-3: Unauthorized runs cancelled

WHEN a queue step finishes settling, it SHALL cancel every unfinished PR CI run other than the slot holder's runs on
its current head, and report state `cancelling` without promoting until GitHub shows them all terminal.

#### Scenario: run on a stale head

Given an unfinished PR CI run for a PR that is no longer the holder,
When a queue step runs,
Then the run is cancelled and nothing is promoted until it is terminal.

## Promotion order
Status: implemented

### QUEUE-ORDER-1: Failure fixes first

WHEN the queue step selects the next PR, it SHALL select a PR closing an open full-run failure issue before any other
eligible PR.

#### Scenario: fix behind older work

Given an older eligible ordinary PR and a newer eligible PR closing the open `ci-full-failure` issue,
When a queue step promotes,
Then the failure-fix PR is promoted.

### QUEUE-ORDER-2: Oldest first-opened

WHEN the queue step selects among eligible PRs of the same class, it SHALL promote the PR created first, the lower PR
number breaking a tie, so that a PR requeued after rework keeps its original age.

#### Scenario: requeued PR keeps its place

Given PR 10 released for rework and queued again after PR 12 was queued,
When the slot frees,
Then PR 10 is promoted before PR 12.

### QUEUE-ORDER-3: Eligible entries

The queue step SHALL treat as eligible only a draft PR carrying the queue label whose issue is in Merging with an
authorized current-head stamp, the acknowledged contract it was queued under, and no pause request.

#### Scenario: Lead in rework

Given PR 10 released to Working whose Lead is offline, and an eligible PR 11,
When a queue step runs,
Then PR 11 is promoted without waiting for PR 10's Lead.

### QUEUE-OWN-1: Only the Lead's own pull request is queued

WHEN `queue` stamps and enters a pull request, the system SHALL take only the open pull request in this repository whose head is the Lead's own branch (`<owner>:<branch>`), so an outside contributor's pull request is never queued directly and a Lead adopts its changes on the Lead's branch instead.

#### Scenario: pull request from a fork

Given a contract whose fix arrived as a pull request from a contributor's fork,
When the Lead runs `queue`,
Then only the pull request from the Lead's branch in this repository, holding the adopted commits, is stamped and entered.

### QUEUE-FREEZE-1: Broken default branch

The queue step SHALL hold a merge freeze while an open full-run failure issue exists and the two most recent counted
automatic full runs both failed, the latest finishing after that issue was opened, where dispatched, skipped and
cancelled runs and successful runs that validated nothing are not counted.

#### Scenario: second failure freezes

Given an open failure issue filed after one failed automatic full run,
When a second automatic full run fails,
Then the freeze holds, naming that issue.

### QUEUE-FREEZE-2: Fixes pass a freeze

WHILE a merge freeze holds, the queue step SHALL promote only PRs closing an open full-run failure issue, reporting
state `frozen` with the freezing issue when ordinary PRs wait.

#### Scenario: ordinary work waits

Given a merge freeze and a queued ordinary PR,
When a queue step runs with the slot free,
Then the PR stays a waiting draft and the step reports `frozen`.

## Promotion and settlement
Status: implemented

### QUEUE-PROMOTE-1: Promotion

WHEN the queue step promotes a PR, it SHALL merge the current default branch into the PR's head through GitHub when
it is behind, verify the new head carries the proof, stamp it, set its slot status pending and mark it ready for
review, which starts its CI.

#### Scenario: conflict at promotion

Given a waiting PR whose diff conflicts with the default branch,
When it is promoted,
Then it is released with `merge-conflict` and the next eligible PR is promoted in the same step.

### QUEUE-SETTLE-1: Holder's run

WHILE the slot holder's authorized run (the newest PR CI run of the configured workflow for its exact head created at
or after its slot reservation) is absent or unfinished, the queue step SHALL keep the slot reserved and promote
nothing else.

#### Scenario: run not yet created

Given a holder marked ready a moment ago with no CI run yet,
When a queue step runs,
Then the holder keeps the slot and the step reports state `ci`.

### QUEUE-SETTLE-2: Failed run releases

IF the holder's run concludes other than success, or its CI gate job did not succeed, and no runner outage explains a
cancellation, THEN the queue step SHALL release the PR with `ci-not-passed` and promote the next eligible PR.

#### Scenario: red run

Given a holder whose run failed,
When a queue step runs,
Then the PR is a draft in Working with a release record citing the run, and the next PR is promoted.

### QUEUE-SETTLE-3: Default branch moved

WHEN the holder's run passed on a base other than the current default branch head, the queue step SHALL draft the PR,
merge the default branch into it, reserve the slot for the new head and mark it ready again, without local
re-testing.

#### Scenario: another merge landed

Given a holder whose green run tested base `B1` while the default branch is now `B2`,
When a queue step runs,
Then the PR head becomes a clean merge with `B2` and a new run starts on it.

### QUEUE-PREMERGE-1: Premerge

WHEN the holder's run passed on the current base, the queue step SHALL refuse the merge with `wrong-head-branch` when
the head branch is not the issue number, `ci-not-passed` when the run title is not exactly `#<issue> · PR <pr> ·
<head>/<base>` for this issue, PR, head and current base, `revision-mismatch` when the contract changed since
queueing, and `proof-stale` when the current proof does not carry to the head.

#### Scenario: contract amended in CI

Given a holder whose contract revision changed after `queue`,
When its run passes,
Then the premerge status is `failure` and the PR is released with `revision-mismatch`.

### QUEUE-MERGE-1: Merge and acceptance

WHEN premerge accepts the holder, the queue step SHALL set the premerge status, release instead if a pause request
appeared, squash-merge the exact head, verify the merge commit integrates it, then record the acceptance, remove the
queue label, set Done, close the issue as completed and free the slot.

#### Scenario: green holder

Given a holder whose run passed with every premerge check,
When a queue step runs,
Then the PR is merged, the issue is closed in Done with an acceptance record, and the next PR is promoted.

### QUEUE-MERGE-2: Post-merge identity

WHEN the queue step finalizes a merged PR, it SHALL identify the delivered head only by the PR's head SHA from GitHub,
fetched from `refs/pull/<number>/head`, and the merge commit verified on the default branch against that head, never
by the PR's head branch, so a delivery finishes whether or not GitHub deleted that branch at merge.

Before the merge the head check keeps its meaning: a head that is no longer the queued, stamped head is refused.
Repositories with GitHub's "Automatically delete head branches" on lose the head branch at merge; GitHub keeps
`refs/pull/<number>/head`. A delivery left in phase `finalizing` by an earlier release finishes on the next queue step
from these identities, writing its missing records.

#### Scenario: head branch deleted at merge

Given a repository that deletes head branches at merge and a holder whose run passed with every premerge check,
When a queue step merges it,
Then the issue is closed in Done with an acceptance record citing the merged head and merge commit.

#### Scenario: delivery stuck in finalizing

Given a merged PR whose head branch was deleted at merge and whose issue is still in Merging, phase `finalizing`,
without an acceptance record,
When the next queue step runs,
Then it writes the acceptance record and closes the issue in Done.

#### Scenario: head moved before merge

Given a queued PR whose head branch received a commit its proof does not cover,
When a queue step runs,
Then the PR is not merged and is released with `stamp-invalid`.

### QUEUE-HOLD-1: Preserve authorized checks before release

WHILE a delivery hold request is pending, the queue step SHALL block promotion and merge of that entry, deferring its ordinary `pause-requested` release until any authorized current-head checks finish without cancelling them for the hold.

This takes precedence over normal settlement, including retry, base refresh and release for a failed run.
The queue still enforces slot ownership and cancels unauthorized runs. An ordinary direct-human pause
without a hold retains immediate release.

#### Scenario: active check finishes green under hold

Given a hold arrives while the current head owns the slot,
When the queue observes a running check and later its success,
Then it keeps the slot while running, rechecks the request before merge and releases to draft and Input needed with evidence intact, freeing the slot without accepting the head.

#### Scenario: waiting entry held before promotion

Given a queued draft with no run,
When the queue observes the hold,
Then it releases the entry to Input needed without starting CI or impeding the next eligible entry.

### QUEUE-RELEASE-1: Release sequence

WHEN the queue step releases a PR, it SHALL, in order, set the queue status to `failure`, cancel the PR's unfinished
runs and confirm them terminal, draft the PR, remove the queue label, write a release record with the refusal code,
set Working, free a held slot, and then set Input needed when a pause was requested in Merging.

#### Scenario: pause requested in CI

Given a Lead paused while its PR held the slot,
When the next queue step runs,
Then the PR is released with `pause-requested`, the issue ends in Input needed, and the next PR is promoted.

The lifecycle CLI offers `Merging #N <title>` when the Lead's `queue` enters Merging and
`Working #N <title>` when that Lead observes a release ending in Working, as defined in
[Delivery lifecycle](../../product-specs/factory/lifecycle.md#proof-and-queue).
A release that applies a direct-human pause keeps the Input-needed-at-report rule. For a delivery hold the
owner gets the Input needed rename on observing application, without a report.
These host actions do not alter the queue's lane transitions, ownership or promotion order.

## Runner outage
Status: implemented

### QUEUE-OUTAGE-1: Outage keeps the slot

IF the holder's run was cancelled with every cancelled job unclaimed by any runner, no online runner covers their
labels, and registered self-hosted runners cover some of them, THEN the queue step SHALL keep the slot, rerun the same
run, comment once per cancelled attempt on the open `ci-runner-failure` issue (or open one), and report `waiting`
`{"code": "ci-host-offline", "labels", "since", "run"}`.

#### Scenario: runner host down

Given a holder whose jobs wait for label `vm` while the only `vm` runner is offline and the run gets cancelled,
When a queue step runs,
Then the run is rerun, the PR keeps the slot, and `status` reports `ci-host-offline` for label `vm`.

#### Scenario: GitHub-hosted cancellation

Given a holder whose cancelled jobs use `ubuntu-latest`, which no registered runner covers,
When a queue step runs,
Then the PR is released with `ci-not-passed`.

## Watch and publication
Status: implemented

### QUEUE-WATCH-1: Watch

WHEN a Lead runs `watch` in Merging with private-state safety, exact ownership and trusted step context established, it SHALL run queue steps, waiting between them on the holder's exact run with a
poll every 30 seconds for at most 300 seconds (one poll when there is no run), until its issue leaves Merging, a
freeze holds it, the host-offline wait holds its PR, a step refuses, or three consecutive steps are unavailable.

#### Scenario: merged while watching

Given a Lead watching its PR in CI,
When its run passes and a step merges it,
Then `watch` returns state `Done` with the number of steps it ran.

### QUEUE-WATCH-2: Stop before the first lease attempt

IF the initial private-state check fails (PSTATE-STORE-4 or PSTATE-STORE-7), THEN `watch` SHALL refuse the invocation with `private-state-unavailable` before attempting the queue lease, running any queue step or writing to GitHub, never falling back to observation.

#### Scenario: failed cleanup with another PR first

Given a trusted Lead with valid exact ownership in Merging and another PR first and ready to merge,
When `watch` cannot delete obsolete private entries,
Then it refuses with `private-state-unavailable` with no lock attempt, queue step or public write for either PR.

#### Scenario: removal cannot be verified

Given deletion appeared to succeed,
When `watch` cannot verify the cleaned store by readback,
Then it refuses with `private-state-unavailable` before attempting the lease or advancing the queue.

### QUEUE-WATCH-3: Authority without optional data

WHEN private-state checks succeed, `watch` SHALL require the bound Lead's exact match under PSTATE-STORE-3 or the exact legacy worktree and branch under PRIV-COMPAT-2 and the trusted context of QUEUE-STEP-2, irrespective of missing archive routes or preview-only usage detail.

#### Scenario: optional aids absent

Given an authorized Lead in Merging with a verified assignment but no archive route or preview-only usage detail,
When `watch` can safely acquire its lease,
Then it runs a queue step even if another PR holds the slot.

#### Scenario: older delivery without a modern assignment

Given an earlier start checkpoint and a trusted Lead in Merging with no private store,
When the exact recorded legacy worktree and branch match locally and a new lease can be safely recorded and acquired,
Then `watch` runs a step as that owner, while the same branch in another worktree would be refused with `wrong-context`.

#### Scenario: untrusted watcher

Given matching ownership and safe private state but an authenticated login outside the trusted authors,
When `watch` reaches the step context check,
Then the step refuses with `wrong-context` before taking the lease or reading queue state.

### QUEUE-WATCH-4: Verified identity for each lease

WHEN `watch` starts each step, the step SHALL record and read back its own fresh private lease ID under PSTATE-STORE-2 and PRIV-ASSIGN-6 before attempting the lease, refusing with `private-state-unavailable` on failure without taking the lease or advancing the queue.

#### Scenario: second identity fails

Given a successful first step and the watched issue still in Merging,
When the next step cannot write or verify its fresh lease ID,
Then it refuses without reusing the first identity, taking the lock or making any further public write.

### QUEUE-PUSH-1: Publication waits for the pre-push hook

WHEN `queue` publishes a Lead's head, it SHALL push `HEAD` to the remote branch named exactly the issue number with
upstream tracking, waiting up to 30 minutes for the repository's pre-push hook, and continue only once the remote
branch holds that head.

#### Scenario: slow pre-push hook

Given a pre-push hook that runs for 90 seconds,
When the Lead runs `queue`,
Then the push completes, the remote branch holds the Lead's head, and a draft PR from it closes the issue.

## Full runs
Status: implemented

### QUEUE-FULL-1: Full-run selection

WHEN an automatic full run selects its candidate, it SHALL validate the pushed default branch head only if that is
still the head, no full run of that exact commit started validation, and no full run started validation within the
last `ci.fullRunIntervalHours` unless its configured version files declare one agreeing version newer than the
newest release; a dispatch validates its named default-branch commit.

The release-version check uses the same declaration rules as [CI and releases](../../product-specs/factory/ci-and-releases.md).
Release commits bypass only the interval, without runner waiting. Other commits, including those with no configured
version files or disagreeing or non-newer declarations, retain the interval throttle and best-effort coverage.

#### Scenario: release commit within the interval

Given the last full validation started within the interval and the newest release is `v0.25.0`,
When an untested current head declaring `1.0.0` in every configured version file is selected,
Then it is validated without waiting for a later push or scheduled tick.

#### Scenario: two quick merges

Given two non-release commits pushed to the default branch within the interval of the last validation,
When their full runs select,
Then neither validates, and a later push or hourly tick can validate the current head after the interval, best effort.

#### Scenario: non-release commit without a tick

Given a non-release head whose push run skipped validation within the interval,
When no later push or hourly tick occurs,
Then the head can remain unvalidated.

### QUEUE-FULL-2: Nothing to test is never green

IF a full run's selection yields no candidate, THEN the run SHALL cancel itself with a warning annotation naming the
reason, or, when it cannot, end with a warning annotation that it tested nothing and was not cancelled.

#### Scenario: superseded head

Given a full run for a commit that is no longer the default branch head,
When its select job runs,
Then the run is cancelled with the warning `Full CI cancelled; nothing tested`.

### QUEUE-FULL-3: Tested means validated

WHEN full-run selection decides whether a commit was already tested, or the merge freeze, preview tagging or promote
decides whether a run validated successfully, the system SHALL count only a run whose validation jobs started and
which was not cancelled.

#### Scenario: superseded run ignored

Given a full run for commit `A` that cancelled itself at selection,
When the next automatic run selects with `A` as the head,
Then `A` counts as untested.

### QUEUE-PREVIEW-1: Preview tags

WHEN an untargeted full run's CI gate passed on its exact commit with no failed or cancelled job, the system SHALL tag
that commit with a new annotated tag `v<next>-preview.<n>` recording the run, where `<next>` follows the newest
release by the bump recorded on it (minor when none, `v0.1.0` before any release), unless a preview already tags
that commit.

#### Scenario: second preview of a version

Given release `v1.3.0` promoted with bump `minor` and an existing `v1.4.0-preview.1`,
When a full run of a newer commit passes,
Then the commit is tagged `v1.4.0-preview.2`.

### QUEUE-BLESS-1: Promote a qualified preview

WHEN a preview is promoted, the system SHALL refuse unless its own recorded full run was untargeted, completed with
success, with exactly one successful CI gate and every validation job successful or skipped, naming the newest
qualifying preview, and otherwise tag the same commit `vX.Y.Z`, recording the bump later previews count toward, and
publish a GitHub Release, running no tests.

#### Scenario: promote a failed preview

Given `v1.4.0-preview.2` whose full run failed a full-only suite and a qualifying `v1.4.0-preview.1`,
When `v1.4.0-preview.2` is promoted,
Then promote refuses, naming `v1.4.0-preview.1`.

## Failure reporting
Status: implemented

### QUEUE-REPORT-1: A reporter that cannot report fails

IF the full-failure reporter cannot file the failure contract or comment on the open one, THEN `splice.py ci
full-failure` SHALL exit nonzero with an error annotation stating that the full run failed and was not reported, so
that its workflow run fails and never ends green.

#### Scenario: issue creation refused

Given a failed automatic full run and a job token GitHub refuses to create issues with,
When the reporter runs,
Then it exits nonzero with the annotation `Full CI run 7 failed and was not reported`, and the Report job fails.

#### Scenario: comment refused

Given an open failure contract for the newest preview and a job token GitHub refuses to comment with,
When the reporter runs,
Then it exits nonzero with the same annotation instead of reporting the failure as commented.

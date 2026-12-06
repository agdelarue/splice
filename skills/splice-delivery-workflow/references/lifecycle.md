# Delivery Lifecycle Reference

The lifecycle engine in `.github/splice/scripts/` enforces these rules; this page indexes them for runtime use.

## Lanes And Transitions

The six lanes of the GitHub Project Status field are the lifecycle. PR existence is not a lane.

| Transition | Command | Actor |
|---|---|---|
| Not ready → Ready | `approve` | Assistant |
| Ready → Ready (no prior approval, owner or reservation) | `approve` | Assistant |
| Ready → Running | `start --token T` (binds the Lead's worktree, acknowledges the revision) | Lead |
| Running → Merging | `queue` | Lead |
| Merging → Running | `release` | Queue step |
| Merging → Completed | `merge` | Queue step |
| Running → Completed | `complete` (evidence only) | Lead |
| Running → Needs input | `pause` | Lead |
| Needs input → Running | `resume` | Same Lead |
| Needs input or Ready (unstarted) → Not ready | `shelve` (voids reservation, token and approval) | Assistant |

No-transition commands: Assistant `validate` (writes nothing), `dispatch --assistant LINK` / `--lead LINK`, `amend`,
`ack --source EXPLANATION`; Lead `proof --results FILE`, `report --body FILE`, `close --learnings FILE --report
FILE` and `watch`; both `status`; queue step `promote`. `pause` in Merging records a request: the next queue step
releases the PR to Running, then applies Needs input. Contracts change only in Not ready or Needs input.

An issue closed as duplicate or not planned with no item in the delivery Project is `Closed, not delivered`: a
terminal state that allows only `status` and is never completion. Closed that way but still carrying a card outside
Completed, it is inconsistent with `undelivered-card`; the repair is removing the item from the Project.

## Reporting, Chat Names And Closure

Dispatch records the originating Assistant's chat (`dispatch --assistant LINK`); Leads report to it. Reports record
their content (`report --body FILE`, `resume --answer FILE`); sending the native message is the agent's job.

| Flag | Raised by | Cleared by |
|---|---|---|
| `pause-unreported` | A pause naming the recorded Assistant chat as next actor, including a pause request in Merging | Lead `report`, or a `resume --answer` |
| `completion-unreported` | Acceptance by merge or evidence-only `complete` | Lead `close`, or Assistant `ack --source` when the Lead cannot close |

Flags are reporting obligations, not lanes or errors; they never expire, change the queue or clear silently. The
cleanup sweep keeps a completed issue's worktree until its `close` or `ack` is recorded (`closure-pending`).

`final_action` in a result is a host action the agent performs, never claims without doing:

| Result | `final_action` |
|---|---|
| `start`, `resume` | `{"rename_chat": "Lead #N <title>"}` |
| `report` of a pause | `{"rename_chat": "INPUT #N <title>"}` |
| Completed, not closed | `close`: the command, a learnings template with its `categories`, and the report shape |
| `close` | `{"rename_chat": "DONE #N"}`, then `send_message` to the Assistant, last |
| Assistant `status`/`ack` after `close` or `ack` | `{"archive_chat": "<Lead chat recorded by dispatch --lead>"}` |

**Closure learnings** (`close --learnings FILE`): `{"entries": [{category, what, evidence, cost, fix, fix_owner}]}`,
each a single line: what cost time or went wrong, its evidence (a command, file or link; no raw logs or secrets),
measured cost or `unknown`, and a proposed fix with its owning source: a project skill, instruction, tool, test, config, workflow or code, or
`SPLICE core` when only a change to SPLICE itself would fix it (never changed in this repository).
An empty list means no learnings. A daily workflow gathers them into one `learnings-digest` issue for the Assistant.

## The Queue Step

Everything inside Merging is code, never an agent procedure: promotion, merging the default branch, CI, premerge,
merge and release. The queue step runs locally inside the role CLIs with your authenticated `gh`, under a host-wide
lock in the Git common directory. Every mutating command runs exactly one step before its own action and reports
it as `queue_step`; `lead.py watch` runs steps until its PR merges or is released; `status` never steps. No GitHub
workflow, timer or daemon runs the queue.

- Only one PR is in CI at a time. Waiting PRs are drafts, which start no CI jobs.
- Only a current-head stamp written by `queue` authorizes entry; a hand-added `queued-for-ci` label is removed.
- Order: fixes for an open full-CI failure first, then oldest first-opened PR.
- A red or cancelled run, a premerge refusal or a pause releases the PR to Running and promotes the next PR.
- Two consecutive failed full runs after an open failure issue freeze ordinary promotions; failure fixes proceed.
- Runner outage (self-hosted runners only): when the holder's run was cancelled before any registered runner with
  its labels picked it up and none is online, the step keeps the slot, reruns the same run so it starts when a
  runner returns, and comments on (or opens) one `ci-runner-failure` notification issue. `status` and `watch`
  report `ci-host-offline`; no Lead command applies, and a pause request still releases.
- PR CI runs are recognized through the configured workflow identity (`ci.workflow` plus `ci.workflowAliases`), so
  a renamed workflow file keeps queueing before and after its rename merges.

## Entry Points

| Role | CLI | Context proof |
|---|---|---|
| Lead | `.github/splice/scripts/lead.py --issue N <command>` | Its own linked worktree, bound by `start --token` (`branch.<branch>.splice-issue=N`) |
| Assistant | `.github/splice/scripts/assistant.py --issue N <command>` | Primary checkout of this repository |
| Either, read-only | `.github/splice/scripts/status.py --issue N --role lead\|assistant` | The role's proof |
| Queue step | `delivery/queue_step.py`, run by the role CLIs | Registered checkout; `gh` authenticated as a trusted author; host lock |

## Results

Every CLI prints one JSON object: `schema`, `ok`, `command`, `issue`, `operation`, `state`, `phase`
(`none`, `queued`, `ci`, `premerge`, `finalizing`), `changed`, `allowed_commands`, `evidence`, `refusal`,
`queue_step`, and `flags`, `report_action` and `final_action` where they apply. `validate` adds `validation`: the
revision, the `classification` (Outcome and Spec relation) and the profile. `status` adds `consistent`,
`discrepancies` and `facts`; the Lead's `status` also gives `proof_template` (each gate's exact id and subject),
`local_proof` (advisory commands for the suites its diff selects, from `ci.localCommands`), the PR number and remote
branch once queued, and `budget` when execution profiles are configured. Exit 0 = verified success, 2 = refusal,
3 = partial or unavailable (`remaining` lists unfinished writes; retry the same command). Inconsistent state
allows only `status` and the identified retry.

## Refusals

| Code | Meaning |
|---|---|
| `illegal-transition` | The command is not legal from the observed lane |
| `wrong-context` | Wrong checkout, worktree, branch binding or start token; `start` outside a fresh linked worktree |
| `model-mismatch` | `start` runs on a session model other than the contract's Model, or cannot read it (execution profiles only) |
| `owner-conflict` | Another owner, reservation or binding exists |
| `state-unavailable` | A read or write failed or is ambiguous; nothing is assumed |
| `revision-mismatch` | The exact contract digest differs from the acknowledged or named revision |
| `approval-missing` | No recorded human or delegated approval source for this digest or decision |
| `invalid-contract` | The body fails contract validation (including the Spec relation's payload and gates, and `delivers` IDs not approved on the default branch), or a required gate is workflow-owned |
| `classification-change` | `approve` refuses an Outcome or Spec relation that differs from the previously approved revision |
| `evidence-outcome` | `queue` refuses an `evidence` contract; complete it with proof instead |
| `post-merge-evidence` | A required criterion is provable only after merge |
| `blocked-dependency` | An open prerequisite blocks the issue |
| `invalid-plan` | Proof results name a criterion outside the Gates table, use a subject that differs from its Gates cell, or are malformed |
| `fix-requirements-missing` | A `fixes` proof lacks `requirements`: distinct IDs approved or implemented on the default branch, each marked on a test the fix adds or changes |
| `dirty-worktree` | Uncommitted or unpushed changes |
| `invalid-pr` | Not exactly one open PR from this branch to the default branch closing only this issue (a missing `Closes #N` is named) |
| `proof-missing` | No current passing proof for every required criterion |
| `proof-stale` | Proof predates the contract revision, or the PR's own diff changed |
| `reason-missing` | `pause` needs a reason and the accountable next actor |
| `answer-missing` | `resume` needs `--answer FILE` with the quoted answer and its source |
| `not-evidence-only` | A PR or own diff exists, or the Outcome is `pull-request`; repository changes merge through the queue |
| `unresolved-wait` | An unsettled pause blocks the command |
| `queue-active` | A queue entry, slot or PR run is still active |
| `invalid-report` | The report body is empty, unreadable or malformed, or no Assistant destination was recorded |
| `report-missing` | No report is owed in the current state |
| `invalid-learnings` | The learnings body is malformed, or differs from learnings already recorded |
| `budget-reached` | Spend reached the Budget: `pause --budget` instead (execution profiles only) |
| `budget-unavailable`, `invalid-budget` | The budget pause lacks readable spend or valid estimates |

Queue step release codes: `ci-not-passed`, `proof-stale`, `revision-mismatch`, `premerge-refused`,
`pause-requested`, `stamp-invalid`, `merge-conflict`, `wrong-head-branch`.

## Branch And CI Subject

`queue` pushes `HEAD` to the remote branch named exactly after the issue number `N` and creates or reuses the draft
PR from it; the local branch name and binding do not change, and the local branch tracks `origin/N` so `gh pr view`
finds the PR. A push is never cut short by a time limit shorter than the repository's pre-push hook; queue
verifies the remote branch before reporting. PR CI run names are
`#<issue> · PR <pr> · <full head sha>/<full base sha>`; premerge refuses any other head branch or a mismatched
subject.

## Proof

`proof --results FILE` records each criterion's verdict (`pass`, `fail`, `inconclusive`) with evidence. Copy the
`proof_template` from `status`: each `subject` must equal its Gates `Subject/inputs` cell verbatim, and `evidence`
is a list of readable strings. Record any local-proof commands you ran with their pass and fail counts. Only
current, readable passes for every required criterion allow `queue` or `complete`.

Specs: run `python3 .github/splice/scripts/splice_specs.py --contract FILE` on the exact issue body and cite it. A
`hard: spec-conformance` gate passes when that check passes and every delivered requirement maps to a named
scenario and a passing test marked with its ID. A `fixes` contract adds `requirements` to the results (the
template lists it): the restored IDs, each marked on a regression test in the fix.

Proof binds to the acknowledged contract and the PR's own diff (proof base to own tip), not the default
branch. Clean merges of the default branch keep it valid: the queue step merges and pushes, with no local re-test.
Own edits, conflict resolutions or contract amendments need new proof of the affected criteria and a new `queue`.

CI, premerge and merge are workflow-owned gates, never task criteria: `validate` refuses a required gate that
names them. Any check that can only run after merge belongs to a separate evidence-only issue.

## Modes

Every contract declares a Mode, `HITL` or `AFK`, with no default: `validate`, `approve` and `amend` refuse a
missing or unknown Mode. A contract approved before Mode existed runs as `AFK`; it gains a Mode on its next
amendment. Completed contracts are never changed.

| Mode | For | How the Lead works |
|---|---|---|
| `HITL` | Defining work: Outcome `evidence` (research, discussion) or Spec relation `specifies` (spec work); Tier `high` when execution profiles are on | With the human in your own chat, in rounds. Take every design decision from them, never from your own answer or a sub-agent review. Decisions land in the output (the research report or the spec), not in issue comments. Pause toward the Assistant only for a contract change (scope, boundaries or Budget) |
| `AFK` | Delivering defined work | Alone. Pause toward the Assistant only for budget, a tooling or environment failure you could not work around, a boundary conflict or a spec defect |

Both modes report completion to the Assistant and take human gates directly, below.

## Pausing And Escalation

- Toward the Assistant (what your Mode allows): `pause --reason TEXT --next-actor ASSISTANT_LINK`, send the
  Assistant your question with context, options, your recommendation and your chat link, record it with
  `report --body FILE`, follow the `INPUT #N` rename and end your turn. Never block your chat on a question: the
  Assistant answers within authority the human delegated, or asks the human. Resume with
  `resume --contract REV --answer FILE` (the quoted answer and its source) once answered, or on the amended revision.
- A human gate (`human: @login`), in either Mode: when its criterion is ready to judge (for `specifies`, once every
  other required gate passes), `pause` and `report` as above (the recorded Assistant link is not a request to relay
  the gate), then ask directly. If @login is the account your `gh` runs as, they are the human in your chat: ask
  them here with the criteria, the exact commit, PR or artifact and the judgment needed, then post their answer as
  a reply on the issue, quoting it and noting it came from this chat. Otherwise post the question on the issue,
  mentioning @login, and end your turn; the Assistant tells you when their comment arrives. Resume with the answer
  and cite the link to @login's own comment as that criterion's evidence: `proof` refuses anything else. Never post
  an answer for anyone else. The Assistant never relays or answers a human gate, even with delegated authority. A
  rejection means rework and a new review.
- A spec defect, or a `fixes` contract whose behavior no approved requirement covers: pause; only an approved
  amendment (to `changes` with the spec delta) authorizes a spec change.
- Budget reached (execution profiles): `pause --budget --completion PCT --remaining-credits N --reason TEXT
  --next-actor ASSISTANT_LINK` with your best estimates, then report it. Resume only on an amended Budget or the
  Assistant's answer. Unreadable usage stays null; never estimate spend.
- A human pause or stop: `pause`, stop your owned local commands and end the turn. Source and remote CI are kept.
- An ended turn never resets owned work to Ready.

## Execution Profile

Active only when `config.json` sets `executionProfiles`. The contract's Tier fixes your Model; delegate only to
sub-agents that inherit your model, unless the contract's Boundaries allow a separate model and effort.
`status` reports `budget`: your cumulative AI credits from your session log, sub-agents included, against the
Budget. `close` records a `usage` checkpoint (credits, model calls, active and elapsed minutes, rework cycles,
budget pauses) and mirrors it to the Project's usage fields when they exist.

# Delivery Lifecycle Reference

The lifecycle engine in `.github/agentic-sdlc/scripts/` enforces these rules; this page indexes them for runtime use.

## Lanes And Transitions

The six lanes of the GitHub Project Status field are the lifecycle. PR existence is not a lane.

| Transition | Command | Actor |
|---|---|---|
| Not ready → Ready | `approve` | Assistant |
| Ready → Ready (no prior approval, owner or reservation) | `approve` | Assistant |
| Ready → Running | `start` | Lead |
| Running → Merging | `queue` | Lead |
| Merging → Running | `release` | Queue step |
| Merging → Completed | `merge` | Queue step |
| Running → Completed | `complete` (evidence only) | Lead |
| Running → Needs input | `pause` | Lead |
| Needs input → Running | `resume` | Same Lead |
| Needs input → Not ready | `shelve` | Assistant |

No-transition commands: Assistant `validate`, `dispatch`, `amend`; Lead `proof-plan` (a plan, or `--results`
verdicts) and `watch`; both `status`; queue step `promote`. `pause` in Merging records a request: the next queue
step releases the PR to Running, then applies Needs input. Contracts change only in Not ready or Needs input.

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

## Entry Points

| Role | CLI | Context proof |
|---|---|---|
| Lead | `.github/agentic-sdlc/scripts/lead.py --issue N <command>` | Registered linked worktree, non-default branch bound by `branch.<branch>.agentic-sdlc-issue=N`, dispatch receipt |
| Assistant | `.github/agentic-sdlc/scripts/assistant.py --issue N <command>` | Primary checkout of this repository |
| Either, read-only | `.github/agentic-sdlc/scripts/status.py --issue N --role lead\|assistant` | The role's proof |
| Queue step | `delivery/queue_step.py`, run by the role CLIs | Registered checkout; `gh` authenticated as a trusted author; host lock |

## Results

Every CLI prints one JSON object: `schema`, `ok`, `command`, `issue`, `operation`, `state`, `phase`
(`none`, `queued`, `ci`, `premerge`, `finalizing`), `changed`, `allowed_commands`, `evidence`, `refusal`,
`queue_step`. `status` adds `consistent`, `discrepancies` and `facts`. Exit 0 = verified success, 2 = refusal,
3 = partial or unavailable (`remaining` lists unfinished writes; retry the same command). Inconsistent state
allows only `status` and the identified retry.

## Refusals

| Code | Meaning |
|---|---|
| `illegal-transition` | The command is not legal from the observed lane |
| `wrong-context` | Wrong checkout, worktree, branch binding or receipt |
| `owner-conflict` | Another owner, reservation or binding exists |
| `state-unavailable` | A read or write failed or is ambiguous; nothing is assumed |
| `revision-mismatch` | The exact contract digest differs from the acknowledged or named revision |
| `approval-missing` | No recorded human or delegated approval source for this digest or decision |
| `invalid-contract` | The body fails contract validation, or a required gate is workflow-owned |
| `post-merge-evidence` | A required criterion is provable only after merge |
| `blocked-dependency` | An open prerequisite blocks the issue |
| `invalid-plan` | The proof plan or results do not map every required criterion |
| `dirty-worktree` | Uncommitted or unpushed changes |
| `invalid-pr` | Not exactly one open PR from this branch to the default branch closing only this issue |
| `proof-missing` | No current plan and passing proof for every required criterion |
| `proof-stale` | Proof predates the contract revision, or the PR's own diff changed |
| `reason-missing` | `pause` needs a reason and the accountable next actor |
| `answer-missing` | `resume` needs the exact answer source |
| `not-evidence-only` | A PR or own diff exists; repository changes merge through the queue |
| `unresolved-wait` | An unsettled pause blocks the command |
| `queue-active` | A queue entry, slot or PR run is still active |

Queue step release codes: `ci-not-passed`, `proof-stale`, `revision-mismatch`, `premerge-refused`,
`pause-requested`, `stamp-invalid`, `merge-conflict`, `wrong-head-branch`.

## Branch And CI Subject

`queue` pushes `HEAD` to the remote branch named exactly after the issue number `N` and creates or reuses the draft
PR from it; the local branch name and binding do not change. PR CI run names are
`#<issue> · PR <pr> · <full head sha>/<full base sha>`; premerge refuses any other head branch or a mismatched
subject.

## Proof

`proof-plan --plan FILE` records, for every required criterion, its evaluator, subject, pass rule and required
evidence (JSON: `{criteria:[{id,evaluator,subject,pass_rule,evidence_required}], commands:[{command,deadline,deadline_source}]}`).
`proof-plan --results FILE` records verdicts (`pass`, `fail`, `inconclusive`) with evidence. Only current, readable
passes for every required criterion allow `queue` or `complete`.

Proof binds to the acknowledged contract, the plan and the PR's own diff (proof base to own tip), not the default
branch. Clean merges of the default branch keep it valid: the queue step merges and pushes, with no local re-test.
Own edits, conflict resolutions or contract amendments need new proof of the affected criteria and a new `queue`.

CI, premerge and merge are workflow-owned gates, never task criteria: `validate` refuses a required gate that
names them. Any check that can only run after merge belongs to a separate evidence-only issue.

## Pausing And Escalation

- A contract problem or a human decision: `pause --reason TEXT --next-actor LINK`, notify the originating
  Assistant with your chat link, then open the native question. Resume with `resume --contract REV --answer LINK`.
- A human pause or stop: `pause`, stop your owned local commands and end the turn. Source and remote CI are kept.
- An ended turn never resets owned work to Ready.

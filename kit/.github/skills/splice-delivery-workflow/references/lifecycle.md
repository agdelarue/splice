# Delivery Lifecycle Reference

The lifecycle engine behind `splice.py` (skill `splice-cli`, run as `python3 .github/skills/splice-cli/scripts/splice.py`) enforces these rules; this page indexes them for runtime use.

## Lanes And Transitions

The six lanes of the GitHub Project Status field are the lifecycle. PR existence is not a lane.

| Transition | Command | Actor |
|---|---|---|
| New contract → Not ready | `assistant file --title TITLE --body FILE` (creates the issue and Project item) | Assistant |
| Externally filed contract → Not ready | `assistant intake --issue N` (adds the Project item; retries reuse it) | Assistant |
| Not ready → Ready | `approve` | Assistant |
| Ready → Ready (no prior approval, owner or reservation) | `approve` | Assistant |
| Ready → Running | `start --token T` (binds the Lead's worktree, acknowledges the revision) | Lead |
| Running → Merging | `queue` | Lead |
| Merging → Running | `release` | Queue step |
| Merging → Completed | `merge` | Queue step |
| Running → Completed | `complete --decision-record URL` (`hitl-decide` only, no PR) | Lead |
| Running → Needs input | `pause` | Lead |
| Needs input → Running | `resume` | Same Lead |
| Needs input or Ready (unstarted) → Not ready | `shelve` (voids reservation, token and approval) | Assistant |
| Not ready or Ready → Completed (grouping parent, every sub-issue closed as completed) | `close-parent --source TEXT` (closes it as completed; no acceptance checkpoint) | Assistant |

No-transition commands: Assistant `validate` (writes nothing), `dispatch --assistant LINK` / `--lead LINK`, `amend`,
`ack --source EXPLANATION`, `learning-outcome --entry K --result reported|rejected --source SPLICE-ISSUE-LINK-OR-REASON`; Lead `proof --results FILE`, `report --body FILE`, `close --learnings FILE --report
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
| `completion-unreported` | Acceptance by merge or by a `hitl-decide` `complete` | Lead `close`, or Assistant `ack --source` when the Lead cannot close |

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
exactly `splice` when only a change to SPLICE itself would fix it (`close` refuses SPLICE named any other way). Never
propose or make an in-place edit of SPLICE-owned files (`.github/skills/splice-*`, the SPLICE agent,
`.github/instructions/splice.instructions.md`, the contract form, the logic of SPLICE's jobs): describe the change
SPLICE needs in the entry's `fix`, generic and free of project names or data; CI rejects edits of SPLICE's files.
An empty list means no learnings. A daily workflow gathers them into one `learnings-digest` issue for the Assistant.

## The Queue Step

Everything inside Merging is code, never an agent procedure: promotion, merging the default branch, CI, premerge,
merge and release. The queue step runs locally inside the role CLIs with your authenticated `gh`, under a host-wide
lock in the Git common directory. Every mutating command runs exactly one step before its own action and reports
it as `queue_step`; `splice.py lead watch` runs steps until its PR merges or is released; `status` never steps. No GitHub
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
| Lead | `splice.py lead --issue N <command>` | Its own linked worktree, bound by `start --token` (`branch.<branch>.splice-issue=N`) |
| Assistant | `splice.py assistant --issue N <command>` | Primary checkout of this repository |
| Either, read-only | `splice.py status --issue N --role lead\|assistant` | The role's proof |
| Queue step | `delivery/queue_step.py`, run by the role CLIs | Registered checkout; `gh` authenticated as a trusted author; host lock |

## Results

Every CLI prints one JSON object: `schema`, `ok`, `command`, `issue`, `operation`, `state`, `phase`
(`none`, `queued`, `ci`, `premerge`, `finalizing`), `changed`, `allowed_commands`, `evidence`, `refusal`,
`queue_step`, and `flags`, `report_action` and `final_action` where they apply. `validate` adds `validation`: the
revision, the `classification` (the Kind) and the profile. `status` adds `consistent`, `discrepancies` and `facts`; the Lead's `status`
also gives `proof_template` (each criterion's exact id and subject),
`local_proof` (the local commands the test plan requires for its diff; `splice.py plan` shows them with the PR checks, and `proof`, `queue` and `complete` refuse without a passing result of each for the exact head and base), the PR number and remote
branch once queued, and `budget` (spend against the contract's Budget). Exit 0 = verified success, 2 = refusal,
3 = partial or unavailable (`remaining` lists unfinished writes; retry the same command). Inconsistent state
allows only `status` and the identified retry.

## Refusals

| Code | Meaning |
|---|---|
| `illegal-transition` | The command is not legal from the observed lane |
| `wrong-context` | Wrong checkout, worktree, branch binding or start token; `start` outside a fresh linked worktree |
| `model-mismatch` | `start` runs on a session model other than the contract Tier's model, or cannot read it (execution profiles only) |
| `owner-conflict` | Another owner, reservation or binding exists |
| `state-unavailable` | A read or write failed or is ambiguous; nothing is assumed |
| `revision-mismatch` | The exact contract digest differs from the acknowledged or named revision |
| `approval-missing` | No recorded approval source for this digest or decision, `--authority assistant` on an `afk-research` or `hitl-decide` contract, or `--authority full-failure-reporter` on anything but the `afk-fix` failure contract the reporter filed |
| `invalid-contract` | The body fails contract validation (its sections, its Kind's required criterion, `afk-deliver` requirement IDs not approved or implemented on the default branch, or the old work form), or a criterion is workflow-owned |
| `kind-change` | `approve` refuses a Kind that differs from the previously approved revision without an approved amendment |
| `no-pr-kind` | `queue` refuses a `hitl-decide` contract; it completes with its decision record instead |
| `evidence-outcome`, `classification-change` | The equivalents of `no-pr-kind` and `kind-change` for a contract still in the old work form |
| `post-merge-evidence` | A criterion is provable only after merge |
| `blocked-dependency` | An open blocker blocks the issue; a blocker closed as not planned or duplicate no longer blocks |
| `grouping-parent` | `dispatch` or `start` on an issue with sub-issues; dispatch its sub-issues instead |
| `children-unaccepted` | `close-parent` on an issue with no sub-issue, or with a sub-issue open or closed as not planned or duplicate (each named) |
| `invalid-plan` | Proof results name a criterion outside the Acceptance criteria table, use a subject that differs from its Criterion text, or are malformed; or `complete --decision-record` on a contract that is not `hitl-decide` |
| `fix-requirements-missing` | An `afk-fix` proof names neither restored requirement IDs (approved or implemented on the default branch, each marked on a test the fix adds or changes) nor `"no-behavior-change"`, or names `no-behavior-change` while its own diff changes spec text or a spec-marked test |
| `decision-record-missing` | `complete` on a `hitl-decide` contract without a decision record: a comment on the issue cited as evidence by the passing `human:` criterion |
| `dirty-worktree` | Uncommitted or unpushed changes |
| `upgrade-not-idle` | `dispatch` or `start` of a SPLICE upgrade (`splice-upgrade` label) while another issue is reserved, Running, Needs input or Merging: wait for them |
| `upgrade-active` | `dispatch` or `start` of another issue while a SPLICE upgrade is reserved, Running, Needs input or Merging: wait until it is Completed |
| `splice-core-edited` | `proof` or `queue`: SPLICE's files or workflow tags differ from the release the pin names. Restore them; only `splice.py upgrade` changes them, and a change SPLICE needs is a learning with `fix_owner: splice` |
| `invalid-pr` | Not exactly one open PR from this branch to the default branch closing only this issue (a missing `Closes #N` is named) |
| `proof-missing` | No current passing proof for every criterion, or no passing result of a required local proof command |
| `proof-stale` | Proof predates the contract revision, the PR's own diff changed, or a human sign-off is older than the latest review pause (`pause --review`) for its criterion on the current revision |
| `reason-missing` | `pause` needs a reason and the accountable next actor |
| `answer-missing` | `resume` needs `--answer FILE` with the quoted answer and its source |
| `not-evidence-only` | `complete` on a contract that is not `hitl-decide`, or a PR or own diff exists; every `afk-` kind merges a PR through the queue |
| `unresolved-wait` | An unsettled pause blocks the command |
| `queue-active` | A queue entry, slot or PR run is still active |
| `invalid-report` | The report body is empty, unreadable or malformed, or no Assistant destination was recorded |
| `report-missing` | No report is owed in the current state |
| `invalid-learnings` | The learnings body is malformed, names SPLICE core other than as `fix_owner: splice`, or differs from learnings already recorded; or a `learning-outcome` names no SPLICE entry, an unknown result, a `reported` source other than an issue link on SPLICE's repository or an entry already settled otherwise |
| `budget-reached` | Spend reached the Budget: `pause --budget` instead |
| `budget-unavailable`, `invalid-budget` | The budget pause lacks readable spend or valid estimates; a budget extension is malformed, not above the spend, or answers no budget pause; or a Budget outside its Tier's range has no `--budget-reason` |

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

Before `proof`, commit, then run `splice.py plan`: the test plan for your diff (the local commands to run, narrowed
by the project's selectors, and the PR checks CI will run). Run every local command it lists. `proof --results FILE`
records each criterion's verdict (`pass`, `fail`, `inconclusive`) with evidence. Copy the `proof_template` from
`status`: each `subject` must equal its criterion's Criterion text verbatim, and `evidence` is a list of readable
strings. Its `commands` entries (also `proof_commands` in the plan) name each local command with the exact head and
base; fill in the passed and failed counts. `proof`, `queue` and `complete` refuse without a passing result (at
least one passed, none failed) of every local command the plan requires for that head and base, and only current,
readable passes for every criterion allow `queue` or `complete`.

Specs: run `splice.py specs --contract FILE` on the exact issue body and cite it. A
`hard: spec-conformance` criterion passes when that check passes and every delivered requirement maps to a named
scenario and a passing test marked with its ID. An `afk-fix` adds `requirements` to the results (the template lists
it): the restored IDs, each marked on a regression test in the fix, or `"no-behavior-change"` for a fix of tests, CI
or tooling, whose own diff then changes no spec text or spec-marked test.

Proof binds to the acknowledged contract and the PR's own diff (proof base to own tip), not the default
branch. Clean merges of the default branch keep it valid: the queue step merges and pushes, with no local re-test.
Own edits, conflict resolutions or contract amendments need new proof of the affected criteria and a new `queue`.

Every criterion is required and provable before merge. CI, premerge and merge are workflow-owned, never criteria:
`validate` refuses a criterion that names them. A check that can only run after merge belongs to a separate
`afk-research` contract.

## Kinds And Working Modes

Every contract declares one Kind; its prefix is the working mode. `hitl-` (human in the loop) works with the human
in your own chat; `afk-` (away from keyboard) works alone. A Kind change is an amendment the human approves
(`approve` refuses it otherwise with `kind-change`).

| Kind | Output | Required criterion |
|---|---|---|
| `afk-research` | One new folder `research/<date>-<slug>/` (report, mock variants, prototype, measurements, benchmark, deck) through a PR; it never chooses between options | One naming the folder |
| `hitl-decide` | A decision record agreed with the human: one comment on the issue; no PR; Tier `high` | One judged by `human: @login` accepting the decision record |
| `afk-spec` | Spec changes under the specs root (`docs/`) from an accepted source its References cite (the human's request, an approved PRD, an accepted research recommendation, a decision record, or code truth), through a PR; nothing outside the specs root | One judged by `agentic:` that the spec matches its source (named in References) |
| `afk-deliver` | Code for approved requirements, or changes touching no specified behavior, through a PR | One judged by `hard: spec-conformance` naming the requirement IDs (approved or implemented on the default branch), or one stating that no specified behavior changes (then the PR changes no spec text or spec-marked test beyond structure-only conversion: headings, status lines, frontmatter) |
| `afk-fix` | A bug or CI fix with its regression test, through a PR | One requiring a regression test that fails before the fix and passes after; at proof you name the restored requirement IDs (results key `requirements`), or `"no-behavior-change"` for a fix of tests, CI or tooling |

| Mode | How you work |
|---|---|
| `hitl-` | In plain chat: a conversation, one topic at a time, each with your view and reason. Every decision comes from the human, never from your own answer or a sub-agent review; never reopen a Decided boundary unless the human does. Use question or user-input forms only for a very simple choice. Decisions land in the decision record, not in issue comments. Pause toward the Assistant only for a contract change (scope, boundaries or Budget); otherwise contact it only with your completion report |
| `afk-` | Alone. Pause toward the Assistant only for budget, a tooling or environment failure you could not work around, a boundary conflict or a spec defect |

Both modes ask the person a `human:` criterion names directly (below) and report completion to the Assistant.
`complete` is for `hitl-decide` only; every `afk-` kind merges a PR through the queue.

**Decision record** (`hitl-decide`): one comment on the issue, never edited; a newer record supersedes it. It holds
the topic and goal; numbered decisions (desired behavior, what not how, each with its reason); rejected options
with reasons; what is not decided; the facts relied on, cited (research folders included); the specs it affects;
and the earlier records it supersedes. Complete with `complete --contract REV --decision-record URL`: the URL must
be a comment on the issue cited as evidence by the passing `human:` criterion, and the completion checkpoint freezes
its full text. Research folders and decision records are dated inputs, never authority: only specs state desired
behavior.

Contracts approved in the old work form keep moving (`status`, `proof`, `queue`, `shelve`, `complete`); `validate`,
`approve` and `amend` refuse that form, naming the contract form. Completed contracts are never changed.

## Pausing And Escalation

- Every pause report and every question for the human states the decision in the user's terms (what they would
  notice, not the mechanism), the real options, each with your view and a reason, and your recommendation, with no
  internal jargon. If one option is indefensible there is no decision: it is a defect to fix within the contract.
- Toward the Assistant (what your mode allows): `pause --reason TEXT --next-actor ASSISTANT_LINK`, send the
  Assistant your question with context, options, your recommendation and your chat link, record it with
  `report --body FILE`, follow the `INPUT #N` rename and end your turn. Never block your chat on a question: the
  Assistant answers within authority the human delegated, or asks the human. Resume with
  `resume --contract REV --answer FILE` (the quoted answer and its source) once answered, or on the amended revision.
- A human criterion (`human: @login`), in either mode: asked last, once every other criterion passes. Then `proof`
  and `status` return `human_review`: the criterion, @login, the exact commit, PR and evidence to review, and the
  review pause to run, `pause --review AC-n`, so you wait in Needs input. `pause` and `report` as above (the recorded Assistant link is not a
  request to relay it), then ask directly. If @login is the
  account your `gh` runs as, they are the human in your chat: ask them here with the criterion, the exact commit,
  PR, artifact or decision record and the judgment needed, then post their answer as a reply on the issue, quoting
  it and noting it came from this chat. Otherwise post the question on the issue, mentioning @login, and end your
  turn; the Assistant tells you when their comment arrives. Resume with the answer and cite the link to @login's own
  comment as that criterion's evidence: `proof` refuses anything else, including a sign-off with no review pause
  for that criterion on the current contract revision or older than the latest one, and `queue` and `complete`
  refuse such a sign-off until it is proven again. Never post an answer for anyone else. The
  Assistant never relays or answers a human criterion, even with delegated authority. A rejection means rework and
  a new review.
- A spec defect (wrong, missing or contradictory), in any Kind: pause; the Assistant amends the contract to cover
  the spec fix (approved like any amendment), then fix the spec in the same PR. A `hitl-decide` comes first only
  when the fix needs an undecided product decision.
- Budget reached: `pause --budget --completion PCT --remaining-credits N --reason TEXT
  --next-actor ASSISTANT_LINK` with your best estimates, then report it. Resume only on an amended Budget, or with
  the answer carrying the approved extension: `"budget": {"limit": N, "authority": "human" | "delegated-assistant",
  "delegation": LINK | null}` in the answer file, where N is the new total limit in AI credits (above the spend) and
  the delegation, for `delegated-assistant`, is the human's scoped delegation covering budgets. That limit is the
  effective Budget for this contract revision; `resume` refuses a budget pause with neither. Unreadable usage stays
  null; never estimate spend.
- A human pause or stop: `pause`, stop your owned local commands and end the turn. Source and remote CI are kept.
- An ended turn never resets owned work to Ready.

## Execution Profile

The contract's Tier and Budget section reads `<tier>, <AI credits>`. When `config.json` sets `executionProfiles`,
the Tier also fixes your model from the config; delegate only to sub-agents that inherit your model, unless the
contract's Boundaries allow a separate model and effort. With or without execution profiles, `status` reports
`budget`: the AI credits spent on this issue against the effective Budget (the contract's, or an approved
extension's limit). `spent` is cumulative: `session_spent`, from your session log with sub-agents, plus
`earlier_spent`, what earlier Lead sessions on the issue recorded in their budget pauses and usage records, so a
re-dispatch never restarts at zero. Once spend reaches the Budget, `proof`, `queue` and `complete` refuse
`budget-reached` until the budget pause, and again at an extension's limit. `start` also refuses (`model-mismatch`)
a session whose reasoning effort differs from the Tier's configured `effort`. `close` records a `usage` checkpoint
(credits, model calls, active and elapsed minutes, rework cycles, budget pauses) and mirrors it to the Project's
usage fields; before it, `status` lists the fields it cannot be mirrored to in `close.usage_fields`.

---
type: technical-spec
domain: factory
summary: "The splice.py command line: its commands, JSON results, exit codes, refusal codes, retries and previews."
implements: ["LIFE-LANE-2", "LIFE-LANE-4", "LIFE-START-4", "LIFE-PROOF-4", "LIFE-PROOF-5", "LIFE-PROOF-6", "LIFE-PAUSE-1", "LIFE-PAUSE-2", "LIFE-PAUSE-4", "LIFE-PAUSE-5", "LIFE-PAUSE-6", "LIFE-PAUSE-7", "LIFE-PAUSE-8", "LIFE-PAUSE-9", "LIFE-CLOSE-4", "LIFE-STATUS-1", "LIFE-STATUS-2", "LIFE-DISPATCH-5", "BUDGET-PAUSE-7", "CI-LANE-8", "INSTALL-INIT-1", "INSTALL-START-1", "INSTALL-START-4", "INSTALL-START-5", "INSTALL-START-6", "INSTALL-START-7", "INSTALL-START-8", "INSTALL-DOCTOR-1", "INSTALL-TEAM-3", "INSTALL-SETUP-1", "INSTALL-UPGRADE-2", "INSTALL-LANES-1", "INSTALL-LANES-2", "LIFE-UPGRADE-1", "LIFE-UPGRADE-2", "PLAN-SHOW-2", "BUDGET-EXPORT-1", "LEARN-DIGEST-6", "LIFE-FILE-3", "CONTRACT-REVIEW-1", "CI-PROMOTE-1", "INSTALL-PROJECT-1", "INSTALL-PROJECT-2", "INSTALL-PROJECT-3", "LIFE-CARD-1", "LIFE-CARD-2", "LIFE-CARD-3"]
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/technical-specs/factory/configuration.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/delivery-records.md"]
---

# Command line

For planned Exploration proof, completion and refusal conditions see [Exploration interfaces](exploration.md).
The decision-record argument and its missing-record refusal are specific to legacy completion.

`splice.py` is SPLICE's one command line, committed in each repository. The Factory Assistant, Delivery Leads,
the per-clone Git hook and SPLICE's installed reusable workflows run it as
`python3 .github/skills/splice-cli/scripts/splice.py <command> [arguments]`; no person runs it by hand. It
needs Linux, macOS or WSL2, Python 3.11 or newer, `git` and an authenticated `gh`. Outside GitHub Actions it runs the
repository's one SPLICE, the release the default branch pins ([One SPLICE per repository](pinned-execution.md)).
Reading a fact never grants authority to write it, and no command silently repairs another role's state.

| Command | Run by | Use |
|---|---|---|
| `lead --issue N <command>` | Delivery Lead | `status`, `start`, `proof`, `queue`, `pause`, `report`, `answer`, `resume`, `complete`, `watch`, `close` |
| `assistant --issue N <command>` | Factory Assistant | `status`, `card`, `validate`, `approve`, `authorize`, `dispatch`, `amend`, `shelve`, `ack`, `close-parent`, `learning-outcome`, `learnings-review`, `complete-upgrade` |
| `assistant file --title TITLE --body FILE` | Factory Assistant | Create a contract in Draft and output its generated issue-linked review card |
| `assistant intake --issue N` | Factory Assistant | Recover filing or intake an externally filed contract into Draft |
| `status --issue N --role lead\|assistant` | Either role | Read-only lifecycle state and the role's allowed commands |
| `ci <action>` | Reusable workflows | `scope`, `aggregate`, `full-candidate`, `preview-tag`, `promote-candidate`, `promote`, `full-failure`, `failure-ready`, `kit-check` |
| `clean [--apply] [--issue N]` | Hook, Factory Assistant | The [Cleanup sweep](cleanup-sweep.md) |
| `learnings [--dry-run]` | Reusable workflow | The learnings digest |
| `usage [--since DATE] [--output FILE]` | Factory Assistant | Every recorded usage record as CSV |
| `repair [--decide ID=DISPOSITION ...] [--summary ID=FILE ...] [--protect ID=START:END ...]`, `repair --apply --preview DIGEST` | Factory Assistant, once, on the human's go for the exact preview | The repair tool of [Private state and publication checks](private-state.md#repair-tool): a preview of earlier publications whose original values appear only in its private output, recording the human's per-item dispositions, approved decision summaries and protected spans by character range, applied only while idle |
| `specs [--base REV] [--contract FILE]` | Lead, reusable workflow | The [Spec check](spec-check.md) |
| `plan [--base REV] [--issue N]`, `plan --propose`, `plan --explain [PATH ...]` | Lead, Factory Assistant | The test plan for a diff, a drafted test plan, a dry run of path selection |
| `doctor [--target DIR]` | Installer, Factory Assistant, Lead | Readiness checks; keeps this clone's hook current |
| `setup [--target DIR] [--apply --preview DIGEST] [--test-command CMD]` | Installer, Lead | Seed the project-owned files from the installed templates |
| `upgrade VERSION [--target DIR] [--apply --preview DIGEST]` | Lead | Move the checkout to another SPLICE release: run that release's `install` |
| `install --commit SHA [--target DIR] [--apply [--preview DIGEST]] ...` | `/splice-init`, `upgrade` | Run as a fetched release: write its SPLICE-owned files and pin, and make remote SPLICE workflow calls local |
| `github-setup labels\|project\|ruleset\|alerts [--apply]` | Installer, Lead; Factory Assistant for an approved missing-Board repair | Labels, the delivery Project and its Status board, the default-branch ruleset, Dependabot alerts |

On a successful Assistant `dispatch --assistant`, `lead_chat_name` in the JSON result is `Working #N <full issue title>`.

## Entry point
Status: implemented

### CLI-ENTRY-1: Unknown command

IF `splice.py` is given a command outside its command list, THEN it SHALL print its usage to standard error and exit
2 without running anything.

#### Scenario: misspelled command

Given a configured checkout,
When `splice.py leed --issue 4 status` runs,
Then the usage is printed to standard error and the exit code is 2.

### CLI-ENTRY-2: Default branch's SPLICE unavailable

IF `splice.py` must hand a command to the default branch's SPLICE and cannot extract or start it, THEN it SHALL print
one JSON object `{"error", "command"}` and exit 3 without running the command.

#### Scenario: default branch not fetched

Given an upgrade Lead's worktree holding SPLICE 1.3.0 whose clone has no `origin/main` SPLICE files,
When `splice.py lead --issue 4 status` runs,
Then it prints `{"command": "lead", "error": "origin/main holds no SPLICE (.github/skills/splice-cli): pull main and retry"}` and exits 3.

## Lifecycle results
Status: implemented

`lead`, `assistant` and `status` print one JSON object with sorted keys. Every result carries `schema` (1), `ok`,
`command`, `issue`, `operation` (the recorded operation id or null), `state` (the lane, `Closed, not delivered`, or
null), `phase` (`none`, `queued`, `ci`, `premerge` or `finalizing`), `changed`, `allowed_commands`, `evidence`
(record and PR URLs) and `refusal`. Depending on the command and state it adds `queue_step`, `flags`,
`report_action`, `final_action`, `pending`, `remaining`, `human_review` and `skipped_project_fields`; `status` adds
`consistent`, `discrepancies`, `facts` and `waiting`, and for a Lead `budget`, `local_proof` and `proof_template`;
`validate` adds `validated` and `validation`.

Lane-valued result fields, discrepancy details and refusal reasons use only `Draft`, `Approved`, `Working`,
`Input needed`, `Merging` and `Done`; invalid input is identified as invalid, never translated on read.

`final_action.rename_chat` is one literal name with the issue's title retained:

| Point | Offered name |
|---|---|
| Successful `start` or `resume` | `Working #N <title>` |
| `report` of an applied pause into Input needed | `Input needed #N <title>` |
| Owner observes an applied delivery hold, including after queue release | `Input needed #N <title>` |
| Successful `queue` into Merging | `Merging #N <title>` |
| The Lead observes its own queue release back to Working | `Working #N <title>` |
| Successful `close`, only after its closure checkpoints | `Done #N <title>` |

These are actions for the owning Lead, never authority to rename another Lead's chat. A pending direct-human Merging pause
does not offer the Input needed rename before the existing report point; a queue release that applies the pause follows that rule.

### CLI-HOLD-1: Separate hold and intervention paths

WHEN a bound Lead submits a delivery hold through `pause`, the CLI SHALL validate a distinct hold mode with a nonempty reason and permitted resume authorities instead of a direct-human case, rejecting incomplete or mixed requests before writing.

Hold mode applies from Working, requests queue release from Merging, or adds a hold to an existing human
wait in Input needed. Conversely a new direct-human case during a hold uses ordinary intervention validation
without first returning to Working. `resume` resolves only the specified event: a hold requires its own
authorization, not an answer file. Only resolution of the last obligation offers the Working rename.

#### Scenario: hold without an intervention

Given a valid hold request in Working,
When the CLI applies it and both roles read status,
Then the Project and result agree on Input needed, the owner gets the exact rename and neither role sees `pause-unreported`, an answer or report action, a form instruction or permission to queue.

#### Scenario: missing or conflicting fields

Given an empty reason, missing authority or a hold combined with a review, Budget or intervention case,
When the owner submits the request,
Then the command refuses without a checkpoint, lane change or rename.

### CLI-HOLD-2: Enforce the wait on writes

WHILE a hold is outstanding, the CLI SHALL enforce the same restrictions on direct command invocation that status gives each role, allowing only observation, hold resolution, applicable direct-human obligations and authorized shelving.

#### Scenario: bypassing status guidance

Given an applied hold without a human intervention,
When the Lead directly attempts proof, queue, completion or an intervention answer,
Then each command refuses without changing the held state or writing a proof, acceptance or answer.

#### Scenario: resume after a later hold

Given a successful hold resume followed by a new hold for the same assignment and revision,
When `resume` receives the old authorization,
Then it refuses without a new resolution record or Working rename and status still names the newer hold.

### CLI-HOLD-3: Executable agreement with guidance

The regression suite SHALL map every named delivery hold scenario, including authorized and refused stand-down, to a passing requirement-marked command test comparing actual state and host actions with the Lead, Assistant and lifecycle instructions.

The command fixtures below define the required observations for those tests. Each row exercises both roles'
status after the action and checks the Project, trusted history and offered chat action against the guidance.

| Requirements | Scenario inputs | Expected readback |
|---|---|---|
| GATE-GO-4, LEAD-EDGE-1, LIFE-HOLD-1 | Re-discussion before dispatch, while Working and during a watch | Unstarted lane unchanged; running Lead stops consequential work and owned watches, keeps remote checks and does not ask a human question |
| LIFE-HOLD-2, CLI-HOLD-1, REC-HOLD-2 | Idle acknowledgment, fresh session, missing or mixed fields | Valid hold persists in Input needed with reason, authorities, same owner and exact rename, no report or form; invalid requests leave Working untouched |
| LIFE-HOLD-2, QUEUE-HOLD-1 | Waiting draft and active green check | Merging until safe release, no promotion or merge of held entry, then draft, free slot and Input needed rename |
| LIFE-HOLD-3, REC-HOLD-1 | Human and authorized originating Assistant releases | One linked resolution and same-owner Working rename without redispatch |
| LIFE-HOLD-3, CLI-HOLD-2, REC-HOLD-1 | Wrong actor, missing scope, stale or replayed instruction, passive events and direct write attempts | No resolution, mutation or Working rename; current hold still visible |
| LIFE-HOLD-4, LIFE-PAUSE-5, REC-HOLD-1 | Hold released before sign-off; expansion answered and amended first | Input needed until both obligations clear; neither substitutes for the other |
| LIFE-HOLD-5, CLI-HOLD-3 | Premature and safe stand-down | Refusal while queued or active; authorized shelving to Draft preserves evidence without acceptance |

#### Scenario: regression proof crosses the command boundary

Given the installed role and lifecycle guidance and a disposable lifecycle with an acknowledged hold,
When regression tests exercise the named delivery hold scenarios through commands and re-read trusted records, Project state, allowed commands and host actions,
Then the observed transitions and refusals match the instructions, including rejected proof, queue, completion and fabricated answers, without relying on wording checks alone.

#### Scenario: stand-down proof checks preservation

Given the stand-down scenarios and a disposable held issue with recorded evidence,
When tests invoke shelving before and after safe release on human authority,
Then they verify refusal followed by Draft, preserved branch, pull request and proof, invalidated assignment and approval, and no acceptance or Done action.

### CLI-RESULT-1: Exit codes

WHEN a lifecycle command finishes, it SHALL exit 0 for a verified success, 3 when its refusal code is
`state-unavailable` or the result lists `remaining` writes, and 2 for every other refusal.

#### Scenario: refused queue

Given a Working issue whose proof is missing,
When the Lead runs `queue`,
Then the result has `ok` false and refusal code `proof-missing`, and the exit code is 2.

#### Scenario: GitHub write lost

Given a `pause` whose checkpoint is written but whose lane write fails,
When the command finishes,
Then the exit code is 3 and `remaining` names the lane write.

### CLI-RESULT-2: Refusal object

IF a lifecycle command refuses with a code other than `state-unavailable`, THEN its result SHALL carry `ok` false,
`changed` false and `refusal: {"code", "reason", "retryable"}` with exactly one code from the refusal table.

#### Scenario: wrong lane

Given an issue in Input needed,
When its Lead runs `queue`,
Then the refusal is `{"code": "illegal-transition", "reason": "queue requires Working; observed Input needed",
"retryable": false}`.

### CLI-RESULT-3: Partial writes reported

IF a lifecycle command's ordered writes stop partway, THEN its result SHALL report `changed` as whether any write
landed, refusal code `state-unavailable` with `retryable` true, and `remaining` naming every unfinished write in
order.

#### Scenario: readback fails after the checkpoint

Given `start` recorded its checkpoint and the branch binding but the lane readback fails,
When the command finishes,
Then `changed` is true and `remaining` is `["lane Working"]`.

### CLI-RESULT-4: One queue step per mutating command

WHEN a lifecycle command other than `status`, `card`, `validate` and `watch` passes its private-state checks, it SHALL prove its role context, run
exactly one queue step, then perform its own action and report the step's outcome as `queue_step`, whose refusal or
unavailability never blocks or replaces the action.

#### Scenario: step unavailable

Given GitHub's Actions API failing during the queue step,
When the Factory Assistant runs `approve`,
Then the approval is recorded and `queue_step` reports `state-unavailable`.

### CLI-RESULT-5: Read-only commands

The system SHALL run no queue step and leave GitHub state, Git branch bindings and checked-out content unchanged for `status`, `card` and `validate`, permitting local fetches of remote default-branch comparison commits and required local reduction under PSTATE-STORE-4.

#### Scenario: validating a draft body

Given a candidate contract body in a file,
When the Factory Assistant runs `validate --body FILE`,
Then the result reports the validation and no comment, label, lane or status changes.

#### Scenario: status needs an unfetched comparison commit

Given a bound Lead worktree lacks GitHub's current default-branch commit,
When the Lead runs `status`,
Then the commit is fetched locally for comparison without changing HEAD, the local default branch, branch bindings or GitHub state.

### CLI-RESULT-6: Merging pause request

WHEN a Lead pauses while its issue is in Merging, the result SHALL report success with `changed` true, the observed
lane and `pending: "release-then-pause"`, never claiming Input needed before that lane is observed.

#### Scenario: pause while in CI

Given an issue in Merging whose PR holds the CI slot,
When its Lead runs `pause --reason TEXT --next-actor LINK`,
Then the result has state `Merging` and `pending` `release-then-pause`, and exit code 0.

### CLI-RESULT-7: Stage-specific chat action

WHEN a Lead reaches a rename point in the table above, the CLI SHALL return exactly the corresponding `final_action.rename_chat` with that issue number and full issue title.

#### Scenario: every offered stage keeps the title

Given issue 900 titled "Fix quotes",
When its Lead starts, reports an applied pause, resumes, queues, observes its release back to Working or closes,
Then the offered names are respectively `Working #900 Fix quotes`, `Input needed #900 Fix quotes`, `Working #900 Fix quotes`, `Merging #900 Fix quotes`, `Working #900 Fix quotes` and `Done #900 Fix quotes`.

#### Scenario: release happened in another caller's queue step

Given another issue's command already released issue 900 titled "Fix quotes" to Working,
When issue 900's Lead next runs `status`,
Then the result offers `Working #900 Fix quotes` to its owning Lead without renaming the other caller's chat.

## Learning outcome commands
Status: approved

The [Delivery records](delivery-records.md#learning-outcome-records) define outcome identity, evidence and retries;
[Learnings](../../product-specs/factory/learnings.md#splice-owned-learnings) defines their meaning.

### CLI-LEARN-1: Explicit outcome and evidence inputs

The Assistant CLI SHALL accept `assistant --issue N learning-outcome --entry K --result reported|delivered|rejected --source SOURCE --evidence FILE`, where K is the displayed one-based SPLICE-entry ordinal and FILE supplies the human authorization and finding-specific evidence links for the common record evidence list.

Previously supported reported and rejected invocations remain valid in form; a new write still needs the required
authorization and matching evidence, supplied explicitly or already recorded on the source issue. An exact retry
of an existing legacy outcome needs no retroactive evidence. `SOURCE` is the verified SPLICE issue URL for reported
or delivered and the human's reason for rejected; a delivered write requires the delivery evidence as well.
The evidence file is a JSON list of nonempty source-reference strings; unreadable or malformed inputs refuse
with `invalid-learnings`, while unavailable remote reads use `state-unavailable`.

#### Scenario: record delivery on a completed issue

Given a consistent completed source with an eligible SPLICE entry and an evidence file citing authorization, the finding match, acceptance and merged change,
When the Assistant records `--result delivered`,
Then it appends the outcome without reopening the issue or changing acceptance, lane or reporting obligations.

#### Scenario: forged or missing evidence

Given an evidence file with only an issue title, inaccessible references or conflicting claims,
When a new settling outcome is requested,
Then the command explicitly refuses, records no outcome and preserves the entry for triage.

### CLI-LEARN-2: Status exposes only eligible outcome operations

The system SHALL expose each SPLICE entry's source identity, current outcome and permitted new outcome or identical retry through Assistant status, adding `learning-outcome` to `allowed_commands` on a consistent completed issue only when such an operation is available.

#### Scenario: settled entry remains inspectable

Given a consistent completed source whose entry is delivered,
When the Assistant reads status,
Then it exposes the delivered record and its exact retry but offers no conflicting new outcome, with no writes or queue step.

#### Scenario: inconsistent source

Given a completed issue with conflicting trusted learning records,
When status or an outcome command reads it,
Then it reports the inconsistency without offering or making a new outcome write, preserving only the existing read and identified-retry guidance.

## Default-branch comparisons
Status: implemented

### CLI-COMPARE-1: Current remote comparison commit

WHEN a lifecycle command compares against the default branch, the system SHALL use its current commit read from GitHub with that exact commit available locally, reporting any fetch failure rather than treating a missing object as unrelated history.

#### Scenario: comparison commit absent locally

Given GitHub's current default-branch commit is absent from the local clone,
When a lifecycle command computes its comparison,
Then it fetches that commit and compares against it rather than the stale local default branch.

#### Scenario: default branch moves during the fetch

Given a lifecycle command has read GitHub's default-branch commit for its comparison,
When the remote branch moves before the local fetch finishes,
Then the comparison uses the exact commit it read and fetched.

## Human input operations
Status: implemented

The pause, notification and answer payloads are defined in
[Delivery records](delivery-records.md#human-intervention-ordering). Native messaging and question forms remain host
actions performed by the Lead; the CLI records evidence and orders obligations, never fabricates UI state.

### CLI-INPUT-1: Pause declares a case, not a completed notification

WHEN `pause` accepts a direct-human case, the CLI SHALL record the required Assistant notification and return that notification as the next host action, without reporting the native form as already opened.

#### Scenario: pause succeeds

Given a Working Lead needing a boundary expansion,
When it pauses with the case and a reason stating the decision needed, the question staying in its own chat,
Then the result identifies the notification obligation and does not claim that a message was sent or a form is blocking.

#### Scenario: ordinary clarification submitted

Given a Lead asking a question another agent can answer from existing authority,
When it submits that as a pause case,
Then the CLI refuses with `reason-missing`, leaving Working and the contract unchanged.

### CLI-INPUT-2: Verified report permits the next form action

WHEN `report` verifies evidence of the completed Assistant notification for an observed Input needed pause, the CLI SHALL offer the Input needed rename followed by opening the native form in the recorded Lead chat.

#### Scenario: notification recorded

Given Input needed and a notification already sent to the recorded Assistant route,
When `report` records that notification,
Then the result offers the native form as a future host action only after the rename, not a completed action.

#### Scenario: queue release not observed

Given a pending pause request whose observed lane is Merging,
When reporting guidance is returned,
Then it does not offer a blocking form until Input needed and the notification report are verified.

### CLI-INPUT-3: Record an answer separately from resume

WHEN the same Lead runs `answer --answer FILE` with a valid human answer stated by its decision summary in Input needed after the verified prior notification report, or an authorized delegated Budget extension in Working, the CLI SHALL write the corresponding answer record without a lane transition, keeping no copy of the human's words.

#### Scenario: human answer ready for amendment

Given Input needed with the human response available from the Lead's native form,
When `answer --answer FILE` records the pause event, the amendment need and the decision summary,
Then the issue stays Input needed, its reportable answer is available to the Assistant before amendment and private local state holds no copy of the response.

#### Scenario: extension within existing delegation

Given a Working Lead with an authorized extension within an existing scoped budget delegation,
When it records that extension answer,
Then the issue stays Working without a human form or changed contract revision.

### CLI-INPUT-4: Resume verifies the response and revision

WHEN the same Lead resumes a human pause, the CLI SHALL require the verified prior notification report and a resolving answer referencing the previously recorded human response and, when that response states `amendment: required`, an approved amendment on the current revision whose source cites it.

#### Scenario: intent changed without amendment

Given a recorded human answer changing intent, stating `amendment: required`, but no approved amendment,
When the Lead attempts resume,
Then it refuses with `revision-mismatch`, preserving Input needed and the same owner.

#### Scenario: cited agent clarification is no human response

Given only an agent's cited clarification rather than a human response to the pause,
When the Lead attempts resume,
Then it refuses with `answer-missing`.

#### Scenario: answer or resume skips notification

Given a paused Lead without a verified notification report for that pause,
When it submits `answer` or `resume`,
Then it refuses with `invalid-report`, preserving Input needed, ownership, the unresolved pause and reporting flag without writing an answer.

## Review-card output
Status: implemented

Filing returns the initial generated card; `assistant --issue N card` reads it again at any stage. The Assistant
presents its summary as plain chat text under
[Contracts and kinds](../../product-specs/factory/contracts.md#contract-proposal-review), not as a separate review UI.

### CLI-CARD-1: Successful filing includes the generated card

WHEN filing verifies the issue's exact body and Draft Project lane, its single JSON result SHALL include `review_card`, a Markdown string generated by the CLI for that issue and validated revision.

#### Scenario: generated filing output

Given a valid body of any Kind and an explicit title,
When `assistant file --title TITLE --body FILE` succeeds,
Then the exit code is 0 and its JSON result contains a readable `review_card` for the created issue, ready to show as plain chat text.

### CLI-CARD-2: Card content identifies the reviewed contract

The generated review card SHALL retain the one-screen contract summary with rows for Issue (number, link, title and assigned milestone if any), Goal, Kind, Decided, In scope, Out of scope, Acceptance criteria, References and Tier and Budget, adding only the configured tier model, the Budget's basis and recorded delivery rows defined in [Delivery records](delivery-records.md#review-card-projection).

#### Scenario: linked summary

Given a filed contract with a validated exact body,
When its card is generated,
Then the Issue row names and links that issue and the remaining rows summarize that revision in contract order, including each criterion and its judge without inventing scope or decisions.

#### Scenario: changed proposal identity

Given the human requested changes to a filed proposal,
When its revised validated contract is summarized again,
Then the updated card retains the same issue number and link and describes the new revision rather than a detached draft or a second issue.

### CLI-CARD-3: Failed filing cannot emit a successful card

IF filing cannot verify creation, the exact body or the Draft Project lane, THEN its result SHALL omit `review_card` and report the refusal or partial failure using the existing lifecycle error contract.

#### Scenario: validation refusal

Given an invalid contract body,
When filing validates it,
Then it refuses before issue creation with no `review_card`.

#### Scenario: partial Project failure

Given creation returned an issue number and URL but a subsequent Project write or verification fails,
When filing reports its partial result,
Then it exits 3 with `changed` true, the known issue identity and intake recovery guidance, without `review_card` or a claim that review can proceed.

#### Scenario: creation unavailable

Given issue creation fails without a verified issue identity,
When filing reports the failure,
Then it reports the unavailability explicitly without a card or a fabricated number or URL.

### CLI-CARD-4: Read a filed card independently of its lane

WHEN `assistant --issue N card` reads a filed contract's exact current issue body and its recorded delivery facts, the CLI SHALL return a successful lifecycle JSON result with `command: "card"`, `changed: false`, `validated` naming that body's revision and `review_card` holding the generated Markdown, independently of lane and open or closed issue state.

#### Scenario: Approved card read

Given an Approved filed contract with approval and a reservation,
When the Assistant runs `card`,
Then it exits 0 with that revision's generated `review_card` and `changed: false`, without writes or a queue step.

#### Scenario: closed contract without a board item

Given a filed contract closed as duplicate or not planned and removed from the Project,
When the Assistant runs `card`,
Then it returns the card even though the issue has no Project lane.

### CLI-CARD-5: Read-only availability survives lifecycle restrictions

The Assistant's `allowed_commands` SHALL include `card` in every lane and after closing, including `Closed, not delivered` and inconsistent lifecycle state, without authorizing any state-changing command.

#### Scenario: inconsistent lane does not require repair to read

Given a filed contract whose trusted records and body are readable but whose lane is inconsistent,
When the Assistant runs status and then card,
Then status offers `card` and the card read reports the observed discrepancies without repairing them or treating inconsistency as acceptance.

### CLI-CARD-6: Failed card reads surface errors

IF the card command cannot read or validate the current filed contract or read its trusted records, including malformed trusted records, THEN the CLI SHALL omit `review_card` and report the existing refusal or unavailability explicitly without writes.

#### Scenario: record read unavailable

Given a filed contract whose issue comments cannot be read,
When the Assistant requests its card,
Then it reports unavailability rather than a contract-only card that could conceal recorded delivery facts.

#### Scenario: malformed trusted record

Given a filed contract with a malformed trusted delivery record,
When the Assistant requests its card,
Then it reports the malformed record through the existing lifecycle error contract without generating a successful card.

#### Scenario: candidate is not the filed revision

Given a candidate body that is not the issue's current filed body,
When the Assistant wants a card for that candidate,
Then the card command accepts only the issue number, not a candidate body, and reads the filed revision instead.

## Retries
Status: implemented

### CLI-RETRY-1: Completed retry

WHEN a transition command (`approve`, `queue`, `pause`, `resume`, `complete`, `shelve`) is repeated after every
write of its recorded operation landed, the system SHALL return success with `changed` false and that operation's
record as evidence, writing nothing.

#### Scenario: queue run twice

Given a `queue` whose checkpoint, stamp, lane and label all landed,
When the Lead runs `queue` again,
Then the result is `ok` with `changed` false and the same `operation`.

### CLI-RETRY-2: Partial retry

WHEN a command whose recorded operation has unfinished writes is run again, the system SHALL reuse that operation's
record and perform only the remaining writes.

#### Scenario: lane write retried

Given a `resume` whose answer checkpoint landed but whose lane is still Input needed,
When the Lead runs the same `resume` again,
Then no second answer checkpoint is written and the lane becomes Working.

### CLI-RETRY-3: Verified writes

WHEN a lifecycle command writes a record, lane, label, commit status or draft state, it SHALL count the write as
done only once a readback matches, `queue` re-reading a lagging readback every 2 seconds for up to 60 seconds.

#### Scenario: lagging label readback

Given GitHub shows the new queue label only 10 seconds after `queue` adds it,
When `queue` verifies the label,
Then it succeeds without refusing.

## Context proof
Status: implemented

### CLI-CONTEXT-1: Lead worktree

IF a `lead` command runs outside a registered linked worktree of the configured repository on a symbolic branch other
than the default branch, THEN it SHALL refuse `wrong-context`.

#### Scenario: Lead command in the primary checkout

Given the primary checkout,
When `splice.py lead --issue 4 status` runs,
Then it refuses `wrong-context`: lead runs only in a registered linked worktree.

### CLI-CONTEXT-2: Lead binding

IF a `lead` command other than `start`, or `status` on an Approved issue, runs in a worktree whose branch is not bound
by exactly `branch.<branch>.<issueBindingKey> = N` to its issue, or whose start checkpoint binds another worktree or
branch, THEN it SHALL refuse `wrong-context`.

#### Scenario: worktree bound to another issue

Given a worktree whose branch is bound to issue 5,
When `splice.py lead --issue 4 proof --results FILE` runs there,
Then it refuses `wrong-context`.

### CLI-CONTEXT-3: Assistant checkout

IF an `assistant` command runs anywhere but the primary checkout of the configured repository, THEN it SHALL refuse
`wrong-context`.

#### Scenario: Assistant command in a Lead worktree

Given a linked worktree,
When `splice.py assistant --issue 4 status` runs,
Then it refuses `wrong-context`.

### CLI-CONTEXT-4: Version skew

IF the checkout's SPLICE is older than the pin on the default branch, THEN a lifecycle command SHALL refuse
`version-skew`, telling the human to pull the default branch and start a new chat.

#### Scenario: checkout behind main

Given `origin/main` pinning SPLICE 1.4.0 and a checkout holding SPLICE 1.3.0,
When `splice.py assistant --issue 4 status` runs,
Then it refuses `version-skew`: this checkout has SPLICE 1.3.0 but main pins 1.4.0, pull main and start a new chat.

## Refusal codes
Status: implemented

A lifecycle refusal carries one of these codes:

| Code | Meaning |
|---|---|
| `illegal-transition` | The command is not legal from the observed lane |
| `wrong-context` | Wrong checkout, worktree, branch binding or start token; `start` outside a fresh linked worktree |
| `version-skew` | The checkout's SPLICE is older than the default branch's pin: pull it and start a new chat |
| `untrusted-author` | `gh` is authenticated as a login outside `delivery.trustedAuthors`, so the command writes no record |
| `model-mismatch` | With execution profiles: the tier lacks a model, effective availability cannot be verified at dispatch or the observed session model is unreadable or differs from the reserved selection at start; reasoning effort never refuses |
| `owner-conflict` | Another owner, reservation, binding or approval exists |
| `state-unavailable` | A read or write failed or is ambiguous; nothing is assumed |
| `revision-mismatch` | The exact contract digest differs from the acknowledged or named revision |
| `approval-missing` | No recorded approval source for this digest, or an authority the contract's Kind does not allow |
| `invalid-contract` | The body fails contract validation, or a criterion is workflow-owned |
| `kind-change`, `classification-change` | The Kind (or the old form's classification) differs from the approved one without an approved amendment |
| `no-pr-kind`, `evidence-outcome` | `queue` on a contract that produces no PR |
| `post-merge-evidence` | A criterion is provable only after merge |
| `blocked-dependency` | An open blocker blocks the issue |
| `grouping-parent` | `dispatch` or `start` on an issue with sub-issues |
| `upgrade-not-idle` | `dispatch` or `start` of a SPLICE upgrade, or its lane naming migration, while another issue is reserved, Working, Input needed or Merging |
| `upgrade-active` | `dispatch` or `start` of another issue while a SPLICE upgrade is reserved, Working, Input needed or Merging |
| `children-unaccepted` | `close-parent` on an issue with no sub-issue, or with one open or closed as not planned or duplicate |
| `invalid-plan` | Proof results are malformed or name criteria or subjects outside the contract |
| `fix-requirements-missing` | An `afk-fix` proof names no valid restored or pull-request-added requirements, lacks a named-scenario-to-passing-marked-test mapping for any named requirement, or breaks `no-behavior-change` |
| `spec-review-missing` | A proof's `spec_reviews` are malformed, name a feature the spec check does not list under `changed implemented features`, lack a `mirrors` or `differs` verdict for a listed feature, or keep a `differs` feature `implemented` |
| `decision-record-missing` | `complete` of a `hitl-decide` contract without a decision record its passing human criterion cites |
| `dirty-worktree` | Uncommitted changes |
| `splice-core-edited` | `proof`, `queue` or premerge on a head keeping the default branch's pin whose SPLICE-owned files differ from the default branch's; `proof` or `queue` keeping the pin with a thin workflow calling SPLICE's reusable workflows remotely; `proof` or `queue` moving the pin when the target release's own `install --check` fails |
| `invalid-pr` | Not exactly one open PR from this branch to the default branch closing only this issue |
| `proof-missing` | No current passing proof for every criterion or required local command |
| `proof-stale` | Proof predates the revision, the own diff changed, or a human sign-off predates its latest review pause |
| `reason-missing` | `pause` without a reason, next actor or one of the five direct-human cases |
| `answer-missing` | `answer` or `resume` without the required decision summary or prior human response |
| `not-evidence-only` | `complete` on a contract that merges a PR |
| `unresolved-wait` | An unsettled pause blocks the command |
| `queue-active` | A queue entry, slot or PR run is still active |
| `invalid-report` | The report body is empty or malformed, or no Assistant destination was recorded |
| `report-missing` | No report is owed |
| `invalid-learnings` | The learnings body is malformed, names SPLICE core other than as `fix_owner: splice`, or differs from recorded learnings; or a `learning-outcome` names no SPLICE entry, an unknown result, a `reported` source other than an issue link on SPLICE's repository or an entry already settled otherwise |
| `budget-reached` | Spend reached the effective Budget |
| `budget-unavailable`, `invalid-budget` | A budget pause without readable spend or valid estimates; a malformed or too-low extension; a Budget outside its Tier's range without `--budget-reason` |

### CLI-REFUSE-1: Inconsistent state

WHILE an issue's observed state is inconsistent or unavailable, the system SHALL offer only `status` plus the
identified retry of an incomplete operation of the same role, or Approved approval repair, and the Assistant's
read-only `card` command in `allowed_commands`.

#### Scenario: incomplete queue operation

Given a `queue` operation whose checkpoint landed but whose stamp and lane writes did not,
When the Lead runs `status`,
Then `consistent` is false and `allowed_commands` is `["status", "queue"]`.

### CLI-REFUSE-2: Unavailable selection

IF the effective model cannot be verified available, THEN dispatch SHALL refuse with `model-mismatch` and personal recovery guidance without publishing access details.

#### Scenario: unavailable override

Given a retired personal model and an available shared default,
When dispatch checks the effective choice,
Then it names `/splice-preferences` for recovery without exposing the inventory, reserving the default or silently clearing the override.

## Tool commands
Status: implemented

### CLI-TOOL-1: CI actions

WHEN a `ci` action finishes, it SHALL print one JSON object and exit 0, or print `{"blocked": reason}`, write the
reason to standard error and exit 2, adding an error annotation on the run for `full-candidate`, `preview-tag`,
`promote-candidate`, `promote`, `full-failure` and `failure-ready`.

#### Scenario: promote refused

Given a preview whose full run failed a suite,
When `splice.py ci promote-candidate --tag v1.2.0-preview.3` runs,
Then it prints `{"blocked": ...}`, annotates `Preview cannot be promoted` and exits 2.

### CLI-TOOL-2: Doctor lines

WHEN `doctor` runs in an installed repository, it SHALL print one JSON line `{"check", "ok", "detail"}` per readiness
check, any applicable advisory `recommendation` lines and no `finalize-setup` line, and exit 1 when any check fails, else 0.

#### Scenario: missing labels

Given a configured repository lacking the `queued-for-ci` label,
When `splice.py doctor` runs,
Then the `labels` line has `ok` false naming `queued-for-ci` and the exit code is 1.

### CLI-TOOL-3: Previews until apply

WHEN `install`, `setup`, `upgrade`, `github-setup` or `clean` runs without `--apply`, it SHALL report every change it
would make and write nothing.

#### Scenario: install preview

Given a repository without SPLICE,
When `/splice-init` runs the fetched release's `splice.py install --commit SHA` without `--apply`,
Then it prints one line per file with its planned action and `applied` false, then a summary
`preview (rerun with --apply)`, and the working tree is unchanged.

### CLI-TOOL-4: Read-only plan

WHEN `plan` runs, it SHALL print one JSON object and write nothing, or print `{"state": "blocked", "reason"}` and
exit 2 when the test plan or repository cannot be read.

#### Scenario: explain sample paths

Given a valid test plan,
When `splice.py plan --explain docs/a.md src/b.py` runs,
Then it prints, per path, its area and the PR, full and local suites it selects, and exits 0.

### CLI-TOOL-5: Usage export

WHEN `usage` runs, it SHALL write every trusted usage record as one CSV row under a header of the usage fields, to
standard output or to `--output FILE` followed by one JSON line `{"state": "written", "output", "rows"}`, reading the
repository's issue comments in one paginated read.

#### Scenario: export since a date

Given usage records recorded on 2026-05-01 and 2026-06-10,
When `splice.py usage --since 2026-06-01` runs,
Then the CSV holds only the 2026-06-10 record.

### CLI-TOOL-6: Learnings dry run

WHERE `learnings` runs with `--dry-run`, it SHALL read and render the digest without writing any issue, label or
comment.

#### Scenario: dry run

Given two issues closed as completed without the collected label,
When `splice.py learnings --dry-run` runs,
Then it prints state `dry-run` with the rendered digest body, and no issue changes.

## Release action names
Status: implemented

These names implement [CI and releases](../../product-specs/factory/ci-and-releases.md#release-naming).
Canonical actions are `ci promote-candidate` for read-only qualification and `ci promote` for publication;
`--tag` selects manual publication, while the comment caller supplies the exact `/promote` event.
The previewed `upgrade` migration rewrites earlier action calls without retaining aliases or changing release checks.

### CLI-TOOL-7: Canonical release actions replace earlier names

The `ci` command SHALL expose release qualification as `promote-candidate` and publication as `promote`, with earlier action calls rewritten by the previewed `upgrade` migration rather than accepted as aliases, preserving arguments, JSON result shapes, exit codes and release checks with canonical promotion wording.

#### Scenario: migrated verification call

Given an earlier qualification call migrated by upgrade,
When the caller runs `ci promote-candidate` with the same preview and arguments,
Then it produces the same verification outcome and JSON shape, any refusal uses promotion wording, and the earlier action name is not accepted.

#### Scenario: migrated publication call

Given a disposable repository holding a qualifying preview and an earlier publication call migrated by upgrade,
When the caller runs `ci promote` with the same arguments,
Then it publishes the release version on the preview's exact commit without tests, version-file edits, tag moves or acceptance of the earlier action name.

## Installation setup previews
Status: implemented

Installation creates a new Project titled `SPLICE - <repository name>` without a title question. An explicit number is only a reinstall onto an already SPLICE-shaped
Project with its Status-grouped Board already present. Maintenance of the configured SPLICE Project remains available for setup and repair, not adoption of
another board. The installer exposes the number as `--project-number`; `github-setup project` uses `--number`.
Neither installation entry point accepts the adoption options `--lane-map` or `--confirm`.

### CLI-SETUP-1: Preview before configuration exists

WHEN `/splice-init` previews label and Project setup before installation, the fetched release's `github-setup` commands SHALL accept the proposed installation configuration without requiring `.splice/config.json` to exist.

#### Scenario: fresh checkout

Given a Git repository without `.splice/config.json`,
When `/splice-init` invokes the fetched release's GitHub setup previews,
Then those steps describe the proposed labels and Project changes without a missing-configuration error or writing configuration.

### CLI-SETUP-2: New Project without a number

WHEN `github-setup project` runs without a number or a recorded SPLICE Project, it SHALL propose creating a new SPLICE Project rather than selecting any linked Project.

#### Scenario: one linked candidate

Given exactly one linked Project and no recorded Project,
When `github-setup project` previews without `--number`,
Then it proposes a new SPLICE Project and leaves the linked Project unselected and unchanged.

#### Scenario: zero or several linked candidates

Given either no linked Project or several linked Projects, and no recorded SPLICE Project,
When `github-setup project` previews without `--number`,
Then it proposes a new SPLICE Project without an existing-Project selection prompt or any writes.

#### Scenario: configured SPLICE Project is maintained

Given a recorded SPLICE Project,
When `github-setup project` previews without `--number`,
Then it previews maintenance of that recorded Project rather than creating a duplicate or selecting another linked Project.

### CLI-SETUP-3: Board creation uses the Status field as columns

WHEN Project setup at installation step 2.4 or approved maintenance of the configured SPLICE Project creates a missing Status board, it SHALL use the GitHub Project views REST API with `name: "Board"`, `layout: "board"` and `vertical_group_by` containing that Project's numeric Status field ID.

#### Scenario: board columns set explicitly

Given a new SPLICE Project or a configured SPLICE Project being maintained, with a Status field and no board view using it as columns,
When `github-setup project --apply` creates the previewed view,
Then the saved view has board layout and its vertical grouping field is that Project's Status field.

### CLI-SETUP-4: Label metadata read for preview

WHEN `github-setup labels` builds its preview, it SHALL compare existing labels' colors and descriptions with the desired metadata rather than treating every existing name as an update.

#### Scenario: matching label

Given an existing process label whose color and description match,
When the label preview is produced,
Then its action is `unchanged`.

### CLI-SETUP-5: Read both alerts settings for preview

WHEN `github-setup alerts` builds its preview, it SHALL read the current alerts and automated security fix settings before deciding whether either needs a change.

#### Scenario: desired settings already present

Given alerts enabled and automated security fixes disabled,
When the alerts preview is produced,
Then it reports `unchanged` for each setting rather than unconditional enable and disable actions.

### CLI-SETUP-6: Reinstall selection is read-only

WHEN `/splice-init --project-number N` or an explicit `github-setup project --number N` installation step selects an existing Project, setup SHALL validate its exact six SPLICE Status lanes, required field definitions and existing Status-grouped Board before accepting it unchanged as a reinstall target.

#### Scenario: valid numbered reinstall

Given a numbered Project with exactly the six SPLICE Status options, required fields with their required types and options, and a Status-grouped Board,
When the installation previews and applies that selection,
Then the configuration records its existing Project, field and option IDs without modifying its fields, views, cards or delivery records.

#### Scenario: table-only reinstall is refused

Given a numbered Project with exactly SPLICE's six lanes and required fields but only a table view,
When installation validates that selection,
Then it refuses without changing any view and guides the caller to omit the number for a complete new Project, rather than leaving Board repair to later maintenance.

### CLI-SETUP-7: Non-SPLICE reinstall refusal

IF an explicitly numbered installation Project does not already satisfy the SPLICE lane, field and Status-grouped Board contract, THEN setup SHALL refuse before any installation write with guidance to omit the number and create a new SPLICE Project.

#### Scenario: refuse lane conversion

Given a numbered Project with non-SPLICE Status options,
When either installation entry point previews or applies that number,
Then it refuses with new-Project guidance without a mapping preview, Status-option edits, card moves, record migration or file writes.

#### Scenario: refuse field conversion

Given a numbered Project with SPLICE lanes but missing required fields or incompatible field types or options,
When either installation entry point previews or applies that number,
Then it refuses with new-Project guidance without creating or changing any field or other installation resource.

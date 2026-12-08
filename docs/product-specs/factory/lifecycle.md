---
type: product-spec
domain: factory
summary: "How a delivery moves through its six lanes, from dispatch to closure, through lifecycle commands that check the facts and refuse otherwise."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/learnings.md"]
---

# Delivery lifecycle

Every delivery issue lives in one lane of the delivery Project's Status field. The Factory Assistant and the Delivery
Lead move it only through the lifecycle commands of `splice.py assistant` and `splice.py lead`; everything inside
Merging is the queue step's ([CI and releases](ci-and-releases.md)). The rules each role follows are in
[Factory Assistant](factory-assistant.md) and [Delivery Lead](delivery-lead.md); the local proof a diff requires is
in [Test plan](test-plan.md).

## Lanes
Status: implemented

The six lanes and who moves work between them: the Assistant owns Not ready and Ready, the Lead owns Running and
Needs input, the queue step owns Merging and merges into Completed; a `hitl-decide` Lead completes from Running.

### LIFE-LANE-1: Six lanes

The system SHALL keep each delivery issue in exactly one of the lanes Not ready, Ready, Running, Needs input, Merging and Completed, and treat the lane, not the existence of a pull request, as the lifecycle state.

#### Scenario: draft pull request while running

Given a Running issue whose Lead opened a draft pull request,
When the Lead runs `status`,
Then the state is Running and no lane change happened because of the pull request.

### LIFE-LANE-2: Role-owned transitions

IF a lifecycle command is not a legal transition from the issue's observed lane for the role that runs it, THEN the lifecycle CLI SHALL refuse with `illegal-transition` and write nothing.

#### Scenario: queue from Needs input

Given a Needs input issue whose Lead paused it,
When the Lead runs `queue` for it,
Then the command refuses with `illegal-transition` and the issue stays Needs input.

### LIFE-LANE-3: Closed, not delivered

WHEN an issue is closed as a duplicate or not planned and has no item in the delivery Project, `status` SHALL report the terminal state `Closed, not delivered` and allow only `status`.

#### Scenario: duplicate removed from the board

Given an issue closed as a duplicate whose Project item was removed,
When either role runs `status`,
Then the state is `Closed, not delivered`, it is never counted as completion and the only allowed command is `status`.

## Filing contracts
Status: implemented

The engine adds contracts to the configured delivery Project and writes its Status field itself, without relying
on GitHub Project auto-add workflows. Filing precedes proposal review and is neither approval nor dispatch.

### LIFE-FILE-1: File onto the board

WHEN the Assistant runs `assistant file --title TITLE --body FILE` with a valid contract, the CLI SHALL create the issue with that body and place it in the configured delivery Project's Not ready lane.

#### Scenario: a newly filed contract

Given a valid contract body and a configured delivery Project,
When the Assistant files it,
Then the issue has that exact body and a Project item in Not ready, ready for a separate approval.

#### Scenario: invalid contract

Given a body that is not a valid contract,
When the Assistant files it,
Then the command refuses before creating an issue.

#### Scenario: Project write fails after creation

Given an issue was created but adding its Project item fails,
When filing reports the failure,
Then the result identifies the created issue and directs recovery through `assistant intake --issue N` rather than another filing.

### LIFE-FILE-2: Explicit title

The filing CLI SHALL require `--title TITLE` and use its value exactly as the issue title, without deriving a title from Goal or adding a title field to the contract body.

#### Scenario: explicit title differs from Goal

Given a contract body and an explicit title different from its Goal,
When the Assistant files it,
Then the issue uses the explicit title exactly and the body is unchanged.

#### Scenario: omitted title

Given a valid body file but no `--title`,
When the Assistant invokes `assistant file --body FILE`,
Then argument validation fails before issue creation.

### LIFE-FILE-3: Filing owns the review card

WHEN `assistant file --title TITLE --body FILE` verifies the created issue in Not ready, the CLI SHALL generate and output that issue's linked contract review card.

#### Scenario: filing returns the card

Given a valid contract and a configured delivery Project,
When filing succeeds,
Then the result includes the generated card naming and linking the created Not ready issue, with no approval, reservation or dispatch granted.

#### Scenario: creation fails

Given issue creation fails,
When filing returns,
Then it reports the failure explicitly and supplies no successful proposal card or invented issue identity.

#### Scenario: partial filing

Given creation succeeded but the Project write or final readback failed,
When filing returns,
Then it reports the created issue and unfinished work explicitly, directs intake recovery on that same issue and supplies no successful review card before Not ready is verified.

### LIFE-INTAKE-1: Intake an externally filed contract

WHEN the Assistant runs `assistant intake --issue N` for an open contract without delivery history or a pull request and with no lane or in Not ready, the CLI SHALL ensure its Project item is in Not ready without resetting an existing delivery.

#### Scenario: filed outside SPLICE

Given an open contract created outside SPLICE with no delivery Project item,
When the Assistant runs intake,
Then the engine adds the Project item and sets its Status to Not ready.

#### Scenario: retry after adding the item

Given intake added the Project item but did not yet set its Status,
When the Assistant retries intake,
Then it reuses that item and sets Not ready.

#### Scenario: already intaken

Given a contract in Not ready without delivery history,
When the Assistant retries intake,
Then the command succeeds without additional writes.

#### Scenario: existing delivery

Given a contract already approved into Ready,
When the Assistant runs intake,
Then intake refuses without changing its lane.

### LIFE-APPROVE-1: Missing item guidance

IF approval is requested for an issue without a delivery Project item, THEN `approve` SHALL refuse with guidance naming `assistant intake --issue N`.

#### Scenario: approving an unboarded contract

Given a valid contract filed without a Project item,
When the Assistant requests approval,
Then it refuses with `illegal-transition`, names intake and writes nothing.

### LIFE-STATUS-7: Contracts missing from the board

WHEN either role runs `status`, the CLI SHALL list open valid contracts missing a delivery Project item with their issue numbers and intake commands.

#### Scenario: contract and notification outside the board

Given an open unboarded contract, an unboarded notification and a contract already on the board,
When the Assistant reads status,
Then only the unboarded contract appears in `unboarded_contracts` and no writes occur.

## Dispatch
Status: implemented

### LIFE-DISPATCH-1: Reservation with a one-time start token

WHEN the Assistant runs `dispatch --assistant LINK` on an approved Ready issue, the Assistant CLI SHALL record a reservation naming that Assistant chat, add the taken label, and print a new single-use start token once while recording only its digest.

#### Scenario: dispatching a Ready issue

Given a Ready issue with an approval of its current contract and no open prerequisite,
When the Assistant runs `dispatch --assistant` with its chat link,
Then the result prints a token, the issue carries a reservation checkpoint holding the token's digest and the originating Assistant chat, and the issue stays Ready.

### LIFE-DISPATCH-2: Dispatch needs approval and no open blocker

IF the issue's current contract has no recorded approval, an open blocker blocks it, or a Lead already started it, THEN `dispatch` SHALL refuse without recording a reservation; only open blockers refuse, so a blocker closed as not planned or duplicate no longer blocks.

#### Scenario: blocked issue

Given a Ready issue blocked by an open issue,
When the Assistant runs `dispatch --assistant`,
Then the command refuses with `blocked-dependency` and no token is printed.

#### Scenario: blocker closed as not planned

Given a Ready issue whose only blocker was closed as not planned,
When the Assistant runs `dispatch --assistant`,
Then the command reserves the issue and prints a token.

### LIFE-DISPATCH-3: A new dispatch voids an unused token

WHEN the Assistant dispatches a reserved issue that no Lead started, the Assistant CLI SHALL record a new reservation whose token replaces the earlier one.

#### Scenario: Lead never created

Given an issue dispatched once whose Lead was never created,
When the Assistant dispatches it again and a Lead runs `start` with the first token,
Then `start` refuses with `wrong-context`.

### LIFE-DISPATCH-4: Lead chat recorded

WHEN the Assistant runs `dispatch --lead LINK` on a reserved or started issue, the Assistant CLI SHALL record that chat link as the issue's Lead chat without changing the lane.

#### Scenario: Lead chat recorded after start

Given an issue its Lead already started with its token,
When the Assistant records the Lead chat link,
Then the issue stays Running and the recorded chat is the one later offered for archiving.

## SPLICE upgrades run alone
Status: implemented

A SPLICE upgrade contract carries the upgrade label (`labels.upgrade`, default `splice-upgrade`). Upgrading changes
the SPLICE every Lead runs, so it starts only when no other delivery is in progress and keeps other deliveries from
starting until it completes ([Installation and doctor](installation.md)).

### LIFE-UPGRADE-1: An upgrade dispatches only when idle

IF an issue carrying the upgrade label is dispatched while another issue is reserved (Ready with a dispatch reservation), Running, Needs input or Merging, THEN `dispatch` SHALL refuse with `upgrade-not-idle`, naming those issues, without recording a reservation.

#### Scenario: delivery in progress

Given an approved SPLICE upgrade issue and another issue in Merging,
When the Assistant runs `dispatch --assistant` on the upgrade,
Then the command refuses with `upgrade-not-idle`, naming the issue in Merging.

#### Scenario: a Lead about to start

Given an approved SPLICE upgrade issue and another issue dispatched whose Lead has not started yet,
When the Assistant runs `dispatch --assistant` on the upgrade,
Then the command refuses with `upgrade-not-idle`, naming the reserved issue.

### LIFE-UPGRADE-2: Nothing else dispatches during an upgrade

IF another issue is dispatched while an issue carrying the upgrade label is reserved, Running, Needs input or Merging, THEN `dispatch` SHALL refuse with `upgrade-active`, naming the upgrade issue.

#### Scenario: upgrade running

Given a SPLICE upgrade issue in Running,
When the Assistant runs `dispatch --assistant` on another approved Ready issue,
Then the command refuses with `upgrade-active` until the upgrade is Completed.

### LIFE-UPGRADE-3: Start re-checks the window

WHEN a Lead runs `start` on an issue, the system SHALL apply the same upgrade window as `dispatch`, refusing with
`upgrade-not-idle` or `upgrade-active` before recording the start checkpoint.

#### Scenario: work began after the upgrade was dispatched

Given a dispatched SPLICE upgrade issue and another issue that reached Running before the upgrade's Lead started,
When the upgrade's Lead runs `start`,
Then the command refuses with `upgrade-not-idle`, naming that issue, and records nothing.

## Start
Status: implemented

With execution profiles, `start` also checks the Lead's model against the contract's Tier
([Budget and usage](budget-and-usage.md#execution-profiles)).

### LIFE-START-1: The Lead binds its own worktree

WHEN a Lead runs `start --token T` with its issue's current unused token in a fresh linked worktree, the Lead CLI SHALL bind that worktree's branch to the issue, acknowledge the exact contract revision and move the issue to Running in one start checkpoint.

#### Scenario: starting a reserved issue

Given a reserved issue and a Lead in a fresh linked worktree,
When the Lead runs `start` with the token from its prompt,
Then the branch is bound to the issue, the issue is Running and one start checkpoint names the acknowledged revision.

### LIFE-START-2: Fresh worktree only

IF `start` runs in the primary checkout, on the default branch, on a branch already bound to an issue, with uncommitted changes, or on a branch with commits not on the default branch, THEN the Lead CLI SHALL refuse with `wrong-context` without binding.

#### Scenario: stale worktree

Given an unbound linked worktree whose branch carries a commit not on the default branch,
When a Lead runs `start` there with a valid token,
Then the command refuses with `wrong-context` and nothing is bound.

### LIFE-START-3: Token checked

IF `start` receives a token that is not the issue's current unused reservation token, THEN the Lead CLI SHALL refuse with `wrong-context` without binding.

#### Scenario: token already used

Given an issue already started with its token,
When another chat runs `start` with the same token,
Then the command refuses with `wrong-context` and no binding changes.

### LIFE-START-4: Lead commands stay in the bound worktree

IF a Lead command other than `start` and `status` runs anywhere but the worktree whose branch is bound to that issue, THEN the Lead CLI SHALL refuse with `wrong-context`.

#### Scenario: proof from another worktree

Given issue 41 bound to one worktree,
When `proof` for issue 41 runs in another worktree,
Then the command refuses with `wrong-context`.

## Planning parents
Status: implemented

Larger work is a grouping parent issue whose native sub-issues are the deliveries
([Factory Assistant](factory-assistant.md#decomposition)). The parent records the combined goal; only its sub-issues
are dispatched, and it closes only once every one of them is accepted.

### LIFE-PARENT-1: Grouping parents never dispatch

IF an issue has native sub-issues, THEN `dispatch` and `start` SHALL refuse it with `grouping-parent` without writing, `status` offering neither for it.

#### Scenario: approved parent

Given a Ready parent issue with an approval of its current contract and two sub-issues,
When the Assistant runs `dispatch --assistant` for the parent,
Then the command refuses with `grouping-parent`, no token is printed and `status` offers no `dispatch`.

### LIFE-PARENT-2: A parent closes on accepted children

WHEN the Assistant runs `close-parent --source TEXT` on an open grouping parent in Not ready or Ready whose every sub-issue is closed as completed, the Assistant CLI SHALL move the parent to Completed and close it as completed, after which `status` reports it consistent without an acceptance checkpoint.

#### Scenario: every child delivered

Given a Ready parent whose two sub-issues were both closed as completed,
When the Assistant runs `close-parent --source` with the human's go,
Then the parent is Completed, closed as completed, and its `status` is consistent.

### LIFE-PARENT-3: Cancelled children prove nothing

IF an issue has no sub-issue, or any of its sub-issues is open or closed as not planned or duplicate, THEN `close-parent` SHALL refuse with `children-unaccepted`, naming the open and the cancelled sub-issues, and write nothing.

#### Scenario: one child closed as not planned

Given a parent with one sub-issue closed as completed and one closed as not planned,
When the Assistant runs `close-parent`,
Then the command refuses with `children-unaccepted` naming the not-planned sub-issue, and the parent stays open in its lane.

### LIFE-PARENT-4: Closure offered once the children are accepted

WHILE an open grouping parent in Not ready or Ready is consistent and every one of its sub-issues is closed as completed, `status` SHALL offer the Assistant `close-parent`.

#### Scenario: last child merged

Given a parent whose last open sub-issue just merged,
When the Assistant runs `status` for the parent,
Then `allowed_commands` includes `close-parent`.

## Proof and queue
Status: implemented

### LIFE-PROOF-1: One proof record against the criteria

WHEN a Lead runs `proof --results FILE`, the Lead CLI SHALL check each result's criterion id and subject against the contract's Acceptance criteria table verbatim and record the results as one proof checkpoint for the Lead's own diff, refusing with `invalid-plan` otherwise.

#### Scenario: subject reworded

Given a contract whose criterion AC-1 has the Criterion text "Exports keep column order",
When the Lead records a result for AC-1 with a reworded subject,
Then the command refuses with `invalid-plan` and records nothing.

### LIFE-PROOF-2: Proof binds to the own diff and the contract revision

IF the contract revision or the pull request's own diff changed since the latest proof, THEN `queue` SHALL refuse with `proof-stale` until the affected criteria are proven again.

#### Scenario: amended contract

Given a Lead that recorded proof and then resumed on an amended contract revision,
When it runs `queue`,
Then the command refuses with `proof-stale`.

### LIFE-PROOF-3: Only proven work queues

WHEN a Lead runs `queue` on an `afk-` contract with a clean pushed head and current passing proof of every criterion, the Lead CLI SHALL push the head to the remote branch named after the issue number, open or reuse a draft pull request closing the issue, stamp the proven head and move the issue to Merging.

#### Scenario: queueing proven work

Given a Running `afk-deliver` issue 41 with current passing proof,
When its Lead runs `queue`,
Then remote branch `41` holds the head, a draft pull request closes issue 41 and the issue is Merging.

### LIFE-PROOF-4: Lagging readback

IF GitHub does not yet show the queued pull request when `queue` reads it back, THEN the Lead CLI SHALL re-read it for up to 60 seconds before refusing.

#### Scenario: slow readback

Given GitHub shows a newly opened pull request only after 10 seconds,
When the Lead runs `queue`,
Then the command succeeds without a refusal.

## Pause, report and resume
Status: implemented

Needs input is a rare, direct-human wait, paired with the waiting Lead chat's native input-needed badge. Agent
clarifications remain Running; they are neither pauses nor human questions. The applicable cases and question
content are defined in [Delivery Lead](delivery-lead.md#at-the-contracts-edge). A successful pause precedes the
Assistant notification, which precedes the native form; a record never claims an action not yet performed.

### LIFE-PAUSE-1: Pause names the direct-human case

WHEN a Lead runs `pause` on a Running issue, the Lead CLI SHALL require a reason, accountable next actor and one of the five direct-human cases before recording the pause and moving the issue to Needs input, refusing with `reason-missing` otherwise.

#### Scenario: pausing for a boundary conflict

Given a Running issue,
When its Lead pauses for a boundary expansion with a reason and the originating Assistant as notification recipient,
Then the issue is Needs input with a checkpoint naming the case and human decision needed, without claiming that notification or the form already happened.

#### Scenario: agent question is not a pause

Given a Running Lead whose question is answerable from an approved spec,
When it attempts to pause for ordinary agent clarification,
Then pause refuses with `reason-missing` without changing the lane or creating a human question form.

### LIFE-PAUSE-2: Pause while merging is a request

WHEN a Lead pauses an issue in Merging, the Lead CLI SHALL record a pause request that the next queue step applies by releasing the pull request to Running and then moving the issue to Needs input.

#### Scenario: pause during CI

Given an issue whose pull request is in CI,
When its Lead runs `pause`,
Then the lane stays Merging until the next queue step releases the pull request and applies Needs input.

### LIFE-PAUSE-3: Pause reports are tracked

WHILE a direct-human pause lacks a recorded report confirming notification to the originating Assistant, `status` SHALL raise the `pause-unreported` flag.

#### Scenario: unreported pause

Given a Lead that paused for the human and has not recorded its Assistant notification,
When either role runs `status`,
Then the flags include `pause-unreported` and the Lead's allowed commands include `report`.

### LIFE-PAUSE-4: Report records content and renames

WHEN a Lead records its pause report with `report --body FILE`, the Lead CLI SHALL require evidence of the already-sent Assistant notification before storing its content, clearing `pause-unreported` and returning the chat rename `INPUT #<issue> <title>`.

#### Scenario: pause reported

Given issue 900 titled "Fix quotes" in Needs input whose Assistant notification was sent,
When its Lead runs `report` with a body file,
Then the checkpoint carries the report text and completed notification, the result offers `INPUT #900 Fix quotes`, and the form remains the next host action, not an already-completed action.

#### Scenario: notification merely planned

Given a paused Lead with a report saying it intends to notify its Assistant,
When it records that report without evidence of a sent notification,
Then report refuses with `invalid-report` and `pause-unreported` remains raised.

### LIFE-PAUSE-5: Resume needs the answer

WHEN the same Lead runs `resume` on a Needs input issue, the Lead CLI SHALL require the verified prior Assistant-notification report, recorded quoted human answer and its source plus the approved contract or Budget amendment that answer requires (`amendment: required`, or a budget pause) before moving the issue to Running and returning `Lead #<issue> <title>`, refusing with `answer-missing` for a missing answer.

#### Scenario: resumed after input

Given issue 900 in Needs input with its human answer recorded from the waiting Lead's own chat with `amendment: none`,
When its Lead runs `resume` with the answer file,
Then the checkpoint carries the quote and its source, the issue is Running and the result renames the chat `Lead #900 Fix quotes`.

#### Scenario: expansion answered but not amended

Given a human answer authorizing boundary expansion recorded with `amendment: required` but the Assistant has not amended the contract,
When the same Lead attempts to resume,
Then resume refuses with `revision-mismatch` and preserves Needs input, the branch, evidence and ownership.

#### Scenario: amendment without the answer

Given an approved amended revision but no recorded quoted human answer to the pause,
When the Lead attempts to resume,
Then resume refuses with `answer-missing` rather than treating an amendment alone as the human's answer.

#### Scenario: notification report bypassed

Given a pause with no verified prior Assistant-notification report,
When the Lead attempts to record a human answer or resume,
Then the command refuses with `invalid-report`, preserving Needs input, the unresolved pause, reporting obligation and ownership without recording an answer.

### LIFE-PAUSE-6: Lead chat named at start

WHEN a Lead's `start` succeeds, the Lead CLI SHALL return the chat rename `Lead #<issue> <title>`.

#### Scenario: Lead starts

Given a reserved issue 900 titled "Fix quotes",
When its Lead runs `start`,
Then the result's final action renames the chat `Lead #900 Fix quotes`.

### LIFE-PAUSE-7: Form follows notification

WHEN a direct-human pause's notification report is verified and Needs input observed, the lifecycle instructions SHALL require the Lead to open the native question form in its own chat as the next question action.

#### Scenario: pause requested during CI

Given a pause request whose observed lane is still Merging,
When the queue has not yet released and applied Needs input,
Then the Lead does not open the blocking form or claim a native waiting badge yet.

### LIFE-PAUSE-8: Record an answer without resuming

WHEN the human answers the waiting Lead's form after verified Assistant notification, the lifecycle SHALL support recording the quoted answer with the Lead chat source while preserving Needs input for any Assistant amendment still required.

#### Scenario: Budget change awaits amendment

Given a Budget request beyond existing delegation answered in the Lead form,
When the Lead records that answer,
Then Needs input and the same owner are preserved until the Assistant amends and that Lead resumes.

### LIFE-PAUSE-9: Clarification is not a transition

WHEN the Lead and Assistant exchange a clarification grounded in existing authority, the lifecycle SHALL preserve Running and the current contract revision without creating pause, review or human-answer records.

#### Scenario: cited answer received

Given a Running Lead and a cited answer from its Assistant,
When the Lead uses that clarification inside the contract,
Then no Needs input transition or human input-needed form is introduced.

## Shelve
Status: implemented

### LIFE-SHELVE-1: Shelving returns work to Not ready

WHEN the Assistant runs `shelve --source LINK` on a Needs input issue, or on a Ready issue no Lead started, with nothing queued, the Assistant CLI SHALL move it to Not ready and void its reservation, start token and approvals while keeping its branch, pull request and evidence.

#### Scenario: shelve before start

Given a reserved Ready issue whose Lead never started,
When the Assistant runs `shelve` citing the human's decision,
Then the issue is Not ready, its token no longer starts a Lead and a new dispatch first needs a fresh approval.

### LIFE-SHELVE-2: Shelving needs a settled pause

IF the issue holds a started Lead in Ready, a pause request not yet applied, or an active queue entry or CI run, THEN `shelve` SHALL refuse and leave the lane unchanged.

#### Scenario: shelving work still in CI

Given a Needs input issue whose pull request still has an active CI run,
When the Assistant runs `shelve`,
Then the command refuses with `queue-active`.

## Complete and close
Status: implemented

### LIFE-CLOSE-1: Decide contracts complete without a pull request

WHEN the Lead of a `hitl-decide` contract runs `complete --contract REV --decision-record URL` with every criterion proven, the Lead CLI SHALL move the issue from Running to Completed and close it, with no pull request and no Merging.

#### Scenario: decision accepted

Given a Running `hitl-decide` issue whose `human:` criterion passed citing the decision record comment,
When its Lead runs `complete` with that comment's URL,
Then the issue is closed in Completed and `completion-unreported` is raised for its closure.

### LIFE-CLOSE-2: Completion reports are tracked

WHILE a Completed issue's acceptance has neither a completion report recorded by `close` nor an Assistant `ack`, `status` SHALL raise the `completion-unreported` flag.

#### Scenario: merged but not closed

Given an issue whose pull request merged and whose Lead has not run `close`,
When the Assistant runs `status`,
Then the flags include `completion-unreported` and no archive action is offered.

### LIFE-CLOSE-3: One closure command

WHEN the Lead of a Completed issue runs `close --learnings FILE --report FILE`, the Lead CLI SHALL record the closure learnings, the usage record and the completion report, in that order, the report carrying its content rather than a message link.

#### Scenario: closing a delivery

Given a Completed issue with no closure records,
When its Lead runs `close` with a learnings file and a report file,
Then the issue carries learnings, usage and report checkpoints in that order and `completion-unreported` clears.

### LIFE-CLOSE-4: DONE only after close, then the report last

WHEN `close` has recorded its three checkpoints, and not before, the Lead CLI SHALL offer the final actions renaming the chat `DONE #<issue>` and then sending the recorded report to the originating Assistant.

#### Scenario: rename offered after close

Given a Completed issue whose Lead ran `close`,
When the Lead runs `status`,
Then the closed action offers the `DONE #N` rename followed by the message to the originating Assistant.

### LIFE-CLOSE-5: Archive offered to the Assistant

WHEN a Completed issue's `close` or the Assistant's `ack` is recorded, Assistant `status` SHALL offer `archive_chat` for exactly the Lead chat recorded by `dispatch --lead`.

#### Scenario: archive on the report turn

Given a Lead that ran `close` and messaged the Assistant,
When the Assistant runs `status` in that turn,
Then the final action is `archive_chat` naming that Lead's chat.

### LIFE-CLOSE-6: Acknowledging a Lead that cannot close

WHEN the Assistant runs `ack --source EXPLANATION` on a Completed issue owing a completion report, the Assistant CLI SHALL record the explanation and clear `completion-unreported`.

#### Scenario: Lead chat deleted

Given a Completed issue whose Lead chat was deleted before `close`,
When the Assistant runs `ack` with the explanation,
Then `completion-unreported` clears and the archive action is offered.

## Status guidance
Status: implemented

`status` is read-only: it tells each role what it may do now and what proof will require, before any refusal.

### LIFE-STATUS-1: Allowed commands

WHEN either role runs `status --issue N --role lead|assistant`, the system SHALL report the lane, whether the observed state is consistent and the commands that role may run now, without writing anything.

#### Scenario: Assistant reads a Ready issue

Given an approved Ready issue,
When the Assistant runs `status`,
Then the result lists `dispatch` among the allowed commands and the issue is unchanged.

### LIFE-STATUS-2: Discrepancies

IF the observed state is inconsistent with the lane, THEN `status` SHALL list each discrepancy by name and allow only `status` and the identified retry, except validation and intake for an open contract without a lane, delivery history or a pull request.

#### Scenario: card left on a duplicate

Given an issue closed as a duplicate whose Project item remains outside Completed,
When either role runs `status`,
Then the discrepancies include `undelivered-card` and only `status` is allowed.

#### Scenario: contract not on the board

Given an open contract without a lane, delivery history or a pull request,
When the Assistant reads status,
Then the discrepancy names `assistant intake --issue N` and the allowed commands include `validate` and `intake`.

### LIFE-STATUS-3: Local proof shown before proof

WHEN a Lead runs `status` in its bound worktree, the Lead CLI SHALL list the local commands the test plan selects for its current committed own diff, with that head and base.

#### Scenario: diff selects a local suite

Given a Running issue whose own diff selects a suite with a local command,
When its Lead runs `status`,
Then the result lists that command before any proof is recorded.

### LIFE-STATUS-4: Proof results template

WHEN a Lead runs `status` on a Running issue, the Lead CLI SHALL provide a proof results template carrying each criterion's exact id and Criterion text, an empty evidence list and a command entry for each required local command.

#### Scenario: filling the template

Given a contract whose criterion AC-1 has the Criterion text "Exports keep column order",
When the Lead fills the template's verdicts, evidence and command counts and runs `proof`,
Then `proof` does not refuse for the subject or the evidence shape.

### LIFE-STATUS-5: Pull request and remote branch shown

WHILE an issue has a queued pull request, the Lead's `status` SHALL report that pull request's number and its remote head branch.

#### Scenario: after queue

Given a Lead whose local branch is `agents/x` and whose issue 779 was queued as pull request 900,
When the Lead runs `status`,
Then the result names pull request 900 and head branch `779`.

### LIFE-STATUS-6: Argument help states the expected value

The Lead CLI help SHALL state, for each argument, whether it takes a file path, a revision identifier or a literal value.

#### Scenario: resume answer help

Given the help for `resume`,
When the Lead reads the `--answer` argument,
Then it says the argument is a path to a JSON file and shows its shape.

## Cleanup of done work
Status: implemented

Nobody removes a delivery's worktree or branches by hand, and agents never clean up: a guarded sweep does, once the
issue is done.

### LIFE-CLEAN-1: Sweep on worktree creation

WHEN a linked worktree is created in a clone whose post-checkout hook `doctor` wrote, the hook SHALL start `splice.py clean --apply` in the background from the primary checkout and return immediately.

#### Scenario: next dispatch cleans the previous one

Given issue 41 Completed and closed by its Lead,
When the Assistant dispatches issue 42 and its worktree is created,
Then the dispatch is not delayed and the sweep removes issue 41's worktree and branches.

### LIFE-CLEAN-2: Kept until the Lead closed

WHILE a Completed issue lacks its completion report and an Assistant `ack`, the sweep SHALL keep its Lead's worktree with the reason `closure-pending`.

#### Scenario: completed but unreported

Given a Completed issue whose Lead has not run `close`,
When the sweep runs,
Then the Lead's worktree remains and is reported `closure-pending`.

### LIFE-CLEAN-3: Preview by default

WHEN the Assistant runs `splice.py clean` without `--apply`, the sweep SHALL report one line per target with its result and reason, including the project cleanup calls it would make, and change nothing.

#### Scenario: preview before cleaning now

Given a done issue whose worktree is eligible,
When the Assistant runs `clean`,
Then the line for it reads `would-remove` and the worktree still exists.

### LIFE-CLEAN-4: Project cleanup never half-cleans

WHERE `cleanup.command` is configured, IF the command fails for a done issue, THEN the sweep SHALL keep that whole target with the result `kept` and exit nonzero.

#### Scenario: teardown fails

Given a configured cleanup command that fails for issue 41,
When the sweep applies,
Then issue 41's remote branch, worktree and local branch all remain and the report names the command's last output line.

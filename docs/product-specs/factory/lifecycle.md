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

Each issue has exactly one owning Lead, one worktree and branch and one writer at a time; ownership is never inferred
or transferred silently, and an ended turn never releases it.

[Exploration](exploration.md) replaces the decision-only Working to Done route for new contracts:
only the verified keep-nothing outcome completes directly; publication uses the ordinary queue
with exact-head confirmation. A changed publication head returns for review even when the own diff is unchanged.

## Lanes
Status: implemented

The six lanes and who moves work between them: the Assistant owns Draft and Approved, the Lead owns Working and
Input needed, the queue step owns Merging and merges into Done; a `hitl-decide` Lead completes from Working.

### LIFE-LANE-1: Six lanes

The system SHALL keep each delivery issue in exactly one of the lanes Draft, Approved, Working, Input needed, Merging and Done, and treat the lane, not the existence of a pull request, as the lifecycle state.

#### Scenario: draft pull request while running

Given a Working issue whose Lead opened a draft pull request,
When the Lead runs `status`,
Then the state is Working and no lane change happened because of the pull request.

### LIFE-LANE-2: Role-owned transitions

IF a lifecycle command is not a legal transition from the issue's observed lane for the role that runs it, THEN the lifecycle CLI SHALL refuse with `illegal-transition` and write nothing.

#### Scenario: queue from Input needed

Given an Input needed issue whose Lead paused it,
When the Lead runs `queue` for it,
Then the command refuses with `illegal-transition` and the issue stays Input needed.

### LIFE-LANE-3: Closed, not delivered

WHEN an issue is closed as a duplicate or not planned and has no item in the delivery Project, `status` SHALL report the terminal state `Closed, not delivered` and allow only `status`, plus `card` for the Assistant.

#### Scenario: duplicate removed from the board

Given an issue closed as a duplicate whose Project item was removed,
When either role runs `status`,
Then the state is `Closed, not delivered`, it is never counted as completion and the allowed commands are `status` plus `card` for the Assistant, or only `status` for the Lead.

### LIFE-LANE-4: No lane aliases

The system SHALL accept only `Draft`, `Approved`, `Working`, `Input needed`, `Merging` and `Done` as lane names in Project state, configuration lookups and delivery records, refusing old lane values rather than translating them on read outside the explicit upgrade migration in [Installation and doctor](installation.md#lane-naming-upgrades).

#### Scenario: old lane after migration

Given the lane naming upgrade and its Lead's closure have finished,
When any lane reader encounters an old lane name as a Project or record value, or attempts to use an old configuration key as a lane,
Then it reports the invalid lane through its existing error or discrepancy path without translating it or acting on it.

Ignored leftover configuration keys are not lane lookups or aliases; their reporting and ordinary cleanup are
defined in the explicit upgrade specification.

## Filing contracts
Status: implemented

The engine adds contracts to the configured delivery Project and writes its Status field itself, without relying
on GitHub Project auto-add workflows. Filing precedes proposal review and is neither approval nor dispatch.

### LIFE-FILE-1: File onto the board

WHEN the Assistant runs `assistant file --title TITLE --body FILE` with a valid contract, the CLI SHALL create the issue with that body and place it in the configured delivery Project's Draft lane.

#### Scenario: a newly filed contract

Given a valid contract body and a configured delivery Project,
When the Assistant files it,
Then the issue has that exact body and a Project item in Draft, ready for a separate approval.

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

### LIFE-FILE-3: Filing returns the review card

WHEN `assistant file --title TITLE --body FILE` verifies the created issue in Draft, the CLI SHALL generate and output that issue's linked contract review card.

#### Scenario: filing returns the card

Given a valid contract and a configured delivery Project,
When filing succeeds,
Then the result includes the generated card naming and linking the created Draft issue, with no approval, reservation or dispatch granted.

#### Scenario: creation fails

Given issue creation fails,
When filing returns,
Then it reports the failure explicitly and supplies no successful proposal card or invented issue identity.

#### Scenario: partial filing

Given creation succeeded but the Project write or final readback failed,
When filing returns,
Then it reports the created issue and unfinished work explicitly, directs intake recovery on that same issue and supplies no successful review card before Draft is verified.

### LIFE-INTAKE-1: Intake an externally filed contract

WHEN the Assistant runs `assistant intake --issue N` for an open contract without delivery history or a pull request and with no lane or in Draft, the CLI SHALL ensure its Project item is in Draft without resetting an existing delivery.

#### Scenario: filed outside SPLICE

Given an open contract created outside SPLICE with no delivery Project item,
When the Assistant runs intake,
Then the engine adds the Project item and sets its Status to Draft.

#### Scenario: retry after adding the item

Given intake added the Project item but did not yet set its Status,
When the Assistant retries intake,
Then it reuses that item and sets Draft.

#### Scenario: already intaken

Given a contract in Draft without delivery history,
When the Assistant retries intake,
Then the command succeeds without additional writes.

#### Scenario: existing delivery

Given a contract already approved into Approved,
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

## Contract review cards
Status: implemented

Filing returns the first card; later reads use `assistant --issue N card`. The card's contract rows follow
[Contracts and kinds](contracts.md#contract-proposal-review); its delivery rows come from the recorded facts in
[Delivery records](../../technical-specs/factory/delivery-records.md#review-card-projection).

### LIFE-CARD-1: A filed contract's card is always available

WHEN the Assistant requests a filed contract's review card with `assistant --issue N card`, the system SHALL return it in Draft, Approved, Working, Input needed, Merging or Done, and after the issue closes, without requiring a lane transition.

#### Scenario: every delivery lane

Given a filed contract in each of Draft, Approved, Working, Input needed, Merging and Done,
When the Assistant requests its card,
Then the CLI returns the card for that issue's current contract in each lane.

#### Scenario: completed and closed

Given a Done contract whose issue is closed as completed,
When the Assistant requests its card,
Then it returns the card including the delivery facts already recorded.

#### Scenario: closed without delivery

Given a filed contract closed as duplicate or not planned and removed from the Project,
When the Assistant requests its card,
Then it returns the card without treating that issue as delivered or requiring a Project item.

### LIFE-CARD-2: Showing a card is read-only

The card command SHALL leave the issue, lane, approval, reservation, start token, ownership, branch bindings, delivery records, pull request and queue unchanged.

#### Scenario: approval survives a card read

Given an Approved contract with approval and a dispatch reservation,
When the Assistant requests its card repeatedly,
Then those facts are unchanged, no issue comment is posted and no shelving, reapproval or queue step occurs.

#### Scenario: reading active work

Given a Working, Input needed or Merging contract with a Lead and, where applicable, a pause or active queue entry,
When the Assistant requests its card,
Then delivery continues with the same owner, pause and queue state and no lifecycle action is performed.

### LIFE-CARD-3: Delivery facts accumulate on the card

The review card SHALL retain its contract rows and append a row for each recorded delivery fact as it becomes available, including closure and learnings, without adding rows for absent facts or inventing outcomes.

#### Scenario: facts appear as recorded

Given a contract whose delivery has recorded approval, dispatch, start, proof and a pause,
When the Assistant requests its card,
Then it retains the contract summary and adds those facts with their evidence, without acceptance, closure, usage or learnings rows.

#### Scenario: acceptance precedes closure

Given acceptance is recorded but the Lead has not run close,
When the Assistant requests the card,
Then acceptance appears but closure, usage and learnings do not.

#### Scenario: closure adds its facts

Given close has recorded learnings, usage and the completion report,
When the Assistant requests the card,
Then each recorded fact appears, including the report and every learning's recorded content.

#### Scenario: no learnings is itself recorded

Given close recorded an empty learnings list,
When the card is requested,
Then the learnings row states that no learnings were recorded, rather than omitting that explicit result.

## Dispatch
Status: implemented

### LIFE-DISPATCH-1: Reservation with a one-time start token

WHEN the Assistant runs `dispatch --assistant LINK` on an approved Approved issue, the Assistant CLI SHALL record a reservation citing that Assistant chat by a private reference, add the taken label, and print a new single-use start token once while recording only its digest.

#### Scenario: dispatching an Approved issue

Given an Approved issue with an approval of its current contract and no open prerequisite,
When the Assistant runs `dispatch --assistant` with its chat link,
Then the result prints a token, the issue carries a reservation checkpoint holding the token's digest and a private reference to the originating Assistant chat, whose route stays in the Assistant's private local state, and the issue stays Approved.

### LIFE-DISPATCH-2: Dispatch needs approval and no open blocker

IF the issue's current contract has no recorded approval, an open blocker blocks it, or a Lead already started it, THEN `dispatch` SHALL refuse without recording a reservation; only open blockers refuse, so a blocker closed as not planned or duplicate no longer blocks.

#### Scenario: blocked issue

Given an Approved issue blocked by an open issue,
When the Assistant runs `dispatch --assistant`,
Then the command refuses with `blocked-dependency` and no token is printed.

#### Scenario: blocker closed as not planned

Given an Approved issue whose only blocker was closed as not planned,
When the Assistant runs `dispatch --assistant`,
Then the command reserves the issue and prints a token.

### LIFE-DISPATCH-3: A new dispatch voids an unused token

WHEN the Assistant dispatches a reserved issue that no Lead started, the Assistant CLI SHALL record a new reservation whose token replaces the earlier one.

#### Scenario: Lead never created

Given an issue dispatched once whose Lead was never created,
When the Assistant dispatches it again and a Lead runs `start` with the first token,
Then `start` refuses with `wrong-context`.

### LIFE-DISPATCH-4: Lead chat recorded

WHEN the Assistant runs `dispatch --lead LINK` on a reserved or started issue, the Assistant CLI SHALL record that chat link as the issue's Lead chat in its private local state, writing only a private reference to the issue, without changing the lane.

#### Scenario: Lead chat recorded after start

Given an issue its Lead already started with its token,
When the Assistant records the Lead chat link,
Then the issue stays Working, its record holds no chat route and the privately recorded chat is the one later offered for archiving.

### LIFE-DISPATCH-5: Dispatch names the Lead chat

WHEN the Assistant runs `dispatch --assistant` on an Approved issue, the Assistant CLI SHALL return `lead_chat_name` as `Working #N <full issue title>`.

#### Scenario: dispatch returns the working chat name

Given issue 900 is titled "Fix quotes" and is Approved,
When the Assistant dispatches issue 900,
Then the result includes `lead_chat_name` set to `Working #900 Fix quotes`.

### LIFE-DISPATCH-6: Start tokens never begin with a dash

WHEN the Assistant CLI issues a start token, it SHALL draw fresh tokens of the same length and source of randomness until one does not begin with `-`, so no command line reads the token as an option.

#### Scenario: drawn token begins with a dash

Given the token source first draws two tokens beginning with `-`, then one that does not,
When the Assistant dispatches an Approved issue,
Then the result prints the third token, of the same length, and the reservation records only its digest.

## SPLICE upgrades run alone
Status: implemented

A SPLICE upgrade contract carries the upgrade label (`labels.upgrade`, default `splice-upgrade`). Upgrading changes
the SPLICE every Lead runs, so it starts only when no other delivery is in progress and keeps other deliveries from
starting until it completes ([Installation and doctor](installation.md)).

### LIFE-UPGRADE-1: An upgrade dispatches only when idle

IF an issue carrying the upgrade label is dispatched while another issue is reserved (Approved with a dispatch reservation), Working, Input needed or Merging, THEN `dispatch` SHALL refuse with `upgrade-not-idle`, naming those issues, without recording a reservation.

#### Scenario: delivery in progress

Given an approved SPLICE upgrade issue and another issue in Merging,
When the Assistant runs `dispatch --assistant` on the upgrade,
Then the command refuses with `upgrade-not-idle`, naming the issue in Merging.

#### Scenario: a Lead about to start

Given an approved SPLICE upgrade issue and another issue dispatched whose Lead has not started yet,
When the Assistant runs `dispatch --assistant` on the upgrade,
Then the command refuses with `upgrade-not-idle`, naming the reserved issue.

### LIFE-UPGRADE-2: Nothing else dispatches during an upgrade

IF another issue is dispatched while an issue carrying the upgrade label is reserved, Working, Input needed or Merging, THEN `dispatch` SHALL refuse with `upgrade-active`, naming the upgrade issue.

#### Scenario: upgrade running

Given a SPLICE upgrade issue in Working,
When the Assistant runs `dispatch --assistant` on another approved Approved issue,
Then the command refuses with `upgrade-active` until the upgrade is Done.

### LIFE-UPGRADE-3: Start re-checks the window

WHEN a Lead runs `start` on an issue, the system SHALL apply the same upgrade window as `dispatch`, refusing with
`upgrade-not-idle` or `upgrade-active` before recording the start checkpoint.

#### Scenario: work began after the upgrade was dispatched

Given a dispatched SPLICE upgrade issue and another issue that reached Working before the upgrade's Lead started,
When the upgrade's Lead runs `start`,
Then the command refuses with `upgrade-not-idle`, naming that issue, and records nothing.

## Start
Status: implemented

With execution profiles, `start` also checks the Lead's model against the contract's Tier
([Budget and usage](budget-and-usage.md#execution-profiles)).

### LIFE-START-1: The Lead binds its own worktree

WHEN a Lead runs `start --token=T` with its issue's current unused token in a fresh linked worktree, the Lead CLI SHALL bind that worktree's branch to the issue, acknowledge the exact contract revision and move the issue to Working in one start checkpoint.

#### Scenario: starting a reserved issue

Given a reserved issue and a Lead in a fresh linked worktree,
When the Lead runs `start` with the token from its prompt,
Then the branch is bound to the issue, the issue is Working and one start checkpoint names the acknowledged revision.

### LIFE-START-2: Fresh worktree only

WHEN `start` runs in a clean, unbound linked worktree whose HEAD is an ancestor of the current remote default-branch commit, THEN the Lead CLI SHALL fast-forward the worktree to that commit when needed before starting.

#### Scenario: worktree behind the remote default branch

Given a fresh, clean, unbound linked worktree based on an older default-branch commit,
When a Lead runs `start` there with a valid token,
Then the worktree fast-forwards to the current remote default-branch commit, the issue moves to Working and the token is consumed.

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

### LIFE-START-5: Invalid worktree contexts refuse

IF `start` runs in the primary checkout, on the default branch, on a branch already bound to an issue, with uncommitted changes, or on a branch with commits not on the current remote default branch, THEN the Lead CLI SHALL refuse with `wrong-context` without moving HEAD, changing the binding or consuming the token.

#### Scenario: worktree with its own commits

Given an unbound linked worktree whose branch carries a commit not on the default branch,
When a Lead runs `start` there with a valid token,
Then the command refuses with `wrong-context`, leaves HEAD unchanged and keeps the token unused.

#### Scenario: worktree with uncommitted changes

Given an unbound linked worktree with uncommitted changes,
When a Lead runs `start` there with a valid token,
Then the command refuses with `wrong-context`, leaves HEAD unchanged and keeps the token unused.

#### Scenario: worktree already bound to an issue

Given a linked worktree whose branch is already bound to an issue,
When a Lead runs `start` there with a valid token,
Then the command refuses with `wrong-context`, leaves HEAD unchanged and keeps the token unused.

#### Scenario: primary checkout or default branch

Given a Lead runs `start` in the primary checkout or on the default branch,
When the Lead runs `start` with a valid token,
Then the command refuses with `wrong-context` and does not consume the token.

### LIFE-START-6: The start command passes its token attached

WHEN the dispatch prompt renders the Lead's start command, it SHALL pass the token attached to its flag as `start --token=<token>`, which `start` accepts for any token, including one issued earlier that begins with `-`.

#### Scenario: earlier token beginning with a dash

Given an issue reserved with a token beginning with `-`,
When the Lead runs the start command exactly as the dispatch prompt renders it with that token,
Then the Lead starts: the branch is bound to the issue and the issue is Working.

## Planning parents
Status: implemented

Larger work is a grouping parent issue whose native sub-issues are the deliveries
([Factory Assistant](factory-assistant.md#decomposition)). The parent records the combined goal; only its sub-issues
are dispatched, and it closes only once every one of them is accepted.

### LIFE-PARENT-1: Grouping parents never dispatch

IF an issue has native sub-issues, THEN `dispatch` and `start` SHALL refuse it with `grouping-parent` without writing, `status` offering neither for it.

#### Scenario: approved parent

Given an Approved parent issue with an approval of its current contract and two sub-issues,
When the Assistant runs `dispatch --assistant` for the parent,
Then the command refuses with `grouping-parent`, no token is printed and `status` offers no `dispatch`.

### LIFE-PARENT-2: A parent closes on accepted children

WHEN the Assistant runs `close-parent --source TEXT` on an open grouping parent in Draft or Approved whose every sub-issue is closed as completed, the Assistant CLI SHALL move the parent to Done and close it as completed, after which `status` reports it consistent without an acceptance checkpoint.

#### Scenario: every child delivered

Given an Approved parent whose two sub-issues were both closed as completed,
When the Assistant runs `close-parent --source` with the human's go,
Then the parent is Done, closed as completed, and its `status` is consistent.

### LIFE-PARENT-3: Cancelled children prove nothing

IF an issue has no sub-issue, or any of its sub-issues is open or closed as not planned or duplicate, THEN `close-parent` SHALL refuse with `children-unaccepted`, naming the open and the cancelled sub-issues, and write nothing.

#### Scenario: one child closed as not planned

Given a parent with one sub-issue closed as completed and one closed as not planned,
When the Assistant runs `close-parent`,
Then the command refuses with `children-unaccepted` naming the not-planned sub-issue, and the parent stays open in its lane.

### LIFE-PARENT-4: Closure offered once the children are accepted

WHILE an open grouping parent in Draft or Approved is consistent and every one of its sub-issues is closed as completed, `status` SHALL offer the Assistant `close-parent`.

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

Given a Working `afk-deliver` issue 41 with current passing proof,
When its Lead runs `queue`,
Then remote branch `41` holds the head, a draft pull request closes issue 41 and the issue is Merging.

### LIFE-PROOF-5: Chat named when queued

WHEN `queue` moves an issue to Merging, the Lead CLI SHALL offer the chat rename `Merging #<issue> <title>`.

#### Scenario: queued chat keeps the issue title

Given a proven Working issue 900 titled "Fix quotes",
When its Lead successfully runs `queue`,
Then the result's final action offers `Merging #900 Fix quotes`.

### LIFE-PROOF-6: Chat named after release

WHEN a queue release returns the Lead's issue to Working, the lifecycle CLI SHALL offer that Lead the chat rename `Working #<issue> <title>`.

#### Scenario: failed run releases the issue

Given issue 900 titled "Fix quotes" in Merging whose CI run failed,
When its Lead's CLI observes the queue release to Working,
Then it offers `Working #900 Fix quotes` to that Lead, never a rename of another Lead's chat.

#### Scenario: release applies a pending pause

Given issue 900 titled "Fix quotes" in Merging with a pending pause request,
When the queue releases it through Working into Input needed,
Then the existing pause reporting rule offers `Input needed #900 Fix quotes` at report, not a Working rename for the final Input needed stage.

### LIFE-PROOF-4: Lagging readback

IF GitHub does not yet show the queued pull request when `queue` reads it back, THEN the Lead CLI SHALL re-read it for up to 60 seconds before refusing.

#### Scenario: slow readback

Given GitHub shows a newly opened pull request only after 10 seconds,
When the Lead runs `queue`,
Then the command succeeds without a refusal.

## Pull request descriptions
Status: implemented

### LIFE-PR-1: Authored pull request description

WHEN `queue` creates a pull request in a repository with a pull request template, the Lead CLI SHALL use the Lead-authored body following that template rather than a closing-reference-only body.

#### Scenario: template with authored change and validation

Given a proven delivery and a repository pull request template asking for a summary and validation,
When the Lead queues with an authored body filling those sections,
Then the created pull request preserves that body, including its headings, comments, checklist items and ordering.

#### Scenario: template without an authored body

Given a proven delivery and a repository pull request template,
When the Lead queues without an authored body,
Then the command refuses with `invalid-pr` before pushing or creating a pull request and requests `--body-file`.

### LIFE-PR-2: Sole closing reference

WHEN `queue` creates or reuses a pull request, the Lead CLI SHALL require `Closes #N` for the assigned issue as its sole closing reference, refusing an invalid pull request with `invalid-pr`.

#### Scenario: no template

Given a proven delivery in a repository without a pull request template,
When the Lead queues without an authored body,
Then the created pull request has the valid body `Closes #N`.

#### Scenario: authored body without a template

Given a proven delivery in a repository without a pull request template,
When the Lead queues with an authored body containing only the assigned issue's closing reference,
Then the created pull request preserves the authored description and closes only the assigned issue.

#### Scenario: another closing reference

Given a pull request body closing an issue other than or in addition to the assigned issue,
When the Lead queues it,
Then the command refuses with `invalid-pr` and does not stamp or enqueue the pull request.

## Delivery holds
Status: implemented

### LIFE-HOLD-1: Stop on request

WHEN the human or originating Factory Assistant requests a delivery hold, the role instructions SHALL direct the owning Lead to stop consequential action and its own watches immediately, record the hold through the lifecycle and end the turn preserving work, evidence and remote checks.

#### Scenario: hold during a watch

Given a Lead watching CI with a branch, proof and a pull request,
When the Assistant relays a hold,
Then the Lead stops its watch without pushing, queueing, cancelling CI or discarding anything, records the request and ends the turn without a question or form.

### LIFE-HOLD-2: Visible acknowledgment

WHEN the owner's hold takes effect, the lifecycle SHALL show Input needed on the Project and offer the owning Lead `Input needed #N <title>` with the full title, reporting the reason and permitted resume authorities without creating a human intervention.

#### Scenario: idle Working Lead

Given Working issue 900 titled "Fix quotes" with no active run, pull request or queue entry,
When the Lead acknowledges a hold and performs the offered rename,
Then both roles read consistent Input needed with the same owner, reason and resume authorities, the chat reads `Input needed #900 Fix quotes` and there is no question, notification obligation, report, answer, form or claim of a native badge.

#### Scenario: queued hold

Given a Merging issue waiting for promotion or holding the CI slot,
When the owner records a hold,
Then the request blocks promotion and merge immediately, reports Merging while release is pending and offers the Input needed rename on observing queue-applied Input needed, never an intermediate Working rename.

### LIFE-HOLD-3: Current authority only

WHILE a hold is active, the lifecycle and both roles' instructions SHALL permit only the same Lead to restore Working on verified explicit authorization for that outstanding hold from the human or the originating Factory Assistant acting within existing authority, subject to all independent gates.

#### Scenario: human releases the hold

Given a sole hold and the human's explicit instruction to continue that hold's work,
When its owner resumes,
Then status reads Working for the same assignment and contract with preserved evidence and the Lead restores `Working #N <title>` without automatic push, queue or dispatch.

#### Scenario: originating Assistant releases within authority

Given the originating Assistant has recorded authority covering continuation on the unchanged contract,
When it explicitly authorizes resume of the current hold and the owner resumes,
Then the hold clears to Working with the same owner and full Working chat title, without a human answer record.

#### Scenario: wrong actor or stale instruction

Given a current hold,
When another Lead attempts resume or the instruction is absent, unverifiable, from another Assistant, outside authority, for another issue, assignment, revision or hold, or already consumed,
Then the lifecycle refuses without changing the hold, owner, evidence, lane or title.

#### Scenario: passive events never resume

Given an acknowledged hold,
When a turn ends or starts, a notification or clarification arrives, checks finish or an earlier approval is repeated,
Then status still shows the same hold in Input needed and no watch, proof, push, queue, completion or other consequential work restarts.

### LIFE-HOLD-4: Independent human decisions

WHILE both a hold and a direct-human obligation apply, the lifecycle SHALL keep Input needed until each is independently satisfied under its own rules.

#### Scenario: hold during sign-off

Given the human requests a hold during a named review,
When the hold is released first,
Then the original review, notification and answer requirements remain and only the named account's qualifying comment can pass the gate.

#### Scenario: expansion during a hold

Given re-discussion reveals a boundary expansion requiring the normal direct-human sequence,
When the human answer and required amendment are recorded first,
Then the hold remains in Input needed and resumption also needs fresh explicit authorization for the current revision.

### LIFE-HOLD-5: Stand down without delivery

WHEN the human authorizes standing down a held delivery, the Assistant SHALL use ordinary shelving with its source and all queue safeguards, preserving work and evidence without recording completion.

#### Scenario: safe stand-down

Given a held issue with a branch, draft pull request and proof,
When the Assistant shelves it on that authority after queue release and terminal checks,
Then status reads Draft without owner, reservation or valid approval, the branch, pull request and evidence remain, and there is no acceptance, Done rename or reusable resume authority.

#### Scenario: premature stand-down

Given a pending release, queue entry or active run,
When the Assistant attempts shelving,
Then shelving refuses without removing the request, owner, work or evidence.

## Pause, report and resume
Status: implemented

Apart from delivery holds, Input needed is a direct-human wait, paired with the waiting Lead chat's native input-needed badge when the host leaves a form open. Agent
clarifications remain Working; they are neither pauses nor human questions. The applicable cases and question
content are defined in [Delivery Lead](delivery-lead.md#at-the-contracts-edge). A successful pause precedes the
Assistant notification, which precedes the native form; a record never claims an action not yet performed.

### LIFE-PAUSE-1: Pause names the direct-human case

WHEN a Lead runs `pause` on a Working issue, the Lead CLI SHALL require a reason, accountable next actor and one of the five direct-human cases before recording the pause and moving the issue to Input needed, refusing with `reason-missing` otherwise.

#### Scenario: pausing for a boundary conflict

Given a Working issue,
When its Lead pauses for a boundary expansion with a reason and the originating Assistant as notification recipient,
Then the issue is Input needed with a checkpoint naming the case and human decision needed, without claiming that notification or the form already happened.

#### Scenario: agent question is not a pause

Given a Working Lead whose question is answerable from an approved spec,
When it attempts to pause for ordinary agent clarification,
Then pause refuses with `reason-missing` without changing the lane or creating a human question form.

### LIFE-PAUSE-2: Pause while merging is a request

WHEN a Lead pauses an issue in Merging, the Lead CLI SHALL record a pause request that the next queue step applies by releasing the pull request to Working and then moving the issue to Input needed.

#### Scenario: pause during CI

Given an issue whose pull request is in CI,
When its Lead runs `pause`,
Then the lane stays Merging until the next queue step releases the pull request and applies Input needed.

### LIFE-PAUSE-3: Pause reports are tracked

WHILE a direct-human pause lacks a recorded report confirming notification to the originating Assistant, `status` SHALL raise the `pause-unreported` flag.

#### Scenario: unreported pause

Given a Lead that paused for the human and has not recorded its Assistant notification,
When either role runs `status`,
Then the flags include `pause-unreported` and the Lead's allowed commands include `report`.

### LIFE-PAUSE-4: Report records content and renames

WHEN a Lead records its pause report with `report --body FILE`, the Lead CLI SHALL require evidence of the already-sent Assistant notification before storing its content, clearing `pause-unreported` and returning the chat rename `Input needed #<issue> <title>`.

#### Scenario: pause reported

Given issue 900 titled "Fix quotes" in Input needed whose Assistant notification was sent,
When its Lead runs `report` with a body file,
Then the checkpoint carries the report text, once it passes the publication check, and attests the completed notification by the Assistant route reference without storing the message, the result offers `Input needed #900 Fix quotes`, and the form remains the next host action, not an already-completed action.

#### Scenario: notification merely planned

Given a paused Lead with a report saying it intends to notify its Assistant,
When it records that report without evidence of a sent notification,
Then report refuses with `invalid-report` and `pause-unreported` remains raised.

### LIFE-PAUSE-5: Resume needs the answer

WHEN the same Lead runs `resume` for a direct-human pause, the Lead CLI SHALL require the verified prior Assistant-notification report, the recorded human answer with its decision summary plus the approved contract or Budget amendment that answer requires (`amendment: required`, or a budget pause) before moving the issue to Working and returning `Working #<issue> <title>` if no hold remains, refusing with `answer-missing` for a missing answer.

#### Scenario: resumed after input

Given issue 900 in Input needed with its human answer recorded from the waiting Lead's own chat with `amendment: none`,
When its Lead runs `resume` with the answer file,
Then the checkpoint cites the answer record and states the decision it acts on without any quote, the issue is Working and the result renames the chat `Working #900 Fix quotes`.

#### Scenario: expansion answered but not amended

Given a human answer authorizing boundary expansion recorded with `amendment: required` but the Assistant has not amended the contract,
When the same Lead attempts to resume,
Then resume refuses with `revision-mismatch` and preserves Input needed, the branch, evidence and ownership.

#### Scenario: amendment without the answer

Given an approved amended revision but no recorded human answer to the pause,
When the Lead attempts to resume,
Then resume refuses with `answer-missing` rather than treating an amendment alone as the human's answer.

#### Scenario: notification report bypassed

Given a pause with no verified prior Assistant-notification report,
When the Lead attempts to record a human answer or resume,
Then the command refuses with `invalid-report`, preserving Input needed, the unresolved pause, reporting obligation and ownership without recording an answer.

### LIFE-PAUSE-6: Lead chat named at start

WHEN a Lead's `start` succeeds, the Lead CLI SHALL return the chat rename `Working #<issue> <title>`.

#### Scenario: Lead starts

Given a reserved issue 900 titled "Fix quotes",
When its Lead runs `start`,
Then the result's final action renames the chat `Working #900 Fix quotes`.

### LIFE-PAUSE-7: Form follows notification

WHEN a direct-human pause's attention-only Assistant notification report is verified and Input needed observed, the lifecycle instructions SHALL require the Lead to open the native question form in its own chat as the next question action, keeping the full question and real options visible there without treating an unavailable or host-auto-answered form as a human answer, claiming a question is open or pending only while the host shows it waiting for human input and ending every turn awaiting the human, including agent-started turns, with the question addressed to the human in the second person rather than a report to the Assistant.

#### Scenario: pause requested during CI

Given a pause request whose observed lane is still Merging,
When the queue has not yet released and applied Input needed,
Then the Lead does not open the blocking form or claim a native waiting badge yet.

#### Scenario: unavailable form leaves no native wait

Given Input needed after the Assistant received only the issue and Lead chat link,
When the host reports the form unavailable or auto-answers it instead of waiting for the human,
Then the Lead visibly posts the full question and real options in its own chat, explains the limitation and need for interactive mode with auto-reply disabled, and ends its turn still Input needed without choosing, recording an answer, resuming or claiming a blocking form or badge.

#### Scenario: tool success does not establish human-input waiting

Given a successful question-form call with an automatic host response and no pending human input,
When the Lead describes the wait,
Then it does not claim that a question is open or pending.

#### Scenario: another agent starts a waiting turn

Given a Lead awaiting the human's answer,
When an agent message starts another turn,
Then that turn ends with the question addressed to the human as "you", never a report to the Assistant.

### LIFE-PAUSE-8: Record an answer without resuming

WHEN the human answers the waiting Lead's form after verified Assistant notification, the lifecycle SHALL support recording the answer by its public decision summary, storing no copy of the human's words and keeping the Lead chat route only in private local state, while preserving Input needed for any Assistant amendment still required.

#### Scenario: Budget change awaits amendment

Given a Budget request beyond existing delegation answered in the Lead form,
When the Lead records that answer,
Then Input needed and the same owner are preserved until the Assistant amends and that Lead resumes.

### LIFE-PAUSE-9: Clarification is not a transition

WHEN the Lead and Assistant exchange a clarification grounded in existing authority rather than a human-only decision such as a choice between or a change of Decided points, the lifecycle SHALL preserve Working and the current contract revision without creating pause, review or human-answer records.

#### Scenario: cited answer received

Given a Working Lead and a cited answer from its Assistant,
When the Lead uses that clarification inside the contract,
Then no Input needed transition or human input-needed form is introduced.

#### Scenario: human-only choice bypasses clarification

Given a Working Lead needing the human to choose between conflicting Decided points,
When it identifies the needed decision,
Then the guidance sends it straight to the direct-human sequence rather than first asking the Assistant to settle it as a clarification.

## Shelve
Status: implemented

### LIFE-SHELVE-1: Shelving returns work to Draft

WHEN the Assistant runs `shelve --source LINK` on an Input needed issue, or on an Approved issue no Lead started, with nothing queued, the Assistant CLI SHALL move it to Draft and void its reservation, start token and approvals while keeping its branch, pull request and evidence.

#### Scenario: shelve before start

Given a reserved Approved issue whose Lead never started,
When the Assistant runs `shelve` citing the human's decision,
Then the issue is Draft, its token no longer starts a Lead and a new dispatch first needs a fresh approval.

### LIFE-SHELVE-2: Shelving needs a settled pause

IF the issue holds a started Lead in Approved, a pause request not yet applied, or an active queue entry or CI run, THEN `shelve` SHALL refuse and leave the lane unchanged.

#### Scenario: shelving work still in CI

Given an Input needed issue whose pull request still has an active CI run,
When the Assistant runs `shelve`,
Then the command refuses with `queue-active`.

## Complete and close
Status: implemented

### LIFE-CLOSE-1: Decide contracts complete without a pull request

WHEN the Lead of a `hitl-decide` contract runs `complete --contract REV --decision-record URL` with every criterion proven, the Lead CLI SHALL move the issue from Working to Done and close it, with no pull request and no Merging.

#### Scenario: decision accepted

Given a Working `hitl-decide` issue whose `human:` criterion passed citing the decision record comment,
When its Lead runs `complete` with that comment's URL,
Then the issue is closed in Done and `completion-unreported` is raised for its closure.

### LIFE-CLOSE-2: Completion reports are tracked

WHILE a Done issue's acceptance has neither a completion report recorded by `close` nor an Assistant `ack`, `status` SHALL raise the `completion-unreported` flag.

#### Scenario: merged but not closed

Given an issue whose pull request merged and whose Lead has not run `close`,
When the Assistant runs `status`,
Then the flags include `completion-unreported` and no archive action is offered.

### LIFE-CLOSE-3: One closure command

WHEN the Lead of a Done issue runs `close --learnings FILE --report FILE`, the Lead CLI SHALL record the closure learnings, the usage record and the completion report, in that order, the report carrying its content rather than a message link.

#### Scenario: closing a delivery

Given a Done issue with no closure records,
When its Lead runs `close` with a learnings file and a report file,
Then the issue carries learnings, usage and report checkpoints in that order and `completion-unreported` clears.

### LIFE-CLOSE-4: Done only after close, then the report last

WHEN `close` has recorded its three checkpoints, and not before, the Lead CLI SHALL offer the final actions renaming the chat `Done #<issue> <title>` and then sending the recorded report to the originating Assistant.

#### Scenario: rename offered after close

Given a Done issue 900 titled "Fix quotes" whose Lead ran `close`,
When the Lead runs `status`,
Then the closed action offers the `Done #900 Fix quotes` rename followed by the message to the originating Assistant.

### LIFE-CLOSE-5: Archive offered to the Assistant

WHEN a Done issue's `close` or the Assistant's `ack` is recorded, Assistant `status` SHALL offer `archive_chat` for exactly the Lead chat `dispatch --lead` recorded in the Assistant's private local state, offering none when that route does not resolve.

#### Scenario: archive on the report turn

Given a Lead that ran `close` and messaged the Assistant,
When the Assistant runs `status` in that turn,
Then the final action is `archive_chat` naming that Lead's chat.

### LIFE-CLOSE-6: Acknowledging a Lead that cannot close

WHEN the Assistant runs `ack --source EXPLANATION` on a Done issue owing a completion report, the Assistant CLI SHALL record the explanation and clear `completion-unreported`.

#### Scenario: Lead chat deleted

Given a Done issue whose Lead chat was deleted before `close`,
When the Assistant runs `ack` with the explanation,
Then `completion-unreported` clears and the archive action is offered.

## Status guidance
Status: implemented

`status` leaves delivery state and checked-out content unchanged: it tells each role what it may do now and what
proof will require, fetching comparison commits locally when needed.

### LIFE-STATUS-1: Allowed commands

WHEN either role runs `status --issue N --role lead|assistant`, the system SHALL report the lane, whether the observed state is consistent and the commands that role may run now, without changing GitHub state, branch bindings or checked-out content.

#### Scenario: Assistant reads an Approved issue

Given an approved Approved issue,
When the Assistant runs `status`,
Then the result lists `dispatch` among the allowed commands and the issue is unchanged.

### LIFE-STATUS-2: Discrepancies

IF the observed state is inconsistent with the lane, THEN `status` SHALL list each discrepancy by name and allow only `status` and the identified retry, plus the Assistant's read-only `card` command and validation and intake for an open contract without a lane, delivery history or a pull request.

#### Scenario: card left on a duplicate

Given an issue closed as a duplicate whose Project item remains outside Done,
When either role runs `status`,
Then the discrepancies include `undelivered-card` and only `status` is allowed for the Lead, with `card` also allowed for the Assistant.

#### Scenario: contract not on the board

Given an open contract without a lane, delivery history or a pull request,
When the Assistant reads status,
Then the discrepancy names `assistant intake --issue N` and the allowed commands include `validate` and `intake`.

### LIFE-STATUS-3: Local proof shown before proof

WHEN a Lead runs `status` in its bound worktree, the Lead CLI SHALL list the local commands the test plan selects for its current committed own diff against the current remote default branch, with that head and base.

#### Scenario: diff selects a local suite

Given a Working issue whose own diff selects a suite with a local command,
When its Lead runs `status`,
Then the result lists that command before any proof is recorded.

#### Scenario: remote comparison commit absent locally

Given a bound worktree whose local default branch lacks GitHub's current default-branch commit,
When its Lead runs `status`,
Then the comparison uses that remote commit and reports the correct own diff without moving HEAD or the local default branch.

#### Scenario: unrelated histories

Given a bound worktree whose HEAD shares no ancestor with the remote default branch,
When its Lead runs `status`,
Then the result reports that the histories are unrelated.

#### Scenario: comparison commit cannot be fetched

Given GitHub's current default-branch commit is absent locally and cannot be fetched,
When its Lead runs `status`,
Then the result reports the fetch failure rather than claiming that the histories are unrelated.

### LIFE-STATUS-4: Proof results template

WHEN a Lead runs `status` on a Working issue, the Lead CLI SHALL provide a proof results template carrying each criterion's exact id and Criterion text, an empty evidence list and a command entry for each required local command.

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

## Completed-issue learning outcomes
Status: approved

These commands supplement [Learnings](learnings.md#splice-owned-learnings), not delivery acceptance.

### LIFE-STATUS-8: Eligible outcome recording after completion

WHEN Assistant status reads a consistent completed issue with recorded SPLICE-owned learning entries, it SHALL expose each entry's identity, recorded outcomes and eligibility for `learning-outcome`, including verified delivery progression and identical retries, without reopening the issue or changing its lane, acceptance, reporting obligations or checked-out content.

#### Scenario: completed delivery with an unresolved learning

Given a consistent Done issue closed as completed with an unsettled SPLICE entry,
When the Assistant runs status,
Then `allowed_commands` includes `learning-outcome` with the entry's eligibility, and the issue stays closed and Done.

#### Scenario: completed delivery with a reported learning

Given a consistent completed issue whose entry is reported but not delivered,
When the Assistant reads status,
Then it can discover the reported outcome, the permitted verified delivery progression and the identical-retry path without reopening work.

#### Scenario: no eligible entry or inconsistent state

Given an issue with no SPLICE entries or with inconsistent delivery state,
When the Assistant reads status,
Then it offers no new outcome write, preserving the discrepancy and retry restrictions of status guidance.

## Cleanup of done work
Status: implemented

Nobody removes a delivery's worktree or branches by hand, and agents never clean up: a guarded sweep does, once the
issue is done.

### LIFE-CLEAN-1: Sweep on worktree creation

WHEN a linked worktree is created in a clone whose post-checkout hook `doctor` wrote, the hook SHALL start `splice.py clean --apply` in the background from the primary checkout and return immediately.

#### Scenario: next dispatch cleans the previous one

Given issue 41 Done and closed by its Lead,
When the Assistant dispatches issue 42 and its worktree is created,
Then the dispatch is not delayed and the sweep removes issue 41's worktree and branches.

### LIFE-CLEAN-2: Kept until the Lead closed

WHILE a Done issue lacks its completion report and an Assistant `ack`, the sweep SHALL keep its Lead's worktree with the reason `closure-pending`.

#### Scenario: completed but unreported

Given a Done issue whose Lead has not run `close`,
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

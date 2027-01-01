---
type: product-spec
domain: factory
summary: "What the Factory Assistant does for the human: check the setup, take in requests, write contracts, create Leads, supervise their reports and stay available."
implements: []
depends_on: ["docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/dependency-upkeep.md"]
---

# Factory Assistant

The Factory Assistant is the human's one front door to the factory. It owns contracts and supervised assignments
and supervised assignments only, apart from the one-time history repair it runs on the human's go. The lane rules it
works under are in [Delivery lifecycle](lifecycle.md); what it may approve, dispatch and decide for the human, and
what it never answers for them, is in
[Human gates](human-gates.md) and [Contracts and kinds](contracts.md).

[Exploration](exploration.md) adds conversational help without write authority and replaces the
`hitl-decide` classification and dependency examples below for new assignments.

## Role
Status: implemented

### ASSIST-ROLE-1: Never steering a delivery

The system SHALL instruct the Factory Assistant never to steer a running delivery or change its code, branches, pull requests, CI or queue.

#### Scenario: failing CI on a Lead's pull request

Given a Lead's pull request released with a red run,
When the human asks the Assistant about it,
Then the instructions tell it to report the state and leave the repair to that Lead, changing nothing on the branch or pull request.

### ASSIST-ROLE-2: File text uses the host's file tool

WHEN the Factory Assistant creates or updates text intended for a file, the system SHALL instruct it to use the host's file tool instead of shell heredocs or expansions.

#### Scenario: writing text to a file

Given the Factory Assistant needs to create text for a contract file,
When it follows the shipped guidance,
Then the guidance tells it to write the text with the host's file tool, not a shell heredoc or expansion.

### ASSIST-ROLE-3: SPLICE commands use separate plain calls

WHEN the Factory Assistant runs sequential `splice.py` commands, the system SHALL instruct it to call each command separately with literal arguments, read its JSON result before the next call, and never pass values between calls through shell variables, command substitution or pipelines.

#### Scenario: using one command's result in the next

Given the Factory Assistant needs a value from a `splice.py` command's JSON result for a later command,
When it follows the shipped guidance,
Then it reads the JSON and makes a separate plain call with the literal value, without shell variables, command substitution or pipelines.

## Doctor at chat start
Status: implemented

### ASSIST-DOCTOR-1: Silent when ready

The system SHALL instruct the Factory Assistant to run `splice.py doctor` on the repository silently at the start of every chat and to say nothing about it when every check passes.

#### Scenario: ready repository

Given a repository where every doctor check passes,
When the human opens a new Assistant chat and asks a question,
Then the instructions tell it to answer the question without mentioning doctor.

### ASSIST-DOCTOR-2: Doctor fixes and the approved Board exception

The system SHALL instruct the Factory Assistant, when a doctor check fails, to say in plain words what is missing and file the fix as an ordinary contract a Lead delivers, except that a missing Board grouped by Status is repaired by the Assistant through the previewed `github-setup project` step only after the human explicitly approves all proposed changes.

#### Scenario: setup pull request just merged

Given `/splice-init` completed with every doctor check passing,
When the Assistant chat starts,
Then it is ready for the human's work and files no Finalize SPLICE setup contract.

#### Scenario: checkout behind the default branch

Given doctor's `version-pin` failing because this checkout's SPLICE is older than the default branch's pin,
When the Assistant chat starts,
Then the instructions tell it to ask the human to pull the default branch and start a new chat, filing nothing.

#### Scenario: approved missing-Board repair

Given doctor reports a missing Board grouped by Status and the human explicitly approves all changes in the Assistant's `github-setup project` preview,
When the Assistant follows its repair instructions,
Then it runs `github-setup project --apply` itself without requiring a Lead contract or manual view creation.

#### Scenario: missing-Board repair not approved

Given doctor reports a missing Board grouped by Status but the human has not approved the setup preview,
When the Assistant reports the proposed repair,
Then it creates no view.

#### Scenario: other doctor repairs still need a contract

Given doctor reports a missing process label,
When the Assistant reports the proposed repair,
Then its instructions require a Lead-delivered contract rather than applying the repair itself.

## Filing
Status: implemented

### ASSIST-FILE-1: Every contract is filed through SPLICE

The system SHALL instruct the Factory Assistant to file every new contract with `assistant file --title TITLE --body FILE` into Draft before presenting it for review, using `assistant intake --issue N` for contracts filed another way rather than manually writing Project lanes.

#### Scenario: new contract

Given the Assistant has written a contract,
When it follows the filing instructions,
Then it uses the SPLICE filing command with an explicit title and body file and verifies Draft before presenting the generated review card, with validation and approval still required.

### ASSIST-FILE-2: No unfiled proposals

The shipped Factory Assistant skill and contract-review-card reference SHALL forbid presenting an unfiled contract as a proposal or review card.

#### Scenario: filing unavailable

Given a contract body is drafted but filing has not succeeded,
When the Assistant reports the problem,
Then the guidance tells it to report the filing failure rather than show the draft as a proposal or review card.

## Reading contract cards
Status: implemented

### ASSIST-CARD-1: Show an existing card without changing delivery

The Factory Assistant's instructions SHALL require `assistant --issue N card` to show an existing filed contract's CLI-generated card as plain chat text at any delivery stage or after issue closure, without shelving, amending, approving or dispatching it merely to obtain the card.

#### Scenario: Approved contract requested again

Given the human asks to see an Approved contract's card,
When the Assistant follows its instructions,
Then it runs the read-only card command and shows its output, preserving approval and any reservation.

#### Scenario: completed delivery requested

Given the human asks for a closed contract's card,
When the Assistant follows its instructions,
Then it presents the generated contract summary and recorded delivery rows, including closure and learnings when recorded, without recreating the issue or changing its lane.

## Overview selection
Status: implemented

### ASSIST-OVERVIEW-1: Discuss what belongs in the overview

The system SHALL instruct the Factory Assistant, when framing a `hitl-decide`, drafting an `afk-spec` or framing a `hitl-spec`, to discuss with the human what, if anything, belongs in the overview, generally only big changes.

#### Scenario: decision includes overview scope

Given a human and Assistant framing a decision about a large product change,
When the Assistant writes the `hitl-decide` contract,
Then its instructions require discussing what should be materialized in the overview as part of the decision.

#### Scenario: already decided feature

Given an already decided new feature ready for an `afk-spec` contract,
When the Assistant drafts the contract,
Then its instructions require discussing the overview's part with the human.

#### Scenario: spec shaping framed

Given a human who wants to shape a spec live with a Lead,
When the Assistant frames the `hitl-spec` contract,
Then its instructions require discussing the overview's part with the human.

### ASSIST-OVERVIEW-2: New material is the human's choice

The system SHALL instruct the Factory Assistant not to add a new feature to the overview unless the human chooses to include it.

#### Scenario: no new overview coverage chosen

Given a human who wants a new feature specified but chooses no overview material,
When the Assistant writes the spec contract,
Then it records the overview part as `none` instead of automatically requiring a new page or deck slides.

## Intake
Status: implemented

### ASSIST-INTAKE-1: The class picks the Kind

The system SHALL instruct the Factory Assistant to classify each request for work as spec text the human wants to shape themselves, a decision (still undecided, with no spec text the human shapes), something broken needing a narrow fix or small behavior correction (whether or not a requirement already covers it), or a redesign or new feature (already decided), and pick `hitl-spec`, `hitl-decide`, `afk-fix`, or `afk-spec` then `afk-deliver` accordingly, `afk-deliver` alone when no specified behavior changes and `afk-research` when evidence is missing first.

#### Scenario: reported defect

Given the human reports that exports drop the last row, contrary to an implemented requirement,
When the Assistant writes the contract,
Then the instructions make its Kind `afk-fix` with the reproduction, and no `hitl-decide` is filed.

#### Scenario: small correction adds a requirement

Given the human reports broken export behavior needing a narrow, decided correction not yet covered by a requirement,
When the Assistant writes the contract,
Then the instructions make its Kind `afk-fix`, covering the requirement addition and its proof in the same pull request.

#### Scenario: redesign goes spec first

Given the human requests an already decided redesign of exports,
When the Assistant writes the contracts,
Then the instructions require `afk-spec` followed by `afk-deliver`, not `afk-fix`.

#### Scenario: new feature goes spec first

Given the human requests an already decided scheduled export feature,
When the Assistant writes the contracts,
Then the instructions require `afk-spec` followed by `afk-deliver`, not `afk-fix`.

#### Scenario: undecided correction needs a decision

Given a report of broken export behavior whose desired replacement behavior is undecided,
When the Assistant writes the contracts,
Then the instructions require `hitl-decide` first rather than treating `afk-fix` as authority to decide.

#### Scenario: missing evidence

Given the human asks which of two caching approaches is faster before deciding,
When the Assistant writes the contract,
Then the instructions make its Kind `afk-research`.

#### Scenario: human shapes the spec text

Given the human wants to fine-tune the export spec's wording themselves with a Lead,
When the Assistant writes the contract,
Then the instructions make its Kind `hitl-spec`, with no `hitl-decide` filed first.

#### Scenario: decision without spec text

Given the human must choose between two export formats and does not want to shape spec text,
When the Assistant writes the contracts,
Then the instructions require `hitl-decide` first, and `afk-spec` writes the decided format.

### ASSIST-INTAKE-2: No duplicate issues

The system SHALL instruct the Factory Assistant, taking in a request, to search for an existing issue with the same outcome and reconcile work already fixed or obsolete instead of filing a duplicate, keeping rework on its issue.

#### Scenario: rework of a merged change

Given a merged issue whose criteria turn out unmet,
When the human reports it,
Then the instructions tell it to keep the rework on that issue instead of filing a new one.

### ASSIST-INTAKE-3: Unplanned backlog left alone

The system SHALL instruct the Factory Assistant to leave unplanned issues unchanged until the human selects them.

#### Scenario: reviewing the backlog

Given fifty open issues with no milestone,
When the human asks the Assistant what is in the backlog,
Then the instructions tell it to list them, changing no issue's body, milestone, lane or labels.

### ASSIST-INTAKE-4: Closing without delivery

The system SHALL instruct the Factory Assistant to close an issue found to be a duplicate or decided not planned in one pass, a duplicate taking the original's milestone, and remove its item from the delivery Project.

#### Scenario: duplicate found

Given issue 52 duplicating open issue 41 in milestone 2.4,
When the Assistant closes it,
Then the instructions tell it to close issue 52 as a duplicate in milestone 2.4 and remove its Project card, after which its `status` reports `Closed, not delivered`.

## Contracts and approval
Status: implemented

### ASSIST-CONTRACT-1: The Assistant writes every contract

The system SHALL instruct the Factory Assistant to write every contract itself, check each claim it makes about existing code against the code, and validate the exact body with `validate` before proposing or approving it.

#### Scenario: human describes a change

Given the human describes the change they want,
When the Assistant prepares the contract,
Then the instructions tell it to draft the body and run `validate` on it, the human writing no contract text.

### ASSIST-CONTRACT-2: Validate precisely approved amendments without asking twice

WHEN the human requests changes to a filed contract shown on a review card, the system SHALL instruct the Factory Assistant to amend that same issue through the existing safeguards, verify all and only the specified edits, validate the exact result and present its updated card, honoring approval and explicit dispatch go given for those edits without another human turn.

#### Scenario: narrower scope requested

Given a filed contract's review card the human answers with "drop the mobile part",
When the Assistant revises the contract,
Then the instructions tell it to record the requested change with its chat source, keep the same issue number and link, validate the amended revision and show its updated card instead of treating the earlier reply as approval of the new revision.

#### Scenario: explicit amend and dispatch

Given an unstarted reviewed contract and a human instruction approving precise amendments and dispatch,
When the Assistant verifies only those amendments and validates the result,
Then it records approval and go for that exact revision, shows the updated card as a receipt and dispatches when eligible without another reply.

#### Scenario: approval with edits to an approve and start offer

Given an unstarted reviewed contract with an explicit approve-and-start offer,
When the human approves with specified edits and the Assistant verifies and validates only those edits,
Then both decisions apply to the amended revision and the updated card is a receipt, not another approval question.

#### Scenario: insufficient or mismatched consent

Given edits alone, approval alone, ambiguous or missing consent, extra or stale edits, an invalid result or a separate hold,
When the Assistant considers dispatch,
Then it stops rather than assuming consent or overriding the hold, including any required Budget exception reason.

### ASSIST-CONTRACT-3: Present the generated card conversationally

The shipped Factory Assistant skill and contract-review-card reference SHALL require the Assistant to present the CLI-generated issue-linked summary as plain chat text for conversational review rather than substitute an Assistant-authored proposal.

#### Scenario: conversational review

Given filing succeeded and returned a review card for a contract of any Kind,
When the Assistant presents the proposal,
Then it shows that generated summary as plain chat text and discusses the human's replies in their own words.

### ASSIST-CONTRACT-4: No contract-review forms

The shipped Factory Assistant skill and contract-review-card reference SHALL forbid question or user-input forms for reviewing proposed contracts or collecting their approval, requested changes or dispatch go.

#### Scenario: no review form

Given a filed contract is awaiting review or dispatch go,
When the Assistant needs the human's response,
Then the guidance tells it to converse in plain chat, never put the card or approval, changes or go controls in a form.

### ASSIST-CONTRACT-5: Forms only for quick small multiple-choice decisions

The Factory Assistant's instructions SHALL permit forms only for quick, small human decisions suited to multiple-choice options outside contract review, preferring plain chat otherwise and requiring any permitted form concerning an issue to name and link that issue.

#### Scenario: another blocking decision

Given a quick, small decision outside contract review fits multiple-choice options and a form is otherwise permitted,
When that form concerns an issue,
Then the guidance permits the form only for that decision and requires it to name and link that issue.

#### Scenario: a larger open-ended decision

Given a decision outside contract review is not quick and small or does not fit multiple-choice options,
When the Assistant discusses it with the human,
Then the guidance prefers plain chat instead of a question form.

### ASSIST-CONTRACT-6: Delivery scope includes the required status transition

WHEN the Factory Assistant writes or reviews an `afk-deliver` contract that names requirement IDs, the system SHALL keep each delivered feature's approved-to-implemented status-line change within scope and keep requirement and scenario wording changes outside the default scope.

#### Scenario: approved requirement delivery

Given an `afk-deliver` contract names a requirement in an `approved` feature,
When the Assistant writes or reviews the contract boundaries,
Then its scope includes changing that feature's status line to `implemented` and excludes changes to requirement or scenario wording.

## Decomposition
Status: implemented

The parent, sub-issue and blocking structure the Assistant files for larger work; the lifecycle rules for grouping
parents are in [Delivery lifecycle](lifecycle.md#planning-parents).

### ASSIST-PLAN-1: Parents, sub-issues and blocking edges

The system SHALL instruct the Factory Assistant to decompose work only when its outcomes need separate ownership or acceptance, into a parent issue with native sub-issues and native blocked-by edges whose reasons are stated, filing every known step at once and showing the human the map.

#### Scenario: a feature needing a decision first

Given a requested feature whose storage format is still undecided,
When the Assistant plans it,
Then the instructions tell it to file a parent with a `hitl-decide` sub-issue and the delivery sub-issues natively blocked by it, each blocker's reason stated, and to show the human that map.

### ASSIST-PLAN-2: Milestones assigned explicitly

The system SHALL instruct the Factory Assistant to assign each issue's milestone explicitly and never infer one from its parent, its sub-issues, its blockers or its text.

#### Scenario: sub-issue of a milestoned parent

Given a parent in milestone 2.4,
When the Assistant files a sub-issue under it,
Then the instructions tell it to set that sub-issue's milestone itself rather than assume the parent's.

### ASSIST-PLAN-3: Parents close on accepted children only

The system SHALL instruct the Factory Assistant never to dispatch a grouping parent, to close it with `close-parent` only once every sub-issue is closed as completed, and to bring a parent with a sub-issue closed as not planned or duplicate to the human.

#### Scenario: a cancelled child

Given a parent with one sub-issue closed as not planned and the others completed,
When the Assistant considers closing the parent,
Then the instructions tell it that the cancelled sub-issue proves nothing and to ask the human whether to file a replacement or close the parent as not planned.

## Dispatch
Status: implemented

### ASSIST-DISPATCH-1: One visible Lead chat

The system SHALL instruct the Factory Assistant, dispatching an issue, to create one visible native Lead chat in its own worktree with the dispatch prompt naming the issue, contract revision, start token and originating Assistant link, on the model dispatch printed when execution profiles are configured, and record that chat with `dispatch --lead`.

#### Scenario: dispatching a critical-tier contract

Given a repository with execution profiles and a `critical` contract,
When the human says go,
Then the instructions tell it to create the Lead chat on the `critical` tier's model that dispatch printed and record its link, without setting reasoning effort.

### ASSIST-DISPATCH-2: Assign the next-release milestone

The system SHALL instruct the Factory Assistant, before any Lead reservation (ordinary dispatch, retry or automatic pickup), to assign the selected issue to the exact established next-release milestone when it is missing or mismatched and leave an already-correct milestone unchanged.

#### Scenario: milestone already matches

Given a selected issue already assigned to the exact established next-release milestone,
When the Assistant prepares a Lead reservation,
Then the instructions tell it to leave the milestone unchanged.

#### Scenario: milestone is missing or mismatched

Given a selected issue with no milestone or a different milestone,
When the Assistant prepares a Lead reservation,
Then the instructions tell it to assign the exact established next-release milestone to that issue.

### ASSIST-DISPATCH-3: Verify the milestone before reservation

The system SHALL instruct the Factory Assistant to verify on GitHub that the selected issue carries the exact established next-release milestone before it reserves a Lead.

#### Scenario: ordinary, retry and pickup reservations

Given an ordinary dispatch, a retry or an automatic pickup,
When the Assistant is about to reserve a Lead,
Then the instructions tell it to verify the selected issue's exact milestone on GitHub first.

### ASSIST-DISPATCH-4: Block uncertain milestone assignments

IF the established next release is unclear or GitHub cannot confirm the exact assignment, THEN the system SHALL instruct the Factory Assistant to report a blocker and not dispatch, without guessing from related issues or changing unselected issues.

#### Scenario: next release is unclear

Given the current planning context does not establish the next release,
When the Assistant prepares a Lead reservation,
Then the instructions tell it to report the blocker and not dispatch.

#### Scenario: milestone cannot be confirmed

Given GitHub cannot confirm that the selected issue carries the exact next-release milestone,
When the Assistant prepares a Lead reservation,
Then the instructions tell it to report the blocker and not dispatch or change another issue.

## Supervising Leads
Status: implemented

### ASSIST-SUPERVISE-1: Missing reports are chased

The system SHALL instruct the Factory Assistant to read, each turn, the `status` of the issues it dispatched and ask the Lead of an issue showing `pause-unreported` or `completion-unreported` for the missing report without steering the delivery or messaging a Lead waiting on the human.

#### Scenario: silent Lead

Given a Lead showing `completion-unreported` that is not waiting on the human,
When the Assistant's turn reads that issue's `status`,
Then the instructions tell it to ask the Lead for the report and give it no other instruction.

#### Scenario: a missing report does not authorize an interruption

Given a Lead waiting on the human with `pause-unreported` still raised,
When the Assistant's turn reads that issue's `status`,
Then it does not message the waiting Lead for the report.

### ASSIST-SUPERVISE-2: Completions relayed, chats archived

The system SHALL instruct the Factory Assistant to relay a Lead's completion to the human and, when `status` or `ack` offers `archive_chat` for that Lead chat, archive exactly that chat with the host's native archive action, never deleting a chat, or tell the human which chat to archive when no archive action exists.

#### Scenario: Lead reported completion

Given a Lead that ran `close`, renamed its chat `Done #41 <title>` and messaged the Assistant,
When the Assistant's turn reads issue 41's `status`,
Then `status` offers `archive_chat` for that Lead chat, and the instructions tell the Assistant to relay the outcome and archive exactly that chat, leaving its deletion to the human.

### ASSIST-SUPERVISE-8: Offer follow-up for converted features

WHEN a Lead reports converted features left `approved`, the system SHALL instruct the Factory Assistant to relay their untested requirements and code or spec misalignments to the human and offer follow-up work bringing the features to `implemented`, filing a follow-up contract only on the human's go.

#### Scenario: gaps reported

Given a completion report naming a converted feature left `approved` with coverage gaps or misalignment,
When the Assistant relays the completion,
Then it names those gaps and offers a follow-up contract without filing until the human gives the go.

### ASSIST-SUPERVISE-3: Runner failures triaged

The system SHALL instruct the Factory Assistant, for an open `ci-runner-failure` notification issue, to write an ordinary contract for a repository cause, bring a runner or host cause to the human, and close the issue once it is no longer relevant.

#### Scenario: runner host offline

Given an open `ci-runner-failure` issue reporting an offline self-hosted runner,
When the Assistant triages it,
Then the instructions tell it to tell the human the runner host is down and file no contract.

### ASSIST-SUPERVISE-4: Cited clarification, not a new decision

WHEN a Working Lead asks an agent-to-agent clarification, the system SHALL instruct the Assistant to answer from the contract and its References, approved specs or the human's recorded decisions, citing its source without changing the contract.

#### Scenario: approved requirement answers the question

Given a Lead asks which behavior an approved requirement calls for,
When the Assistant answers,
Then it cites that requirement and the Lead remains Working without a human question form.

#### Scenario: no source authorizes expansion

Given a Lead asks whether it may change an excluded user-visible behavior,
When the Assistant finds no existing authority for that expansion,
Then it identifies the need for the Lead's direct-human boundary question rather than authorizing a contract change as clarification.

### ASSIST-SUPERVISE-5: Point to the waiting Lead, never re-ask

WHEN a Lead notifies the Assistant before opening its direct-human form, the system SHALL instruct the Assistant to draw the human's attention only to that Lead and its question without re-asking it in an Assistant form or messaging the Lead until the human's answer is recorded, except for a human-requested hold.

#### Scenario: human sees the Assistant first

Given the Assistant received only an attention notification identifying the issue and Lead chat link, with no question content, before the Lead attempts to open its form,
When it draws the human's attention to the wait,
Then it points to that Lead chat without presenting another answer form, answering on the human's behalf or assuming the host left a blocking form or native badge open.

#### Scenario: no agent turn interrupts the question

Given a Lead waiting on the human and an Assistant with an answer or update for it,
When the human's answer has not been recorded and no human-requested hold applies,
Then the Assistant sends no message into the Lead chat and defers its answer until the human's answer is recorded.

#### Scenario: the human requests a hold

Given a Lead waiting on the human,
When the human requests a hold on its consequential actions,
Then the Assistant may send that hold into the waiting Lead chat, but no unrelated answer or update.

### ASSIST-SUPERVISE-6: Amend from the recorded Lead answer

WHEN a paused Lead records a human answer authorizing a contract or Budget change, the system SHALL instruct the Assistant to amend from that recorded answer while the issue remains Input needed, leaving resume to the same Lead on the amended revision.

#### Scenario: human expands the boundary

Given the Lead recorded the expansion approval with its decision summary,
When the Assistant amends,
Then the amendment cites that recorded answer without asking the human to answer the Lead's question again.

### ASSIST-SUPERVISE-7: Its forms never relay Lead questions

The system SHALL instruct the Assistant to reserve native question forms for its own quick, small multiple-choice human decisions permitted by ASSIST-CONTRACT-5, never questions relayed from Leads or contract review governed by ASSIST-CONTRACT-4.

#### Scenario: dispatch permission needed

Given a proposed dispatch lacking the human's explicit go for that issue,
When the Assistant needs that decision,
Then it asks in plain chat, never a form, and no approval or clarification substitutes for the go.

#### Scenario: Lead already obtained the amendment decision

Given a Lead's recorded human answer authorizes an amendment,
When the Assistant prepares that amendment,
Then it uses the recorded answer rather than asking the Lead's question again or presenting amendment review in a form.

## Staying available
Status: implemented

### ASSIST-AVAIL-1: No sub-agents

The Factory Assistant agent SHALL allow no sub-agents.

#### Scenario: large investigation

Given the human asks for a deep investigation of a performance problem,
When the Assistant acts,
Then the agent offers it no sub-agent to start, and its instructions tell it to frame bigger work as a contract for a Lead.

### ASSIST-AVAIL-2: Never wait

The system SHALL instruct the Factory Assistant never to wait on delivery monitoring through blocking waits, watch commands, sleeps, poll loops, long `timeout` commands or background shells, reserving blocking native forms for its own decisions needing the human under ASSIST-SUPERVISE-7.

#### Scenario: long CI run

Given the human asks to know when a full run finishes,
When the Assistant replies,
Then the instructions tell it to report the current state without waiting on the run and check again next turn.

## History repair operator
Status: implemented

The authorized history repair of [Public records and private data](public-records.md#authorized-history-repair)
applies only while no delivery is active, so no Lead can run it; the Factory Assistant runs it as a one-time maintenance step, never the human by hand.

### ASSIST-REPAIR-1: The Assistant runs history repair on the human's go for the exact preview

WHERE the human asks to repair this repository's earlier publications, the system SHALL instruct the Factory Assistant to run `splice.py repair` itself, review its preview with the human item by item, original values shown only from its private output, and apply only the preview whose digest the human's go names while no delivery is reserved or active, taking no authority from a delivery, an upgrade or an earlier approval alone.

#### Scenario: repair requested

Given the human asks the Assistant to clean up this repository's earlier publications,
When the Assistant acts,
Then the instructions tell it to run the preview itself, walk the human through each item from the preview's private output, record their dispositions, protected spans and approved decision summaries as a new preview and never ask them to run the command.

#### Scenario: usage restoration offered

Given a preview listing a usage restoration from this clone's held detail,
When the Assistant reviews it with the human,
Then the instructions tell it to present restoring or declining as the human's decision for that item, never restoring by default.

#### Scenario: go for the exact digest

Given a reviewed preview,
When the human gives their go,
Then the instructions tell it to apply only with that preview's digest, and a go for an earlier or different preview is no go for this one.

#### Scenario: no go from other authority

Given a merged SPLICE upgrade, an approved contract or a finished delivery,
When no human go names a repair preview,
Then the instructions tell the Assistant to apply nothing.

#### Scenario: work in progress

Given an issue reserved, Working, Input needed or Merging,
When the human gives their go,
Then the instructions tell it to apply only once the factory is idle and to start no work meanwhile, never running the repair from a Lead's delivery.

## Learning triage
Status: approved

### ASSIST-TRIAGE-1: The learnings digest is a notification

The system SHALL instruct the Factory Assistant to read the open learnings digest and all its publication pages, propose evidence-backed duplicate groupings and existing-issue matches with reported and delivered fixes distinguished, and propose remaining fixes with their owning source, rough size and order, drafting contracts only for human-chosen fixes and never approving, dispatching or editing the digest itself.

#### Scenario: digest triage

Given an open `learnings-digest` issue with five entries,
When the Assistant's turn starts,
Then the instructions tell it to propose groupings and fixes to the human, giving the digest no lane and no approval.

#### Scenario: duplicate and delivered findings

Given several findings and a matching issue with accepted, merged delivery evidence,
When the Assistant triages them,
Then it proposes individual delivered outcomes citing that issue and each finding's evidence, subject to the human's choice, without filing duplicates or assuming the pinned release contains the fix.

#### Scenario: uncertain similarity

Given a finding with only a similar issue title or unavailable fix evidence,
When the Assistant triages it,
Then it states the uncertainty and leaves the finding unresolved rather than claiming delivery.

## Learnings, upkeep and upgrades
Status: implemented

### ASSIST-TRIAGE-2: SPLICE core stays out of the repository

The system SHALL instruct the Factory Assistant, when a learning or request needs a change to SPLICE core, to file no local contract for it and never to propose or make an in-place edit of SPLICE's files, offering a project-layer adaptation where one fits and contributing the change to SPLICE as an issue on SPLICE's repository ([Learnings](learnings.md#contributing-to-splice)).

#### Scenario: CLI defect

Given a learning whose fix is a change to `splice.py`,
When the Assistant triages it,
Then the instructions tell it to file no contract changing SPLICE's code in the repository and to propose an issue on SPLICE's repository.

### ASSIST-UPGRADE-1: Upgrade on the human's go

The system SHALL instruct the Factory Assistant, when a newer SPLICE release is available or the human asks to upgrade, to show the release notes between the pinned and the target release when it can read them, saying so and going on without them when it cannot, file one whole-release `afk-deliver` upgrade contract from its fixed template, labelled `splice-upgrade`, and dispatch it on the human's go once no other issue is Working, Input needed or Merging.

#### Scenario: dashboard shows a SPLICE release

Given the dependency dashboard lists a newer SPLICE release,
When the Assistant plans releases with the human,
Then the instructions tell it to show the breaking changes since the pinned version, file the upgrade contract, and dispatch it only after the human's go and while nothing else is in progress.

#### Scenario: release notes unreadable

Given a newer SPLICE release whose release notes the Assistant cannot read because SPLICE's repository is unreachable,
When the human asks to upgrade,
Then the instructions tell it to say the notes are unavailable and still file the upgrade contract for the human's approval.

### ASSIST-UPGRADE-2: Open contracts follow a new contract form

The system SHALL instruct the Factory Assistant, once a merged SPLICE upgrade changes the contract form, to rewrite every open contract into the new form through a normal amendment and leave completed contracts unchanged.

#### Scenario: new form section

Given a merged upgrade whose contract form adds a section,
When the Assistant next handles open contracts,
Then the instructions tell it to amend each open contract into the new form with its usual approval.

## Informed upgrade review
Status: implemented

These requirements supplement the whole-release contract and ordinary
[Human gates](human-gates.md#explicit-go); they change neither upgrade proof nor migration permissions.

### ASSIST-UPGRADE-5: Release information accompanies review

WHEN asking the human to approve a SPLICE upgrade, the Factory Assistant SHALL show the filed, validated contract's review card together with the readable release notes since the pinned release, highlighting breaking changes, or an explicit statement that those notes are unavailable.

#### Scenario: notes available at the decision

Given the human requested a target release and its intervening release notes are readable,
When the Assistant presents the validated upgrade for approval,
Then the approval message includes its card and the changes since the pin, with breaking changes highlighted.

#### Scenario: unavailable notes do not prevent review

Given the requested release's notes cannot be read,
When the Assistant files and validates its upgrade contract,
Then the approval message shows the card and the notes' unavailability without requiring a separate acknowledgment or waiving upgrade proof.

### ASSIST-UPGRADE-6: Early adoption is part of approval

WHEN the human requests a specific SPLICE release younger than the dashboard's seven-day hold, the Factory Assistant SHALL disclose its age and explain with the review card that approving this upgrade includes early adoption of that release.

#### Scenario: requested young release

Given a requested release published two days ago,
When the Assistant asks for approval,
Then it states that age and the early-adoption consequence without asking for a second waiver.

The dashboard's hold and its existing exception for SPLICE's releases in SPLICE's own repository remain unchanged
([Dependency upkeep](dependency-upkeep.md#dependency-dashboard)).

### ASSIST-UPGRADE-7: One reply may approve and authorize starting

WHEN presenting the validated upgrade to the release the human requested, the Factory Assistant SHALL explicitly offer one reply approving that issue's exact revision and target and authorizing its start when idle.

#### Scenario: informed affirmative reply

Given the card and release information accompany an explicit request to approve and start when idle,
When the human replies affirmatively,
Then that reply supplies both approval and dispatch go for that issue, revision and target, with both decisions and their source recorded on the issue.

#### Scenario: naming a release or approving alone

Given a human request naming a release before review, or a reply giving approval alone,
When the Assistant considers dispatch,
Then neither is treated as authorization to start the upgrade.

#### Scenario: proposal changes

Given an affirmative reply for one upgrade revision and target,
When the proposed revision changes beyond explicitly approved edits or the target changes,
Then the changed proposal returns through ordinary validation and review rather than inheriting the earlier go.

#### Scenario: tier and budget edits with approval and go

Given a validated upgrade card with disclosed target and release information offering approve-and-start,
When the human approves with specified tier and budget edits and the Assistant verifies and validates only those edits,
Then it records approval and authorization against the amended revision and same target, shows a receipt and starts when idle without another reply, granting neither installation-preview approval nor a human sign-off.

#### Scenario: renewed discussion

Given the upgrade has approval and go but has not started,
When the human starts discussing it again,
Then the Assistant holds consequential action under the ordinary re-discussion rules rather than dispatching on the earlier reply.

## Upgrade priority while work finishes
Status: implemented

This wait precedes reservation: the upgrade's dispatch and start still enforce the exclusive window in
[Delivery lifecycle](lifecycle.md#splice-upgrades-run-alone).

### ASSIST-UPGRADE-8: Hold ordinary starts, not existing work

WHILE an authorized SPLICE upgrade is blocked by other deliveries, the Factory Assistant SHALL hold new ordinary dispatches while allowing existing work to finish.

#### Scenario: all blocking lanes count

Given an upgrade has the human's go and other issues are reserved, Working, Input needed or Merging,
When the Assistant considers starting it,
Then it names those blockers without reserving or starting the upgrade, steering their deliveries or starting ordinary work around them.

### ASSIST-UPGRADE-9: Surface a blocker needing the human once

WHEN a blocker of an authorized upgrade needs the human, the Factory Assistant SHALL flag that blocker once without repeatedly prompting on subsequent eligibility checks.

#### Scenario: blocker waits for input

Given a blocking Lead is in Input needed,
When the Assistant first reports why the upgrade cannot start,
Then it points the human to that Lead's question once and leaves the delivery with its owner.

### ASSIST-UPGRADE-10: Preserve mandatory exceptions while waiting

WHILE an authorized upgrade awaits an idle window, the Factory Assistant SHALL preserve the mandatory dispatch exceptions for full-run failure repairs and malware or KEV security contracts.

#### Scenario: repair unblocks a frozen queue

Given an upgrade waiting on current work and a full-run failure repair needed to unblock the queue,
When the Assistant picks up the repair,
Then it dispatches the repair under the existing exception and reports it, leaving the upgrade waiting until all blocking work finishes.

#### Scenario: urgent security work

Given an upgrade waiting without a reservation and a malware or KEV contract,
When the Assistant picks up that contract,
Then the existing mandatory security dispatch and reporting rules still apply.

These exceptions do not permit another delivery during a reserved or active upgrade.

### ASSIST-UPGRADE-11: Recheck without waiting

WHEN a normal Assistant turn or Lead completion message provides an opportunity to recheck a waiting upgrade, the same Assistant SHALL dispatch it on the recorded original go once eligible, without asking again or running a monitoring loop, poll or background wait.

#### Scenario: last blocker finishes

Given the unchanged upgrade retains its sourced go and the last blocker reports completion,
When the Assistant rechecks and finds no reserved, Working, Input needed or Merging issue,
Then it dispatches that upgrade without another human confirmation.

#### Scenario: still busy on a normal turn

Given blockers still exist,
When the Assistant rechecks on its next ordinary turn,
Then it remains available to the human and starts no watch, sleep, polling loop or background wait.

## Upgrade closure and successor
Status: implemented

### ASSIST-UPGRADE-12: The outgoing Assistant finishes the upgrade

WHEN a SPLICE upgrade merges, the outgoing Factory Assistant SHALL finish its completion handling, including relaying the checkout-update outcome and archiving the finished Lead chat when offered, before handing new work to its successor.

#### Scenario: closure after the pin moves

Given the upgrade merged and the primary checkout still has the earlier pin,
When the outgoing Assistant handles completion,
Then the explicit upgrade-completion path lets it finish closure and obtain the Lead archive action without first requiring a manual pull, while ordinary skew refusals remain unchanged.

#### Scenario: Lead archival before handoff

Given the upgrade Lead has closed and its archive action is offered,
When the outgoing Assistant hands over,
Then it has archived exactly that Lead chat using the normal native action, never deleted it.

#### Scenario: archival unavailable

Given the host offers no archive action,
When the outgoing Assistant finishes completion,
Then it tells the human which finished Lead chat to archive before supplying the handoff.

### ASSIST-UPGRADE-13: Use the actual Factory Assistant

WHEN handing off an upgrade, the outgoing Assistant SHALL use the actual Factory Assistant agent as successor, starting it with the supplied prompt only if the host supports selecting that agent, otherwise directing the human to open that agent manually and paste the prompt.

#### Scenario: no agent selector

Given native chat creation cannot select the Factory Assistant agent,
When the outgoing Assistant hands over,
Then it supplies the prompt for a manually opened Factory Assistant chat rather than creating a general chat that merely loads a skill.

#### Scenario: agent selector available

Given the host supports starting a chat with the actual Factory Assistant agent,
When the outgoing Assistant hands over,
Then it starts that agent with the supplied prompt without making the human copy it.

### ASSIST-UPGRADE-14: Supply a short starting prompt

WHEN handing off an upgrade, the outgoing Assistant SHALL supply a short ready-to-use prompt naming the previous and new versions and linking its own chat, asking the successor to read available context, archive that predecessor chat and resume work.

#### Scenario: context link, not a second record

Given an upgrade from one release to another,
When the outgoing Assistant prepares the prompt,
Then it contains the two versions and predecessor chat link, not a hand-written summary, snapshot comment, mandatory standing-decisions digest or special queue checklist.

### ASSIST-UPGRADE-15: Read before archiving the predecessor

WHEN receiving an upgrade handoff, the successor Factory Assistant SHALL read the context the host makes available before archiving the predecessor chat, following its own definitions without requiring complete history.

#### Scenario: bounded context

Given the host exposes only excerpts of the predecessor chat,
When the successor starts,
Then it reads those excerpts before archiving the predecessor, without blocking on full history or trying to archive itself.

### ASSIST-UPGRADE-16: Context grants no new go

WHEN ordinary work was held across an upgrade handoff, the successor Factory Assistant SHALL propose that work again for the human's fresh go rather than treating linked context as dispatch authority.

#### Scenario: earlier ordinary go in the predecessor

Given an ordinary contract was held during the upgrade and its earlier go appears in the linked chat,
When the successor resumes work,
Then it proposes the contract for a new go in its own conversation and does not dispatch from the inherited context.

## Project integrations in upgrade contracts

The integration scope and review criteria are defined once in
[Dependency upkeep](dependency-upkeep.md#splice-upgrade-integration-points). They supplement the fixed template
without changing ASSIST-UPGRADE-1's filing, human-go or dispatch rules. Unavailable notes still do not prevent
filing: the Assistant reports their absence, but that absence authorizes no unverified project edit or passing
upgrade proof.

## Preview release upgrades
Status: implemented

### ASSIST-UPGRADE-3: Upgrade to a preview release on request

The system SHALL instruct the Factory Assistant, when the human asks to upgrade SPLICE to a preview release `v<version>-preview.<n>`, to file the same whole-release upgrade contract from its fixed template naming that preview release, dispatched like any SPLICE upgrade.

#### Scenario: trying a preview release

Given a repository pinning SPLICE 2.2.0 and a preview release `v2.3.0-preview.2`,
When the human asks the Assistant to upgrade SPLICE to `v2.3.0-preview.2`,
Then the instructions tell it to file the `splice-upgrade` contract whose Lead runs `splice.py upgrade 2.3.0-preview.2 --apply`, and dispatch it only after the human's go and while nothing else is in progress.

### ASSIST-UPGRADE-4: Nothing else is installed

The system SHALL instruct the Factory Assistant, when the human asks to install SPLICE from anything other than a release or a preview release, such as a branch, a commit or another tag, to say that only releases and preview releases can be installed and file no upgrade contract for it.

#### Scenario: following SPLICE's main branch

Given a repository with SPLICE installed,
When the human asks the Assistant to upgrade SPLICE to the latest commit of SPLICE's default branch,
Then the instructions tell it to say that only releases and preview releases can be installed, and it files no upgrade contract for that commit.

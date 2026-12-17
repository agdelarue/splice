---
type: product-spec
domain: factory
summary: "What the Factory Assistant does for the human: check the setup, take in requests, write contracts, create Leads, supervise their reports and stay available."
implements: []
depends_on: ["docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/dependency-upkeep.md"]
---

# Factory Assistant

The Factory Assistant is the human's one front door to the factory. It owns contracts and supervised assignments
and supervised assignments only. The lane rules it works under are in [Delivery lifecycle](lifecycle.md); what it
may approve, dispatch and decide for the human, and what it never answers for them, is in
[Human gates](human-gates.md) and [Contracts and kinds](contracts.md).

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

### ASSIST-CONTRACT-2: Requested changes restart the card

The system SHALL instruct the Factory Assistant, when the human asks for a change to a contract shown on a review card, to revise that same issue through the existing amendment safeguards, validate the revised exact body and show its updated issue-linked card again before approving.

#### Scenario: narrower scope requested

Given a filed contract's review card the human answers with "drop the mobile part",
When the Assistant revises the contract,
Then the instructions tell it to record the requested change with its chat source, keep the same issue number and link, validate the amended revision and show its updated card instead of treating the earlier reply as approval of the new revision.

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

Given the Lead recorded the quoted expansion approval with its own chat as source,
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

## Learnings, upkeep and upgrades
Status: implemented

### ASSIST-TRIAGE-1: The learnings digest is a notification

The system SHALL instruct the Factory Assistant to read an open learnings digest and propose duplicate groupings, the fixes worth making with their owning source and rough size, and an order, drafting contracts only for the fixes the human chooses and never approving, dispatching or editing the digest itself.

#### Scenario: digest triage

Given an open `learnings-digest` issue with five entries,
When the Assistant's turn starts,
Then the instructions tell it to propose groupings and fixes to the human, giving the digest no lane and no approval.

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

## Project integrations in upgrade contracts

The approved, unbuilt integration scope and review criteria are defined once in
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

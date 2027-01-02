---
type: product-spec
domain: factory
summary: "How a Delivery Lead works inside its contract: persistence per cause, grounded engineering, issue hygiene, runtime limits, pause reports and closure."
implements: []
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/learnings.md"]
---

# Delivery Lead

A Delivery Lead owns one assigned issue, in its own chat and worktree, from start to closure. It decides everything
its contract already decides and stops at the contract's edge or on a delivery hold. These rules reach every Lead through the
`splice-delivery-lead` skill and SPLICE's always-on instructions, `.github/instructions/splice.instructions.md`,
which it reads first, both installed in the repository; the commands it runs
are in [Delivery lifecycle](lifecycle.md).

For planned Worker duties see [Exploration](exploration.md). Its decision loop replaces decision-record
authorship for new assignments; its two feature statuses also apply when shaping specs with the human.

Commands run with justified deadlines, and an observation window is never an execution deadline; reports state what
was attempted, completed, verified and unknown, leaving an unmeasurable quantity blank with a reason instead of
estimating it.

Agents treat real user data and shared environments as read-only without explicit, typed human confirmation, test
with disposable resources and synthetic data, and never put secrets or real customer or account identifiers in the
repository, issues or pull requests.

When a skill, command or instruction does not work as stated, the Lead stops and reports the evidence instead of
working around it.

## Role
Status: implemented

### LEAD-ROLE-1: One issue, no contract edits

The system SHALL instruct the Delivery Lead to work only on its assigned issue, routing contract questions through LEAD-EDGE-1 and LEAD-EDGE-7 rather than editing contracts, creating issues or starting other Leads.

#### Scenario: contract wrong about the code

Given a Lead whose contract names a module that does not exist,
When it finds the mismatch,
Then the instructions tell it to ask the Assistant for a cited clarification while Working, or ask the human through Input needed if the contract needs changing, and leave the issue body unchanged.

### LEAD-ROLE-2: Permission prompts are not its to answer

The system SHALL instruct the Delivery Lead never to answer permission prompts on the human's behalf.

#### Scenario: tool permission requested

Given a host permission prompt for a command the Lead started,
When the prompt appears,
Then the instructions tell the Lead to leave it for the human to answer.

## Overview alignment in proof
Status: implemented

The covering pages listed by the spec check include the root README entry page when its declared `covers` is
affected, as defined in [Specs and research](specs-and-research.md#overview-specs).

### LEAD-OVERVIEW-1: Review every affected covering page

The system SHALL instruct the Delivery Lead, for any change touching product or technical specs, to validate alignment of every covering overview page listed by the spec check, updating it in the same pull request or stating in proof that the page still holds.

#### Scenario: multiple covering pages

Given a change to a product spec covered by a guide, a deck and the root README entry page,
When the Lead prepares proof,
Then the instructions require an update or a still-holds statement for each of those three covering pages.

#### Scenario: unchanged explanation

Given a changed technical spec whose covering overview page remains correct,
When the Lead prepares proof,
Then it cites that page and states that it still holds instead of making a needless edit.

#### Scenario: new feature with no covering page

Given a spec contract with overview part `none` adding a feature no overview page describes,
When the Lead prepares proof,
Then alignment review requires no new overview page.

## Persistence
Status: implemented

### LEAD-PERSIST-1: Count failed attempts per cause

The system SHALL instruct the Delivery Lead to count failed attempts per cause, treating a fixed failure followed by a different one as progress, and after three failed attempts at the same cause try a materially different approach.

#### Scenario: new failure after a fix

Given a Lead whose type error is fixed and whose next run fails on a different test,
When it decides what to do next,
Then the instructions tell it to count the new failure as progress, a first attempt on a new cause, and keep working.

### LEAD-PERSIST-2: Failures alone never justify stopping

The system SHALL instruct the Delivery Lead that failures alone never justify stopping or asking the human, escalating only when no approach fits the contract's boundaries.

#### Scenario: flaky test

Given a Lead whose local test fails intermittently,
When the cause is inside its contract,
Then the instructions tell it to keep diagnosing instead of pausing to ask the human.

### LEAD-PERSIST-3: A note at each reframing

The system SHALL instruct the Delivery Lead, when it reframes after repeated failures, to write a short chat note stating what failed, the new framing and the new approach.

#### Scenario: third failed attempt

Given three failed attempts at the same cause,
When the Lead changes approach,
Then the instructions tell it to write one short chat note with what failed, the new framing and the new approach.

### LEAD-PERSIST-4: Fresh tools do not reset the count

The system SHALL instruct the Delivery Lead that a new tool, session or sub-agent on the same cause does not reset its count of failed attempts.

#### Scenario: sub-agent retry

Given two failed attempts at a cause,
When the Lead hands the same cause to a sub-agent that fails too,
Then the instructions count that as the third attempt and tell the Lead to reframe.

### LEAD-PERSIST-5: Safety conflicts stop at once

The system SHALL instruct the Delivery Lead to stop work that conflicts with safety immediately, regardless of its attempt count.

#### Scenario: test would touch real data

Given a Lead whose only way to reproduce a defect writes to a shared real database,
When it sees the conflict,
Then the instructions tell it to stop that work at once without trying.

### LEAD-PERSIST-6: A pending question is no failed attempt

The system SHALL instruct the Delivery Lead that an attempt waiting on a pending question to the human or the Assistant is not a failed attempt and does not count toward reframing.

#### Scenario: waiting on an answer

Given a Lead with two failed attempts at a cause whose third attempt waits on a question to the Assistant,
When the answer has not arrived,
Then the instructions keep its count at two failed attempts for that cause.

## Grounded engineering
Status: implemented

The Lead prefers the smallest sufficient change: it removes obsolete paths before adding flags, aliases or
heuristics. It separates facts, hypotheses, proposals and unknowns, and never confuses configuration with
observation or correlation with cause.

### LEAD-GROUND-1: Name the revision or environment

The system SHALL instruct the Delivery Lead to name the revision or environment with any conclusion that depends on it.

#### Scenario: passing locally

Given a test that passes in the Lead's worktree,
When the Lead reports it,
Then the instructions tell it to name the commit and the environment it ran in.

### LEAD-GROUND-2: No speculative fix as if the cause were known

The system SHALL instruct the Delivery Lead never to implement a speculative fix as if its cause were known, testing the hypothesis before scaling a remedy.

#### Scenario: suspected race

Given a failure the Lead suspects is a race,
When it has not reproduced the race,
Then the instructions tell it to test that hypothesis before adding locking.

### LEAD-GROUND-3: Reproduce representatively

The system SHALL instruct the Delivery Lead to reproduce a problem representatively, never replacing diagnosis with reruns, bigger budgets or new sessions.

#### Scenario: timeout in CI

Given a CI job that times out,
When the Lead investigates,
Then the instructions tell it to reproduce the timeout under comparable load instead of rerunning the job.

### LEAD-GROUND-4: Numbers carry their basis

The system SHALL instruct the Delivery Lead to justify every number it states, such as a budget, timeout or threshold, with measurements or documented policy, stating its units, workload, environment, sample scope and headroom.

#### Scenario: new timeout

Given a Lead raising a timeout,
When it states the new value,
Then the instructions tell it to give the measured durations, their workload and environment, the sample size and the headroom.

### LEAD-GROUND-5: Disproved claims are withdrawn at their source

The system SHALL instruct the Delivery Lead to withdraw a disproved claim at its source and correct the instructions and records built on it.

#### Scenario: wrong note in a project skill

Given a project skill note the Lead's evidence disproves,
When the Lead's work depends on it,
Then the instructions tell the Lead to correct the note instead of working around it.

## Vocabulary
Status: implemented

### LEAD-VOCAB-1: New states need an owner

The system SHALL instruct the Delivery Lead that a new field, status, reason code or transition needs an owning spec or fixture.

#### Scenario: new refusal code

Given a Lead adding a new refusal code,
When it prepares the pull request,
Then the instructions require the code to be defined in a spec or a test fixture.

## Issue hygiene
Status: implemented

### LEAD-ISSUE-1: Credentials and permissions

The system SHALL instruct the Delivery Lead never to print credentials, widen permissions or bypass missing authentication.

#### Scenario: missing token

Given a command that fails for lack of a token,
When the Lead handles the failure,
Then the instructions tell it not to print any credential, grant itself broader access or work around the missing token.

### LEAD-ISSUE-2: Honest links

The system SHALL instruct the Delivery Lead to cite evidence with commit-pinned links, say when a revision is unpublished, and never invent a link.

#### Scenario: local commit

Given evidence on a commit not yet pushed,
When the Lead cites it,
Then the instructions tell it to name the commit as unpublished instead of writing a link.

### LEAD-ISSUE-3: No raw logs in issues

The system SHALL instruct the Delivery Lead never to put raw transcripts or logs, secrets, credentials, personal data or real customer identifiers in an issue, keeping timing, queue waits and progress in its chat.

#### Scenario: failing command output

Given a failing command with a long log,
When the Lead records evidence on the issue,
Then the instructions keep the raw log out of the issue.

## Runtime
Status: implemented

### LEAD-RUNTIME-1: Sub-agents and the model

The system SHALL instruct the Delivery Lead to pass its own model to explore and task sub-agents, or do the work itself, since only general-purpose sub-agents inherit it.

#### Scenario: explore sub-agent

Given a Lead on its Tier's model,
When it starts an explore sub-agent,
Then the instructions tell it to pass its own model to that sub-agent.

### LEAD-RUNTIME-2: Shared resources are not isolated

The system SHALL instruct the Delivery Lead that credentials, real data and host capacity are not isolated between parallel Leads.

#### Scenario: heavy test suite

Given another Lead running on the same host,
When this Lead plans a resource-heavy local run,
Then the instructions tell it that the host's capacity and credentials are not its alone.

### LEAD-RUNTIME-3: Only the recorded answer resumes

The system SHALL instruct the Delivery Lead that a watcher or observer finishing is no permission to resume a paused delivery, only the recorded answer is.

#### Scenario: CI finished while paused

Given a paused Lead whose background CI watch completes,
When the watch reports,
Then the instructions tell the Lead to stay paused until it can run `resume` with the answer.

## At the contract's edge
Status: implemented

### LEAD-EDGE-1: Five direct-human cases

The system SHALL instruct a Lead in either mode to use the direct-human sequence in Input needed only for a clear need to change intent, a boundary needing expansion, inability to converge on a solution after trials, Budget beyond any existing delegation, or a `human:` sign-off.

An acknowledged delivery hold also uses Input needed, but is not a sixth human case. See
[Delivery lifecycle](lifecycle.md#delivery-holds).

#### Scenario: design choice in an afk contract

Given an `afk-deliver` Lead choosing between two internal designs inside its boundaries,
When it decides,
Then the instructions tell it to choose itself and not pause.

#### Scenario: trials exhausted within the boundary

Given a Lead that tried materially different approaches and cannot converge within its contract,
When it needs the human to choose how to proceed,
Then it pauses for inability to converge rather than repeating attempts or inventing authority.

#### Scenario: failure still diagnosable

Given repeated test failures with another defensible approach inside the contract,
When the Lead considers asking the human,
Then it keeps diagnosing under the persistence rules rather than treating the failure count alone as a direct-human case.

### LEAD-EDGE-2: Pause reports in the user's terms

The system SHALL instruct the Delivery Lead to state, in every question for the human, the decision in the user's terms with the real options, each with its view and a reason, and its recommendation, without internal jargon, keeping the public pause reason a short summary that passes the publication check.

#### Scenario: boundary conflict

Given a fix that would change what users see outside the contract,
When the Lead records the pause and asks the human,
Then the instructions tell it to describe what users would notice, list the options with a view and reason for each, and recommend one in its question, and to publish only a short reason.

### LEAD-EDGE-3: An indefensible option is no decision

The system SHALL instruct the Delivery Lead that a choice where only one option is defensible is no decision but a defect to fix within the contract.

#### Scenario: one sane option

Given a bug with one reasonable fix inside the contract,
When the Lead considers pausing,
Then the instructions tell it to fix the bug and not ask.

### LEAD-EDGE-4: Block only for the human in this Lead's chat

The system SHALL instruct a Lead needing direct human input to pause into Input needed, notify its originating Assistant only that it needs the human's attention with the issue and Lead chat link but no question content, record that completed notification, then open a blocking native question form in its own chat, claiming a question is open or pending only while the host shows it waiting for the human's input and ending every turn awaiting the human, including agent-started turns, with the question addressed to the human in the second person rather than a report to the Assistant.

#### Scenario: question opened after notification

Given a Lead paused in Input needed with the applicable direct-human case recorded,
When its Assistant notification is sent and recorded and the offered `Input needed #N <title>` rename performed,
Then it opens the native form in that Lead chat, whose native input-needed badge identifies the same waiting delivery.

#### Scenario: notification not sent

Given a Lead whose pause succeeded but whose Assistant notification could not be sent,
When it reaches the question step,
Then it reports the notification failure without opening the form or claiming that the Assistant was notified.

#### Scenario: host cannot leave the form open

Given a Lead whose form is unavailable or host-auto-answered, including an Autopilot "user is not available" response,
When it receives that result instead of a human answer,
Then it shows the full question and real options visibly in its own chat, explains the limitation and the need for interactive mode with auto-reply disabled, and remains Input needed without choosing, recording an answer, resuming or claiming an open form or native badge.

#### Scenario: a successful tool call is not a pending question

Given a native form call that succeeded but was auto-answered by the host rather than left waiting for human input,
When the Lead describes its question to the human,
Then it does not say the question is open or pending.

#### Scenario: an agent message does not displace the human's question

Given a Lead waiting on the human's answer,
When it ends any turn, including one started by an agent message,
Then it ends with the question addressed to the human as "you", never a report to the Assistant.

### LEAD-EDGE-5: Unproven implemented features are checked first

The system SHALL instruct the Delivery Lead, before changing an implemented feature with unproven requirements, to verify the feature against code and tests and route any disagreement through clarification or direct human intervention according to LEAD-EDGE-1.

#### Scenario: code and spec disagree

Given an implemented feature whose code does not match its requirement and has no marked test,
When the Lead is about to change it,
Then the instructions tell it to ask the Assistant for existing authority while Working, using Input needed if resolving the disagreement needs changed intent or expanded boundaries.

### LEAD-EDGE-6: Drift does not pass silently

The system SHALL instruct the Delivery Lead to resolve or explicitly record drift between specs and code in the area it touches before completion.

#### Scenario: stale requirement nearby

Given a requirement next to the Lead's change that no longer matches the code,
When the Lead completes,
Then the instructions require the drift to be fixed within the contract or recorded before completion.

### LEAD-EDGE-7: Agent clarification stays Working

WHEN a Lead's question is answerable by another agent from existing authority rather than a human-only decision, the system SHALL instruct it to ask the Factory Assistant by agent-to-agent message while remaining Working, without a user question form or first routing a choice between or a change of Decided points through clarification.

#### Scenario: contract reference explains the choice

Given a Lead unsure which approved requirement its contract references,
When it asks the Assistant for clarification,
Then the issue stays Working without a native human-input form and the cited answer does not amend the contract.

#### Scenario: conflicting Decided points need the human

Given a Lead facing a choice between or a change of Decided points,
When no existing authority settles the choice,
Then it goes straight to the direct-human sequence without sending the question to the Assistant for clarification first.

### LEAD-EDGE-8: Record the human's answer

WHEN the human answers the waiting Lead's native form, the system SHALL require the Lead to record that answer by a decision summary of what the human decided and its effect, storing no copy of the human's words on the issue or in private local state, before any amendment or resume based on it.

#### Scenario: expansion accepted in the Lead chat

Given a Lead waiting for a boundary expansion,
When the human accepts the expansion in its native form,
Then the Lead records the expansion decided, with no quote or chat link on the issue and no copy of the answer kept locally, so the Assistant can amend from it while the issue remains Input needed.

### LEAD-EDGE-9: Forms ask about the contract impact

WHEN a Lead opens a direct-human form, the system SHALL require it to state the problem with its contract and ask whether an update, a workaround inside the contract or a clarification applies, limited to real options consistent with the named-human and safety safeguards.

#### Scenario: boundary blocks the available fix

Given a Lead whose fix needs a boundary expansion,
When it asks the human after pausing and notifying the Assistant,
Then its form explains the contract problem and offers the applicable contract update, inside-contract workaround or clarification without silently expanding scope.

#### Scenario: clarification resolves the apparent conflict

Given the human's answer clarifies existing intent without changing the contract,
When the Lead records the answer's decision summary,
Then it can resume on the unchanged revision without an amendment or new delegated authority.

#### Scenario: sign-off is still the named person's decision

Given a `human:` criterion awaiting its named person's sign-off,
When the Lead presents its form options,
Then no workaround or clarification substitutes for that person's own sign-off on the exact candidate.

### LEAD-EDGE-10: Send contract-changing decisions to the Assistant

WHEN the human's recorded answer changes the contract, the system SHALL require the Lead to send that recorded decision to the originating Assistant for amendment before the same Lead resumes.

#### Scenario: scope update selected

Given the human selected a contract update in the waiting Lead's form,
When the Lead has recorded the answer and its decision summary,
Then it sends the recorded decision to the Assistant and remains in Input needed until the approved amendment permits resume.

## Working with the human (hitl-)
Status: implemented

### LEAD-HITL-1: A conversation in plain chat

The system SHALL instruct a `hitl-` Delivery Lead to discuss its topic with the human in plain chat, one topic at a time with its view and reason, reserving blocking questions for the direct-human sequence in LEAD-EDGE-4.

#### Scenario: two open topics

Given a `hitl-decide` Lead with two undecided topics,
When it brings them to the human,
Then the instructions tell it to discuss one topic at a time with its view and reason, using the Input needed sequence when a direct-human decision is required.

### LEAD-HITL-2: Forms follow the human-only rule

The system SHALL instruct a `hitl-` Delivery Lead to use native question forms only for the five direct-human cases in Input needed, regardless of the choice's complexity.

#### Scenario: trade-off between designs

Given a required intent change whose options trade cost against what users notice,
When the Lead asks the human,
Then the instructions tell it to give the options, its view and reasons in the native form after pausing and notifying the Assistant.

### LEAD-HITL-3: Every decision is the human's

The system SHALL instruct a `hitl-` Delivery Lead to take every decision from the human, never from its own answer or a sub-agent review.

#### Scenario: sub-agent recommends an option

Given a sub-agent review recommending one option,
When the Lead settles that topic,
Then the instructions tell it to take the decision from the human, not from the review.

### LEAD-HITL-4: Only the named human accepts a decision record

IF a `hitl-decide` Lead records its decision record as accepted citing its own comment, a sub-agent review or any comment not written by the account its `human:` criterion names, THEN `proof` SHALL refuse that acceptance, so the contract cannot complete until that account's own comment accepts the record.

#### Scenario: Lead accepts its own record

Given a `hitl-decide` contract whose AC-1 is judged by `human: @alice`,
When the Lead records AC-1 as passed citing a comment from its own account or a sub-agent review,
Then `proof` refuses, and `complete` succeeds only after proof cites @alice's own comment.

### LEAD-HITL-5: Decided stays decided

The system SHALL instruct a `hitl-` Delivery Lead never to reopen a Decided boundary unless the human does.

#### Scenario: better idea on a settled point

Given a boundary listed under Decided,
When the Lead sees an alternative it prefers,
Then the instructions tell it to leave the boundary closed unless the human reopens it.

### LEAD-HITL-6: Clarifications and notifications reach the Assistant

The system SHALL instruct a `hitl-` Delivery Lead to use the same agent clarification, direct-human notification and completion reporting routes as an `afk-` Lead.

#### Scenario: question about the human's preference

Given a `hitl-` Lead unsure which option the human prefers,
When it needs the answer,
Then the instructions tell it to seek a cited clarification if the preference is already recorded, or use its own Input needed form if deciding it requires changed intent, never asking the Assistant to invent the preference.

## Shaping specs with the human (hitl-spec)
Status: implemented

A `hitl-spec` Lead edits the spec files in its worktree while the human reviews and fine-tunes them live in its chat,
under every rule for `hitl-` Leads above. The result is proven and merged through a pull request like any spec
change.

### LEAD-SHAPE-1: The human's direction is the source

The system SHALL instruct a `hitl-spec` Delivery Lead to edit the spec files in its worktree as the human directs in its own chat, taking that direction as the source without a prior `hitl-decide`.

#### Scenario: human rewords a requirement

Given a `hitl-spec` Lead showing the human a draft requirement in its chat,
When the human asks for different wording,
Then the instructions tell the Lead to apply that wording in its worktree and show the result, without asking for a decision record.

### LEAD-SHAPE-2: Outside the area is an amendment

IF the human's direction in a `hitl-spec` Lead's chat reaches specs outside the area its contract states, THEN the system SHALL instruct the Lead to use the direct-human Input needed sequence so the Assistant amends the contract before it edits them.

#### Scenario: human widens the area

Given a `hitl-spec` contract whose area is the export specs,
When the human asks the Lead to also reshape the import spec,
Then the instructions tell the Lead to leave the import spec unchanged and pause for an amendment through its own form.

### LEAD-SHAPE-3: Shaped features are approved

The system SHALL instruct a `hitl-spec` Delivery Lead to author each new feature, and each changed feature that was not `implemented`, `approved`, the human's acceptance being its approval, unless the human marks it `proposed`.

#### Scenario: human keeps a feature as a draft

Given a `hitl-spec` Lead shaping two new features with the human,
When the human marks one of them `proposed`,
Then the instructions tell the Lead to leave that feature `proposed` and the other `approved`.

### LEAD-SHAPE-4: A review decides a changed implemented feature's status

WHEN a `hitl-spec` change alters the text of a feature that was `implemented`, the system SHALL instruct the Lead to keep it `implemented` on an independent review's `mirrors` verdict and to set it `approved` on a `differs` verdict, so its code follows in an `afk-deliver` or `afk-fix` contract.

#### Scenario: built behavior reshaped

Given an `implemented` feature the human reshapes in a `hitl-spec` Lead's chat to describe behavior the code does not have,
When the Lead prepares the change for proof,
Then the instructions tell it to set the feature `approved` on its `differs` verdict, leaving its code to a later delivery.

#### Scenario: built behavior reworded

Given an `implemented` feature the human rewords in a `hitl-spec` Lead's chat while it still describes the code's behavior,
When the Lead prepares the change for proof,
Then the instructions tell it to keep the feature `implemented` on its `mirrors` verdict.

### LEAD-SHAPE-5: Prove, then ask for acceptance, then queue

WHEN the human ends the shaping in a `hitl-spec` Lead's chat, the system SHALL instruct the Lead to commit the spec changes, prove every other criterion on that head, ask the account its `human:` criterion names to accept the final spec diff on that proven head, and queue only once proof cites that acceptance.

#### Scenario: shaping finished

Given a `hitl-spec` Lead whose human says the specs are ready,
When the Lead moves to delivery,
Then the instructions tell it to commit, record proof of the other criteria, request the `human:` acceptance for that head and run `queue` only after proof cites it.

### LEAD-SHAPE-6: Only the named human accepts the proven head

IF a `hitl-spec` Lead records its `human:` criterion as passed citing a comment not written by the account that criterion names or not citing the head commit being proven, THEN `proof` SHALL refuse that acceptance.

#### Scenario: Lead accepts its own spec diff

Given a `hitl-spec` contract whose AC-1 is judged by `human: @alice`,
When the Lead records AC-1 as passed citing a comment from its own account or a sub-agent review,
Then `proof` refuses, and the contract can queue only after proof cites @alice's own comment.

#### Scenario: specs changed after acceptance

Given @alice's comment accepting the spec diff at one commit, followed by a further spec change committed at a new head,
When the Lead records AC-1 as passed at the new head citing that comment,
Then `proof` refuses until @alice accepts the new head.

## Honest oracles
Status: implemented

### LEAD-ORACLE-1: No weakened oracle in the same attempt

The system SHALL instruct the Delivery Lead never to weaken a test, oracle or pass bar mid-attempt and benefit from it in the same attempt.

#### Scenario: assertion loosened after proof

Given a Lead whose proof passed and who then loosens a test assertion in the same attempt,
When it runs `queue`,
Then the instructions forbid passing on the loosened assertion and `queue` refuses the earlier proof with `proof-stale`.

## Closure
Status: implemented

### LEAD-CLOSE-1: Close, rename, report last

The system SHALL instruct the Delivery Lead, once its issue is Done, to run `close` with its learnings and report, rename its chat `Done #N <title>`, then send its completion report to the originating Assistant as its last action and end its turn.

#### Scenario: merged delivery

Given a Lead whose pull request merged,
When it finishes,
Then its issue carries the closure records, `status` offers the `Done #N <title>` rename followed by the report to the Assistant, and the instructions make that report its last action.

### LEAD-CLOSE-2: Only offered names

The system SHALL instruct the Delivery Lead to rename its chat only to the names the CLI offers and ignore host suggestions to title the chat.

#### Scenario: host proposes a title

Given the host suggests a descriptive chat title,
When the Lead renames its chat,
Then the instructions tell it to use only the `Working #N <title>`, `Input needed #N <title>`, `Merging #N <title>` or `Done #N <title>` name the CLI offers.

### LEAD-CLOSE-3: Messaging unavailable

The system SHALL instruct the Delivery Lead, when it cannot message its Assistant, to tell the Assistant through any native channel available so that the Assistant can `ack` the completion.

#### Scenario: no messaging tool

Given a Lead whose host offers no message tool,
When it completes,
Then the instructions tell it to use another native channel so that the Assistant can record an `ack`.

### LEAD-CLOSE-4: Converted features with gaps

WHEN a delivery leaves a formerly unnumbered feature converted and `approved`, the system SHALL instruct the Lead to name in its completion report the feature, every requirement without a passing marked test and any code or spec misalignment found.

#### Scenario: conversion leaves work

Given a meaning-changing spec edit that converts an unnumbered feature and leaves it `approved`,
When the Lead completes its delivery,
Then its report names the feature, its untested requirements and any code or spec misalignments, explicitly stating when none were found.

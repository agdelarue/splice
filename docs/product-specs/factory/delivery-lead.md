---
type: product-spec
domain: factory
summary: "How a Delivery Lead works inside its contract: persistence per cause, grounded engineering, issue hygiene, runtime limits, pause reports and closure."
implements: []
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/learnings.md"]
---

# Delivery Lead

A Delivery Lead owns one assigned issue, in its own chat and worktree, from start to closure. It decides everything
its contract already decides and stops only at the contract's edge. These rules reach every Lead through the
`splice-delivery-lead` skill and SPLICE's always-on instructions, `.github/instructions/splice.instructions.md`,
which it reads first, both installed in the repository; the commands it runs
are in [Delivery lifecycle](lifecycle.md).

## Role
Status: implemented

### LEAD-ROLE-1: One issue, no contract edits

The system SHALL instruct the Delivery Lead to work only on its assigned issue, pausing toward the Assistant on a contract problem rather than editing contracts, creating issues or starting other Leads.

#### Scenario: contract wrong about the code

Given a Lead whose contract names a module that does not exist,
When it finds the mismatch,
Then the instructions tell it to pause toward its Assistant and leave the issue body unchanged.

### LEAD-ROLE-2: Permission prompts are not its to answer

The system SHALL instruct the Delivery Lead never to answer permission prompts on the human's behalf.

#### Scenario: tool permission requested

Given a host permission prompt for a command the Lead started,
When the prompt appears,
Then the instructions tell the Lead to leave it for the human to answer.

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
Status: approved

### LEAD-EDGE-1: What pauses each mode

The system SHALL instruct the Delivery Lead to pause toward the Assistant, on an `afk-` contract, only for budget, a tooling or environment failure it could not work around, a boundary conflict or a spec defect, and on a `hitl-` contract only for a contract change.

#### Scenario: design choice in an afk contract

Given an `afk-deliver` Lead choosing between two internal designs inside its boundaries,
When it decides,
Then the instructions tell it to choose itself and not pause.

### LEAD-EDGE-2: Pause reports in the user's terms

The system SHALL instruct the Delivery Lead to state, in every pause report and question, the decision in the user's terms with the real options, each with its view and a reason, and its recommendation, without internal jargon.

#### Scenario: boundary conflict

Given a fix that would change what users see outside the contract,
When the Lead reports the pause,
Then the instructions tell it to describe what users would notice, list the options with a view and reason for each, and recommend one.

### LEAD-EDGE-3: An indefensible option is no decision

The system SHALL instruct the Delivery Lead that a choice where only one option is defensible is no decision but a defect to fix within the contract.

#### Scenario: one sane option

Given a bug with one reasonable fix inside the contract,
When the Lead considers pausing,
Then the instructions tell it to fix the bug and not ask.

### LEAD-EDGE-4: Never block the chat on a question

The system SHALL instruct the Delivery Lead, pausing toward the Assistant, to record the pause, send and record its report, follow the `INPUT #N <title>` rename and end its turn.

#### Scenario: question sent

Given a Lead that paused and reported to its Assistant,
When the report is recorded,
Then the instructions tell it to rename its chat `INPUT #N <title>` and end its turn.

### LEAD-EDGE-5: Unproven implemented features are checked first

The system SHALL instruct the Delivery Lead, before changing an implemented feature with unproven requirements, to verify the feature against code and tests and pause to ask which side is desired when they disagree.

#### Scenario: code and spec disagree

Given an implemented feature whose code does not match its requirement and has no marked test,
When the Lead is about to change it,
Then the instructions tell it to pause asking the Assistant which side is desired.

### LEAD-EDGE-6: Drift does not pass silently

The system SHALL instruct the Delivery Lead to resolve or explicitly record drift between specs and code in the area it touches before completion.

#### Scenario: stale requirement nearby

Given a requirement next to the Lead's change that no longer matches the code,
When the Lead completes,
Then the instructions require the drift to be fixed within the contract or recorded before completion.

## Working with the human (hitl-)
Status: implemented

### LEAD-HITL-1: A conversation in plain chat

The system SHALL instruct a `hitl-` Delivery Lead to work with the human in plain chat, one topic at a time, giving its view on each topic and the reason for it.

#### Scenario: two open topics

Given a `hitl-decide` Lead with two undecided topics,
When it brings them to the human,
Then the instructions tell it to raise one topic at a time, each with its view and the reason.

### LEAD-HITL-2: Forms only for very simple choices

The system SHALL instruct a `hitl-` Delivery Lead to use question or user-input forms only for a very simple choice.

#### Scenario: trade-off between designs

Given a decision whose options trade cost against what users notice,
When the Lead asks the human,
Then the instructions tell it to discuss the options in plain chat rather than through a form.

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

### LEAD-HITL-6: The Assistant hears only contract changes and the completion report

The system SHALL instruct a `hitl-` Delivery Lead to contact the Assistant only for a contract change and its completion report.

#### Scenario: question about the human's preference

Given a `hitl-` Lead unsure which option the human prefers,
When it needs the answer,
Then the instructions tell it to ask the human in its own chat, not the Assistant.

## Honest oracles
Status: implemented

### LEAD-ORACLE-1: No weakened oracle in the same attempt

The system SHALL instruct the Delivery Lead never to weaken a test, oracle or pass bar mid-attempt and benefit from it in the same attempt.

#### Scenario: assertion loosened after proof

Given a Lead whose proof passed and who then loosens a test assertion in the same attempt,
When it runs `queue`,
Then the instructions forbid passing on the loosened assertion and `queue` refuses the earlier proof with `proof-stale`.

## Closure
Status: approved

### LEAD-CLOSE-1: Close, rename, report last

The system SHALL instruct the Delivery Lead, once its issue is Done, to run `close` with its learnings and report, rename its chat `DONE #N <title>`, then send its completion report to the originating Assistant as its last action and end its turn.

#### Scenario: merged delivery

Given a Lead whose pull request merged,
When it finishes,
Then its issue carries the closure records, `status` offers the `DONE #N <title>` rename followed by the report to the Assistant, and the instructions make that report its last action.

### LEAD-CLOSE-2: Only offered names

The system SHALL instruct the Delivery Lead to rename its chat only to the names the CLI offers and ignore host suggestions to title the chat.

#### Scenario: host proposes a title

Given the host suggests a descriptive chat title,
When the Lead renames its chat,
Then the instructions tell it to use only the `WORKING #N <title>`, `INPUT #N <title>`, `MERGING #N <title>` or `DONE #N <title>` name the CLI offers.

### LEAD-CLOSE-3: Messaging unavailable

The system SHALL instruct the Delivery Lead, when it cannot message its Assistant, to tell the Assistant through any native channel available so that the Assistant can `ack` the completion.

#### Scenario: no messaging tool

Given a Lead whose host offers no message tool,
When it completes,
Then the instructions tell it to use another native channel so that the Assistant can record an `ack`.

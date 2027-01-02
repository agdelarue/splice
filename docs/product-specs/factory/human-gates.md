---
type: product-spec
domain: factory
summary: "Who judges each acceptance criterion, how a named person signs off, how decision records are accepted, and the human's explicit go and scoped delegations."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md"]
---

# Human gates

The human decides; agents deliver. Every acceptance criterion names its judge, a `human: @login` criterion is the
named account's own recorded sign-off on the exact candidate, and nothing starts without the human's explicit go.
The contract that carries these criteria is described in [Contracts and kinds](contracts.md).

With [Exploration](exploration.md), Decision records below applies to legacy work only. Choosing in
conversation is not a sign-off on an assignment, a publication or a spec diff.

## Three judges
Status: implemented

Each criterion uses the strongest judge that can decide it: `hard:` a deterministic tool or test, `agentic:` an
independent read-only review against a rubric fixed in advance, `human: @login` the named GitHub account's sign-off.

### GATE-JUDGE-1: Every criterion names its judge

WHEN a contract is validated, the system SHALL refuse a criterion whose Judged by does not start with `hard:`, `agentic:` or `human: @login`.

#### Scenario: no judge

Given a criterion whose Judged by reads `review`,
When the Assistant validates the contract,
Then validation refuses it, naming the three judges.

### GATE-JUDGE-2: Human criteria name an account

IF a `human:` criterion names a role instead of a GitHub login, THEN the system SHALL refuse the contract.

#### Scenario: role as judge

Given a criterion judged by `human: product owner`,
When the Assistant validates the contract,
Then validation refuses it, stating that a human criterion names the GitHub account that decides.

### GATE-JUDGE-3: No verdict replaces another

IF any required criterion lacks a passing verdict with readable evidence for the current contract revision, THEN `queue` and `complete` SHALL refuse, whatever passed for the other criteria.

#### Scenario: agentic pass over a hard failure

Given proof where an `agentic:` review passes and a `hard:` test criterion fails,
When the Lead runs `queue`,
Then it refuses with `proof-missing`, naming the failing criterion.

#### Scenario: inconclusive review

Given proof where an `agentic:` criterion is `inconclusive`,
When the Lead runs `queue`,
Then it refuses, naming that criterion.

### GATE-JUDGE-4: The builder never judges its own work

WHERE a criterion is judged by `agentic:`, the contract instructions SHALL define its judge as an independent reviewer in a separate read-only context applying a rubric fixed in advance, and state that the builder never judges its own work.

#### Scenario: design review

Given a criterion judged by `agentic: read-only UX review`,
When the Lead proves it,
Then the verdict comes from a separate read-only reviewer and cites the screenshots it judged, never from the Lead's own narrative or a confidence score.

## Human sign-off
Status: implemented

A `human: @login` criterion is asked last, on the exact candidate, and passes only with that account's own comment
on the issue, newer than the review pause the Lead recorded for it on the current contract revision.

### GATE-HUMAN-1: Asked last

WHILE any required criterion not judged by `human:` lacks a passing verdict, `proof` and `status` SHALL NOT return a human review request.

#### Scenario: a test still failing

Given a contract with AC-4 judged by `human: @alice` and AC-1 failing,
When the Lead records proof,
Then the result carries no `human_review`.

### GATE-HUMAN-2: The review request

WHEN every required criterion other than those judged by `human:` passes in recorded proof, `proof` and `status` SHALL return `human_review` with, for each pending human criterion, the criterion, the @login, its text, the exact commit, the pull request once it exists, the evidence to review and the next command `pause --review AC-n`.

#### Scenario: everything else passed

Given a contract whose only pending criterion is AC-4 judged by `human: @alice`,
When the Lead records proof in which every other criterion passes,
Then the result names AC-4, @alice, the proven commit, the pull request link and the `pause --review AC-4` command.

### GATE-HUMAN-3: The Lead waits in Input needed

WHEN the Lead runs `pause --review AC-n`, the system SHALL record a review pause for that `human:` criterion on the current contract revision and move the issue to Input needed, refusing with `invalid-plan` a criterion that is not judged by `human: @login`.

#### Scenario: review pause

Given AC-4 judged by `human: @alice`,
When the Lead runs `pause --review AC-4` with a reason and the Assistant as next actor,
Then the issue is in Input needed with a review pause naming AC-4 and @alice.

#### Scenario: hard criterion

Given AC-1 judged by `hard: tests/test_export.py`,
When the Lead runs `pause --review AC-1`,
Then the command refuses with `invalid-plan`.

### GATE-HUMAN-4: The named account's own comment

IF a passing verdict for a `human: @login` criterion cites no comment on the issue written by that account, THEN `proof` SHALL refuse it.

#### Scenario: answer relayed by someone else

Given AC-4 judged by `human: @alice`,
When the Lead records AC-4 as passed citing a comment by @bob,
Then proof refuses, stating that the criterion passes only with a comment by @alice.

### GATE-HUMAN-5: No sign-off without a review pause

IF no review pause for a `human:` criterion is recorded on the current contract revision, THEN `proof` SHALL refuse a passing verdict for that criterion.

#### Scenario: sign-off before asking

Given @alice commented approval on the issue before any review pause for AC-4,
When the Lead records AC-4 as passed citing that comment,
Then proof refuses, directing the Lead to pause with `--review AC-4` first.

#### Scenario: review pause on an older revision

Given a review pause for AC-4 recorded before the contract was amended,
When the Lead records AC-4 as passed on the amended revision,
Then proof refuses until a review pause for AC-4 is recorded on the current revision.

### GATE-HUMAN-6: The sign-off answers the latest review

IF the cited comment by @login is not newer than the latest review pause for that criterion, THEN `proof` SHALL refuse the passing verdict.

#### Scenario: earlier comment reused

Given @alice's comment from a first review and a second review pause for AC-4 after rework,
When the Lead records AC-4 as passed citing the first comment,
Then proof refuses, stating that the comment must be newer than the latest review pause.

### GATE-HUMAN-7: Stale sign-off blocks integration

IF recorded proof cites a human sign-off that no longer answers the latest review pause on the current revision, THEN `queue` and `complete` SHALL refuse with `proof-stale`.

#### Scenario: review requested again after proof

Given proof that cites @alice's sign-off for AC-4, followed by a new review pause for AC-4,
When the Lead runs `queue`,
Then it refuses with `proof-stale` until AC-4 is proven again.

### GATE-HUMAN-8: The Lead asks the person directly

WHEN a Lead reaches a `human: @login` criterion, the delivery workflow instructions SHALL require the direct-human pause, Assistant notification and native form sequence in the waiting Lead's own chat, with a question on the issue mentioning @login and sign-off only by that account's own issue comment.

#### Scenario: someone else signs off

Given a criterion judged by `human: @alice` while the Lead's `gh` runs as @bob,
When the Lead pauses for her review,
Then it posts the question on the issue mentioning @alice and opens its own native form after notifying the Assistant, with no proxy answer counting as her sign-off.

#### Scenario: the human in the chat

Given a criterion judged by `human: @bob` while the Lead's `gh` runs as @bob,
When the Lead pauses for his review,
Then the Lead notifies the Assistant and asks @bob directly in its own native form with the commit and evidence.
After this review pause, @bob posts his own issue comment signing off on that exact commit, stating his decision and its origin without a transcript or chat link.
Only then does the Lead record the answer as a decision summary citing that comment.

#### Scenario: form answer from the wrong person

Given AC-4 judged by `human: @alice` and a form answer by @bob,
When the Lead records its evidence,
Then @bob's answer cannot pass AC-4 and the named-human review remains unresolved until @alice's own comment.

### GATE-HUMAN-9: The Assistant never answers a human criterion

The Factory Assistant's instructions SHALL forbid it to relay, answer or decide a `human: @login` criterion, even under a delegation, allowing it only to point the human to the Lead waiting for that sign-off.

#### Scenario: human asks the Assistant to approve

Given a Lead waiting in Input needed for @alice's sign-off on AC-4,
When @alice tells the Assistant "looks good",
Then the Assistant points her to the waiting Lead and the issue, and records nothing as her sign-off.

### GATE-HUMAN-10: Waiting sign-offs stay visible

WHILE a Lead waits on a human criterion whose @login is not the human the Assistant works with, the Factory Assistant's instructions SHALL require it to watch that issue for a new comment from @login and tell the human who is holding which issues without messaging the Lead before its human answer is recorded, except for a human-requested hold.

#### Scenario: comment arrives

Given a Lead waiting on @alice for AC-4 on issue 41,
When @alice comments on issue 41,
Then the Assistant does not message the waiting Lead before its human answer is recorded, except for a human-requested hold, and its next summary lists which issues still wait on whom.

## Decision records
Status: implemented

A `hitl-decide` contract produces a decision record: one comment on its issue, accepted by the named person and
frozen at completion. Decision records are dated inputs, never authority; an `afk-spec` contract writes them into
the specs.

### GATE-DECIDE-1: Completion cites the accepted record

WHEN a Lead completes a `hitl-decide` contract, the system SHALL refuse with `decision-record-missing` unless `--decision-record URL` names a comment on the issue that the passing `human:` criterion cites as its evidence.

#### Scenario: no record named

Given a `hitl-decide` contract whose criteria all pass,
When the Lead runs `complete --contract REV` without `--decision-record`,
Then the command refuses with `decision-record-missing`.

#### Scenario: record not cited by the sign-off

Given a decision record comment that the passing `human:` criterion does not cite,
When the Lead completes with that comment's URL,
Then the command refuses with `decision-record-missing`.

### GATE-DECIDE-2: The accepted text is frozen

WHEN a `hitl-decide` contract completes, the system SHALL record the decision record's full text in the completion checkpoint.

#### Scenario: record edited later

Given a completed `hitl-decide` issue whose decision record comment is edited afterwards,
When an `afk-spec` contract cites the decision,
Then the completion checkpoint still carries the text the person accepted.

### GATE-DECIDE-3: Decision record content

WHEN a Lead writes a decision record, the delivery workflow instructions SHALL require it to state the topic and goal, numbered decisions on desired behavior each with its reason, rejected options with reasons, what is not decided, the facts relied on with citations, the specs it affects and the earlier records it supersedes.

#### Scenario: record drafted

Given a `hitl-decide` Lead that settled three decisions with the human,
When it posts the decision record,
Then the comment lists the three numbered decisions with reasons, the rejected options, the open points, the cited facts, the affected specs and any superseded record.

## Explicit go
Status: implemented

Approving a contract and deciding to spend agent time on it now are different decisions.

### GATE-GO-1: Explicit go per dispatch

The Factory Assistant's instructions SHALL allow it to dispatch a Lead only on the human's explicit go for that issue in the current conversation, never on approval, Approved or an earlier standing delegation alone.

#### Scenario: approved but not started

Given an approved contract in Approved and a delegation to approve dependency upgrades,
When the human has not said go for that issue in this conversation,
Then the Assistant does not run `dispatch` and proposes the issue for the human's go.

#### Scenario: one instruction approves edits and dispatch

Given an unstarted reviewed contract and explicit go approving specified edits, directly or in reply to an approve-and-start offer,
When the Assistant verifies only those edits and validates and records approval against the amended revision,
Then that same instruction authorizes dispatch of the amended revision without another human turn, unless a separate hold applies.

### GATE-GO-2: Pickup exceptions

WHEN the Factory Assistant picks up a `ci-full-failure` contract, or a malware or actively exploited (KEV) security contract in a repository with dependency upkeep, its instructions SHALL require it to dispatch the contract without a per-issue go and report each such dispatch to the human.

#### Scenario: full-run failure

Given a `ci-full-failure` contract the reporter filed and approved,
When the Assistant picks it up,
Then it dispatches a Lead and tells the human it did so.

#### Scenario: failure contract not yet Approved

Given a `ci-full-failure` contract the reporter could not approve for lack of a project token,
When the Assistant picks it up,
Then it approves the contract itself at low priority, dispatches a Lead and reports it to the human.

### GATE-GO-3: Amending a pickup contract needs the go

WHEN a pickup-exception contract needs an amendment, the Factory Assistant's instructions SHALL allow it to amend the contract only on the human's go.

#### Scenario: failure contract scope change

Given a dispatched `ci-full-failure` contract whose Lead pauses for a scope change,
When the Assistant prepares the amendment,
Then it asks the human and amends only on their go.

### GATE-GO-4: Re-discussion holds consequential action

WHEN the human starts discussing an issue that is running, about to be dispatched or being amended, the Factory Assistant's instructions SHALL require it to ask the running Lead to hold consequential action or to hold its own dispatch or amendment, distinguishing the Lead's acknowledged hold in Input needed from a human question.

#### Scenario: second thoughts on a running issue

Given a Lead Working on issue 41,
When the human asks the Assistant whether issue 41 should export PDF too,
Then the Assistant asks the Lead to hold any consequential action, answers the exploration without changing the contract and directs a confirmed need for expansion to that Lead's direct-human sequence.

#### Scenario: existing contract answers the exploration

Given a human question about a Working issue whose contract already decides the behavior,
When the Assistant cites the existing decision,
Then the acknowledged hold remains in Input needed without a native human form or changed intent, and neither the question nor the citation authorizes resume.

#### Scenario: discussion before dispatch

Given an unstarted Approved issue,
When the human reopens discussion before dispatch,
Then the Assistant withholds dispatch without creating a Lead hold or changing the lane.

### GATE-GO-5: Questions are not decisions

IF the human asks a question, explores or thinks aloud, THEN the Factory Assistant's instructions SHALL require it to answer without acting on it.

#### Scenario: thinking aloud

Given an Approved issue,
When the human says "I wonder whether we should start this now",
Then the Assistant answers and does not dispatch.

## Delegations
Status: implemented

The human can delegate part of their authority to the Assistant for a stated scope, in an explicit chat message.

### GATE-DELEG-1: A delegation is explicit and scoped

The Factory Assistant's instructions SHALL allow it to act under a delegation only when an explicit human message in its chat grants it for a stated scope, citing that message as the source of every decision it makes under it, by its link only in private chat and, in public records, by a decision summary stating the delegation's scope, never the message's words or link.

#### Scenario: technical choices delegated

Given the human wrote "you decide technical choices inside contracts under #40",
When a Lead on a sub-issue of #40 asks which library to use,
Then the Assistant answers, citing the link to that message in its reply to the Lead.

#### Scenario: delegated approval recorded

Given that delegation and an approval the Assistant records under it,
When the approval record is written,
Then it names `delegated-assistant` and states the delegation's scope, technical choices inside contracts under #40, without the message's words or link.

### GATE-DELEG-2: Human intervention stays with the Lead

WHEN a Lead needs one of the five direct-human decisions rather than a clarification from existing authority, the Factory Assistant's instructions SHALL require it to point the human to the waiting Lead's native form instead of relaying or re-asking that question.

#### Scenario: no delegation

Given no delegation covering expansion to an excluded path,
When the Lead pauses and notifies the Assistant before opening its native form with options,
Then the Assistant points to that Lead and uses its recorded human answer for any amendment rather than collecting an answer elsewhere.

#### Scenario: clarification needs no new delegation

Given a Lead's question is answered by its contract's References,
When the Assistant has no delegation to make a new decision,
Then it can still cite that existing answer while the Lead stays Working, without treating clarification as delegated authority.

### GATE-DELEG-3: Powers never implied by a delegation

The Factory Assistant's instructions SHALL forbid it, under a delegation that does not name that exact power, to start new work, change scope, authority, product intent, safety or real-data boundaries, or act on an issue the human is discussing.

#### Scenario: delegation for answers

Given a delegation to answer technical questions under #40,
When a Lead asks to widen its scope to a new service,
Then the Assistant points to the Lead's direct-human scope question rather than treating the technical delegation as permission to expand scope.

### GATE-DELEG-4: Delegated decisions are reported

WHEN the Factory Assistant decides under a delegation, its instructions SHALL require it to tell the human what it decided in its next reply.

#### Scenario: delegated answer

Given the Assistant answered a Lead under a delegation,
When it next replies to the human,
Then the reply states the question, its decision and the delegation it relied on.

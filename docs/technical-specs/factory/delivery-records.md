---
type: technical-spec
domain: factory
summary: "The delivery records SPLICE writes as issue comments, the commit statuses it sets, and how state derives from them."
implements: ["LIFE-LANE-1", "LIFE-LANE-3", "LIFE-DISPATCH-1", "LIFE-PROOF-1", "LIFE-PROOF-2", "LIFE-PAUSE-3", "LIFE-CLOSE-2", "LIFE-STATUS-2", "CI-LANE-2", "BUDGET-PAUSE-6", "BUDGET-USAGE-9", "BUDGET-USAGE-11", "CONTRACT-TIER-8"]
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/budget-and-usage.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/command-line.md"]
---

# Delivery records

The lifecycle keeps no state of its own. Every transition and fact a later command relies on is a delivery record:
an issue comment written through the human's `gh`. Together with the issue's Project lane, its PR, the commit
statuses below and the PR's CI runs, the records are everything `status` and the commands read.

## Record format
Status: approved

A record comment is exactly:

````text
<!-- splice-delivery:v1 -->
```json
{"actor":"lead","contract":"sha256:<64 hex>","evidence":["<url>"],"from":"Running","issue":41,"kind":"proof",...}
```
````

Its JSON object is compact with sorted keys. Every record carries exactly these common fields:

| Field | Value |
|---|---|
| `schema` | `1` |
| `operation` | A UUID shared by every record and write of one command run |
| `kind` | One of the kinds below |
| `issue` | The issue number the comment is on |
| `actor` | `lead`, `assistant` or `workflow` (the queue step) |
| `owner` | The started Lead's identity `<worktree path>#<branch>`, or null |
| `contract` | The contract revision `sha256:<64 lowercase hex>` the record was written under |
| `from`, `to` | Lanes: the transition, or the same lane twice |
| `subject` | Null, or `{"head": <40-hex or null>, "diff": <sha256 revision or null>, "proof": <proof record URL or null>}` |
| `evidence` | A list of nonempty strings, usually URLs |
| `reason` | Text or null |

| Kind | Extension fields |
|---|---|
| `approval` | `approval: {revision, decision: "approved", authority: human \| delegated-assistant \| assistant \| full-failure-reporter, source, delegation (required for delegated-assistant), budget_reason?}`; `classification` |
| `dispatch` | `dispatch: {phase: reservation \| lead, revision, assistant: <chat link>}`; a reservation adds `token` (the digest) and `supersedes`; a Lead chat record adds `lead: <chat link>` |
| `acknowledgement` | `acknowledgement: {revision, assignment: <reservation URL>, binding: {branch, worktree}}` |
| `amendment` | `previous_contract`, `approval: {new, previous, budget_reason?}`, `affected` (criterion ids) |
| `proof` | `criteria`, `commands`, `proof: {base, tip, diff}`, `requirements?` |
| `pause` | `reason`, `next_actor`, `review?: {criterion, login}`, `budget?: {spent, session_spent, budget, completion_pct, remaining_credits}`, `pending?` |
| `answer` | `answer: {revision, source, quote, budget?: {limit, authority, delegation}}`, `affected` |
| `shelve` | `shelve: {source, ...}` |
| `queue` | `pr`, `queued_at`, `proof` |
| `release` | `pr`, `refusal: {code, reason}` |
| `acceptance` | `criteria`, `pr?`, `ci?`, `premerge?`, `integration?`, `decision_record?: {url, text}` |
| `report` | `report: {event, flag, assistant, content}`, `usage_recorded?` |
| `ack` | `ack: {event, source}` |
| `learnings` | `learnings: {event, entries}` |
| `usage` | `usage: {event, schema, issue, contract, tier, budget_credits, model, models_used, credits_used, model_calls, tokens, active_min, elapsed_min, rework_cycles, budget_pauses, coverage}` |

### REC-FORMAT-1: Exact record comment

WHEN the system reads an issue comment from a trusted author starting with `<!-- splice-delivery:v1 -->`, it SHALL
accept it as a record only when the rest is one fenced `json` block holding one JSON object.

#### Scenario: two JSON blocks

Given a comment by a trusted author starting with the record marker and holding two fenced `json` blocks,
When `status` reads the issue,
Then the comment is not a record and is listed as malformed.

### REC-FORMAT-2: Common fields

IF a record's object lacks a common field, has one of the wrong form, or names another issue, THEN the system SHALL
treat the comment as malformed rather than as a record.

#### Scenario: wrong issue number

Given a trusted record comment on issue 41 whose `issue` is 42,
When `status --issue 41` runs,
Then that comment is reported malformed and not read as a record.

### REC-FORMAT-3: Kind extensions

IF a record lacks its kind's extension fields or holds one of the wrong form, THEN the system SHALL treat the comment
as malformed.

#### Scenario: pause without next actor

Given a trusted `pause` record whose `next_actor` is empty,
When `status` reads the issue,
Then the record is malformed and the issue is reported inconsistent.

### REC-FORMAT-4: Token digest only

WHEN `dispatch --assistant` reserves an issue, the reservation record SHALL hold only the `sha256:` digest of the
single-use start token, which only the command's result prints.

#### Scenario: reservation readback

Given a dispatch that printed start token `T`,
When the reservation comment is read,
Then it holds `sha256:` of `T` and not `T`.

### REC-FORMAT-5: Pause extensions

WHEN a `pause` record is checked, the system SHALL require a nonempty `reason` and `next_actor`, a `review` of
exactly `{criterion, login}` when present, and a `budget` of exactly `spent`, `budget`, `completion_pct` (0 to 100),
`remaining_credits` and optionally `session_spent`, all non-negative numbers, when present.

#### Scenario: completion above 100

Given a trusted budget pause whose `completion_pct` is 120,
When the issue is read,
Then the record is malformed.

### REC-FORMAT-6: Answer extensions

WHEN an `answer` record is checked, the system SHALL require `source` and `quote` both set or both null (an
amendment alone), and a `budget` extension, when present, of exactly a positive whole `limit`, an `authority` of
`human` or `delegated-assistant`, and a `delegation` that is required for `delegated-assistant`.

#### Scenario: quote without source

Given a trusted `answer` record with a `quote` and a null `source`,
When the issue is read,
Then the record is malformed.

### REC-FORMAT-7: Closure records

WHEN a `learnings`, `usage`, `report` or `ack` record is checked, the system SHALL require the Lead as actor of
`learnings`, `usage` and `report`, the Assistant as actor of `ack`, `Completed` as both lanes of `learnings` and
`usage`, `usage.coverage` of `complete` or `partial`, and `usage_recorded`, when present, to be `true`.

#### Scenario: usage written by the Assistant

Given a trusted `usage` record whose `actor` is `assistant`,
When the issue is read,
Then the record is malformed.

## Tier compatibility
Status: approved

### REC-TIER-1: Legacy record tier aliases

WHEN reading an existing delivery record with a tier, the system SHALL resolve low, medium and high to routine, standard and critical respectively without rewriting the stored comment.

#### Scenario: historical usage

Given trusted usage records whose tiers are low, medium and high,
When status or usage export reads those records,
Then it interprets them as routine, standard and critical respectively while leaving the source comments unchanged.

### REC-TIER-2: Stored effort ignored

WHEN reading an existing delivery record containing effort, the system SHALL ignore that stored effort without rejecting the record or using the value in lifecycle decisions or usage output.

#### Scenario: historical effort does not invalidate usage

Given a trusted usage record with a stored effort field,
When the system reads the record,
Then it accepts the otherwise valid record and its other usage values without exposing or checking effort.

### REC-TIER-3: New records use canonical tiers

WHEN writing a delivery record with a tier, the system SHALL write its canonical name rather than a legacy alias.

#### Scenario: closing a legacy contract

Given an accepted delivery whose unchanged issue body declares `medium, 600`,
When its Lead closes,
Then the new usage record names tier standard without effort, preserving the acknowledged contract revision and effective Budget.

## Trusted authors
Status: implemented

Only accounts listed in `delivery.trustedAuthors` (the repository owner when empty) write delivery records. Anyone
may comment on an issue, so a marked comment from anyone else is noise, never state and never an error.

### REC-TRUST-1: Untrusted marked comments are ignored

IF a comment starting with the record marker was written by a login outside the trusted authors, THEN the system SHALL ignore it, neither reading it as a record nor listing it as malformed.

#### Scenario: marker in an outside comment

Given a comment starting with the record marker written by a login outside `delivery.trustedAuthors`,
When `status` reads the issue,
Then the issue's state and malformed list are what they would be without that comment.

### REC-TRUST-2: Untrusted accounts write nothing

IF `gh` is authenticated as a login outside the trusted authors, THEN every lifecycle command that writes delivery records SHALL refuse with `untrusted-author` before writing anything.

#### Scenario: teammate not yet trusted

Given `gh` authenticated as `carol` and `delivery.trustedAuthors` `["alice"]`,
When `carol`'s Assistant runs `splice.py assistant --issue 5 approve`,
Then the command refuses with `untrusted-author`, naming the trusted authors, and no comment is written.

## Revisions and proof identity
Status: implemented

### REC-REV-1: Contract revision

The system SHALL identify a contract revision as `sha256:` followed by the lowercase hex SHA-256 of the issue body's
exact UTF-8 bytes, without normalization or an added newline.

#### Scenario: trailing newline changes the revision

Given two issue bodies identical except for a trailing newline,
When their revisions are computed,
Then the revisions differ.

### REC-PROOF-1: Own-diff digest

WHEN `proof` records a Lead's work, it SHALL take as proof base the merge base of the default branch head and the
worktree's `HEAD`, and as diff digest `sha256:` of `raw\0`, the sorted raw diff entries joined by NUL, `\0patch\0`
and the full binary patch, both computed from base to tip without rename detection, external diff drivers or text
conversion.

#### Scenario: digest recomputed

Given a proof recorded for tip `A` on base `B`,
When the digest of `B` to `A` is computed again,
Then it equals the recorded `subject.diff`.

### REC-PROOF-2: Proof subject

WHEN `proof` writes its record, the record SHALL carry `subject: {"head": <tip>, "diff": <digest>, "proof": null}`
and `proof: {"base", "tip", "diff"}` for exactly the worktree's committed `HEAD`.

#### Scenario: proof of a committed head

Given a Lead whose worktree `HEAD` is `c1`,
When the Lead runs `proof --results FILE`,
Then the proof record's `subject.head` and `proof.tip` are `c1`.

### REC-PROOF-3: Transported proof

WHEN the system checks whether a head still carries a proof, it SHALL accept the proven tip itself, or a head reached
from it only by merge commits whose second parent is on the default branch and whose tree equals the conflict-free
merge tree of their first and second parents, and nothing else.

#### Scenario: Lead edit after proof

Given a proof for tip `A` and a later commit on top of `A` editing a file,
When the Lead runs `queue`,
Then it refuses `proof-stale`.

#### Scenario: default branch merged in

Given a proof for tip `A` and a clean merge of the default branch into `A`,
When the queue step settles the PR,
Then the proof still counts for the merged head.

## Commit statuses
Status: implemented

The engine writes three commit status contexts under `delivery.statusPrefix`, each with a compact JSON description:
`<prefix>/queue` (`success` `{"v":1,"issue","record"}` authorizes a queued head, `failure` revokes it),
`<prefix>/slot` (`pending` `{"v":1,"pr","record"}` reserves the CI slot, `success` frees it) and
`<prefix>/premerge` (`success` with the run as target accepts the exact head, `failure` refuses it).

### REC-STAMP-1: Authentic queue stamp

The system SHALL count a head as authorized only when its `<prefix>/queue` status is `success`, created by a trusted
author, with a description `{"v":1,"issue":N,"record":R}` where `R` is the id of the issue's active queue record for
this PR and the status's target URL is that record's URL.

#### Scenario: hand-written stamp

Given a PR head carrying a `success` queue status whose description names no queue record of the issue,
When the queue step reads it,
Then the PR is not authorized and its queue artifacts are revoked.

### REC-OPERATION-1: Deterministic workflow operations

WHEN the queue step writes a `release` or `acceptance` record, it SHALL use an operation id derived from the issue,
the queue record and (for a release) the head, so that a repeated step finds the record already written.

#### Scenario: release interrupted

Given a queue step that wrote a release record and then failed,
When the next queue step releases the same PR at the same head,
Then no second release record is written.

## State derivation
Status: implemented

`status` joins the issue's lane, open or closed state, records, the associated open default-branch PR (one closing
the issue), its draft bit and queue label, the commit statuses of its head and its CI runs. The lane is the declared
state; records and observed effects decide consistency, never a guessed replacement lane.

### REC-STATE-1: Records in order

WHEN the system reads an issue, it SHALL read its trusted records ordered by comment id and list every malformed
marked comment as a discrepancy, which makes the state inconsistent.

#### Scenario: one malformed comment

Given an issue in Running with one malformed record comment,
When `status` runs,
Then `consistent` is false and `discrepancies` names the comment.

### REC-STATE-2: Owner from the current reservation

The system SHALL take as the issue's owner the first start checkpoint since the latest shelving whose assignment is
the reservation current when it was written, treating any other start as inert.

#### Scenario: token voided by a new dispatch

Given a reservation, a re-dispatch with a new reservation, and then a start citing the first reservation,
When `status` reads the issue,
Then the issue has no owner.

### REC-STATE-3: Approval since shelving

The system SHALL count a contract digest as approved only by an `approval` of that revision or an `amendment` to it
recorded after the latest shelving.

#### Scenario: approval before shelving

Given an issue approved at revision `R`, then shelved, whose card is moved back to Ready by hand,
When `status` runs,
Then `discrepancies` include `approval-missing`.

### REC-STATE-4: Pause, queue entry and proof

The system SHALL take as unresolved pause the latest `pause`, `answer` or `shelve` record when it is a `pause`, as
active queue entry the latest `queue`, `release`, `answer`, `acknowledgement` or `acceptance` record when it is a
`queue`, and as current proof the latest `proof` record since the owner's start.

#### Scenario: answered pause

Given a pause followed by an answer,
When `status` runs,
Then the issue has no unresolved pause.

### REC-STATE-5: Lane consistency

WHEN `status` derives state, it SHALL report the issue inconsistent with a named discrepancy whenever its
observations contradict its lane: queue label, queue authorization, slot reservation, active run or non-draft PR
outside Merging; no owner in Running, Needs input or Merging; an owner in Not ready; no approval of the current
revision in Ready; no unresolved pause in Needs input; no acceptance in Completed; or a closed issue outside
Completed.

#### Scenario: run outside Merging

Given an issue in Running whose PR has an unfinished CI run,
When `status` runs,
Then `discrepancies` includes `unauthorized-run` and `allowed_commands` holds only `status`.

### REC-STATE-6: Merging phase

WHILE an issue is in Merging, `status` SHALL report phase `finalizing` for a merged PR or an accepted premerge,
`premerge` for a pending premerge, `queued` for a stamped draft, `ci` for a stamped
non-draft PR holding the slot, and `none` with a discrepancy otherwise.

#### Scenario: waiting draft

Given a Merging issue whose stamped draft PR carries the queue label and no slot,
When `status` runs,
Then `phase` is `queued`.

### REC-STATE-7: Closed, not delivered

WHEN an issue closed as duplicate or not planned has no item in the configured Project, `status` SHALL report state
`Closed, not delivered`, phase `none`, consistent, with only `status` allowed, and never as completion.

#### Scenario: duplicate removed from the board

Given an issue closed as duplicate and not on the Project,
When `status` runs,
Then `state` is `Closed, not delivered` and `allowed_commands` is `["status"]`.

### REC-STATE-8: Undelivered card

IF an issue closed as duplicate or not planned still has a card in the configured Project outside Completed, THEN
`status` SHALL report it inconsistent with the discrepancy `undelivered-card`, whose repair is removing the card.

#### Scenario: duplicate still on the board

Given an issue closed as not planned whose card is in Ready,
When `status` runs,
Then `discrepancies` includes `undelivered-card`.

### REC-FLAG-1: Reporting obligations

The system SHALL raise `pause-unreported` for each pause naming the dispatch-recorded Assistant chat as next actor
until the same owner's `report` of it or an `answer` whose source is that chat, and `completion-unreported` for each
acceptance until a completion `report` or an `ack` of it.

#### Scenario: pause reported

Given a pause toward the Assistant chat recorded at dispatch,
When the Lead runs `report --body FILE`,
Then `flags` no longer lists `pause-unreported` for that pause.

### REC-CLOSE-1: Closure complete

The system SHALL count an acceptance as closed only once its `learnings` and completion `report` records exist and
either its `usage` record exists or the report carries no `usage_recorded` marker.

#### Scenario: usage record missing

Given an acceptance with learnings and a completion report marked `usage_recorded` but no usage record,
When the Lead runs `status`,
Then the result still offers `close`.

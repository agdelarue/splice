---
type: technical-spec
domain: factory
summary: "The delivery records SPLICE writes as issue comments, the commit statuses it sets, and how state derives from them."
implements: ["LIFE-LANE-1", "LIFE-LANE-3", "LIFE-LANE-4", "LIFE-DISPATCH-1", "LIFE-PROOF-1", "LIFE-PROOF-2", "LIFE-PAUSE-1", "LIFE-PAUSE-3", "LIFE-PAUSE-4", "LIFE-PAUSE-5", "LIFE-PAUSE-7", "LIFE-PAUSE-8", "LIFE-CLOSE-2", "LIFE-STATUS-2", "LEAD-EDGE-8", "ASSIST-SUPERVISE-6", "CI-LANE-2", "BUDGET-PAUSE-6", "BUDGET-PAUSE-7", "BUDGET-USAGE-9", "BUDGET-USAGE-11", "CONTRACT-TIER-8", "INSTALL-LANES-4", "INSTALL-LANES-5", "INSTALL-LANES-6", "LIFE-CARD-3", "ASSIST-UPGRADE-7"]
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/budget-and-usage.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/command-line.md"]
---

# Delivery records

The lifecycle keeps no state of its own. Every transition and fact a later command relies on is a delivery record:
an issue comment written through the human's `gh`. Together with the issue's Project lane, its PR, the commit
statuses below and the PR's CI runs, the records are everything `status` and the commands read.

GitHub is the system of record: SPLICE keeps no shadow ledger, no local task database and no epic or story files.
Labels and Project fields only reflect the recorded state; they are never authority of their own.

## Record format
Status: implemented

A record comment is exactly:

````text
<!-- splice-delivery:v1 -->
```json
{"actor":"lead","contract":"sha256:<64 hex>","evidence":["<url>"],"from":"Working","issue":41,"kind":"proof",...}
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
| `from`, `to` | Exactly `Draft`, `Approved`, `Working`, `Input needed`, `Merging` or `Done`: the transition, or the same lane twice |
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
| `pause` | `reason`, `next_actor`, `intervention: {case, lead_chat, question, notification_required: true}`, `review?: {criterion, login}`, `budget?: {spent, session_spent, budget, completion_pct, remaining_credits}`, `pending?` |
| `answer` | `answer: {revision, source, quote, event, response?, amendment?, budget?: {limit, authority, delegation}}`, `affected`; `response` links the earlier human answer on resume; an intervention answer records the human response without resuming, stating `amendment: required` or `none`, or resolves an already-recorded response on resume; a delegated extension preserves Working |
| `shelve` | `shelve: {source, ...}` |
| `queue` | `pr`, `queued_at`, `proof` |
| `release` | `pr`, `refusal: {code, reason}` |
| `acceptance` | `criteria`, `pr?`, `ci?`, `premerge?`, `integration?`, `decision_record?: {url, text}` |
| `report` | `report: {event, flag, assistant, content, notification?: {source, lead_chat, question}}`, `usage_recorded?`; `notification` is required for a pause report and attests a sent message, not a future form |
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

WHEN a `pause` record is checked, the system SHALL require a nonempty `reason` and `next_actor`, an `intervention` of
exactly `case`, `lead_chat`, `question` and `notification_required: true` unless it is a legacy pause, a `review` of
exactly `{criterion, login}` when present, and a `budget` of exactly `spent`, `budget`, `completion_pct` (0 to 100),
`remaining_credits` and optionally `session_spent`, all non-negative numbers, when present.

#### Scenario: completion above 100

Given a trusted budget pause whose `completion_pct` is 120,
When the issue is read,
Then the record is malformed.

The intervention `case` is exactly one of `intent-change`, `boundary-expansion`, `cannot-converge`,
`budget-beyond-delegation` and `human-signoff`, corresponding to the five cases in
[Delivery Lead](../../product-specs/factory/delivery-lead.md#at-the-contracts-edge). `lead_chat` is the recorded Lead
chat, `question` is a nonempty summary, and `next_actor` is the originating Assistant to notify, not authority to
answer for the human. Review and budget extensions are required exactly for `human-signoff` and
`budget-beyond-delegation` respectively. The pause requires notification but never attests it has happened.

#### Scenario: ordinary clarification labeled as intervention

Given a pause with `case: clarification` or a missing `notification_required`,
When its record is checked,
Then it is malformed rather than a valid direct-human wait.

Pause, answer and report records written before direct-human intervention records existed stay well-formed as
legacy records: a pause without `intervention`, an answer without `event` and a pause report without `notification`.
They are settled by the earlier rules: a legacy pause is resolved by any later answer or shelving, and its
`pause-unreported` obligation, raised only when its `next_actor` is the dispatch-recorded Assistant chat, clears with
its owner's report or an answer whose source is that chat; a legacy answer may hold null `source` and `quote`
together and a `budget` extension of `human` or `delegated-assistant` authority. Every new write uses and requires
the new shapes.

#### Scenario: pause written by an earlier release

Given a trusted pause without `intervention` followed by an answer without `event`, both written before the upgrade,
When `status` reads the issue,
Then both are well-formed legacy records, the pause is resolved by that answer and the issue stays consistent.

#### Scenario: new pause in the old shape

Given a Working Lead on the current release,
When it pauses,
Then the written record carries an `intervention`, and a pause without one is never written.

### REC-FORMAT-6: Answer extensions

WHEN an `answer` record other than a legacy answer is checked, the system SHALL require nonempty `source` and `quote`, `revision`, an `event`
link to the answered pause or delegated Budget request, a `response` link to the earlier human answer on resume, an
`amendment` of exactly `required` or `none` on a human response, and a `budget` extension, when present, of exactly a
positive whole `limit`, `authority: delegated-assistant` and the existing scoped human `delegation` link.

#### Scenario: quote without source

Given a trusted `answer` record with a `quote` and a null `source`,
When the issue is read,
Then the record is malformed.

For a human intervention, `source` is the waiting Lead chat containing the quoted human response. A named-human
sign-off additionally cites the named account's own issue comment in `evidence`; the chat source does not replace
that comment. Human Budget changes use the recorded answer and an approved amendment, not a delegated extension.

#### Scenario: amendment-only answer

Given an answer with null `source` and `quote`,
When its record is checked,
Then it is malformed even if an approved amendment exists.

A human response's `amendment` records whether the human's answer changes the contract: `required` means resume
waits for an approved amendment whose source cites that response; `none` means the answer is a clarification or a
workaround inside the contract, and resume continues on the unchanged revision.

#### Scenario: human response without its amendment need

Given a human response recorded Input needed to Input needed without `amendment`,
When its record is checked,
Then it is malformed.

#### Scenario: clarifying answer

Given a human response stating `amendment: none`,
When the same Lead resumes on the unchanged revision,
Then resume succeeds without an amendment.

### REC-FORMAT-7: Closure records

WHEN a `learnings`, `usage`, `report` or `ack` record is checked, the system SHALL require the Lead as actor of
`learnings`, `usage` and `report`, the Assistant as actor of `ack`, `Done` as both lanes of `learnings` and
`usage`, `usage.coverage` of `complete` or `partial`, and `usage_recorded`, when present, to be `true`.

#### Scenario: usage written by the Assistant

Given a trusted `usage` record whose `actor` is `assistant`,
When the issue is read,
Then the record is malformed.

### REC-FORMAT-8: Only current lane names

IF any lane-valued field of a delivery record uses a name outside the six current lane names, THEN every record reader SHALL reject it as malformed rather than translate it, except during the explicit migration below.

#### Scenario: old from or to

Given a trusted delivery record whose `from` or `to` still holds an earlier lane name after migration,
When `status`, the queue step, the sweep, usage reporting or any other record reader reads it,
Then the record is malformed through that reader's existing error path and is not accepted under an alias.

## Upgrade approval and deferred go
Status: approved

The sourced human decisions in [Factory Assistant](../../product-specs/factory/factory-assistant.md#informed-upgrade-review)
remain distinct even when one reply supplies both. This feature defines their binding, not a new record schema.

### REC-UPGRADE-1: Record both decisions

WHEN one informed reply approves and authorizes starting an upgrade when idle, the issue's records SHALL preserve approval and dispatch authorization as distinct decisions with that reply as their source.

#### Scenario: one reply, two decisions

Given the validated upgrade card explicitly asks to approve and start when idle,
When the human gives one affirmative reply,
Then the issue records both decisions and the same readable human reply source rather than inferring go from an approval record.

### REC-UPGRADE-2: Bind authorization to the reviewed proposal

The recorded deferred upgrade authorization SHALL bind to the issue, exact contract revision and target release the human reviewed.

#### Scenario: proposal changes before dispatch

Given sourced authorization for one issue, revision and target,
When the revision or target changes before dispatch,
Then those records cannot authorize the changed proposal.

#### Scenario: approval alone

Given only a sourced approval decision,
When dispatch eligibility is evaluated,
Then no deferred go exists.

### REC-UPGRADE-3: Preserve go across eligibility checks

WHILE the unchanged upgrade awaits idle in the same Assistant conversation, its sourced dispatch authorization SHALL survive normal turns and completion messages without becoming a dispatch reservation.

#### Scenario: blocked without reservation

Given an authorized upgrade blocked by another reserved issue,
When the Assistant reports the blocker and later checks eligibility again,
Then the original sourced go remains available without reserving the upgrade or bypassing the blocking issue.

#### Scenario: held ordinary work in a successor

Given the successor reads records and predecessor context naming held ordinary work,
When it considers dispatching that work,
Then those records supply context but not the fresh go required in the successor's conversation.

## Review-card projection
Status: implemented

The review card in [Command line](command-line.md#review-card-output) is a read-only projection of the current
filed contract and these existing records, not another record kind or a second lifecycle store.

### REC-CARD-1: One sourced row per recorded delivery fact

The card SHALL append one row per trusted, well-formed delivery checkpoint in comment-id order after the unchanged contract-row layout, identifying its kind, source comment, contract revision and recorded content using the projection below.

Each checkpoint is one delivery fact; repeated kinds have separate rows rather than overwriting earlier events.
Common recorded context (actor, owner, transition, subject, evidence and reason) accompanies the kind-specific
content when present. Optional fields absent from a checkpoint add no invented value. Dispatch token digests
are not card content.

| Record kind | Delivery row content, only when recorded |
|---|---|
| `approval` | Approved revision, authority, source, classification, delegation and Budget reason if present |
| `dispatch` | Reservation or Lead-chat phase, revision, originating Assistant, Lead chat and superseded reservation if present |
| `acknowledgement` | Acknowledged revision, assignment and branch/worktree binding |
| `amendment` | Previous and new contract approval and affected criteria |
| `proof` | Criterion verdicts and evidence, command results, base/tip/diff and requirement or spec-review evidence if present |
| `pause` | Reason, next actor, question and intervention case, human review or Budget details, and pending request if present |
| `answer` | Answered event, quote and source, revision, affected criteria, amendment need, prior response or delegated Budget extension if present |
| `shelve` | Shelving source and recorded shelving details |
| `queue` | PR, queue time and proof |
| `release` | PR and refusal code and reason |
| `acceptance` | Accepted criteria and recorded PR, CI, premerge, integration or decision record |
| `report` | Event, reporting obligation, Assistant destination and report content, including a completion summary for closure or notification evidence for a pause |
| `ack` | Acknowledged completion event and source explaining why the Lead could not close |
| `learnings` | Acceptance event and each entry's category, what, evidence, cost, fix and fix owner; an empty entries list explicitly means no learnings |
| `learning-outcome` | Referenced learnings checkpoint, entry number, reported or rejected result and recorded source (reported issue link or rejection reason) |
| `usage` | Acceptance event, tier, Budget, model and models used, recorded credits, calls, tokens, active and elapsed minutes, rework cycles, Budget pauses and coverage |

#### Scenario: delivery history survives amendment and shelving

Given trusted approval, dispatch, shelving, amendment and new approval checkpoints,
When the card is generated,
Then each checkpoint has its own sourced row in recorded order and revision context, without presenting the old approval or reservation as current authority.

#### Scenario: duplicate rendering of the same checkpoint

Given a delivery checkpoint is already returned as part of the issue's record history,
When the card is generated,
Then that source checkpoint appears exactly once, while distinct checkpoints of the same kind each appear.

#### Scenario: outsider comment is not a delivery fact

Given an untrusted comment imitates a learnings record,
When the card is generated,
Then it adds no row from that comment.

#### Scenario: learning triage after closure

Given a closed delivery has recorded learnings but no outcomes for those entries,
When a reported or rejected learning outcome is recorded and the card is read again,
Then a new outcome row identifies its learnings checkpoint and entry, result and recorded issue link or rejection reason, without inventing outcomes for other entries.

### REC-CARD-2: Absent facts stay absent

The card SHALL include delivery rows only from recorded checkpoints, without inferring proof, acceptance, closure, usage or learnings from the lane, issue closure, PR state, chat transcript or configured defaults.

#### Scenario: new Draft contract

Given a newly filed contract with no delivery checkpoints,
When its card is generated,
Then it contains only the existing contract rows.

#### Scenario: close partially recorded

Given acceptance and learnings are recorded but close stopped before writing usage and its completion report,
When the card is generated,
Then acceptance and learnings appear but usage and closure report rows do not.

#### Scenario: closure acknowledgement is not captured learnings

Given the Assistant recorded ack because the Lead could not close and no learnings or usage checkpoint exists,
When the card is generated,
Then it shows the acknowledgement and its reason without inventing learnings, usage or a Lead completion report.

## Lane field migration
Status: implemented

The explicit lane naming migration in [Installation and doctor](../../product-specs/factory/installation.md#lane-naming-upgrades)
is the sole exception to delivery records never being edited. The upgrade previews the deferred migration; after
merge its new-release `close` previews and applies every record edit on the human's go, including its own issue's
remaining records before normal record validation. Until merge, all records stay readable by the old default-branch
engine. It is a write migration, never a fallback in a reader, and `close` makes no file change.

### REC-MIGRATE-1: Replace lane values only

WHEN the lane naming migration edits a delivery-record comment, it SHALL replace the old-name values in `from`, `to` and every other field defined as lane-valued by the record schema, including nested lane-valued fields, without changing any bytes outside those value spans.

#### Scenario: several lane fields in one record

Given a delivery-record comment with old names in `from`, `to` and another schema-defined lane-valued field,
When the migration edits it,
Then all those values use the conversion table's new names and every other byte of the comment is unchanged.

#### Scenario: lane words in unrelated fields

Given a delivery-record comment whose reason, evidence, title, source or quoted report contains old lane words,
When its lane fields are migrated,
Then those non-lane fields, contract and proof digests, operation, owner, timestamps, marker, fencing and JSON formatting are unchanged byte for byte.

### REC-MIGRATE-2: Preserve comment identity

WHEN the migration writes a changed delivery record, it SHALL edit the existing comment id without deleting, re-creating or reordering any comment.

#### Scenario: record references remain valid

Given a proof record references another delivery record's comment URL,
When that referenced record's lane fields are migrated,
Then its comment id, URL and position remain the same and the reference still resolves to that same comment.

### REC-MIGRATE-3: Migration scope

WHEN the upgrade's new-release `close` applies the approved record migration, it SHALL cover delivery records on open and closed issues, including its own issue's remaining old-name records.

#### Scenario: earlier closed deliveries

Given earlier open and closed deliveries with old-name records and an upgrade issue still writing under the old release,
When the merged upgrade's new-release `close` applies the approved migration,
Then all those delivery records, including the upgrade's own, are migrated in place without rewriting ordinary discussion comments or decision-record text.

### REC-MIGRATE-4: No-op on current values

WHEN a migration reads a delivery record whose lane-valued fields already use current names, it SHALL leave that comment's bytes and identity unchanged.

#### Scenario: mixed already-migrated records

Given some records already use current names and others still use earlier lane names,
When the migration is applied or retried,
Then only the old-name lane value spans change and already-migrated comments receive no further edit.

## Tier compatibility
Status: implemented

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

## Human intervention ordering
Status: implemented

### REC-INPUT-1: Notification evidence precedes the form

WHEN a pause report is recorded, the system SHALL require its `report.notification` to contain a nonempty sent-message `source`, the recorded `lead_chat` and question summary matching the pause as internal correlation metadata, with the offered Assistant notification limited to the issue and Lead chat link rather than the question content.

#### Scenario: ordered pause and notification

Given a pause requiring Assistant notification,
When the Lead sends that Assistant only the issue and chat link and records the sent message reference,
Then the report attests only that completed notification and the native form remains the next host action.

#### Scenario: report claims a future send

Given a report containing only a promise to notify or a form-open claim without a sent-message source,
When it is submitted,
Then it is refused with `invalid-report` and the reporting obligation remains outstanding.

### REC-INPUT-2: Human answers can precede amendments without resolving the pause

WHEN a human response is first recorded with both lanes Input needed after the verified notification report for that pause, the system SHALL retain the unresolved pause until an explicit resume answer references that pause and the recorded response.

#### Scenario: answer recorded before boundary amendment

Given a quoted human answer recorded Input needed to Input needed,
When the Assistant reads the issue,
Then it can cite that answer for amendment while the pause remains unresolved and only the same Lead can resume.

### REC-INPUT-3: Resume resolves the answered pause

WHEN resume records an answer from Input needed to Working, the system SHALL require the prior verified notification report, the already-recorded human response to that pause and, when that response states `amendment: required`, an approved amendment whose source cites that response.

#### Scenario: human authorizes Budget increase

Given the human's recorded answer and an approved Budget amendment from that answer,
When the same Lead resumes on the amended revision,
Then the resolving answer cites the pause and response, preserves the human quote and Lead chat source and resolves only that pause.

### REC-INPUT-4: Delegated Budget extensions do not invent human waits

WHEN an existing scoped budget delegation authorizes an extension while the Lead is Working, the system SHALL record an `answer` from Working to Working with the request as `event`, the quoted authorization and its source, and the valid delegated `budget` extension.

#### Scenario: covered extension recorded

Given a Working Lead's Budget request and an existing delegation covering its limit,
When the extension answer is recorded,
Then the contract revision and Working lane are preserved, no pause is resolved or created and the effective Budget uses the recorded limit.

### REC-INPUT-5: Missing notification cannot be bypassed

IF a human-response or resume answer has no earlier verified notification report for its pause, THEN the system SHALL refuse the write with `invalid-report` or report an already-written record as inconsistent, without treating it as a valid answer.

#### Scenario: answer submitted before notification report

Given a direct-human pause with no verified Assistant notification report,
When its Lead submits a human answer or resolving resume answer,
Then the write refuses with `invalid-report`, leaving the pause unresolved and `pause-unreported` raised.

#### Scenario: out-of-order answer already present

Given trusted comments holding a human answer before its pause's verified notification report,
When status reads those records,
Then it reports the out-of-order answer as a discrepancy rather than silently accepting the answer or clearing the pause.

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

Given an issue in Working with one malformed record comment,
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

Given an issue approved at revision `R`, then shelved, whose card is moved back to Approved by hand,
When `status` runs,
Then `discrepancies` include `approval-missing`.

### REC-STATE-4: Pause, queue entry and proof

The system SHALL take as unresolved pause the latest pause not resolved by a resume answer for that event or shelving, as
active queue entry the latest `queue`, `release`, `answer`, `acknowledgement` or `acceptance` record when it is a
`queue`, and as current proof the latest `proof` record since the owner's start.

#### Scenario: answered pause

Given a pause followed by an answer explicitly resolving it from Input needed to Working,
When `status` runs,
Then the issue has no unresolved pause.

#### Scenario: human response awaiting amendment

Given a pause followed by a human response recorded Input needed to Input needed,
When `status` runs,
Then that pause is still unresolved and its human response is available for amendment.

### REC-STATE-5: Lane consistency

WHEN `status` derives state, it SHALL report the issue inconsistent with a named discrepancy whenever its
observations contradict its lane: queue label, queue authorization, slot reservation, active run or non-draft PR
outside Merging; no owner in Working, Input needed or Merging; an owner in Draft; no approval of the current
revision in Approved; no unresolved pause in Input needed; no acceptance in Done; or a closed issue outside
Done.

#### Scenario: run outside Merging

Given an issue in Working whose PR has an unfinished CI run,
When the Lead runs `status`,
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
`Closed, not delivered`, phase `none`, consistent, with only `status` allowed for the Lead and `status` plus `card` for the Assistant, and never as completion.

#### Scenario: duplicate removed from the board

Given an issue closed as duplicate and not on the Project,
When the Assistant runs `status`,
Then `state` is `Closed, not delivered` and `allowed_commands` is `["status", "card"]`.

### REC-STATE-8: Undelivered card

IF an issue closed as duplicate or not planned still has a card in the configured Project outside Done, THEN
`status` SHALL report it inconsistent with the discrepancy `undelivered-card`, whose repair is removing the card.

#### Scenario: duplicate still on the board

Given an issue closed as not planned whose card is in Approved,
When `status` runs,
Then `discrepancies` includes `undelivered-card`.

### REC-FLAG-1: Reporting obligations

The system SHALL raise `pause-unreported` for each direct-human pause until the same owner's `report` verifies the completed notification to the dispatch-recorded Assistant, and `completion-unreported` for each
acceptance until a completion `report` or an `ack` of it.

#### Scenario: pause reported

Given a pause toward the Assistant chat recorded at dispatch,
When the Lead runs `report --body FILE`,
Then `flags` no longer lists `pause-unreported` for that pause.

#### Scenario: attempted answer is no notification

Given a pause but no verified Assistant notification report,
When a human answer is submitted,
Then the answer is refused and `pause-unreported` remains raised rather than treating the attempted answer as proof of the required earlier notification.

### REC-CLOSE-1: Closure complete

The system SHALL count an acceptance as closed only once its `learnings` and completion `report` records exist and
either its `usage` record exists or the report carries no `usage_recorded` marker.

#### Scenario: usage record missing

Given an acceptance with learnings and a completion report marked `usage_recorded` but no usage record,
When the Lead runs `status`,
Then the result still offers `close`.

---
type: technical-spec
domain: factory
summary: "The delivery records SPLICE writes as issue comments, the commit statuses it sets, and how state derives from them."
implements: ["LIFE-LANE-1", "LIFE-LANE-3", "LIFE-LANE-4", "LIFE-DISPATCH-1", "LIFE-PROOF-1", "LIFE-PROOF-2", "LIFE-PAUSE-1", "LIFE-PAUSE-3", "LIFE-PAUSE-4", "LIFE-PAUSE-5", "LIFE-PAUSE-7", "LIFE-PAUSE-8", "LIFE-CLOSE-2", "LIFE-STATUS-2", "LEAD-EDGE-8", "ASSIST-SUPERVISE-6", "CI-LANE-2", "BUDGET-PAUSE-6", "BUDGET-PAUSE-7", "BUDGET-USAGE-9", "BUDGET-USAGE-11", "CONTRACT-TIER-8", "INSTALL-LANES-4", "INSTALL-LANES-5", "INSTALL-LANES-6", "LIFE-CARD-3", "ASSIST-UPGRADE-7", "LEARN-SPLICE-4", "LEARN-SPLICE-6", "LEARN-SPLICE-7", "LEARN-SPLICE-8", "LEARN-DIGEST-1", "LEARN-DIGEST-4", "LEARN-DIGEST-5", "LEARN-DIGEST-6", "LEARN-DIGEST-7", "LEARN-DIGEST-8", "LEARN-DIGEST-9"]
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/budget-and-usage.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/command-line.md", "docs/product-specs/factory/learnings.md"]
---

# Delivery records

[Exploration interfaces](exploration.md) extends acceptance with reviewed publication or a clean
no-PR outcome instead of a new decision-record copy. For `hitl-explore` publication only,
EXI-OUT-7 replaces REC-PROOF-3's clean-merge allowance: proof and confirmation cover only
the exact reviewed head, retained work and exclusions. Ordinary proof transport is unchanged.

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
| `owner` | The started Lead's assignment ID, `legacy:<start checkpoint comment id>` for a Lead started under an earlier release ([Private state and publication checks](private-state.md#identifiers-and-private-references)), or null |
| `contract` | The contract revision `sha256:<64 lowercase hex>` the record was written under |
| `from`, `to` | Exactly `Draft`, `Approved`, `Working`, `Input needed`, `Merging` or `Done`: the transition, or the same lane twice |
| `subject` | Null, or `{"head": <40-hex or null>, "diff": <sha256 revision or null>, "proof": <proof record URL or null>}` |
| `evidence` | A list of nonempty strings, usually URLs |
| `reason` | Text or null |

| Kind | Extension fields |
|---|---|
| `approval` | `approval: {revision, decision: "approved", authority: human \| delegated-assistant \| assistant \| full-failure-reporter, source, summary?, delegation (required for delegated-assistant), budget_reason?}`; `classification`; `source` is a same-repository URL or `session` for a decision given in the recording role's own chat, `summary` is the decision summary, required with `session`, and `delegation` states the delegation's scope as a decision summary |
| `dispatch` | `dispatch: {phase: reservation \| lead \| authorization, revision, assistant: <private reference>}`; a reservation adds `token` (the digest) and `supersedes`; a Lead chat record adds `lead: <private reference>`; a SPLICE upgrade's authorization to start when idle adds `source` and `target` and reserves nothing |
| `acknowledgement` | `acknowledgement: {revision, assignment: <reservation URL>, binding: {branch, assignment: <assignment ID>}}` |
| `amendment` | `previous_contract`, `approval: {new, previous, budget_reason?}`, `affected` (criterion ids) |
| `proof` | `criteria`, `commands`, `proof: {base, tip, diff}`, `requirements?` |
| `pause` | `reason`, `next_actor`, `intervention: {case, notification_required: true}`, `review?: {criterion, login}`, `budget?: {spent, session_spent, budget, completion_pct, remaining_credits}`, `pending?` |
| `hold` | Nonempty `reason`, `resume_by` (nonempty distinct subset of `human`, `originating-assistant` including `human`), `pending` true only for a Merging request |
| `hold-release` | `event` (hold checkpoint URL), `authority` (one of its `resume_by`), `source` (authority evidence), `summary` (decision summary) |
| `answer` | `answer: {revision, source: "session", summary, event, response?, amendment?, budget?: {limit, authority, delegation}}`, `affected`; `summary` is the decision summary of the human's answer or the delegated authorization; `response` links the earlier human answer on resume; an intervention answer records the human response without resuming, stating `amendment: required` or `none`, or resolves an already-recorded response on resume; a delegated extension preserves Working and its `delegation` states the delegation's scope |
| `shelve` | `shelve: {source, ...}` |
| `queue` | `pr`, `queued_at`, `proof` |
| `release` | `pr`, `refusal: {code, reason}` |
| `acceptance` | `criteria`, `pr?`, `ci?`, `premerge?`, `integration?`, `decision_record?: {url, text}` |
| `report` | `report: {event, flag, assistant: <private reference>, content, notification?: {sent: true}}`, `usage_recorded?`; `notification` is required for a pause report and attests a message already sent to the Assistant route `assistant` names, not a future form; no copy of the message is kept |
| `ack` | `ack: {event, source}` |
| `learnings` | `learnings: {event, entries, reviewed: true}`; `reviewed` attests that the entries passed the publication check and the Lead's review, and a legacy record lacks it |
| `learnings-review` | `review: {learnings, entry, digest, verdict: publishable \| withheld, category?}` by the Assistant on the source checkpoint's issue, `from` and `to` the observed lane; `learnings` is the source checkpoint URL, `entry` its one-based entry index, `digest` the `sha256:` of the entry's canonical JSON when reviewed, and `category` required for `withheld`; a verdict applies only while the entry's current digest equals it |
| `usage` | `usage: {event, schema: 1, issue, contract, tier, budget_credits, model, models_used, credits_used, model_calls, tokens: {input, cached_input, output}, active_min, elapsed_min, rework_cycles, budget_pauses, coverage}`; `models_used` maps each model to its credits, and an unavailable measurement is null with `coverage: partial` |

Every new record passes the publication check of
[Private state and publication checks](private-state.md#publication-check) before it is written; the chat routes
its private references stand for stay in the writer's private local state, and no record or local file holds a human
question, option or reply ([Public records and private data](../../product-specs/factory/public-records.md)). The
usage record keeps the field set every earlier release reads. Records an earlier release wrote in its shapes (a
`<worktree path>#<branch>` owner, chat links, `lead_chat`, question summaries, quotes, private references to a
question, reply, message or delegation, a `binding.worktree`, and usage schema 2 publishing only Budget accounting)
stay well-formed legacy records; readers use them for state, ownership, Budget, usage measurements and closure,
report a schema 2 record's other measurements as missing, and never copy a path, chat link, question or quote into a
new record or output.

### REC-HOLD-1: Bound authorization

WHEN validating a `hold-release`, the lifecycle SHALL require the owning assignment, issue, current contract revision and outstanding applied hold to match fresh explicit authorization verified against its source, including the original dispatch binding and cited existing scope for Assistant authority.

#### Scenario: self-asserted authority

Given a release naming the originating Assistant but only a role string or an unrelated delegation as evidence,
When the lifecycle validates it,
Then it refuses resolution and preserves the hold, without publishing private routes or verbatim messages.

#### Scenario: independent hold resolution

Given valid authority for the current hold with a separate unanswered human pause,
When the Lead records the release,
Then the record links that hold from Input needed to Input needed with the decision summary, without an intervention answer or any change to the pending human decision.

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
exactly `case` and `notification_required: true` unless it is a legacy pause, a `review` of
exactly `{criterion, login}` when present, and a `budget` of exactly `spent`, `budget`, `completion_pct` (0 to 100),
`remaining_credits` and optionally `session_spent`, all non-negative numbers, when present.

#### Scenario: completion above 100

Given a trusted budget pause whose `completion_pct` is 120,
When the issue is read,
Then the record is malformed.

The intervention `case` is exactly one of `intent-change`, `boundary-expansion`, `cannot-converge`,
`budget-beyond-delegation` and `human-signoff`, corresponding to the five cases in
[Delivery Lead](../../product-specs/factory/delivery-lead.md#at-the-contracts-edge). The `reason` states the decision
needed; the question and its options stay in the Lead chat. `next_actor` names the originating Assistant role to
notify, not authority to answer for the human; a pause in an earlier shape with `lead_chat` and a question summary,
or with a `question` private reference, stays a well-formed legacy pause. Review and budget extensions are required exactly for `human-signoff` and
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

WHEN an `answer` record other than a legacy answer is checked, the system SHALL require `source: "session"`, a nonempty `summary`, `revision`, an `event`
link to the answered pause or delegated Budget request, a `response` link to the earlier human answer on resume, an
`amendment` of exactly `required` or `none` on a human response, and a `budget` extension, when present, of exactly a
positive whole `limit`, `authority: delegated-assistant` and a nonempty `delegation` scope.

#### Scenario: answer without summary

Given a trusted new-shape `answer` record with an empty `summary`,
When the issue is read,
Then the record is malformed.

For a human intervention, `summary` states what the human decided and its effect on the contract, never their words;
an answer in an earlier shape with `quote` and a chat `source`, or with a private reference `source`, stays a
well-formed legacy answer. A named-human sign-off additionally cites the named account's own issue comment in
`evidence`; the summary does not replace that comment. Human Budget changes use the recorded answer and an approved amendment, not a delegated extension.

#### Scenario: amendment-only answer

Given a new-shape answer with no `summary`,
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
`usage`, `usage.coverage` of `complete` or `partial`, `usage.schema` of 1 or, for a legacy record, 2, and
`usage_recorded`, when present, to be `true`.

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

## Learning outcome records
Status: approved

These records realize [Learnings](../../product-specs/factory/learnings.md#splice-owned-learnings).
They extend the common record format without changing a delivery's acceptance.

### REC-LEARN-1: Stable source identity

The system SHALL identify each learning outcome by `outcome: {learnings, entry, result, source}`, where `learnings` is the trusted source checkpoint URL, `entry` is its absolute one-based entry index, `result` is `reported`, `delivered` or `rejected`, and `source` is the matching SPLICE issue URL or the human's rejection reason.

The digest's displayed SPLICE-entry ordinal resolves to this identity before writing; grouping and pagination
never renumber the original entries. The actor is `assistant`; `from` and `to` retain the observed lane.
The common `evidence` list cites the source checkpoint, the human authorization and the matching evidence.

#### Scenario: a mixed source record

Given a checkpoint with one project entry followed by two SPLICE entries,
When the Assistant records the displayed SPLICE entry 2,
Then the outcome references that checkpoint and absolute entry index 3 even if the digest moved it to another page.

### REC-LEARN-2: Verified matching and delivery evidence

The system SHALL validate new reported and delivered outcomes against readable evidence identifying the specific finding and matching SPLICE issue, additionally requiring accepted delivery and its relevant merged default-branch change for `delivered`.

The issue URL belongs to SPLICE's repository named by the running release. A valid URL, similar title, closed
state, open report, approved spec, unmerged PR or changed installed pin alone is not delivery evidence.
Delivery evidence identifies the acceptance, merged change and how it addresses the source finding; a release
or installed-pin claim requires separate evidence that the identified change is included there.

#### Scenario: matching a closed duplicate

Given a candidate issue closed as duplicate pointing to the actual fixing issue,
When triage requests a delivered outcome,
Then the record cites the verified fixing issue and its acceptance and merged change, not the duplicate's closure as proof.

#### Scenario: change is on the default branch but not installed

Given a verified fix on SPLICE's default branch absent from an adopter's pin,
When a delivered outcome is recorded,
Then it identifies delivery in SPLICE without asserting availability in that adopter.

### REC-LEARN-3: Append-only outcome progression

The system SHALL append at most one record for each identical entry, result, source and evidence request, permitting only the verified `reported` to `delivered` progression for the same matched issue and refusing other conflicting outcomes with `invalid-learnings` without modifying prior records.

#### Scenario: a lost response and later delivery

Given a reported record was written but its response was lost,
When the Assistant retries it, later records verified delivery, and retries either exact request,
Then there is exactly one reported record and one delivered record with the earlier history intact.

#### Scenario: a different issue or rejection after settlement

Given an entry has a recorded reported or delivered outcome,
When a request changes its matched issue or rejects it,
Then the request refuses and leaves its history unchanged.

### REC-LEARN-4: Prior outcomes remain readable

The system SHALL preserve existing reported and rejected records and their recorded sources without retroactively requiring new evidence fields or inferring delivered outcomes from them.

#### Scenario: an earlier release recorded a report

Given an older well-formed reported record without finding-specific delivery evidence,
When status, the review card or the digest reads it,
Then its recorded report remains visible as reported, never synthesized as delivered.

## Digest publication records
Status: approved

These invariants realize [Learnings](../../product-specs/factory/learnings.md#daily-learnings-digest).
One open labelled digest remains the notification entry point; bounded, workflow-owned comments on that issue
are its publication pages, not contracts or additional open digests. Source learnings and outcome comments remain
the authority. No separate store, new lane or agent synthesis is introduced.

### REC-DIGEST-1: Bounded lossless pages

The publisher SHALL keep the digest body and every publication comment at or below 65,536 characters of complete rendered content, including escaped text, metadata and navigation, splitting even an individually oversized finding into identifiable ordered fragments without losing fields, an entry failing the publication check, or predating it without a trusted `publishable` review verdict, being published as its source-linked withheld placeholder instead.

The body links into its publication comments and explains how to reach all pages; navigation itself is paged
rather than accumulating an unbounded body index or source-issue marker. Each page identifies its digest,
publication, page position and source membership. Entry identity is the checkpoint URL and absolute entry index;
fragments additionally identify their order and total. Explicit empty learnings and missing records use the
source issue's identity and remain separate categories.

#### Scenario: escaping and navigation cross the limit

Given entry text fits before inert escaping but the complete rendered page exceeds the limit,
When pages are planned,
Then the publisher splits the escaped output with its metadata and navigation included in every size check.

### REC-DIGEST-2: Verified publication before collection

The publisher SHALL apply the collected label to a newly selected source only after readback verifies that all its entries or its explicit empty-or-missing-record result and the navigation to them are durably published.

#### Scenario: content exists but is unreachable

Given page comments for a source were written but publishing their digest navigation failed,
When the run reports its partial result,
Then the source remains uncollected and the published comments are retained for repair on retry.

#### Scenario: one complete and one incomplete source

Given source A is completely published and reachable while only part of source B is published,
When publication stops,
Then A may be collected but B is not, and the result identifies B's unfinished pages.

### REC-DIGEST-3: Idempotent publication recovery

The publisher SHALL recover interrupted writes by reading stable publication and source identities, reusing verified pages and finishing only missing publication or label writes, while reporting unavailable or conflicting readback explicitly.

#### Scenario: create succeeded but its response was lost

Given a publication comment was created and the request lost its response,
When the workflow retries,
Then it locates and verifies that comment's identity and content rather than appending another copy.

#### Scenario: conflicting page identities

Given two comments claim the same publication and page identity with different content,
When the workflow reads them,
Then it refuses before further writes or collection rather than choosing one.

### REC-DIGEST-4: Closure-independent unresolved selection

The publisher SHALL derive unresolved carryover from original learning checkpoints and verified recorded outcomes independently of source collection labels and digest closure, retaining links to each source and previous publication.

The collected label selects new completed sources only; it is not proof of triage or resolution. A publication
refresh can be needed with no new sources. Closing a digest neither settles entries nor permits deleting old
pages. Every digest issue itself carries the collected label and is excluded from source selection.

#### Scenario: an old collected source remains unresolved

Given an unresolved finding on a collected source and a closed digest containing its last publication,
When a new digest is published,
Then its current view exposes that same finding with source evidence and the old publication still accessible.

### REC-DIGEST-5: Preserve prior publications

The publisher SHALL retain previous digest content and outcome history when refreshing the current view, publishing new bounded pages before changing navigation and refusing an ambiguous legacy publication without rewriting it.

Existing single-body digests with valid source markers remain discoverable inputs. Moving their current view
to pages preserves the prior body as publication content, entries failing the publication check, or predating it
without a `publishable` review verdict, as their source-linked withheld placeholders, before replacing its navigation; an unreadable or
missing marker refuses rather than discarding entries. Duplicate source references do not become new findings.

#### Scenario: existing single-body digest

Given a valid older digest with entries and source membership in its body,
When a paged update adds new entries,
Then the original content remains accessible and all original source identities survive.

### REC-DIGEST-6: No collection side effects from previews

The publisher SHALL render the same complete bounded page and collection plan during a dry run without creating labels, changing issues or comments, recording outcomes or running a queue step.

#### Scenario: oversized carryover during a preview

Given unresolved carryover already requires several pages,
When a dry run includes a new completed source,
Then its output accounts for every source and fragment with no remote writes.

## Upgrade approval and deferred go
Status: implemented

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

#### Scenario: rebind explicitly approved amendments

Given a reviewed upgrade target and a human reply approving specified edits with dispatch go,
When the Assistant verifies only those edits and validates the amended contract,
Then it records new approval and authorization bound to that exact revision and the same disclosed target, rather than carrying old records over.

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
are not card content. Private references appear as references; a legacy record's path owner, chat links, question
summary, quote and worktree binding appear as `withheld:<category>`, never as their values, while its usage
measurements appear as recorded.

| Record kind | Delivery row content, only when recorded |
|---|---|
| `approval` | Approved revision, authority, source, decision summary, classification, delegation scope and Budget reason if present |
| `dispatch` | Reservation or Lead-chat phase, revision, the originating Assistant's and Lead chat's private references and superseded reservation if present |
| `acknowledgement` | Acknowledged revision, assignment and branch and assignment ID binding |
| `amendment` | Previous and new contract approval and affected criteria |
| `proof` | Criterion verdicts and evidence, command results, base/tip/diff and requirement or spec-review evidence if present |
| `pause` | Reason, next actor, intervention case, human review or Budget details, and pending request if present |
| `hold` | Reason, permitted resume authorities and pending request if present |
| `hold-release` | Hold checkpoint, authority, source and decision summary |
| `answer` | Answered event, decision summary, revision, affected criteria, amendment need, prior response or delegated Budget extension if present |
| `shelve` | Shelving source and recorded shelving details |
| `queue` | PR, queue time and proof |
| `release` | PR and refusal code and reason |
| `acceptance` | Accepted criteria and recorded PR, CI, premerge, integration or decision record |
| `report` | Event, reporting obligation, Assistant reference and report content, including a completion summary for closure or the attested notification for a pause |
| `ack` | Acknowledged completion event and source explaining why the Lead could not close |
| `learnings` | Acceptance event and each entry's category, what, evidence, cost, fix and fix owner; an empty entries list explicitly means no learnings |
| `learnings-review` | Referenced learnings checkpoint, entry number, verdict and category if present |
| `learning-outcome` | Referenced learnings checkpoint, entry number, reported, delivered or rejected result, recorded source and evidence; earlier reported outcomes remain visible after verified delivery |
| `usage` | Acceptance event, tier, Budget, models with their credits, total credits, model calls, the three token counts, active and elapsed minutes, rework cycles, Budget pauses and coverage, a missing measurement shown as missing |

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
When a reported, delivered or rejected learning outcome is recorded and the card is read again,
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
is one of two exceptions to delivery records never being edited; the other is the separately authorized history repair of
[Public records and private data](../../product-specs/factory/public-records.md#authorized-history-repair). The upgrade previews the deferred migration; after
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

WHEN a pause report is recorded, the system SHALL require its `report.notification` to attest a message already sent to the Assistant route its `report.assistant` reference names, resolved in private local state as that issue's recorded Assistant route, with the offered Assistant notification limited to the issue and Lead chat link rather than the question content and no copy of the message stored.

#### Scenario: ordered pause and notification

Given a pause requiring Assistant notification,
When the Lead sends that Assistant only the issue and chat link and records the report,
Then the report attests only that completed notification by the Assistant route reference, no message text is stored and the native form remains the next host action.

#### Scenario: report claims a future send

Given a report containing only a promise to notify or a form-open claim without an attested sent notification,
When it is submitted,
Then it is refused with `invalid-report` and the reporting obligation remains outstanding.

### REC-INPUT-2: Human answers can precede amendments without resolving the pause

WHEN a human response is first recorded with both lanes Input needed after the verified notification report for that pause, the system SHALL retain the unresolved pause until an explicit resume answer references that pause and the recorded response.

#### Scenario: answer recorded before boundary amendment

Given a human answer recorded Input needed to Input needed with its decision summary,
When the Assistant reads the issue,
Then it can cite that answer for amendment while the pause remains unresolved and only the same Lead can resume.

### REC-INPUT-3: Resume resolves the answered pause

WHEN resume records an answer from Input needed to Working, the system SHALL require the prior verified notification report, the already-recorded human response to that pause and, when that response states `amendment: required`, an approved amendment whose source cites that response.

#### Scenario: human authorizes Budget increase

Given the human's recorded answer and an approved Budget amendment from that answer,
When the same Lead resumes on the amended revision,
Then the resolving answer cites the pause and response by their record URLs and states the decision it acts on, and resolves only that pause.

### REC-INPUT-4: Delegated Budget extensions do not invent human waits

WHEN an existing scoped budget delegation authorizes an extension while the Lead is Working, the system SHALL record an `answer` from Working to Working with the request as `event`, a decision summary of the authorization, the delegation's scope and the valid delegated `budget` extension.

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

### REC-HOLD-2: Independent hold state

WHEN deriving status, the lifecycle SHALL retain a hold independently of human pauses until its matching authorized release or shelving, treating a pending hold as a queue pause request and an applied hold as sufficient for Input needed.

#### Scenario: reconstruct after a turn

Given a hold recorded by the owner with no intervention and no release,
When a new session reads the trusted history,
Then both roles see the same reason, authorities and hold checkpoint, not an unanswered human intervention or a missing pause.

### REC-STATE-5: Lane consistency

WHEN `status` derives state, it SHALL report the issue inconsistent with a named discrepancy whenever its
observations contradict its lane: queue label, queue authorization, slot reservation, active run or non-draft PR
outside Merging; no owner in Working, Input needed or Merging; an owner in Draft; no approval of the current
revision in Approved; neither unresolved pause nor applied hold in Input needed; no acceptance in Done; or a closed issue outside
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

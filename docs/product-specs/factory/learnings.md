---
type: product-spec
domain: factory
summary: "Closure learnings every Lead records, and the daily digest that gathers them into one notification issue for triage."
implements: []
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/factory-assistant.md"]
---

# Learnings

Every delivery closes with learnings: what cost time or went wrong, with evidence, cost and a proposed fix and its
owner. A daily workflow gathers them, mechanically, into one digest issue with bounded publication pages; the Factory Assistant triages it with the
human ([Factory Assistant](factory-assistant.md#learnings-upkeep-and-upgrades)), and only the fixes the human chooses
become contracts. Fixes land in the project layer; when only SPLICE itself could fix something, the proposed owner is
`splice`. Reporting a matching issue, verifying a delivered fix and rejecting a finding are distinct triage outcomes.

## Closure learnings
Status: implemented

### LEARN-ENTRY-1: Every closure records learnings

WHEN a Lead closes a Done issue, `close` SHALL require a learnings body `{"entries": [...]}`, an empty list recording an explicit "no learnings".

#### Scenario: nothing to learn

Given a delivery that went smoothly,
When its Lead runs `close` with `{"entries": []}`,
Then the issue carries a learnings checkpoint with no entries.

### LEARN-ENTRY-2: Entry fields

IF a learnings entry does not hold exactly the fields `category`, `what`, `evidence`, `cost`, `fix` and `fix_owner`, each nonempty single-line text, THEN `close` SHALL refuse with `invalid-learnings` and record nothing.

#### Scenario: multi-line evidence

Given an entry whose `evidence` spans two lines,
When the Lead runs `close`,
Then the command refuses with `invalid-learnings`.

### LEARN-ENTRY-3: Categories

IF a learnings entry's category is not one of `contract`, `context`, `dead-end`, `tool-misuse`, `missing-tool`, `slow-or-flaky`, `environment`, `harness`, `drift`, `rework`, `human-wait` or `other`, THEN `close` SHALL refuse with `invalid-learnings`.

#### Scenario: unknown category

Given an entry with category `misc`,
When the Lead runs `close`,
Then the command refuses naming the allowed categories.

### LEARN-ENTRY-4: Measured cost or unknown

IF a learnings entry's cost is neither a measured amount nor `unknown`, THEN `close` SHALL refuse with `invalid-learnings`.

#### Scenario: vague cost

Given an entry whose cost is "a while",
When the Lead runs `close`,
Then the command refuses, and the same entry with cost "40 min" is accepted.

### LEARN-ENTRY-5: Learnings are recorded once

IF learnings are already recorded for an acceptance and a retry of `close` carries different entries, THEN `close` SHALL refuse with `invalid-learnings`.

#### Scenario: changed retry

Given a `close` that recorded learnings and then failed before its report,
When the Lead retries with different entries,
Then the command refuses, and a retry with the same entries finishes the closure.

## Daily learnings digest
Status: approved

### LEARN-DIGEST-1: Uncollected learnings gathered

WHEN the Learnings Digest workflow runs, daily or on demand, it SHALL publish the learnings of every issue closed as completed that lacks the collected label into the one open digest and its linked pages, creating the digest when needed and labelling each source collected only after its complete publication is verified.

#### Scenario: daily run

Given two issues closed as completed since the last run and an open digest,
When the workflow runs,
Then the digest lists both issues' entries and both issues carry the collected label.

### LEARN-DIGEST-2: Grouped by category, gaps listed

The learnings digest SHALL group entries by category, each with its issue, evidence, cost, fix and owning source, and list separately the issues that recorded no learnings and those with no learnings record.

#### Scenario: issue closed without close

Given an issue closed as completed whose Lead never ran `close`,
When the digest is rewritten,
Then the issue appears under "Not captured".

### LEARN-DIGEST-3: Mechanical, never a contract

The Learnings Digest workflow SHALL run no agent or model and file no contract, stating in the digest issue that it is a notification with no lane, approval or dispatch.

#### Scenario: digest created

Given no open digest,
When the workflow creates one,
Then the issue body states it is a notification for Factory Assistant triage and the issue has no lane.

### LEARN-DIGEST-4: Entries are inert

The learnings digest SHALL render entry text as inert single-line text, using ordered, lossless fragments when an entry cannot fit on one page and a source-linked withheld placeholder for an entry failing the publication check or recorded before it without a publishable review verdict ([Public records and private data](public-records.md#publication-check-for-other-publishers)), without opening HTML or mentioning anyone.

#### Scenario: entry with a mention

Given an entry whose text contains `@alice`,
When the digest is rendered,
Then the digest does not notify @alice.

### LEARN-DIGEST-5: Ambiguity writes nothing

IF several digest issues are open or the digest's publication identity or membership is missing, conflicting or unreadable, THEN the workflow SHALL refuse before writing rather than guess which publication to extend.

#### Scenario: two open digests

Given two open `learnings-digest` issues,
When the workflow runs,
Then it fails asking to close all but one, and no issue is labelled collected.

### LEARN-DIGEST-6: Dry run

WHEN the workflow runs with `dry_run`, it SHALL render the complete bounded publication plan in its log and write nothing.

#### Scenario: previewing the digest

Given uncollected learnings,
When the human runs the workflow with `dry_run` set,
Then the log shows the digest body and no issue or label changes.

#### Scenario: overflow preview

Given unresolved carryover and new entries together exceed one issue body,
When a dry run plans their publication,
Then the log shows every page and its membership without creating pages, recording outcomes or labelling sources.

### LEARN-DIGEST-7: Size never discards findings or blocks collection

The digest SHALL publish every finding without truncation, or as its source-linked withheld placeholder when it fails the publication check or predates it without a publishable review verdict, across pages within GitHub's body limits, including when unresolved carryover alone exceeds one body, without requiring triage or closure to collect new entries.

#### Scenario: exact body limit

Given a complete rendered publication page including its metadata is exactly 65,536 characters,
When it is published,
Then the page is accepted without dropping content.

#### Scenario: one character beyond the limit

Given a complete rendered page would contain 65,537 characters,
When publication is planned,
Then its content is distributed losslessly over bounded pages rather than refused because of size.

#### Scenario: oversized unresolved carryover plus new work

Given unresolved findings alone exceed 65,536 characters and another completed issue has new learnings,
When the workflow runs,
Then every unresolved finding and the new learnings are discoverable from the digest, and the new source is collected only after its complete publication.

#### Scenario: one finding exceeds a page

Given one finding's inert rendered text exceeds the page limit,
When the workflow publishes it,
Then ordered fragments retain all its fields and source identity without truncation.

### LEARN-DIGEST-8: Partial publication is not collection

IF publication stops partway, THEN the workflow SHALL report the unfinished work while retaining published content and leaving every incompletely published source uncollected for an idempotent retry.

#### Scenario: failure between pages of one source

Given one source spans two pages and only its first page is verified before a write fails,
When the run stops and is retried,
Then the failure is explicit, the source remains uncollected until both pages are verified, and the retry reuses the first page without duplicating findings.

#### Scenario: label write fails after publication

Given all pages for a source are verified but its collected-label write fails,
When the workflow retries,
Then it verifies the existing publication and finishes the label without appending duplicate pages or outcomes.

### LEARN-DIGEST-9: Unresolved findings survive digest closure

The digest SHALL keep every finding without a verified settling outcome discoverable and actionable from subsequent digests, regardless of its source's collected label or any earlier digest's closure.

#### Scenario: close without resolving everything

Given a closed digest with unresolved project-owned and SPLICE-owned findings across several pages,
When the workflow next runs even without newly closed sources,
Then a new digest links every unresolved finding with its original evidence and prior outcomes, without recollecting the old digest as a source.

#### Scenario: no new sources but an outcome changed

Given an open digest whose findings gained a verified outcome since its last publication,
When the workflow runs with no new uncollected sources,
Then the current view reflects that outcome without deleting its earlier publication.

## Collected labels
Status: implemented

### LEARN-LABEL-1: Selection by label only

The Learnings Digest workflow SHALL select issues only by the collected label, never by dates, giving the digest issue itself the collected label so its own closure is never collected.

#### Scenario: triaged digest closed

Given a digest the Assistant closed after triage,
When the workflow next runs,
Then the closed digest is not added to a new digest.

### LEARN-LABEL-2: Configured label names

The Learnings Digest workflow SHALL use the label names configured as `labels.learningsDigest` and `labels.learningsCollected`, by default `learnings-digest` and `learnings-collected`, and create them when missing.

#### Scenario: fresh repository

Given a repository without the two labels,
When the workflow first writes a digest,
Then both labels exist with their descriptions.

## Triage proposals
Status: implemented

### LEARN-TRIAGE-1: Proposed fixes cite evidence and uncertainty

The system SHALL instruct the Factory Assistant, proposing a fix from the learnings digest, to cite the recorded evidence it rests on and state how certain it is (measured, observed once or suspected), so that the human decides on the evidence before any contract is drafted.

#### Scenario: shipped instructions

Given the shipped Factory Assistant triage instructions,
When the rule for an open learnings digest is read,
Then it says to cite each proposed fix's evidence and state how certain it is.

#### Scenario: a fix seen once

Given a digest entry observed in one delivery with cost `unknown`,
When the Assistant proposes its fix,
Then it names the entry's evidence, says it was observed once, and drafts no contract until the human chooses the fix.

## SPLICE-owned learnings
Status: approved

Some fixes only SPLICE itself can make. Their entries name `fix_owner: splice`; the digest lists them in their own
section. The Factory Assistant records the human-authorized outcome on the entry's issue; several findings may
share the same verified issue without losing their individual evidence.

### LEARN-SPLICE-1: SPLICE core is named exactly `splice`

IF a learnings entry's `fix_owner` names SPLICE core in any form other than exactly `splice` (such as `SPLICE`,
`SPLICE core`, a SPLICE skill or `splice.py`), THEN `close` SHALL refuse with `invalid-learnings` and record nothing.

#### Scenario: owner spelled another way

Given an entry whose fix belongs to SPLICE and whose `fix_owner` is `SPLICE core`,
When the Lead runs `close`,
Then the command refuses with `invalid-learnings`, asking for `fix_owner` exactly `splice`.

#### Scenario: the project's SPLICE configuration

Given an entry whose `fix_owner` is `.splice/config.json`, the project's own configuration,
When the Lead runs `close`,
Then the learnings are recorded.

### LEARN-SPLICE-2: SPLICE entries have their own section

WHEN the digest renders issues with `fix_owner: splice` entries, it SHALL list those entries in a `SPLICE core`
section, numbered per issue and with their category, and not in the category sections.

#### Scenario: mixed learnings

Given an issue closing with one `slow-or-flaky` entry owned by a project test and one `harness` entry owned by
`splice`,
When the digest renders it,
Then the `slow-or-flaky` entry is under its category and the other is listed as `SPLICE entry 1 (harness)` under
`SPLICE core`.

### LEARN-SPLICE-3: Unsettled SPLICE entries reappear

WHILE a SPLICE entry has no verified recorded outcome, every later digest SHALL expose it in its `SPLICE core` section as unresolved, even when its source was collected in an earlier, closed digest.

#### Scenario: a later digest

Given a SPLICE entry on issue 41 from a digest the human closed without acting on it,
When the next digest is rendered for issue 57,
Then its `SPLICE core` section exposes issue 41's unresolved entry with its original evidence and earlier-digest source.

### LEARN-SPLICE-4: A recorded outcome settles the entry

WHEN the Factory Assistant records a human-authorized SPLICE learning outcome, the system SHALL preserve a per-entry history distinguishing `reported` (a verified matching SPLICE issue), `delivered` (a verified fix for that finding) and `rejected` (the human's reason), with identical retries adding nothing and only a verified `reported` to `delivered` progression permitted after an outcome.

#### Scenario: reported to SPLICE

Given issue 41's unsettled SPLICE entry 1,
When the Assistant records `--result reported` with a verified matching SPLICE issue's link,
Then it is settled as reported, not delivered, a later digest need not carry it as unresolved, and a conflicting rejection is refused.

#### Scenario: reported without a SPLICE issue

Given issue 41's unsettled SPLICE entry 1,
When the Assistant records `--result reported` with a link to a discussion in the project's own repository,
Then the command refuses with `invalid-learnings`, naming the SPLICE issue link it needs, and records nothing.

#### Scenario: delivery verified after reporting

Given an entry recorded as reported and later evidence that its matching fix was delivered,
When the Assistant records the verified delivered outcome,
Then both outcomes remain recorded in order, and retrying either already-recorded outcome adds no duplicate.

### LEARN-SPLICE-6: Delivery requires finding-specific evidence

The system SHALL accept `delivered` only with evidence linking the original finding to accepted delivery and the relevant merged change on SPLICE's default branch, distinguishing that delivery from availability in the adopting repository's pinned release.

#### Scenario: already fixed before triage

Given an unresolved finding and a matching issue with accepted delivery, its merged change and evidence that the change addresses the finding,
When the Assistant records a delivered outcome directly,
Then it records that issue and evidence without filing a duplicate or claiming the adopting repository has upgraded.

#### Scenario: closure or title alone

Given a similarly titled issue closed as duplicate, not planned or completed without readable matching delivery evidence,
When a delivered outcome is requested,
Then the command refuses with `invalid-learnings` and the finding remains unresolved.

### LEARN-SPLICE-7: Duplicate findings retain separate outcomes

The system SHALL allow distinct learning entries to cite one verified matching issue while retaining each entry's source, evidence and individual outcome.

#### Scenario: several deliveries reported the same defect

Given three entries from different completed deliveries that describe the same verified defect,
When human-authorized triage links each to one existing SPLICE issue,
Then each entry has its own outcome referencing that issue and no new issue is needed.

### LEARN-SPLICE-8: Unverified matches do not settle entries

IF matching or delivery evidence is missing, unreadable or conflicting, THEN the system SHALL refuse the requested outcome explicitly without settling the entry or altering its prior history.

#### Scenario: conflicting candidate fixes

Given two candidate issues with contradictory evidence about which change addresses an entry,
When a settling outcome is requested,
Then the entry remains unresolved with both candidates available for human triage.

#### Scenario: issue cannot be read

Given a syntactically valid SPLICE issue link whose content is unavailable,
When a reported outcome is requested,
Then the failure is explicit and the link alone does not settle the entry.

## Contributing to SPLICE
Status: approved

SPLICE's files live in each adopting repository, byte for byte its pinned release, so a learning about SPLICE itself is
never fixed there: it is contributed to SPLICE as an issue on SPLICE's repository, when it is worth it for every SPLICE
repository, on the human's explicit go.

### LEARN-CONTRIB-1: No in-place edit of SPLICE's files

The system SHALL instruct the Delivery Lead and the Factory Assistant, in the always-on instructions, the closure
learnings rules and the Barrier, never to propose or make an in-place edit of SPLICE-owned files or of the logic of
SPLICE's jobs, naming such a fix `fix_owner: splice` instead.

#### Scenario: a skill rule that slowed the Lead

Given a Lead whose delivery was slowed by a rule in `.github/skills/splice-delivery-lead/SKILL.md`,
When it writes its closure learnings,
Then the instructions tell it to describe the change SPLICE needs under `fix_owner: splice`, never to edit the skill.

### LEARN-CONTRIB-2: A SPLICE issue is proposed only when it fits SPLICE

The system SHALL instruct the Factory Assistant, for a learning whose fix belongs to SPLICE, to propose filing an issue
on SPLICE's repository only when the improvement is sound, generic and consistent with SPLICE's constitution, after
checking SPLICE's latest default branch, matching open and closed issues and their delivery evidence, and its constitution itself, with an
`afk-research` contract only when the human asks for deeper study, and a project-layer adaptation offered meanwhile
where one fits.

#### Scenario: a need of this project only

Given a SPLICE learning asking for a setting only this project needs,
When the Assistant triages the digest,
Then the instructions tell it the proposal fails the generic criterion and to let the human reject it or keep it
listed.

#### Scenario: an existing report or delivered fix

Given a finding with a verified matching issue, whether still open or already delivered,
When the Assistant triages it,
Then it proposes linking the existing issue with the appropriate reported or delivered outcome rather than filing another.

### LEARN-CONTRIB-3: The draft and the human's go

The system SHALL instruct the Factory Assistant to draft the SPLICE issue with the problem, its evidence, the proposed
change and the constitution principles it serves, free of project-specific names, data or private details, and to
file it only on the human's explicit go.

#### Scenario: human approves the draft

Given a drafted SPLICE issue shown to the human,
When the human gives an explicit go for it,
Then the Assistant files it on SPLICE's repository and records its link with `learning-outcome --result reported`.

### LEARN-CONTRIB-4: Reported behavior stays off unrelated issues

WHEN a human flags suboptimal SPLICE behavior, the system SHALL instruct the Factory Assistant to discuss it in chat, never post a general note on an unrelated issue, and keep required records on the issues they concern.

#### Scenario: behavior raised while discussing another issue

Given a human flags SPLICE behavior while discussing a separate issue,
When the Assistant responds,
Then it keeps the discussion in chat, posts no general note on the separate issue and leaves required records on their own issues.

### LEARN-CONTRIB-5: Link a match or propose a dedicated issue

WHEN the Factory Assistant considers a report of suboptimal SPLICE behavior, the system SHALL instruct it to link a matching SPLICE issue or propose a dedicated issue there if no match exists.

#### Scenario: a matching issue exists

Given an existing SPLICE issue matches the reported behavior,
When the Assistant responds,
Then it links that issue rather than proposing a duplicate.

#### Scenario: no matching issue exists

Given no SPLICE issue matches the reported behavior,
When the Assistant responds,
Then it proposes a dedicated issue on SPLICE's repository.

### LEARN-CONTRIB-6: Filing needs explicit approval

IF the human has not explicitly approved filing a proposed SPLICE issue, THEN the system SHALL instruct the Factory Assistant not to file it, and after filing to return its link.

#### Scenario: discussion without filing approval

Given the human discusses the report but has not explicitly approved filing,
When the Assistant considers creating the dedicated issue,
Then it does not file it.

#### Scenario: filing approved

Given the human explicitly approves filing the proposed issue,
When the Assistant creates it on SPLICE's repository,
Then it returns the new issue's link.

### LEARN-CONTRIB-7: Filing approval is not dispatch authority

IF the human's only authorization is discussion of the report or approval to file its SPLICE issue, THEN the system SHALL instruct the Factory Assistant not to dispatch a Lead.

#### Scenario: issue filing approved

Given the human explicitly approves filing the SPLICE issue but gives no dispatch go,
When the Assistant returns the issue link,
Then it does not dispatch a Lead.

## Fixes that target SPLICE's files
Status: implemented

SPLICE's files always equal the pinned release, so a proposed fix that edits one can only be made in SPLICE itself.

### LEARN-SPLICE-5: A fix targeting a SPLICE file is owned by SPLICE

IF a learnings entry's `fix` targets a SPLICE-owned file (`.github/skills/splice-*`, the SPLICE agent,
`splice.instructions.md` or `splice-contract.yml`) and its `fix_owner` is not `splice`, THEN `close` SHALL refuse
with `invalid-learnings` and record nothing.

#### Scenario: edit the Lead skill

Given an entry whose fix is "shorten the rule in `.github/skills/splice-delivery-lead/SKILL.md`" and whose
`fix_owner` is `project instructions`,
When the Lead runs `close`,
Then the command refuses with `invalid-learnings`, asking for `fix_owner` exactly `splice`, so the fix is contributed
to SPLICE.

---
type: product-spec
domain: factory
summary: "Closure learnings every Lead records, and the daily digest that gathers them into one notification issue for triage."
implements: []
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/factory-assistant.md"]
---

# Learnings

Every delivery closes with learnings: what cost time or went wrong, with evidence, cost and a proposed fix and its
owner. A daily workflow gathers them, mechanically, into one digest issue; the Factory Assistant triages it with the
human ([Factory Assistant](factory-assistant.md#learnings-upkeep-and-upgrades)), and only the fixes the human chooses
become contracts. Fixes land in the project layer; when only SPLICE itself could fix something, the proposed owner is
`splice`, and the digest lists it in its own section until the human reports it to SPLICE or rejects it.

## Closure learnings
Status: implemented

### LEARN-ENTRY-1: Every closure records learnings

WHEN a Lead closes a Completed issue, `close` SHALL require a learnings body `{"entries": [...]}`, an empty list recording an explicit "no learnings".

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
Status: implemented

### LEARN-DIGEST-1: Uncollected learnings gathered

WHEN the Learnings Digest workflow runs, daily or on demand, it SHALL add every issue closed as completed that lacks the collected label to the one open learnings digest issue, creating it when none is open, and then label exactly those issues collected.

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

The learnings digest SHALL render each entry as one line of plain text that cannot open HTML or mention anyone.

#### Scenario: entry with a mention

Given an entry whose text contains `@alice`,
When the digest is rendered,
Then the digest does not notify @alice.

### LEARN-DIGEST-5: Ambiguity writes nothing

IF several digest issues are open, the open digest lost its issues marker, or the rewritten body would exceed GitHub's issue body limit, THEN the workflow SHALL fail without writing.

#### Scenario: two open digests

Given two open `learnings-digest` issues,
When the workflow runs,
Then it fails asking to close all but one, and no issue is labelled collected.

### LEARN-DIGEST-6: Dry run

WHEN the workflow runs with `dry_run`, it SHALL render the digest in its log and write nothing.

#### Scenario: previewing the digest

Given uncollected learnings,
When the human runs the workflow with `dry_run` set,
Then the log shows the digest body and no issue or label changes.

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

The plugin SHALL instruct the Factory Assistant, proposing a fix from the learnings digest, to cite the recorded evidence it rests on and state how certain it is (measured, observed once or suspected), so that the human decides on the evidence before any contract is drafted.

#### Scenario: shipped instructions

Given the shipped Factory Assistant triage instructions,
When the rule for an open learnings digest is read,
Then it says to cite each proposed fix's evidence and state how certain it is.

#### Scenario: a fix seen once

Given a digest entry observed in one delivery with cost `unknown`,
When the Assistant proposes its fix,
Then it names the entry's evidence, says it was observed once, and drafts no contract until the human chooses the fix.

## SPLICE-owned learnings
Status: implemented

Some fixes only SPLICE itself can make. Their entries name `fix_owner: splice`; the digest lists them in their own
section, and each keeps reappearing until the human reports it to SPLICE (the `afk-research` route) or rejects it,
an outcome the Factory Assistant records on the entry's issue.

### LEARN-SPLICE-1: SPLICE core is named exactly `splice`

IF a learnings entry's `fix_owner` names SPLICE core in any form other than exactly `splice` (such as `SPLICE`,
`SPLICE core`, a SPLICE skill or `splice.py`), THEN `close` SHALL refuse with `invalid-learnings` and record nothing.

#### Scenario: owner spelled another way

Given an entry whose fix belongs to SPLICE and whose `fix_owner` is `SPLICE core`,
When the Lead runs `close`,
Then the command refuses with `invalid-learnings`, asking for `fix_owner` exactly `splice`.

#### Scenario: the project's SPLICE configuration

Given an entry whose `fix_owner` is `.github/splice/config.json`, the project's own configuration,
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

WHILE a SPLICE entry has no recorded outcome, every later digest SHALL list it in its `SPLICE core` section, marked
not yet reported, even when its issue belongs to an earlier digest.

#### Scenario: a later digest

Given a SPLICE entry on issue 41 from a digest the human closed without acting on it,
When the next digest is rendered for issue 57,
Then its `SPLICE core` section lists issue 41's entry, marked not yet reported and carried from an earlier digest.

### LEARN-SPLICE-4: A recorded outcome settles the entry

WHEN the Factory Assistant runs `learning-outcome --entry K --result reported|rejected --source LINK-OR-REASON` for a
SPLICE entry of the issue, the system SHALL record that outcome once, refusing a conflicting second outcome or an
entry number with no SPLICE entry with `invalid-learnings`, so that later digests stop listing the entry once its
issue has left the open digest.

#### Scenario: reported to SPLICE

Given issue 41's unsettled SPLICE entry 1,
When the human reports it to SPLICE and the Assistant records `--result reported` with the report's link,
Then a later digest for issue 57 no longer lists it, and recording `--result rejected` for it is refused.

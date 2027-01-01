---
type: design-spec
summary: "The issue contract: its six sections, the Kinds, acceptance criteria and their judges, tier and budget."
covers: ["docs/product-specs/factory/contracts.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/lead-settings.md", "docs/technical-specs/factory/configuration.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md"]
---

# Work Contract

These tables describe the installed 0.39.0 contracts. [From idea to design](idea-to-design.md#six-contracts)
describes the 0.40.0 replacement of the decision contract and separate proof for agreed exploration edits.
Reopening a board question won't change a contract boundary or authorize a partial edit.
Confirming what to publish won't replace any named reviewer's sign-off.

Every delivered issue is a contract created from `.github/ISSUE_TEMPLATE/splice-contract.yml`. The Factory Assistant
writes every contract (you never write one) and validates the exact body before approval; validation writes nothing
and grants no approval. This page shows what a contract looks like and how to read one; the rules are in
[Contracts and kinds](../product-specs/factory/contracts.md) and [Human gates](../product-specs/factory/human-gates.md).

A contract states **what** and **why**: the goal, its boundaries, acceptance criteria, references and execution
profile. It never tells the Lead **how** to work; the Lead's skills own that. Inside the boundaries the Lead acts on
its own; anything outside them comes back to you, so there is no separate escalation section.

## Sections

A contract has six sections, in this order: **Goal** (what will be true and why; for a fix, the symptom and its
reproduction), **Kind**, **Boundaries** (**Decided**, **In scope**, **Out of scope**), **Acceptance criteria** (one
table), **References** (inputs, related issues and blockers, or "none") and **Tier and Budget**. There is no PR
target, Model or Mode section: the Tier sets the default model and the Kind's prefix sets the mode.
[A feature, in full](#a-feature-in-full) shows every section; the form and its checks are in
[Contracts and kinds](../product-specs/factory/contracts.md#contract-form).

### Boundaries

**Decided** lists your decisions, each with its source; the Lead builds on them and never reopens them unless you do.
**In scope** and **Out of scope** say what the work may and may not touch. Boundaries are also the escalation rule:
anything outside them pauses the Lead for a decision, and issue text cannot grant authority
([Contracts and kinds](../product-specs/factory/contracts.md#boundaries)).

### Kinds

The prefix is the mode: `hitl-` (human in the loop) works with you in the Lead's own chat, as a conversation, one
topic at a time, with every decision coming from you; `afk-` (away from keyboard) works alone.

| Kind | Output |
|---|---|
| `afk-research` | One new folder `research/<date>-<slug>/` (report, mock variants, prototype, measurements, benchmark, deck) through a PR. It presents options without choosing |
| `hitl-decide` | A decision record agreed with you, as one comment on the issue. No PR |
| `hitl-spec` | Spec changes you shape live with the Lead in its chat, through a PR you accept at its proven head |
| `afk-spec` | Spec changes under the specs root from an accepted source its References cite, through a PR |
| `afk-deliver` | Code for approved requirements, or changes touching no specified behavior, through a PR |
| `afk-fix` | A narrow fix or small behavior correction with its regression test, including requirements it adds, through a PR |

The usual path: an `afk-spec` contract writes into the [specs](specs.md) what you already accepted;
`afk-deliver` contracts build the approved requirements. Only when something is undecided does a `hitl-decide`
contract shape the what with you first. When you want to shape the spec text yourself, a `hitl-spec` contract
states only the area and goal: its Lead edits the specs as you direct in its chat, with no `hitl-decide` first, and
you accept the final spec diff before it merges. For something broken needing a narrow fix or small, decided behavior
correction, the Assistant can choose one `afk-fix` that adds and proves the needed requirements alongside the fix.
Redesigns and new features still go spec first, then deliver. The Assistant drafts the follow-on contracts when one
completes. A spec found wrong, missing or contradictory outside the delivery's authorized scope pauses the Lead;
the Assistant amends the contract to cover the spec
fix, and the Lead fixes the spec in the same PR, with a `hitl-decide` first only when the fix needs an undecided
product decision.

Each Kind's required criterion is in [Contracts and kinds](../product-specs/factory/contracts.md#kinds), followed there
by what each Kind may change and how it completes. How each mode pauses is in
[Delivery Lead](../product-specs/factory/delivery-lead.md#at-the-contracts-edge); what a decision record holds is in
[Human gates](../product-specs/factory/human-gates.md#decision-records); research folder rules are in
[Specs and research](../product-specs/factory/specs-and-research.md#research-folders).

**Whole-release SPLICE upgrade exception:** the fixed upgrade contract permits
documented interface adaptations, including project spec references and tests preserving their proven requirements.
Independent review checks correctness and completeness across the project, including untouched files. This is not
a behavior-change permission or an exception for ordinary deliveries; see
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#splice-upgrade-integration-points).

### Approval

Every proposed contract is filed in **Draft** before review. `assistant file --title=TITLE --body FILE`
generates and returns its one-screen **contract review card** (Issue, Goal, Kind, Decided, In scope, Out of scope,
Acceptance criteria, References, Tier and Budget), naming and linking that GitHub issue. The Assistant shows the
generated summary as plain chat text, never an unfiled draft or a review form. Discuss it conversationally and
reply in your own words; approval, changes, hold, rejection and dispatch go are recorded on that same issue, each
decision with its authority and a short summary of what you decided, never your words, and no copy of the reply is
kept.

A requested change means revising and validating the same issue and showing its updated card. If you approve
specified edits and give explicit go, directly or in reply to an approve-and-start offer, the Assistant verifies
only those edits and records both decisions on the exact validated revision. The updated card is a receipt,
not another question; dispatch follows when eligible. Edits alone or approval alone grant no dispatch, and a
separate hold still applies. Holding a new
proposal leaves it in Draft; rejection closes it as not planned with the reason and removes its Project item,
never counting as delivery. Research, decision and spec shaping contracts require your approval. Spec, deliver and
fix contracts trace to something you already accepted (a decision record, approved requirements, a reproduced
symptom), so the Assistant approves them itself, citing that acceptance. You can also delegate approval for a scoped
set of work.
Filing and displaying a card grant neither approval nor dispatch; every dispatch still needs your explicit go.
See [Contracts and kinds](../product-specs/factory/contracts.md#contract-proposal-review).

**SPLICE upgrade review:** for a release you requested, one reply to its validated
card may explicitly approve that issue, revision and target and authorize starting it when idle. Both decisions
retain their reply source on the issue. Release notes or their unavailability, and a young release's age and
early-adoption consequence, appear before that reply. Naming a release or approving alone grants no start; a
changed proposal beyond precisely approved edits, a different target or renewed discussion retains ordinary
review and hold rules. The same disclosed target can start on the amended revision when idle; contract approval
never approves an installation preview or passes a human sign-off. See
[Factory Assistant](../product-specs/factory/factory-assistant.md#informed-upgrade-review).

### From the work form

Contracts approved in the old work form (`work.yml`) keep moving, but new revisions use the contract form. After an
upgrade, the Assistant rewrites every open contract into the new form through a normal amendment; completed contracts
are never changed.

| Old Spec relation or Outcome | New Kind |
|---|---|
| `specifies` | `afk-spec` (with a `hitl-decide` first if anything is undecided), or `hitl-spec` when you shape the spec text yourself |
| `delivers`, `no-spec` | `afk-deliver` |
| `changes` | `afk-spec`, then `afk-deliver` (with a `hitl-decide` first if anything is undecided), or `hitl-spec` then `afk-deliver` when you shape the spec text yourself |
| `fixes` | `afk-fix` |
| `evidence` / `none` investigation | `afk-research` (a findings folder) or `hitl-decide` (a discussion) |

### Execution profile

On a pin providing [Lead settings](../product-specs/factory/lead-settings.md), invoke `/splice-config` in the
Factory Assistant to compare repository models and AI credit ranges. Suggestions depend on your signed-in
profile; teammates may have different access. You can choose any verified model ID. Confirmation requests a
Draft, not approval, dispatch or a Budget extension. Only the reviewed configuration PR changes shared defaults.
The Assistant's own model remains with Copilot.
Model checks use the current host and agent provider, with its fresh read-only catalog when native
discovery is inaccessible. An empty inventory is not inaccessible discovery; stale or disabled choices
cannot confirm a change or dispatch. Discovery creates no session and exposes no inventory.

Use `/splice-preferences` to compare, set or clear personal overrides without a PR. The command runs
where Copilot runs, including inside WSL2. Projects using the same format share that group's settings;
models and ranges have separate formats, and incompatible files stay separate. Confirm each group
independently. Personal ranges guide estimates only: repository exceptions and approved limits still apply.
With profiles, dispatch verifies your effective model and reserves it even if you change preferences before
start. If access changes, refresh, replace or clear the override. Without profiles no model is bound.

Every contract declares Tier and Budget: `<tier>, <AI credits>`, for example `standard, 600`. The Tier expresses
complexity and criticality, from `routine` (low complexity and low risk: wording, guidance and small changes)
through `standard` (usual features and fixes) to `critical` (key decisions, hard problems, high stakes and every
`hitl-` contract); the Budget is the AI credits the Lead may spend, sized from comparable deliveries.
Recommended: install with `/splice-init` and `--execution-profiles routine=MODEL,standard=MODEL,critical=MODEL`, which writes the block
below, so the Tier also sets each Lead's default model:

```json
"executionProfiles": {
  "tiers": {
    "routine":  {"model": "<fast model>",    "budget": {"minimum": 25,  "maximum": 200},  "use": "Low complexity and low risk: wording, guidance and small changes"},
    "standard": {"model": "<default model>", "budget": {"minimum": 150, "maximum": 800},  "use": "Usual features and fixes"},
    "critical": {"model": "<strong model>",  "budget": {"minimum": 250, "maximum": 3500}, "use": "Key decisions, hard problems, high stakes and every hitl- contract"}
  }
}
```

Tier names must not resemble reasoning-effort values (`low`, `medium`, `high`, `xhigh`, `max`) or version terms
(`minor`, `major`, `patch`). Reasoning effort is not an execution setting: dispatch states only the tier's model
in plain words, and start checks only that model. New contracts and records use canonical names; existing
contracts, records and configurations read low, medium and high as routine, standard and critical, ignoring any
stored effort. Upgrade previews and applies the configuration and Project Tier migrations; Project setup also
previews its Tier option and selection migration before apply. Models, budget ranges and uses stay unchanged.

`/splice-init` runs `splice.py github-setup project --apply`, which creates the Project's usage fields. When spend
needs an extension, an existing scoped budget delegation can authorize it while Working; otherwise the Lead
pauses for the human's extend-or-stop decision. Every closure records its Budget accounting (tier, Budget, AI
credits, rework, Budget pauses and coverage) on the issue and the Project without writing an Effort field, so costs
can be compared across deliveries. The issue's usage record also holds the models used with their AI credits,
model calls, input, cached-input and output tokens and active and elapsed minutes, the Project mirrors every one of
them, and an unavailable value stays empty rather than zero, so every clone exports the same measurements. Renaming tiers changes
neither spend accounting nor approved budget extensions, and a model mapping never replaces the human's explicit
go to dispatch an issue. See
[Contracts and kinds](../product-specs/factory/contracts.md#tier-and-budget) and
[Budget and usage](../product-specs/factory/budget-and-usage.md).

## Acceptance criteria

The **Acceptance criteria** table is the contract's definition of done. It is written and approved before work
starts, and the owning Lead cannot weaken it: changing it is an amendment. Every criterion is required: the Lead
proves each one before it can submit, and the queue step then adds the always-on integration checks.

```mermaid
flowchart LR
    C["Acceptance criteria<br/>AC-1…n, each with its judge"] --> E["Evidence per criterion<br/>on the exact candidate"]
    E --> D{"Every criterion<br/>passes?"}
    D -->|"yes"| DONE["Done"]
    D -->|"fail / missing / stale"| W["Rework or decide"]
    W --> E
```

Each row is `| AC | Criterion | Judged by | Evidence |`, and each criterion uses the strongest judge that can actually
decide it:

| | `hard:` | `agentic:` | `human: @login` |
|---|---|---|---|
| **Decided by** | A deterministic tool or test. `hard: spec-conformance` is the spec check plus the spec-marked tests | An independent read-only review in a separate context, with a rubric fixed in advance | The named GitHub account's sign-off |
| **Use for** | Behavior, regressions, types, formats, structure | Qualities no tool measures: clarity, completeness, design fit, research coverage, a spec matching its source | Intent, taste, risk acceptance, a decision record |

Escape literal pipes in a cell as `\|`; rows inside code fences are ignored. A comparative criterion (duration,
size, cost against a reference) names a current baseline: the default branch just before the change, or the same
commit with and without it.

A human criterion names an account, never a role (`human: @alice`): when the Lead reaches it, it asks @alice directly,
and the criterion passes only on her own comment on the issue. CI, the fast gate, premerge and the merged state are
never criteria: the workflows own them ([Contracts and kinds](../product-specs/factory/contracts.md#contract-form)). The
rules for judges, evidence and sign-off are in [Human gates](../product-specs/factory/human-gates.md#three-judges).

## Examples

### A feature, in full

```markdown
### Goal

Users can export a report as CSV from the report page, so they can analyze it in a spreadsheet.

### Kind

afk-deliver

### Boundaries

**Decided**
- CSV only, UTF-8 with a header row (decision record on #40).
- The button sits in the report toolbar (decision record on #40).

**In scope**
- `src/reports/`, `web/reports/`.

**Out of scope**
- PDF export and scheduled exports.
- Production data.

### Acceptance criteria

| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | REPORT-EXPORT-1 and REPORT-EXPORT-2 hold: each scenario's marked test fails before the change and passes after, and the feature is `implemented` | hard: spec-conformance | spec check and test output |
| AC-2 | Values with commas, quotes or line breaks round-trip byte for byte | hard: tests/test_csv_escaping.py | test output |
| AC-3 | A first-time user finds the button and understands the file name, judged on screenshots at the candidate head | agentic: read-only UX review | verdict |
| AC-4 | The column naming is accepted on a sample export | human: @alice | @alice's comment link |
| AC-5 | A 10,000-row report exports in under 2 s, against the default branch just before the change | hard: benchmark script | benchmark output |

### References

- Decision record on #40; spec `docs/product-specs/reports/export.md#csv-export`.
- Blocked by #41 (export service), a technical prerequisite.

### Tier and Budget

standard, 600
```

Hard criteria prove the specified behavior, an agentic criterion judges clarity, and a human criterion owns the
naming. The Assistant approves this contract itself: it traces to the decision record on #40 and the approved
requirements.

### Research

```markdown
| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | `research/2026-11-20-export-benchmarks/` holds export times by report size, with the commands that measured them | agentic: independent read-only review | verdict |
| AC-2 | Every claim is cited; contradictions and uncertainty are disclosed | agentic: source-coverage rubric | verdict |
```

Kind `afk-research`: one new folder through a PR, presenting options without choosing between them.

### Exploration

```markdown
| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | Verify the confirmed ending for the large report comparison | hard: disposition | Exact revision, changes, exclusions, walkthrough and checks |
```

Kind `hitl-explore` in the 0.40.0 kit. Use this line in Boundaries:

```text
Exploration: {"topic":"large-reports","limits":"Synthetic examples","endings":["publish","keep-nothing"]}
```

The Worker explores with you, citing `research/2026-11-20-export-benchmarks/` in References.
Confirm either the exact PR contents or the edits to discard. Only keeping nothing uses `complete --contract REV`.

### Spec

```markdown
| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | The CSV export feature in `docs/product-specs/reports/export.md` states every decision of the decision record on #57, and nothing it leaves undecided | agentic: independent read-only review against the decision record | verdict |
| AC-2 | The spec check passes on the changed docs | hard: splice.py specs --contract | checker output |
```

Kind `afk-spec`: changes only the specs root; References names the decision record on #57 as its source.

### Fix

```markdown
| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | A regression test reproducing the dropped last row fails before the fix and passes after | hard: tests/test_csv_export.py | test output before and after |
```

Kind `afk-fix`: the Goal states the symptom and its reproduction; at proof the Lead names the restored requirement
IDs, the IDs its own pull request adds, or both in `requirements`. Restored IDs belong to approved or implemented
features on the default branch; added IDs need not exist there. Each requirement maps through every named scenario
to a passing spec-marked test added or changed by the fix. Missing or failing marked tests refuse proof with
`fix-requirements-missing`. A tests, CI or tooling fix may instead name `no-behavior-change`, which permits no
spec-marked test changes and no spec-text changes beyond structure and rewording features that stay `implemented` on
an independent review's `mirrors` verdict.

The Lead records a verdict for every criterion with `proof`, starting from the template `status` prints
([Delivery lifecycle](../product-specs/factory/lifecycle.md#proof-and-queue)).

## Revision and Approved

Each contract revision is the digest of its exact body. Approval, the Lead's acknowledgement, proof and premerge all
cite it, so an unapproved edit stops the lifecycle until it is amended
([Delivery records](../technical-specs/factory/delivery-records.md#revisions-and-proof-identity)).

Approved means defined, approved and selected, not started: each dispatch still needs your explicit go for that issue,
blocked issues wait for their blockers to be accepted (current evidence for every criterion and, for `hitl-spec` and
every `afk-` Kind, a merged PR; an issue closed as duplicate or not planned satisfies nothing), and grouping parents
never dispatch ([Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch)).

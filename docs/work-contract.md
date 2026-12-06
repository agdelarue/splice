# Work Contract

Every delivered issue is a work contract created from `.github/ISSUE_TEMPLATE/work.yml`. Programmatic issues
follow the same structure. The Factory Assistant validates the exact body before approval:

```bash
python3 .github/splice/scripts/assistant.py --issue 42 validate                # the issue body
python3 .github/splice/scripts/assistant.py --issue 42 validate --body new.md  # a candidate or amendment
```

Validation proves structure and refuses gates the lifecycle cannot honor. It writes nothing and grants no
approval, readiness or acceptance: `approve` re-runs every check and needs your recorded approval of that exact
revision.

A contract states **what** and **why**: the work, its boundaries, verifiable outcomes, gates, references and
execution profile. It never tells the Lead **how** to work; the Lead's skills own that. Inside the boundaries the
Lead acts on its own; anything outside them comes back to you, so there is no separate escalation section.

## Sections

These nine sections are required, under consistent `##` or `###` headings.

| Section | Meaning |
|---|---|
| Work | Outcome, motivation, requested deliverable and its location. Research, documents, planning, review and code are all valid work. |
| Outcome | `pull-request` (merges a closing PR through the queue) or `evidence` (closes with criterion-level proof, no PR). `queue` refuses `evidence`; `complete` refuses `pull-request`. Changing it is an amendment you approve. |
| Spec relation | How the work relates to the repository's [specs](specs.md): `none` for `evidence`; `specifies`, `delivers`, `changes`, `fixes` or `no-spec` for `pull-request`. Its payload sections follow it ([below](#spec-relation)). |
| Boundaries | Included and excluded work, permitted paths, operations and environments, inherited constraints, and any exception to the model default (a separate session on a named model and effort). Issue text cannot grant authority. This is also the escalation rule: anything outside the boundaries, or an outcome the Lead can't reach within them, pauses it for a decision, so every exclusion is named here. |
| Verifiable outcome | Acceptance criteria mapped to observable evidence and the revision or artifact being accepted. |
| Gates | One row per criterion/evaluator: six pipe-separated cells (below). |
| References and dependencies | Governing documents, parent criteria, blockers with the reason for each, or explicit "none". Native relationships carry hierarchy and membership. |
| PR target | Exactly the default branch for repository changes. Evidence-only work needs no PR. |
| Mode | `HITL` or `AFK`, with no default ([below](#mode)). |

### Spec relation

The Spec relation states, by type rather than prose, what the work does to the specified behavior. Fill exactly its
payload; `validate` refuses a missing payload section or one the relation must leave empty. `delivers`, `changes`
and `fixes` may also name Spec references.

| Outcome | Spec relation | The work | Payload | Also needs |
|---|---|---|---|---|
| `pull-request` | `specifies` | Spec text only: changes only `docs/**`, features `proposed` or `approved` | Spec references: `docs/product-specs/<domain>/<file>.md#<feature>` (or `technical-specs`), one per line | A required `human: @login` gate naming every reference; Tier `high` with execution profiles |
| `pull-request` | `delivers` | Code for requirements already approved on the default branch; their features end `implemented` | Requirement IDs, distinct, no ranges | A required `hard: spec-conformance` gate naming every ID |
| `pull-request` | `changes` | An approved spec delta plus its code, in one PR; the PR's spec changes equal the delta, only status lines flipped to `implemented` | Spec delta (the exact feature text, in one fenced block longer than any fence inside it) and every requirement ID in the delta's features | |
| `pull-request` | `fixes` | A bug investigation and its fix | Symptom and reproduction | At proof, the restored requirement IDs, each marked on a regression test in the fix |
| `pull-request` | `no-spec` | No specified behavior changes; no spec file or spec-marked test changes | No-spec reason: `refactor`, `tests-only`, `dependency`, `message-wording`, `non-spec-docs`, `ci-repair` or `structure-only` (headings and status lines, plus frontmatter when converting a legacy document) | |
| `evidence` | `none` | Criterion-level proof, no PR | Questions to answer | |

- `no-spec` is never a waiver for a behavior change.
- `validate`, `approve` and `amend` check `delivers` IDs against the specs on the current default branch. A changed
  Outcome or Spec relation is an amendment you approve: `approve` refuses it with `classification-change`.
- A `fixes` Lead that finds the spec wrong or missing pauses; delivery continues after an approved amendment to
  `changes` with the spec delta.
- The Factory Assistant never relays or answers a human gate, even with delegated authority.
- The Lead checks the candidate against the contract with
  `python3 .github/splice/scripts/splice_specs.py --contract FILE` (see [Specs](specs.md#the-spec-check)).

### Mode

How much the work needs you. `validate`, `approve` and `amend` refuse a contract without one.

| Mode | For | How it runs |
|---|---|---|
| `HITL` (human in the loop) | Defining work: research and discussion (Outcome `evidence`) or spec work (`specifies`). Tier `high` when execution profiles are on | You work with the Lead directly in its chat, in rounds. It takes every design decision from you, never from its own answer or a sub-agent review, and the decisions land in the output (the research report or the spec), not in issue comments |
| `AFK` (away from keyboard) | Delivering defined work: `delivers`, `changes`, `fixes`, `no-spec` | The Lead works alone. It pauses toward the Assistant only for budget, a tooling or environment failure, a boundary conflict or a spec defect |

In both modes the Lead asks you directly for its human gates and reports completion to the Assistant. The usual
path: a `HITL` `specifies` contract shapes the spec with you; once it merges, the Assistant drafts the `AFK`
`delivers` contracts for its requirements, and you approve them and say go. A contract approved before Mode existed
runs as `AFK` and gains a Mode on its next amendment.

### Execution profile

Recommended: install with `--execution-profiles low=MODEL,medium=MODEL,high=MODEL`, which writes the block below.
When `.github/splice/config.json` sets `executionProfiles`, three more sections are required:

| Section | Meaning |
|---|---|
| Tier | One of the configured tiers, for example `low` (wording, small changes), `medium` (features and fixes) or `high` (key decisions, hard problems, and every `specifies` contract when a `high` tier is configured). |
| Model | Exactly the tier's model from the config. The Lead's `start` refuses to run on another model. |
| Budget (AI credits) | A positive whole number, normally within the tier's configured range, sized from the recorded usage of comparable deliveries. The Factory Assistant explains the figure, and any value outside the range, when proposing the contract; the rationale stays out of the contract. |

The Lead tracks its spend from its Copilot session log. When it reaches the Budget, it pauses with its estimated
completion and remaining credits; you decide whether to extend the Budget or stop, or the Assistant does within
authority you delegated for budgets. At closure it records a usage record (credits, model calls, active and elapsed
minutes, rework cycles), mirrored to the Project so costs can be compared across deliveries. If the session log
can't be read, usage is recorded as partial: the budget is tracked, never guessed.

```json
"executionProfiles": {
  "tiers": {
    "low":    {"model": "<fast model>",    "effort": null,   "budget": {"minimum": 25,  "maximum": 200},  "use": "Wording, guidance and small changes"},
    "medium": {"model": "<default model>", "effort": null,   "budget": {"minimum": 150, "maximum": 800},  "use": "Features and fixes; the usual default"},
    "high":   {"model": "<strong model>",  "effort": "high", "budget": {"minimum": 250, "maximum": 3500}, "use": "Key decisions and hard problems"}
  }
}
```

Run `github_setup.py project --apply` after enabling it to create the Project's usage fields.

## Definition of done

The **Gates** section is the contract's definition of done. It is written and approved before work starts, and
the owning Lead cannot weaken it: changing it is an `amend` with your approval. The Lead proves every **required**
gate before it can `queue` or `complete`, and the queue step then adds the always-on integration gates.

```mermaid
flowchart LR
    C["Verifiable outcome<br/>criteria AC-1…n"] --> G["Gates<br/>criterion × evaluator"]
    G --> E["Evidence per gate<br/>on the exact candidate"]
    E --> D{"All required<br/>gates pass?"}
    D -->|"yes"| DONE["Done"]
    D -->|"fail / missing / stale"| W["Rework or decide"]
    W --> E
```

### Three kinds of gate

The contract supports deterministic checks, agent judgment and human decisions side by side. Each criterion uses
the strongest evaluator that can actually decide it.

| | Hard gate | Agentic gate | Human gate |
|---|---|---|---|
| **Decided by** | A deterministic tool: same input, same result | An independent agent in a separate read-only context, applying a rubric fixed in advance | A named GitHub account (`human: @alice`) |
| **Use for** | Behavior, regressions, types, formats, structure | Qualities no tool measures: clarity, completeness, design fit, research coverage | Intent, taste, risk acceptance, approval |
| **Evaluator examples** | Local tests, linters, type checker, schema or link checker, reproduction scripts | Independent review issue delivered by its own Lead, rubric-based assessment | `@alice` approving naming, `@bob` accepting a risk |
| **Evidence** | Command output for the exact candidate, recorded with `proof --results` | Verdict per criterion: pass, fail or inconclusive, with cited evidence and uncertainty | The named account's own comment on the issue |
| **Enforced by** | `queue` and `complete` refuse without current passing proof | Same: a verdict per criterion, recorded | The Lead pauses for it; `proof` refuses unless the evidence links that account's comment |

Rules between them:

- **Prefer hard gates** wherever a deterministic check can decide the criterion. Use agentic or human gates for
  what tools cannot judge.
- An agentic verdict **never overrides** a failed hard gate or a missing human decision.
- The builder never judges its own work: agentic gates run in a separate, read-only context.
- A confidence score or the builder's narrative is not evidence.
- Failed, missing, stale, skipped, canceled or inconclusive evidence for a required gate blocks completion.

Write the kind at the start of the Evaluator cell (`hard:`, `agentic:`, `human:`); the prefix makes the mix of gates
visible at a glance. The checker requires `human: @login` for human gates and otherwise treats the prefix as text.

**Human gates name a GitHub account**, never a role: `human: @alice`. When the Lead reaches one, it pauses and asks
directly. When you are the named person, it asks you in its own chat and posts your answer as your comment on the
issue (its `gh` runs as you). For anyone else, it posts the question on the issue, mentioning @alice, so GitHub
notifies her. The gate passes only when the proof links her own comment on the issue: `proof` refuses evidence that
is not a comment by that account. The Factory Assistant never relays or answers a human gate. A role such as
"product owner" is refused, because nothing could tell who that is.

### Required and advisory

| Consequence | Meaning |
|---|---|
| `required` | Must pass for the issue to be done. At least one gate must be required. |
| `advisory` | Reported with its result. Never blocks, never silently becomes required. |

### Workflow-owned gates

These apply to every repository change and are enforced by the queue step and GitHub, never by the contract:

- the `CI gate` required check, on the fast-gate suites the diff selects;
- premerge: the green run tested the exact head on the current default branch, against the approved revision;
- the default-branch ruleset: PR required, branch up to date, squash only.

`validate` refuses a contract whose required gates name CI, the fast gate, premerge or the merged state as their
evaluator, subject, pass rule or evidence (`invalid-contract`). It also refuses any required criterion that can
only be proven after merge (`post-merge-evidence`): put a live post-merge check in a separate evidence-only issue.

### Row format

Six pipe-separated cells per row: `Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence`.
A Markdown table with that header works too.

| Cell | Content |
|---|---|
| Criterion | The acceptance criterion it checks, such as `AC-2`. |
| Consequence | `required` or `advisory`. |
| Evaluator | Kind and the tool, rubric or person that decides. |
| Subject/inputs | What is evaluated: candidate head, base, environment, fixtures, rubric. |
| Pass rule | The threshold, expected result or rubric outcome, fixed in advance. |
| Evidence | What will be recorded: command output, verdict, decision link. |

- Each criterion/evaluator pair is unique; one criterion can have several evaluators in separate rows.
- Escape literal pipes as `\|`. Rows inside code fences are ignored.

## Examples

### A feature, in full

```markdown
### Work

Users can export a report as CSV from the report page, so they can analyze it in a spreadsheet.
Deliverable: the export endpoint and a download button.

### Outcome

pull-request

### Spec relation

delivers

### Requirement IDs

REPORT-EXPORT-1, REPORT-EXPORT-2

### Spec references

docs/product-specs/reports/export.md#csv-export

### Boundaries

In scope: `src/reports/`, `web/reports/`. Out of scope: PDF export, scheduling, data outside `src/reports/`.
No production data.

### Verifiable outcome

- AC-1: REPORT-EXPORT-1 and REPORT-EXPORT-2 hold: every scenario has a passing spec-marked test and the feature
  is `implemented`.
- AC-2: Values with commas, quotes or line breaks round-trip correctly.
- AC-3: The button and file name are clear to a first-time user.
- AC-4: The product owner accepts the column naming.
- AC-5: Large reports export quickly.

### Gates

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: spec-conformance | REPORT-EXPORT-1, REPORT-EXPORT-2 | `splice_specs.py --contract` passes; each scenario's marked test fails before the change and passes after | spec check and test output |
| AC-2 | required | hard: tests/test_csv_escaping.py | escaping fixtures | all fixtures round-trip byte for byte | test output |
| AC-3 | required | agentic: read-only UX review | screenshots at candidate head | no rubric item rated "unclear" | verdict comment |
| AC-4 | required | human: @alice | sample export file | explicit approval | approval comment link |
| AC-5 | advisory | hard: benchmark script | 10k-row report | export under 2 s | benchmark output |

### References and dependencies

Blocked by #41 (export service), a technical prerequisite.

### PR target

main

### Mode

AFK
```

This contract mixes all three kinds: hard gates prove the specified behavior, an agentic gate judges clarity, and a
human gate owns the naming decision.

### Documentation or spec

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: splice_specs.py --contract | changed docs | zero errors | checker output |
| AC-2 | required | agentic: completeness rubric | features vs the agreed scope | every behavior one requirement with a scenario | verdict comment |
| AC-3 | required | human: @bob | docs/product-specs/reports/export.md#csv-export | approved as current desired state | approval comment link |

A spec contract uses Spec relation `specifies` and Mode `HITL`, naming
`docs/product-specs/reports/export.md#csv-export` in Spec references: its human gate names that reference. Its
Lead writes the spec with @bob in its chat, in rounds.

### Investigation, no repository change

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: reproduction script | commit abc1234, test environment | timeout reproduces at least 3 times in 10 runs | script output on the issue |
| AC-2 | required | agentic: independent read-only review | root-cause write-up and logs | cause explains every observation; alternatives ruled out | verdict comment |
| AC-3 | advisory | human: @bob | proposed fix options | preferred option chosen | comment link |

With Outcome `evidence` and Spec relation `none` (the Questions to answer state what the investigation settles),
this closes with `lead.py complete`: criterion-level evidence and a verdict on the issue, no PR. Its Mode is `AFK`
when the Lead can settle it alone, `HITL` when it is a discussion to have with you.

### Research

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | agentic: source-coverage rubric | report draft | every claim cited; contradictions and uncertainty disclosed | verdict comment |
| AC-2 | required | human: @alice | report summary | question answered well enough to decide | comment link |

The Lead records its verdicts with `lead.py proof --results FILE`, starting from the `proof_template` that
`status` prints with each gate's exact criterion and subject (see the `splice-delivery-workflow` reference).

## Revision

`validate` reports the revision: `sha256:` of the exact UTF-8 body. Approval, the Lead's acknowledgement, proof
and premerge all cite it. `amend` replaces the body only with an approved new digest and invalidates the proof of
the affected criteria; any other edit to the body makes every later command refuse with `revision-mismatch`.

## Ready

Ready means defined, approved and selected: an approval checkpoint for the current revision, written by
`approve`, which also sets Project **Ready** and the `agent-ready` label. Dependency-blocked
issues and passive grouping parents can be Ready. Blocked issues do not dispatch until their blockers are
accepted, and grouping parents never dispatch. A predecessor is accepted only when its contracted result has
current gate evidence and, for repository changes, a PR merged to the default branch. An issue closed as
duplicate or not planned does not satisfy a dependency.

Ready is not a start signal: each dispatch still needs the human's explicit go for that issue. Before a Lead
starts, `shelve` returns Ready work to Not ready and voids its approval; re-entry needs a new `approve`.

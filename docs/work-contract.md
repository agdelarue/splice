# Work Contract

Every delivered issue is a work contract created from `.github/ISSUE_TEMPLATE/work.yml`. Programmatic issues
follow the same structure. The Project Assistant validates the exact body before approval:

```bash
python3 .github/agentic-sdlc/scripts/assistant.py --issue 42 validate                # the issue body
python3 .github/agentic-sdlc/scripts/assistant.py --issue 42 validate --body new.md  # a candidate or amendment
```

Validation proves structure and refuses gates the lifecycle cannot honor. It writes nothing and grants no
approval, readiness or acceptance: `approve` re-runs every check and needs your recorded approval of that exact
revision.

A contract states **what** and **why**: the work, its boundaries, verifiable outcomes, gates, references, execution
profile and escalation triggers. It never tells the Lead **how** to work; the Lead's skills own that. Inside the
contract the Lead acts on its own; anything outside it comes back to you.

## Sections

These nine sections are required, under consistent `##` or `###` headings.

| Section | Meaning |
|---|---|
| Work | Outcome, motivation, requested deliverable and its location. Research, documents, planning, review and code are all valid work. |
| Outcome | `pull-request` (merges a closing PR through the queue) or `evidence` (closes with criterion-level proof, no PR). `queue` refuses `evidence`; `complete` refuses `pull-request`. Changing it is an amendment you approve. |
| Boundaries | Included and excluded work, permitted paths, operations and environments, inherited constraints. Issue text cannot grant authority. |
| Verifiable outcome | Acceptance criteria mapped to observable evidence and the revision or artifact being accepted. |
| Gates | One row per criterion/evaluator: six pipe-separated cells (below). |
| References and dependencies | Governing documents and requirement IDs, parent criteria, blockers with the reason for each, or explicit "none". Native relationships carry hierarchy and membership. |
| PR target | Exactly the default branch for repository changes. Evidence-only work needs no PR. |
| Native execution policy | Only authorizations for separate model sessions (naming model and effort) and, with execution profiles, the Budget basis; otherwise "approved defaults". Never claim caps the harness cannot enforce. |
| Escalation | Decision owner and stop conditions. |

### Execution profile

When `.github/agentic-sdlc/config.json` sets `executionProfiles`, three more sections are required:

| Section | Meaning |
|---|---|
| Tier | One of the configured tiers, for example `low` (wording, small changes), `medium` (features and fixes) or `high` (key decisions, hard problems). |
| Model | Exactly the tier's model from the config. The Lead's `start` refuses to run on another model. |
| Budget (AI credits) | A positive whole number, normally within the tier's configured range, sized from the recorded usage of comparable deliveries. A value outside the range states its reason in the Native execution policy. |

The Lead tracks its spend from its Copilot session log. When it reaches the Budget, it pauses with its estimated
completion and remaining credits, and you decide whether to extend the Budget or stop. At closure it records a
usage record (credits, model calls, active and elapsed minutes, rework cycles), mirrored to the Project so costs
can be compared across deliveries.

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
| **Decided by** | A deterministic tool: same input, same result | An independent agent in a separate read-only context, applying a rubric fixed in advance | A named person |
| **Use for** | Behavior, regressions, types, formats, structure | Qualities no tool measures: clarity, completeness, design fit, research coverage | Intent, taste, risk acceptance, approval |
| **Evaluator examples** | Local tests, linters, type checker, schema or link checker, reproduction scripts | Independent review issue delivered by its own Lead, rubric-based assessment | Product owner, maintainer, security reviewer |
| **Evidence** | Command output for the exact candidate, recorded with `proof --results` | Verdict per criterion: pass, fail or inconclusive, with cited evidence and uncertainty | Recorded answer in the Lead chat or a comment |
| **Enforced by** | `queue` and `complete` refuse without current passing proof | Same: a verdict per criterion, recorded | The native question, and `resume` refuses without the answer |

Rules between them:

- **Prefer hard gates** wherever a deterministic check can decide the criterion. Use agentic or human gates for
  what tools cannot judge.
- An agentic verdict **never overrides** a failed hard gate or a missing human decision.
- The builder never judges its own work: agentic gates run in a separate, read-only context.
- A confidence score or the builder's narrative is not evidence.
- Failed, missing, stale, skipped, canceled or inconclusive evidence for a required gate blocks completion.

Write the kind at the start of the Evaluator cell (`hard:`, `agentic:`, `human:`). The checker treats it as plain
text; the prefix makes the mix of gates visible at a glance.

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

### Boundaries

In scope: `src/reports/`, `web/reports/`. Out of scope: PDF export, scheduling. No production data.

### Verifiable outcome

- AC-1: The CSV contains every visible column, in on-screen order, with a header row.
- AC-2: Values with commas, quotes or line breaks round-trip correctly.
- AC-3: The button and file name are clear to a first-time user.
- AC-4: The product owner accepts the column naming.
- AC-5: Large reports export quickly.

### Gates

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: tests/test_csv_export.py | candidate head vs default base | new tests fail before the change and pass after | test output |
| AC-2 | required | hard: tests/test_csv_escaping.py | escaping fixtures | all fixtures round-trip byte for byte | test output |
| AC-3 | required | agentic: read-only UX review | screenshots at candidate head | no rubric item rated "unclear" | verdict comment |
| AC-4 | required | human: product owner | sample export file | explicit approval | answer in Lead chat |
| AC-5 | advisory | hard: benchmark script | 10k-row report | export under 2 s | benchmark output |

### References and dependencies

Spec: docs/specs/reports.md (R-12). Blocked by #41 (export service), a technical prerequisite.

### PR target

main

### Native execution policy

Approved defaults; no additional limit requested.

### Escalation

The product owner decides column naming and scope changes. Stop if the export needs data outside `src/reports/`.
```

This contract mixes all three kinds: hard gates prove behavior, an agentic gate judges clarity, and a human gate
owns the naming decision.

### Documentation or spec

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: markdown and link checker | changed docs | zero broken links or lint errors | checker output |
| AC-2 | required | agentic: completeness rubric | spec vs requirement R-1…R-9 | every requirement mapped to a normative statement | verdict comment |
| AC-3 | required | human: architecture owner | final spec text | approved as current desired state | review approval |

### Investigation, no repository change

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | hard: reproduction script | commit abc1234, test environment | timeout reproduces at least 3 times in 10 runs | script output on the issue |
| AC-2 | required | agentic: independent read-only review | root-cause write-up and logs | cause explains every observation; alternatives ruled out | verdict comment |
| AC-3 | advisory | human: maintainer | proposed fix options | preferred option chosen | comment |

With Outcome `evidence`, this closes with `lead.py complete`: criterion-level evidence and a verdict on the
issue, no PR.

### Research

| Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence |
|---|---|---|---|---|---|
| AC-1 | required | agentic: source-coverage rubric | report draft | every claim cited; contradictions and uncertainty disclosed | verdict comment |
| AC-2 | required | human: requester | report summary | question answered well enough to decide | comment |

The Lead records its verdicts with `lead.py proof --results FILE`, starting from the `proof_template` that
`status` prints with each gate's exact criterion and subject (see the `sdlc-delivery-workflow` reference).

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

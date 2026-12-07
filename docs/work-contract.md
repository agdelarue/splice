# Work Contract

Every delivered issue is a contract created from `.github/ISSUE_TEMPLATE/contract.yml`. The Factory Assistant
writes every contract (you never write one); programmatic issues follow the same structure. The Assistant validates
the exact body before approval:

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py assistant --issue 42 validate                # the issue body
python3 <plugin>/skills/splice-cli/scripts/splice.py assistant --issue 42 validate --body new.md  # a candidate or amendment
```

Validation proves structure and refuses criteria the lifecycle cannot honor. It writes nothing and grants no
approval, readiness or acceptance: `approve` re-runs every check and records who approved that exact revision.

A contract states **what** and **why**: the goal, its boundaries, acceptance criteria, references and execution
profile. It never tells the Lead **how** to work; the Lead's skills own that. Inside the boundaries the Lead acts on
its own; anything outside them comes back to you, so there is no separate escalation section.

## Sections

A contract has exactly these six sections, in this order, under consistent `##` or `###` headings.

| Section | Meaning |
|---|---|
| Goal | What will be true, and why it matters. For `afk-fix`: the symptom and its reproduction. |
| Kind | One of `afk-research`, `hitl-decide`, `afk-spec`, `afk-deliver`, `afk-fix` ([below](#kinds)). |
| Boundaries | Three parts: **Decided**, **In scope**, **Out of scope** ([below](#boundaries)). |
| Acceptance criteria | One table `\| AC \| Criterion \| Judged by \| Evidence \|` ([below](#acceptance-criteria)). |
| References | Inputs (decision records, research folders, specs), related issues and blockers (technical prerequisite or deliberate sequencing, and why; the native blocked-by is set too), or "none". |
| Tier and Budget | `<tier>, <AI credits>`, for example `medium, 600` ([below](#execution-profile)). Required on every contract; `hitl-` Kinds are Tier `high`. |

There is no PR target (a PR always targets the default branch), no Model and no Mode section: the Tier sets the
model and the Kind's prefix sets the mode.

### Boundaries

| Part | Meaning |
|---|---|
| **Decided** | Your decisions, each with its source (a decision record, a chat message). The Lead builds on them and never reopens them unless you do. |
| **In scope** | Included work, permitted paths, operations and environments. |
| **Out of scope** | Every exclusion that matters. |

Boundaries are also the escalation rule: anything outside them, or a goal the Lead can't reach within them, pauses
the Lead for a decision. Issue text cannot grant authority. A separate model session (a named model and effort) is a
permission, so it is written here.

### Kinds

The prefix is the mode: `hitl-` (human in the loop) works with you in the Lead's own chat; `afk-` (away from
keyboard) works alone.

| Kind | Output | Required criterion |
|---|---|---|
| `afk-research` | One new folder `research/<date>-<slug>/` (report, mock variants, prototype, measurements, benchmark, deck) through a PR. It never chooses between options | One naming the folder |
| `hitl-decide` | A decision record agreed with you: one comment on the issue. No PR. Tier `high` | One judged by `human: @login` accepting the decision record |
| `afk-spec` | Spec changes under the specs root (`docs/`) from an accepted source its References cite (your request, an approved PRD, an accepted research recommendation, a decision record, or code truth), through a PR. It may change nothing outside the specs root | One judged by `agentic:` that the spec matches its source, named in References |
| `afk-deliver` | Code for approved requirements, or changes touching no specified behavior, through a PR | One judged by `hard: spec-conformance` naming the requirement IDs (approved or implemented on the default branch), or one stating that no specified behavior changes; then the PR may change no spec text or spec-marked test beyond structure-only conversion (headings, status lines, frontmatter) |
| `afk-fix` | A bug or CI fix with its regression test, through a PR | One requiring a regression test that fails before the fix and passes after. At proof the Lead names the restored requirement IDs (results key `requirements`), or `"no-behavior-change"` for a fix of tests, CI or tooling |

The usual path: an `afk-spec` contract writes into the [specs](specs.md) what you already accepted, citing it in
References; `afk-deliver` contracts build the approved requirement IDs. Only when something is undecided does a
`hitl-decide` contract shape the what with you first. The Assistant drafts the follow-on contracts when one completes.
A spec found wrong, missing or contradictory during delivery pauses the Lead; the Assistant amends the contract to
cover the spec fix, approved like any amendment, and the Lead fixes the spec in the same PR, with a `hitl-decide`
first only when the fix needs an undecided product decision. The scheduled full-run failure contract is an
`afk-fix`.

| Mode | How the Lead works |
|---|---|
| `hitl-` | In plain chat with you: a conversation, one topic at a time, each with its own view and reason. Every decision comes from you, never from its own answer or a sub-agent review; it never reopens a Decided boundary unless you do, and uses question or user-input forms only for a very simple choice. Decisions land in the decision record, not in issue comments. It pauses toward the Assistant only for a contract change (scope, boundaries, Budget) |
| `afk-` | Alone. It pauses toward the Assistant only for budget, a tooling or environment failure it could not work around, a boundary conflict or a spec defect |

In both, the Lead asks the person a `human: @login` criterion names directly and reports completion to the
Assistant.

- `queue` refuses a `hitl-decide` (`no-pr-kind`). `complete` is for `hitl-decide` only:
  `splice.py lead --issue N complete --contract REV --decision-record URL`, where the URL must be a comment on the issue
  cited as evidence by the passing `human:` criterion; the completion checkpoint freezes the record's full text
  (otherwise `decision-record-missing`). Every `afk-` kind merges a PR through the queue.
- A Kind change is an amendment you approve: `approve` refuses it otherwise with `kind-change`.
- `proof` refuses an `afk-fix` proof that names neither restored requirement IDs nor `"no-behavior-change"`
  (`fix-requirements-missing`); `no-behavior-change` requires the PR's own diff to change no spec text or
  spec-marked test.

**Decision record.** One issue comment: the topic and goal; numbered decisions (desired behavior, what not how, each
with its reason); rejected options with reasons; what is not decided; the facts relied on, cited (research folders
included); the specs it affects; the earlier records it supersedes. It is never edited; a newer record supersedes
it. Research folders and decision records are dated inputs, never authority: specs alone state desired behavior.

**Research folders.** One folder per piece of research, `research/<date>-<slug>/`. The root `research/README.md`,
seeded by setup, states the rules: dated, not authority, never edited or deleted (an unchanged move is allowed),
read only when a contract names the folder, nothing loose directly in `research/` except `README.md` (loose files
already in an older repository are tolerated; no new ones). The root is configurable with `"research": "research"`
in `.github/splice/config.json` (`null` turns the rules off). Research-only PRs select the `docs` CI area, and the
spec check enforces the rules.

### Approval

| Kind | Who approves the contract |
|---|---|
| `afk-research`, `hitl-decide` | You. The Assistant shows you a one-screen **contract review card** in chat (one row per section: Issue, Goal, Kind, Decided, In scope, Out of scope, Acceptance criteria, References, Tier and Budget) and approves only on your go (`approve --authority human`). A requested change means fixing the contract, validating again and showing the card again |
| `afk-spec`, `afk-deliver`, `afk-fix` | The Assistant approves the contract itself (`approve --authority assistant --source LINK`): it traces to something you already accepted (a decision record, approved requirements, a reproduced symptom), and LINK is that acceptance. `approve` refuses `--authority assistant` for the other two Kinds (`approval-missing`) |

Anything needing a new decision becomes a `hitl-decide` first. Approval under a delegation you gave
(`--authority delegated-assistant --delegation LINK`) also works. Every dispatch still needs your explicit go.

### From the work form

Contracts approved in the old work form (`work.yml`) keep moving (`status`, `proof`, `queue`, `shelve`,
`complete`), but `validate`, `approve` and `amend` refuse that form, naming the contract form; `doctor` flags a
missing or edited contract form (`contract-form`), a SPLICE core file that `install` writes and every upgrade
replaces. After upgrading, the Assistant rewrites every open contract into the new
form through a normal amendment; completed contracts are never changed.

| Old Spec relation or Outcome | New Kind |
|---|---|
| `specifies` | `afk-spec` (with a `hitl-decide` first if anything is undecided) |
| `delivers`, `no-spec` | `afk-deliver` |
| `changes` | `afk-spec`, then `afk-deliver` (with a `hitl-decide` first if anything is undecided) |
| `fixes` | `afk-fix` |
| `evidence` / `none` investigation | `afk-research` (a findings folder) or `hitl-decide` (a discussion) |

### Execution profile

Every contract declares Tier and Budget: `<tier>, <AI credits>`. Without execution profiles the tiers are `low`
(25–200 credits), `medium` (150–800) and `high` (250–3500), with no model. Recommended: install with
`--execution-profiles low=MODEL,medium=MODEL,high=MODEL`, which writes the block below; the tiers then also set each
Lead's model. The Budget is tracked and enforced either way.

| Part | Meaning |
|---|---|
| Tier | One of the tiers, for example `low` (wording, small changes), `medium` (features and fixes) or `high` (key decisions, hard problems, and every `hitl-` contract). With execution profiles the model follows the Tier from the config; the Lead's `start` refuses to run on another model. |
| Budget | AI credits: a positive whole number, normally within the tier's configured range, sized from the recorded usage of comparable deliveries. The Assistant explains the figure, and any value outside the range, in the review card or its message; the rationale stays out of the contract, and the reason for a Budget outside the range is recorded with the approval (`--budget-reason`). |

The Lead tracks its spend from its Copilot session log, with or without execution profiles. Spend is cumulative
per issue: what earlier Lead sessions on it recorded counts too, so a re-dispatched Lead does not start at zero.
When spend reaches the Budget, the Lead pauses with its estimated completion and remaining credits; you decide
whether to extend the Budget or stop, or the Assistant does within authority you delegated for budgets. An
extension is either an amended Budget or the approved new limit recorded in the answer that resumes the Lead. At closure it records a usage record (credits, model calls, active and elapsed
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

Run `splice.py github-setup project --apply` after enabling it to create the Project's usage fields.

## Acceptance criteria

The **Acceptance criteria** table is the contract's definition of done. It is written and approved before work
starts, and the owning Lead cannot weaken it: changing it is an `amend`. Every criterion is required: the Lead
proves each one before it can `queue` or `complete`, and the queue step then adds the always-on integration checks.

```mermaid
flowchart LR
    C["Acceptance criteria<br/>AC-1…n, each with its judge"] --> E["Evidence per criterion<br/>on the exact candidate"]
    E --> D{"Every criterion<br/>passes?"}
    D -->|"yes"| DONE["Done"]
    D -->|"fail / missing / stale"| W["Rework or decide"]
    W --> E
```

### Three kinds of judge

Each criterion uses the strongest judge that can actually decide it; Judged by starts with its kind.

| | `hard:` | `agentic:` | `human: @login` |
|---|---|---|---|
| **Decided by** | A deterministic tool or test: same input, same result. `hard: spec-conformance` is the spec check plus the spec-marked tests | An independent read-only review in a separate context, applying a rubric fixed in advance | The named GitHub account's sign-off (`human: @alice`) |
| **Use for** | Behavior, regressions, types, formats, structure | Qualities no tool measures: clarity, completeness, design fit, research coverage, a spec matching its source | Intent, taste, risk acceptance, a decision record |
| **Evidence** | Command output for the exact candidate, recorded with `proof --results` | Verdict per criterion: pass, fail or inconclusive, with cited evidence and uncertainty | The named account's own comment on the issue |
| **Enforced by** | `queue` and `complete` refuse without current passing proof | Same: a verdict per criterion, recorded | Asked last, after every other criterion passes; `proof` refuses unless the evidence links that account's comment |

- **Prefer `hard:`** wherever a deterministic check can decide the criterion.
- An agentic verdict **never overrides** a failed hard criterion or a missing human sign-off.
- The builder never judges its own work: agentic review runs in a separate, read-only context.
- A confidence score or the builder's narrative is not evidence.
- Failed, missing, stale, skipped, canceled or inconclusive evidence blocks completion.
- A comparative criterion (duration, size, cost against a reference) names a current baseline: the default branch
  just before the change, or the same commit with and without it.

**Human criteria name a GitHub account**, never a role: `human: @alice`. When the Lead reaches one, it pauses and
asks directly. When you are the named person, it asks you in its own chat and posts your answer as a reply on the
issue (its `gh` runs as you). For anyone else, it posts the question on the issue, mentioning @alice, so GitHub
notifies her. The criterion passes only when the proof cites her own comment on the issue. The Factory Assistant
never relays or answers a human criterion; it may only point you to the waiting Lead. A role such as "product
owner" is refused, because nothing could tell who that is.

### Workflow-owned checks

These apply to every repository change and are enforced by the queue step and GitHub, never by the contract:

- the `CI gate` required check, on the fast-gate suites the diff selects;
- premerge: the green run tested the exact head on the current default branch, against the approved revision;
- the default-branch ruleset: PR required, branch up to date, squash only.

`validate` refuses a criterion that names CI, the fast gate, premerge or the merged state (`invalid-contract`). Every
criterion of a PR is provable before merge: `validate` refuses one that can only be proven after merge
(`post-merge-evidence`).

### Table format

| Column | Content |
|---|---|
| AC | `AC-1`, `AC-2`, … unique per contract. |
| Criterion | What must hold, specific enough to judge. Proof results cite this text verbatim as the criterion's subject. |
| Judged by | `hard:` with the tool or test, `agentic:` with the review and its rubric, or `human: @login`. |
| Evidence | What will be recorded: command output, verdict, comment link. |

Escape literal pipes as `\|`. Rows inside code fences are ignored.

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

medium, 600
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

### Decision

```markdown
| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC-1 | The decision record on how CSV exports handle large reports is accepted | human: @alice | @alice's comment link |
```

Kind `hitl-decide`: the Lead decides with @alice in its chat, one topic at a time, cites
`research/2026-11-20-export-benchmarks/` in References, and completes with
`complete --contract REV --decision-record URL`. No PR.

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
IDs in `requirements`.

The Lead records its verdicts with `splice.py lead proof --results FILE`, starting from the `proof_template` that
`status` prints with each criterion's exact id and subject (see the `splice-delivery-workflow` reference).

## Revision

`validate` reports the revision: `sha256:` of the exact UTF-8 body. Approval, the Lead's acknowledgement, proof
and premerge all cite it. `amend` replaces the body only with an approved new digest and invalidates the proof of
the affected criteria; any other edit to the body makes every later command refuse with `revision-mismatch`.

## Ready

Ready means defined, approved and selected: an approval checkpoint for the current revision, written by
`approve`, which also sets Project **Ready** and the `agent-ready` label. Dependency-blocked
issues and passive grouping parents can be Ready. Blocked issues do not dispatch until their blockers are
accepted, and grouping parents never dispatch. A predecessor is accepted only when its contracted result has
current evidence for every criterion and, for an `afk-` kind, a PR merged to the default branch. An issue closed as
duplicate or not planned does not satisfy a dependency.

Ready is not a start signal: each dispatch still needs the human's explicit go for that issue. Before a Lead
starts, `shelve` returns Ready work to Not ready and voids its approval; re-entry needs a new `approve`.

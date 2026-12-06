# Specs

Intent has a home ([principle 8](principles.md#8-intent-has-a-home)): the repository's constitution and specs state
the **current desired behavior**; code is implementation evidence; issues and pull requests own execution. SPLICE
ships the convention (the `splice-spec-authoring` skill), seeds the indexes, and checks every change with
`splice_specs.py` in CI and in each Lead's proof.

| Document | Owns | Location |
|---|---|---|
| Constitution | What the product is, who it serves, its principles and non-goals | `docs/constitution.md` |
| Product spec | Observable behavior: what a user sees, does and gets | `docs/product-specs/<domain>/` |
| Technical spec | Contracts, data and invariants that realize product requirements | `docs/technical-specs/<domain>/` |
| Index | One line per child document or domain index, from `docs/README.md` down | `README.md` in each directory |

The test between the two kinds: **if the implementation could change without anything a user observes changing,
the content is technical.** A technical spec lists the product requirement IDs it implements.

Specs describe the desired state only, compactly: no document status, history, release labels, issue references,
coverage tables or links into code. Decisions update the spec they change; there are no decision logs.

## Format

Every spec document starts with exactly five frontmatter keys:

```markdown
---
type: product-spec            # product-spec, technical-spec or index
domain: reports               # lowercase kebab-case; cross-domain documents use the root domain
summary: "One sentence that indexes copy verbatim."
implements: []                # technical specs only: the product requirement IDs they realize
depends_on: []                # other documents under docs/, as repository-relative paths
---
```

Documents directly under `docs/` (the constitution, the root index, a roadmap) and the two tree indexes use the
**root domain**, by default the repository name; a document under a domain directory uses that domain.

A **feature** is a level-two section with a status line directly below its heading. It is the unit one issue
delivers.

| Status | Meaning |
|---|---|
| `proposed` | Draft: not yet approved intent |
| `approved` | Desired state, not built yet |
| `implemented` | Built; each requirement is marked on a test that proves it |

Requirements follow the [OpenSpec](https://github.com/Fission-AI/OpenSpec) style: a stable ID heading, one
normative sentence using the RFC 2119 keyword **SHALL** (`SHALL NOT` prohibits) in an
[EARS](https://alistairmavin.com/ears/) form, and at least one named scenario in Given/When/Then form.

```markdown
## CSV export
Status: approved

### REPORT-EXPORT-1: Column order

WHEN the user exports a report as CSV, the system SHALL write the visible columns in on-screen order.

#### Scenario: reordered columns

Given a report whose columns the user reordered,
When the user exports it as CSV,
Then the file's header row lists the columns in that order.

### REPORT-EXPORT-2: Escaped values

IF a value contains a comma, a quote or a line break, THEN the system SHALL quote it so that it reads back unchanged.

#### Scenario: value with a comma

Given a cell containing "Smith, Jane",
When the user exports the report as CSV,
Then reading the file back yields "Smith, Jane" in that cell.
```

| EARS form | Sentence |
|---|---|
| Ubiquitous | `The system SHALL ...` |
| Event | `WHEN <trigger>, the system SHALL ...` |
| State | `WHILE <state>, the system SHALL ...` |
| Unwanted behavior | `IF <condition>, THEN the system SHALL ...` |
| Optional feature | `WHERE <feature is included>, the system SHALL ...` |

Each requirement states exactly one testable behavior; IDs are never reused.

## Test markers

A test proves a requirement by naming its ID:

- Python: `@pytest.mark.spec("REPORT-EXPORT-1")` on a test function or class, with literal IDs. Register the
  marker in your pytest configuration (`markers = ["spec(*ids): requirement IDs this test proves"]`).
- JavaScript and TypeScript (Vitest, Jest, Playwright): `[spec:REPORT-EXPORT-1]` literally in the test or
  `describe` title.

A delivered requirement is proven when each of its scenarios has a passing marked test: requirement → named
scenario → passing test. Markers on comments, fixtures or strings do not count.

## The spec check

```bash
python3 .github/splice/scripts/splice_specs.py                       # against origin/<default branch>
python3 .github/splice/scripts/splice_specs.py --contract issue.md   # also against a work contract
```

It checks frontmatter, statuses, requirement and scenario form, ID uniqueness, `implements` and `depends_on`
targets, links (labels match the target's H1, anchors resolve, no links into code) and index coverage. Against the
baseline it also checks conformance: a feature that becomes or changes while `implemented` needs a marked test for
each requirement, and a changed implemented feature needs updated tests. It prints the feature counts, the
**implemented, unproven** backlog and the legacy documents, and exits 1 on any error.

In CI the PR fast gate runs it as the `specs` suite (job `Spec check`) whenever `docs/` changes, and with every
change outside a mapped area, which includes spec-marked tests (see [CI](ci.md#configuring-suites)). With
`--contract`, it also checks the change against the contract's Spec relation; Leads include that run in their proof.

## Specs and contracts

Every work contract declares an Outcome and a **Spec relation**, with that relation's payload (see
[Work Contract](work-contract.md#spec-relation)):

| Spec relation | The PR | Needs |
|---|---|---|
| `specifies` | Writes or changes spec text only, features `proposed` or `approved` | A required `human: @login` gate naming every referenced feature; Tier `high` with execution profiles |
| `delivers` | Builds approved requirements and flips their features to `implemented` | Requirement IDs approved on the default branch; a required `hard: spec-conformance` gate naming them |
| `changes` | Lands an approved spec delta and its code together | The exact delta and every requirement ID in its features |
| `fixes` | Restores behavior an approved requirement already states | At proof, the restored IDs, each marked on a regression test in the fix |
| `no-spec` | Changes no specified behavior | A reason from a closed list; no spec or spec-marked test changes |

Specs are approved and merged before implementation (`specifies`, then `delivers`), unless a `changes` contract
carries the approved delta. A spec found wrong or missing pauses the Lead; only an approved amendment changes it.
Spec work is `HITL`: you shape the spec with its Lead directly in its chat, and sign it off there. Once it merges,
the Factory Assistant drafts the `AFK` `delivers` contracts for its requirements. The Assistant never answers a
`specifies` human gate itself.

## Adopting specs

The convention fits new projects best: write the constitution with the Factory Assistant, then specify features
before delivering them. Setup seeds `docs/README.md`, `docs/product-specs/README.md` and
`docs/technical-specs/README.md` when they are absent; the constitution is yours to write.

On an existing project, adopt it as you go: **touch it, convert it.**

- A document under the spec trees, or the root index or constitution, that lacks the schema is **legacy**. The check
  lists it and never fails it, or its features for missing markers, while it is unchanged.
- A change to a legacy document converts it: frontmatter, status lines, and requirements in the format above for
  every feature the change adds or semantically changes. Converting existing wording verbatim needs no new tests;
  a `no-spec` contract with reason `structure-only` may add only frontmatter, headings and status lines.
- New specs follow the templates from the start. While `docs/README.md` is legacy, index coverage is not checked;
  converting it (setup flags it) makes every spec reachable from the root index.
- Other Markdown under `docs/` (guides, notes, site pages) is outside the spec system unless its frontmatter
  declares a `type`.

## Configuration

`.github/splice/config.json`:

```json
"specs": {"root": "docs", "domain": "my-app"}
```

`root` moves the whole tree (constitution, indexes, both spec trees); `domain` is the root domain, defaulting to
the repository name in kebab-case.

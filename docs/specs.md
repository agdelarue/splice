# Specs

Intent has a home ([principle 8](principles.md#8-intent-has-a-home)): the repository's constitution and specs are
the single source of the **current desired behavior**; code is implementation evidence; issues and pull requests own
execution; research folders and decision records are dated inputs, never authority. SPLICE
ships the convention (the `splice-spec-authoring` skill), seeds the indexes, and checks every change with
`splice.py specs` in CI and in each Lead's proof.

| Document | Owns | Location |
|---|---|---|
| Constitution | What the product is, who it serves, its principles and non-goals | `docs/constitution.md` |
| Product spec | Observable behavior: what a user sees, does and gets | `docs/product-specs/<domain>/` |
| Technical spec | Contracts, data and invariants that realize product requirements | `docs/technical-specs/<domain>/` |
| Index | One line per child document or domain index, from `docs/README.md` down | `README.md` in each directory |

The test between the two kinds: **if the implementation could change without anything a user observes changing,
the content is technical.** A technical spec lists the product requirement IDs it implements.

Specs describe the desired state only, compactly: no document status, history, release labels, issue references,
coverage tables or links into code. A decision lives in its decision record only until an `afk-spec` contract
writes it into the spec it changes; there are no decision logs.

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
| `implemented` | Built; its requirements may stay unproven only while it is unchanged, listed by the [spec check](#the-spec-check) as the **implemented, unproven** backlog |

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
python3 <plugin>/skills/splice-cli/scripts/splice.py specs                       # against origin/<default branch>
python3 <plugin>/skills/splice-cli/scripts/splice.py specs --contract issue.md   # also against a contract
```

It checks frontmatter, statuses, requirement and scenario form, ID uniqueness, `implements` and `depends_on`
targets, links (labels match the target's H1, anchors resolve, no links into code), index coverage and the
[research folder](#research) rules. Against the
baseline it also checks conformance: a feature that becomes or changes while `implemented` needs a marked test for
each requirement, and a changed implemented feature needs updated tests. It prints the feature counts, the
**implemented, unproven** backlog and the legacy documents, and exits 1 on any error.

In CI the PR fast gate runs it as the `specs` suite (job `Spec check`) whenever `docs/` changes, and with every
change outside a mapped area, which includes spec-marked tests (see [CI](ci.md#configuring-suites)). With
`--contract`, it also checks the change against the contract's Kind; Leads include that run in their proof.

## Specs and contracts

A behavior change goes `afk-spec` → `afk-deliver`, the `afk-spec` citing its accepted source in References (the
human's request, an approved PRD, an accepted research recommendation); only something undecided goes `hitl-decide`
first (see [Work Contract](work-contract.md#kinds)):

| Kind | What it does to the specs | Required criterion |
|---|---|---|
| `hitl-decide` | Nothing yet: you and its Lead agree a decision record on the issue (desired behavior, what not how) | `human: @login` accepting the decision record |
| `afk-spec` | Writes its accepted source (or code truth) into the specs; changes nothing outside the specs root | `agentic:`: the spec matches its source, named in References |
| `afk-deliver` | Builds approved requirements and flips their features to `implemented`, or changes no specified behavior | `hard: spec-conformance` naming the requirement IDs, or a criterion stating that no specified behavior changes |
| `afk-fix` | Restores behavior a requirement already states | A regression test that fails before and passes after; at proof, the restored IDs or `"no-behavior-change"` |
| `afk-research` | Nothing: one research folder, never authority | One naming the folder |

The content of a spec is decided by you, in its accepted source; the `afk-spec` contract's agentic criterion checks
that the spec matches it. A spec found wrong or missing pauses the Lead, and the Assistant files a `hitl-decide`
contract the work waits on. The Assistant never answers a `human:` criterion itself. The spec check runs in each
Lead's proof and in CI, so specs and code cannot drift apart unnoticed.

## Research

One folder per piece of research, `research/<date>-<slug>/`: a report, mock variants, a prototype, measurements, a
benchmark or a deck, delivered by an `afk-research` contract. The root `research/README.md`, seeded by setup, states
the rules, which the spec check enforces:

- Folders are dated and are not authority: specs alone state desired behavior.
- A folder is never edited or deleted; an unchanged move is allowed.
- A folder is read only when a contract names it.
- Nothing lies loose directly in `research/` except `README.md`. Loose files already in an older repository are
  tolerated; no new ones.

Research-only PRs select the `docs` CI area (no suites).

## Adopting specs

The convention fits new projects best: write the constitution with the Factory Assistant, then specify features
before delivering them. Setup seeds `docs/README.md`, `docs/product-specs/README.md` and
`docs/technical-specs/README.md` when they are absent; the constitution is yours to write.

On an existing project, adopt it as you go: **touch it, convert it.** Specs are converted chunk by chunk, the
first time a change touches them.

- A document under the spec trees, or the root index or constitution, that lacks the schema is **legacy**. The check
  lists it and never fails it, or its features for missing markers, while it is unchanged.
- A change to a legacy document converts it: frontmatter, status lines, and requirements in the format above for
  every feature the change adds or semantically changes. Converting existing wording verbatim needs no new tests;
  an `afk-deliver` contract stating that no specified behavior changes may add only frontmatter, headings and
  status lines.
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

```json
"research": "research"
```

`research` is the research root; `null` turns the research rules off.

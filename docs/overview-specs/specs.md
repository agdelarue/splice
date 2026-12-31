---
type: overview-spec
summary: "How a repository states its desired behavior in a constitution, product, technical and overview specs, proven by spec-marked tests."
covers: ["docs/product-specs/factory/specs-and-research.md", "docs/technical-specs/factory/spec-check.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md"]
---

# Specs

This page uses the installed 0.39.0 format. [From idea to design](idea-to-design.md#feature-status) describes
the 0.40.0 move from overview to design specs. Drafts cannot become approved by changing the format.
Specifying a board uses Current thinking and every linked design at the reviewed revision.
Changing the design requires a corrected, rechecked and reviewed source and an approved amendment.

Intent has a home ([SPLICE constitution](../constitution.md#5-core-beliefs)): the repository's constitution and specs are
the single source of the **current desired behavior**; code is implementation evidence; issues and pull requests own
execution; research folders and decision records are dated inputs, never authority. SPLICE ships the convention (the
`splice-spec-authoring` skill), seeds the indexes, and checks every change with `splice.py specs` in CI and in each
Lead's proof. This page shows how to write and adopt specs; the rules are in
[Specs and research](../product-specs/factory/specs-and-research.md) and [Spec check](../technical-specs/factory/spec-check.md).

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

Every product spec, technical spec and index starts with five frontmatter keys:

```markdown
---
type: product-spec            # product-spec, technical-spec or index
domain: reports               # lowercase kebab-case; cross-domain documents use the root domain
summary: "One sentence that indexes copy verbatim."
implements: []                # technical specs only: the product requirement IDs they realize
depends_on: []                # other documents under docs/, as repository-relative paths
---
```

Overview pages instead require `type: overview-spec`, a one-line `summary` and `covers` (the repository-relative
paths of the product and technical spec documents they describe). Their body is freeform, including slides.
Only overview pages may add the optional `marp: true` to enable Marp preview; every other extra key or `marp`
value is an error. Product specs, technical specs and indexes still accept only the five keys above.

A **feature** is a level-two section with a status line below its heading (`proposed`, `approved` or
`implemented`); it is the unit one issue delivers. Requirements take a stable ID heading,
one normative sentence using the uppercase keyword shown below in an EARS form, and at least one named Given/When/Then scenario. A feature looks like
this:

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

```text
Ubiquitous          The system SHALL ...
Event               WHEN <trigger>, the system SHALL ...
State               WHILE <state>, the system SHALL ...
Unwanted behavior   IF <condition>, THEN the system SHALL ...
Optional feature    WHERE <feature is included>, the system SHALL ...
```

Each requirement states one testable behavior, and IDs are never reused. Every format rule the check enforces is in
[Spec check](../technical-specs/factory/spec-check.md#documents), followed there by features and requirements.

## Test markers

A test proves a requirement by naming its ID:

- Python: `@pytest.mark.spec("REPORT-EXPORT-1")` on a test function or class. Register the marker in your pytest
  configuration (`markers = ["spec(*ids): requirement IDs this test proves"]`).
- JavaScript and TypeScript (Vitest, Jest, Playwright): `[spec:REPORT-EXPORT-1]` in the test or `describe` title.

A delivered requirement is proven when each of its scenarios has a passing marked test: requirement → named
scenario → passing test. What counts as a marker and when a feature needs tests are in
[Specs and research](../product-specs/factory/specs-and-research.md#test-markers-and-conformance).

## The spec check

The Lead, and the PR fast gate's `specs` suite, run it:

```bash
python3 .github/skills/splice-cli/scripts/splice.py specs                       # against origin/<default branch>
python3 .github/skills/splice-cli/scripts/splice.py specs --contract issue.md   # also against a contract
```

It checks the documents, their links and indexes, the research folders and, against the default branch, that
implemented features keep their marked tests. It prints the feature counts, the **implemented, unproven** backlog,
the **changed implemented features** whose proof needs a review verdict and the legacy documents, and fails on any error. With `--contract` it also checks the change against the contract's
Kind. See [Specs and research](../product-specs/factory/specs-and-research.md#the-spec-check-in-proof-and-ci) and the
[test plan](ci.md#test-plan).

## Specs and contracts

A redesign or new feature goes `afk-spec` → `afk-deliver`, the `afk-spec` citing its accepted source in References (your
request, an approved PRD, an accepted research recommendation); only something undecided goes `hitl-decide` first,
unless you shape the spec text yourself with a Lead in a `hitl-spec` (see [Work Contract](work-contract.md#kinds)).
Something broken needing a narrow fix or small, decided behavior correction can instead use one `afk-fix`, including
the requirements it adds:

| Kind | What it does to the specs |
|---|---|
| `hitl-decide` | Nothing yet: you and its Lead agree a decision record on the issue (desired behavior, what not how) |
| `hitl-spec` | Writes the specs as you shape them live in its Lead's chat; new features end `approved` (changed implemented features follow their review verdict, below), and you accept the final spec diff before it merges |
| `afk-spec` | Writes its accepted source (or code truth) into the specs; changes nothing outside the specs root |
| `afk-deliver` | Builds approved requirements and flips their features to `implemented`, or changes no specified behavior |
| `afk-fix` | Proves requirements it restores or adds for a narrow fix or small behavior correction in the same PR |
| `afk-research` | Nothing: one research folder, never authority |

At proof, an `afk-fix` names its restored or pull-request-added requirement IDs in `requirements`, mapping every
named scenario to a passing spec-marked test added or changed by the fix. Restored requirements are approved or
implemented on the default branch; added requirements need not already exist there. A marker without a passing
scenario run is not proof.

A change to the text of an `implemented` feature, in any Kind, is decided per feature at proof by an independent
read-only review comparing the new text with the code and its marked tests. If the text still mirrors the code
(`mirrors`), the feature stays `implemented` with its tests untouched; if it describes different behavior
(`differs`), it must not be `implemented`, and its code follows in a delivery. The spec check lists these features
under `changed implemented features`; nothing in the contract declares a rewording, and you are never asked about it.

**SPLICE upgrade exception:** a whole-release upgrade may adapt project spec
references to documented old-to-new interface mappings; the contract-aware check lists such edits as interface
adaptation candidates. Its independent `interface-only` review checks all affected
project integration points, including references outside the diff, rather than only approving edited lines.
Missing mappings, omitted references, unsupported edits and intended product behavior changes cannot pass.
One review may establish both `interface-only` and the existing per-feature `mirrors` finding; neither finding
replaces the other, passing marked-test proof or reviewed cleanup. Ordinary deliveries gain no new permission.
See [Specs and research](../product-specs/factory/specs-and-research.md#project-spec-adaptations-in-splice-upgrades).

The content of a spec is decided by you, in its accepted source or live in a `hitl-spec` Lead's chat. A spec found
wrong, missing or contradictory outside the delivery's authorized scope pauses the Lead; the Assistant amends the
contract to cover the spec fix, and the Lead fixes the spec in the same PR. Only when the fix needs a product decision
you have not made yet does the Assistant file a `hitl-decide`
contract the work waits on. The rules are in
[Contracts and kinds](../product-specs/factory/contracts.md#spec-defects).

## Research

One folder per piece of research, `research/<date>-<slug>/`: a report, mock variants, a prototype, measurements, a
benchmark or a deck, delivered by an `afk-research` contract. Folders are dated inputs, never authority; they are
never edited, may be discarded only as a whole folder, and are read only when a contract names them. The root
`research/README.md`, seeded by setup,
states the rules, and the spec check enforces them
([Specs and research](../product-specs/factory/specs-and-research.md#research-folders)). Research-only PRs run no CI
suites.

## Adopting specs

The convention fits new projects best: write the constitution with the Factory Assistant, then specify features
before delivering them. Setup seeds `docs/README.md`, `docs/product-specs/README.md` and
`docs/technical-specs/README.md` when they are absent; the constitution is yours to write.

On an existing project, adopt it as you go: **touch it, convert it.** A spec document without the frontmatter is
**legacy**: the check lists it and never fails it while it is unchanged. The first change to it converts it, adding
frontmatter, status lines and requirements for every feature the change adds or changes; converting existing wording
verbatim needs no new tests. New specs follow the format from the start. Other Markdown under `docs/` whose frontmatter
declares no `type` (notes, site pages) is outside the spec system. See
[Specs and research](../product-specs/factory/specs-and-research.md#adopting-specs).

**Planned full-folder management (approved, not built):** every Markdown file under the configured specs root
will be a product, technical or overview spec, an index or the constitution, with its required frontmatter.
There will be no loose-file or unchanged-file exemption for missing frontmatter. Installation and upgrade will
bring existing loose Markdown into the corresponding spec tree and register it through the indexes, preserving
its content rather than rewriting it. Denser cleanup will be proposed as a separate issue contract.

## Configuration

`.splice/config.json`:

```json
"specs": {"root": "docs", "domain": "my-app"}
```

`root` moves the whole tree (constitution, indexes, both spec trees); `domain` is the root domain, defaulting to
the repository name in kebab-case.

```json
"research": "research"
```

`research` is the research root; `null` turns the research rules off. See
[Specs and research](../product-specs/factory/specs-and-research.md#configuration).

**Planned code roots (approved, not built):** `specs.codeRoots` will optionally list repository folders such as
`["src", "tests"]`. Every spec link to a file under those folders will fail the check, Markdown included. The
setting will be off by default; absent or empty, it will leave today's link behavior unchanged, including otherwise
valid links to Markdown outside the specs root. See
[Configuration](../technical-specs/factory/configuration.md#opt-in-code-roots).

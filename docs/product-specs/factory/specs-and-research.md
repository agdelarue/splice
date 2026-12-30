---
type: product-spec
domain: factory
summary: "The spec convention SPLICE ships and checks: the constitution, overview, product and technical specs, alignment, requirements, scenarios and test markers, conformance, gradual adoption, research folders and their configuration."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md"]
---

# Specs and research

A repository's constitution and specs are the single source of its current desired behavior; code is evidence,
issues and pull requests own execution, and research folders and decision records are dated inputs, never
authority. SPLICE ships the convention, seeds the indexes and runs the spec check in every Lead's proof and in the
PR fast gate. What each contract Kind may change in the specs is in [Contracts and kinds](contracts.md).

For the planned design tree, two-status format and successor to the decision route, see
[Exploration](exploration.md). The overview vocabulary and proposed status below describe the earlier format.

## Spec documents
Status: implemented

Under the specs root (`docs` by default) live the constitution (`constitution.md`), the root index
(`README.md`), overview specs under `overview-specs/` (a human-readable high-level description), product specs under
`product-specs/<domain>/` (what a user observes) and technical specs under `technical-specs/<domain>/` (contracts,
data and invariants). The overview's format is defined below; product and technical specs and indexes start with
five frontmatter keys: `type`, `domain`, `summary`, `implements` and `depends_on`. A product or technical feature is a level-two section with a status line directly
below its heading: `proposed`, `approved` or `implemented`. A requirement has a stable ID heading, one SHALL
sentence in an EARS form and at least one named Given/When/Then scenario.

### SPEC-DOC-1: Which documents take part

The spec check SHALL treat as specs the documents in the overview, product and technical spec trees, the root index, the constitution, the repository's root README entry declared in the overview index, and any other Markdown under the specs root whose frontmatter declares a `type`, leaving other Markdown under the specs root outside the spec system.

#### Scenario: a guide without type

Given `docs/guide.md` with no frontmatter,
When the spec check runs,
Then the guide is neither checked nor listed.

#### Scenario: overview and its entry page

Given an overview tree with an index declaring the repository's root README entry,
When the spec check runs,
Then the overview pages and the root README entry take part in the spec system.

### SPEC-DOC-2: Convention errors fail the check

IF a changed or schema-following spec has malformed frontmatter, a wrong domain, a status line not directly below its feature heading, an unknown status, a requirement without exactly one normative sentence in an EARS form, or a scenario without Given, When and Then in order, THEN the spec check SHALL fail, naming the document and the problem.

#### Scenario: requirement without scenario

Given a product spec requirement with no `#### Scenario:`,
When the spec check runs,
Then it fails, naming the document and the requirement ID.

#### Scenario: wrong domain

Given a document under `docs/product-specs/reports/` declaring domain `billing`,
When the spec check runs,
Then it fails, stating that documents under the reports directory declare domain reports.

### SPEC-DOC-3: Requirement IDs are unique

IF two requirements anywhere under the specs root share an ID, THEN the spec check SHALL fail, naming the duplicate.

#### Scenario: reused ID

Given REPORT-EXPORT-1 defined in two documents,
When the spec check runs,
Then it fails with a duplicate requirement REPORT-EXPORT-1.

### SPEC-DOC-4: Technical specs implement product requirements

IF a technical spec's `implements` names an ID that is not a product spec requirement, or a `depends_on` entry is not another spec document under the specs root, THEN the spec check SHALL fail, naming the entry.

#### Scenario: implements a missing requirement

Given a technical spec implementing REPORT-EXPORT-9, which no product spec defines,
When the spec check runs,
Then it fails, naming REPORT-EXPORT-9.

### SPEC-DOC-5: Links stay honest

IF a spec link does not resolve, its anchor is missing, its label differs from the target document's H1, or it points into code or tests, THEN the spec check SHALL fail, naming the link.

#### Scenario: link into code

Given a technical spec linking to a source file,
When the spec check runs,
Then it fails, stating that code links are forbidden.

#### Scenario: stale label

Given a link labeled with an old title of its target spec,
When the spec check runs,
Then it fails, stating that the label must match the target's H1.

### SPEC-DOC-6: Every spec is reachable from the root index

WHILE the root index follows the spec schema, the spec check SHALL fail any spec not reachable from it through index links.

#### Scenario: unindexed spec

Given a new product spec that no domain index links,
When the spec check runs,
Then it fails, reporting missing index coverage for that spec.

### SPEC-DOC-7: Indexes copy summaries

The spec check SHALL fail an index entry other than the root README overview entry that does not copy its target's summary, and a spec tree or domain directory holding specs without its own index.

#### Scenario: edited summary

Given a product spec whose summary changed while its domain index line keeps the old sentence,
When the spec check runs,
Then it fails, stating that the index entry must copy the summary.

#### Scenario: domain without index

Given a new domain directory under `docs/product-specs/` holding one spec and no `README.md`,
When the spec check runs,
Then it fails, reporting the missing domain index.

### SPEC-DOC-8: Desired state only

IF a spec carries a document lifecycle header or a coverage table, THEN the spec check SHALL fail it.

#### Scenario: status header

Given a spec with a blockquoted `Status: Draft` line under its title,
When the spec check runs,
Then it fails, stating that lifecycle headers and coverage tables are forbidden.

### SPEC-DOC-9: A constitution with the human

The system SHALL instruct the Factory Assistant, when the repository has no constitution, to offer to draft it with the human, as a `hitl-decide` contract on its content followed by an `afk-spec` contract writing it with its root index line.

#### Scenario: new project

Given a repository whose specs root has no `constitution.md`,
When the human asks the Assistant for the first feature,
Then the instructions tell the Assistant to offer to draft the constitution first through a `hitl-decide` and an `afk-spec` contract.

## Fully managed specs root
Status: approved

This feature is the planned replacement for the loose-Markdown exclusion in `SPEC-DOC-1` and for tolerating
missing frontmatter under `SPEC-ADOPT-1`. Until it is built, those implemented rules describe the check.
It does not require rewriting existing content or adding tests to unchanged legacy features.

### SPEC-MANAGED-1: Every Markdown file belongs

The spec check SHALL report every Markdown file under the configured specs root that is not a product, technical or overview spec in its corresponding tree, an index or the constitution.

#### Scenario: loose guide

Given a loose `docs/guide.md` with no declared spec type,
When the spec check runs,
Then it reports the guide rather than ignoring it.

#### Scenario: typed guide outside its tree

Given `docs/guide.md` declares `type: overview-spec` but is outside the overview tree,
When the spec check runs,
Then it reports the guide's placement rather than accepting a loose typed file.

### SPEC-MANAGED-2: Frontmatter has no exemption

The spec check SHALL report every Markdown file under the configured specs root that lacks the required frontmatter for its document kind, without an opt-out or an unchanged-file exemption.

#### Scenario: unchanged file without frontmatter

Given a product spec without frontmatter already exists unchanged on the base,
When the spec check runs,
Then it reports the missing frontmatter instead of tolerating the file as legacy.

#### Scenario: indexes and constitution

Given an index or the constitution under the specs root lacks its required frontmatter,
When the spec check runs,
Then it reports that file as well as any ordinary spec with missing frontmatter.

#### Scenario: complete folder

Given every Markdown file under the configured specs root has its required frontmatter and allowed placement,
When the spec check runs,
Then the full-folder management rules add no error.

## Code-root link isolation
Status: approved

A code root is an explicitly configured repository folder whose files specs cannot link to, including Markdown.
The opt-in setting is defined in [Configuration](../../technical-specs/factory/configuration.md#opt-in-code-roots).

### SPEC-CODE-1: Configured code roots exclude every file type

WHERE code roots are configured, the spec check SHALL fail every link from a spec to a file under any code root, regardless of the target's extension.

#### Scenario: Markdown implementation notes

Given `src` is a configured code root and a technical spec links to `src/notes.md`,
When the spec check runs,
Then it fails, naming the link into the code root even though its target is Markdown.

#### Scenario: nested source file

Given `src` is a configured code root and a spec links to `src/components/widget.py`,
When the spec check runs,
Then it fails, naming the link into the code root.

### SPEC-CODE-2: Unset code roots preserve link behavior

WHEN no code roots are configured, the spec check SHALL preserve its existing link rules, including permitting otherwise valid links to Markdown outside the specs root.

#### Scenario: Markdown outside the specs root

Given no code roots are configured and a spec has an otherwise valid link to `src/notes.md`,
When the spec check runs,
Then the link is not rejected for pointing outside the specs root.

#### Scenario: source links remain forbidden

Given no code roots are configured and a technical spec links to `src/widget.py` outside the specs root,
When the spec check runs,
Then the existing prohibition on non-Markdown code links still fails the check.

## Overview specs
Status: implemented

The overview explains the software to a person through prose, diagrams, examples, tables or presentation slides.
It is a third spec level, governed by the existing Kinds, lifecycle and spec check, not a separate process.
Its `README.md` index follows the index convention and is linked from the specs root index.

### SPEC-OVERVIEW-1: Freeform pages

The system SHALL accept overview pages with required frontmatter keys `type: overview-spec`, `summary` and `covers` and only the optional extra key `marp: true`, without requirement IDs, normative requirement sentences, scenarios or feature status lines.

#### Scenario: presentation deck

Given a Markdown presentation deck under `docs/overview-specs/` with an overview summary and covers list,
When the spec check runs,
Then it accepts the slides without requiring product or technical spec structure.

#### Scenario: Marp preview

Given an overview deck with the required frontmatter and `marp: true`,
When the spec check runs,
Then it accepts the deck with its Marp preview enabled.

#### Scenario: unsupported frontmatter

Given an overview page with another extra key or a `marp` value other than literal `true`, or a product or technical spec or index with `marp`,
When the spec check runs,
Then it rejects the unsupported frontmatter.

### SPEC-OVERVIEW-2: Coverage points to detailed specs

The system SHALL use each overview page's `covers` as the repository-relative paths of the product and technical spec documents it describes, without requiring those documents to link back.

#### Scenario: no reverse references

Given an overview page covering a product spec and a technical spec that contain no overview links,
When the spec check runs,
Then coverage is recognized without changes to either detailed spec.

### SPEC-OVERVIEW-3: Current behavior and labeled plans

The system SHALL instruct overview authors to describe how the software works today and label anything not yet built as planned.

#### Scenario: approved but unbuilt feature

Given an approved product feature that is not implemented and the human wants it in the overview,
When its overview page is written,
Then the instructions require labeling that description as planned, not describing it as available.

### SPEC-OVERVIEW-4: README is the entry page

The system SHALL treat the repository's root `README.md` as the overview's brief entry page linking into overview pages, linked from the overview index with its `covers` declared there instead of adding spec frontmatter to the root README.

#### Scenario: rendered repository entry point

Given a root README containing a brief summary and links to overview pages, with its covers declared in the overview index,
When the overview is checked,
Then its entry page participates without visible spec frontmatter in the rendered root README.

### SPEC-OVERVIEW-5: Detailed specs take precedence

The system SHALL instruct spec authors to keep each affected spec level consistent in the same pull request, correcting the overview where it disagrees with a more detailed level.

#### Scenario: overview contradicts a technical invariant

Given an overview page and a technical spec describing the same behavior differently,
When a spec change touches that behavior,
Then the instructions require correcting the overview to match the technical spec in that pull request.

## Test markers and conformance
Status: implemented

A requirement is proven when each of its scenarios has a passing test that names its ID: requirement, named
scenario, passing marked test.

### SPEC-MARK-1: What counts as a marker

The spec check SHALL count as markers only `@pytest.mark.spec("ID")` with literal IDs on Python test functions or classes, and a literal `[spec:ID]` in a JavaScript or TypeScript `it`, `test` or `describe` title.

#### Scenario: marker in a comment

Given a Python test file whose only mention of REPORT-EXPORT-1 is a comment,
When the spec check reads markers,
Then REPORT-EXPORT-1 has no marked test.

#### Scenario: title marker

Given a test file `export.test.ts` with `it("[spec:REPORT-EXPORT-1] writes columns in order", ...)`,
When the spec check reads markers,
Then REPORT-EXPORT-1 is marked by that file.

### SPEC-MARK-2: Unread markers are reported

IF a JavaScript or TypeScript test file contains `[spec:` text that is not a literal test-title marker, THEN the spec check SHALL list that file and line under `unread markers`.

#### Scenario: marker in a template title

Given a test whose title is a template string with an interpolation and `[spec:REPORT-EXPORT-1]`,
When the spec check runs,
Then its report lists that file and line as an unread marker.

### SPEC-MARK-3: New test files count

WHEN a marked test file is untracked and not ignored by Git, the spec check SHALL count its markers.

#### Scenario: new unstaged test file

Given a new, unstaged test file marking REPORT-EXPORT-1,
When the spec check runs in that working tree,
Then REPORT-EXPORT-1 is marked by that file.

### SPEC-CONF-1: Implemented requirements need tests

IF a feature becomes `implemented`, or changes while `implemented`, and one of its requirements has no marked test, THEN the spec check SHALL fail, naming the requirement.

#### Scenario: flipped without a test

Given a change that flips a feature to `implemented` while REPORT-EXPORT-2 has no marked test,
When the spec check runs against the default branch,
Then it fails, naming REPORT-EXPORT-2.

### SPEC-CONF-2: Changed implemented features are listed for review

WHEN a change alters the text of a feature that was `implemented` on the base, the spec check SHALL list that feature under `changed implemented features` in its report instead of failing because none of its marked tests changed.

#### Scenario: reworded behavior

Given a change that rewords an implemented requirement and leaves its marked tests untouched,
When the spec check runs against the default branch,
Then it lists that feature under `changed implemented features` and reports no error for it.

### SPEC-CONF-3: New features define requirements

IF a new or changed feature under the spec schema defines no requirement IDs and is neither preserved adoption text nor an existing unnumbered feature eligible for cleanup review, THEN the spec check SHALL fail, naming the feature.

#### Scenario: prose-only feature

Given a new `approved` feature with only an explanatory paragraph,
When the spec check runs,
Then it fails, stating that the feature must define requirement IDs.

#### Scenario: removing requirement IDs

Given a numbered feature whose changed text removes all its requirement IDs,
When the spec check runs,
Then it fails rather than treating the feature as an unnumbered cleanup.

### SPEC-CONF-4: The report

WHEN the spec check runs, it SHALL print one JSON report with the feature counts per status, the implemented-but-unproven backlog, the unread markers, the legacy documents and the errors, and exit 1 when any error exists.

#### Scenario: clean change with a backlog

Given an implemented feature whose requirements have no markers and is unchanged by the candidate,
When the spec check runs,
Then it exits 0 and lists that feature under `implemented, unproven`.

### SPEC-CONF-5: Unnumbered cleanup candidates

WHEN an existing schema-following feature without requirement IDs changes, the spec check SHALL accept it as a cleanup candidate with its status unchanged, listing it under `changed unnumbered features` for independent review without requiring requirement IDs, tests or an implementation-status assessment.

#### Scenario: prose or link cleanup

Given an existing unnumbered feature with a prose error, broken link or obsolete commentary,
When the change corrects it without changing its status,
Then the spec check lists it for cleanup review without requiring numbered requirements or tests.

#### Scenario: cleanup changes status

Given an existing unnumbered feature whose status changes,
When the spec check runs,
Then it fails, stating that a cleanup keeps its status.

## The spec check in proof and CI
Status: implemented

### SPEC-RUN-1: Against the default branch

The spec check SHALL compare the working tree with its merge base with `origin/<default branch>` unless another base is given, an empty base checking only structure, links and coverage.

#### Scenario: Lead's branch

Given a Lead worktree two commits ahead of the default branch,
When the spec check runs without `--base`,
Then conformance is judged against the merge base with `origin/<default branch>`.

### SPEC-RUN-2: Against the contract

WHEN the spec check runs with `--contract FILE`, it SHALL also check the candidate's changes against that contract's Kind and report its classification.

#### Scenario: spec contract

Given an `afk-spec` contract body saved to a file,
When the Lead runs the spec check with `--contract` on its branch,
Then the report includes the classification and any change outside the specs root other than the declared root README overview entry as an error.

### SPEC-RUN-3: In every Lead's proof

The system SHALL instruct a Lead whose Kind is `afk-research`, `afk-spec`, `hitl-spec`, `afk-deliver` or `afk-fix` to run the spec check with `--contract` on the exact issue body before `proof` and cite its output.

#### Scenario: deliver proof

Given an `afk-deliver` Lead ready to prove its criteria,
When it records proof,
Then the instructions tell it to cite a spec check run with `--contract` on the current revision's body as evidence.

### SPEC-RUN-4: In the PR fast gate

WHERE a repository uses the seeded test plan, the PR fast gate SHALL run the spec check as the `specs` suite whenever a pull request changes the specs root or any path no area rule maps.

#### Scenario: docs change

Given a pull request that changes only `docs/product-specs/reports/export.md`,
When CI selects suites,
Then the Spec check job runs and the gate requires it.

#### Scenario: research only

Given a pull request that adds only a research folder,
When CI selects suites,
Then the docs area selects no suite, and the research rules were checked in the Lead's proof.

### SPEC-RUN-5: A review decides a changed implemented feature's status

IF a Lead records proof while a feature the spec check lists under `changed implemented features` lacks an independent review verdict, or stays `implemented` with the verdict `differs` (its new text describes different behavior than the code), THEN `proof` SHALL refuse with `spec-review-missing`.

#### Scenario: reworded feature mirrors the code

Given a change rewording an implemented feature with its marked tests untouched, and the review verdict `mirrors` (its new text still mirrors the code) for it,
When the Lead records proof with the feature still `implemented`,
Then proof accepts it.

#### Scenario: changed behavior kept implemented

Given a change to an implemented feature's text, the feature still `implemented` and the review verdict `differs` for it,
When the Lead records proof,
Then proof refuses with `spec-review-missing`.

#### Scenario: review missing

Given a change to an implemented feature's text and no review verdict for it,
When the Lead records proof,
Then proof refuses with `spec-review-missing`, naming the feature.

### SPEC-RUN-6: Cleanup reviews preserve meaning

IF proof includes a changed existing unnumbered feature without an independent `cleanup` verdict that every described behavior's meaning is unchanged, or changes its status, THEN `proof` SHALL refuse with `spec-review-missing`, requiring a meaning-changing edit to convert the feature to numbered requirements, one normative sentence each and named scenarios matched to existing tests, staying `implemented` only with passing marked tests for every requirement and a `mirrors` verdict, and `approved` otherwise.

#### Scenario: cleanup without status assessment

Given an existing unnumbered feature with a prose or broken-link fix, its status unchanged and an independent `cleanup` verdict comparing the old and new meaning,
When the Lead records proof,
Then proof accepts without requirement IDs, added tests or a status assessment.

#### Scenario: missing cleanup verdict

Given a changed existing unnumbered feature without a cleanup verdict,
When the Lead records proof,
Then proof refuses, requiring cleanup review or conversion.

#### Scenario: meaning change

Given an edit changing a behavior described by an existing unnumbered feature and a `differs` verdict,
When the Lead records proof without converting it,
Then proof refuses until numbered requirements and scenarios matched to tests replace the unnumbered behavior.

#### Scenario: converted feature with a coverage gap

Given a meaning-changing edit converted into requirements and scenarios, with a requirement lacking a passing marked test or text not mirroring the code,
When the converted feature is proven,
Then it is `approved`, not `implemented`, and its gaps are reported at completion.

#### Scenario: converted feature fully proven

Given a converted feature whose requirements all have passing marked tests and whose review verdict is `mirrors`,
When proof is recorded,
Then it may stay `implemented`.

## Project spec adaptations in SPLICE upgrades
Status: implemented

These rules are a narrow allowance for the whole-release SPLICE upgrade contract described in
[Dependency upkeep](dependency-upkeep.md#splice-upgrade-integration-points), not a general spec-edit allowance for
dependency updates or other delivery contracts.

### SPEC-UPGRADE-1: Named interface adaptations are eligible

WHEN a SPLICE upgrade contract includes adapting project specs to interface changes named in the intervening release notes, the contract-aware spec check SHALL permit those adaptations as review candidates beyond structure-only conversion without permitting changes to specified product behavior.

#### Scenario: named workflow input changes

Given a whole-release SPLICE upgrade whose notes rename a workflow input and whose scope includes project specs,
When the contract-aware spec check sees the project's technical spec changed to name the replacement input,
Then it accepts the edit as an interface-adaptation review candidate rather than rejecting it as non-structural text.

#### Scenario: ordinary delivery remains restricted

Given a non-upgrade delivery contract whose criterion states that no specified behavior changes,
When its diff changes a spec beyond the existing permitted edits,
Then the existing contract restrictions still apply without the upgrade allowance.

### SPEC-UPGRADE-2: Independent review gates upgrade spec adaptations

IF a whole-release SPLICE upgrade lacks an independent read-only `interface-only` verdict establishing the correctness and completeness of the project adaptations against all intervening releases' documented mappings, including affected references outside the diff and preservation of intended product behavior, THEN `lead proof` SHALL refuse it with `spec-review-missing`.

#### Scenario: reviewed rename

Given a project spec edit following a release-note hook-file rename and an independent `interface-only` verdict citing that change, finding every affected reference accounted for and confirming unchanged intended product behavior,
When the upgrade Lead proves the candidate,
Then the interface-adaptation review passes without waiving any existing conformance or implemented-feature review requirement.

#### Scenario: missing review

Given an upgrade adapting project spec text with no independent interface-adaptation verdict,
When the Lead records proof,
Then proof refuses with `spec-review-missing`.

#### Scenario: unrelated product change

Given an upgrade spec edit that changes a product outcome rather than only following a named interface change,
When the independent reviewer compares it with the release notes,
Then it cannot receive `interface-only` and proof refuses the adaptation.

#### Scenario: review covers only edited files

Given an upgrade review mapping every edit to release notes but not checking for affected references outside the diff,
When the Lead records proof,
Then proof refuses with `spec-review-missing` because completeness was not established.

#### Scenario: one review establishes both findings

Given a changed implemented feature with passing marked tests and one independent review establishing both `interface-only` for the complete upgrade and `mirrors` for the feature's text against candidate code and tests,
When the Lead records both findings from that review,
Then both review obligations are satisfied without requiring a second reviewer.

#### Scenario: notes unavailable at filing

Given an upgrade filed while the intervening release notes are unavailable,
When its Lead proposes spec adaptations without verified old-to-new mappings,
Then filing remains valid but the adaptations cannot pass interface-only review until the documented mappings are available.

## Adopting specs
Status: implemented

Existing projects adopt the convention as they go: touch it, convert it.

### SPEC-ADOPT-1: Legacy documents are tolerated while unchanged

WHILE a document under the spec system lacks the schema and the change does not touch it, the spec check SHALL list it under `legacy documents` and never fail it or its features for missing markers.

#### Scenario: old spec untouched

Given a legacy product spec without frontmatter,
When a change elsewhere runs the spec check,
Then the legacy spec is listed and causes no error.

### SPEC-ADOPT-2: Touching a legacy document converts it

IF a change touches a legacy document without converting it to the schema, or semantically changes a legacy feature without writing its requirements in the format, THEN the spec check SHALL fail, naming the document or feature.

#### Scenario: edit without conversion

Given a change that edits one paragraph of a legacy spec and adds no frontmatter,
When the spec check runs,
Then it fails, stating that a changed document follows the spec schema.

### SPEC-ADOPT-3: Verbatim conversion needs no new tests

WHEN a change converts a legacy document while preserving its feature wording, the spec check SHALL require no new markers for the preserved features.

#### Scenario: structure-only conversion

Given a change that adds frontmatter, status lines and requirement headings around a legacy spec's unchanged wording,
When the spec check runs,
Then it passes without new tests.

### SPEC-ADOPT-4: Index coverage waits for the root index

WHILE the root index is legacy, the spec check SHALL NOT check index coverage.

#### Scenario: legacy root index

Given a repository whose `docs/README.md` has no spec frontmatter and a new product spec no index links,
When the spec check runs,
Then it reports no missing index coverage.

### SPEC-ADOPT-5: Seeded indexes

WHEN setup runs, setup SHALL seed the root index and the overview, product and technical spec tree indexes under the specs root when they are absent, keeping an existing root index and noting when it is not yet a spec index, and never writing a constitution.

#### Scenario: new repository

Given a repository without a `docs/` directory,
When setup applies,
Then `docs/README.md`, `docs/overview-specs/README.md`, `docs/product-specs/README.md` and `docs/technical-specs/README.md` exist and `docs/constitution.md` does not.

#### Scenario: existing docs readme

Given a repository whose `docs/README.md` has no spec frontmatter,
When setup previews,
Then it keeps the file and notes that index coverage is skipped until it is converted.

## Research folders
Status: implemented

Each piece of research is one folder `<research root>/<date>-<slug>/`, delivered by an `afk-research` contract:
a report, mock variants, a prototype, measurements, a benchmark or a deck. It is dated input, never authority.

### SPEC-RES-1: Research is never edited

IF a change edits an existing file under the research root other than its `README.md`, THEN the spec check SHALL fail, naming the file.

#### Scenario: rewriting old research

Given a change that edits a report already on the default branch under `research/`,
When the spec check runs,
Then it fails, stating that existing research is never edited.

### SPEC-RES-2: Research folders are discarded as a unit

IF a change deletes an existing file under a dated research folder while any file remains in that folder, THEN the spec check SHALL fail, naming the deleted file.

#### Scenario: discarding a whole research folder

Given a dated research folder on the base,
When a change deletes every file in that folder,
Then the spec check passes.

#### Scenario: partially deleting a research folder

Given a dated research folder with multiple files on the base,
When a change deletes one file and leaves another file in that folder,
Then it fails, stating that partial research folder deletion is not allowed.

#### Scenario: moving research unchanged

Given a change that moves an existing research file unchanged to another dated folder,
When the spec check runs,
Then it passes.

### SPEC-RES-3: Nothing new lies loose

IF a change adds a file directly in the research root other than `README.md`, THEN the spec check SHALL fail, naming the file, while loose files already on the base are tolerated.

#### Scenario: loose research file

Given a change that adds `research/notes.md`,
When the spec check runs,
Then it fails, stating that the research root holds only `README.md` and dated folders.

### SPEC-RES-4: The rules are written down once

WHEN setup runs with the research rules on, setup SHALL seed the research root's `README.md`, when absent, stating that research is dated input and never authority, one folder per piece of research, never edited, discardable only as a whole folder, read only when a contract names it.

#### Scenario: seeded research readme

Given a repository without a research root,
When setup applies,
Then `research/README.md` states the research rules.

### SPEC-RES-5: Research is read only when named

The system SHALL instruct the Lead to read a research folder only when its contract names it.

#### Scenario: unrelated research

Given a research folder on export benchmarks and a contract that does not name it,
When the Lead works on that contract,
Then the instructions tell it not to consult the folder.

## Configuration
Status: implemented

### SPEC-CONFIG-1: Specs root and root domain

WHERE `.splice/config.json` sets `specs.root` or `specs.domain`, the spec check SHALL look for the constitution, the root index and all three spec trees under that root, and require that root domain of the documents directly under it and of the tree indexes, the domain defaulting to the repository name in kebab-case.

#### Scenario: moved specs root

Given `"specs": {"root": "handbook", "domain": "my-app"}`,
When the spec check runs,
Then it checks `handbook/README.md`, `handbook/constitution.md` and the overview, product and technical trees under `handbook/`, requiring domain my-app of the root documents and tree indexes.

### SPEC-CONFIG-2: Research root

WHERE `.splice/config.json` sets `research`, the spec check SHALL apply the research rules under that directory, and with `null` apply none, in which case `afk-research` contracts are refused.

#### Scenario: research turned off

Given `"research": null`,
When the Assistant validates an `afk-research` contract,
Then validation refuses it, stating that it needs the research rules on.

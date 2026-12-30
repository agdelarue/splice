---
type: technical-spec
domain: factory
summary: "The spec check: document schema, requirement grammar, test markers, conformance, links, index coverage, research and Kind checks."
implements: ["SPEC-DOC-1", "SPEC-DOC-2", "SPEC-DOC-3", "SPEC-DOC-4", "SPEC-DOC-5", "SPEC-DOC-6", "SPEC-DOC-7", "SPEC-DOC-8", "SPEC-MANAGED-1", "SPEC-MANAGED-2", "SPEC-CODE-1", "SPEC-CODE-2", "SPEC-OVERVIEW-1", "SPEC-OVERVIEW-2", "SPEC-OVERVIEW-4", "SPEC-MARK-1", "SPEC-MARK-2", "SPEC-MARK-3", "SPEC-CONF-1", "SPEC-CONF-2", "SPEC-CONF-3", "SPEC-CONF-4", "SPEC-CONF-5", "SPEC-RUN-1", "SPEC-RUN-2", "SPEC-RUN-5", "SPEC-RUN-6", "SPEC-UPGRADE-1", "SPEC-UPGRADE-2", "SPEC-ADOPT-1", "SPEC-ADOPT-2", "SPEC-ADOPT-3", "SPEC-ADOPT-4", "SPEC-RES-1", "SPEC-RES-2", "SPEC-RES-3", "CONTRACT-CHANGE-3", "CONTRACT-CHANGE-4", "CONTRACT-CHANGE-5", "CONTRACT-CHANGE-6"]
depends_on: ["docs/product-specs/factory/specs-and-research.md", "docs/technical-specs/factory/configuration.md"]
---

# Spec check

[Exploration interfaces](exploration.md) specifies the planned replacements for overview names,
status validation, experiment discovery and Kind boundaries, including in full-root checks.

`splice.py specs [--base REV] [--contract FILE]` checks the specs under the configured docs root (`specs.root`,
default `docs`) of the candidate against a baseline: the merge base of `--base` (default `origin/<defaultBranch>`)
and `HEAD`. The candidate is the working tree as Git compares it with that base: changed and untracked files from the
working tree, every other file as the base holds it. An empty `--base` checks the working tree against itself:
structure, links and coverage only. With `--contract`, it also checks the change against that issue body's Kind.

It prints one JSON report: `counts` (features per status), `implemented, unproven` (implemented features lacking a
marked test per requirement), `unread markers`, `legacy documents`, `overview alignment`, `changed implemented features`, `changed unnumbered features`, `classification`
(with `--contract`) and `errors`.

## Documents
Status: implemented

A document takes part in the spec system when it is a Markdown file under the docs root that sits in
`<root>/overview-specs/`, `<root>/product-specs/` or `<root>/technical-specs/`, is the root index `<root>/README.md` or
the constitution `<root>/constitution.md`, or declares a `type` in its frontmatter. The repository's root README
also participates through its declaration in the overview index. Other Markdown under the root is outside it.

### CHECK-DOC-1: Frontmatter

IF a changed managed document other than an overview page or its root README entry has frontmatter other than the keys `type` (`product-spec`, `technical-spec` or
`index`), `domain` (lowercase kebab-case), `summary` (one nonempty line), `implements` and `depends_on` (JSON lists of
distinct nonempty strings), THEN the spec check SHALL report an error for that document.

#### Scenario: extra key

Given a changed spec whose frontmatter adds `status: draft`,
When `splice.py specs` runs,
Then it reports an unknown frontmatter key for that document and exits 1.

### CHECK-DOC-2: Domain placement

IF a document directly under the docs root or a tree index declares a domain other than the root domain, or a
document under `<tree>/<domain>/` declares another domain, THEN the spec check SHALL report an error.

#### Scenario: wrong domain directory

Given `docs/technical-specs/factory/queue.md` declaring `domain: billing`,
When the spec check runs,
Then it reports that documents under the `factory/` domain directory declare domain `factory`.

### CHECK-DOC-3: One title, no lifecycle headers

IF a managed document has a `> Status:` header or a `## Specification Coverage` section, or a document other than a
freeform overview page or its root README entry has other than one H1 or an H1 starting `PRD:` or `Spec:`, THEN the
spec check SHALL report an error.

#### Scenario: coverage table

Given a changed spec with a `## Specification Coverage` section,
When the spec check runs,
Then it reports that coverage tables are forbidden.

## Overview documents and coverage
Status: implemented

Overview pages use their own schema with three required keys and optional `marp: true` rather than the product and technical document schema.
Overview indexes retain the index convention; the overview index also declares the root README entry's `covers`.
The root README itself requires no frontmatter. Freeform page bodies are not parsed as requirements, features or
scenarios and need no test markers; presentation slides and diagrams are valid overview content.

### CHECK-OVERVIEW-1: Overview frontmatter

IF an overview page's frontmatter is not `type: overview-spec`, `summary` (one nonempty line) and `covers` (a list of repository-relative product or technical spec document paths), with only the optional extra key `marp: true`, THEN the spec check SHALL report an error for that page.

#### Scenario: missing covers

Given an overview page with a type and summary but no covers,
When the spec check runs,
Then it reports the missing covers for that page.

#### Scenario: freeform slide deck

Given a deck with the three overview frontmatter keys and slides without feature statuses or requirement headings,
When the spec check runs,
Then it checks its overview metadata without requiring the product or technical body format.

#### Scenario: Marp deck

Given an overview deck with the three required keys and `marp: true`,
When the spec check runs,
Then it accepts the overview metadata.

#### Scenario: unsupported overview key or Marp value

Given an overview page with any other extra key, a duplicate `marp` key or a `marp` value other than literal `true`,
When the spec check runs,
Then it reports an error for that page.

#### Scenario: Marp on another spec type

Given a product spec, technical spec or index with `marp: true`,
When the spec check runs,
Then it reports an unknown frontmatter key.

### CHECK-OVERVIEW-2: Coverage targets exist

IF a `covers` entry on an overview page or the root README entry declared in the overview index does not resolve to an existing product or technical spec document, THEN the spec check SHALL report the covering page and invalid target.

#### Scenario: deleted detailed spec

Given an overview page covering a product spec deleted by the candidate,
When the spec check runs,
Then it reports that overview page and the missing product spec path.

#### Scenario: README covers an invalid target

Given an overview index declaring a root README covers entry pointing to another overview page,
When the spec check runs,
Then it reports the root README entry and that target as not a product or technical spec document.

### CHECK-OVERVIEW-3: Report affected covering pages

WHEN a change modifies a product or technical spec document, the spec check SHALL list in its JSON report every overview page covering that document in the base or candidate, identifying the changed spec and its covering pages including the root README entry.

#### Scenario: product and technical coverage

Given a change modifying a product spec and a technical spec covered by different overview pages,
When the spec check runs,
Then the report associates each changed spec with all its covering pages.

#### Scenario: coverage removed in the same change

Given a base overview page covering a product spec and a candidate changing that spec while removing its covers entry,
When the spec check runs,
Then the report still lists the base covering page for alignment review.

#### Scenario: no overview coverage

Given a changed product spec with no covering overview page in the base or candidate,
When the spec check runs,
Then the report lists no covering page for it and does not require adding one.

### CHECK-OVERVIEW-4: Index the README without frontmatter

The spec check SHALL use the overview index's link to the repository's root README and its declared `covers` as that entry page's index registration, without requiring a frontmatter summary to copy.

#### Scenario: root README is reachable

Given a schema-following root specs index linking the overview index, whose root README entry links to that file and declares its covers,
When the spec check runs,
Then the root README is reachable through the indexes without a summary-copy error or a frontmatter requirement.

## Features and requirements
Status: implemented

### CHECK-REQ-1: Feature status line

IF a `## ` section's status is not on the line right after its heading, is not `proposed`, `approved` or
`implemented`, occurs more than once, or appears in an index, THEN the spec check SHALL report an error.

#### Scenario: blank line before status

Given a feature heading followed by a blank line and then `Status: approved`,
When the spec check runs,
Then it reports that the feature status must immediately follow its heading.

### CHECK-REQ-2: Requirement placement and identity

IF a `### <ID>: <title>` requirement sits outside a status-bearing feature, or its ID, matching
`[A-Z][A-Z0-9]*(-[A-Z0-9]+)+`, is defined twice anywhere in the catalog, THEN the spec check SHALL report an error.

#### Scenario: duplicate ID across documents

Given `LIFE-START-1` defined in two documents,
When the spec check runs,
Then it reports a duplicate requirement `LIFE-START-1`.

### CHECK-REQ-3: EARS statement

IF a requirement's text before its first scenario does not hold the obligation keyword (shall, in capitals) exactly
once and start with `The`, `WHEN`, `WHILE`, `IF` or `WHERE`, or starts with `IF` without `THEN`, THEN the spec check
SHALL report an error.

#### Scenario: two obligations

Given a requirement whose statement holds the obligation keyword twice,
When the spec check runs,
Then it reports that the requirement needs exactly one SHALL sentence.

### CHECK-REQ-4: Scenarios

IF a requirement has no level-four scenario heading, two scenarios with the same name, or a scenario without
nonempty lines starting `Given`, `When` and `Then` in that order, THEN the spec check SHALL report an error.

#### Scenario: missing Then

Given a scenario with Given and When lines only,
When the spec check runs,
Then it reports that the scenario needs nonempty Given/When/Then in order.

### CHECK-REQ-5: Implements and depends on

IF a document's `implements` names an ID that is not a product-spec requirement, is set on a document other than a
technical spec, or its `depends_on` names a path that is not another managed document under the docs root in
normalized form, THEN the spec check SHALL report an error.

#### Scenario: technical requirement implemented

Given a technical spec whose `implements` lists `QUEUE-STEP-1`, a technical requirement,
When the spec check runs,
Then it reports that `QUEUE-STEP-1` does not define a product requirement.

## Test markers
Status: implemented

### CHECK-MARK-1: Python markers

WHEN the spec check reads a Python test file (`test_*.py` or `*_test.py`), it SHALL take as proving a requirement only
the literal string arguments of `@pytest.mark.spec(...)` on a function or class named `test_*` or `Test*`, reporting
an error for a non-literal argument or an invalid ID.

#### Scenario: computed marker

Given `@pytest.mark.spec(PREFIX + "-1")` on a test function,
When the spec check runs,
Then it reports that spec marker IDs must be literal strings.

### CHECK-MARK-2: JavaScript and TypeScript markers

WHEN the spec check reads a `*.test.*` or `*.spec.*` JavaScript or TypeScript file, it SHALL take as proving a
requirement only a `[spec:ID]` inside the literal first-argument title of `it`, `test` or `describe` (with modifiers
and `.each`), never inside a template with `${...}`, a comment, a regular-expression literal or another string, and
reading the titles that follow a regular-expression literal.

#### Scenario: marker in a comment

Given `// [spec:REPORT-EXPORT-1]` above a test whose title has no marker,
When the spec check runs,
Then `REPORT-EXPORT-1` has no marking test and the comment is listed under `unread markers`.

#### Scenario: marker in a regular expression

Given `expect(/it("[spec:FAKE-1]")/)` followed by a test titled `"[spec:REPORT-EXPORT-1] renders"`,
When the spec check runs,
Then `REPORT-EXPORT-1` is marked and `FAKE-1` is not.

### CHECK-MARK-3: Unread markers reported

WHEN a JavaScript or TypeScript test file holds `[spec:` text the marker rule does not read, the spec check SHALL
list its file and line under `unread markers` without failing.

#### Scenario: marker in a variable

Given a test file defining `const tag = "[spec:LIFE-START-1]"`,
When the spec check runs,
Then `unread markers` names that line and `errors` does not.

## Conformance
Status: implemented

### CHECK-CONF-1: Implemented requirements are marked

IF a feature becomes `implemented`, or an `implemented` feature's text or requirements change, and one of its
requirements has no marking test in the candidate, THEN the spec check SHALL report that requirement.

#### Scenario: flipped without a test

Given a feature changed from `approved` to `implemented` whose requirement `PLAN-SELECT-1` no test marks,
When the spec check runs against the base,
Then it reports `PLAN-SELECT-1` as a newly implemented requirement without a test marker.

### CHECK-CONF-2: Changed implemented features are listed

WHEN a candidate feature defining requirements changes text from a base feature that was `implemented` (its written
text, fenced examples and link targets included, its `Status:` line and trailing whitespace aside), the spec check
SHALL list it under `changed implemented features` with its `<path>#<anchor>`, candidate status and requirement IDs,
reporting no error because its marking tests are unchanged.

#### Scenario: wording change only

Given an implemented feature whose requirement text changes while its marked tests stay identical,
When the spec check runs,
Then it lists the feature as `implemented` with its requirement IDs under `changed implemented features` and reports
no error for it.

#### Scenario: changed feature returned to approved

Given the same change also setting the feature `approved`,
When the spec check runs,
Then it lists the feature with status `approved`.

#### Scenario: literal example changed

Given an implemented feature whose fenced example or link target changes while its prose stays identical,
When the spec check runs,
Then it lists the feature under `changed implemented features`.

### CHECK-CONF-3: New features define requirements

IF a new or changed feature defines no requirement ID, and is neither an existing unnumbered feature at the same path and anchor in a schema-following base document, text preserved from a legacy document nor, under a structure-only change, text preserved from its base document, THEN the spec check SHALL report an error.

#### Scenario: prose-only feature

Given a new `## Export` feature with `Status: approved` and only a paragraph,
When the spec check runs,
Then it reports that the new feature must define requirement IDs.

#### Scenario: numbered feature stripped

Given a numbered base feature whose candidate removes all requirement IDs,
When the spec check runs,
Then it reports that the changed feature must define requirement IDs.

### CHECK-CONF-4: Unnumbered changes await cleanup review

WHEN an existing schema-following unnumbered feature changes its written text or status at the same path and anchor, the spec check SHALL list its `<path>#<anchor>` and candidate `status` under `changed unnumbered features`, reporting an error if its status changed and otherwise deferring meaning comparison to proof's independent `cleanup` review.

#### Scenario: cleanup candidate

Given an existing unnumbered feature with a prose correction, fixed link or deletion of obsolete commentary,
When the spec check runs with its status unchanged,
Then it lists the feature for cleanup review without requiring IDs, tests or a status assessment.

#### Scenario: changed status

Given an existing unnumbered feature whose status changes,
When the spec check runs,
Then it lists the feature and reports that cleanup must keep its status.

### CHECK-LEGACY-1: Legacy documents

WHILE a managed document without the schema is unchanged from the base, the spec check SHALL list it under `legacy
documents` and report no error for it or its features, a change to it requiring the schema.

#### Scenario: untouched legacy spec

Given a spec tree document without frontmatter that the change does not touch,
When the spec check runs,
Then it is listed as legacy and causes no error.

### CHECK-LEGACY-2: Conversion

WHEN a change converts a legacy document, the spec check SHALL accept features whose text and requirements the
legacy document already held without new tests, and report a changed feature still holding table-form requirements
as needing conversion.

#### Scenario: verbatim conversion

Given a legacy document converted with frontmatter, status lines and its wording unchanged,
When the spec check runs,
Then it reports no conformance error.

## Links and indexes
Status: implemented

### CHECK-LINK-1: Links

IF a relative link in a document does not resolve to a file or folder, its anchor matches no heading slug of the
target, its label differs from a linked spec's H1, or a non-index document links to a file outside the docs root that
is not Markdown, THEN the spec check SHALL report an error.

#### Scenario: link into code

Given a technical spec with a Markdown link to `../../../src/queue.py`,
When the spec check runs,
Then it reports that code and test links are forbidden.

### CHECK-LINK-2: Index entries and coverage

WHILE the root index follows the schema, the spec check SHALL report every managed document not reachable from it
through index links, every index line linking a document other than the root README overview entry without copying its summary, and every spec tree or domain
directory without its `README.md` index.

#### Scenario: unlisted spec

Given a new technical spec no index links,
When the spec check runs,
Then it reports the document's missing index coverage.

## Full-root document checking
Status: approved

This feature is the planned replacement for selective document discovery under Documents and the missing-schema
tolerance of `CHECK-LEGACY-1`. It does not change legacy feature wording or marker rules.

### CHECK-MANAGED-1: Discover all Markdown under the configured root

WHEN the spec check catalogs the configured specs root, it SHALL include every Markdown file beneath it regardless of directory, declared type or whether the file differs from the base.

#### Scenario: unchanged nested guide

Given an unchanged `handbook/guides/intro.md` without a type and `specs.root` set to `handbook`,
When the spec check catalogs the candidate,
Then it includes the guide for document validation.

### CHECK-MANAGED-2: Report files outside the allowed document set

IF a cataloged Markdown file under the specs root lacks its document kind's required frontmatter or is outside the allowed placement of a product, technical or overview spec, index or constitution, THEN the spec check SHALL report the file and its document error.

#### Scenario: no frontmatter on the base

Given a file without frontmatter exists under the specs root on both base and candidate,
When the spec check runs,
Then it reports the document error instead of listing the file only as tolerated legacy.

#### Scenario: unknown type

Given a Markdown file under the specs root declares `type: notes`,
When the spec check runs,
Then it reports the unsupported document kind.

#### Scenario: constitution and indexes are allowed

Given the constitution and indexes have their required frontmatter in their allowed locations,
When the spec check runs,
Then full-root document validation accepts them without requiring relocation into a spec tree.

## Configured code-root links
Status: approved

Code roots are the opt-in `specs.codeRoots` setting in
[Configuration](configuration.md#opt-in-code-roots).

### CHECK-CODE-1: Resolved targets are checked against code roots

WHERE code roots are configured, the spec check SHALL report each spec link whose resolved repository-relative file target is beneath a configured root, including Markdown targets.

#### Scenario: relative parent segments

Given `src` is a code root and a technical spec links through parent segments to `src/notes.md`,
When the spec check resolves and checks the link,
Then it reports the link into `src` despite the relative spelling and Markdown extension.

#### Scenario: adjacent directory is not a code root

Given `src` is the only code root and a spec has an otherwise valid link to `src-notes/guide.md`,
When the spec check runs,
Then the code-root rule does not reject the link to the distinct adjacent directory.

### CHECK-CODE-2: Existing link checks remain

WHEN the spec check applies the code-root rule, it SHALL preserve every existing link check for targets not excluded by that rule.

#### Scenario: unresolved Markdown target

Given code roots are configured and a spec links to a missing Markdown file outside them,
When the spec check runs,
Then it still reports the unresolved link.

#### Scenario: empty code roots

Given `specs.codeRoots` is an empty list and an otherwise valid link targets Markdown outside the docs root,
When the spec check runs,
Then the code-root rule adds no error and the existing link checks determine the result.

## Research
Status: implemented

### CHECK-RES-1: Research change constraints

WHERE the research rules are on, the spec check SHALL report edits of existing files under the research root,
deletions that leave files in their dated folder, and new files directly in the research root other than `README.md`.

#### Scenario: edited report

Given `research/2026-03-01-queue-load/report.md` on the base,
When a change edits that file,
Then the spec check reports that existing research is never edited.

#### Scenario: deleting a whole research folder

Given a dated research folder on the base,
When a change deletes every file in that folder,
Then the spec check passes.

#### Scenario: partial deletion of a research folder

Given a dated research folder with multiple files on the base,
When a change deletes one file and leaves another file in that folder,
Then the spec check reports that partial research folder deletion is not allowed.

#### Scenario: new loose research file

Given a change adds `research/notes.md`,
When the spec check runs,
Then it reports that the research root holds only `README.md` and dated folders.

## Contract checks
Status: implemented

### CHECK-KIND-1: Change against the Kind

WHERE `--contract FILE` is given, the spec check SHALL report a change that its contract's Kind does not allow: any
change for `hitl-decide`; a change outside the docs root other than the declared root README overview entry for `afk-spec` and `hitl-spec`; anything but exactly one new
`<research root>/<YYYY-MM-DD>-<slug>/` folder for `afk-research`; for `afk-deliver` with requirement IDs, a delivered
requirement not finishing `implemented`; and for `afk-deliver` without them, spec text outside structure-only
conversion, reviewed rewording of features staying `implemented`, reviewed meaning-preserving unnumbered cleanup
and the narrowly scoped whole-release SPLICE upgrade allowance below, or changed spec-marked tests outside that
upgrade's documented test adaptations preserving their proven requirements.

#### Scenario: afk-spec touching code

Given an `afk-spec` contract and a change to `src/app.py` and `docs/product-specs/app/a.md`,
When `splice.py specs --contract issue.md` runs,
Then it reports the source file as outside the specs root and the declared root README overview entry.

#### Scenario: root overview entry changed by spec work

Given an `afk-spec` contract and a change to the root README declared as the overview entry in the overview index,
When the spec check runs with that contract,
Then it permits that overview entry change while still rejecting unrelated paths outside the specs root.

#### Scenario: hitl-spec touching code

Given a `hitl-spec` contract and a change to `src/app.py` and `docs/product-specs/app/a.md`,
When `splice.py specs --contract issue.md` runs,
Then it reports the source file as outside the specs root and the declared root README overview entry.

#### Scenario: existing reviewed rewording and cleanup

Given a no-behavior-change delivery rewording a numbered feature that stays implemented or cleaning up an existing unnumbered feature without changing its meaning or status,
When the contract-aware check and proof run,
Then those existing exceptions remain eligible with their required mirrors or cleanup review respectively.

## SPLICE upgrade interface-adaptation checks
Status: implemented

This allowance implements [Specs and research](../../product-specs/factory/specs-and-research.md#project-spec-adaptations-in-splice-upgrades)
for the fixed whole-release upgrade template in
[Dependency upkeep](../../product-specs/factory/dependency-upkeep.md#splice-upgrade-integration-points).
It supplements the contract checks above only for those upgrades; other contracts retain their existing rules.
For these upgrades, `spec-review-missing` also covers absent or incomplete upgrade-wide evidence, and candidate
feature identifiers are valid review subjects alongside those in `changed implemented features` and
`changed unnumbered features`; the existing refusal code is extended, not replaced.

### CHECK-UPGRADE-1: Identify eligible upgrade spec edits

WHEN `--contract` names a fixed-template whole-release SPLICE upgrade whose scope includes project spec adaptations and whose references identify the intervening release notes, the spec check SHALL report each project spec text edit beyond the existing permitted edits as an interface-adaptation review candidate instead of a structure-only error.

#### Scenario: eligible upgrade

Given that upgrade contract and a project spec edit naming a replacement command from its release notes,
When the contract-aware spec check runs,
Then it lists the edited feature by path and anchor for interface-adaptation review without a structure-only error.

#### Scenario: no release-note source

Given a contract without references identifying the intervening release notes,
When the spec check sees a spec edit that existing contract rules prohibit,
Then it does not grant the upgrade allowance.

#### Scenario: unrelated dependency upgrade

Given an ordinary dependency upgrade rather than a whole-release SPLICE upgrade,
When the spec check sees a spec edit that existing contract rules prohibit,
Then it does not grant the upgrade allowance.

### CHECK-UPGRADE-2: Review evidence binds each edit to a named change

The upgrade's independent `interface-only` review evidence SHALL establish correctness and completeness by mapping all project adaptations to the intervening releases' documented old-to-new changes, identifying candidate spec features by path and anchor, accounting for affected configuration, workflow, code, test and spec references outside the diff, and explicitly finding that intended product behavior is preserved.

#### Scenario: several edits in one feature

Given a feature adapting both a configuration key and a workflow input,
When the independent reviewer records `interface-only`,
Then its evidence identifies the feature and the release-note changes for both edits and confirms unchanged product behavior.

#### Scenario: stale reference outside the diff

Given a documented command rename adapted in code but still named by an untouched technical spec,
When the reviewer checks the intervening mappings against the candidate project rather than only changed files,
Then the review identifies the omitted reference and cannot establish completeness.

### CHECK-UPGRADE-3: Proof requires the interface-adaptation verdict

IF a whole-release SPLICE upgrade lacks valid independent `interface-only` evidence for correctness and completeness, including any omitted reference, unsupported edit, intended behavior change or unverified mapping, THEN `lead proof` SHALL refuse with `spec-review-missing`.

#### Scenario: partial review

Given two candidate features and valid review evidence for only one,
When the upgrade Lead records proof,
Then proof refuses with `spec-review-missing`, naming the unreviewed feature.

#### Scenario: unsupported or behavior-changing edit

Given a candidate edit not supported by a named release-note interface change or changing specified product behavior,
When its upgrade proof is evaluated,
Then it cannot pass the required interface-only review and proof refuses with `spec-review-missing`.

#### Scenario: no spec edits is not a completeness finding

Given an upgrade with no reported spec-edit candidates and an affected stale spec outside its diff,
When proof is recorded without evidence accounting for that reference,
Then proof refuses with `spec-review-missing` rather than treating an empty candidate list as a complete adaptation.

#### Scenario: unavailable notes

Given an otherwise valid upgrade contract filed while notes could not be read,
When proof lacks verified mappings for the intervening releases,
Then proof refuses the unverified adaptations without treating note availability as a prerequisite to filing.

### CHECK-UPGRADE-4: Existing conformance stays enforced

The upgrade allowance SHALL preserve all other spec checks and proof requirements, including feature statuses, passing marked-test proof with no weakened requirements, reviewed unnumbered cleanup and the independent `mirrors` finding for a changed implemented feature, with one independent review permitted to establish both `interface-only` and `mirrors`.

#### Scenario: implemented feature needs both reviews

Given an implemented project feature adapted to a named interface change with valid `interface-only` evidence but no required `mirrors` verdict,
When the upgrade Lead records proof,
Then the existing implemented-feature review requirement still refuses it.

#### Scenario: missing implemented requirement test

Given a changed implemented feature with an interface adaptation and a requirement without a marked test,
When the spec check runs,
Then the existing conformance check still reports that requirement.

#### Scenario: combined independent review

Given one independent read-only review proving the full upgrade interface-only and each changed implemented feature mirrors its candidate code and passing marked tests,
When proof records both findings with that review as evidence,
Then both obligations pass without a second review or any waiver of test proof.

## Report
Status: implemented

### CHECK-OUT-1: Exit status

WHEN the spec check finishes, it SHALL exit 1 when `errors` is nonempty or the input cannot be read (printing
`{"error": ...}`), and 0 otherwise.

#### Scenario: clean change

Given a change whose specs follow every rule,
When `splice.py specs` runs,
Then `errors` is `[]` and the exit code is 0.

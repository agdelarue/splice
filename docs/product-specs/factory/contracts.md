---
type: product-spec
domain: factory
summary: "The contract form, its Kinds and what each may change, its approval, amendment, Tier and Budget, and how behavior changes and spec defects route through contracts."
implements: []
depends_on: ["docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/specs-and-research.md"]
---

# Contracts and kinds

Every delivered issue is a contract: a GitHub issue written by the Factory Assistant from SPLICE's contract form. It
states what and why, never how. The Assistant validates it, approves it with the authority its Kind needs, and
amends it when facts change. Who judges each criterion and how a human signs off are in
[Human gates](human-gates.md); spend against the Budget is in [Budget and usage](budget-and-usage.md).

[Exploration](exploration.md) specifies the planned successor to the decision route below. Its contract
rules replace the corresponding Kind, output, proof, routing and approval cases together, not the six-section form.

## Contract form
Status: implemented

A contract has exactly six sections, in order: Goal, Kind, Boundaries, Acceptance criteria, References, and Tier and
Budget. Validation proves structure and refuses criteria the lifecycle cannot honor; it grants nothing.

### CONTRACT-FORM-1: Six sections in order

WHEN a contract body is validated, approved or amended, the system SHALL refuse it with `invalid-contract` unless its sections are exactly Goal, Kind, Boundaries, Acceptance criteria, References, and Tier and Budget, in that order, under consistent level-two or level-three headings.

#### Scenario: out-of-order sections

Given a contract whose References section comes before its Acceptance criteria,
When the Assistant validates it,
Then validation refuses it with `invalid-contract`, naming the contract form's sections.

#### Scenario: extra Escalation section

Given a contract with an Escalation section between Boundaries and Acceptance criteria,
When the Assistant validates it,
Then validation refuses it, stating that Escalation is not a contract section.

### CONTRACT-FORM-2: The Kind carries the mode

IF a contract declares a Mode section, THEN the system SHALL refuse it, stating that the Kind's prefix is the mode.

#### Scenario: declared mode

Given a contract with a Mode section reading `AFK`,
When the Assistant validates it,
Then validation refuses it, stating that `hitl-` or `afk-` in the Kind is the mode.

### CONTRACT-FORM-3: Old work form refused for new revisions

IF a body uses the old work form (Outcome, Spec relation, Gates), THEN `validate`, `approve` and `amend` SHALL refuse it, naming the contract form.

#### Scenario: old work form

Given a new issue body with Outcome and Spec relation sections,
When the Assistant validates it,
Then validation refuses it with `invalid-contract`, naming the six sections of the contract form.

### CONTRACT-FORM-4: Approved old-form contracts keep moving

WHILE a contract approved in the old work form is open, the system SHALL let `status`, `proof`, `queue`, `shelve` and `complete` act on it.

#### Scenario: in-flight old contract

Given a Working contract approved in the old work form before an upgrade,
When its Lead records proof and queues,
Then both commands accept it, and the Assistant rewrites it into the contract form only through a normal amendment.

### CONTRACT-FORM-5: Boundaries parts

WHEN a contract is validated, the system SHALL refuse Boundaries that lack any of the Decided, In scope and Out of scope parts, naming the missing parts.

#### Scenario: no out of scope

Given a contract whose Boundaries list Decided and In scope only,
When the Assistant validates it,
Then validation refuses it, naming Out of scope.

### CONTRACT-FORM-6: Acceptance criteria table

WHEN a contract is validated, the system SHALL require one Acceptance criteria table `AC | Criterion | Judged by | Evidence` with at least one row, four nonempty cells per row and unique AC identifiers, every criterion being required.

#### Scenario: duplicate criterion

Given a contract whose table has two rows labeled AC-2,
When the Assistant validates it,
Then validation refuses it, naming the duplicate AC-2.

### CONTRACT-FORM-7: Criteria provable before merge

IF a required criterion can be proven only after merge, THEN `validate` and `approve` SHALL refuse the contract with `post-merge-evidence`, naming the criterion.

#### Scenario: post-merge criterion

Given a criterion requiring a metric observed once the change is merged,
When the Assistant validates the contract,
Then it is refused with `post-merge-evidence` naming that criterion.

### CONTRACT-FORM-8: Workflow-owned checks are not criteria

IF a required criterion names CI, the fast gate, premerge or the merged state as its proof, THEN the system SHALL refuse the contract with `invalid-contract`, naming the criterion.

#### Scenario: CI as a criterion

Given a criterion judged by `hard: CI` that requires a green CI run,
When the Assistant validates the contract,
Then validation refuses it, stating that the criterion assigns a workflow-owned gate.

### CONTRACT-FORM-9: Validation writes nothing

WHEN the Assistant runs `validate` on an issue or a candidate body, the system SHALL report the contract's revision, the `sha256:` digest of the exact body, and write nothing to GitHub.

#### Scenario: candidate amendment

Given a candidate body in a file for an issue in Input needed,
When the Assistant validates it with `--body`,
Then the result carries the candidate's revision and the issue, its labels and its lane are unchanged.

## Kinds
Status: implemented

Each contract declares one Kind; the prefix is the mode (`hitl-` works with the human in the Lead's own chat,
`afk-` works alone). Each Kind requires one acceptance criterion.

| Kind | Output | Required criterion |
|---|---|---|
| `afk-research` | One new research folder, through a PR | One naming the folder |
| `hitl-decide` | A decision record, one comment on the issue; no PR | One judged by `human: @login` accepting the decision record |
| `hitl-spec` | Spec changes under the specs root and to the declared root README overview entry, shaped with the human in the Lead's chat, through a PR | One judged by `human: @login` accepting the final spec diff on the proven head |
| `afk-spec` | Spec changes under the specs root and to the declared root README overview entry, through a PR | One judged by `agentic:` that the spec matches its source |
| `afk-deliver` | Code for approved requirements, or a change touching no specified behavior, through a PR | One judged by `hard: spec-conformance` naming requirement IDs, or one stating that no specified behavior changes |
| `afk-fix` | A fix and its regression test, through a PR | One requiring a regression test that fails before the fix and passes after |

### CONTRACT-KIND-1: Exactly one known Kind

WHEN a contract is validated, the system SHALL refuse a Kind other than `afk-research`, `hitl-decide`, `hitl-spec`, `afk-spec`, `afk-deliver` or `afk-fix`.

#### Scenario: missing kind

Given a contract whose Kind section reads `investigate`,
When the Assistant validates it,
Then validation refuses it, listing the six Kinds.

#### Scenario: spec shaping kind

Given a contract whose Kind section reads `hitl-spec`,
When the Assistant validates it,
Then validation accepts the Kind.

### CONTRACT-KIND-2: Required criterion per Kind

WHEN a contract is validated, the system SHALL refuse it unless its acceptance criteria include the criterion its Kind requires.

#### Scenario: deliver without conformance

Given an `afk-deliver` contract with neither a `hard: spec-conformance` criterion nor one stating that no specified behavior changes,
When the Assistant validates it,
Then validation refuses it with `invalid-contract`, naming the criterion `afk-deliver` needs.

#### Scenario: decide without human acceptance

Given a `hitl-decide` contract with no criterion judged by `human: @login` accepting the decision record,
When the Assistant validates it,
Then validation refuses it.

#### Scenario: spec shaping without human acceptance

Given a `hitl-spec` contract with no criterion judged by `human: @login` accepting the final spec diff on the proven head,
When the Assistant validates it,
Then validation refuses it with `invalid-contract`, naming the criterion `hitl-spec` needs.

#### Scenario: research without a folder

Given an `afk-research` contract whose criteria name no `research/<date>-<slug>/` folder,
When the Assistant validates it,
Then validation refuses it, naming the folder criterion.

### CONTRACT-KIND-3: Delivered requirements exist and are approved

WHERE an `afk-deliver` contract's spec-conformance criterion names requirement IDs, the system SHALL refuse the contract unless each ID belongs to an `approved` or `implemented` feature on the default branch.

#### Scenario: proposed requirement

Given an `afk-deliver` contract naming a requirement whose feature is `proposed` on the default branch,
When the Assistant validates it,
Then validation refuses it, naming that requirement ID.

### CONTRACT-KIND-4: Spec shaping states its area and goal

WHEN the Factory Assistant writes a `hitl-spec` contract, its instructions SHALL require the contract to state the area (the spec documents or features in play) and the goal, leaving the spec content to be shaped in the Lead's chat.

#### Scenario: reshaping a spec with the human

Given the human wants to reshape the export specs themselves with a Lead,
When the Assistant writes the `hitl-spec` contract,
Then its Boundaries name the export spec documents as the area and its Goal states the aim, without prescribing the requirements' wording.

## What each Kind may change
Status: implemented

The Lead's spec check with `--contract` and the lifecycle commands hold each Kind to its output.

### CONTRACT-CHANGE-1: Decisions produce no pull request

WHEN a Lead runs `queue` on a `hitl-decide` contract, the system SHALL refuse with `no-pr-kind`, directing it to complete the contract with its decision record.

#### Scenario: decide contract queued

Given a Working `hitl-decide` contract with recorded proof,
When its Lead runs `queue`,
Then the command refuses with `no-pr-kind`.

### CONTRACT-CHANGE-2: Only decisions complete without a pull request

IF a Lead runs `complete` on a contract that is not `hitl-decide`, or while its branch has an own diff or a pull request, THEN the system SHALL refuse with `not-evidence-only`.

#### Scenario: deliver contract completed directly

Given a Working `afk-deliver` contract,
When its Lead runs `complete`,
Then the command refuses with `not-evidence-only`, stating that the contract merges a pull request.

### CONTRACT-CHANGE-3: Spec contracts change the specs and overview entry page

IF an `afk-spec` contract's change touches a path outside the specs root other than the root README declared as the overview entry page, THEN the spec check with `--contract` SHALL fail, naming the paths.

#### Scenario: code in a spec change

Given an `afk-spec` contract whose branch also edits a source file,
When the Lead runs the spec check with `--contract`,
Then it fails, naming the source file.

#### Scenario: overview entry page stays aligned

Given an `afk-spec` contract whose overview part includes updating the root README declared in the overview index,
When the Lead runs the spec check with `--contract` after updating that entry page,
Then the root README change is permitted without permitting unrelated files outside the specs root.

### CONTRACT-CHANGE-9: Spec shaping changes the specs and overview entry page

IF a `hitl-spec` contract's change touches a path outside the specs root other than the root README declared as the overview entry page, THEN the spec check with `--contract` SHALL fail, naming the paths.

#### Scenario: code in a shaped spec change

Given a `hitl-spec` contract whose branch also edits a source file,
When the Lead runs the spec check with `--contract`,
Then it fails, naming the source file.

#### Scenario: overview, specs and constitution shaped together

Given a `hitl-spec` contract whose branch changes an overview page, a product spec, a technical spec, their indexes and the constitution,
When the Lead runs the spec check with `--contract`,
Then it reports no path outside the specs root.

#### Scenario: overview entry page shaped with the human

Given a `hitl-spec` contract whose branch updates the root README declared in the overview index,
When the Lead runs the spec check with `--contract`,
Then the root README change is permitted without permitting unrelated files outside the specs root.

### CONTRACT-CHANGE-4: Research adds one new folder

IF an `afk-research` contract's change touches anything other than one new research folder, THEN the spec check with `--contract` SHALL fail, naming the paths or folders.

#### Scenario: research edits code

Given an `afk-research` change that adds `research/2026-11-20-export-benchmarks/report.md` and edits a source file,
When the Lead runs the spec check with `--contract`,
Then it fails, naming the source file.

#### Scenario: two research folders

Given an `afk-research` change that adds two dated folders,
When the Lead runs the spec check with `--contract`,
Then it fails, stating that the Kind adds exactly one folder.

### CONTRACT-CHANGE-5: Delivered features finish implemented

WHERE an `afk-deliver` contract names requirement IDs, the spec check with `--contract` SHALL fail unless every named requirement's feature is `implemented` in the candidate.

#### Scenario: feature left approved

Given an `afk-deliver` contract naming REPORT-EXPORT-1 whose feature is still `approved` on the branch,
When the Lead runs the spec check with `--contract`,
Then it fails, stating that the delivered feature must finish implemented.

### CONTRACT-CHANGE-7: Fixes name what they restore or add

WHEN a Lead records proof for an `afk-fix` contract, the system SHALL refuse with `fix-requirements-missing` unless the results name requirement IDs restored from approved or implemented features on the default branch or added by the fix's own pull request, each mapped through every named scenario to a passing spec-marked test the fix adds or changes, or name `no-behavior-change`.

#### Scenario: fix proves an added requirement

Given a narrow fix whose pull request adds REPORT-EXPORT-3 with a named scenario and a passing test marked REPORT-EXPORT-3 that exercises it,
When the Lead records proof naming REPORT-EXPORT-3 in `requirements` and mapping its scenario to that test run,
Then proof accepts the added requirement without requiring it to exist on the default branch.

#### Scenario: fix proves added and restored requirements together

Given a fix restoring approved requirement REPORT-EXPORT-2 and adding REPORT-EXPORT-3 in its pull request, with every scenario of both requirements exercised by passing spec-marked tests added or changed by the fix,
When the Lead records proof naming both IDs in `requirements` and mapping each scenario to its passing test run,
Then proof accepts the restored and added requirements in the same record.

#### Scenario: fix without requirement

Given an `afk-fix` proof whose results name neither requirement IDs nor `no-behavior-change`,
When the Lead records it,
Then proof refuses with `fix-requirements-missing`.

#### Scenario: unmarked restored requirement

Given an `afk-fix` proof naming REPORT-EXPORT-2 while no test changed by the fix carries that marker,
When the Lead records it,
Then proof refuses, stating that REPORT-EXPORT-2 has no regression test marked in this fix.

#### Scenario: added requirement without a marked test

Given an `afk-fix` pull request adding REPORT-EXPORT-3 while no test added or changed by the fix carries that marker,
When the Lead records proof naming REPORT-EXPORT-3,
Then proof refuses with `fix-requirements-missing`.

#### Scenario: added requirement with a failing marked test

Given an `afk-fix` pull request adding REPORT-EXPORT-3 with a marked test whose run fails for its named scenario,
When the Lead records proof naming REPORT-EXPORT-3 and the failed required local command result,
Then the existing failed-local-command check refuses proof under its existing refusal code before requirement checks apply.

### CONTRACT-CHANGE-8: No-behavior-change fixes leave specs alone

IF an `afk-fix` proof names `no-behavior-change` while the fix's own diff changes a spec-marked test or spec text beyond structure and the text of features `implemented` both in their schema-following base document and in the candidate, THEN the system SHALL refuse it with `fix-requirements-missing`.

#### Scenario: CI fix

Given an `afk-fix` that repairs a broken workflow and changes no spec or spec-marked test,
When the Lead records proof naming `no-behavior-change`,
Then proof accepts it.

#### Scenario: hidden behavior change

Given an `afk-fix` naming `no-behavior-change` whose diff edits a spec-marked test,
When the Lead records proof,
Then proof refuses with `fix-requirements-missing`.

#### Scenario: implemented feature reworded

Given an `afk-fix` naming `no-behavior-change` whose diff rewords a feature that stays `implemented`, with the review verdict `mirrors` for it,
When the Lead records proof,
Then proof accepts it.

### CONTRACT-CHANGE-10: Spec contracts keep mirrored features implemented

WHEN an `afk-spec` change alters the text of a feature that was `implemented`, the system SHALL instruct its Lead to keep the feature `implemented` on an independent review's `mirrors` verdict and to set it `approved` or `proposed` on a `differs` verdict.

#### Scenario: rewrite of built behavior

Given an `afk-spec` rewriting an implemented spec to describe the behavior the code already has,
When its Lead prepares proof,
Then the instructions tell it to keep the rewritten features `implemented` on their `mirrors` verdicts.

#### Scenario: spec of new behavior

Given an `afk-spec` changing an implemented feature to describe behavior the code does not have,
When its Lead prepares proof,
Then the instructions tell it to set that feature `approved` or `proposed` on its `differs` verdict.

## No-behavior-change delivery spec boundaries
Status: implemented

### CONTRACT-CHANGE-6: No-behavior-change deliveries keep narrow spec exceptions

WHERE an `afk-deliver` contract names no requirement IDs, the spec check with `--contract` SHALL fail changed spec-marked tests or spec text except for structure-only conversion, reviewed rewording of features staying `implemented`, reviewed meaning-preserving unnumbered cleanup, and documented whole-release SPLICE upgrade adaptations defined in [Specs and research](specs-and-research.md#project-spec-adaptations-in-splice-upgrades), with test edits eligible only under that upgrade exception while preserving the requirements they prove.

#### Scenario: structure added

Given such a change that adds frontmatter, feature headings and status lines to a legacy spec,
When the Lead runs the spec check with `--contract`,
Then it passes.

#### Scenario: wording changed

Given the same change also rewording one sentence of the legacy spec it converts outside a qualifying whole-release SPLICE upgrade,
When the Lead runs the spec check with `--contract`,
Then it fails, naming the file.

#### Scenario: implemented feature reworded

Given such a change rewording a feature `implemented` in a spec that already followed the schema, the feature staying `implemented`,
When the Lead runs the spec check with `--contract`,
Then it passes and lists the feature under `changed implemented features` for proof's review verdict.

#### Scenario: existing unnumbered cleanup

Given an existing unnumbered feature whose cleanup preserves every behavior's meaning and its status,
When proof includes its independent cleanup verdict,
Then the existing cleanup exception remains available without new IDs or tests.

#### Scenario: documented upgrade adaptation

Given a fixed-template whole-release SPLICE upgrade adapting a project spec to a documented interface rename,
When the check evaluates the spec edit,
Then it is eligible for the upgrade's independent correctness and completeness review, not an unrestricted spec-edit permission.

#### Scenario: upgrade adapts a marked integration test

Given a whole-release SPLICE upgrade whose documented command rename affects a marked project integration test,
When that test is adapted without weakening its requirement or scenario proof,
Then the edit is eligible only under the upgrade's independent correctness and completeness review and still needs a passing marked-test run.

## Overview scope in spec contracts
Status: implemented

Overview pages and the root README entry page are specs, not a new output Kind. The existing Kind restrictions
apply to them: `hitl-decide` records decisions without editing pages, `afk-spec` authors them, `hitl-spec` shapes
them with the human, `afk-deliver` keeps them aligned while delivering approved behavior, and `afk-fix` corrects them
within its authorized narrow fix;
`afk-research` still changes only its new research folder.

### CONTRACT-OVERVIEW-1: State the overview's part

The system SHALL instruct the Factory Assistant to state each spec contract's overview part in its existing Boundaries, defaulting to `none` when the human chooses no new overview material.

#### Scenario: new feature without overview material

Given a human-approved new feature whose spec contract adds no overview material,
When the Assistant writes the contract,
Then its Boundaries state the overview part as `none`, without adding a contract section or Kind.

#### Scenario: spec shaping states its overview part

Given a human who wants to shape a product spec live with a Lead,
When the Assistant writes the `hitl-spec` contract,
Then its Boundaries state the overview's part, `none` when the human chooses no new overview material.

### CONTRACT-OVERVIEW-2: None does not waive alignment

The system SHALL instruct authors that an overview part of `none` excludes new overview material but never waives updating or confirming pages already covering a changed product or technical spec.

#### Scenario: existing description changes

Given a spec contract with overview part `none` changing behavior already described by an overview page,
When its Lead performs the spec work,
Then the existing description is updated or confirmed in proof rather than left unchecked.

## Contract proposal review
Status: implemented

Review concerns a durable issue, not a detached chat draft. The Assistant's presentation rules are in
[Factory Assistant](factory-assistant.md#contracts-and-approval); filing is defined in
[Delivery lifecycle](lifecycle.md#filing-contracts). Review does not change who may approve each Kind.

### CONTRACT-REVIEW-1: Every proposal has an issue-linked card

WHEN a contract of any Kind is presented for review, the system SHALL identify its already-filed issue by number and link on a summary card retaining the one-screen contract summary ahead of any recorded delivery rows.

#### Scenario: successful proposal

Given a valid contract of any Kind has been filed in Draft,
When its review card is presented,
Then the card names and links that issue, rather than an unfiled draft.

#### Scenario: reviewing an existing delivery

Given a filed contract beyond Draft or whose issue has closed,
When its review card is presented,
Then the card identifies that same issue and summarizes its current contract before its recorded delivery facts, without requiring a move back to Draft.

### CONTRACT-REVIEW-2: Human replies are recorded as decisions

WHEN the human approves, requests changes, holds, rejects or gives dispatch go for a proposal in chat, the Factory Assistant's instructions SHALL require recording that decision on the same issue through the applicable lifecycle checkpoint or issue decision comment with its authority and a decision summary, keeping no copy of the reply or its chat source in a public record or private local state.

#### Scenario: sourced approval and go

Given a filed proposal the human approves in a chat reply and separately says to dispatch,
When the Assistant records those decisions,
Then the issue records each decision with its own decision summary and no chat route or reply text, approval names the exact validated revision and dispatch still requires explicit go for that issue in the current conversation.

#### Scenario: approval without go

Given a human chat reply approving a proposal without authorizing dispatch,
When the Assistant records the approval under the applicable authority,
Then the approval's decision summary is retained on that issue and no dispatch is authorized by approval alone.

### CONTRACT-REVIEW-3: Hold keeps the proposal

WHEN the human holds a newly filed proposal, the Factory Assistant's instructions SHALL require retaining that same issue in Draft without approving or dispatching it.

#### Scenario: held proposal

Given a proposal in Draft,
When the human replies "hold this for later",
Then the hold and its decision summary are recorded on that issue, which remains in Draft without approval or dispatch.

### CONTRACT-REVIEW-4: Rejection is not delivery

WHEN the human rejects a proposal, the Factory Assistant's instructions SHALL require closing that same issue as not planned with the rejection reason and removing its delivery Project item.

#### Scenario: rejected proposal

Given a filed proposal the human rejects with a reason,
When the Assistant records the rejection and its decision summary,
Then the issue is closed as not planned with that reason, its Project item is removed and it is Closed, not delivered rather than Done.

## Approval and amendment
Status: implemented

`approve` re-runs every validation check and records who approved the exact revision and on what source. The
human never writes a contract; the Assistant writes every one.

| Kind | Approved by |
|---|---|
| `afk-research`, `hitl-decide`, `hitl-spec` | The human, by a chat reply to the issue-linked contract review card (`--authority human`) |
| `afk-spec`, `afk-deliver`, `afk-fix` | The Assistant itself, citing the acceptance it traces to (`--authority assistant`) |
| Any Kind, under a scoped delegation | The Assistant (`--authority delegated-assistant --delegation SCOPE`) |
| The full-run failure contract | Its reporter (`--authority full-failure-reporter`) |

### CONTRACT-APPROVE-1: Approval of the exact revision

WHEN the Assistant runs `approve`, the system SHALL refuse with `revision-mismatch` unless the named revision is the issue's current body, and with `approval-missing` unless a source and an authority are given.

#### Scenario: body edited after validation

Given a contract validated at one revision and edited afterwards,
When the Assistant approves the earlier revision,
Then `approve` refuses with `revision-mismatch`, naming the current revision.

### CONTRACT-APPROVE-2: The human approves research, decisions and spec shaping

WHEN the Assistant would approve an `afk-research`, `hitl-decide` or `hitl-spec` contract, the Factory Assistant skill SHALL require a human chat reply approving the exact validated revision, either shown on its issue-linked review card or produced by all and only the precise edits that reply approves to the reviewed contract, as the source for `--authority human`.

#### Scenario: decide contract drafted

Given a filed `hitl-decide` contract whose CLI-generated review card has been shown in plain chat,
When the Assistant would approve it,
Then it records the session as the source with a summary of the approval without a review form, and approval alone grants no dispatch go.

#### Scenario: spec shaping contract drafted

Given a filed `hitl-spec` contract whose CLI-generated review card has been shown in plain chat,
When the Assistant would approve it,
Then it records the session as the source with a summary of the human's approval rather than approving it as the Assistant.

#### Scenario: precise edits approved for dispatch

Given an unstarted reviewed spec-shaping contract and a reply approving specified edits and explicit dispatch go,
When the Assistant verifies only those edits and validates the amended revision,
Then that reply sources human approval of the exact amended revision without a second reply.

### CONTRACT-APPROVE-3: Self-approval only for traced Kinds

IF the Assistant approves with `--authority assistant` a contract whose Kind is not `afk-spec`, `afk-deliver` or `afk-fix`, THEN the system SHALL refuse with `approval-missing`.

#### Scenario: assistant approves research

Given an `afk-research` contract,
When the Assistant runs `approve --authority assistant`,
Then it is refused with `approval-missing`, directing the Assistant to show the contract to the human.

#### Scenario: assistant approves spec shaping

Given a `hitl-spec` contract,
When the Assistant runs `approve --authority assistant`,
Then it is refused with `approval-missing`, directing the Assistant to show the contract to the human.

#### Scenario: traced spec contract

Given an `afk-spec` contract whose References cite the human's accepted request,
When the Assistant runs `approve --authority assistant --source URL` with a same-repository URL for that acceptance,
Then the contract becomes Approved with the approval recorded.

### CONTRACT-APPROVE-4: Delegated approval names its delegation

IF the Assistant approves with `--authority delegated-assistant` without stating the scope of the human's delegation, THEN the system SHALL refuse with `approval-missing`.

#### Scenario: missing delegation

Given a contract within a delegation the human gave earlier,
When the Assistant approves it as `delegated-assistant` without `--delegation`,
Then `approve` refuses with `approval-missing`.

### CONTRACT-APPROVE-5: The failure reporter approves only its own contract

IF `approve` runs with `--authority full-failure-reporter` on a contract that is not an `afk-fix` carrying the full-run failure label, THEN the system SHALL refuse with `approval-missing`.

#### Scenario: reporter approves another issue

Given an `afk-deliver` contract without the `ci-full-failure` label,
When an approval names the `full-failure-reporter` authority,
Then it is refused with `approval-missing`.

### CONTRACT-APPROVE-6: A Kind change is an amendment

IF the Kind of a contract differs from its previously approved revision without a recorded approved amendment, THEN `approve` SHALL refuse with `kind-change`.

#### Scenario: fix becomes decide

Given an approved `afk-fix` contract whose body is rewritten with Kind `hitl-decide`,
When the Assistant re-approves it without amending,
Then `approve` refuses with `kind-change`.

### CONTRACT-APPROVE-7: Amendments in Draft or Input needed

WHEN the Assistant amends a contract, the system SHALL accept the amendment only in Draft or Input needed, with the current revision, a validated new body and its approval source, replace the body with exactly that digest, and record which criteria the change affects.

For a started Lead's contract or Budget change, the approval source is the answer record of the human's reply to
that Lead's own native form while in Input needed; a cited clarification is not an amendment or approval.

#### Scenario: steering a paused delivery

Given a Lead paused in Input needed with its human answer recorded by its decision summary and a validated new body reflecting that answer,
When the Assistant runs `amend --body FILE --contract OLD --approval LINK`,
Then the issue body becomes the new revision and the amendment record lists the affected criteria the Lead must prove again.

#### Scenario: amending a running delivery

Given a contract whose Lead is Working,
When the Assistant runs `amend`,
Then the command refuses, and the Lead must pause first.

#### Scenario: clarification used as expansion approval

Given a cited agent clarification but no recorded human answer authorizing boundary expansion,
When the Assistant tries to amend a started contract using that clarification,
Then amendment refuses with `approval-missing` and preserves the existing body and Lead ownership.

### CONTRACT-APPROVE-8: Unapproved edits stop the lifecycle

IF a contract body is edited other than through `amend` or a history repair attested on the issue, THEN every later lifecycle command on that issue SHALL refuse with `revision-mismatch`.

#### Scenario: hand edit

Given a Working contract whose body someone edits on GitHub,
When its Lead runs `proof`,
Then proof refuses with `revision-mismatch`.

#### Scenario: attested repair of an Approved body

Given an Approved contract whose body a history repair changed and attested,
When the Assistant runs `status`,
Then the new revision is reported unapproved and approving it again is allowed rather than refused with `revision-mismatch`.

## Tier and Budget
Status: implemented

Every contract declares `<tier>, <AI credits>`, for example `standard, 600`. The Tier names the complexity and
criticality of the work (and, with execution profiles, its model), never a reasoning effort; the Budget is the
AI credits the delivery may spend. `routine` means low complexity and low risk: wording, guidance and small
changes. `standard` covers usual features and fixes. `critical` covers key decisions, hard problems, high stakes
and every `hitl-` contract.

### CONTRACT-TIER-1: Tier and Budget required

WHEN a contract is validated, approved or amended, the system SHALL refuse it with `invalid-contract` unless its Tier and Budget section reads `<tier>, <AI credits>` with a known tier and a positive whole number of credits.

#### Scenario: missing budget

Given a contract whose Tier and Budget section reads `standard`,
When the Assistant validates it,
Then validation refuses it, showing the `<tier>, <AI credits>` form.

#### Scenario: unknown tier

Given a contract declaring `urgent, 300` in a repository whose tiers are routine, standard and critical,
When the Assistant validates it,
Then validation refuses it, listing the known tiers.

### CONTRACT-TIER-2: Human-in-the-loop Kinds are Tier critical

WHERE a contract's Kind starts with `hitl-`, the system SHALL refuse any Tier other than `critical`, after resolving legacy aliases.

#### Scenario: standard decide

Given a `hitl-decide` contract declaring `standard, 600`,
When the Assistant validates it,
Then validation refuses it, stating that it needs Tier critical.

#### Scenario: legacy critical decide

Given an existing `hitl-decide` contract declaring `high, 600`,
When the Assistant validates it,
Then its Tier resolves to critical and satisfies the Kind's tier rule.

### CONTRACT-TIER-3: Default tiers

WHERE the repository configures no execution profiles, the system SHALL accept the tiers `routine`, `standard` and `critical`, with budget ranges of 25 to 200, 150 to 800 and 250 to 3500 AI credits respectively and no model.

#### Scenario: default ranges

Given a repository without execution profiles,
When the Assistant validates contracts declaring `routine, 120`, `standard, 600` and `critical, 1000`,
Then validation accepts each, reporting no model and the respective ranges 25 to 200, 150 to 800 and 250 to 3500.

### CONTRACT-TIER-4: A Budget outside its range needs a reason

IF a contract's Budget lies outside its Tier's range, THEN `approve` and `amend` SHALL refuse with `invalid-budget` unless `--budget-reason` is given, which they record with the approval.

#### Scenario: large budget

Given a `standard, 1200` contract with the standard range 150 to 800,
When the Assistant approves it without `--budget-reason`,
Then `approve` refuses with `invalid-budget`, naming the range.

#### Scenario: reason recorded

Given the same contract,
When the Assistant approves it with `--budget-reason` explaining the size,
Then the approval record carries that reason.

### CONTRACT-TIER-5: Budget rationale stays out of the contract

WHEN the Factory Assistant sets a contract's Budget, its instructions SHALL require it to size the Budget from the Tier's range and the recorded usage of comparable deliveries and to explain the figure in its review message, never in the contract body.

#### Scenario: explained budget

Given the Assistant proposing `standard, 600` for a feature,
When it presents the contract,
Then its message cites comparable deliveries' recorded usage, and the Tier and Budget section holds only `standard, 600`.

### CONTRACT-TIER-6: Tier meanings in the form and guidance

The contract form's help text and the contract-writing instructions SHALL describe tiers by their complexity and criticality meanings, with routine for low-complexity low-risk wording, guidance and small changes, standard for usual features and fixes, and critical for key decisions, hard problems, high stakes and every `hitl-` contract.

#### Scenario: choosing a tier

Given a person reading the contract form and the Assistant's sizing guidance,
When they choose a tier,
Then both sources explain routine, standard and critical with those meanings rather than reasoning-effort values.

### CONTRACT-TIER-7: New contracts use canonical names

WHEN the Factory Assistant writes a new contract or an amended contract body, its instructions SHALL require the canonical tier name rather than a legacy alias.

#### Scenario: amending a legacy contract

Given a contract declaring `medium, 600`,
When the Assistant prepares an amendment without changing its tier or budget,
Then the amended Tier and Budget section reads `standard, 600`.

### CONTRACT-TIER-8: Existing contracts read through aliases

WHEN the system reads an existing contract, it SHALL resolve tier names `low`, `medium` and `high` to `routine`, `standard` and `critical` respectively before applying the configured-tier, Kind and budget rules.

#### Scenario: existing contracts keep their ranges

Given existing contracts declaring low, medium and high and no execution profiles,
When the system reads their Tier and Budget,
Then they resolve to routine, standard and critical with ranges 25 to 200, 150 to 800 and 250 to 3500 respectively, without rewriting the issue bodies or their revisions.

#### Scenario: alias cannot bypass configured tiers

Given execution profiles configuring routine and critical only and an existing contract declaring `medium, 600`,
When the Assistant validates it,
Then validation refuses the unknown resolved tier standard rather than using a default model or range.

## Behavior change route
Status: implemented

The Assistant classifies each request by what is broken or newly wanted, not merely by whether a requirement
already exists. Narrow fixes and small behavior corrections can add requirements in the same pull request;
redesigns and new features still go spec first, with a decision first for anything undecided, unless the human
shapes the spec text themselves with a Lead in a `hitl-spec` contract.

### CONTRACT-ROUTE-1: Decided behavior goes spec, then deliver

WHEN a requested redesign or new feature is already decided by an accepted source (the human's request, an approved PRD, an accepted research recommendation or a decision record) and the human does not want to shape its spec text themselves, the Factory Assistant's instructions SHALL require it to file an `afk-spec` contract citing that source in References, followed by `afk-deliver` contracts for the requirement IDs it approves.

#### Scenario: decided request

Given the human asks for CSV export with the columns in on-screen order,
When the Assistant writes the contracts,
Then the first is an `afk-spec` whose References cite the human's message, and the `afk-deliver` contracts follow once it merges.

#### Scenario: redesign is not a fix

Given a request to replace the export model with a newly decided design rather than correct a narrow defect,
When the Assistant writes the contracts,
Then it chooses `afk-spec` followed by `afk-deliver`, not `afk-fix`.

### CONTRACT-ROUTE-2: Decide only what is undecided

WHERE a requested behavior change leaves something about what the product does undecided and the human does not want to shape its spec text themselves, the Factory Assistant's instructions SHALL require it to file a `hitl-decide` contract first and draft the `afk-spec` contract from its decision record once it completes.

#### Scenario: open design choice

Given a request whose export format is not yet decided,
When the Assistant writes the contracts,
Then it files a `hitl-decide` contract first and the `afk-spec` contract only after the decision record is accepted.

### CONTRACT-ROUTE-3: Narrow corrections can specify and fix together

WHEN a request describes something broken that needs a narrow fix or small behavior correction with no undecided product choice, the Factory Assistant's instructions SHALL require it to choose `afk-fix`, allowing requirements for that correction to be added and proven in the same pull request.

#### Scenario: broken behavior lacks a requirement

Given a reproduced defect needing a small, decided behavior correction for which no requirement exists,
When the Assistant writes the contract,
Then it chooses one `afk-fix` covering the missing requirement, its correction and regression proof rather than requiring separate spec and delivery contracts.

### CONTRACT-ROUTE-4: The human shapes spec text in a spec shaping contract

WHERE the human wants to shape a change's spec text themselves, the Factory Assistant's instructions SHALL require it to file a `hitl-spec` contract with no `hitl-decide` first, its code following in `afk-deliver` or `afk-fix` contracts for the approved requirements it leaves.

#### Scenario: human shapes an undecided spec

Given the human wants to work out the export spec's wording with a Lead while its format is still undecided,
When the Assistant writes the contracts,
Then it files a `hitl-spec` contract without a `hitl-decide` first, and the `afk-deliver` contracts follow once it merges.

## Spec defects
Status: implemented

A spec found wrong, missing or contradictory during delivery is fixed through the contract, never on the Lead's
own authority.

### CONTRACT-DEFECT-1: A spec defect needs authority, not a unilateral edit

IF a Lead finds the spec governing its work wrong, missing or contradictory, THEN the Delivery Lead's instructions SHALL require a cited clarification while Working only when existing authority can settle it, routing corrections needing changed intent, expanded boundaries or a choice between Decided points straight to the direct-human Input needed sequence without first asking the Assistant or editing on its own authority.

#### Scenario: spec gap found in a fix

Given an `afk-fix` investigation that finds no requirement covering the broken behavior,
When the Lead classifies it,
Then the Lead leaves the spec unchanged, asking the Assistant only if existing authority can settle it and going straight to the human pause sequence if adding the missing requirement needs a contract expansion.

### CONTRACT-DEFECT-2: The fix rides in the same pull request

WHEN correcting a spec defect requires expanding the delivery contract, the Factory Assistant's instructions SHALL require it to amend from the human answer recorded in the paused Lead's chat so the authorized spec fix rides in that pull request, with a `hitl-decide` prerequisite only for an undecided product decision.

#### Scenario: contradictory requirement

Given an `afk-deliver` Lead whose clarification establishes the desired correction but whose contract excludes spec edits,
When the Assistant handles the pause,
Then it amends only after the Lead's native form obtains and records human approval of that expansion, and the same Lead resumes and fixes the spec in its pull request.

## Boundaries
Status: implemented

Boundaries carry every limit: Decided (the human's decisions with their sources), In scope and Out of scope. There
is no separate escalation section.

### CONTRACT-BOUND-1: Outside the boundaries is a pause

IF the Lead's work needs anything outside the contract's Boundaries, or the goal cannot be reached within them after trials, THEN the delivery instructions SHALL require the Lead's direct-human Input needed sequence instead of crossing those boundaries.

#### Scenario: fix crossing a boundary

Given an `afk-fix` whose only fix would change a service the Boundaries list as out of scope,
When the Lead finds it,
Then it pauses for boundary expansion, notifies the Assistant, and opens its own native form with the options and recommendation without crossing the boundary.

### CONTRACT-BOUND-2: Decided is not reopened

WHILE a decision is listed under Decided, the delivery instructions SHALL require the Lead to build on it and never reopen it unless the human does.

#### Scenario: decided format

Given a contract whose Decided part says CSV only,
When the Lead works,
Then it builds CSV export and does not propose other formats.

### CONTRACT-BOUND-3: Separate model sessions are a permission

WHERE a Lead delegates model work, the delivery instructions SHALL require it to use only sub-agents that inherit its model unless the Boundaries authorize a separate model session naming its model.

#### Scenario: no authorized separate session

Given a contract whose Boundaries authorize no separate model session,
When the Lead needs an independent review,
Then it runs the review in a sub-agent that inherits its model.

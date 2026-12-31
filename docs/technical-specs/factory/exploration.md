---
type: technical-spec
domain: factory
summary: "Topic files, contract checks, evidence, isolation and release boundaries for Exploration."
implements: ["EXP-TALK-1", "EXP-TALK-2", "EXP-TALK-3", "EXP-TALK-4", "EXP-TALK-5", "EXP-TALK-6", "EXP-TALK-7", "EXP-TALK-8", "EXP-TALK-9", "EXP-TALK-10", "EXP-BOARD-1", "EXP-BOARD-2", "EXP-BOARD-3", "EXP-BOARD-4", "EXP-BOARD-5", "EXP-BOARD-6", "EXP-BOARD-7", "EXP-BOARD-8", "EXP-TRY-1", "EXP-TRY-2", "EXP-TRY-3", "EXP-TRY-4", "EXP-TRY-5", "EXP-TRY-6", "EXP-TRY-7", "EXP-TRY-8", "EXP-TRY-9", "EXP-TRY-10", "EXP-EDIT-1", "EXP-EDIT-2", "EXP-END-1", "EXP-END-2", "EXP-END-3", "EXP-END-4", "EXP-END-5", "EXP-END-6", "EXP-SPEC-1", "EXP-SPEC-2", "EXP-SPEC-3", "EXP-SPEC-4", "EXP-SPEC-5", "EXP-SPEC-6", "EXP-SPEC-7", "EXP-SPEC-8", "EXP-SPEC-9", "EXP-SPEC-10", "EXP-VIEW-1", "EXP-VIEW-2", "EXP-VIEW-3", "EXP-VIEW-4", "EXP-VIEW-5", "EXP-VIEW-6", "EXP-ADOPT-1", "EXP-ADOPT-2", "EXP-ADOPT-3", "EXP-ADOPT-4", "EXP-ADOPT-5"]
depends_on: ["docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/spec-check.md", "docs/technical-specs/factory/delivery-records.md", "docs/technical-specs/factory/command-line.md", "docs/technical-specs/factory/pinned-execution.md", "docs/technical-specs/factory/ci-queue.md"]
---

# Exploration interfaces

These contracts implement [Exploration](../../product-specs/factory/exploration.md). They extend
[Command line](command-line.md), [Delivery records](delivery-records.md) and [Spec check](spec-check.md)
as a coordinated target. An older pin continues to enforce its own interfaces.

## Guidance and assignment
Status: implemented

### EXI-ROLE-1: One source for exploration guidance

The installed Assistant and Worker instructions SHALL share `splice-exploration` for challenge, alternatives, proportional trials, decision checks and handoff without transferring write or dispatch privileges.

#### Scenario: try a conversation first

Given a host with shared guidance but no exploration lifecycle support,
When the Assistant compares approaches,
Then it can recommend the next question without starting an unsupported assignment, editing files or waiting on an investigation.

### EXI-ROLE-2: Route by verified Kind

WHEN the Worker verifies its assignment, `splice-delivery-lead` SHALL load `splice-exploration` for `hitl-explore` and exploration edits, `splice-spec-authoring` for research, specification, delivery and fixes, and relevant project skills for delivery and fixes, without depending on issue instructions.

#### Scenario: distinguish two fixes

Given the Assistant uses `splice-factory-assistant` and the Worker owns only its issue,
When the Worker reads the contract,
Then it uses `splice-exploration` for exploration and agreed edits, `splice-spec-authoring` for research, both spec Kinds, delivery and fixes, and applicable project skills for delivery and fixes.

#### Scenario: common support is not role exchange

Given either role needs the contract, lifecycle or command guidance,
When it consults `splice-github-issues`, `splice-delivery-workflow` or `splice-cli`,
Then only the Assistant maintains issues and starts Workers; settings, preferences and upgrade review remain Assistant tasks, authorized setup work uses `splice-setup` and `splice-init` remains separate.

### EXI-ROLE-3: One writer per topic

WHEN reserving or starting a topic writer, the lifecycle SHALL exclude competing assignments for that repository and stable topic across worktrees until ownership is released.

#### Scenario: simultaneous edit and exploration

Given both proposals observed an unowned topic,
When dispatches race,
Then only one can reserve it, including through Input needed and Merging, and an unavailable ownership check cannot grant the second writer access.

### EXI-ROLE-4: Commissioned evidence

WHEN coordinating independent research, the Assistant SHALL keep the requesting topic, question and assignment associated with the commissioned result through return, respecting private routing, the human wait and named-folder access rules.

#### Scenario: the same question in two chats

Given two topics studying the same interaction and only one authorized requester,
When the requesting Worker lacks a reference to the folder,
Then the result goes to neither chat until the requester's recorded authority covers the folder and contact is allowed, and then only to the requester.

## Project files
Status: implemented

Names for topics, designs, experiments and variants match `[a-z][a-z0-9]*(?:-[a-z0-9]+)*`.
Topics name needs, not issues, sessions or solutions. Distinguish collisions with another word.
Git, not filenames, identifies versions.

### EXI-FILE-1: Stable scope

WHEN checking an exploration change, the contract-aware check SHALL admit only authorized regular board and design files in `explorations/boards/<topic>/` and, for `hitl-explore` only, experiments in `explorations/spikes/<topic>/<experiment>/` under the naming rules, retaining the same need-based topic name across sessions and title changes.

#### Scenario: a rename crosses the boundary

Given a valid destination but a source in another topic, product, configuration, constitution, specs or installed tooling,
When validating all sides of the diff including deletions and untracked changes,
Then the check identifies the forbidden path, as it does for an escaping link, noncanonical path or symlink.

#### Scenario: title changes

Given a renamed proposal,
When the Worker revises the title,
Then the topic stays stable across sessions and the files remain project-owned outside spec indexes and dated research.

#### Scenario: reverse boundary

Given an ordinary delivery or defect correction adding a prototype under the spike tree,
When checking the contract,
Then the path is refused outside authorized exploration, just as a spec assignment cannot update the board.

### EXI-FILE-2: Board schema

The topic's sole `thinking.md` SHALL carry one title of the form `Topic title: product thinking`, Goal, optional Principle, Current thinking, Open questions, Decisions, Research and evidence and, when designs exist, Designs.

#### Scenario: focus is not a state machine

Given an open question summarized with a next step and details of alternatives, findings and limits,
When the Worker marks it In focus alongside another question,
Then both are in focus independent of expansion, and subsequent removal of both focus labels leaves a valid board.

### EXI-FILE-3: Complete design set

WHEN validating the topic, the checker SHALL require every `design-<name>.md` in the board's directory to have its own title, a link back to the relevant thinking and an entry in the board's Designs section with a relative link and a sentence describing its scope, with no missing targets.

#### Scenario: linked but untitled

Given Designs describes and links to both alternatives and both link back to the relevant thinking,
When all links resolve but the second file has no title of its own,
Then validation rejects the topic and identifies the untitled file even though its board entry names it.

#### Scenario: omitted competitor

Given two alternatives and a complementary design,
When one lacks a relative entry, description or link back to the relevant thinking, or a target is missing,
Then validation identifies the gap; review checks that adjacent explanations distinguish alternatives from dependencies without implying acceptance.

### EXI-FILE-4: Identity across revisions

WHEN a decision moves or changes, its board-local reference SHALL remain unique and permanently reserved with replacement decisions identifying what they supersede.

#### Scenario: reorganize decisions

Given two boards each with D3,
When one board moves D3 and later reverses it,
Then its D3 still identifies the earlier choice and reason under that topic, a new reference replaces it and the other board is unaffected.

### EXI-FILE-5: Portable experiment

WHEN retaining a spike, the Worker SHALL provide a `README.md` linked from the relevant question or decision and linking back, with opening or running instructions, conditions, workload where relevant, result and limitations.

#### Scenario: compare alternatives

Given mockups and a measured trial,
When checking the retained files,
Then `mockup.html`, `mockup.svg` or `mockup.png` and `mockup-<variant>` with those extensions, `prototype.<ext>` or `benchmark.<ext>` with language extension, `results.csv` and supporting `src/`, `assets/`, `data/` are recognized, but missing conditions fail review.

#### Scenario: retire a trial

Given a choice references a part of a reviewed experiment,
When the experiment is deleted,
Then review requires a working historical revision and part reference beside the surviving reasoning instead of a dangling current link.

### EXI-FILE-6: Recognizable artifacts

WHEN keeping experiment artifacts, the Worker SHALL use `mockup.html`, `mockup.svg` or `mockup.png` for a single mockup, `mockup-<variant>` with those extensions for alternatives, `prototype.<ext>` or `benchmark.<ext>` with the language extension for runnable work, `results.csv` for measurements and `src/`, `assets/` or `data/` for supporting files.

#### Scenario: two alternatives

Given two HTML layouts and a timing comparison,
When preparing publication,
Then `mockup-owner.html`, `mockup-status.html` and `results.csv` distinguish the alternatives and measurements; a versioned `mockup_2.html` needs correction.

### EXI-FILE-7: Durable selection

WHEN a choice refers to part of a spike, the Worker SHALL preserve beside the decision an accessible reference to that exact part at the reviewed revision through publication, refinement and removal, verifying the historical link and self-contained reasoning before replacing or removing the artifact.

#### Scenario: retired grouping

Given only the grouping in a mockup was chosen,
When the current artifact is replaced and later deleted,
Then the board retains the original grouping reference, reason and evidence limits; a branch link, inaccessible revision or reference to the whole mockup cannot pass.

### EXI-FILE-8: No partial decision

WHEN proving a board decision update under either exploration route, proof SHALL require the entire authorized update and repeated consistency check against the current contract, refusing a partial application or reliance on a reopened answer.

#### Scenario: second design excluded

Given the agreed edit names only the board but recording a choice requires another file,
When the Worker compares the proposed result with the agreement,
Then neither editing the extra file nor omitting its required update passes; an approved amendment must precede the expanded update and fresh check.

## Contracts and proof routes
Status: implemented

The six sections and judges remain. The table defines the additional information within those sections;
it does not prescribe a new section, a confirmation phrase or a serialization.

| Case | Boundaries and References | Required evidence |
|---|---|---|
| `hitl-explore` | One topic, limits, permitted endings (publish, keep nothing or either), shared input if resuming | Checks and human confirmation of the actual disposition; evidence for the selected ending below |
| Exploration edit under `afk-fix` | Explicit edit case, one existing topic, fixed source, agreed files and text change, authority | Exact comparison to agreement, topic checks and preserved references |
| Board-based `afk-spec` | Exploration issue and fixed reviewed input for each board, design scope | Independent whole-source and preservation review |

### EXI-KIND-1: Replace rather than add

WHEN accepting new contracts, the form, instructions and validation SHALL recognize exactly `hitl-explore`, `hitl-spec`, `afk-research`, `afk-spec`, `afk-deliver` and `afk-fix` with their applicable required criteria.

#### Scenario: no predetermined decision

Given a bounded `hitl-explore` allowing either ending without a promised choice,
When validating the contract,
Then criteria covering both possible dispositions through a single outcome-dependent obligation suffice, while missing coverage, a seventh Kind or a new `hitl-decide` fails.

### EXI-KIND-2: Preserve authority

WHEN approving `hitl-explore`, the lifecycle SHALL apply the critical human-in-the-loop tier and exact validated card approval rules of the former discussion Kind.

#### Scenario: budget is separate

Given a configured tier model and no scoped delegation,
When the Assistant proposes self-approval or another trial beyond budget,
Then neither is authorized; human approval, explicit dispatch go and any budget extension remain distinct, with unknown usage never counted as zero.

### EXI-KIND-3: Route by intent

WHEN framing new work, the Assistant SHALL use the decision route only for unresolved exploration that needs its own session, with `hitl-explore` replacing `hitl-decide` wherever that route applies.

#### Scenario: skip unnecessary prerequisites

Given accepted intent or a person wishing to shape actual spec text,
When planning the work,
Then `afk-spec` from accepted sources or `hitl-spec` with exact-head sign-off remains available directly, followed by separately authorized delivery.

#### Scenario: no choice by a fix

Given a spec defect whose remedy needs an undecided product choice,
When planning the correction,
Then neither fix case can decide it; the person settles it through discussion, dedicated exploration if needed or direct spec shaping before dependent work proceeds.

### EXI-KIND-4: Disjoint edit proof

WHEN validating and proving an explicitly agreed exploration edit, the lifecycle SHALL require the edit evidence in the table instead of defect reproduction, regression and restored or added requirement results only for that exact case.

#### Scenario: hidden change

Given an edit to an existing board and linked design,
When the diff also changes a spike, adds a design, answers an open question beyond agreement or omits a consequential decision update,
Then proof fails even if all links resolve; a correct comparison plus review of the complete decision loop permits ordinary PR submission.

### EXI-KIND-5: No weaker fix

IF the edit case is missing, ambiguous or mixed with product work, THEN the lifecycle SHALL reject use of edit evidence as defect proof.

#### Scenario: label a bug fix as text

Given a symptom and a product change,
When validation or proof sees only an agreement comparison,
Then the defect still requires reproduction, fail-before/pass-after regression and every restored or added scenario mapped to a passing marked test added or changed by the fix.

#### Scenario: agreement went stale

Given an agreed addition based on a version that another writer has since changed,
When the edit Worker compares the source, current base and authorized result,
Then a conflicting change blocks application until reconciled with the person and reflected in current authority, never overwriting the newer decision.

#### Scenario: tooling correction

Given a genuine no-behavior-change tooling fix,
When its proof names `no-behavior-change`,
Then the regression and existing spec and marked-test restrictions still apply and cannot authorize an exploration edit.

## Outcome and records
Status: implemented

### EXI-OUT-1: Evidence for one ending

WHEN recording proof, the lifecycle SHALL bind every required criterion to the exact contract, selected permitted ending, reviewed changes and exclusions, and required check results for the candidate and base.

#### Scenario: change of mind

Given evidence for publication,
When the person switches to keeping nothing or a retained file changes,
Then the old evidence cannot complete or queue the new disposition and status identifies the review and checks needed again.

#### Scenario: additional human criterion

Given a named human gate,
When the Worker obtains conversational agreement,
Then it cannot substitute for the named account's own issue comment after the latest review pause and passing other checks; `hitl-spec` still requires the proven commit.

### EXI-OUT-2: Integrate only reviewed work

WHEN submitting publication, `queue` SHALL require current passing proof including review of the exact head, authorized paths, complete topic links and evidence adequacy before ordinary Merging.

#### Scenario: changed comparison

Given a benchmark edited after review or a changed head with identical content,
When queue or premerge checks the submission,
Then integration waits for fresh review of that version and applicable proof; the queue alone runs CI and merges the single PR.

### EXI-OUT-3: Evidence-only completion

WHEN `complete` is requested for new work, the lifecycle SHALL allow direct Working to Done only for a proven keep-nothing exploration with no assignment changes or PR remaining.

#### Scenario: dirty despite empty commit diff

Given a staged, unstaged, untracked or ignored assignment artifact, own branch change, outstanding PR or unresolved failed required check,
When attempting completion,
Then the command refuses with evidence of the obstacle, not a cleanup of unknown files or a switch to a passing empty plan.

#### Scenario: no decision record

Given confirmation covering the edits lost, clean verification and all criteria passing,
When the Worker completes the no-PR ending on the acknowledged contract,
Then it closes without a decision-record argument or Merging; queue refuses that outcome and complete refuses publication.

### EXI-OUT-4: Durable trace

WHEN recording acceptance, the lifecycle SHALL preserve issue authority, outcome, confirmation and proof with fixed references to published board decisions and designs where applicable, distinct from integration identity.

#### Scenario: squash and later edit

Given a reviewed PR head and a different merge commit,
When the board changes again,
Then status and review evidence still distinguish the authorized revision, decision references, PR and integrated commit without copying the board or private conversation into the issue.

#### Scenario: no publication

Given no kept changes,
When closure is reported,
Then the issue shows no new resumable source, retains the safe disposition evidence and follows the same usage, learnings, reporting and guarded cleanup obligations as publication.

### EXI-OUT-5: Safe records

WHEN preparing public evidence or files, the Worker SHALL apply the existing publication safeguards to summaries, links, artifacts and copied material.

#### Scenario: unsafe source

Given a finding that includes private routing or a quoted reply,
When preparing a board and checkpoint,
Then unsafe content blocks publication until replaced with a safe account of authority, effect and reasons, not a transcript.

### EXI-OUT-6: Confirmation is not inferred

WHEN checking either `hitl-explore` ending, proof SHALL require attributable human confirmation bound to the exact contract revision, disposition, reviewed revision, retained work and exclusions independently of product choices and any named human gate.

#### Scenario: all choices settled

Given contract approval, dispatch go and a decision for every question but no confirmation of what to publish or discard,
When a Worker tries to finish,
Then neither ending is available until the person confirms the disposition; a changed exclusion invalidates that confirmation even at the same head.

### EXI-OUT-7: No transported publication confirmation

WHEN checking `hitl-explore` publication at submission, promotion, settlement and immediately before integration, the lifecycle SHALL require current proof and confirmation for the exact PR head and disposition, never transporting them across a head change even by a clean default-branch merge.

#### Scenario: behind at promotion

Given the waiting PR would need a clean merge to bring it current,
When promotion would produce a head the person has not reviewed,
Then the queue cannot stamp or run that head on the old proof; fresh review, confirmation and proof of the current candidate are needed before resubmission.

#### Scenario: unchanged head but new exclusion

Given the head still matches the reviewed commit,
When a changed exclusion is discovered at premerge,
Then the old confirmation cannot authorize integration.

#### Scenario: ordinary transport

Given an ordinary delivery with transportable proof,
When the queue cleanly merges the default branch,
Then the existing transported proof rule still applies without an exploration review.

### EXI-OUT-8: Release stale work

IF publication review is stale or unverifiable, THEN the lifecycle SHALL refuse submission or release the queued PR to draft and Working with evidence for renewed review, relinquishing queue authorization and the slot under the ordinary safe release sequence and considering the next eligible PR in the same step.

#### Scenario: base advances during a green run

Given a green exploration holder and another eligible PR,
When settlement requires a new head,
Then the old run cannot authorize it, the exploration returns for review rather than automatic rerun and the next PR can take the slot without waiting for a person.

## Fixed sources
Status: implemented

### EXI-SRC-1: Verify identity

WHEN resolving a shared topic, the lifecycle SHALL verify repository, issue, PR membership, exact accessible commit and board path together, distinguishing PR head history from the integrated commit.

#### Scenario: moved branch

Given a PR advanced after sharing,
When the referenced version is still available and verified,
Then resumption uses that version and explains later changes; inaccessible content or unverifiable membership stops the handoff rather than falling back to the branch tip.

### EXI-SRC-2: Fail closed on incomplete input

WHEN validating board-based specification and rechecking its proof, the lifecycle SHALL require the identified reviewed snapshot of Current thinking and the complete linked set for each topic against the recorded authority.

#### Scenario: mixed revisions

Given one design is missing, silently omitted, unreadable, linked outside the topic or supplied from a different commit,
When resolving the source,
Then the incomplete set is rejected, not replaced with a decision list, chat or local copy.

#### Scenario: superseded input

Given a relevant choice was reopened or a correction superseded the cited source,
When verifying readiness,
Then dependent work waits for reconciliation and any required approved revision amendment and fresh proof, while an unrelated later edit neither replaces the pin nor redirects delivery.

### EXI-SRC-3: Trace meaning across sources

WHEN reviewing a spec from boards, the independent reviewer SHALL trace decisions and reasons through all designs to affected journeys, detailed requirements, named scenarios and preserved guarantees.

#### Scenario: jointly impossible

Given one board assumes forwarding grants authority and another reserves action for the named reviewer,
When no agreed source settles the intended change,
Then the contradiction blocks dependent acceptance pending human resolution, not selective omission or promotion of competing designs.

#### Scenario: nonblocking uncertainty

Given an open question about noticing an assignment,
When the authority rule is settled independently,
Then the rule can be specified while the trial remains in exploration and no claim of attention enters the specs.

### EXI-SRC-4: Verify recovery

WHEN a human answer changes the design, the lifecycle SHALL require the recorded answer and approved source amendment naming the complete reviewed correction before the same specification Worker resumes, with fresh proof covering the original failing case against the amended source.

#### Scenario: only one link updated

Given two affected designs and a human answer recorded while paused,
When the replacement source mixes revisions or omits the second design,
Then it cannot satisfy the amendment and resumption requirements, and proof on the old case or source cannot pass.

## Product isolation
Status: implemented

### EXI-ISO-1: Separate discovery from selection

WHEN scanning candidates and baselines for product tests, markers or scenario evidence, SPLICE and project checks SHALL exclude the entire spike tree regardless of language, naming or configured roots.

#### Scenario: marker in a prototype

Given a missing product test and matching markers only in a spike,
When local proof and CI check conformance,
Then the requirement remains unproven, the spike is neither collected nor executed as a product test and its removal cannot count as changing a product test.

### EXI-ISO-2: Preserve gates

WHEN planning or running checks, the factory SHALL retain required path, contract, local, PR and full checks independently of exclusion from product inputs.

#### Scenario: mixed comparison

Given a comparison contains both a product change and a spike,
When selecting suites,
Then the product change retains all applicable checks and an out-of-scope exploration diff fails rather than being filtered to a passing subset.

#### Scenario: spike alone

Given only an experiment changes,
When the plan runs,
Then required project checks and the stable gate still apply without demanding production tests of the experiment or counting trial success as proof.

### EXI-ISO-3: Artifact boundary

WHEN verifying installation or a release pipeline, the project SHALL demonstrate exclusion of spike inputs and derived outputs from product builds, packages, previews, promotions and distributed installation content.

#### Scenario: broad packaging glob

Given a sentinel experiment reachable by a packaging glob or indirect build input,
When checking the effective build inputs and representative artifacts,
Then leakage or unverifiable exclusion blocks affected adoption or release until project configuration is separately corrected and reverified, not by changing build settings in exploration.

## Design format
Status: implemented

### EXI-DOC-1: One design tree

WHEN using the Exploration format, setup, authors and checks SHALL use `design-specs/` under the configured root and `type: design-spec` in place of `overview-specs/` and `type: overview-spec`, naming design pages for stable journeys or capabilities.

#### Scenario: a second assignment changes the handoff

Given an existing design page for approval handoffs,
When a later assignment changes that journey,
Then the page remains named for the handoff rather than the assignment, without requiring a new page.

#### Scenario: journey and slides

Given a custom root and a presentation,
When checking stable journey or capability pages,
Then each has one title, single-sentence summary, valid `covers` and only optional `marp: true` beyond required keys, without IDs, normative requirements, scenarios or status lines.

#### Scenario: entry and alignment

Given an indexed design and the registered root README entry cover changed details,
When the contract excludes new design material,
Then both still require alignment review, indexes copy exact titles and summaries, the entry keeps its coverage declaration and detailed specs take precedence without linking back.

### EXI-DOC-2: Two statuses only

WHEN adopting Exploration, templates, instructions, validation, reports and review SHALL limit product and technical feature statuses to `approved` and `implemented`.

#### Scenario: proposal in a spec PR

Given a proposed feature even at the person's request,
When checking either spec Kind,
Then it fails rather than silently becoming approved; unsettled material belongs outside specs and cannot satisfy delivery eligibility.

#### Scenario: changed implemented feature

Given a spec change to a numbered implemented feature,
When independent comparison with code and marked tests finds a difference,
Then accepted changed intent becomes approved, not proposed or implemented; a mirror retains implemented subject to conformance, with existing unnumbered cleanup and proof rules preserved.

### EXI-DOC-3: Complete conversion

WHEN previewing a format transition, the upgrade SHALL account for every affected path, type, index, link, contract boundary, coverage report and draft before applying a reviewed mapping.

#### Scenario: partial move

Given a destination collision, stale inbound link, unclassified draft or two competing trees,
When validating the preview,
Then conversion stops with the affected items; a corrected preview preserves content, anchors, coverage, IDs and markers and validates under the target without a second source of intent.

#### Scenario: explicit disposition

Given one draft accepted by the person and another still undecided,
When preparing the change,
Then authorized spec work records only accepted intent as approved and preserves the undecided material outside committed specs under separate authority before cutover; an upgrade cannot decide either.

### EXI-DOC-4: Compatible transition path

WHEN crossing incompatible formats, the upgrade SHALL require a compatible checking path for both the outgoing factory and the target, preserving independent interface-only review and existing conformance.

#### Scenario: the outgoing checker only accepts overview pages

Given the target requires design pages and the active checker cannot validate that transition,
When evaluating the upgrade,
Then cutover is blocked until an authorized conversion can satisfy both sets of checks without bypassing a gate or running the incoming factory early.

#### Scenario: a draft has nowhere to go yet

Given the old pin cannot publish an exploration,
When preserving a draft requires that capability,
Then the draft stays intact until a compatible pin supports the separate authorized preservation and removal work; no permission to move product material is inferred from a topic assignment.

## Workspace canvas
Status: implemented

### EXI-PANEL-1: Pinned provider

The release SHALL supply `.github/skills/splice-exploration/SKILL.md` and `.github/extensions/splice-exploration/` with `extension.json`, `extension.mjs`, `board.html`, `board.css` and `board.js` from its kit.

#### Scenario: optional use, not optional files

Given a release supporting Exploration,
When its kit contains the guidance but omits the extension,
Then it cannot pass release verification even for a project intending to use only Markdown.

### EXI-PANEL-4: Launch the installed provider

WHEN verifying canvas support, the Worker SHALL demonstrate `splice-exploration` opening with the requested topic in a fresh supported chat from the installed manifest, entry module and board assets without personal setup.

#### Scenario: fresh supported host

Given a clean installation in a new working copy and a fresh supported chat host without personal setup,
When the Worker opens `splice-exploration` with `{"topic":"delivery-attention"}`,
Then the declared provider launches and displays that working copy's actual board and linked design; listing, SDK checks and a standalone browser rendering alone cannot pass.

### EXI-PANEL-2: Constrained reads

WHEN opening or refreshing a panel, the provider SHALL confine read-only rendering to the bound chat, working copy, validated topic and linked Markdown designs with no separate board store.

#### Scenario: duplicate topic names

Given two chats on different copies with the same topic and different text,
When switching in both directions during saves,
Then each follows only its own files; a missing board, path escape or unavailable host yields an explicit limitation rather than another copy, executable spike or stale text labeled current.

#### Scenario: secondary device

Given a supported connection to the same live chat,
When viewing from another device,
Then the same workspace supplies the board without user-managed ports or tunnels, and an unsupported connection leaves chat and Markdown fully usable.

### EXI-PANEL-3: Independent versions

WHEN processing saves, the provider SHALL isolate per-chat board and design reading state, keeping the live board separate from the open design snapshot and offering Show latest only for a newer version of that displayed design.

#### Scenario: repeated changes

Given a reader midway through a design and two newer saves,
When the board changes and the reader later selects Show latest,
Then the board already reflects its own edit and the design switches from the original directly to its latest version without losing board expansion or position.

## Release compatibility
Status: implemented

### EXI-PIN-1: Owned files

WHEN installing or changing pins, SPLICE SHALL include the shared skill and workspace extension in the exact reviewed kit inventory under the same integrity rules as other owned files at install verification, doctor, CI, proof, queue and premerge independently of canvas use.

The unchanged-pin comparisons and moving-pin division of responsibility in
[One SPLICE per repository](pinned-execution.md) still apply. On an upgrade, the target's
own verification in proof and queue covers the bytes; scope checks the version and premerge
checks carried proof, not a second interpretation of the new inventory by the old engine.

#### Scenario: modified extension

Given a missing or altered renderer under an unchanged pin,
When checking readiness or integration,
Then the mismatch is reported and cannot pass integrity checks even though ordinary conversation needs no canvas.

#### Scenario: upgrade the renderer

Given an upgrade changes the renderer and shared guidance,
When applying the approved preview and verifying the new pin,
Then both match the verified target release and a missing skill or stale renderer fails verification even if chat works.

### EXI-PIN-5: Preserve other owners

WHEN installing, upgrading, rolling back or uninstalling, SPLICE SHALL change or remove only verified release-owned exploration components according to the reviewed operation, blocking ownership collisions and preserving project materials and unrelated extensions.

#### Scenario: fresh path collision

Given an unrelated extension already occupies the planned location,
When installation previews the kit,
Then it identifies the conflict and cannot overwrite the extension or report a complete installation.

#### Scenario: uninstall

Given project boards, experiment files and unrelated workspace extensions,
When removing SPLICE or moving to a pin without the provider,
Then only verified SPLICE-owned components are removed, preserving project materials and reporting collisions rather than overwriting them.

### EXI-PIN-2: Compatible work at cutover

WHEN previewing upgrade or rollback and through integration, the lifecycle SHALL keep compatibility current for all outstanding work including unreserved Draft and Approved contracts, dependencies, records, project formats and safeguards, blocking cutover on incompatibility or unverifiable state until resolved under authorized work.

#### Scenario: late Draft after approval

Given a compatible upgrade preview and no active assignment besides the upgrade,
When a new unreserved Draft needs the outgoing decision Kind after preview,
Then absence of reservations cannot authorize the change; the upgrade stops for reconciliation and a current reviewed transition without promoting the Draft.

#### Scenario: late Approved work on rollback

Given rollback passed local verification,
When an incompatible exploration edit becomes Approved without reservation before integration,
Then rollback cannot merge on the earlier inventory; unreadable late work likewise blocks, and changed adaptations need fresh approval and verification.

#### Scenario: approved but unstarted

Given a Draft or Approved `hitl-decide` including an older work form,
When moving to Exploration,
Then the Assistant identifies dependencies and offers completion before upgrade or authorized shelving and reframing with fresh validation, approval and go, never reusing old authority for new output.

#### Scenario: active session or incompatible downgrade

Given another reservation or active owner, or a target unable to read outcomes, validate the tree or isolate retained spikes,
When planning a pin change,
Then the exclusive upgrade cannot proceed until idle and compatible, with any reverse adaptations reviewed and verified rather than deleting history, weakening checks or inventing a legacy decision.

### EXI-PIN-3: Immutable legacy evidence

WHEN reading completed legacy discussions, status and downstream source checks SHALL preserve their accepted frozen records and authority without requiring a board or treating them as new exploration outcomes.

#### Scenario: edited old comment

Given a later edit to a decision comment,
When citing accepted intent in a new spec assignment,
Then the frozen accepted text and applicable publication protections govern the citation, not the edit, and no historical issue is rewritten for adoption.

### EXI-PIN-4: Coherent activation

WHEN exposing an Exploration capability, SPLICE SHALL require its corresponding guidance, contract and evidence checks, ownership, schema and project safeguards to agree under the active pin.

#### Scenario: partial support

Given only a conversation skill or working canvas,
When asked to publish,
Then neither enables a new Kind, edit exception or experimental path before its checks exist, and canvas availability is not a condition for a supported Markdown workflow.

#### Scenario: self-hosted trial

Given a candidate release with the new interfaces,
When SPLICE tests its own adoption,
Then candidate checks do not change the running factory; only an authorized exclusive upgrade to a verified preview and a fresh conversation exercise the new pin before separate promotion.

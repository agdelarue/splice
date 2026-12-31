---
type: product-spec
domain: factory
summary: "How people test ideas, keep or discard work and turn a shared design into specifications without authorizing delivery."
implements: []
depends_on: ["docs/constitution.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/installation.md"]
---

# Exploration

Exploration tests whether an idea serves a need. A **Worker** is the Delivery Lead of one assignment,
not another role with wider permissions. A **board** holds the reasoning about one need. An
**exploration design** illustrates a possibility; a **design spec** explains how committed features fit
together. A **spike** is a disposable experiment.

These are planned replacements and extensions, not commands available today. With Exploration:

| Existing rule | What changes |
|---|---|
| [Contracts and kinds](contracts.md), [Factory Assistant](factory-assistant.md) | Replace the decision Kind, its routing (including constitution and spec-defect discussions) and result; add a disjoint edit case to the fix Kind. |
| [Delivery Lead](delivery-lead.md), [Human gates](human-gates.md), [Delivery lifecycle](lifecycle.md) | Replace decision-record sign-off and completion for new work with review of the chosen ending. Keep old evidence. |
| [Specs and research](specs-and-research.md) | Replace overview terminology and the three-status vocabulary throughout, including spec shaping, review and managed-root rules. |

All other guarantees continue, including one writer per assignment, exact-revision approval, explicit go,
scoped delegation, spend limits, private chat routing, independent judgment, required checks and closure.

## Finding the question
Status: approved

### EXP-TALK-1: Conversation before commitment

WHEN a person brings an idea, problem or defect, the Factory Assistant SHALL explore the intended improvement with them in chat without requiring a contract.

#### Scenario: no change needed

Given someone wants a dashboard to know when to act,
When comparing a delay they can resolve with one they cannot shows existing notices suffice,
Then the discussion can end without an issue, file edit or assignment.

### EXP-TALK-2: A useful handoff

WHEN a topic warrants its own conversation, the Assistant SHALL offer a correctable brief carrying the need, assumptions, alternatives, open question, limits and budget into a dedicated assignment.

#### Scenario: the decision is not known

Given a person wants to compare approaches but has no deliverable in mind,
When they correct the goal, approve the exploration and explicitly start it,
Then the Worker creates or resumes the board and brings a new case without asking for the conversation again.

### EXP-TALK-3: Shared judgment

WHEN helping explore, the Assistant and Worker SHALL recommend the next move most likely to change the design, explaining why and challenging their own assumptions as well as the person's.

#### Scenario: choose the least work that can answer

Given uncertainty about grouping, then about noticing a change,
When the Worker compares sketches and finds interaction matters,
Then it proposes a working trial for that doubt, returning to discussion if the real problem is ownership.

#### Scenario: skip the trial

Given a walkthrough of the strongest counterexample leaves no material doubt,
When the Worker recommends a design,
Then it explains trade-offs, credible alternatives and remaining uncertainties without insisting on an experiment or a fixed sequence.

### EXP-TALK-4: Coordinate without steering

WHEN topics overlap, the Assistant SHALL propose a grouping or order based on dependencies while leaving regrouping and sharing findings to the person.

#### Scenario: independent conversations

Given two independent sessions and a tentative choice in one,
When a shared assumption comes to light,
Then the Assistant suggests exploring the common question together without passing the choice to the other Worker as an instruction.

## Keeping understanding current
Status: approved

### EXP-BOARD-1: One account of the whole proposal

WHILE exploring, the Worker SHALL keep one Markdown board current so a newcomer reading Current thinking alone can explain the need, beneficiaries, end-to-end experience, responsibilities, interactions, key choices and reasons, options and unsettled questions.

#### Scenario: no original chat

Given the reader cannot see the decision list, designs or chat,
When the proposal changes from one view to two,
Then Current thinking explains who acts, who sees the risk, why both matter and what still needs a trial.

### EXP-BOARD-2: Trace the reasoning

WHEN updating the board, the Worker SHALL connect each question to its alternatives, assumptions, evidence, limitations, dependent designs and decisions with their reasons.

#### Scenario: evidence ages

Given a study of repeat visits informed a choice,
When the goal shifts to first visits,
Then the board explains why the source was consulted, what it showed, what still applies, what to revisit and which decision depends on it.

### EXP-BOARD-3: Apply a choice immediately

WHEN the person chooses, the Worker SHALL treat that choice as approved at that moment by recording it beside the question and immediately revising Current thinking and every directly or indirectly affected design.

#### Scenario: suggestion then decision

Given the Worker recommends restricting action to the assigned reviewer,
When the person chooses that rule but not a layout,
Then both views reflect the rule and its reason without another vote, while the layout remains an option.

### EXP-BOARD-4: Test the combination

WHEN a choice, goal, source of evidence or assumption changes, the Worker SHALL walk the resulting designs together against the goal, previous decisions and their assumptions.

#### Scenario: locally plausible views fail together

Given a personal list shows the reviewer's approvals and a team list hides duplicates,
When a blocking approval moves to the personal list,
Then the walkthrough exposes the lost team warning even though each view follows its own rule.

### EXP-BOARD-5: Reopen rather than repair by inference

IF the check exposes a conflict, THEN the Worker SHALL reopen the question visibly in chat, Open questions, Current thinking and affected designs with the failing case, alternatives and recommendation.

#### Scenario: leave it open

Given reassignment hides a delay,
When the person defers the choice,
Then the previous answer is visibly unsafe for new dependent work but unrelated questions can proceed.

#### Scenario: resolve and repeat

Given the person replaces the one-view rule with one action and shared visibility,
When the Worker applies the replacement and repeats the walkthrough,
Then both designs preserve the warning through reassignment and a remaining build failure after approval, with the earlier choice identifiable as superseded.

## Trials and research
Status: approved

### EXP-TRY-1: Bounded trial

WHEN a small trial would settle a doubt, the Exploration Worker SHALL limit it to authorized resources, topic, scope and remaining budget.

#### Scenario: a realistic prototype

Given a prototype would benefit from shared data,
When the contract authorizes only a mockup with synthetic examples,
Then the Worker uses those examples or stops at the boundary rather than accessing real data or increasing spend.

### EXP-TRY-2: Preserve the finding, not the implementation

WHEN retaining, revising or retiring a spike, the Worker SHALL preserve the relevant finding, conditions, limits and precise scope of any choice on the board independently of the artifact.

#### Scenario: replace a mockup

Given only the grouping of one reviewed variant was chosen,
When the prototype changes and is later removed,
Then the decision still identifies the grouping at its reviewed version, not colors, sort order or code, and explains the limits without needing the mockup.

### EXP-TRY-3: Independent investigation

WHEN independent evidence would help, the Assistant SHALL offer separately authorized and budgeted `afk-research` while the original exploration can continue.

#### Scenario: a cheap test informs a costly choice

Given a consequential question with no fixed threshold for separate research,
When research is commissioned,
Then its Worker returns findings and limitations in a new dated folder without choosing a design or replacing the topic owner.

### EXP-TRY-4: Reconcile returning evidence

WHEN findings return to the requesting conversation, the Exploration Worker SHALL reassess them against the current question before using them.

#### Scenario: the question moved on

Given an investigation measured resumption speed and the new concern is recognizing a revision,
When the Assistant obtains approval for any needed amendment naming the research folder before the Worker reads it,
Then the board explains why the measurement does not settle recognition and what could test it, leaving published research unchanged.

## An agreed edit
Status: approved

### EXP-EDIT-1: Find the writer first

WHEN a person wants to save a small agreed change to existing thinking or a linked design, the Assistant SHALL show it in context and route it to the owning conversation or, only for an unowned topic, propose an exploration-only `afk-fix`.

#### Scenario: owner waiting on input

Given the topic already has a paused Worker,
When the person suggests an addition,
Then the Assistant directs them to that conversation without writing, steering or dispatching another Worker.

### EXP-EDIT-2: Publish only the agreement

WHEN dispatched on the agreed edit, the Worker SHALL publish only the authorized change through a PR after checking the exact agreement, links and decision references.

#### Scenario: preserve a question

Given an approved edit adding an open question and an explicit go,
When the Worker records it,
Then the comparison shows only that addition with intact references and no invented answer, new topic, experiment, spec or code.

#### Scenario: recording a choice would contradict another design

Given applying an agreed decision changes an indirect dependency,
When checking Current thinking and all affected designs reveals a new choice,
Then the Worker stops publication and brings the conflict to the person for resolution and any required amendment rather than shipping a partial edit.

## Finishing and returning
Status: approved

### EXP-END-1: Review the disposition

WHEN finishing `hitl-explore`, the Worker SHALL show the person the actual changes to keep and lose, decisions, evidence limits and unresolved questions for confirmation of an allowed ending.

#### Scenario: publish unfinished alternatives

Given both endings are allowed and two designs still compete,
When the person chooses to keep both and their comparison,
Then one reviewed PR preserves them with the board, without approving either, asking again about settled decisions or commissioning specs or code.

#### Scenario: keep a negative result

Given evidence that the existing product suffices,
When the person wants that reasoning preserved,
Then the Worker offers publication rather than treating no build as nothing to keep.

### EXP-END-2: Keep nothing

WHEN the person confirms there is nothing to keep, the Worker SHALL finish without a PR only after proving a clean assignment with no lost third-party work or suppressed failure.

#### Scenario: abandon a draft

Given the person has seen what would be lost,
When only the confirmed disposable edits are removed and checks pass,
Then the issue records outcome, cost and closure evidence without a new durable decision or revision.

#### Scenario: ownership unclear

Given another writer's edits or a failed required check,
When asked to discard,
Then the Worker leaves others' work intact and reports the obstacle instead of claiming completion.

### EXP-END-3: Resume shared work

WHEN a new Worker resumes a topic, the Assistant SHALL supply a pushed board revision included in a PR, its merge state and what has changed since that version.

#### Scenario: unmerged comparison

Given a reviewed PR preserved competing designs without merging,
When a new authorized owner resumes from that exact accessible version,
Then the Worker starts from the new need and revisits assumptions without treating sharing as agreement or silently importing unmerged edits.

#### Scenario: branch only

Given a transcript, local draft or pushed branch never included in a PR,
When a different chat requests resumption,
Then the Assistant explains what is missing rather than reconstructing the board; returning to the same live chat even on another device needs no PR.

### EXP-END-4: Distinguish closure from readiness

WHEN considering dependent work, the Assistant SHALL verify the needed choice remains settled independently of the native issue blocker.

#### Scenario: closed with no answer

Given a completed exploration saved two options or discarded the session,
When a fix depends on choosing one,
Then closing the blocker does not start the fix and the Assistant offers independent work while the choice waits.

## From thinking to commitment
Status: approved

### EXP-SPEC-1: Specify whole boards

WHEN asked to specify a board, the Assistant SHALL frame `afk-spec` from the exploration issue's authority and Current thinking plus every linked exploration design at one reviewed revision per selected board.

#### Scenario: many to many

Given two boards inform one handoff and one also affects notifications,
When the contract is prepared,
Then References identifies both complete sources and the relevant authorization, not selected decisions or a moving draft.

### EXP-SPEC-2: Fit the existing product

WHEN specifying, the Worker SHALL reconcile the complete sources and decision reasons against product goals and existing guarantees across affected journeys in one spec PR.

#### Scenario: forwarding differs from reassignment

Given the design requires shared risk visibility but only the named reviewer can act,
When checking notification and approval together,
Then the journey explains both events, observable scenarios distinguish them and technical rules preserve identity and remaining blockers, reusing sufficient guarantees without copying the board or editing code.

### EXP-SPEC-3: Resolve a gap at its source

IF agreed sources cannot settle a consequential choice, THEN the specification Worker SHALL pause and ask the person directly in the same chat with the failing case, trade-off and recommendation.

#### Scenario: an existing rule suffices

Given an apparent ambiguity about who can act,
When the governing rule already names the reviewer,
Then the Worker cites it without reopening the choice; a recorded clarification that preserves the design allows resumption.

#### Scenario: two releases share a change

Given neither source says whether one approval clears both releases,
When the person decides a change to the design is necessary,
Then the specification Worker waits while the owner or a separately authorized Worker updates and rechecks the whole design, the person reviews the corrected revision and the Assistant amends with approval before the same specification Worker resumes and retests the case.

### EXP-SPEC-4: Independent whole-product review

WHEN judging a board-based specification, an independent read-only reviewer SHALL check every agreed behavior, interaction and preservation case against the fixed source and the detailed requirements and scenarios.

#### Scenario: plausible but incomplete

Given a PR describes a new journey but specifies only the personal view,
When the reviewer traces reassignment through both designs,
Then missing team visibility fails review even if the design page mentions it and the structural checks pass.

### EXP-SPEC-5: Keep authorization separate

WHEN evidence challenges an assignment during delivery, the Worker SHALL surface the failing goal and trade-off under the existing contract boundary rather than taking direction from an edited board.

#### Scenario: a correct list still misses a risk

Given a substitute receives notice but has no authority to approve,
When the person now requires a team view before release,
Then the Worker pauses and records the authorized scope decision, awaiting any amendment, updated specs and separate authority to build the addition.

#### Scenario: change raised elsewhere

Given the person raises the conflict with the Assistant first,
When it requests a hold on affected action and explains dependency and cost,
Then only confirmed changes proceed through the proper owners; delivery still proves all authorized scenarios and reports unknown effects in use.

## Reading alongside chat
Status: approved

### EXP-VIEW-1: Optional live board

WHEN requested in a supported chat, the Worker SHALL open a read-only canvas following that chat's Markdown board immediately as it changes.

#### Scenario: no panel

Given the host cannot launch the canvas or the connection lacks support,
When a person wants to compare designs or make a decision,
Then the Worker explains the limitation and offers the same reasoning, files, choices and review in chat and Markdown without requiring a server, browser command or personal install.

### EXP-VIEW-2: Keep reading

WHILE a design is open, the canvas SHALL preserve its displayed version through section navigation until Show latest or reopening selects a new version.

#### Scenario: unrelated save

Given a design open at a subsection,
When the board or another design changes,
Then no update notice appears for this design and Back to board restores position and expanded questions on the current board.

#### Scenario: same design changes

Given the Worker saves a revision of the open design,
When the reader follows an internal link,
Then the old text remains with Show latest available, and selecting it loads the latest text.

### EXP-VIEW-3: Independent reading context

WHEN switching chats, the canvas SHALL preserve each chat's own document, reading position, expansion and open or closed state.

#### Scenario: concurrent saves

Given one chat shows a board with expanded questions and another a benchmark design,
When the first board changes in the background and the reader returns,
Then only its own board refreshes, expansion does not set focus and closing it leaves it closed while the Worker continues updating Markdown.

## Adopting Exploration
Status: approved

### EXP-ADOPT-1: One product description

WHEN authoring specs, Workers SHALL describe intended journeys and architecture in design specs backed by detailed product and technical rules, locating readiness on individual features alone.

#### Scenario: mixed readiness

Given two features in the same journey,
When one is delivered and the other deferred,
Then the design remains one account with no status, the first feature is implemented with scenario proof and the second approved even if its code is absent or differs.

### EXP-ADOPT-2: No implicit promotion

WHEN adopting the new format, the Assistant SHALL present existing drafts for explicit disposition without making them deliverable by conversion.

#### Scenario: undecided draft

Given a proposed feature mixed with implemented features,
When its intent remains uncertain,
Then the Assistant offers to preserve the proposal in exploration through authorized work and defers cutover until reconciled, retaining existing guarantees and reserving old IDs.

### EXP-ADOPT-3: Preserve prior commitments

WHEN changing pins, the Assistant SHALL identify affected work and historical sources before seeking approval for any necessary adaptation.

#### Scenario: outstanding decision

Given a completed decision record, an approved unstarted decision contract and work blocked by it,
When reviewing adoption,
Then the record remains citable, the contract cannot silently become an exploration and the dependent choice still needs resolution.

### EXP-ADOPT-4: Known capability

WHEN installing, upgrading, rolling back or removing SPLICE, the project SHALL see which Exploration capabilities the target supports and which project materials must be preserved.

#### Scenario: rollback

Given published thinking and a target without Exploration,
When a rollback is proposed,
Then incompatible work, formats and check coverage are visible before consent and no board, design or finding is treated as obsolete installation content.

### EXP-ADOPT-5: No accidental shipping

WHEN a spike exists, the project SHALL retain required checks without the experiment entering product tests, proof, builds or releases.

#### Scenario: production-like example

Given a spike containing a plausible passing test and package source,
When product verification and release run,
Then the example neither runs as a product test nor supplies coverage or shipped content, and missing isolation blocks reliance on the result.

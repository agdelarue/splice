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

These replacements and extensions apply to a pin supporting Exploration:

| Existing rule | What changes |
|---|---|
| [Contracts and kinds](contracts.md), [Factory Assistant](factory-assistant.md) | Replace the decision Kind, its routing (including constitution and spec-defect discussions) and result; add a disjoint edit case to the fix Kind. |
| [Delivery Lead](delivery-lead.md), [Human gates](human-gates.md), [Delivery lifecycle](lifecycle.md) | Replace decision-record sign-off and completion for new work with review of the chosen ending. Keep old evidence. |
| [Specs and research](specs-and-research.md) | Replace overview terminology and the three-status vocabulary throughout, including spec shaping, review and managed-root rules. |

All other guarantees continue, including one writer per assignment, exact-revision approval, explicit go,
scoped delegation, spend limits, private chat routing, independent judgment, required checks and closure.

## Finding the question
Status: implemented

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

WHEN helping explore, the Assistant and Worker SHALL challenge their own and the person's assumptions about the intended outcome with credible alternatives, including leaving the product alone.

#### Scenario: challenge the solution

Given a request for another dashboard,
When the Assistant compares actionable and non-actionable delays,
Then it tests whether the current notices already meet the need rather than assuming a new view is necessary.

### EXP-TALK-9: Lead throughout

WHILE a dedicated exploration is underway, the Worker SHALL lead the discussion from handoff through completion, identifying the question most likely to change the design as understanding evolves and leaving decisions to the person.

#### Scenario: the initial brief is no longer enough

Given the Worker opened with a useful comparison and the person has settled the layout,
When the comparison reveals that two people expect to act on the same approval,
Then the Worker brings up responsibility and why it matters without waiting for another prompt or assigning responsibility itself.

### EXP-TALK-5: Proportional next move

WHEN exploring with the person, the Assistant or Worker SHALL explain and recommend the smallest useful next step for the question most likely to change the design, moving freely between discussion, trials and design and skipping trials that cannot change the choice.

#### Scenario: before a dedicated session

Given the person is unsure whether delays need attention or action,
When the Assistant explores the idea in chat,
Then it recommends comparing two delays only one of which the person can resolve and explains why, without starting work.

#### Scenario: choose the least work that can answer

Given uncertainty about grouping, then about noticing a change,
When the Worker compares sketches and finds interaction matters,
Then it proposes a working trial for that doubt, returning to discussion if the real problem is ownership.

#### Scenario: skip the trial

Given a walkthrough of the strongest counterexample leaves no material doubt,
When the Worker recommends a design,
Then it explains trade-offs, credible alternatives and remaining uncertainties without insisting on an experiment or a fixed sequence.

### EXP-TALK-4: Coordinate without steering

WHEN topics overlap, the Assistant SHALL recommend exploring a decision shared by both topics together, otherwise suggesting an order for dependent questions, while leaving regrouping and sharing findings to the person.

#### Scenario: independent conversations

Given two independent sessions and a tentative choice in one,
When a shared assumption comes to light,
Then the Assistant suggests exploring the common question together without passing the choice to the other Worker as an instruction.

### EXP-TALK-6: Continue rather than restart

WHEN starting a dedicated session, the Worker SHALL continue from the corrected brief and any verified shared revision without requiring repetition, creating or resuming the board and bringing a new case that tests inherited assumptions against the current need.

#### Scenario: yesterday's answer damages shared work

Given undo restored a whole document safely for a single author,
When the new brief introduces collaboration,
Then the Worker shows how restoring it now could erase a colleague's edit and identifies the changed assumption without asking for the old chat.

### EXP-TALK-7: Try to overturn the recommendation

WHEN considering a choice, the Assistant or Worker SHALL test the strongest counterexample across competing goals before recommending it and explain the trade-off, reasons and remaining uncertainties, proposing how to resolve material doubt instead of assuming it away.

#### Scenario: the easy example misleads

Given a single list works when recipient and approver coincide,
When considering a recommendation,
Then the agent first tests forwarding without reassignment and explains the risk of confusing notification with authority, leaving the decision to the person.

### EXP-TALK-10: Recommend without deciding

WHEN no material doubt remains after testing the strongest counterexample, the exploring Assistant or Worker SHALL recommend a specific choice with its reasons, trade-offs and remaining uncertainties, leaving acceptance to the person.

#### Scenario: a comparison is not a recommendation

Given forwarding an alert must not transfer approval rights and no remaining doubt would change the choice,
When the Assistant in chat or the Worker in a dedicated session concludes the comparison,
Then it recommends separating notification from reassignment, explains the extra action and the protection it buys, and leaves the layout open without treating the rule as agreed.

### EXP-TALK-8: Separate sessions

WHEN organizing independent topics, the Assistant SHALL propose separate sessions with no exchange of findings unless the person chooses what to share and with whom.

#### Scenario: regroup later

Given separate benchmark and handoff discussions,
When the person shares only a timing limitation,
Then the tentative benchmark policy stays in its own session and the limitation conveys no assignment authority.

## Keeping understanding current
Status: implemented

### EXP-BOARD-1: One account of the whole proposal

WHILE exploring, the Worker SHALL keep one Markdown board current so a newcomer reading Current thinking alone can explain the need, beneficiaries, end-to-end experience, responsibilities, interactions, key choices and reasons, options and unsettled questions.

#### Scenario: no original chat

Given the reader cannot see the decision list, designs or chat,
When the proposal changes from one view to two,
Then Current thinking explains who acts, who sees the risk, why both matter and what still needs a trial.

### EXP-BOARD-2: Trace the reasoning

WHEN updating the board, the Worker SHALL explain dependencies beside links, connecting each question to alternatives, assumptions, evidence, limitations, dependent designs and decisions with their goals and reasons.

#### Scenario: two designs serve one goal

Given two competing layouts and a complementary team view,
When the Worker lists the designs,
Then a sentence beside each link explains its scope and relationship, including which views depend on the same approval rule, without implying selection.

### EXP-BOARD-6: Evidence worth revisiting

WHEN consulting a source, the Worker SHALL record in Research and evidence why it was consulted, findings, limits, design implications and a concrete reason to revisit it, linked to the relevant question or decision.

#### Scenario: evidence ages

Given a study of repeat visits informed a choice,
When the goal shifts to first visits,
Then the board explains why the source was consulted, what it showed, what still applies, what to revisit and which decision depends on it.

### EXP-BOARD-3: Apply a choice immediately

WHEN the person chooses within the assignment, the Worker SHALL apply that immediately approved choice as one complete update within authority: record it and its reason beside the question and immediately revise Current thinking and every directly or indirectly affected design.

#### Scenario: suggestion then decision

Given the Worker recommends restricting action to the assigned reviewer,
When the person chooses that rule but not a layout,
Then both views reflect the rule and its reason without another vote, while the layout remains an option.

### EXP-BOARD-4: Test the combination

WHEN a choice, goal, source of evidence or assumption changes or a local trial yields a relevant finding, the Worker SHALL repeat the walkthrough of all resulting designs together against the goal, previous decisions and assumptions, recording what changed and which evidence still applies.

#### Scenario: locally plausible views fail together

Given a personal list shows the reviewer's approvals and a team list hides duplicates,
When a blocking approval moves to the personal list,
Then the walkthrough exposes the lost team warning even though each view follows its own rule.

### EXP-BOARD-5: Reopen rather than repair by inference

IF the check exposes a conflict within scope, THEN the Worker SHALL reopen the board question with the person in chat, Open questions, Current thinking and affected designs with the failing case, alternatives and recommendation, withholding reliance on the previous answer for dependent work until resolved and rechecked.

#### Scenario: leave it open

Given reassignment hides a delay,
When the person defers the choice,
Then the previous answer is visibly unsafe for new dependent work but unrelated questions can proceed.

#### Scenario: resolve and repeat

Given the person replaces the one-view rule with one action and shared visibility,
When the Worker applies the replacement and repeats the walkthrough,
Then both designs preserve the warning through reassignment and a remaining build failure after approval, with the earlier choice identifiable as superseded.

### EXP-BOARD-7: Focus is not a workflow

WHEN a question is in focus, the Worker SHALL summarize the issue and next step with alternatives, findings and limits available in detail, allowing any number of open questions in focus independently of reader expansion.

#### Scenario: two live questions

Given two focused questions about ownership and visibility,
When the reader expands a third,
Then both summaries and next steps remain in focus and the third does not join them; later the Worker can leave none in focus.

### EXP-BOARD-8: Authority before application

IF a proposed or reopened choice conflicts with Decided points or requires authority beyond the assignment, THEN the Worker SHALL stop dependent action before applying it and follow the direct-human Input needed route for the decision and any required approved Assistant amendment, never reopening a Decided boundary unless the person does.

#### Scenario: another file and a fixed boundary

Given the person reopens a Decided visibility rule and the change reaches an excluded design,
When checking the consequences,
Then the Worker explains the conflict without changing the boundary, editing excluded files or publishing a subset; only after recorded authority, amendment and resume does the Worker apply the choice across all affected files and repeat the check.

#### Scenario: no expansion

Given the person declines the needed expansion,
When reviewing the topic,
Then the prior contract and specs still govern, no partial change is published and only independent authorized work can proceed after permitted resumption.

## Trials and research
Status: implemented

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

### EXP-TRY-10: Apply local evidence

WHEN a local trial yields a relevant finding, the Worker SHALL reflect the finding, conditions and limits in the board's Current thinking and every directly or indirectly affected design within authority, even without a contradiction or new decision, without treating evidence as a choice or permission.

#### Scenario: useful evidence without a decision

Given an open choice of signals across personal and team views and no conflict with prior decisions,
When a reader notices a reassignment in a quiet mockup but interruptions were not tested,
Then the Worker updates Current thinking and both designs with that limited result, walks all designs through together again and leaves the signal open.

#### Scenario: the next trial needs permission

Given the trial covered synthetic examples only,
When its results suggest checking real approvals outside the assignment,
Then the Worker carries that limitation into the board and affected designs and stops before the wider trial or any dependent change requiring new authority.

### EXP-TRY-8: Disposable experiments

WHILE exploring within authority, the Worker SHALL allow the person to keep a spike with the topic in a PR, refine it or retire it later without changing published research or making the spike a product commitment.

#### Scenario: the comparison outlives the prototype

Given a published prototype and a dated report,
When a later authorized exploration replaces and then removes the prototype,
Then the report is unchanged and the board explains the result and what it cannot establish.

### EXP-TRY-3: Independent investigation

WHEN independent evidence would help and research is enabled, the Assistant SHALL offer separately authorized and budgeted `afk-research` while the original exploration can continue.

#### Scenario: a cheap test informs a costly choice

Given a consequential question with no fixed threshold for separate research,
When research is commissioned,
Then its Worker returns findings and limitations in a new dated folder without choosing a design or replacing the topic owner.

### EXP-TRY-9: Report the limits with the result

WHEN delivering commissioned research, the research Worker SHALL report the findings and their limitations together in the new dated research folder, leaving the choice to the person.

#### Scenario: repeat visits only

Given a benchmark excluded first visits,
When the research Worker publishes the report,
Then the folder itself explains what was measured and why the result cannot establish first-visit performance, without selecting a design.

### EXP-TRY-4: Reconcile returning evidence

WHEN authorized findings return to the requesting conversation, the Exploration Worker SHALL reassess their applicability and limits against the current goal and question before use, updating the board and affected designs under the same decision and consistency rules.

#### Scenario: the question moved on

Given an investigation measured resumption speed and the new concern is recognizing a revision,
When the Assistant obtains approval for any needed amendment naming the research folder before the Worker reads it,
Then the board explains why the measurement does not settle recognition and what could test it, leaving published research unchanged.

### EXP-TRY-5: Disabled research

WHERE research is disabled, the Assistant SHALL explain why a separate research contract is unavailable rather than offering one or substituting an unauthorized investigation.

#### Scenario: no research root

Given research is set to null,
When independent evidence would help,
Then the person hears the configuration limit and can continue within the existing brief without treating a local trial as independent evidence.

### EXP-TRY-6: Return to the requester

WHEN commissioned research finishes, the Assistant SHALL return its findings and limits to the requesting topic's conversation only when contact and access are permitted, first obtaining any necessary approved contract amendment naming the folder before the Worker reads it.

#### Scenario: missing reference

Given the requesting contract does not name the returned folder,
When the result is ready,
Then the Assistant arranges the required amendment through the existing intervention rules without sending the contents as a shortcut, and returns the findings to that Worker once authorized.

### EXP-TRY-7: Visible blocked return

IF routing, permission or a human wait prevents return, THEN the Assistant SHALL tell the person what blocked it and what is needed for safe return without messaging a waiting Worker, rerouting the result or claiming delivery.

#### Scenario: waiting for the person

Given a requesting Worker waiting for human input,
When research finishes,
Then the Assistant reports the delay outside the waiting chat, does not answer or interrupt it and returns the result only once the wait and any reference gap are resolved.

#### Scenario: lost route

Given the requester is no longer reachable or the amendment is refused,
When the Assistant reports the outcome,
Then the person knows the findings have not returned and why, and no other session receives them by default.

## An agreed edit
Status: implemented

### EXP-EDIT-1: Find the writer first

WHEN a person wants to save a small agreed change to existing thinking or a linked design, the Assistant SHALL show it in context and route it to the owning conversation or, only for an unowned topic, propose an exploration-only `afk-fix`.

#### Scenario: owner waiting on input

Given the topic already has a paused Worker,
When the person suggests an addition,
Then the Assistant directs them to that conversation without writing, steering or dispatching another Worker.

### EXP-EDIT-2: Publish only the agreement

WHEN dispatched on the agreed edit, the Worker SHALL publish only the complete authorized change through a PR after checking the exact agreement, links, decision references and, for a decision, the full update and consistency loop, stopping on conflict or missing authority.

#### Scenario: preserve a question

Given an approved edit adding an open question and an explicit go,
When the Worker records it,
Then the comparison shows only that addition with intact references and no invented answer, new topic, experiment, spec or code.

#### Scenario: recording a choice would contradict another design

Given applying an agreed decision changes an indirect dependency,
When checking Current thinking and all affected designs reveals a new choice,
Then the Worker stops publication and brings the conflict to the person for resolution and any required amendment rather than shipping a partial edit.

## Finishing and returning
Status: implemented

### EXP-END-1: Review the disposition

WHEN finishing `hitl-explore`, the Worker SHALL show the person the exact revision, actual changes to keep and lose, decisions, evidence limits and unresolved questions for confirmation of an allowed ending, without reopening decisions, settling options or authorizing further work.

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

WHEN considering dependent work, the Assistant SHALL verify the needed choice remains settled independently of the native issue blocker, withholding dependent work and offering available independent work instead if the answer is open.

#### Scenario: closed with no answer

Given a completed exploration saved two options or discarded the session,
When a fix depends on choosing one,
Then closing the blocker does not start the fix and the Assistant offers independent work while the choice waits.

### EXP-END-5: Publish the reviewed whole

WHEN publishing `hitl-explore`, the Worker SHALL submit all retained work together in one PR with fresh human review and confirmation whenever the head, retained work or exclusions change before integration.

#### Scenario: only the base changed

Given an approved disposition and a clean queue merge producing a different head,
When the queue would run the new head,
Then the PR returns to draft and the issue to Working with the reason, freeing the slot for other work until the new review and proof permit resubmission.

### EXP-END-6: Stay in the same conversation

WHEN returning to the same live chat, the person SHALL be able to continue from its current board without a PR, including on another supported device.

#### Scenario: unfinished local comparison

Given two local alternatives and no publication,
When returning to the same live session,
Then neither a new assignment nor a shared revision is needed to discuss them.

## From thinking to commitment
Status: implemented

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

IF a consequential choice needs human judgment, THEN the specification Worker SHALL use the existing direct-human Input needed sequence in the same chat with the failing case, trade-off and recommendation, never asking the Assistant to decide.

#### Scenario: an existing rule suffices

Given an apparent ambiguity about who can act,
When the governing rule already names the reviewer,
Then the Worker cites it without reopening the choice or pausing.

#### Scenario: no rule settles shared approval

Given two releases that might share a decision and no agreed answer,
When resolving the case requires new intent,
Then the Worker pauses, notifies and records notification before asking the person directly whether one approval should clear both, explaining the risk and recommending separate approval.

### EXP-SPEC-6: Clarify without changing the design

WHEN resolving an apparent gap, the specification Worker SHALL first use the agreed sources and seek any agent-answerable clarification from the Assistant with citations while Working, distinguishing it from a human decision.

#### Scenario: the authority is already recorded

Given a question the Assistant can settle from an existing rule,
When the Assistant identifies that rule,
Then the Worker checks the failing case against it without a pause, changed design or new source.

#### Scenario: human answer clarifies

Given a human-only question raised through Input needed,
When the person's answer clarifies the existing design without changing authority,
Then the same Worker records the decision summary and resumes under the existing notification and answer checks without repinning.

### EXP-SPEC-7: Repair the design outside specification

WHEN the recorded answer changes the design, the authorized topic owner or a separately authorized exploration writer SHALL correct Current thinking and all affected designs and repeat the whole-design check before the person reviews the corrected revision.

#### Scenario: a second conflict

Given the first correction breaks a linked journey,
When the writer rechecks the designs,
Then the writer reopens the conflict and repeats the update and check after resolution; the paused specification Worker edits neither the board nor its designs.

### EXP-SPEC-8: Resume on corrected authority

WHEN the design changes during specification, the same specification Worker SHALL resume only after the person reviews the complete corrected revision and the Assistant amends the source with approval, then retest the failing case against that revision before relying on it.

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

WHEN evidence challenges an assignment during delivery, the Worker SHALL bring the failing goal, trade-off and recommendation to the person under the existing intervention rules, awaiting recorded authority, any required amendment, approved requirements and separate authorization for additional delivery rather than taking direction from an edited board.

#### Scenario: a correct list still misses a risk

Given a substitute receives notice but has no authority to approve,
When the person now requires a team view before release,
Then the Worker pauses and records the authorized scope decision, awaiting any amendment, updated specs and separate authority to build the addition.

### EXP-SPEC-10: Explain the impact of a scope change

WHEN the person raises a possible scope change with the Assistant during delivery, the Assistant SHALL first hold consequential action under GATE-GO-4 and ASSIST-SUPERVISE-5, asking a running Worker to hold but preserving a human wait without contact except for a human-requested hold, then explain the dependency and additional cost, identifying unknown costs as such, before seeking confirmation.

#### Scenario: change raised elsewhere

Given the Worker is running and the person raises the conflict with the Assistant first,
When adding the team view would require new specs and delivery work,
Then the Assistant first asks the Worker to hold the affected action, explains the prerequisite and extra cost and leaves the assignment unchanged unless confirmed and authorized through the proper owners.

#### Scenario: a scope question during sign-off

Given the Worker is waiting for a named reviewer's answer,
When someone discusses adding the team view with the Assistant without requesting a hold,
Then the Assistant holds its own consequential action and explains the dependency and cost without messaging the Worker, re-asking the sign-off question or treating the discussion as approval.

### EXP-SPEC-9: Return evidence from use

WHEN evidence from use contradicts the intended outcome, the Assistant SHALL bring the finding and its limits back to the person against the goal without assuming a remedy or redirecting delivery.

#### Scenario: releases still stall

Given the handoff passed its scenarios but a reviewer missed the new assignment in use,
When the Assistant receives that evidence,
Then it explains the gap to the person and proposes checking what happened before assuming a brighter notice would help.

## Reading alongside chat
Status: implemented

### EXP-VIEW-1: Optional live board

WHEN requested in a supported chat with a working provider, the Worker SHALL open a read-only canvas following that chat's Markdown board immediately as it changes without disturbing reading position or expansion.

#### Scenario: live edit

Given an expanded question halfway down the board,
When the Worker inserts a decision above it,
Then the reader immediately sees the updated board at the same question with its detail still open.

### EXP-VIEW-4: Complete exploration without the panel

IF the canvas is declined, unsupported or fails to launch despite an intact installation, THEN the Worker SHALL support the entire exploration in chat and Markdown alone, explaining any failure without requiring personal installation, a browser command, server, ports or tunnels.

#### Scenario: no panel

Given the host cannot launch the canvas or the connection lacks support,
When a person wants to compare designs or make a decision,
Then the Worker explains the limitation and offers the same reasoning, files, choices and review in chat and Markdown without requiring a server, browser command or personal install.

#### Scenario: listed but cannot launch

Given the installed files verify but opening the listed canvas fails,
When the person chooses a single approval action with shared risk visibility in chat,
Then the Worker explains the failure, updates Current thinking and both Markdown designs, checks reassignment and remaining blockers together and shows the exact retained and excluded changes for final review and confirmation without the panel.

### EXP-VIEW-5: Notice only the displayed change

WHEN a newer version of the displayed design is available, the canvas SHALL offer Show latest only for that design until refreshed or closed, preserving the reader's place through saves.

#### Scenario: another design changes first

Given the reader opens the personal view from an expanded question,
When the team view changes and then the personal view changes,
Then only the second save prompts Show latest and Back to board returns to the expanded question without carrying over the notice.

### EXP-VIEW-6: Return to the board

WHEN the reader chooses Back to board, the canvas SHALL restore the reading position and expanded questions on the current board.

#### Scenario: board updated behind the design

Given an expanded comparison and a design open over it,
When an earlier board section grows and the reader returns,
Then the same comparison is in view and expanded on the updated board.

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
Status: implemented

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

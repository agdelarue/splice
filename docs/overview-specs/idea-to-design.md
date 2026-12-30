---
type: overview-spec
summary: "How the Factory Assistant and Workers use contracts and skills to carry choices from exploration into specifications and delivery."
covers: ["docs/constitution.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/lead-settings.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/spec-check.md", "docs/technical-specs/factory/ci-queue.md"]
---

# From idea to design

**Planned experience.** You bring the **Factory Assistant** an idea. It can challenge it,
compare alternatives and help you settle a small question right there. When an assignment
deserves a separate conversation, the Assistant offers a contract and, on your go, starts a
**Worker**. A Worker is a generic agent accountable for one assignment.

The contract says **what the Worker may do and what counts as finished**. Its kind selects
the **skills**, instructions for how to do the work. An **Exploration Worker** is simply a
Worker on `hitl-explore`. You can think together, try things out and shape a design in any
order. [Guiding an exploration](guiding-an-exploration.md) shows how the agent picks a useful
next move without making you manage a process.

[Six contracts](#six-contracts) · [Skills by role](#skills-by-role) ·
[Keeping the result](#keeping-the-result) · [The exploration board](#the-exploration-board) ·
[When a choice changes during delivery](#when-a-choice-changes-during-delivery) · [A first use in SPLICE](#a-first-use-in-splice)

## Six contracts

**Today**, [Contracts and kinds](../product-specs/factory/contracts.md#kinds) defines six kinds.
`hitl-decide` ends with an accepted decision on an issue. **In the first version of Exploration**,
`hitl-explore` replaces it directly. A decision stays with its goal and reasons in product thinking. If you authorize
a choice, the issue points to it. The other five kinds remain. `hitl-` means working with you;
`afk-` means working independently within agreed limits.

| Contract | Outcome and evidence | Guidance beyond the common Worker role |
|---|---|---|
| `hitl-explore` | Work through one choice or a whole design together. Publish what is worth keeping in a pull request (PR), or finish without a PR if there is nothing to keep. Neither requires a commitment to build. | `splice-exploration`; `splice-spec-authoring` for overview documents |
| `afk-research` | Investigate without deciding. Deliver evidence and its limits in one new dated research folder. | `splice-spec-authoring` for research conventions |
| `hitl-spec` | Shape the specification text together. The named person accepts the exact proven revision. No prior exploration required. | `splice-spec-authoring` |
| `afk-spec` | Write from a named, accepted source. An independent reviewer checks the result against it. For a design, cite the particular choice and revision, not the entire board. | `splice-spec-authoring` |
| `afk-deliver` | Implement approved requirements. Prove each scenario with a passing test marked for its requirement. Alternatively, show that no specified behavior changes. | `splice-spec-authoring` and relevant project skills |
| `afk-fix` | Correct a narrow, understood defect. Show the regression test failing before and passing after. A new product choice is outside this assignment. | `splice-spec-authoring` and relevant project skills |

**Which route?** A quick comparison in chat needs no contract. Keeping a small agreed edit to
an existing overview uses `afk-spec`. Trying a mockup together can fit inside `hitl-explore`.
Commissioning a comparison that needs its own owner and evidence calls for `afk-research`.
What you're asking the Worker to do matters more than the format of the result.

**An issue can close while a question stays open.** Suppose a fix depends on choosing one
of two designs. Today, [Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch)
checks for open blocking issues. Closing the exploration would remove that block even if we
published both designs and chose neither. In the planned experience the Assistant still needs
the accepted choice before it can offer work that relies on it. It can offer independent work
in the meantime. The same distinction matters when settling a first constitution.

## Skills by role

**Proposed minimum change.** Keep one common Worker skill. After verifying the assignment,
the Worker uses its kind to load the additional skills above. Keep that mapping in the
common skill, not in each issue. Load task-specific guidance only when needed. The table
uses existing skill names, including the current technical name of the common Worker skill.
Only `splice-exploration` is new. A skill never grants permission.

| Skill and phase | Factory Assistant | Worker in a separate session |
|---|---|---|
| `splice-factory-assistant` · intake to follow-up | Frame work, maintain contracts, coordinate assignments, relay outcomes and learnings | Not loaded |
| `splice-exploration` · **new** · thinking, trials and design | Challenge an idea in chat, offer a comparison or a handoff | Maintain the board and linked designs, try ideas, recommend a choice |
| `splice-delivery-lead` · assignment to closure | Not loaded | Common Worker skill: own one assignment, load its guidance, stay within bounds, prove the outcome and report back |
| `splice-github-issues` · framing and handoff | Write and maintain the issue | Read the contract, its sources and dependencies |
| `splice-delivery-workflow` · throughout a contract | Handle approval, dispatch and supervision | Start, pause, prove and finish |
| `splice-cli` · when a factory command is needed | Run Assistant commands | Run Worker commands |
| `splice-spec-authoring` · research, specs and proof | Find the governing specs and accepted source | Apply the relevant document, review and test rules |
| `splice-setup` · upkeep | Diagnose and arrange repairs | Carry out authorized setup work, upgrades or removal |
| `splice-config` · shared defaults | Review repository settings with you | Not loaded |
| `splice-preferences` · private settings | Available on your request in the current runtime | No assignment |
| `splice-upgrade` · release selection | Review an upgrade or rollback | Use `splice-setup` for the actual change |
| `splice-init` · installer plugin | Runs in its own chat before the Assistant | No assignment |

The Assistant stays available. It doesn't run a second investigation while a Worker waits or
start another Worker for a change of activity. Only the Assistant writes contracts and starts
Workers. Approving a contract and [giving the go to start it](#organizing-exploration) are distinct.

Today every `hitl-` assignment uses the `critical` tier, which selects the model where configured.
It still has a separate limit in AI credits. A short comparison doesn't need the budget of
a larger investigation. Nor does a promising result authorize more spending. The issue records
usage; missing measurements are unknown, not zero. See
[Budget and usage](../product-specs/factory/budget-and-usage.md#spend-tracking).

## One board, linked designs

The **exploration board** is one area's **product thinking** in a readable Markdown document:
the goal, current approach, alternatives, choices, reasons, evidence and open questions.
As **product designs** emerge, the board links to them. They show how the choices work
together and can be alternatives or complementary parts of the experience.
The Worker maintains both kinds of document with you, using the overview
format in [Specs and research](../product-specs/factory/specs-and-research.md#overview-specs).
A **spike** is a disposable experiment, not a third required document.

| When something changes | What the Worker checks next |
|---|---|
| **Thinking:** a goal, assumption or choice changes. | Follow it into each affected design. Revise the walkthrough and identify any experiment that no longer answers the question. |
| **Trial:** a mockup, prototype or benchmark surprises us. | Record the observation and its limits beside the question. Change the design or reopen the choice it called into doubt. |
| **Design:** choices that looked sound separately conflict. | Show the competing goals on the board. Compare alternatives or try the smallest example that could distinguish them. |

The links explain **why** two things matter to each other. For example, a personal list
depends on who can act, while a team view depends on what's at risk. Both use the same
approval. Follow a change back to its goal, across to the other view and forward to the
affected work. The [delivery example](#when-a-choice-changes-during-delivery) shows why.

**How that map reaches implementation.** The constitution gives us the goal. Thinking
explains why the personal list is worth trying. A design shows the list in use. Neither
page sets the approval rule. Today's documents already give us links for the rest:

- An overview's `covers` identifies the detailed specs it describes. When the approval
  rule changes, the spec check can point back to the pages to review.
- A product spec defines what people can do. A technical spec names the product
  requirements it supports in `implements`. `depends_on` identifies other documents it
  relies on. Explain the assumption in words too: receiving a notice isn't authority to act.
- A delivery contract names the requirements in scope. Its evidence connects each
  scenario to a passing test marked for that requirement. The issue tells us **what was
  authorized and verified**, not **what the product should do**.

## Organizing exploration

Suppose you keep checking every Worker's chat to see who needs you. You suggest a dashboard.
The Assistant offers a comparison. One Worker is fixing a failing check. Another needs you to decide
whether to change the scope. A dashboard could show both, but a view of decisions awaiting you would
show only the second. If that distinction answers your question, you're done.

**Keep the insight.** The Assistant can suggest adding this to the existing board on supervising
deliveries, right in the conversation:

> A delivery can be blocked without needing our attention. A Worker can fix a failing check without
> us, but needs our decision to change the scope.

**Publish the addition.** The Assistant shows where the wording fits on the board. If you want
to keep it, the Assistant prepares a GitHub issue and asks in the same conversation for your go
to start a Worker on `afk-spec`. The Worker takes the agreed edit through review and a PR.
You don't need to repeat the brief, start an exploration session or decide
which view to build. If a Worker already owns the board, the Assistant points you to that
conversation instead of starting a competing edit.

**Explore further.** You can keep exploring whether or not you publish that insight. If the topic
needs its own space, the Assistant offers an **exploration session**: a separate conversation
with an Exploration Worker. The Assistant stays available for other work.

### From the Factory Assistant to an Exploration Worker

The Assistant's invitation doubles as the Worker's brief. It carries the goal, what you know,
what's still open and the agreed limits. You can correct it right in the conversation:

> **Factory Assistant:** You want to stop checking every delivery chat. Being blocked doesn't
> always mean a Worker needs you. I can open an exploration to compare two views: every blocked
> delivery, or just the decisions that need you. We'll use examples, not change the dashboard.

Once you approve `hitl-explore` and give the go, the Assistant starts the session with that
brief. For a new topic, the Worker starts a board from it. When you return
to an area, the Assistant points to the shared revision of its thinking document and explains
what's new. The Worker reads it, offers the board and brings a case you haven't considered:

> **Exploration Worker:** Two deliveries need approval. One needs yours. The other needs a teammate's
> and is holding up a release. A personal list would hide that risk. I'd try keeping your decisions
> together and showing what's holding up the release separately.

You can challenge the premise: perhaps release risk is someone else's concern. Either way, the
Worker's first contribution has advanced the discussion. You haven't had to repeat yourself or
approve a dashboard.

### Keeping one decision

Suppose you settle just the purpose of the personal list. The Worker adds the choice to the
existing thinking document, next to the alternatives you considered:

> Show only decisions that need my response on my personal list, so I can tell at a glance
> when to act. A release waiting on someone else still matters. Where to show that risk is open.
> For approvals this relies on [Human gates](../product-specs/factory/human-gates.md#human-sign-off):
> the named reviewer can act, not necessarily the person receiving the notice.

That can be the whole outcome. If you settle it in the Assistant chat instead, the Assistant
can arrange the same small addition. The issue records what you authorized and points to the
decision in the revision you accepted. It doesn't need a second copy of the reasoning.

Months later, someone suggests putting every release blocker on the personal list. A Worker
returning to that product area can explain why that would make your own decisions harder to
spot, without anyone remembering the issue number. It can reopen the question of release risk
without assuming you've changed your mind about the list.

### Choosing what to try

**Make an idea as tangible as necessary to advance the discussion, but no more.** There is no
prescribed order. Take the shortest path to a design that serves the goal.

**Try something before designing.** If you can't tell which deliveries belong on your list,
try sorting the same examples in two mockups. One groups deliveries by status, the other by
who needs to act. If that comparison settles the grouping, design around it. There's no need
for another prototype to answer the same question.

**Design first and test a risk.** If the grouping is clear already, work through the design.
A release is waiting on a teammate. They pass the decision to you. A mockup shows where the
item ends up. A working prototype lets you find out whether you notice the change while
reading another decision.

If you miss it, try a different way to signal the handoff. If you see it but can't tell whether
you're now responsible, go back to the question of ownership. The Worker captures what the trial
revealed in product thinking and works through the implications with you in the design. You can
discard the prototype without losing the reason for the change.

**Try the case that challenges both views.** A decision now needs you **and** holds up the
release. Moving it from one list to the other would hide a real risk. The design needs one
decision visible in two places, not two copies for different people to resolve. The comparison
in [Guiding an exploration](guiding-an-exploration.md#try-it-here) makes that
distinction visible without building a dashboard.

### Working in parallel

The Factory Assistant coordinates work across exploration sessions. Before starting them in parallel,
it points out possible dependencies. If one topic needs an answer from another, it suggests which to
explore first. If both turn on the same question, it suggests exploring them together. You decide.
If you spot a connection later, you can ask the Assistant to regroup or reorder the work. Sessions
don't automatically pass findings to one another.

## What exploration can change

**Planned.** Exploration changes only the topic's thinking and design pages, their entries
in the overview index and its own folders under `spikes/`. You can use as many folders as
you need. One might hold a mockup with the exact type and spacing you want to compare.
Another could hold a working prototype. A third could benchmark two ways of updating the
display. Product code, build settings and unrelated documents stay out of bounds, as do
the constitution and detailed specs. Permission to make a prototype isn't permission to
try it on real data or shared systems.

You can keep a spike through a pull request, refine it while you work on the design and specs,
and remove it when it stops helping. Publishing the experiment doesn't authorize shipping it.
**Today**, a spec assignment cannot publish spike code and a research assignment cannot
update the board. The new contract needs its own publication boundary.

**A choice you can see.** Suppose you choose to show the deliveries that need your attention
above the rest so you can spot a request without scanning every row. That decision can point to
the grouping in a particular mockup. It needn't adopt the mockup's colors or require the prototype's
sorting algorithm. Someone can open the example to see what you mean or read the decision alone
to understand what you chose and why.

**A constraint on that link.** Today's [Spec check](../technical-specs/factory/spec-check.md#links-and-indexes)
rejects a relative link from an overview directly to a prototype's HTML outside the docs root.
The design needs a reference that identifies the reviewed example, not permission to link
specs to arbitrary code. One option is to point to a Markdown explanation of the example in
the spike and identify the exact revision with the decision.

**Before retiring a spike**, set the example aside. Can someone still tell what was chosen,
why and where the evidence stops? If not, preserve the missing detail first. Point any
historical reference at the version reviewed, not a disappearing file in the current tree.

### Keeping the result

**Two ways to finish `hitl-explore`.** What matters is whether there's something worth
keeping, not whether you've picked a design or decided to build.

**A review to try.** The Worker shows the actual changes, not just the board. In one
conversation, distinguish what you want to keep from any choice you want to pass on.

| Your intent | What the Worker finishes | What the Assistant can take forward |
|---|---|---|
| Keep both dashboard ideas for later. | One PR with the thinking, two alternative designs and the comparison. | A place to resume. Neither design is an accepted source for a spec. |
| Keep the same work and settle which decisions belong on the personal list. | The PR includes that decision and its reason. The issue identifies the accepted rule and revision. | Propose a spec for that rule alone. The team view stays open. |
| The existing product is enough and we should explain why. | A PR preserving the decision not to build and the evidence behind it. | Explain why the idea was set aside if it comes up again. |
| A misunderstanding is cleared up. Nothing needs saving. | No PR and no repository change. | Report the outcome, not a new decision or a new place to resume. |

**Publish what matters.** The Worker checks the selection and shows you a fixed revision
before submitting it to the delivery queue. An edit to that selection needs fresh review.
The PR comes **after** the review, so a live board or a link to a future PR can't identify
what you accepted. Approval to publish never authorizes implementation.

Check the agreed paths, document links and what the evidence supports. A benchmark used
to choose an approach needs its workload, conditions and limits. A spike doesn't need a
production test suite, but neither can it count as proof of the product. The
[Test plan](../product-specs/factory/test-plan.md#selection-by-changed-paths) selects checks
by path. Calling work exploration doesn't isolate a spike from test discovery, builds or
releases, or waive the project's required checks.

**Finish without a PR.** The board may already have changed as you talked. The Worker
can't infer that those edits are disposable, discard someone else's work or ignore a failed
check. A proposed close shows what would be left out, confirms there's nothing to keep
and verifies no changes or PR remain for the assignment. The issue still accounts for
the work, its cost and the evidence for closing.

**Still to specify.** What exactly does the person confirm? Our proposal is one review
of the outcome, naming any accepted choice separately, even when the answer is *none*.
The contract can allow either ending from the start. Proof for one ending can't be used
for the other. The [short example](guiding-an-exploration.md#how-you-finish) shows what
this could feel like.

## What resuming means

**Planned scope.** A new exploration session can pick up earlier thinking only from a revision
of the thinking document pushed to the repository and included in a PR. Recovering an interrupted
chat, local edits or a branch pushed without a PR is outside this experience. Switching back to
a conversation that's still running isn't starting a new one.

The PR identifies shared work, not consent. For example, you can return to the comparison
of two designs without either being approved. The Assistant identifies the revision and
whether it was integrated. Today's [CI queue](../technical-specs/factory/ci-queue.md#promotion-and-settlement)
merges a PR as a single new commit and records both the submitted and integrated versions.
The branch name alone wouldn't tell the next Worker what was reviewed.

The exploration board shows the area's current approach and the choices around it. The Worker starts
from the need you bring today. It connects it to earlier reasoning, even if the previous discussion
ended with no open questions. You can build on an earlier decision or question it.

**Try returning with a different goal.** Undo in a single-author editor restores the previous
version. Now add shared editing. The Worker can explain from product thinking alone why that
choice worked and why it could erase a colleague's work. It suggests reopening the mechanism,
not the goal of easy recovery. Reversing only your edit might still break a colleague's agenda,
as [From idea to design: product thinking](idea-to-design-thinking.md#returning-to-a-product-area)
illustrates. Try that case before settling on a replacement.

Show just the board to someone returning. Can they explain the overall approach, the questions under
discussion, what's settled and what's still open in about a minute, as the
[SPLICE constitution](../constitution.md#3-guiding-principles) suggests? Only the person can tell us
whether it felt easy to pick up. There is no deadline for deciding.

## The exploration board

**Planned.** The Worker maintains the board automatically. You choose how to follow along:

- **Stay in chat.** The Worker brings the next question, the trade-off and its recommendation
  into the conversation. You don't need a second view to take part.
- **Read the Markdown.** Open the complete thinking document, including the reasons behind
  decisions, evidence and links to designs. It stands on its own without the original chat.
- **Open a canvas.** In a supported chat, ask for a live, read-only view beside the conversation.
  It follows that topic's document in the Worker's own working copy. If you close the canvas,
  the Worker keeps updating the document. You can reopen the view at any time.

**Try switching topics.** Expand a question about which deliveries need your attention.
Switch to an exploration of slow first visits. Its canvas shows the benchmark, not the
dashboard. When the first Worker saves a change, the benchmark stays put. Switch back to
see the updated board, with your question still expanded or the design still open where
you were reading. If you deliberately closed that canvas, switching back leaves it closed.

**A second goal: change devices.** Start on a workstation and continue the same live chat
from a laptop. On a supported connection you should be able to see the latest thinking
and follow the design links without running a server or configuring ports or tunnels yourself.
You don't need a PR to change devices. If the canvas isn't available, you can still use the
conversation and the Markdown.

**Design to try.** The board puts **current thinking** and **open questions** at the center. Current
thinking explains how the pieces fit together without making you reconstruct the approach from
individual decisions. It describes our best understanding, not a finished design. Open questions
show where that understanding is incomplete.

An **open question in focus** is one we're exploring now. Its short summary stays visible. Expand
the question to see the reasoning so far, the alternatives still in play and a concrete way to
continue. You can keep two related questions expanded at once. Expanding a question to read it
doesn't put it in focus.

In [From idea to design: product thinking](idea-to-design-thinking.md#current-thinking),
the **Current thinking** section tries three short descriptions side by side: think together,
try things out and shape the design. These are activities, not required steps or documents.
The Exploration Worker maintains that account as we talk. A renderer can read it
and the labeled points elsewhere on the page in one pass, without another agent interpreting the chat:

- **Goal** and, when relevant, **Principle** give the larger purpose.
- **Open** marks questions worth exploring, without prescribing an order.
- **Focus** replaces **Open** on each question under discussion. The first paragraph shows what's
  at stake and a suggested next move. Expand it for alternatives, what you've tried, what you
  learned and the limits of that evidence. Link to a useful experiment here rather than keeping
  a separate inventory.
- **Designs** appears when there is a design to inspect. Each entry links to a design and briefly
  explains its contribution or the alternative it represents. The design links back to the
  thinking behind it. In the canvas, **Back to board** appears only inside a design and returns
  you to your place with the same questions expanded. Linking a design doesn't imply approval.
- **Decided** identifies choices we stand behind and can revisit. A link can show the part of a
  spike that illustrates the choice.

The Worker revises the thinking document in place as our understanding develops. The board can
highlight several questions or none. Those highlights don't prescribe what to explore on a later visit.

Give each decision a short reference within its thinking document, independent of where it appears on the board.
For example, `D3` explains why the Factory Assistant coordinates sessions without the sessions
automatically sharing findings. You can challenge that reasoning without reversing the decision.
Moving the paragraph or showing a different selection of decisions doesn't change what `D3` refers to.

Only points worth showing on return need a label. When research informs a choice, the Worker links the
source beside it and explains what the evidence supports and where it stops.
Someone can challenge the conclusion without repeating the search or reading the chat.

**How to tell if it works.** Settle an open question, update **Current thinking** and save the document.
The board should show the revised approach and the decision, with no stale question or second drawing
to update. Seeing that edit live doesn't make it resumable. The revision containing it needs to be
pushed and included in a PR.

**Try changing a design while someone reads it in the canvas.** The board stays live. The open design
stays still. A change to that design alone offers **Show latest**; an unrelated edit doesn't.
Following a heading in the same draft shouldn't silently switch versions. Opening the design
anew shows the current draft. Neither view is the fixed revision used for sign-off.

### How the agent uses the board

**Proposed guidance for the shared exploration skill.** The agent maintains the thinking document from
the conversation. You don't fill it in. The Factory Assistant can use the same judgment in a
short exchange without starting a board. A Worker can carry it through a longer exploration.
[Guiding an exploration](guiding-an-exploration.md#what-changes-the-next-move) illustrates how
the same idea can call for a comparison, a prototype or a recommendation for approval.

Before recommending approval, try the case most likely to overturn the proposal. If a doubt
could change it, explain the trade-off and recommend one way to resolve it. Otherwise name
the smallest useful choice, its consequences and what it leaves open. Don't ask for a
decision on the entire board.

Only your explicit agreement settles the choice. Keep its scope and reason beside the decision
and identify the part and revision you accepted. A later edit doesn't inherit that approval.
The Assistant can propose a spec contract for the accepted part. That doesn't start work or
replace formal sign-off. Under today's [Human gates](../product-specs/factory/human-gates.md#human-sign-off),
a human criterion requires the named person's own issue comment. For `hitl-spec` it must
identify the exact proven commit.

## Trying an idea while exploration continues

**Proposed boundary.** The [SPLICE constitution](../constitution.md#6-factory-mechanics-and-safeguards)
calls for continuous collaboration and scoped delegation. A Worker can try a small comparison
within the agreed scope and budget. If you need independent evidence, the Assistant can offer
`afk-research` with its own budget and authorization. That Worker owns the investigation, not
the board. For example, compare a visual map with a short recap while the exploration continues.

The research Worker returns findings and limitations, not a ruling. Today a Worker can
read a research folder only when its contract names it. The Assistant needs to include the
source in the receiving assignment, amending it with authorization if necessary.
The Exploration Worker relates the comparison to the question you are now considering.
Evidence that people can resume a discussion quickly would say little about whether they can identify
the version under review. A result returns to the discussion that requested it, not to every session.
Which tasks need a contract and how to bound their cost remain open in
[From idea to design: product thinking](idea-to-design-thinking.md#exploring-while-someone-tries-an-idea).

## When a choice changes during delivery

**Start with a narrow agreement.** You accept a personal list for decisions assigned directly
to you. The Assistant cites that part of the design at the agreed revision in `afk-spec`. You
could instead shape the wording in `hitl-spec`. The **product spec** describes what you
see: only your decisions. The **technical spec** states the guarantee that makes this true:
an approval belongs to the named reviewer. The issue records the work authorized, not a
second definition of the rule. Once approved requirements are on the default branch, the
Assistant can offer `afk-deliver` for them. The team view can stay undecided.

**Try an integration case.** Imagine a project that forwards notifications to a substitute
during an absence. While connecting the list to those notifications, the Worker tries a release
waiting on an absent teammate. The substitute receives the request, but only the named reviewer
can approve. The list worked in every example where the recipient and approver were the same.
Here it could offer an action the substitute can't take. Filtering that item out is correct
for the personal list but gives the substitute no way to track the risk there.

**Show the conflict, not just the failing case.** Keeping releases moving and protecting
approval authority are both worthwhile. The Worker checks the accepted rule and
[Human gates](../product-specs/factory/human-gates.md#human-sign-off) before raising the
trade-off. The comparison in [Guiding an exploration](guiding-an-exploration.md#try-it-here)
suggests a narrower alternative: keep the personal list for authorized decisions and show
the substitute the risk without an approval action. The approval rule already settles who
can act. The choice for you is whether to add risk visibility now or defer it.

**Keep the two records straight.** A live design edit doesn't instruct the delivery Worker.
If the work needs a change of intent, that Worker pauses and brings the choice directly to
you. If you reopen dispatched work with the Assistant, it first requests a hold on the
affected action. You can preserve the original scope or change direction.

**Suppose you want both views before release.** The delivery Worker records a summary of
your decision on the issue. The personal list can still be built as agreed, but releasing
it now depends on the risk view too. The Assistant shows that dependency and any additional
cost. Only the Assistant can amend the assignment, with your approval. If it needs an
amendment, the Worker waits for it before resuming.

The Assistant can propose separate work for the new view. The Worker authorized to update
the product thinking records why the goal changed and revises the designs. The spec author
turns visibility without delegation into precise behavior. Only after approval of those
requirements and authorization of the work can a Worker build the addition. Proof of the
original list alone no longer answers the question.

**Check the result together.** The delivery Worker proves with marked tests that the
substitute can see the risk but can't approve, the assignee can still act, and one approval
updates both views. The queue checks and integrates the proven change. Those tests don't
tell us whether anyone notices the handoff. If a release still stalls, the Assistant brings
that observation back to the goal. Try the transition with a busy reviewer before changing
permissions or assuming that a more prominent notice would help.

## A first use in SPLICE

**Planned test of usefulness.** Ask when an experiment deserves its own investigation.
The Assistant contrasts comparing two sketches with relying on a benchmark to choose an
architecture. On your go for the approved exploration, a Worker starts a board for this
new topic. It tries a harder case: the benchmark is cheap, but a wrong answer could commit
the team to a costly rewrite. Compare two mockups of the same result. One shows only the
fastest run. The other reveals it measured repeat visits, not the slow first visit we care
about. Would another run help, or should someone independently check what we're measuring?
Keep both approaches and the limitation without choosing.

Return with a new need: the team wants to repeat the benchmark on every change. A fresh
Worker should find the published comparison, explain why the choice stayed open and
distinguish a disposable trial from a check the team will have to maintain. It shouldn't
need the old chat. If that explanation is all you need, finish without another PR. The
previously shared thinking is still there.

**From this design to specs.** Today's [Contracts and kinds](../product-specs/factory/contracts.md#behavior-change-route)
already provide a way to specify a new kind. Use `afk-spec` for a precisely accepted choice
or `hitl-spec` to shape the actual specification together where choices remain. Neither is
a temporary exploration contract. For example, the product spec can describe what you see
when keeping two options. The technical spec can define how the record distinguishes that
outcome from accepting a particular choice. `afk-deliver` can then target approved
requirements on the default branch.

| What can be tried separately | What needs to work together for this first use |
|---|---|
| A short conversation or a walkthrough of the skill | Both agents use the same guidance. The invitation carries the goal and limits. The Worker contributes a new case rather than asking for the story again. |
| An optional canvas | Each chat follows its own thinking document and design links. The same exploration works without a canvas. A new Worker can find the shared revision without mistaking it for approval. |
| A mockup or benchmark | The contract bounds the pages, index entries and spikes. Findings survive retirement. A spike neither ships as product nor supplies its proof. |
| A rehearsal of either ending | The form, instructions and checks agree on `hitl-explore`, the evidence for each ending and the exact choice, if any, that can guide specs. Older accepted decisions remain intelligible. |

**How would teammates get the canvas?** The proposed workspace extension comes with the
repository's pinned SPLICE release. A teammate gets it with the checkout, without a separate
installation. Today the plugin only installs SPLICE and the release doesn't include a canvas.
[Installation and doctor](../product-specs/factory/installation.md#installing-splice)
would need to cover ownership, installation, verification, upgrades and removal of the extension.

**When can we use it here?** Today SPLICE's own factory runs an installed release, not
the proposed change it is testing. A validated preview can itself be installed through an
authorized upgrade when no other assignment is reserved or active. That lets us try the
experience in a new conversation before promoting the preview. See
[CI and releases](../product-specs/factory/ci-and-releases.md#preview-releases-in-splices-own-factory),
[Delivery lifecycle](../product-specs/factory/lifecycle.md#splice-upgrades-run-alone) and
[Installation and doctor](../product-specs/factory/installation.md#upgrading-to-a-preview-release).
We don't have to settle how to automate a map of dependencies or delegate every kind of
experiment to learn whether this helps us design the rest of SPLICE.

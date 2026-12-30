---
type: overview-spec
summary: "The reasoning, evidence and open questions behind the exploration phase and its relationship to product design."
covers: ["docs/constitution.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/spec-check.md"]
---

# From idea to design: product thinking

These choices describe a planned experience. They don't change what the factory permits today.

- **Goal:** Help people and AI turn an emerging need into a coherent product design, without committing prematurely to building it.
- **Principle:** Make an idea as tangible as necessary to advance the discussion, but no more.

## Current thinking

**Exploration** can start and finish with the Factory Assistant. For a dedicated session,
the first version uses `hitl-explore` with a **Worker**, a generic agent. The contract sets
the goal and limits. Its kind selects the skills. Both agents use the same exploration skill,
from a quick comparison to a design we can approve.

- **Think together:** What matters and why? Trace a changed choice into the designs and
  assumptions it affects.
- **Try things out:** Compare mockups, use a prototype or run a benchmark. Bring the finding
  and its limits back to the question.
- **Shape the design:** Walk through the hardest case. If two choices conflict, revisit
  the goal or try the part we're unsure of.

> Design first → try the risky part.
>
> Try alternatives first → shape the design around what we learn.

**No fixed order.** Take the shortest path to a sound design. If another trial wouldn't
change the choice, recommend what to approve, what to leave open or why to stop.

**What we keep.** This board holds our reasoning. **Exploratory designs** show what different
choices would feel like together. A **spike** is an experiment we can discard without losing
the lesson. We can publish two alternatives without choosing either.

**What becomes part of the product.** We can accept just one choice. A specification Worker
fits it into the existing product design, the behavior people should see and the technical
guarantees behind it. An approved feature can wait for delivery while we keep exploring.
Follow [one choice into specs](#what-the-specification-worker-takes-forward) or see the
Worker's job in [From idea to design](idea-to-design.md#from-explorations-to-specs).

## Designs

- [From idea to design](idea-to-design.md): Follow an agreement into design, product and technical specs, see where the files live and trace a change of intent during delivery.
- [Guiding an exploration](guiding-an-exploration.md): Try two views of one approval, then compare specifying one choice with specifying both.

## What crosses into the product

### Two places for two different questions

- **Decided:** `D21` Keep boards, exploratory designs and spikes in `explorations/`. Describe the product we have committed to in `docs/`.

What might work? We can try mutually incompatible designs, keep both and change our minds.
What should the product do? Someone implementing a feature needs one coherent answer, even
while we question it elsewhere. Neither the polish of a design nor a successful trial decides
which side it belongs on. We switched between two working canvases. That doesn't mean a team
installing SPLICE gets a canvas today.

Organize exploration by topic and product design by the experiences that outlive those
conversations. [From idea to design](idea-to-design.md#where-the-files-live) gives the
planned names and locations. These three pages use today's overview format.

### Why design specs

- **Decided:** `D22` Use design specs, product specs and technical specs as three views of the same commitments.

A **design spec** shows how the parts fit together. It includes journeys and interactions as
well as architecture: who does what, how information travels and which relationships matter.
A **product spec** defines observable behavior. A **technical spec** defines the guarantees
that realize it. Architecture is part of design, not a fourth spec level.

Each list on a dashboard can be correct in isolation while a handoff makes a blocked release
disappear. The design spec is where we see the whole experience. If only the walkthrough
says the risk must stay visible, the detailed specs are incomplete.

### What the specification Worker takes forward

- **Decided:** `D23` An `afk-spec` Worker reconciles specific agreements with the existing product. It doesn't promote exploratory documents into specs.

```mermaid
flowchart TD
    accTitle: What carries a new idea into the product
    accDescr: Keeping alternatives permits a later return. Only selected choices enter a separately authorized specification job. Delivery is another decision.
    Explore["Explore possibilities"] -->|"Publish both options"| Return["A place to resume"]
    Explore -->|"Choose one part"| Source["Agreement at a<br/>specific revision"]
    Source -->|"Authorize afk-spec"| Specs["Reconcile design, product<br/>and technical specs"]
    Specs -->|"Review and approve"| Wait["Approved feature<br/>Not yet built"]
    Wait -->|"Authorize delivery<br/>and prove it"| Built["Implemented feature"]
    classDef choice fill:#fff4d6,stroke:#c99a1a,color:#49370c
    class Explore,Source choice
    style Built fill:#e1f4ec,stroke:#328267,color:#164c39
```

Keeping and choosing are independent. The same publication can preserve both alternatives
and settle one rule. A choice can affect several journeys; one journey can draw on choices
from several explorations. The Worker checks what must change **and what must stay true**.
An unresolved trade-off comes back to us. [Guiding an exploration](guiding-an-exploration.md#what-goes-into-specs)
shows why the scope of the agreement matters.

### Why approval must survive the wait

- **Decided:** `D24` Keep `approved` distinct from `implemented` on detailed features. A design spec has no separate status of its own.

Agreeing to carry a choice into specs gives the Worker a source. Approving the specified
behavior makes it part of the desired product. We can review that commitment, schedule it
later or revise it before building. None of that makes it available today. A design that
spans several features needs to say which parts work already and which are still planned.

## From idea to design

- **Decided:** `D11` In the exploration phase we try ideas and challenge assumptions. The exploration board shows our product thinking, not the design.

The [SPLICE constitution](../constitution.md#4-how-understanding-becomes-commitment) describes this
activity as **Discovery**. A design can prompt another round of exploration. We don't have to finish exploring
every question before we can try a design.

### Making an idea tangible

- **Decided:** `D12` Do the least work that will teach us enough to take the next step.

Start with what we need to learn. A sentence may expose a contradiction. A sketch can show two
layouts. If the choice turns on whether we can read a dense board at a glance, we may need a
mockup with carefully tuned typography and spacing. If we need to experience a live update, try a
working prototype. Stop when more work wouldn't help us decide what to do next.

### Choosing the shortest path

- **Decided:** `D18` Move freely between thinking, trying things out and designing. Take the shortest path to a sound design that serves the goal.

These are activities, not steps. What could still change the choice? We might need an example,
a conversation about priorities or a test of one risky interaction. We don't need all three
every time.

**This board is an example.** A working link isn't enough. If the board says a contract
selects a Worker's skills, we should be able to follow it into the design and find the actual
mapping. Trying the reader exposes omissions that a check for valid links can't find.

**A prototype can come first.** If we don't know what makes a list useful, compare two mockups
with the same deliveries. If that settles what belongs together, use the finding in the design.
Don't repeat the comparison just because the design now exists.

**A design can send us back to a prototype.** Compare mockups of a personal decision list
and a separate list of release risks. They look clear side by side. Now an approval changes
hands. Will we notice that a risk has become ours to resolve? Try the handoff in a working
prototype rather than debating another still image.

**A prototype can send us back to the question.** If we notice the change but still don't
know who's expected to act, brighter highlighting won't settle it. Revisit who owns the
decision. Keep what we observed and its limits beside that question. Revise the design once
we know what the handoff should do, then try it again if a doubt remains.

### Room to experiment

- **Decided:** `D13` Exploration can change only its topic's board and linked designs under `explorations/boards/` and its experiments under `explorations/spikes/`.

We can try competing approaches side by side without changing the product. One folder might hold
a mockup, another a code prototype, another a benchmark comparing two ways to refresh the board.
The question determines what we make. There's no required set of artifacts.

The boundary applies to repository changes. It doesn't grant permission to run an experiment
against a shared system, spend beyond agreed limits or publish a change.

**A new topic needs to be findable.** Use the same topic name in both places. The Worker
can find the board from that name and follow its links to the designs and experiments.
Starting an exploration shouldn't need an edit to the product's spec index.

### Keeping a spike

- **Decided:** `D14` Spikes are disposable, not necessarily short-lived. We can commit them through a pull request, refine them as the design and specs develop and remove them when they're no longer useful.

A prototype can help us agree on an interaction today and expose a gap in the spec later.
Keeping the prototype doesn't make its code part of the product. We keep what we learned in
the thinking document even if we decide to build nothing.

**Why a separate area?** Today [Specs and research](../product-specs/factory/specs-and-research.md#research-folders)
allows the same kinds of artifacts as dated research. We can discard a published research folder
as a unit, but we can't edit its files in place. A spike can remain a work in progress.

### What a decision points to

- **Decided:** `D15` A decision can point to an artifact in a spike to show the concept we chose.

An artifact can show **what we mean**, not just **why we chose it**. A decision can point to
one interaction in a prototype without choosing its layout, its colors or how it was built.

**Try it on this board.** Imagine we decide to keep the explanation we're reading open when the
board updates, so we don't lose our place. The decision could point to the live update prototype:
expand `D9`, then watch what happens when the agent edits another part of the document. A benchmark
comparing two ways to refresh the board answers a different question: which performs better on
the workload we tried?

### Retiring a spike

**The design's test.** Hide the example. If the choice, its reason and the limits of the
evidence are still clear, we can retire it. Otherwise preserve the missing detail first.
For a layout that might be an illustration in the design. For a benchmark it might be the
workload, conditions and measurements. A reference to what we tried points to that revision
so later edits or retirement don't quietly change the example.

### Who moves the discussion forward?

- **Decided:** `D5` The agent takes the initiative in exploration. It challenges the design and recommends what to explore next and why. People choose what to pursue.

Even a perfect account of the discussion leaves us doing too much if we have to spot every weak
assumption, invent the alternatives and set the agenda. The
[SPLICE constitution](../constitution.md#3-guiding-principles) treats creative challenge as part of
human flow. The agent should contribute a useful thought, not just ask another question.

If a fact can settle the matter, check it within the agreed limits. If we're still forming a view,
show how different choices play out in the same situation. Look for a case where a promising design
serves one goal at another's expense. Explain the trade-off before asking us to judge it. Sometimes
we need room to think, and sometimes the best advice is to leave the product alone.

**How the role runs.** An Exploration Worker is a Worker assigned `hitl-explore`, not a new
agent type. The Assistant and Worker can draw on the same exploration skill. Only the Worker
owns the assigned edits.

### What the exploration board shows

- **Decided:** `D6` The thinking document is the sole account of the board's current thinking. A person or a fresh agent can understand and extend it from that document alone.

It holds the goal, the approach we're considering, the alternatives, the evidence and its limits,
what we've decided and why. For each question in focus it explains where the discussion stands and
what would help us make progress. There's no second account to reconcile when the conversation ends.

This Markdown document is the board in full. If a walkthrough exposes a conflict, the agent puts
the conflict and its implications here. Links let us inspect a design or check the evidence, not
fill gaps in the reasoning.

### Finding the designs

- **Decided:** `D19` The exploration board links to one or more designs that come out of the discussion.

Two designs might be alternatives for the same need. Or one might describe a personal decision
list and another the release risks a team shares. We can keep working on one without reopening
everything in the other.

**The working design.** Use [Designs](#designs) once we have something to link to. Give each
design a link and one sentence about the question it answers or how it differs. The name fits
before and after a choice. Linking a design doesn't approve it.

**A conflict the reader exposed.** We want to see new thinking immediately, but we also want
to finish reading the choice we're considering. A design-only save could leave the old text
on screen without notice. A board edit or even following a heading could then replace it.

**What we tried.** Keep the board live, hold the open design still and offer **Show latest**.
In a browser trial, saving either design alone raised the notice. Following a heading kept
the earlier text. Switching drafts showed the revised comparison without losing the expanded
decision on the board. This tests the interaction, not whether a person notices the signal.
It doesn't turn a live draft into the fixed revision used for approval.

### How much design is enough?

**A format to try.** Start with the outcome, walk through a concrete experience, show what
could change the approach and name the choice someone can approve. Use these as prompts for
the agent, not fields the person has to complete. The reasoning stays here rather than being
copied into every design.

**What the comparison settled.** The five cases in
[Guiding an exploration](guiding-an-exploration.md#try-it-here) include all four combinations
of personal responsibility and release risk. The same approval can belong in both views.
Approving it removes our task, not necessarily the risk. That rules out moving the item
between mutually exclusive lists. The example tests the logic, not whether someone notices
a change on screen.

**A stopping test.** Show how the design meets the goal in a concrete case, including the
hardest trade-off. Name any doubt that could reverse the recommendation. If another experiment
wouldn't change the choice, offer the specific part we could approve and say what stays open.
We decide. A promising trial or an accurate summary isn't approval.

- **Open:** Can a fresh Worker choose a useful next move from the short design alone?

The walkthrough gives different answers for an uncertain grouping, a risky handoff and a
choice the evidence already supports. That doesn't show that an unfamiliar agent can make
the distinction. Try those cases without supplying the expected moves or this conversation.

### Returning to a product area

- **Decided:** `D7` Resume exploration only from a revision of the thinking document pushed to the repository and included in a pull request (PR).

We want to reuse the reasoning behind an area of the product when we work on it again. A new
feature can build on a settled choice, expose a limit or give us a reason to question it. We start
from the new need, not the last thing someone happened to be discussing.

This is about starting a **new** exploration session. Switching chats or continuing the same live
conversation from another device doesn't require publication. A chat, local edits and a push
without a PR aren't resumption points for a new Worker. Keeping the thinking through a PR
doesn't authorize building what it describes.

**What makes the choice reusable.** Explain the condition that made it work alongside the reason. A returning
agent can then challenge that assumption without reopening every decision on the board.

**An earlier decision.** Imagine an editor for one author. To undo the last edit we restore the
previous version. That's simple and safe because nobody else's work can have intervened.

**A new feature.** Shared editing changes that assumption. Restoring a whole version to undo my
last edit could erase someone else's later work. We still want easy recovery. It's the choice of
how to recover that needs another look.

**What to try.** Reversing just my words might still break the meaning of someone else's work.
Suppose I extend a workshop from two days to three and a colleague adds the third day's agenda.
Undoing my edit alone leaves a two-day workshop with a third day. Compare immediate undo with a
preview that shows the consequences for later edits. Neither alternative is a decision yet.

### A detour or a change of subject?

**What makes an open question active?**

We're trying a highlight for each question we're working through together. That's different from
highlighting everything we mention or ranking what matters most.

**The connection.** We could explore immediate undo and the scope of a preview together.
Mentioning that someone could prototype the preview doesn't mean we've switched to discussing
[how to delegate experiments](#exploring-while-someone-tries-an-idea).

**Working rule.** Highlight the choice we're weighing, not every topic we mention. Mentioning
the cost of a prototype doesn't shift focus. Comparing two spending limits does. Keep the
original question in focus too if we're still considering it.

Highlights describe the discussion, not the agenda for [returning to the area](#returning-to-a-product-area).
A new feature may put a decision in question even if nothing was left open.

## Preserving understanding

The aim is quick understanding, not a quick decision. We want to revisit an area with another
agent without reconstructing why it works the way it does.

Imagine coming back to a sketch of a map. We liked the sketch. Did we choose to build a map, or were we
trying to find a better way to revisit an area's thinking? Losing that distinction turns exploration into a
commitment nobody made.

**Where we stand**

The document describes where we stand: what we understand, why we think so and which questions and
alternatives are still open. As we talk, the agent revises the relevant passages in place. We keep
the reasons and evidence behind a choice, not a history of how we arrived at it.

There are two ways to lose context. A transcript leaves a new agent to work out which suggestions still
stand. A short summary can keep the conclusion but lose the reason to trust or revisit it. For example,
knowing we want a lightweight map doesn't tell the next agent which existing approach to study, what to
borrow or why proposing the whole thing again would miss the point.

**What informed this choice**

- [BRIEF.md](https://github.com/brief-md/brief.md/blob/main/SPECIFICATION.md) keeps purpose, boundaries,
  decisions and open questions in readable Markdown. We want that portability without asking people to
  complete a project template before they can explore a topic.
- [When Users Change Their Minds](https://arxiv.org/abs/2609.32520v1) found that obsolete instructions
  could still steer agents in controlled tasks. Maintaining the current requirements helped but didn't
  eliminate the problem. That's a reason to correct the account as thinking changes, not evidence that
  this particular format works.
- [What passing tests cannot tell us: discovery and assurance in SPLICE](../../research/2026-12-28-discovery-and-assurance/README.md#keeping-understanding-without-freezing-it)
  distinguishes keeping the reasoning from recording authorization. We need to preserve a promising
  suggestion without accidentally giving an agent permission to act on it.

### What we want from Unified Product Graph

We want the experience of seeing connections form as we talk, without adopting a separate graph model.

The [Unified Product Graph demonstration](https://unifiedproductgraph.org/) shows a conversation taking
shape as connected product knowledge. The same underlying information can appear as cards, a graph or
different views of the product. We can correct a misunderstanding while the agent is forming it.
Generating a diagram after the discussion would miss that moment.

Its [specification](https://unifiedproductgraph.org/spec) gives concepts explicit types and names the
relationships between them in a separate graph file. That lets tools follow a connection in either
direction. A plain link alone doesn't tell us whether one goal supports or conflicts with another.

For SPLICE, try making the documents themselves the map. Give a question a heading, link to the choice it
affects and say *how* in the surrounding sentence. Even a reduced vocabulary of goal, problem, idea,
assumption, evidence and decision asks us to classify a lot of thoughts. Calling the sketch an idea
doesn't tell us whether it's an alternative, an experiment or a choice. We haven't seen enough benefit
to justify maintaining a second model in step with the documents.

### What the person sees

The planned **canvas** is a live, read-only view of the exploration board beside its conversation.
It brings the current approach and the open questions together. For each question in focus, we can
read a short summary or expand it to see the reasoning, what remains unresolved and a way to continue.
The same account is available to an agent without the chat.

We could draw the board at the top of the document. But changing an option into a decision would mean
editing both the reasoning and the drawing. Instead, the [current thinking](#current-thinking) and
the labeled points on this page supply both views. A reader can follow each point into the surrounding
reasoning.

[Obsidian's local graph](https://obsidian.md/help/plugins/graph) illustrates the useful scale: the active
note and its neighbors, not the entire project.

### One document, three ways to follow along

- **Decided:** `D4` The Exploration Worker keeps the board current whether or not we open it. We can stay in chat, read the Markdown or keep a canvas beside that chat.

We want to see how the thinking changes without having to manage a viewer. A browser view worked
on the workstation, but its local address didn't open on the laptop. A short Markdown preview
omitted open questions and offered a way back to the board while we were still on it. Keep the
complete document readable on its own. Let the canvas handle navigation and remember our place.

**What we tried.** Two local chats opened different boards using one VS Code workspace extension.
On this board `D1` separates thinking from design. On the other it separates first visits from
repeat visits. Switching chats in either direction showed the right board. A reference like `D1`
only makes sense within its document.

**Limits of the evidence.** Separate browser tests kept different questions expanded and preserved
reading positions as we switched views. Saving one document updated only its board. Neither trial
tested separate working copies or moving between devices. [VS Code documents remote canvases](https://code.visualstudio.com/docs/agents/run/canvases#_use-canvases-on-a-remote-agent-host)
for supported connections. [From idea to design](idea-to-design.md#the-exploration-board) describes
the handoff we still need to try.

## How much of the map do we need?

Start with the choice to show the current thinking. Following the reasoning **up** explains why: someone
returning needs to catch up quickly. Following it **across** reveals a different concern: a reviewer
relies on knowing exactly which revision they are accepting. The useful connection is the
[risk to review](#trying-choices-together), not just that two features show the same document.

| Research to draw on | What it helps us see here |
|---|---|
| [Opportunity Solution Trees](https://www.producttalk.org/opportunity-solution-trees/#what-is-an-opportunity-solution-tree) | Put the outcome above competing solutions and test their assumptions. Reusing earlier reasoning is the outcome; a map and a short recap are alternative views. Neither has proved better. |
| [Questions, Options and Criteria](https://www.mrc-cbu.cam.ac.uk/bibliography/articles/2693/) | Keep the reason for comparing options. Speed of reorientation matters, but so does distinguishing a suggestion from an accepted choice. |
| [User Requirements Notation](https://www.itu.int/dms_pubrec/itu-t/rec/z/T-REC-Z.151-201810-I!!SUM-HTM-E.htm) | Connect goals to concrete situations. Trying the same view in a discussion and in a review exposes a tension neither goal reveals alone. |
| [Multiple-Domain Matrices](https://dsmweb.org/tutorial-overview/) and [Backstage catalog relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) | Distinguish relationships between goals from dependencies between components. If two views consume the same draft, follow the link to each consumer and ask what it assumes about the version. |

**What the evidence supports.** In the [DRILS study, section 4.3](https://arxiv.org/html/2610.33920v1#S4.SS3),
agents given a requirements dependency graph found an average of 87.1% of affected requirements, compared
with 81.2% without it, across three [automotive course specifications](https://arxiv.org/html/2610.33920v1#S3.SS2).
That is a result about finding affected requirements with known dependencies. It doesn't measure exploration
quality, the cost of keeping links accurate or the value of a separate graph for SPLICE.

**Try the link in reverse.** Start with a substitute seeing a teammate's blocked release in
[From idea to design](idea-to-design.md#when-a-choice-changes-during-delivery). The goal of
keeping work moving can conflict with the goal of preserving who may approve it. The assumption
to test is that everyone who needs to see a decision is authorized to make it.

## Before there is a deliverable

Exploration can start in conversation with the Factory Assistant. Today, both kinds of
collaborative assignment name an outcome: a decision record (`hitl-decide`) or a spec change (`hitl-spec`).
Both require a GitHub issue and human acceptance, as described in
[Contracts and kinds](../product-specs/factory/contracts.md#kinds).

That structure makes sense when we want that outcome. It gets in the way when we are still finding the
right question. A discussion can be worthwhile even if we never decide to build anything. We only
need to take the thinking document through a PR if we want to make the board resumable.

[Wayfinder](https://www.aihero.dev/skills-wayfinder) maps unresolved decisions as tickets across sessions.
That is useful when the destination is known and individual questions need owners. Here even the
destination may change. The [SPLICE constitution](../constitution.md#63-progressive-commitment)
distinguishes a commitment from an activity. That gives us a reason to examine the boundary, not permission
to bypass existing contracts.

- **Decided:** `D8` The Factory Assistant handles simple exploration directly. It introduces more structure only when the work needs it and takes care of setting it up.

If useful challenge starts only after we ask for a session, we have to spot the design problem
before the Assistant helps us see it. An answer, a counterexample or a quick comparison may be all
we need. That exchange alone calls for no new session, document or issue.

An **exploration session** gives a topic its own conversation with an Exploration Worker while
the Assistant stays available. The Assistant recommends one when it would help and explains why.
We decide whether to move the discussion there. Keeping an insight is a separate choice.

### Using Exploration to design the rest of SPLICE

- **Focus:** What should we confirm at the end of an exploration so another Worker knows what can go into specs?

**Ready to shape the specs.** We know the two ways to finish. Try one review that says
separately what to keep and what, if anything, we chose. The hardest case is a fix waiting
for a choice we haven't made.

**Try the same publication twice.** Keep the same two alternatives, first with no choice
and then with just the personal-list rule accepted. In [Guiding an exploration](guiding-an-exploration.md#how-you-finish)
the difference fits in a sentence. In the first case the Assistant has no basis to propose
a spec for either design. In the second it can cite the rule and its revision, not the rest
of the design. Neither case gives the go to build.

**Why the distinction matters.** Today's [Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch)
checks whether the blocking issue is open, not what we chose. The fix could lose its block
while it still lacks an answer. Don't use closure as the source. A spec needs to say how
the Assistant recognizes an accepted choice and what happens to work already waiting on it.

**Why one review?** Asking for approval at every turn would interrupt exploration.
Asking only whether to publish would leave the next Worker guessing. Our proposal is to
review the outcome once with the named person, against the exact changes or an explicit
account of what won't be kept. A live board isn't that review. Try declining publication
after the Worker has edited the board: we need a way to finish without losing work by
surprise. See [From idea to design](idea-to-design.md#keeping-the-result).

**What the trial can't show.** We supplied the two topics and their documents. That doesn't
show that a Worker can find the right document unaided, adapt its advice or resume from
shared thinking without the chat. [From idea to design](idea-to-design.md#a-first-use-in-splice)
tries both endings on a question we still have: when should someone else investigate an
idea? We can use Exploration to answer it. We don't have to answer it to build Exploration.

### One contract from question to design

- **Decided:** `D16` Replace `hitl-decide` with `hitl-explore` from the first version of Exploration. Keep `hitl-spec` for shaping specifications together.

Deciding is part of exploration. The same Worker can help us settle one choice or develop
a design without a separate contract for each decision. A choice we settle with the Assistant doesn't need its own
exploration session. When we do need one, the Exploration Worker maintains the board and the
emerging design. A design that exposes a bad assumption sends us back to the board in the
same conversation.

**Why not start with `hitl-spec`?** It fits when the goal is to write specs together.
It promises a spec change, not a board outside the specs root or an experiment we might
discard. Reuse the existing ways to start a Worker, review work and publish a PR, not a
temporary meaning for the contract.

**Try it.** We want to stop checking every delivery chat. A personal list of decisions looks
promising until the design hides a release held up by someone else's approval. The same Worker
can bring that conflict back to the board, try separating release risks from personal decisions
and revise the design. We may decide we only want the personal list.

**The handoff.** A choice is ready to pass on when we can say what we want the product to
guarantee. We can settle which decisions belong on the personal list while the treatment of
release risk stays open. The Assistant can propose a spec contract for
[just that choice](#what-the-specification-worker-takes-forward). Saving a board doesn't
approve every idea on it or start another delivery.

**A lighter finish.** No required prototype, finished design or decision to build. Check
whether the result accurately conveys what we learned, what we chose and what's still open.
There are [two ways to finish](#finishing-an-exploration).

**The limit.** If the work now needs a different owner or permission to change the product, the
exploration contract no longer fits. Trying the next design variation within the topic doesn't
cross that boundary.

### One Worker, different assignments

The [Factory Assistant](../product-specs/factory/factory-assistant.md#dispatch) already starts
a separate chat for an assigned issue. The contract already distinguishes working with a
person (`hitl-`) from working independently (`afk-`) and defines what counts as completion.

**Smallest change.** Keep that common start. Put the mapping in the existing role skill, not a
list of skills in every issue. After verifying the assignment, the Worker loads the guidance for
its kind. [From idea to design](idea-to-design.md#skills-by-role) shows who uses each skill
and when. Loading one never expands the authority granted by the contract.

**Try it.** The Assistant uses the exploration skill to challenge the dashboard idea in chat.
If a dedicated exploration would help, it offers a contract for that question. On our approval
and explicit go, a Worker uses the same skill to maintain the board, try spikes and work through
the design with us. Finding a conflict sends us back to the board in the same conversation.
No separate design contract or agent is needed.

### A decision belongs with the question

- **Decided:** `D17` Keep each decision and its reasons in the product area's thinking document. The issue records authorization and points to the exact choice and revision accepted.

We should be able to find a decision through the product it concerns. Keep it beside the goal,
the alternatives and the assumptions that made it work. Deciding against an idea can be just as
valuable to someone returning as deciding to pursue it.

**A small decision.** For the dashboard, one addition might be enough: put only decisions
that need my response on my personal list, so I can tell at a glance when to act. A release
waiting on someone else still matters. Where to show that risk stays open.

**How little work that takes.** If we settle it with the Assistant, it can offer that addition
through the existing publication process. If we're already exploring, the Worker updates the
same document as we talk. Neither path needs another decision contract, a new board per choice,
a prototype or a finished design.

**What to preserve.** Today's [Human gates](../product-specs/factory/human-gates.md#decision-records)
already require context and freeze the accepted text. Following the
[SPLICE constitution](../constitution.md#5-core-beliefs), the planned design separates the
product record from the delivery record. The board can evolve without changing what the person
accepted or making the issue a second account of the decision.

**A test.** Months later we propose showing all release blockers on the personal list. Can a fresh
Worker find the earlier choice from the product area, explain the conflict and suggest another
way to surface release risk without us remembering the old issue?

### Why six contracts still fit

Replacing the decision-only assignment keeps six kinds. Keep `afk-research` for independently
commissioned evidence, `hitl-spec` for shaping the specs ourselves and `afk-spec` for reconciling
accepted choices with the existing product. A working prototype gives neither `afk-deliver`
nor `afk-fix` permission to build a new behavior. [From idea to design](idea-to-design.md#six-contracts) gives the outputs
and the skill mapping. We need one new shared skill, `splice-exploration`, not one per artifact.

### What would need to change

[Contracts and kinds](../product-specs/factory/contracts.md#what-each-kind-may-change)
allows only `hitl-decide` to complete without a PR today, and it requires an accepted decision.
An exploration can finish without one. Today every `hitl-` contract also carries the critical tier.
The importance of a choice and the amount of testing an experiment needs are different questions.

**Try a spike that looks like a product test.** Today's [Test plan](../product-specs/factory/test-plan.md#selection-by-changed-paths)
selects checks by changed paths, not by the contract's name. In SPLICE's own repository a
sample test under `explorations/spikes/` selects the same checks as a product test. The
[Spec check](../technical-specs/factory/spec-check.md) even recognizes a requirement marker
there. That doesn't mean the project ran the test. The first version needs to keep experiments
out of product test discovery, proof, builds and releases while still checking the agreed
paths and what the evidence supports.

**Don't erase older decisions.** A new contract and the record of an old approval serve
different purposes. Today's factory checks both against the same list of kinds. Simply
replacing a name could make an earlier approval unreadable. An idle factory can still
have approved work that hasn't started. Check both that case and a completed decision
someone cites later against [Installation and doctor](../product-specs/factory/installation.md#release-compatibility).
Reading an old choice is not offering `hitl-decide` for new work.

### From the Factory Assistant to an Exploration Worker

The first thing the Worker says should move the discussion forward. We shouldn't have to repeat
our goal, reconstruct an earlier choice or correct a suggestion that became an instruction.

**A case to try.** We want to stop checking every delivery chat. We proposed a dashboard.
The Assistant noticed that a blocked delivery doesn't always need us. We've agreed to explore
the distinction, not to build a dashboard.

**The handoff.** Make the Assistant's invitation the Worker's brief. We can correct the goal or
the next comparison before we agree. For a new topic, include the insight that led us here.
For an existing one, point to the shared thinking document and say what's new instead of
summarizing it again. The agreed limits travel with the work.

**The first move.** The Worker compares two deliveries awaiting approval. One needs our decision.
The other needs a teammate's approval but holds up a release. A personal list hides that risk.
The Worker suggests trying a separate indication of release risk beside our own decisions.

Passing only the dashboard idea loses the goal. Passing a whole transcript leaves the Worker
to guess what still stands. For a returning topic the new need and the shared revision do
different jobs: the first explains what's changed; the second says what mattered before.

### A short conversation worth keeping

- **Decided:** `D9` The Factory Assistant can propose a specific addition to an existing exploration board in conversation. If we agree, it arranges publication without a separate exploration session.

Exploring further and keeping an insight are separate choices. A short exchange may uncover
something worth keeping. A long exploration may end with nothing we want to publish.

For example, we want to stop checking every delivery chat. The Assistant helps us see that a
delivery can be blocked without needing our attention. Keeping that distinction on the board
doesn't mean we've decided to build a dashboard.

### Publishing a small addition

- **Decided:** `D10` For the first version, publish small board additions through the existing issue and PR process. The Factory Assistant prepares the issue and a Worker handles publication.

The Assistant shows the proposed wording in context. If we want to keep it, the Assistant prepares
the issue and asks in the same conversation whether to start the Worker. As
[Human gates](../product-specs/factory/human-gates.md#explicit-go) explains, agreeing on the wording
alone doesn't give the go for that issue.

### Authority for a small edit

- **Open:** How do we publish a small agreed board edit without starting another exploration conversation?

Today `afk-spec` can edit an overview page. It can't write a board outside the specs root,
and recording an insight doesn't mean we want to specify a product change. If a Worker
already owns the board, return to that conversation. For an idle board, the publication
path still needs to authorize just the agreed edit without widening the spec assignment.

### Publishing a whole board

The canvas brings selected parts of the document into view. A Worker recreating the document from
that view alone could miss the reason for a choice or the limits of the evidence behind it.

**A case to try.** The canvas shows that restoring the previous version makes undo simple. The
document explains why that's safe only for a single author. Without that condition, someone
designing shared editing could reuse the decision where it no longer works.

**The design's answer.** The same Worker shows the changes to the complete thinking document,
the linked designs affected and the experiments worth keeping. Publish that selection together,
not a summary for someone else to reconstruct. If we keep exploring during review, later edits
don't silently change what we agreed to publish.

### Finishing an exploration

- **Decided:** `D20` Publish the thinking, designs and experiments worth keeping in a PR, or finish without a PR when there's nothing to keep. Neither outcome commits us to building.

The distinction is what's worth keeping, not whether we chose a design. Two alternatives
we haven't chosen between can be worth sharing. So can a decision not to build. Conversely,
a quick comparison may settle a misunderstanding without adding anything to the product record.

**A proposal for the latter case.** Close with a short account of the outcome on the issue.
Don't create an empty PR, claim a new revision to resume from or treat completion as an
accepted choice that unblocks other work.

## Parallel exploration

We want to work on independent topics without mixing their conversations.

- **Decided:** `D2` Give independent topics their own exploration sessions.

When we pursue topics independently, each gets its own conversation with an Exploration Worker. We can
follow several topics in parallel without making the main conversation carry them all.

- **Decided:** `D3` The Factory Assistant coordinates independent exploration sessions. Sessions don't automatically share findings.

Before we split the work, the Assistant looks for dependencies and recommends which topics to explore
together or which to tackle first. We decide. If a connection emerges later, we can ask the Assistant
to regroup or reorder the work.

This lets each discussion develop at its own pace. Automatic sharing would mean reconciling tentative
ideas while both discussions are still changing.

**A test for splitting.** Can we change one design without silently deciding a question for
the other? If not, keep that question together. Two views of one approval can have separate
designs but still need one account of who owns the decision.

## Exploring while someone tries an idea

We might learn more from comparing a visual map on the board with a short text recap than from
debating them. We want to keep exploring with the Worker while someone else tries that
comparison. The point is to help exploration, not to turn every experiment into a delivery.

- **Open:** When is a separate investigation worth interrupting or splitting an exploration?

**Recommendation.** Keep a small trial with the Worker inside the agreed budget and scope.
For independent evidence, the Assistant can offer `afk-research` with its own budget and go.
On return, compare the question it actually answered with the one we're asking now. Don't
transfer a result to a new question just because the prototype is the same.

## Trying choices together

- **Decided:** `D1` Keep product thinking and exploratory design in separate, linked documents.

Here we can keep several options alive. In an exploratory design we can put choices together,
walk through the experience and find out where they conflict. Even a polished walkthrough
can include alternatives. A [design spec](#why-design-specs) describes how the choices we
have committed to fit together across the product.

A stable view helps us review a particular revision, as
[Human gates](../product-specs/factory/human-gates.md#human-sign-off) requires. But even
if a decision's wording stays the same, a change elsewhere can break its assumptions.

- **Open:** How can a Worker spot when changing one feature might break another?

**For later.** Imagine a dashboard that uses notifications to list decisions you need to
make. That works until someone on vacation forwards their notifications to you. You can
now see the requests, but you still can't approve them. Would a Worker adding forwarding
know to check the dashboard without being told?

**The case.** In [From idea to design](idea-to-design.md#when-a-choice-changes-during-delivery)
the goal of keeping a release moving meets a safeguard: only the named reviewer can approve.
The substitute needs to see the risk but shouldn't be offered someone else's decision.
The comparison in [Guiding an exploration](guiding-an-exploration.md#try-it-here) shows
how the views can overlap without creating two approvals.

**One possibility.** Explain the dependency beside the choice, as in
[From idea to design](idea-to-design.md#keeping-one-decision): the personal list relies on
who can approve, not who receives a notice. Link to the governing rule. Don't require
another diagram or a new field on every decision.

**A test for later.** Give a fresh reader two changes: reword a notice, then forward it
to a substitute. The first shouldn't reopen the list design. For the second, the reader
should check both views and the approval rule, explain the risk and propose a way to preserve
both goals. If that connection is missed, try a more explicit link before adding a new model.

---
type: overview-spec
summary: "The reasoning, evidence and open questions behind the exploration phase and its relationship to product design."
covers: ["docs/constitution.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/spec-check.md"]
---

# From idea to design: product thinking

- **Goal:** Help people explore ideas with AI and decide what, if anything, to build.
- **Principle:** Make an idea as tangible as necessary to advance the discussion, but no more.

## Current thinking

**Exploration** is how you and an agent turn a need into a design you can judge.
You should be able to see who the design helps, what they could do differently and
how the change would affect the rest of the product. You may also find that the
existing product already meets the need.

The [SPLICE constitution](../constitution.md#4-how-understanding-becomes-commitment)
calls this activity **Discovery**. We want one name throughout SPLICE: **Exploration**.
The first Exploration spec contract will cover the constitutional rename.

**Where the conversation starts.** Bring a problem, an idea or a feature request to
the **Factory Assistant**. It helps you separate the outcome you want from the first
solution that comes to mind. It can challenge the idea and compare alternatives right
in chat, without opening an issue.

For a topic that needs its own conversation, the Assistant proposes a contract:
a GitHub issue with a goal, scope and budget. In the proposed first version,
`hitl-explore` replaces the decision-only `hitl-decide` contract. You can start
before you know which decisions you'll need to make. Once you approve the contract
and tell the Assistant to start, it assigns a **Worker** to the exploration session.

**The Worker drives the discussion. You make the product decisions.** The Assistant
and Worker share the same guidance for exploration. The Worker picks up where you
left off, identifies the question most likely to change the design and explains why
it matters. It recommends what to do next. There is no fixed order:

- **Think together:** The Worker challenges your assumptions and its own, proposes
  alternatives and shows where meeting one goal could undermine another.
- **Try things out:** The Worker checks facts and tests the uncertain part of an idea.
  A sketch may be enough. If the choice depends on how an interaction feels, try a
  working prototype.
- **Shape the design:** The Worker combines the choices into a proposed experience
  and walks you through the hardest case.

**What the Worker maintains.** Each topic has one **exploration board**, a Markdown
document. Its **Current thinking** section explains the whole proposal on its own.
The rest of the board records alternatives, evidence, decisions and their reasons,
and open questions. You can stay in chat, read the document or open a **canvas**,
a live, read-only view beside the conversation.

The board links to **exploration designs**. Each shows how a proposal would work.
Several can describe different parts of the product or competing solutions to the
same problem. Experiments, called **spikes**, can be discarded. The board keeps what
we learned, what the evidence can't tell us and when to revisit it.

**How the design takes shape.** The Worker recommends a choice and explains the
trade-off. A recommendation becomes a decision only when you choose it. **Every
decision is approved when you make it.** The Worker records the reason, updates
**Current thinking** and revises every affected design right away.

After each decision the Worker checks the designs together against the goal and the
other decisions. If applying the decision exposes a problem, the Worker reopens the
question with you. It shows what breaks and recommends a way forward. Once you decide
again, the Worker updates the board and designs and repeats the check. That's how we
catch contradictions while we're still designing.

Independent topics can run in parallel. The Assistant flags dependencies and suggests
which questions to resolve together. A tentative idea in one session doesn't become
an instruction to another Worker.

**When you only need an edit.** If you and the Assistant agree on a small change to
an existing board or design, you don't need a new exploration session. If a Worker
already owns the topic, return to that conversation. Otherwise the Assistant proposes
an `afk-fix` contract and, on your go, starts a Worker to publish just that change.

**What you keep.** You can publish an unfinished exploration in a pull request.
The decisions and their reasons stay on the board. The issue records what you
authorized and links to the decisions and designs at the exact revision you reviewed.
A new Worker can resume from that version without the old chat.

If there's nothing to keep, finish without a pull request. We still need to settle
how to show what would be left out. You don't have to approve the decisions again.

**What “spec this board” means.** The source is **Current thinking and every linked
exploration design**, together. They describe the result of your decisions. You
don't have to select them one by one.

The Assistant identifies the version to specify in the contract. On your go, a
specification Worker (`afk-spec`) fits the whole design into the existing product.
It updates the affected **design specs** (how the parts fit together), **product
specs** (what people can do) and **technical specs** (what the system guarantees).

**If specification exposes a design problem**, the Worker checks the agreed sources
first. If a new or reopened question needs your decision, the Worker pauses and asks
you directly in the same chat. It shows what breaks and recommends a way forward.
If your answer changes the design, the board and affected designs need to reflect
that change before the Worker relies on them again.

Unapproved ideas stay in exploration. The first version of Exploration leaves just
two feature statuses in product and technical specs. For an `approved` feature, the
code may be missing or behave differently. For an `implemented` feature, the Worker
expects the code to match the spec.

Delivery requires separate authorization. If implementation exposes a conflict between
goals, the delivery Worker explains the trade-off and brings the decision back to you.
A board edit alone can't change the assignment.

## Designs

- [From idea to design](idea-to-design.md): How an exploration starts, where the files live and how agreed changes reach the specs.
- [Guiding an exploration](guiding-an-exploration.md): How applying a decision to two dashboard views reveals a conflict and leads to a better design.

## Open questions

### Finishing an exploration

- **Focus:** How should the Worker show what you'll keep or lose when you finish?

We propose showing the exact changes together, including anything you'd leave out.
The review concerns publication. Decisions are already approved, and open questions
stay open even if you publish the board.

Today [Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch) checks whether
a blocking issue is open. An exploration could close with both options saved and neither
chosen. Work that needs a choice should still wait. See [Guiding an exploration](guiding-an-exploration.md#how-you-finish).

### Choosing the next step

- **Open:** Can a new Worker tell from a design alone whether to ask a question, try an experiment or recommend a decision?

Give the Worker the cases in [Guiding an exploration](guiding-an-exploration.md#what-changes-the-next-move)
without the suggested responses or the original chat.

### Exploring while someone tries an idea

- **Open:** When does an experiment need a separate investigation?

We propose keeping small trials within the Worker's scope and budget. If a decision needs
independent evidence, the Assistant can offer a separate `afk-research` contract. Even a
cheap test can influence an expensive decision.

### Finding conflicts across features

- **Open:** How can a Worker spot a change that breaks an assumption in another feature?

First try linking each important assumption to the rule it depends on. For example,
forwarding a notification doesn't transfer approval authority. Can a Worker adding
forwarding spot the risk to the decision list in [From idea to design](idea-to-design.md#when-a-choice-changes-during-delivery)
without a hint? Automated dependency detection can wait.

## Decisions

### What Exploration means

- **Decided:** `D25` Call the activity **Exploration** throughout SPLICE, including in the constitution.

The [SPLICE constitution](../constitution.md#4-how-understanding-becomes-commitment) calls
it **Discovery** today. Include the rename in the first Exploration spec contract so people
and agents have one name for the activity. Keep ordinary uses of the verb *discover*.

- **Decided:** `D11` Use Exploration to test ideas and challenge assumptions. The board records our thinking.

The first idea may solve the wrong problem. Keeping the goal and assumptions visible
lets us challenge the design without losing sight of the need.

- **Decided:** `D5` The agent challenges assumptions and recommends what to try next. You decide.

The agent can check facts and spot when one choice helps one goal at another's expense.
That saves you the investigation while leaving the trade-off to you.

- **Decided:** `D12` Do only enough work to answer the question at hand.

A sketch may settle a layout. It can't tell us whether someone notices a change.
Spend time on a working prototype only when the interaction could change the decision.

### Choosing the shortest path

- **Decided:** `D18` Move freely between discussion, experiments and design.

A trial can settle a question before we design anything. A design can expose a risk
we need to test. A fixed sequence would make us repeat work or skip the useful trial.

### How decisions shape the design

- **Decided:** `D29` Every decision is approved when you make it. The Worker immediately updates **Current thinking** and all affected designs, then checks them together.

Two choices can make sense separately and contradict each other in use. If applying
a decision reveals a problem, the Worker reopens it with you rather than silently
changing the design. Your answer starts the same check again, even if the problem
first came to light during specification.

### Who does the work

- **Decided:** `D8` The Factory Assistant handles short explorations in chat and offers a dedicated session when useful.

You shouldn't need to define a deliverable just to compare two ideas. Moving longer
work to a Worker keeps the Assistant available for other topics.

- **Decided:** `D16` Replace `hitl-decide` with `hitl-explore` in the first version. Keep `hitl-spec` for writing specs together.

We often need to try a design before we know what to decide. A decision-only contract
assumes we can name that outcome up front. Writing the actual specs is a different
commitment. See [From idea to design](idea-to-design.md#six-contracts).

- **Decided:** `D2` Give independent topics separate exploration sessions.

You can return to one topic without sorting through unrelated proposals. Keep questions
together if answering one would decide the other.

- **Decided:** `D3` The Assistant coordinates sessions. They don't automatically share findings.

A tentative idea in one session could look like a settled requirement in another.
The Assistant flags dependencies and suggests an order. You decide what to share.

### The board and its designs

- **Decided:** `D1` Keep product thinking and exploration designs in separate, linked documents.

We can compare incompatible designs against the same goal. If we discard one design,
the board still explains the need, the alternatives and why we rejected it.

- **Decided:** `D6` Keep the complete reasoning in one Markdown document per topic.

A transcript leaves a new Worker guessing which suggestions still stand. A list of
conclusions hides the assumptions behind them. Update the reasons and evidence in
place so the Worker can tell when a decision needs another look.

- **Decided:** `D26` Make **Current thinking** detailed enough to understand the proposal without reading the chat, decisions or linked designs.

Someone returning should be able to explain who needs what, how the parts work together,
who does what, why the key choices matter and what's still open. Otherwise they have to
piece the proposal together and may miss a responsibility or mistake an option for a decision.

- **Decided:** `D31` Explain why we consulted each source, what we learned, what it means for the design and when to revisit it.

A link alone leaves the next Worker guessing which finding mattered. A short note on
the evidence and its limits helps them spot when a changed assumption warrants another look.

- **Decided:** `D19` Link each proposed design from the board and explain what it covers.

Someone returning needs to know whether to compare the designs as alternatives or
read them together. A link alone says neither and doesn't imply approval.

- **Decided:** `D4` The Worker maintains the board whether you follow along in chat, Markdown or the optional canvas.

You can focus on the conversation without taking notes or opening another tool.
The canvas updates the board immediately. Replacing a design mid-paragraph would
make it easy to miss an edit, so **Show latest** lets you choose when to switch.

### Returning to a product area

- **Decided:** `D7` A new session resumes from a version of the thinking document pushed to the repository and included in a pull request (PR).

Local edits may be invisible to the next Worker. A branch can move. The PR identifies
which version you shared, even if you chose neither design. Returning to the same live
chat, even on another device, doesn't require a PR.

- **Decided:** `D17` Keep each decision and its reasons beside the question on the board. The issue records what you authorized and points to the decisions in the exact version of the board and designs you reviewed.

You can find the reason through the product topic without remembering an issue number.
The issue's fixed reference prevents a later board edit from changing what you approved.

### Files and experiments

- **Decided:** `D21` Keep explorations in `explorations/` and the product we've committed to in `docs/`.

We need room to disagree about the next design while someone builds the current one.
Separate locations let the implementer tell a proposal from a commitment, even when
the proposal works. See [From idea to design](idea-to-design.md#where-the-files-live).

- **Decided:** `D13` An Exploration Worker can edit only its topic's board and designs under `explorations/boards/` and its experiments under `explorations/spikes/`.

We need to try approaches that may fail without changing another topic or shipping
experimental code. The folder name alone won't prevent a test runner from counting
a spike as product evidence.

- **Decided:** `D14` A **spike** is a disposable experiment. You can publish it in a PR, refine it and remove it when it stops helping.

A prototype can help us choose an interaction now and clarify the spec later. It needs
to evolve, unlike a published research folder under [Specs and research](../product-specs/factory/specs-and-research.md#research-folders).
Keep the findings and their limits on the board so they survive removal.

- **Decided:** `D15` A decision can point to a specific part of a spike at the version you reviewed.

The reference shows exactly what you meant. Naming the part prevents the next Worker
from treating a mockup's colors or code as requirements when you chose only the grouping.

### What to publish

- **Decided:** `D9` The Assistant can propose an addition to an existing board without starting another exploration session.

A short exchange can uncover a constraint another Worker will need. If saving it requires
a whole new discussion, it's likely to stay buried in the chat.

- **Decided:** `D10` Publish small additions through an issue and a PR. The Assistant prepares the issue and a Worker makes the edit.

Even a one-line edit can change what a later Worker thinks you agreed to. The issue
sets the limit and the PR shows the actual change. [Human gates](../product-specs/factory/human-gates.md#explicit-go)
keeps approval of the wording separate from permission to start.

### Authority for a small edit

- **Decided:** `D28` Extend `afk-fix` to publish a small, agreed update to an existing exploration board or linked design when no Worker owns the topic.

You and the Assistant have already worked out the edit. Starting another exploration
would repeat the conversation. The Worker can record an open question without being
asked to resolve it. If a Worker already owns the topic, use that conversation so
two Workers don't edit the same board.

### Finishing with or without a PR

- **Decided:** `D20` Publish the thinking, designs and experiments worth keeping in one PR. Finish without a PR if there's nothing to keep.

Keeping two alternatives can save a future Worker from repeating the comparison.
Requiring a PR every time would force you to save material nobody needs.
Publishing doesn't authorize implementation.

### Why design specs

- **Decided:** `D22` Describe one product in design, product and technical specs.

Two features can each pass their tests and still fail together. **Design specs** show
the whole journey and the architecture behind it. **Product specs** define the behavior
people rely on. **Technical specs** define what guarantees it. A rule that appears
only in a design still needs a detailed spec.

### What the specification Worker takes forward

- **Decided:** `D30` Specifying a board means specifying **Current thinking** and **all its linked exploration designs** together.

Each decision has already shaped those documents. A list of decisions alone misses how
they interact. If the documents conflict and the answer needs your judgment, the
specification Worker asks you directly rather than choosing for you or leaving a
design out. See [From idea to design](idea-to-design.md#when-specification-reveals-a-design-problem).

- **Decided:** `D23` An `afk-spec` Worker reconciles the design with the existing product rather than copying exploration documents into the specs.

One decision can affect several journeys, and one journey can depend on several
explorations. The Worker checks what needs to change and what must still work.

```mermaid
flowchart TD
    accTitle: From decisions to a consistent design
    accDescr: Each decision updates Current thinking and the affected designs. Conflicts return to you. Specification uses Current thinking and all designs together. Delivery needs separate authorization.
    Decide["You decide<br/>The choice is approved"] --> Update["Worker updates<br/>Current thinking and<br/>every affected design"]
    Update --> Check{"Any conflict with goals,<br/>decisions or designs?"}
    Check -->|Yes| Reopen["Worker reopens the<br/>question with you"]
    Reopen --> Decide
    Check -->|No| Source["Current thinking<br/>and all linked designs"]
    Source -->|"Authorize afk-spec"| Specs["Update design, product<br/>and technical specs"]
    Specs -->|"Spec review"| Wait["Feature: approved<br/>Code may be missing<br/>or behave differently"]
    Wait -->|"Authorize delivery<br/>and prove it"| Built["Feature: implemented<br/>Code should match<br/>the spec"]
    classDef choice fill:#fff4d6,stroke:#c99a1a,color:#49370c
    class Decide,Reopen,Source choice
    style Built fill:#e1f4ec,stroke:#328267,color:#164c39
```

- **Decided:** `D24` Describe the intended product once. Track `approved` and `implemented` on individual features, not on design pages.

Features in the same design can be at different stages of delivery. Their statuses
tell a Worker when to expect the code to match. A second description of the current
implementation would go stale as each feature changes.

- **Decided:** `D27` Remove `proposed` as a feature status in the first version of Exploration.

The board and its linked designs already give us a place to develop proposals without
committing to them. A Worker reading the specs should be able to rely on every feature
as part of the intended product. A feature we've accepted but haven't scheduled is
`approved`.

## Research and evidence

### What should a new Worker inherit?

We wanted a Worker to pick up a topic without reading the chat or asking you to
reconstruct it. [BRIEF.md](https://github.com/brief-md/brief.md/blob/main/SPECIFICATION.md)
keeps goals, limits, decisions and open questions in portable Markdown.
[Wayfinder](https://www.aihero.dev/skills-wayfinder) gives unresolved questions their
own tickets so someone can pursue them across sessions.

For SPLICE, one board keeps related choices together while the problem is still taking
shape (`D6`, `D26`). Revisit separate tickets if questions regularly need different
owners or get lost when work splits across sessions.

### What happens when you change your mind?

We needed to know whether keeping the conversation was enough. In controlled tasks,
[When Users Change Their Minds](https://arxiv.org/abs/2609.32520v1) found that old
instructions still influenced agents. Maintaining the current requirements helped
but didn't eliminate the problem. [What passing tests cannot tell us: discovery and assurance in SPLICE](../../research/2026-12-28-discovery-and-assurance/README.md#keeping-understanding-without-freezing-it)
also distinguishes preserving a suggestion from authorizing work.

Rewrite **Current thinking** and the affected designs when a decision changes (`D29`).
If a new Worker revives a rejected option, check which passage still implies it stands
before adding more history to the board.

### How can we catch decisions that work separately but conflict together?

We looked for ways to test a design against more than one goal.
[Opportunity Solution Trees](https://www.producttalk.org/opportunity-solution-trees/#what-is-an-opportunity-solution-tree)
connect competing solutions to the outcome they serve.
[Questions, Options and Criteria](https://www.mrc-cbu.cam.ac.uk/bibliography/articles/2693/)
makes the basis for comparing them explicit. [User Requirements Notation](https://www.itu.int/dms_pubrec/itu-t/rec/z/T-REC-Z.151-201810-I!!SUM-HTM-E.htm)
links goals to scenarios.

Test competing goals in the same situation. In the dashboard handoff, can we avoid
asking twice **and** keep the blocked release visible? Revisit these methods if a
Worker can explain each decision but can't identify a case that tests them together.

### Which connections should be visible while we talk?

We wanted to catch misunderstandings before they spread into several designs.
The [Unified Product Graph demonstration](https://unifiedproductgraph.org/) shows
relationships forming during a conversation. [Obsidian's local graph](https://obsidian.md/help/plugins/graph)
shows a note and its neighbors rather than the entire knowledge base.

Start with the question in focus and the designs it affects. If people repeatedly
have to open several documents to discover why a choice matters, compare a local
map with the written explanation. Neither example establishes which works better here.

### When would a separate graph be worth maintaining?

A link tells us two things are related but not whether one supports, depends on or
conflicts with the other. The [Unified Product Graph specification](https://unifiedproductgraph.org/spec)
records those relationships explicitly. [Multiple-Domain Matrices](https://dsmweb.org/tutorial-overview/)
map dependencies across different kinds of objects. [Backstage relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
name the relationship in both directions.

For now, explain the dependency beside the link. If Workers can follow an approval
rule to the notification design but miss the reverse connection when forwarding
changes, reconsider whether tools need explicit relationship types.

### Would a graph help a Worker find everything a decision affects?

The [DRILS study](https://arxiv.org/html/2610.33920v1#S4.SS3) measured how many
affected requirements agents found across [three automotive course specs](https://arxiv.org/html/2610.33920v1#S3.SS2).
With a dependency graph they found 87.1% on average, compared with 81.2% without it.
The study supplied the dependencies. It doesn't tell us how to discover missing
connections or what it would cost to keep them accurate in SPLICE.

If the [check after each decision](#how-decisions-shape-the-design) misses affected
designs, try the same changes with and without explicit dependencies. Count missed
conflicts and the work needed to maintain the links.

### Can the canvas keep parallel explorations separate?

We needed to know whether switching chats could show someone the wrong board (`D4`).
Two local chats showed the correct board when switching in both directions. A separate
browser test preserved scroll position and expanded questions. A later local session
could list the canvas but couldn't launch it.

Keep the board usable in chat and Markdown. Before relying on the canvas across
working copies or devices, check that it opens in a fresh session and follows the
right document. VS Code describes [remote canvases](https://code.visualstudio.com/docs/agents/run/canvases#_use-canvases-on-a-remote-agent-host)
on supported connections. We haven't verified that behavior here.

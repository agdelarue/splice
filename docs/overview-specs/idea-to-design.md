---
type: overview-spec
summary: "How the Factory Assistant and Workers use contracts and skills to carry choices from exploration into specifications and delivery."
covers: ["docs/constitution.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/lead-settings.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/spec-check.md", "docs/technical-specs/factory/ci-queue.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md", "docs/technical-specs/factory/pinned-execution.md", "docs/technical-specs/factory/delivery-records.md"]
---

# From idea to design

**SPLICE 0.40.0 kit.** Bring an idea to the **Factory Assistant**. It can question an
assumption, compare alternatives or recommend leaving the product alone. A conversation
may be all you need.

For a longer exploration, the Assistant proposes a **contract**: a GitHub issue with a
goal, limits and criteria for completion. You approve the contract and decide when to
start. The Assistant then opens a separate chat with a **Worker**, the agent responsible
for that assignment.

An **Exploration Worker** leads the discussion and recommends what to try or decide.
You make the decisions. After each one, the Worker updates the **exploration board**
and the affected designs, then checks that they still work together.
[Guiding an exploration](guiding-an-exploration.md) shows how this works for a dashboard.

[From explorations to specs](#from-explorations-to-specs) · [Six contracts](#six-contracts) ·
[Skills by role](#skills-by-role) · [After every decision](#after-every-decision) ·
[Where the files live](#where-the-files-live) ·
[Keeping the result](#keeping-the-result) · [The exploration board](#the-exploration-board) ·
[When a choice changes during delivery](#when-a-choice-changes-during-delivery) ·
[A first use in SPLICE](#a-first-use-in-splice)

## From explorations to specs

An **exploration design** shows how an idea could work. A **design spec** shows how
the features you've committed to fit together, whether or not the code matches yet.
A working prototype can still be an experiment.

**Spec this board** means use **Current thinking and every linked exploration design**
at the same revision. The decisions explain why the design works this way. They aren't
a checklist for you to approve again or a substitute for reading the designs.

For example, a dashboard has a personal list of decisions and a team view of release
risks. Both designs need to say what happens when an approval changes hands. Specifying
the personal list alone would miss the team's need to see that the release is still blocked.

```mermaid
flowchart TD
    accTitle: How whole boards inform a specification
    accDescr: The Worker checks Current thinking and all linked designs against the existing product, asks you directly about unresolved choices and updates the affected specs together.
    A["Board A<br/>Current thinking<br/>and all designs"] --> S
    B["Board B, if in scope<br/>Current thinking<br/>and all designs"] --> S
    C["Existing design<br/>and detailed specs"] --> S
    S["afk-spec<br/>What changes?<br/>What must still work?"]
    S --> R["Need a decision?<br/>The Worker asks you<br/>in the same chat"]
    R -->|"Resume"| S
    S --> D["Design specs<br/>How the parts fit"]
    S --> P["Product specs<br/>What people can do"]
    S --> T["Technical specs<br/>What the system guarantees"]
    classDef choice fill:#fff4d6,stroke:#c99a1a,color:#49370c
    classDef spec fill:#e1f4ec,stroke:#328267,color:#164c39
    class A,B,R choice
    class C,D,P,T spec
```

One choice can affect several user journeys. One journey, such as handing an approval
to a colleague, can depend on choices from several explorations. Update the existing
specs wherever those choices matter. There's no requirement to create three new files.

| Spec | What it describes | Example: a forwarded approval request |
|---|---|---|
| **Design** | The user journey and the architecture behind it. | Show how a notification leads to a decision and where the reviewer sees it. |
| **Product** | Observable behavior, with requirements and named scenarios. | Forwarding a notice to you doesn't put the approval on your personal list. |
| **Technical** | The data, interfaces and rules that guarantee that behavior. | Check the named reviewer, not the recipient of the notification. |

If the design is the only place that says who can approve, the detailed specs are incomplete.

### What an afk-spec Worker does

In the contract's References, the Assistant cites the exploration issue for what you
authorized and the reviewed revision of the board and all linked designs for what to
specify. The Worker reads the decisions and their reasons on that version of the board,
not a live draft.

1. **Read the whole design.** Check **Current thinking** and every linked design against
   each other and the decisions. Use the agreed sources to settle what you can.
   Don't invent a product choice or drop a design to avoid a conflict.
2. **Find the affected journeys.** Check each against the product goals and existing
   specs. Look for a case that might break another rule, such as forwarding a notice
   without reassigning the approval.
3. **Update the specs together.** In one pull request (PR), revise the affected design
   specs, requirements and scenarios. Reuse existing guarantees where they suffice.
   Leave undecided alternatives in exploration. Don't edit the board or product code.
4. **Check the result independently.** A reviewer checks that the specs cover the whole
   experience, including interactions between designs, and preserve unrelated behavior.
   [Guiding an exploration](guiding-an-exploration.md#what-goes-into-specs) shows what to check.

If you want to write the specs with the Worker, choose `hitl-spec` instead.
Neither kind of spec contract requires a prior exploration.

### When specification reveals a design problem

The usual [Delivery Lead](../product-specs/factory/delivery-lead.md#at-the-contracts-edge)
rules apply. If a new or reopened question changes what the product should do and
the agreed sources don't settle it, the `afk-spec` Worker pauses and asks you directly
in its own chat. It shows the failing case, the trade-off and its recommendation.
You don't have to explain the problem again to the Assistant.

If existing authority can answer a question, the Worker uses it or asks the Assistant
for a cited clarification while Working. If your answer after a pause clarifies the
existing design without changing the contract, the Worker records it and resumes.
If it changes the design, the Worker can't edit the exploration under `afk-spec`.
The [existing owner or a separately authorized Worker](#updating-an-existing-exploration)
updates **Current thinking** and the affected designs and [checks them together](#after-every-decision).
You review the complete correction. The Assistant amends the contract with your approval to cite that revision.
The same `afk-spec` Worker resumes against that revision and rechecks the case.

### Feature status

Making a decision approves that choice. It doesn't give the board or an exploration
design a feature status, start a spec assignment or authorize implementation.

**With Exploration, proposals stay outside the specs.** Only features in product and
technical specs carry a status:

| Status | What a Worker can assume |
|---|---|
| `approved` | The product should behave this way. The feature may be absent, incomplete or implemented differently. It can wait for scheduling. |
| `implemented` | The code should match the spec. For new behavior, delivery proves each named scenario with a passing test marked for its requirement. |

A design spec explains how those features work together. It has no status or
requirement IDs of its own. To find out what the software actually does, a Worker
checks the code and tests.

The existing [Specs and research](../product-specs/factory/specs-and-research.md#spec-documents)
convention also allows `proposed`. The first version of Exploration removes that status
and renames *overview specs* to *design specs*. The exploration board, its canvas and
the new file layout ship together. They are not enabled by this repository's 0.39.0 pin.

## Six contracts

In the installed 0.39.0 release [Contracts and kinds](../product-specs/factory/contracts.md#kinds) defines six kinds.
`hitl-decide` ends with an accepted decision on an issue. `afk-fix` requires a defect
and a regression test. In the first version of Exploration, **`hitl-explore` replaces
`hitl-decide`** and **`afk-fix` also covers agreed edits to existing explorations**.
Under `hitl-explore`, the board holds each decision and its reasons. The issue records
what you authorized and links to those decisions and designs at the reviewed revision.

`hitl-` means the Worker works with you. `afk-` means it works independently within the contract.
The kind selects the **skills**, instructions for doing the work.

| Kind | What the Worker delivers | Additional guidance |
|---|---|---|
| `hitl-explore` | Explore a question or design together. Publish what you want to keep in a PR or finish without a PR. | `splice-exploration` |
| `afk-research` | Report findings and limitations in a new dated research folder. Leave the decision to you. | `splice-spec-authoring` |
| `hitl-spec` | Write specs with you. The named reviewer accepts the exact revision after checks pass. | `splice-spec-authoring` |
| `afk-spec` | [Update specs from the accepted source](#what-an-afk-spec-worker-does). For a board, an independent reviewer checks coverage of **Current thinking** and all linked designs. | `splice-spec-authoring` |
| `afk-deliver` | Implement approved requirements and prove each scenario, or show that the change affects no specified behavior. | `splice-spec-authoring` and relevant project skills |
| `afk-fix` | Fix a narrow, understood defect or publish an [agreed exploration edit](#updating-an-existing-exploration). Prove the defect with a regression test or the edit by comparing it with the agreement. | `splice-spec-authoring` and relevant project skills; `splice-exploration` for board and design edits |

**A closed exploration may leave a question open.** Today [Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch)
checks for open blocking issues. Suppose a fix depends on choosing one of two designs.
Publishing both and closing the exploration removes the issue block but gives the Worker
no answer. The Assistant should offer independent work and wait for your choice on the fix.

## Skills by role

Only the Assistant writes contracts and starts Workers. It stays available while they work.
The Worker verifies the assignment, then loads the skills for that kind of work. Keep the
mapping in the common Worker skill, `splice-delivery-lead`, rather than copying it into
each issue. A skill gives instructions, not permission.

| Skill | Factory Assistant | Worker |
|---|---|---|
| `splice-factory-assistant` | Frame work, coordinate assignments and report results | Not used |
| `splice-exploration` **(new)** | Challenge an idea, compare options or suggest an edit or session | Maintain the board and designs, run trials and recommend choices; for `afk-fix`, apply only the agreed edit |
| `splice-delivery-lead` | Not used | Own one assignment, prove the outcome and report back |
| `splice-github-issues` | Write and maintain the issue | Read the contract, sources and dependencies |
| `splice-delivery-workflow` | Handle approval, dispatch and supervision | Start, pause, prove and finish |
| `splice-cli` | Run Assistant commands | Run Worker commands |
| `splice-spec-authoring` | Find the governing specs and accepted source | Apply document, review and test rules |
| `splice-setup` | Diagnose and arrange repairs | Perform authorized setup, upgrades or removal |
| `splice-config` | Review shared settings with you | Not used |
| `splice-preferences` | Review your private settings on request | Not used |
| `splice-upgrade` | Review an upgrade or rollback | Use `splice-setup` for the change |
| `splice-init` | Installer plugin, run separately before the Assistant | Not used |

Today every `hitl-` assignment uses the `critical` tier. The tier selects the model where
configured. The contract separately limits spending in AI credits. Trying another design
doesn't increase that limit. The issue records usage; missing measurements are unknown,
not zero. See [Budget and usage](../product-specs/factory/budget-and-usage.md#spend-tracking).

## One board, linked designs

The board holds the **product thinking** for one topic: the goal, alternatives, decisions,
reasons, evidence and open questions. Each linked design describes a possible experience.
The designs can complement or contradict each other. A **spike** is an experiment you
can discard, such as a mockup, prototype or benchmark.

### After every decision

A suggestion is an option until you choose it. **Every decision is approved when you
make it.** The Exploration Worker repeats this check after each decision, not just
before handing the board to another Worker:

1. **Apply it.** Record the choice and why it serves the goal. Rewrite **Current
   thinking** to explain the resulting experience. Update every affected exploration
   design, including any that relies on the choice indirectly.
2. **Check the consequences.** Walk through the change across the designs. Check it
   against the goal, earlier decisions and the assumptions behind them. A handoff
   between two views can fail even if each view makes sense on its own.
3. **Reopen a decision that causes a problem.** Put the question back under **Open
   questions** and explain the conflict in **Current thinking** and the affected designs.
   The Worker shows you the case that fails, the alternatives and its recommendation.
   Nobody can rely on the old answer for new work while the question is open.
4. **Apply your answer and check again.** You can revise the choice, resolve the conflict
   another way or leave the question open. Only work that depends on the unresolved
   answer has to wait.

If a trial or a change of goal later exposes a faulty assumption, the Worker follows
the same process. It records what changed and which earlier evidence still applies.
Reopening a question in exploration doesn't amend existing specs or delivery contracts.
Only you can reopen a fixed contract decision. If a change needs different authority
or more files, the Worker stops dependent work for your decision and the necessary
amendment before updating and rechecking the whole change. It doesn't publish a subset.

Explain dependencies beside the links. For example, a personal list depends on who can
approve, while a release view depends on what still blocks the release. Both refer to
the same approval. [Changing who gets notified](#when-a-choice-changes-during-delivery)
can affect both.

Today's specs already help a Worker trace those dependencies:

- An overview's `covers` lists the detailed specs it describes. The spec check uses it
  to flag pages for review when those specs change.
- A technical spec's `implements` lists the product requirements it supports.
  `depends_on` identifies other documents a spec relies on.
- A delivery issue names the requirements in scope and records the tests that proved
  each scenario. The specs define the behavior; the issue records what was authorized and verified.

## Where the files live

**0.40.0 layout.** The project owns the explorations and documentation. This example
uses `docs` and `research` as the configured roots. The `.github` entries show only the
new files the SPLICE release would install.

```text
explorations/
  boards/<topic>/
    thinking.md
    design-<name>.md
  spikes/<topic>/<experiment>/
    README.md
    <artifacts>
docs/
  README.md
  constitution.md
  design-specs/
    README.md
    <journey>.md
  product-specs/
    README.md
    <domain>/README.md
    <domain>/<subject>.md
  technical-specs/
    README.md
    <domain>/README.md
    <domain>/<subject>.md
research/
  README.md
  YYYY-MM-DD-<subject>/
.github/
  skills/splice-exploration/SKILL.md
  extensions/splice-exploration/
    extension.json
    extension.mjs
    board.html
    board.css
    board.js
```

**Names.** Use lowercase words separated by single hyphens. Start with a letter and
use only `a` to `z` and digits within words. Name the topic for the need, such as
`delivery-attention`, not a chat, issue or proposed solution. If names collide, add a
word that distinguishes the topics. Keep the name across sessions and title changes.
Git tracks revisions; filenames don't need version numbers.

**Boards.** One Worker writes each topic's `thinking.md`. Give it one title,
*Topic title: product thinking*, a goal, an optional principle and **Current thinking**.
Use the [board structure](#what-the-worker-writes) below. Once a design exists, add a
**Designs** section with a relative link and a sentence about each `design-<name>.md`
in the same folder. Each design has its own title and links back to the relevant
thinking. Neither belongs in the product's spec index.

**Spikes.** Reuse the board's topic name. Each experiment you keep has a `README.md`
that links to the question and explains what to open or run, the conditions, the result
and its limits. Use these names:

| Contents | Name |
|---|---|
| One mockup | `mockup.html`, `mockup.svg` or `mockup.png` |
| Alternatives | `mockup-<variant>` with one of the same extensions |
| Runnable experiment | `prototype.<ext>` or `benchmark.<ext>` with the language's extension |
| Measurements | `results.csv` |
| Supporting files, if needed | `src/`, `assets/`, `data/` |

Keep dated research separate. Unlike a spike, a published research folder can't be
edited in place.

**Specs.** Name design pages for stable journeys or capabilities. Keep the existing
overview conventions: a title, a one-sentence summary and `covers`. The index copies
each page's exact title and summary. Product and technical specs keep their domain
indexes, feature statuses, requirements and scenarios.

**Canvas.** The shared skill and workspace extension come from the release's `kit/.github/`.
`extension.json` declares the canvas, `extension.mjs` starts it and `board.html`,
`board.css` and `board.js` render it. The Worker opens `splice-exploration` with a topic,
for example `{"topic":"delivery-attention"}`. The panel reads that topic's board and
linked designs from the chat's working copy. It never switches to another topic or
working copy. There's no separate board file, personal installation or browser command.

## Organizing exploration

You suggest a dashboard because you keep checking every delivery chat. The Assistant
compares two delays: a Worker can fix a failed check alone, but only you can approve a
change in scope. **A blocked delivery doesn't always need your attention.**

If that answers your question, stop there. You can also keep the insight without
starting a new exploration session.

### Updating an existing exploration

Suppose you want to add one question to the board: *Which delays need my decision?*
The Assistant shows the edit in context. If a Worker already owns the
topic, the Assistant directs you to that conversation rather than starting a second writer.

Otherwise the Assistant prepares an `afk-fix` issue naming the board or linked design
and the change you agreed to. On your explicit go, a Worker applies the edit and
publishes it through a PR. You don't have to brief the Worker again.

**Adding the question is the assignment. Answering it isn't.** The Worker checks
that only the agreed text and files changed, verifies the links and preserves
decision references. This form of `afk-fix` can't change specs or product code.
For a defect, the regression test must still fail before the fix and pass afterward.
See [From idea to design: product thinking](idea-to-design-thinking.md#authority-for-a-small-edit).

If the edit records a decision, include **Current thinking** and every affected design
in the agreed change. If applying it exposes a conflict, reopen the question with the
person rather than publishing a partial update or deciding how to resolve it.

### From the Factory Assistant to an Exploration Worker

If you want to explore further, the Assistant proposes a separate session. The invitation
becomes the Worker's brief. You can correct the goal, assumptions and limits before work starts.

> **Assistant:** You want to stop checking every chat. Let's compare a list of all blocked
> deliveries with a list of decisions only you can make. We'll use examples, not change the product.

Once you approve `hitl-explore` and tell the Assistant to start, the Worker creates a
board for the topic. For an existing topic, the Assistant supplies the shared revision
and explains what's changed. The Worker reads it and brings a new case to the conversation:

> **Worker:** A teammate's approval is holding up a release. Your personal list would
> hide the delay. I'd show release risks separately. Let's check what happens if you
> take over that approval.

### Keeping one decision

You can settle the personal list while the team view is still under discussion.
The Worker records the reason:

> Show only decisions I can make, so I can see when to act. Under
> [Human gates](../product-specs/factory/human-gates.md#human-sign-off), only the named
> reviewer can approve. Receiving a notification isn't enough. We haven't decided where
> to show other release risks.

The Worker updates **Current thinking** and both designs. The personal list now
checks who can act. Any team view must respect the same rule: seeing a blocker
doesn't give you the right to approve. Whether to add that view remains open.

### Choosing what to try

**Make an idea as tangible as necessary to advance the discussion, but no more.**

If you're unsure what belongs on the list, compare two mockups of the same deliveries:
one grouped by status, the other by who can act. If you already know the grouping,
skip the mockups.

To find out whether you notice a new assignment while reading another decision, try a
working prototype. If you miss the change, try a different signal. If you see the change
but can't tell who's responsible, clarify ownership first.

Even if you haven't chosen anything and nothing breaks, the Worker carries the finding
and its limits into Current thinking and every affected design, then checks all the
designs together again. [Guiding an exploration](guiding-an-exploration.md#try-it-here) shows when the
same approval belongs in both views.

### Working in parallel

The Assistant suggests separate sessions for independent topics. If one depends on
another, it recommends an order. If both depend on the same decision, it recommends
exploring that question together. You can regroup the work later. Sessions don't
automatically exchange findings.

## What exploration can change

An Exploration Worker can edit its topic's board, designs and spikes. It can't change
product code, build settings, the constitution, specs or installed tools. Permission to
prototype doesn't authorize using real data or shared systems.

Link to the spike's `README.md` beside the question or decision. Identify the version
and the part you chose. Choosing a mockup's grouping doesn't choose its colors or sorting
algorithm. Today's [Spec check](../technical-specs/factory/spec-check.md#links-and-indexes)
rejects a relative link from an overview directly to a prototype's HTML outside the docs root.

You can publish a spike, refine it as the design develops and retire it later. Before
removing it, check that the board still explains the choice, reasons and limits of the
evidence. Keep historical links pinned to the version you reviewed.

**Why the boundary needs enforcement.** Today's [Test plan](../product-specs/factory/test-plan.md#selection-by-changed-paths)
selects checks by path. In SPLICE, a sample test under `explorations/spikes/` selected the
same checks as a product test. The spec check also recognized its requirement marker.
That doesn't prove the test ran. The first version must keep spikes out of product test
discovery, proof, builds and releases without skipping the project's required checks.

### Keeping the result

We propose one review of what to publish at the end of `hitl-explore`. The Worker
shows the actual changes and any unresolved questions. You don't approve the decisions
again. Publishing a board and asking to specify it are separate actions.

| What you want | What the Worker delivers | What the Assistant can do next |
|---|---|---|
| Keep both designs without choosing. | One PR with the board, designs and comparison. | Resume the discussion later. Neither option goes into the specs. |
| Keep the dashboard design after resolving the handoff. | The PR includes the updated board and both designs. The issue links to the reviewed revision. | Propose a spec contract covering **Current thinking** and both designs. |
| Explain why the existing product is enough. | A PR recording the decision not to build and the evidence behind it. | Explain why the idea was set aside. |
| Save nothing. | No PR and no repository change. | Report the outcome. There's no new decision or version to resume from. |

**With a PR**, the Worker checks the paths, links and evidence. A benchmark needs its
workload, conditions and limitations. A spike doesn't need a production test suite and
can't prove the product works. You review a fixed version before the Worker submits it
to the queue. Changing that version, what you keep or what you exclude requires fresh
review and confirmation. Even a clean queue merge that changes the head sends the work
back for review and proof, freeing the lane.

**Without a PR**, the Worker shows which edits would be lost and confirms there's
nothing to keep. It verifies that no changes or PR remain for this assignment. It can't
discard someone else's work or ignore a failed check. The issue records the outcome,
cost and evidence for closing.

The contract can allow either ending. Each needs its own evidence. Neither authorizes
implementation. The exact confirmation is still open. [Guiding an exploration](guiding-an-exploration.md#how-you-finish)
shows the proposed wording.

## What resuming means

A new Worker can resume an exploration only from a version of the thinking document
pushed to the repository and included in a PR. A local edit, a chat transcript or a
pushed branch alone isn't enough. Returning to the same live chat doesn't require a PR.

The Assistant identifies the version and whether it was merged. Today's [CI queue](../technical-specs/factory/ci-queue.md#promotion-and-settlement)
records both the submitted version and the single commit produced by merging. A PR
identifies shared work, not which ideas you accepted.

Start with the new need. For example, restoring the previous version was a safe way to
undo an edit when a document had one author. With shared editing, it could erase a
colleague's work. The board should tell the new Worker which assumption changed and
why to revisit undo.

The [SPLICE constitution](../constitution.md#3-guiding-principles) sets a useful target:
someone returning should understand the current question and options in about a minute.
There's no deadline for deciding.

## The exploration board

The Worker maintains one Markdown document. You can:

- **Stay in chat.** The Worker explains the trade-off and recommends a next step.
- **Read the Markdown.** The document includes the reasons, evidence and design links.
  You don't need the original chat.
- **Open the canvas.** Ask for a live, read-only view beside a supported chat.
  Closing it doesn't stop the Worker updating the document.

**While you're reading a design.** If the Worker saves a new version, a **Show latest**
button appears. You keep reading the version you opened, even when you follow a link
to another section. Select **Show latest** or reopen the design to read the new text.
Edits to the board or another design don't switch your version or trigger the notice.
**Back to board** returns you to your place with the same questions expanded.

**When you switch chats.** Each canvas follows its own chat. If the dashboard Worker
saves a change while you're reading a benchmark in another chat, only the dashboard
board updates. Return to it and your question stays expanded or your design stays open
where you left it. A canvas you closed stays closed.

**When you switch devices.** A secondary goal is to follow the same live chat and board
from a laptop without starting a server or configuring ports or tunnels. If the connection
doesn't support the canvas, chat and Markdown still work.
If an intact canvas fails to open, the Worker explains why it couldn't open when known
and continues through decisions, linked updates, checks and final review without it.
This doesn't excuse missing or modified installation files.

### What the Worker writes

[From idea to design: product thinking](idea-to-design-thinking.md#current-thinking)
is an example. The canvas reads the board directly from Markdown.

| Heading or label | What it contains |
|---|---|
| **Goal** and optional **Principle** | What we're trying to achieve and what guides the choices. |
| **Current thinking** | A self-contained explanation of the proposed experience, including the key choices and what remains open. |
| **Open questions** | What still needs an answer, including decisions reopened by a conflict. |
| **In focus** | An open question we're discussing. Summarize the issue and a next step. Expand it for alternatives, findings and limitations. |
| **Designs** | Links to the proposed designs, with a sentence about each. |
| **Decisions** | Choices you've made, the goals they serve and why they help. Note the assumptions they depend on. |
| **Research and evidence** | Why we looked, what we found, how it affects the design and when to revisit it. Link the sources to the relevant question or decision. |

These describe the content of the board, not a sequence of statuses. Several questions
can be in focus, or none. Expanding a question to read it doesn't put it in focus.
When you decide, the Worker [applies the decision and checks the designs](#after-every-decision).

Decision references such as `D3` belong to one board. Moving a decision doesn't change
its reference. Never renumber or reuse one. If a choice changes, identify the earlier
decision it replaces.

Keep the reason brief. A new Worker should be able to explain what problem the
decision solves and when to reconsider it without reading the original conversation.
For research, state what the source actually supports and where the evidence stops.
Name a change in conditions or a finding that would make the source worth reading again.

### Minimum detail for Current thinking

Give someone new to the topic just the board's **Current thinking** section. They
should be able to answer four questions without the chat, the decision list or the
linked designs:

- Who has the problem, and what should improve for them?
- How does the proposed experience work from start to finish? Who does what, and how
  do the parts work together?
- Which choices shape the proposal, and why do they serve the goal?
- What's settled, what's still an option and what needs a decision?

For example, "the Worker helps you explore" could describe an agent that just takes
notes. The reader needs to know that the Worker leads the discussion, challenges
assumptions and recommends a choice, while you decide.

These questions set a minimum for meaning, not a word count or a template. When an
answer changes, rewrite the relevant passage. Keep detailed walkthroughs in the designs
and the evidence for individual choices beside the decisions.

### How the agent uses the board

The Worker leads throughout a dedicated session. Both the Assistant in chat and the
Worker identify the question that matters most to the design, challenge assumptions,
compare alternatives and recommend the smallest useful next step. They check the case
most likely to overturn a choice. If doubt could change the choice, they suggest how
to resolve it. Otherwise they recommend a choice and explain why, what you give up
and what stays open. You decide. [Guiding an exploration](guiding-an-exploration.md#what-changes-the-next-move)
shows how the Worker chooses the next step.

Making a decision during exploration is distinct from signing off on a spec change.
Under [Human gates](../product-specs/factory/human-gates.md#human-sign-off), the named
reviewer records approval in an issue comment. For `hitl-spec`, that comment must
identify the exact commit that passed verification.

## Trying an idea while exploration continues

The Exploration Worker can run a small trial within the agreed budget and scope.
For independent evidence, the Assistant can propose an `afk-research` contract with
its own budget. You authorize that work separately. The research Worker investigates
the question while you continue exploring.

Findings go back to the conversation that requested them. Today a Worker can read a
research folder only if its contract names it. The Assistant adds the reference with
your approval if an amendment is needed. It returns the findings to the requesting
topic once authorized, explaining any blocked return to you without interrupting a
Worker waiting for human input. If research is disabled, it explains that limit instead
of offering a research contract.

The Exploration Worker checks whether the result still answers your question. A study
of how quickly people resume a discussion can't tell you whether they recognize the
version they're approving. [From idea to design: product thinking](idea-to-design-thinking.md#exploring-while-someone-tries-an-idea)
leaves the threshold for a separate investigation open.

## When a choice changes during delivery

**What you approved.** Suppose the original exploration covered only the personal
list. Its design and the resulting specs restrict the list to decisions you can make.
Nobody has suggested a team view yet. Once the approved requirements are on the
default branch, you authorize `afk-deliver` for the personal list.

**What the Worker finds.** In this project, a reviewer going on vacation can forward
notifications to a substitute. Until now, every test case had the same person receiving
the notice and making the decision. The substitute gets the notice but can't approve.

Leaving the approval off the substitute's list is correct. But if the substitute relies
on that list to spot delays, they'll miss the blocked release. The list meets its spec
and the release can still stall.

**What needs your decision.** [Human gates](../product-specs/factory/human-gates.md#human-sign-off)
already settles who can approve. The Worker recommends showing the risk without an
approval action, as in [Guiding an exploration](guiding-an-exploration.md#try-it-here).
You can keep the original scope or require that view before releasing the list.

**If you need both views**, the delivery Worker pauses. On the delivery issue, it
summarizes the scope change you authorized. An edit to the exploration board can't
redirect work in progress.
If you raise the change with the Assistant first, it asks a running Worker to hold the affected
action. If the Worker is waiting for human input, the Assistant holds its own action and
doesn't contact the Worker unless you request a hold. The Assistant explains the dependency
and extra cost. Only it can amend the contract, with your approval. The Worker waits
for any required amendment.

The Assistant can propose separate work for the risk view. On the board, the
Exploration Worker explains why the goal changed. It updates **Current thinking**
and checks both designs together. The specification Worker updates both journeys,
specifying who sees the risk and preserving the approval rule. Building the addition
requires approved requirements and separate authorization.

**What to verify.** The delivery Worker proves with marked tests that the substitute can
see the risk but can't approve, the named reviewer can still act and one approval updates
both views. The queue checks and integrates the change. If releases still stall, the
Assistant brings that evidence back to you. Watch a busy reviewer use the handoff before
assuming a brighter notification would help.

## A first use in SPLICE

Use Exploration to decide when a trial needs independent research. A benchmark is cheap
to run, but a wrong conclusion could lead to an expensive rewrite. One mockup shows the
fastest run. A second shows that the benchmark measured repeat visits, while the problem
is a slow first visit. Keep both mockups and the limitation in a PR without choosing a
research policy.

Later, ask a new Worker about running the benchmark on every change. Without the old
chat, it should find the comparison, explain the measurement problem and distinguish a
disposable trial from a check the team would have to maintain. If that's all you need,
finish without another PR.

### What needs to change together

| Can be tried separately | Needed for the first complete exploration |
|---|---|
| A conversation using the shared skill | The Assistant passes the goal and limits to the Worker. The Worker contributes a new case without asking you to repeat the discussion. |
| A small edit agreed in the Assistant chat | Contract validation and proof distinguish an exploration-only `afk-fix` from a defect fix. The former checks the agreed edit; the latter still requires regression proof. |
| The optional canvas | Each chat opens the right board and designs. The same exploration works without the canvas. |
| A mockup or benchmark | Contracts and checks restrict edits to the topic's board, designs and spikes. Experiments can't ship or count as proof. |
| A review of either ending | The issue form, instructions and checks agree on `hitl-explore` and the evidence for each ending. Publication doesn't approve or reopen decisions. |
| A board with conflicting designs | The Worker finds the conflict when applying the decision, discusses it with you and checks your answer across all affected designs. The spec assignment uses **Current thinking** and every linked design together. |

Under today's [Contracts and kinds](../product-specs/factory/contracts.md#behavior-change-route),
we can specify a new kind. Use `afk-spec` for agreed choices or `hitl-spec`
to shape the wording together. Neither is a substitute for `hitl-explore`. Today only
`hitl-decide` can finish without a PR, and it requires an accepted decision.

The [SPLICE constitution](../constitution.md#4-how-understanding-becomes-commitment) names the activity
Exploration. [Exploration](../product-specs/factory/exploration.md) and
[Exploration interfaces](../technical-specs/factory/exploration.md) describe the 0.40.0 behavior and checks.

The specs need to distinguish publication from acceptance. The document conventions,
indexes, contract boundaries and checks must support the proposed paths before Workers
can use them. Check that replacing `hitl-decide` keeps old decisions readable and
accounts for Draft and Approved work through integration, including work added after
preview. Incompatible work blocks an upgrade or rollback even without a reservation.

Retire `proposed` in the spec format, authoring instructions, review rules and spec
check together. Removing the status doesn't turn an existing draft into an approved
feature.

The Exploration kit will install both the shared skill and the workspace extension.
Only using the canvas is optional. [Installation and doctor](../product-specs/factory/installation.md#exploration-installation)
covers their ownership across installation, upgrades, rollback and removal.

### Trying the change in SPLICE itself

Our factory runs the installed release, not the code under review. The 0.39.0 checker rejects
direct conversion of the eleven overview pages to `design-spec`. Adoption here first needs
a compatible outgoing checker and a queue that can recheck even unreserved work immediately before
integration. The latter is needed even in projects with no overview pages.

These are prerequisites, not published releases or permission to upgrade:

1. From the clean, merged correction with full history, run `python3 tools/compatibility_preview.py`
   with a new temporary destination. A separate release PR replaces `kit/` with the generated kit
   and includes both generated plugin manifests and `tools/compatibility-source`. It keeps the
   decision workflow and overview format. Its checks reproduce the kit from the recorded source,
   run legacy delivery tests against it and run the full suite on the paired source, including both upgrades.
   Wait for an untargeted full run to tag that main commit as a 0.39.1 preview. Do not promote it.
2. In another queued PR restore the complete 0.40.0 kit and both manifests from that recorded
   revision, removing `tools/compatibility-source`. Wait for its own green full run and distinct
   preview tag. Never guess either preview number or substitute a version edit.
3. Choose the exact compatibility preview first. After its exclusive upgrade merges, finish the
   handoff, pull and start fresh. Resolve drafts separately. For each outstanding decision, check
   dependencies and finish it under the old rules or obtain authority to shelve and reframe it.
   New work needs fresh validation, approval and go. Keep frozen evidence intact.
4. Separately authorize the corrected preview with no other reservation or active assignment.
   Review the complete conversion and inventory, approve the exact digest and verify the applied
   result independently. Changes require reconciliation and fresh review, not a manual move.
   Only after merge and handoff can we try Exploration in a new chat. Promotion is separate.

See [CI and releases](../product-specs/factory/ci-and-releases.md#preview-releases-in-splices-own-factory),
[Delivery lifecycle](../product-specs/factory/lifecycle.md#splice-upgrades-run-alone) and
[Installation and doctor](../product-specs/factory/installation.md#upgrading-to-a-preview-release).
Automating dependency detection and settling every research policy can wait.

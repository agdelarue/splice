---
type: overview-spec
summary: "How a Worker applies a decision to two designs, spots a conflict and works through it with you."
covers: ["docs/constitution.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/pinned-execution.md"]
---

# Guiding an exploration

**Planned experience.** This example illustrates **Exploration** as described in the
[SPLICE constitution](../constitution.md#4-how-understanding-becomes-commitment).

You want a dashboard because you keep opening every delivery chat to find out who needs you.

> **Factory Assistant:** One delivery is waiting for your approval. Another is waiting
> for a teammate and could delay a release. Do you want to see both in the same list?

You want to compare the options. The Assistant proposes a `hitl-explore` contract
that sets the question and limits. You approve it and tell the Assistant to start.
A **Worker** takes responsibility for the exploration in a separate chat.
See [From idea to design](idea-to-design.md#six-contracts) for the contract types.

## What you experience

The Worker starts with the two deliveries. You don't repeat the conversation.

> **Worker:** Let's separate two questions: what can you decide, and what could hold
> up a release? Then we'll check what happens when an approval changes hands.

The Worker keeps the **exploration board** up to date as you talk. Stay in chat, read
the Markdown or open a **canvas**, a live view of the board beside the conversation.

The Worker keeps the board in `explorations/boards/delivery-attention/thinking.md`.
Its **Designs** section links to `design-my-decisions.md` and `design-release-risk.md`
in the same folder. A prototype of the handoff goes in
`explorations/spikes/delivery-attention/decision-handoff/`. See
[From idea to design](idea-to-design.md#where-the-files-live) for the file conventions.

### Try it here

You decide that each approval should appear in only one place. You don't want
anyone to think they have to approve twice. The Worker records that decision and
its reason, then applies it:

- **Current thinking:** An approval moves between views when the reviewer changes.
- **My decisions:** Show approvals assigned to me.
- **Release risks:** Hide an approval once it appears on my personal list.

The Worker checks what you and your team need to know in five cases:

| What happens | What I need to do | What the team needs to see |
|---|---|---|
| A Worker can fix a failed check well before release. | None | None |
| Only you can choose a format for a future report. | Choose the format | None |
| A release is waiting for a teammate's approval. | None | Release awaiting approval |
| You take over as the authorized reviewer. | Approve the release | Release still awaiting approval |
| You approve, but the build fails. | None | Release blocked by the build |

**The fourth case breaks the design.** Reassignment would hide a release risk from
the team even though the release is still blocked. The Worker reopens the decision
about showing an approval in only one place. It explains the conflict on the board,
in both designs and in your conversation:

> **Worker:** We wanted to avoid asking twice. Moving the approval to your list hides
> the delay from the team. I recommend showing the risk in both views but offering
> the approval action only on your list.

Suppose you agree. The Worker updates the personal design to show the action and the
team design to keep the risk visible. It rewrites **Current thinking** so someone who
hasn't seen the table can understand the result:

> You want to know when to act without checking every delivery chat. We propose two
> views: your own decisions and the risks to the team's release. If a teammate
> reassigns a blocking approval to you, it appears on your list. The team still sees
> the risk because the release is still waiting. You approve once. Your task disappears,
> but the team still sees any other blocker, such as a failed build.
>
> There's only one approval action. We still need to find out whether you'll notice
> a new assignment while you're working on something else.

The Worker checks the five cases again. Reassignment now changes who can act without
hiding the delay. Approving once clears your task without hiding a failed build.
You didn't have to approve the revised decision a second time.

## What changes the next move

The Assistant and Worker use the same proposed skill, `splice-exploration`. Each
chooses a next step based on what you still need to learn.

| What's unclear | What the agent proposes |
|---|---|
| Do you need to see delays or act on them? | Compare a delay you can resolve with one only a teammate can resolve. |
| Which items belong together? | Show the same deliveries grouped by status and by who can act. |
| Will you notice a new assignment? | Try reassigning an approval while you're reading a different decision. |
| Nothing that would change the choice. | Skip another experiment and recommend a rule. |

If you notice the change but can't tell who's responsible, clarify who can approve
before changing the display. Even if you discard the prototype without making a choice,
the Worker keeps the finding and its limits on the board, updates every affected design
and checks the designs together again. See [From idea to design](idea-to-design.md#skills-by-role)
for who does what.

## Inspecting the designs

Open either design from **Designs**. If the Worker saves a new draft while you read,
the canvas keeps your version open. Select **Show latest** to switch. **Back to board**
returns you to your place.

If the installed canvas can't launch, the Worker can still walk through the handoff
in chat, revise both Markdown designs, repeat the five checks and show you the final
changes. Missing or altered release files still fail installation checks.

## How you finish

The Worker shows what you would publish. The review summarizes the decisions you
made as you went:

> **Keep:** The board, both designs and the comparison in one pull request.
>
> **Decisions:** Show the approval action only to the reviewer. Keep the risk visible
> to the team until the release is unblocked.
>
> **Still open:** Will a busy reviewer notice the handoff?

The board explains why you chose two views but only one approval action. If you
publish, the issue records what you authorized and links to that decision and both
designs at the revision you reviewed.

If you had stopped while the decision was open, you could still publish both
alternatives to resume later. Publication wouldn't settle the conflict. If you want
to keep nothing, the Worker shows what you'd lose before finishing without a pull
request. Neither ending authorizes implementation.

## What goes into specs

**Spec this board** covers **Current thinking**, **My decisions** and **Release risks**.
The Assistant cites the version containing all three in the `afk-spec` contract.
The specification Worker checks the handoff across both views, including the difference
between forwarding a notice and reassigning an approval.

```mermaid
flowchart TD
    accTitle: Two choices affect the same approval
    accDescr: The personal list and the team risk view both depend on what happens when an approval changes hands.
    A["Show only decisions<br/>I can make"] --> P["Review a decision"]
    A --> H["Hand over<br/>an approval"]
    B["Keep unresolved<br/>blockers visible"] --> H
    B --> R["Check a release"]
    classDef choice fill:#fff4d6,stroke:#c99a1a,color:#49370c
    classDef spec fill:#e1f4ec,stroke:#328267,color:#164c39
    class A,B choice
    class P,H,R spec
```

The top row shows the agreed rules. The bottom row shows the journeys the Worker
checks in the existing design specs.

- **Design:** Show how you take over the approval while the team still sees the risk.
- **Product:** Forwarding the notice leaves your list unchanged. Reassigning the
  approval to you adds it. Approving removes it, but a failed build still blocks the release.
- **Technical:** Both views refer to one approval. Only the named reviewer can act.
  Release readiness depends on all remaining blockers.

To review the specs, forward the notice first, then reassign the approval. Only the
second event should put it on your list. Neither should make the release look safe.
The detailed scenarios need to cover both events. Whether a busy reviewer notices
the change still needs a trial.

### When the spec Worker finds a gap

Suppose two releases depend on the same change. Neither the board nor the existing
specs say whether they share one approval. The `afk-spec` Worker pauses and asks you
in the specification chat:

> **Worker:** Approving once could clear both releases, even if you reviewed only
> one. I recommend a separate approval for each release. Should approving one also
> clear the other?

If your answer changes the design, [From idea to design](idea-to-design.md#when-specification-reveals-a-design-problem)
explains who updates the exploration. When the Worker resumes, it checks that the
scenarios say which releases one approval clears.

[From idea to design: product thinking](idea-to-design-thinking.md#choosing-the-shortest-path)
explains how to choose a trial. [From idea to design](idea-to-design.md#when-a-choice-changes-during-delivery)
shows what happens if the Worker discovers the release risk during implementation.

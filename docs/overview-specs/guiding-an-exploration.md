---
type: overview-spec
summary: "How an agent uses the exploration board to move a conversation toward a design the person can approve."
covers: ["docs/constitution.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/human-gates.md"]
---

# Guiding an exploration

**Planned experience.** You bring an idea, not a completed brief. You steer the conversation.
The agent challenges assumptions, tries the smallest useful example and recommends what to
do next. The aim is a sound design you can approve, or a good reason to stop.

The **Factory Assistant** can explore briefly in chat. If you want a dedicated conversation,
it offers a `hitl-explore` contract describing the question and the limits on the work.
Once you approve it and give the go, a **Worker** takes that assignment in a separate session.
See the **six contracts** in [From idea to design](idea-to-design.md#six-contracts).
Try the [two views](#try-it-here) or jump to [what goes into specs](#what-goes-into-specs).

## What you experience

You suggest a dashboard because you keep checking every delivery chat. The Assistant notices
that a blocked delivery may not need you. The Worker starts with that distinction, not a
request for the backstory. It brings the question that matters now into chat and keeps the
**exploration board** up to date. You can read that Markdown document directly or open a
**canvas**, a live view of it beside the conversation:

> **In focus:** Which deliveries need my attention?
>
> **Try next:** A single list calls all these deliveries blocked. Try separating what
> needs your decision from what threatens a release.

In the layout in [From idea to design](idea-to-design.md#where-the-files-live), the board is
`explorations/boards/delivery-attention/thinking.md`. Its **Designs** section links
to `design-my-decisions.md` and `design-release-risk.md` beside it. You can compare
both without choosing either. A prototype of the handoff belongs in
`explorations/spikes/delivery-attention/decision-handoff/`, not in the product.

### Try it here

| What happens | Needs my decision | Release at risk |
|---|---|---|
| A Worker can fix a check well before release. | None | None |
| Only you can choose a format for a future report. | Choose the format | None |
| A release must wait for a teammate's approval. | None | The release |
| You become the authorized approver instead. | Approve the release | The same release |
| You approve, but the build is still failing. | None | The same release |

**What the example changes.** Moving the approval from one list to the other would make
the release look safe the moment it becomes your responsibility. The two views answer
independent questions. Show the same work in both when appropriate. Don't create a second
approval. Forwarding a notification alone doesn't change who can approve.

The Worker records that reasoning on the board, revises both affected designs and retires
the question of whether the lists are mutually exclusive. A different question remains:
will someone notice the handoff while busy elsewhere? A static example can't tell us.

## What changes the next move

Both agents draw on one proposed skill, `splice-exploration`. They look for the uncertainty
most likely to change the recommendation. These are alternatives, not steps.

| What could change the choice | What the agent offers |
|---|---|
| The goal is unclear. | Contrast seeing a delay with being able to resolve it. |
| The grouping is uncertain. | Compare mockups with the same deliveries before designing the list. |
| The grouping is settled but the handoff looks risky. | Design first. Prototype only the transition while you're reading another decision. |
| The evidence already covers both. | Skip another trial. Walk through the hardest case and recommend a choice. |

If you notice the handoff but can't tell who's responsible, revisit ownership before trying
another visual treatment. Keep the finding beside the question even if the prototype goes away.
See **skills by role** in [From idea to design](idea-to-design.md#skills-by-role).

## What you can approve

Follow **Designs** to inspect the affected designs. In the canvas the board stays
live, but a design you're reading stays still. **Show latest** lets you switch to a newer
draft. Returning to the board keeps your place.

The agent names the choice, its limits and any remaining risk:

> I recommend keeping a release visible to the team when the decision passes to you.
> Show the decision on your list too. This settles membership, not how to notify you.

If a doubt could reverse the rule, test it first. Otherwise you can approve just that rule
at the revision you reviewed. Publishing both designs doesn't approve both. Nor does
approving a rule authorize implementation.

## How you finish

The Worker shows the changes together and proposes a short review:

> **Keep:** Both dashboard designs and the comparison, together in one pull request.
>
> **Chosen for specification:** Nothing yet. We're still comparing the views.

Now suppose you settle one point. The second line changes:

> **Chosen for specification:** Only decisions you can act on belong on your personal
> list. The team view is still open.

The issue identifies just that choice at the revision you accepted. If you want to keep
nothing, the Worker shows what would be left out before finishing without a pull request.
There is no new choice for another Worker to rely on in that case. Neither outcome
authorizes implementation.

## What goes into specs

**First, just your list.** The Assistant can propose an `afk-spec` contract citing
the personal-list rule and its accepted revision. The Worker checks it against the
existing approval process. A forwarded notice doesn't give you a decision to make.
Even though the second design is right there on the board, **no shared risk view
has been commissioned**.

**Now change one input.** Suppose a separate exploration about release readiness
also settles a rule: keep an unresolved blocker visible to the team when ownership
changes. With both choices cited and in scope, the specification Worker has to
revisit the handoff from both directions.

```mermaid
flowchart TD
    accTitle: Two agreements meet in the handoff
    accDescr: The personal-list rule affects reviewing and handing over a decision. The risk rule affects the same handoff and checking a release.
    A["Show only decisions<br/>I can make"] --> P["Review a decision"]
    A --> H["Hand over<br/>an approval"]
    B["Keep unresolved<br/>blockers visible"] --> H
    B --> R["Check a release"]
    classDef choice fill:#fff4d6,stroke:#c99a1a,color:#49370c
    classDef spec fill:#e1f4ec,stroke:#328267,color:#164c39
    class A,B choice
    class P,H,R spec
```

Read the top row as accepted choices and the bottom row as **design specs to check**.
The Worker fits the choices into the existing product, not into one new spec per board:

- **Design:** Follow one approval through both views. When it becomes yours, you see
  it on your list without the team losing sight of the blocked release.
- **Product:** Distinguish forwarding from reassignment. Only reassignment gives you
  the action. Approving removes your task, but a failed build still puts the release at risk.
- **Technical:** Both views refer to the same approval. The named reviewer determines
  who can act. Release readiness also depends on the remaining blockers.

**Try reviewing the result.** Forward the notice, then actually reassign the approval.
If both events put it on your list, the specification lost a safeguard. If the release
looks safe as soon as the approval changes hands, it lost the second agreement. If the
design alone explains the difference, the Worker still owes the detailed scenarios.
How to attract your attention remains open. None of these choices settles that question.

See [From idea to design: product thinking](idea-to-design-thinking.md#choosing-the-shortest-path)
for the reasoning. [From idea to design](idea-to-design.md#when-a-choice-changes-during-delivery)
tries the harder case: the second need emerges during implementation.

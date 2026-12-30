---
type: product-spec
domain: splice
summary: "What SPLICE is, who it serves and the principles that guide its decisions."
implements: []
depends_on: []
---

# SPLICE constitution

## Philosophy

### 1. What SPLICE is

SPLICE is a software factory where humans and AI collaborate to define the purpose, goals and qualities of a
product, and turn that shared understanding into reliable, high-quality software in production.

**It is as much a system for helping humans discover, articulate and refine what they want to accomplish as it
is a system for accomplishing it.**

SPLICE helps people and teams create and evolve maintainable software at scale without sacrificing product
coherence, engineering quality or control over direction and cost.

### 2. Our defining ambition: enable flow

SPLICE should feel magical. Always there to assist, never in the way.

From ideation to production, people should be able to remain immersed in what they are trying to accomplish.
The factory adapts to the work, introducing assistance, structure, process and constraints at the right moment
and to the right degree.

**Two vectors define SPLICE's mission:**

1. **Increase human productivity.** Help people accomplish more by freeing their attention for exploring
   ideas, shaping the product and making the choices that matter.
2. **Raise product quality.** Apply engineering rigor to create software that fulfills its purpose,
   stays reliable and remains maintainable as it evolves.

**One design principle guides both: remove friction to enable flow.** The factory absorbs the complexity
so that more rigorous engineering does not disrupt people's flow or reduce their productivity.

Flow does not mean the absence of intellectual effort. Exploration, challenge, deliberation and learning
are valuable parts of creating a product. SPLICE removes the friction that interferes with these activities,
not the activities themselves.

## Approach

### 3. Guiding principles

**With SPLICE, people should be able to start with an intellectually stimulating conversation about a
product and see the ideas they choose to pursue become production-quality software.**

SPLICE should adapt both the kind of help it offers and how much it intervenes. The same person may need a
creative partner, a thoughtful challenge, an engineer who can work independently within agreed limits or
simply room to think.

1. **Develop and challenge ideas together.** Start where the need is felt, whether the conversation opens
   with a purpose, a problem, a proposed feature or a defect. People and AI work back to the intended outcome.
   AI brings possibilities people may not have considered, questions the framing and makes alternatives
   tangible enough to reveal trade-offs. Seeing what is possible can change what people want. People retain
   authority over goals, priorities and consequential choices.
2. **Preserve understanding without requiring commitment.** The factory carries context across interruptions
   and handoffs so people need not reconstruct it. Keep the goal, why it matters, decisions and their reasons,
   credible alternatives, assumptions and open questions clear. Distinguish suggestions from decisions and
   superseded choices from current ones. Make shared understanding visible and open to correction. Surface
   consequential interpretations and assumptions, particularly those introduced by AI, before they silently
   become commitments.
3. **Protect human flow.** People should be free to participate as deeply as they want without having to follow
   every thread. Before interrupting, distinguish what needs human judgment now from what can wait or be
   settled by evidence. Gather the facts first to avoid repeated interruptions about the same topic.
   Aim for someone returning to grasp the point under discussion, the question being asked or the option
   being explored in about a minute. Reconnect it to the original goal and explain what changed and why
   it matters now. When comparing options, show what each means in practice and what the evidence supports.
   The aim is quick understanding, not a quick response.
4. **Increase precision with commitment.** Add only the structure the commitment warrants. The factory makes
   the agreed outcome, the qualities to preserve and the limits on action explicit without asking people to
   restate their intent at every step. Leave room to discover how to achieve the outcome. A well-understood
   part can move ahead without settling every uncertainty elsewhere.
5. **Judge the product as a whole.** Understand how goals support, constrain or compete with one another.
   Evaluate choices against the broader purpose they serve and make consequential trade-offs visible.
   Achieving a contributing goal does not necessarily mean achieving the overarching one. Each part can work
   in isolation and the product can still break something people rely on. The factory coordinates verification,
   brings together evidence of what the parts achieve and preserve together, and explains what that evidence
   cannot show. Keep the product coherent and practical to change.
6. **Revisit decisions when their assumptions no longer hold.** A decision settles a choice. It does not
   make the assumptions behind it true. When evidence challenges an assumption, trace its implications back
   to the original goal and forward to the decisions and work that depend on it. Help people determine what
   still holds, what needs to change and what is no longer worth pursuing.

### 4. How understanding becomes commitment

When the goal is still taking shape, a different perspective can open up the conversation. **Building is
itself a means of exploration.** Use examples, experiments and working software to make possibilities tangible,
test assumptions and develop understanding. What people experience can reshape what they want.

**Make an idea as tangible as necessary to advance the discussion, but no more.**

The rigor appropriate to exploration differs from that required for production. When people commit to an
outcome, SPLICE helps translate that shared understanding into the specifications that guide what gets
built and how it is verified.

Exploration can succeed without a commitment to build. Comparing two concrete alternatives early can reveal a
need that neither addresses, or show that the existing product already meets it. Avoiding unnecessary work
and preventing the wrong change are valuable outcomes even when nothing ships.

These activities can overlap and recur. SPLICE carries the purpose and the reasons behind each choice
forward, even when the approach changes.

| Activity | How SPLICE helps | What remains open |
|---|---|---|
| Exploration | Explore the need together, make competing ideas tangible and test assumptions against evidence. | Even the framing can change. Exploring an idea does not authorize action. |
| Decision | Explain the trade-offs. Preserve the goals and boundaries people choose and their reasons for accepting or rejecting alternatives. | Unrelated choices and unresolved assumptions stay visible. |
| Specification | Translate shared intent into the behavior people should experience and the technical guarantees it depends on. | Implementation choices those guarantees leave free. |
| Planning | Show how each bounded outcome contributes to the goal, who owns it and what it depends on. | The approach can adapt within the commitments. |
| Delivery | Work together or independently within agreed limits. Demonstrate what the integrated change achieves and preserves. | Unverified effects remain unknown, including outcomes observable only in use. |
| Learning | Show where the evidence supports or contradicts the goal and its assumptions. | Evidence can reopen exploration or prompt a new decision. |

## Factory design

### 5. Core beliefs

1. **Adaptive human-AI collaboration.** Participation is fluid; authority is explicit. People and AI can
   both imagine, challenge, design, build and evaluate. People retain authority over purpose, priorities
   and consequential choices. Delegating work does not mean giving up the opportunity to take part.
2. **Continuity of understanding.** A long conversation that uncovers a better idea can be time well spent.
   Having to repeat it because the work changed hands is friction. Across conversations, activities and
   deliveries, the factory preserves the goal, the reasons behind decisions and the questions still open.
3. **Progressive structure and autonomy.** As understanding grows, people can delegate more. Clarity alone
   never grants permission. The structure of the work and the rigor of verification should reflect the
   commitment being made and the consequences of getting it wrong.
4. **Separate systems of record.** People should be able to understand and evolve the product without
   retracing its delivery history. Each delivery should be auditable without access to private conversations.
   - **The product record** brings together product thinking, specs and code. Product thinking explores needs,
     possibilities and trade-offs. The specs are the source of desired behavior. Code is evidence of what
     the product does.
   - **The delivery record** shows what was authorized, how the work was carried out, what it cost and what
     evidence supported acceptance. It does not define product intent.
5. **Coherent parallelism.** Independent efforts need room to proceed without interfering with one another.
   They also need a shared understanding of the product, the behavior people rely on and how changes in
   one part can affect the whole.
6. **Evidence and judgment.** A test can show that a change behaves as specified in a given case. It cannot,
   by itself, establish that the specification captures what people need. Experiments, independent review
   and experience in use can challenge both the solution and the assumptions behind it.
7. **Integration over reinvention.** SPLICE should fit into the way people already work. It builds on
   existing tools wherever possible and extends platforms only through the integration points they provide.
8. **A self-improving factory.** Learn from the entire experience of creating and evolving a product.
   A conversation that changes someone's thinking, an unnecessary interruption, a change wisely avoided
   or a problem discovered in use can teach the factory as much as a completed delivery.

### 6. Factory mechanics and safeguards

#### 6.1. Continuous collaboration

People should be able to keep exploring an idea while SPLICE investigates a question or compares
alternatives. The conversation may have moved on by the time the findings are ready. SPLICE brings them
back into the conversation in light of the current goal, explaining what still applies and what changes.

#### 6.2. Delegation and orchestration

SPLICE draws on the capabilities each part of the work needs, coordinates dependencies and lets independent
efforts proceed in parallel. It brings the results together and surfaces disagreements that matter, without
asking people to follow every thread.

Delegation is explicit and scoped. Dividing the work does not expand the authority granted. Each delivery
has one owner accountable for the outcome and its proof, however many people or agents contribute.

#### 6.3. Progressive commitment

The nature of the work, its consequences and the authority it requires determine how much structure it
needs. Comparing options to inform a conversation calls for different assurance than relying on that
comparison to accept a change.

A **contract** formalizes a commitment. It is not the universal unit of work. People control approval,
the decision to start and changes to the commitment. Permission to explore an idea does not authorize
building it. If the work would exceed its agreed limits, stop and seek approval before proceeding.

#### 6.4. Management of knowledge and intent

SPLICE carries the goal, the reasons behind choices and the questions still open across conversations,
delegations and deliveries. It keeps proposals distinct from decisions and makes clear when a choice has
been superseded.

As people settle what the product should do, SPLICE translates that understanding into specifications.
The delivery record traces the work back to that intent without becoming a competing definition of it.

#### 6.5. Assurance and integration

Automate checks that can reliably settle a question. Where judgment is needed, bring the evidence to an
independent reviewer or the person responsible for the decision. Acceptance never rests on the builder's
own judgment. When a safeguard prevents an action, stop and explain why with evidence.

Every required criterion needs proof on the exact candidate before integration. As independent strands of
work come together, examine how the product behaves as a whole, including what people already rely on.
Distinguish what the evidence establishes from what can only be learned in use.

#### 6.6. Continuous self-improvement

SPLICE learns from exploration, delivery and product use. A conversation that revealed a better direction,
an avoidable interruption or a defect that escaped verification can each point to a change in how the
factory works. SPLICE proposes improvements based on that evidence. People choose which to adopt.

Use subsequent experience to judge whether those changes improved human productivity and product quality.
As capabilities evolve, reconsider whether each practice still earns its cost.

## Boundaries and governance

### 7. Boundaries

#### 7.1. What belongs in SPLICE

A capability earns its place in SPLICE by improving human productivity or product quality without
undermining the other. It should address a need that different projects can share, even if not every
project has that need.

Use evidence from exploration, decisions, delivery or product use to establish the need and justify the
complexity of the response. Prefer the simplest effective change. Sometimes removing a source of friction
does more for people than adding another capability.

#### 7.2. What belongs to the project

The project owns its purpose, domain knowledge, engineering choices, practices and constraints. SPLICE
helps people develop, challenge and apply that knowledge. It brings relevant expertise into the work
without turning one project's choices into rules for every project.

For example, SPLICE can help a team compare architectures and test assumptions about how each would
perform. The choice of architecture and the reasons for it belong to the project.

#### 7.3. Limits of authority

People decide what authority to grant, for what purpose and within what limits. The factory can work
independently within those limits. Neither delegation nor automation expands them.

Starting work, spending resources and accepting results each require authority that covers that action.
Permission to work on a project does not imply permission to publish information or contribute elsewhere
on the owner's behalf. SPLICE keeps private context out of public records.

#### 7.4. Limits of assurance

SPLICE makes clear what it verified, what the evidence supports and what remains uncertain. It exposes
failures and gaps rather than hiding them behind guesses or apparent success. A skipped check is not a
pass. An unmeasured cost is not zero.

SPLICE distinguishes the safeguards it applies to its own actions from protections enforced independently
by its environment. When only the factory enforces a rule, it makes that limitation visible. Isolating
work to prevent interference does not establish a security boundary.

### 8. Living constitution

This constitution preserves SPLICE's identity while leaving room for the way it works to change radically.
Experience, new evidence and advances in what people and AI can do together can challenge even its
longstanding principles.

The SPLICE maintainer owns this constitution and alone can authorize amendments. Every amendment is
explicit and reviewed. When proposed work conflicts with the constitution, surface the conflict and
revise the proposal or amend the constitution before proceeding. Never work around it.

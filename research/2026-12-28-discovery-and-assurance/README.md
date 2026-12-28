# What passing tests cannot tell us: discovery and assurance in SPLICE

28 December 2026 · Research input for [#340](https://github.com/agdelarue/splice/issues/340).
This synthesis makes no decisions or commitments. The [constitution at this
date](https://github.com/agdelarue/splice/blob/66db9c90fa6e85e8ee97cdaa73905cbc93e3e9e5/docs/constitution.md)
and the specs govern SPLICE, a software factory where people and AI develop products together.

Suppose a team adds **undo** to a shared editor. The control works. The service restores the saved version.
Every acceptance test passes. Then someone uses it and erases a colleague's subsequent work.

One response is to improve the tests. Another is to ask why restoring a version ever counted as success.
Perhaps the need was to recover from a mistake without disturbing anyone else. Perhaps a visible preview of
what will be lost, using recovery tools already available, would have met it. **The same failure can expose a
gap in verification, a mistaken commitment or a need nobody had yet understood.** A factory that starts
with approved work and stops at integration can miss all three.

This invented example runs through the argument. The public record of the change in direction is
[#335](https://github.com/agdelarue/splice/issues/335), its [scope amendment](https://github.com/agdelarue/splice/issues/335#issuecomment-8141406528)
and the [accepted record preserved at closure](https://github.com/agdelarue/splice/issues/335#issuecomment-8141714124).
The annotations below recover the existing source trail, not a new survey. Some earlier context is incomplete,
including parts of the framing of collaboration, communication and documentation. The reconstruction cannot
establish every preference or why every lead was set aside. Only the public decisions support claims of agreement.

## How regression prevention led back to purpose

The first question was how to get consistently good engineering from capable models without making people the
last line of defense. A plausible proposal: have the Factory Assistant, which frames work, identify both the
outcome and existing behavior plausibly at risk before approval. Leave the Delivery Lead, who owns one delivery,
free to choose how to demonstrate both. This is risk-based preservation, not an inventory of everything that
must never change. It remains a proposal about **who** does what.

It was premature even as a starting point. Reviewing evidence instead of inspecting every line of code can
reduce supervision. It cannot tell someone which goal merits pursuit. The [earlier constitution](https://github.com/agdelarue/splice/blob/c85bc23b74776187220996871888970f0c2749d0/docs/constitution.md#what-splice-is)
began with a backlog and described integrating proven changes. The maintainer's correction moved both ends:
collaborating on what the product should be belongs **inside** the factory, and success concerns reliable,
maintainable software in production. People steer by examining goals and trade-offs. Contracts and proof help
them do that; neither is the product's purpose.

The inquiry itself started in the middle: from a defect risk up to product identity, then back down to what
would make collaboration work. A second correction was about the experience of directing many efforts.
Parallel development buys little if one person must mentally reconstruct every investigation. Human
productivity and product quality are the two outcomes. Protecting uninterrupted thought makes the first
possible; increasing engineering discipline protects the second. The ambition is to keep improving both,
with the factory absorbing coordination and verification costs rather than hiding uncertainty or exporting
the work to people. More activity, fewer questions or a cleaner dashboard alone would be poor measures.

## Goals are not a work breakdown

A work plan might split undo into a control, storage and integration. A goal describes a difference that
matters to someone. Asking *why* connects reversing an edit to safe collaboration. Asking *what else must
hold* reveals the other editor's work. Asking *would that suffice* might reveal that nobody can tell which
edit will be reversed.

| Relationship | What to ask of the result |
|---|---|
| Joint necessity | Can people both identify the mistake and recover safely? Either alone falls short. |
| Alternative means | Would prevention or an existing recovery path serve the need instead? |
| Contribution | Faster recovery may encourage experimentation; it does not establish that people feel safe. |
| Constraint across changes | Does another person's later edit survive every recovery route? |
| Conflict | Instant reversal saves attention but can make an irreversible loss harder to spot. Who accepts that trade-off? |

The same reasoning applies to SPLICE. More parallel work may increase capacity while reducing coherence,
raising integration risk and consuming scarce attention. One quality constrains many branches; several paths
may serve one goal. A tree can explain a refinement, but the relationships form a network. An issue hierarchy
can organize ownership without showing any of these claims. A contract makes a selected contribution
deliverable, not necessarily one goal per ticket or one ticket per goal.

**Evidence and counterweight.** [Van Lamsweerde's guided tour](https://research.dial.uclouvain.be/entities/publication/1d0cf9bc-aa88-4faf-8536-0461ad32ccab)
provides historical vocabulary for relating broad aims to specific objectives (abstract only). The contemporary case rests
on different kinds of work:

- [Tankelevitch and Rintel](https://www.microsoft.com/en-us/research/publication/goals-as-first-class-abstractions-in-human-ai-collaboration/)
  argue that tools track goals better than they help people articulate, align and use them. A workshop argument
  drawing on meetings is not a trial of software delivery. [Torres](https://www.producttalk.org/where-discovery-starts/)
  offers a practitioner counterweight to mandatory top-down modeling: start from a solution, need or outcome
  and work in either direction. A defect is just as useful an entry point here.
- [Horkoff and colleagues' retrospective](https://research.chalmers.se/en/publication/554577)
  revisits a mapping study, not a new comparison of factories. Large models of goals can be hard to navigate,
  maintain and fit into everyday work. AI might lower the cost of drawing one while eliminating the negotiation
  and learning that made drawing it valuable. Whether richer goal context improves agent performance is open.
- [CoTrace](https://arxiv.org/abs/2605.21363) attributes contributions across 638 collaboration logs.
  Humans dominate overall goal shaping, yet models introduce concrete requirements disproportionately.
  Attribution is not authorization. In [Generative Goal Modeling](https://arxiv.org/abs/2509.01048v1),
  GPT-4o traced extracted goals to text with 98.7% accuracy but generated refinement relationships with
  72.2% accuracy under human assessment. Different measures, one setting: finding a passage is not the same
  as inferring the right relationship. Neither figure rates today's factory.

An AI suggestion to restore snapshots could silently redefine recovery. A useful challenge is to make that
interpretation visible and correctable. This does not require assuming a formal language, mandatory hierarchy,
dedicated store or automatic calculation of goal satisfaction. None was selected.

## What kind of uncertainty is this?

An unexpressed preference may need a question. An unformed preference needs something to think with.
The distinction changes when to involve a person and what to bring them.

| Situation | Useful response in the editor example | Mistake to avoid |
|---|---|---|
| Intent still forming | Contrast a preview, selective reversal and doing nothing. Let experience change the goal. | Asking for a complete specification before showing what is possible. |
| Consequential choice | Explain the consequences of blocking ambiguous reversals versus allowing an override. People choose acceptable risk. | Treating silence or enthusiasm for a sketch as authority. |
| Assumption about the world | Try a conflicting edit; observe whether people can predict the result. | Voting on an empirical question or treating a choice as proof. |
| Engineering freedom | Within agreed guarantees, let engineers choose how to represent edits. | Escalating interchangeable implementation details or quietly changing a guarantee. |

Assumptions cut across the other cases. An experiment can uncover a value judgment; an implementation
constraint can reopen a goal. Conversely, specifying that later edits survive makes the outcome much more
precise without selecting storage, algorithms or interaction design. Deliberately leaving room for creativity
is different from concealing a known constraint.

### Participation and timing

People bring domain knowledge, ambition, taste and authority over priorities. AI can widen the possibilities,
challenge a premise, synthesize evidence and engineer at scale. These are contributions, not exclusive jobs.
The same person may want a close creative partner, an independent engineer or quiet time to think. Delegation
need not exclude participation. Neither constant joint work nor one perfect instruction followed by autonomous
execution is the objective.

- [AutoAnalysis](https://arxiv.org/html/2610.42001v1) pooled 1,955 effects from 420 papers. Combinations beat
  humans on average but underperformed the better solo participant where that comparison was possible.
  Dividing labor was associated with better results; the moderator analysis cannot tell us that imposing a
  role split causes improvement. Improving on unaided people and outperforming either participant are
  different standards.
- [DiscoverLLM](https://arxiv.org/abs/2602.03429) alternates opening up possibilities with narrowing and
  executing them. Simulated tasks and a 75-person study reporting improved satisfaction and efficiency
  support exploring intent, not a claim about production quality. In [Too Late to Prune](https://arxiv.org/abs/2610.14984),
  moving the same 15 minutes of AI access from search to selection reduced expert-rated creativity by
  0.62 standard deviations in a randomized product-design exercise with 148 three-person teams. Late ideas
  had less opportunity for screening. This is a reason to consider timing, not a universal ban on late input.
- [Intent Formalization](https://arxiv.org/abs/2603.17150) frames a challenge: even checkable expectations
  need validation against intent. [TiCoder](https://arxiv.org/abs/2404.10100) gives a small programming
  example. Among 15 programmers, mean correctness in judging suggestions was 0.40, 0.84 and 0.64 across
  the baseline and two assisted conditions. Concrete tests helped clarify meaning and reduced reported
  mental load. Judging a suggestion is not maintaining a product.

### When an interruption earns its cost

A question about snapshot retention may be perfectly intelligible to the engineer and meaningless to someone
returning from another initiative. First gather the facts, settle what evidence can settle and separate what
can wait. A possible briefing, not an adopted format:

> We wanted safe recovery without losing collaborators' work. The simple restore also removes later edits.
> The next design choice affects what we promise users. We could limit undo to uncontested edits, leaving
> some mistakes for manual recovery, or explore selective reversal, whose conflict behavior is untested.
> I favor trying the conflicting case before committing to broader coverage. The choice now is whether the
> narrower outcome would be useful enough.

The recommendation is grounded, its limit visible, and the original purpose recoverable without a history
lesson. The constitutional aspiration is roughly a minute **to understand**, not a deadline to answer or an
experimentally established threshold. A long, stimulating discussion can be the highest-value work. Repeat
explanations, premature forms and interruptions caused by the machinery are different. What language, visual
comparison or example best restores context, and when is a recommendation premature?

## Keeping understanding without freezing it

There is a gap between a productive conversation and an accepted decision. A chronological log keeps obsolete
ideas alive; a polished summary can erase dissent. A delivery audit can show who authorized work without
explaining why a different product became desirable. A precise spec is a poor home for contradictory guesses.
None substitutes for a correctable account of what people currently understand.

One possibility is a living map alongside the conversation. It might show safe recovery as the aim, protection
of later edits as settled, full restore as rejected for that purpose, selective reversal as suggested, conflict
frequency as unknown and the next useful example. A returning person or a fresh agent could challenge each
entry. A delayed finding about snapshots would come back against the **current** goal, not revive the old
plan. Reasons for past choices still matter. Compressing history, keeping current meaning and establishing
authority are three different tasks.

- [IntentFlow](https://arxiv.org/abs/2507.22134) combined a review of 46 interaction papers with a writing
  prototype and a 12-person comparison. Articulating, exploring, managing and synchronizing intent can
  happen together; some intentions can stabilize while others change. It does not establish a repository format.
- [When Users Change Their Minds](https://arxiv.org/abs/2609.32520) studied controlled changes of intent.
  Maintaining active requirements raised mean General-Test score from 0.367 to 0.467. Even providing the
  correct final state did not recover single-turn performance. Retiring obsolete instructions matters;
  state maintenance is only a partial remedy, not evidence that a longer transcript suffices.
- AI Hero's [Wayfinder](https://www.aihero.dev/skills-wayfinder) maps unresolved decisions across sessions.
  Tickets give substantial questions an owner but may burden exploration before even the destination is known.
  Its [to-spec](https://www.aihero.dev/skills-to-spec) records prior agreement rather than eliciting it;
  [to-tickets](https://www.aihero.dev/skills-to-tickets) separates splitting work from settling intent.
  These are practitioner patterns, not SPLICE's authority model.

### From an emerging goal to evidence and back

Imagine following one thread, not passing through six gates:

1. **Discovery** keeps rival explanations, partial ideas, evidence and unanswered questions together. Trying a
   sketch might show the existing recovery view is enough. Avoiding a harmful or redundant change is success.
2. **Decision** settles only the needed trade-off and why alternatives lost. One proposal was to feed discovery
   into `hitl-decide`, SPLICE's human-reviewed decision contract, for substantial commitments. That gives
   deliberation and acceptance a distinct home without treating every uncertainty as a contract.
3. **Specification** gives the choice product shape: what the editor experiences and what technical guarantee
   makes that reliable. An example with overlapping edits can become a named scenario with a marked test.
   Specs can then serve as a navigable index from meaning to code and evidence without absorbing speculation.
4. **Planning** identifies bounded contributions, dependencies and owners. A settled recovery case might advance
   while options for a different kind of conflict remain hypothetical.
5. **Delivery** demonstrates on the integrated result that recovery works and other edits survive. It cannot
   yet establish that people trust or understand the feature.
6. **Learning** compares actual use with the aim. If people cannot predict the effect, trace that finding back
   to the assumption about safety and forward to dependent decisions, specs, plans and checks. Reconsider only
   what it undermines. A missed conflict may also expose a weakness in how the factory asks for evidence.

Building can itself be discovery. A disposable demonstration and a production commitment need different
rigor and authority. A high-level goal can be settled while one supporting idea is deployed and another is
still contested. The factory could carry the distinctions without asking people to re-enter their intent.

The proposed documentation split distinguishes enduring purpose (constitution), evolving product thinking,
orientation for readers (overview), and verifiable product and technical specs. The constitution now separates
the **product record** (thinking, authoritative specs and code as implementation evidence) from the
**delivery record** (authorization, work, cost and proof). A dedicated discovery layer, its location,
how it stays current, which decisions require a durable record and any change to `hitl-decide` remain open.
An accepted decision informs specs; it does not silently amend them.

## Assurance after delegation

The original engineering concern returns with a better question: **could every criterion pass while the
goal fails?** Before approval, a fresh reader might try to construct that counterexample. After implementation,
an independent judge might challenge the evidence. These reviews attack different errors. A second reader
given only the same mistaken criteria could repeat the first error. When does the earlier review earn its cost?

In the editor, a unit test could faithfully check snapshot retrieval, an updated assertion could bless the
loss of later edits, and a simulation could bypass the real control. An unchanged consumer might depend on
ordering that two individually sound changes together invalidate. Look at the changed assertion's justification,
the user path, and what consumers actually observe. A successful command, a plausible account of the work
and the resulting state are different evidence. Confidence in one does not transfer automatically to another.

The constitution calls for automated checks where reliable, independent or responsible human judgment where
needed, and proof of required criteria on the exact candidate before integration. The builder's own judgment
is insufficient. It does not follow that a passing test proves the need, a skipped check passed, or an
isolated workspace independently enforces every safeguard. The remaining design questions include:

- How should a large change be split and sequenced so each part gives useful feedback and someone still
  examines the whole? One owner per delivery does not explain how cross-cutting risks are coordinated.
- Which missing, failed or stale evidence should stop dependent work? When the base moves, what must be
  demonstrated again on the combined revision, and what evidence remains applicable? This is not permission
  to relax current [proof and queue rules](../../docs/product-specs/factory/lifecycle.md#proof-and-queue).
- What can simulations faithfully establish, what needs a real environment
  ([#323](https://github.com/agdelarue/splice/issues/323)), and how does that inform qualifying a preview
  ([#324](https://github.com/agdelarue/splice/issues/324))? What belongs to an individual project, to
  0.40.0 or to a later release was left open, not scheduled.

### Feedback is not a guarantee

[FeatureLoop](https://arxiv.org/pdf/2610.35488v2) compared 12 models on 61 tasks from 34 repositories.
With the same final target and checks, pooled completion rose from 40.3% with all requirements up front to
51.6% with progressive requests and 64.1% with added corrective feedback. Adding or clarifying a requirement
is different from reporting a failure against one already stated. The workflows also offered different chances
to work. Automated feedback does not isolate the value of human intervention, justify withholding known facts
or guarantee recovery from regressions.

[Echoes of AI](https://arxiv.org/abs/2507.00788) tested a different horizon. In a two-phase study with
151 participants, others subsequently evolved a Java application without assistance. Initial speed gains did
not translate into a statistically detectable difference in follow-on time or code quality attributable to
prior AI use. That is neither proof of equivalence nor a prediction about years of parallel change. Can the
next contributor understand the design, safely evolve it and keep the architecture coherent? That question
survives a green build.

### How much machinery helps?

Encoding every good practice might improve consistency but constrain better models and accumulate obsolete
process. Trusting model capability alone leaves its application uncertain. [DORA's small-batch guidance](https://dora.dev/capabilities/working-in-small-batches/)
motivates shorter feedback loops, not a universal ticket size. [Google's unit testing chapter](https://abseil.io/resources/swe-book/html/ch12.html)
favors behavior-focused tests; narrow checks cannot by themselves cover the user journey.
[Anthropic's evaluation guidance](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
distinguishes the trace of an attempt from its outcome. [OpenAI's engineering account](https://openai.com/index/harness-engineering/)
illustrates investing in the environment agents work in. These practice references and the
[AI Hero skills catalog](https://www.aihero.dev/skills) offer alternatives to consider, not comparative
evidence that a particular SPLICE policy prevents regressions.

Would brief, removable guidance about outcomes and when to intervene outperform existing repository tools
and instructions alone? Should a skill be optional or required? What happens if a dependency is missing?
Would extension points justify their maintenance cost? Compare missed regressions with false blocks, delay,
human effort and cost as models change. A practice can stop earning its place. Domain choices remain with
the project. The exact division among people, Assistant, Lead, repository and model, including the remit of
[#333](https://github.com/agdelarue/splice/issues/333), was not resolved by #335.

## What changed and what could still be learned

The [first revision](https://github.com/agdelarue/splice/pull/337) captured the principles and recurring
activities. The remaining criticism was about prominence: leading with delivery machinery still suggested
that discovery was an add-on. Even a rule that demanded evidence only from deliveries would discount the
value of deciding not to build. The [refinement](https://github.com/agdelarue/splice/pull/339) put purpose,
flow and approach before factory design, retained safeguards and admitted evidence from discovery, decisions,
delivery and use. Whether introductions and presentations convey that same priority is a separate question.

This ordering matters for evaluating future proposals. The constitution asks whether a shared capability
improves productivity or quality without undermining the other. It makes collaboration continuous and
delegation bounded. A contract formalizes a commitment, not every activity; understanding alone does not
authorize starting work, spending, publishing or accepting it. That distinction grants no new operational
powers to research, investigate, delegate or monitor without contracts.

One path considered was to design those capabilities and the whole assurance system first. Another was to
realign the factory with mostly existing constructs, try the lightest way to preserve emerging understanding,
then use successive released improvements to develop SPLICE itself. The scope change let principles stand
without claiming the engineering questions were answered. It did not authorize that sequence. A revealing
test for any future approach is whether someone could return to a regression question, see why it became
a question about purpose, recover the credible alternatives and continue exploring without mistaking any
of them for approved work.

## Further leads and citation limits

These additional pointers surfaced alongside the argument. They are **leads, not evidence for the conclusions**.
Titles and abstracts suggest questions; no comprehensive appraisal or replication is implied.

- **Representing goals:** [software team objectives](https://www.microsoft.com/en-us/research/publication/objectives-and-key-results-in-software-teams-challenges-opportunities-and-impact-on-development/),
  [interactive goal construction](https://2025.refsq.org/details/refsq-2025-research-papers/9/An-Interactive-Tool-for-Goal-Model-Construction-using-a-Knowledge-Graph),
  [extraction limits](https://arxiv.org/abs/2604.22207), [collaborative elicitation](https://arxiv.org/abs/2606.24060)
  and Torres's [opportunity trees](https://www.producttalk.org/opportunity-solution-trees/) and
  [AI-assisted mapping](https://www.producttalk.org/ai-opportunity-solution-trees/) suggest comparing
  alignment work with the convenience of generating a diagram.
- **Exploration and control:** [OnGoal](https://arxiv.org/abs/2508.21061),
  [semantic guidance](https://arxiv.org/abs/2601.19171), [Surprise2Refine](https://arxiv.org/abs/2608.12605)
  and [deferred commitment](https://arxiv.org/abs/2612.33296) suggest ways to expose provisional choices.
  [Shared consensus](https://arxiv.org/abs/2604.17883), [developer intent](https://arxiv.org/abs/2612.14807)
  and [language in handoffs](https://arxiv.org/abs/2612.40097) raise the question of what survives transfer.
- **What to measure:** [Ambig-SWE](https://arxiv.org/abs/2502.13069), [Asuka-Bench](https://arxiv.org/abs/2606.05920),
  [SpecBench](https://arxiv.org/abs/2606.20585), [SWE-Together](https://arxiv.org/abs/2606.29957),
  [SpecFirst](https://arxiv.org/abs/2607.27167) and [miscommunication](https://arxiv.org/abs/2609.38604)
  point to different treatments of missing or changing information. Compare [plan following](https://arxiv.org/abs/2604.12147),
  [observed autonomy](https://www.anthropic.com/research/measuring-agent-autonomy),
  [benchmark integrity](https://arxiv.org/abs/2610.24206) and [long-term evaluation](https://arxiv.org/abs/2608.08043):
  compliance, permission, a reliable score and enduring benefit are distinct questions.
- **Unverified:** the [INSEAD hierarchy page](https://www.insead.edu/faculty-research/publications/journal-articles/goal-hierarchies-understanding-sub-goal-and-primary),
  [Springer item](https://link.springer.com/article/10.1007/s00766-026-00461-0),
  [MDPI item](https://www.mdpi.com/2673-2688/7/12/508), [conference entry](https://programs.sigchi.org/chi/2026/program/content/230243)
  and [AI Hero shaping link](https://www.aihero.dev/shaping-we1mv) did not yield usable content at those
  addresses during this check. The older AI Hero paths for product requirements and issues redirected to
  the spec and ticket pages above; they are not independent corroboration.

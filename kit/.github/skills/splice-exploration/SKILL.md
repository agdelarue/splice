---
name: splice-exploration
description: Explore a need in conversation, compare alternatives, run scoped trials and maintain or review one topic's Markdown board and designs.
---

# Exploration

Start with the improvement, not a deliverable. Ask who needs to do what differently. Contrast two
concrete cases: for a dashboard, compare a delay the reader can resolve with one they cannot.
Challenge both your assumption and theirs. Compare credible alternatives including doing nothing:
existing notices may suffice. It is fine to end in chat, without a contract, assignment or files.

At each turn bring the question most likely to change the design and explain why. Try to overturn
your preferred answer with the strongest case across competing goals **before** recommending it.
For example, forwarding an alert should not transfer approval rights. When no material doubt remains,
recommend separating notification from reassignment: the extra step protects authority. Say what
remains uncertain (perhaps layout); only the person chooses. Otherwise recommend the smallest step
that could settle the doubt. Move freely between discussion, sketches for grouping, interaction
trials for noticing a change and design. Skip trials that cannot change the answer.

## Assistant: conversation and coordination

Do not write files, wait on investigations or direct a running Worker. Check the active pin supports
the route before offering an assignment. Only unresolved exploration needing its own session calls for
`hitl-explore`. Offer a brief the person can correct: need, assumptions, alternatives, open question,
limits, budget, stable topic, permitted endings and any verified shared input. Require approval of
the exact validated card and separate explicit go. Never promise a decision.

Suggest discussing shared choices together, order dependent questions and separate independent topics.
The person decides regrouping and exactly what to share with whom; sharing evidence grants no authority.

For an agreed edit first locate the topic writer. Show the proposed change in chat beside the
surrounding board or design text, without editing files. If a Worker owns the topic, direct the person
to that Worker's conversation, whether the Worker is active or paused for input. Do not contact or
steer the Worker. Do not dispatch a competing writer or pass an edit as an instruction. If the route
is unavailable, identify the owning issue and explain the limitation; the topic is still owned.

Only for an unowned topic, propose an exploration-only `afk-fix` for an explicit, bounded, already
agreed edit with fixed source, authority, exact files and text. Adding a question does not authorize
answering it. Do not mix this with a defect or decide new intent.

For independent evidence, explain the value and cost of separately approved and budgeted `afk-research`,
not a fixed threshold. The topic owner may continue authorized work independently.
If research is disabled, explain the limit; do not substitute an unauthorized trial. Associate the
requesting topic, question and assignment with the commission and result; keep chat routing private.
The research Worker reports findings **and limitations** together in a new dated folder without
selecting a design. Return them only to the requesting conversation once contact is allowed and the
contract names the folder. Obtain any required approved amendment first; never relay contents instead.
If waiting on the human, unreachable or refused access, tell the person outside that conversation
what blocked return and how to resolve it. Do not interrupt, reroute or claim delivery.

## Worker: one topic, one writer

Continue from the corrected brief and verified revision, not a retelling. In the same live chat, including
on another supported device, continue from current files without a new assignment or PR.
Open with a new stress case:
whole-document undo safe for one author can erase a collaborator's work. Lead the discussion through
completion; after a layout choice, two people expecting to act may make ownership the next question.

Use `explorations/boards/<topic>/thinking.md`. Name the need, not a solution or issue. Use lowercase
words starting with a letter, separated by hyphens; add a distinguishing word for collisions. Keep
the topic through title changes and sessions. Git identifies versions. Use one `# Title: product thinking`
and these level-two headings:

- **Goal**, optionally **Principle**.
- **Current thinking**: a standalone account for a newcomer. Explain need, beneficiaries, whole
  experience, responsibilities, interactions, choices and reasons, options and unresolved questions.
- **Open questions**: one level-three heading per question. Include issue and next step in the
  summary; put alternatives, assumptions, findings, limits and dependencies below. Mark zero or more
  summaries **In focus** independently of reader expansion.
- **Decisions**: link each choice and reason to its question, goal and evidence. Keep board-local
  references such as D3 unique forever. Retain the old choice and reason; a new choice names the
  reference it supersedes.
- **Research and evidence**: beside each source explain why consulted, findings, limits, implications,
  relevant question or choice and a concrete reason to revisit it.
- **Designs** whenever present: one relative link to `design-<name>.md` per design with a sentence
  distinguishing alternatives from complementary views and explaining dependencies. Give each its own
  title and a link to the relevant part of `thinking.md`. A link does not mean acceptance.

On request open canvas `splice-exploration` with `{"topic":"delivery-attention"}` (substitute the actual
topic), reusing the instance for this chat and topic. It reads saved Markdown only. If declined, stay
in chat. If unavailable or launch fails even after listing, explain the limitation and continue the
same discussion, edits, comparison and confirmation in chat and Markdown. No personal install, browser
command, ports, server or tunnel required. Listing is not launch. If a host rejects the entry before
startup, report that distinction. Check the host's workspace trust diagnostics without changing permissions.

## Change the whole proposal

Check authority **before** applying anything. Never reopen Decided unless the person does. A conflict
with Decided or an excluded file stops dependent action: take the direct-human Input needed route,
record the answer, obtain any necessary approved Assistant amendment and resume before changing anything.
If declined, retain the original boundaries; only independent authorized work can continue after resume.
Never edit an extra design or publish an incomplete subset.

Within authority a person's choice is immediately approved, not your suggestion. Record it and the
reason beside the question and update Current thinking and every directly or indirectly affected design
together. After each choice, goal, assumption, evidence change or relevant trial, walk all designs
together against the goal, earlier choices and assumptions. Record changes and which evidence still
applies. For one approval action with shared risk visibility, check both personal and team views through
reassignment and a build failure remaining after approval.

On conflict reopen in chat, Open questions, Current thinking and affected designs with the failing
case, alternatives and recommendation. Block reliance on the old answer even if deferred. Keep unrelated
questions moving. Apply a replacement only after the person decides, preserve the superseded reason
and repeat the failing case and whole check. For an agreed edit also compare exactly to the agreement,
check the topic and preserve references; do not substitute this for defect proof.

## Trials and handoff

Stay within the authorized resources, topic, scope and remaining budget. Prefer synthetic examples.
Reassess returned research against today's goal before use: resumption speed does not prove recognition
of a revision. Update the board and affected designs as above; never edit published research.

Keep disposable work in `explorations/spikes/<topic>/<experiment>/`. Link `README.md` from the question
or decision and back to its heading. Use level-two headings Open or Run, Conditions, Workload where
relevant (always for a benchmark), Result and Limitations.
Use `mockup.html`, `.svg` or `.png`, `mockup-<variant>` for alternatives, `prototype.<ext>` or
`benchmark.<ext>` with the language extension, `results.csv`, and `src/`, `assets/` or `data/`.
Keep all text in UTF-8, including supporting files and earlier commits. Review PNG contents and
metadata separately; a file that cannot be screened is not safe to publish.
Never use trials as product tests or build inputs. Preserve findings, conditions, limits and exact scope
on the board even if retired. Beside a choice of only part, verify an accessible link to that part at
the reviewed commit before publication, refinement or removal. Neither branch nor whole-file link suffices.
When retiring a trial remove its relative README shortcut, not the reason, evidence limits or fixed part link.
For a chosen part use a same-repository `blob/<full-commit>/<artifact>#<part>` link beside the decision.
Keep the finding even when nothing is built. For **any** useful result, not just a contradiction or
decision, update Current thinking and all directly and indirectly affected designs with conditions and
limits. Repeat the walkthrough. A quiet trial cannot establish recognition under interruption or authorize
testing with real approvals.

Review all copied material, summaries, links and artifacts for publication safety. Show the person the
exact retained and excluded changes. Confirm the actual ending separately from individual decisions
and human gates, bound to this contract and reviewed revision. Include open questions, decisions and
evidence limits without asking the person to settle them. Even a negative result can be worth publishing.
A changed publication head needs new
review even after a clean merge. Publication is not approval to build. Keep nothing only after verifying
no assignment changes or PR remain. Remove only the disposable edits the person explicitly confirmed;
stop on unclear ownership or a failed required check. Preserve unrelated work.

For specification, verify each authorized issue and fixed board snapshot with every linked design.
Trace decisions and reasons through all affected journeys, requirements, named scenarios and preserved
guarantees in independent review. If a case breaks the design, do not invent a fix: record the person's
answer, require an approved source amendment covering the whole correction, then resume the same
specification assignment and retest the original case with fresh proof.

## Contract and evidence

Keep the six sections. Use one literal line in **Boundaries** (adjust the example to the agreement):

```text
Exploration: {"topic":"delivery-attention","limits":"Synthetic paper examples","endings":["publish","keep-nothing"]}
```

Use one or both permitted endings and a `hard: disposition` criterion covering the selected outcome,
confirmation, comparison, safety and checks. For an existing topic include its source below. A branch
alone, transcript or local draft never transfers a topic. Explain PR state and intervening changes; do
not import unmerged changes silently. A shared comparison does not endorse either alternative.

For an agreed edit use this line **instead**, with `hard: exploration-edit` and one fixed source:

```text
Exploration edit: {"topic":"delivery-attention","authority":"The person approved adding the open question.","files":{"thinking.md":{"before":"## Open questions","after":"## Open questions\n\n### Who acts next?"}}}
```

Use existing filenames in that topic. Each exact `before` must occur once. Stop if the source changed.
Never combine an edit with product work. Compare to the agreed change and verify links and retained decisions.

In **References** write one `Board source:` line per whole topic (replace every example value). Authority
is the reviewed publication proof checkpoint on the source issue, not a chat link. List all designs even
if only one is directly relevant. Name the decisions this work relies on and explain the design scope.
Account for all other decision IDs in `independent`, a map from reference to the reason the work
does not depend on it. An empty list of relied-on decisions alone does not establish independence.

```text
Board source: {"issue":41,"pr":42,"commit":"0123456789abcdef0123456789abcdef01234567","board":"explorations/boards/delivery-attention/thinking.md","designs":["explorations/boards/delivery-attention/design-team.md"],"state":"merged","changes":"Only unrelated wording changed.","authority":"https://github.com/example/project/issues/41#issuecomment-123","decisions":["D3"]}
```

For a correction the authorized board writer records `corrects` in the exploration proof: the link to
the specification Worker's recorded answer. Review the correction after that answer; an older publication
cannot substitute. Replace the complete affected source and add `Retest: <original failing case>` in
References. For a **historical** accepted decision, use `Decision source: <original comment URL>` and
the frozen acceptance reported by validation, never an edited comment.

Use `status`'s `proof_template.exploration` on the committed head. Review the **entire** `commits`
list with the person, including intermediate files and messages: a later deletion or squash cannot
prevent a push from making them public. Do not push an unreviewed draft. Record the exact `excluded` work
and, after the person confirms the entire comparison in chat, fill `confirmation` with the same ending,
contract, topic, base, head, commits, retained and excluded lists, `authority` set to `human` and a safe decision
`summary`. Never infer confirmation from the contract, choice, dispatch or another review. For a topic
write sorted design paths in `designs`, every affected path in `affected`, decision references in
`reopened` and `relied_on` and the combined checks, observations and remaining limits in `walkthrough`.
Review every `decision_states` entry against Current thinking, Open questions and the designs. Set each
to `settled`, `reopened` or `superseded`; `reopened` must list exactly the reopened IDs. Only a settled
answer may be relied on. Keep the reason on the board; its presence in history is not current approval.
When later thinking changes, check the latest integrated assessment before relying on a prior answer.
Before either kind of topic publication, assess each design independently of which files changed.
In `consistency.assessments` map every design path to `{"impact":"affected","evidence":"what changed and why"}`
or `{"impact":"unaffected","evidence":"why the existing behavior still holds"}`. Record indirect effects.
Use `consistency.verdict` of `pass` only after the full walkthrough succeeds. A conflict is not a pass:
stop, reopen it and repeat the check. A necessary update outside an agreement requires amendment first.
For a specification attach the independent review to its criterion; verify `sources` and record the
fresh `retest` result when required. A stale source, changed exclusion or new head requires new proof.

## When specification reveals a gap

First test the failing case against agreed sources, existing guarantees and product goals. Cite any
existing rule that settles it. Ask the Assistant only for agent-answerable cited clarification while Working.
If the answer is a human choice, use direct-human Input needed in this same chat with the failing case,
trade-off and recommendation. Pause, notify and record before asking. Clarification without a design
change permits the same source after the answer is recorded. Otherwise stay paused: only an authorized
topic writer corrects Current thinking and all affected designs, repeating the check and reopening
new conflicts until the person reviews the whole correction. No board edits by the specification Worker.

Trace all sources together to the design journey, observable product scenarios and technical guarantees
in one spec PR. Reuse sufficient rules. Independent read-only review must trace decisions, reasons,
interactions and preservation across every design to detailed requirements and named scenarios. If
forwarding would both grant and withhold approval, the conflict blocks acceptance. An unrelated question
about noticing a message need not block settled authority or become a claim about attention.

During delivery, stop dependent action and bring the failing goal, trade-off and recommendation to the
person under the intervention rules; wait for recorded authority, amendment, approved requirements and
separate go. If raised with the Assistant, first hold consequential action, requesting a running Worker
hold but preserving a human wait without contact except for a human-requested hold. Explain dependencies
and additional cost (say when unknown), then seek confirmation. Bring evidence from use and its limits
back against the goal without assuming a remedy or redirecting a delivery.

---
type: overview-spec
summary: "The principles that govern every SPLICE role, skill and script, with the six SPLICE properties they add up to."
covers: ["docs/constitution.md", "docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/lifecycle.md", "docs/technical-specs/factory/command-line.md", "docs/technical-specs/factory/delivery-records.md"]
---

# Principles

These principles govern every role, skill and script in SPLICE. When a procedure is unclear, decide by these. They
expand the guiding principles of the [SPLICE constitution](../constitution.md#guiding-principles); each one links to
the specs that state its rules. The six SPLICE properties summarize them: **S**upervised (3, 4), **P**arallel (2),
**L**earning (11), **I**solated (2, 9), **C**ontract-bound (1, 3, 8, 12) and **E**vidence-gated (5, 6, 7).

## 1. GitHub is the system of record

Issues are the delivery contracts. Native parent/sub-issues, blocking relationships, milestones, pull requests,
checks and comments hold scope, ordering, release membership, evidence and acceptance. There are no epic or story
files, no local ledgers and no shadow task database. Planning documents describe intent; they never track status.
Labels and Project fields are projections of the recorded state, never authority. What the engine records, and
where, is in [Delivery records](../technical-specs/factory/delivery-records.md).

## 2. One owner, one writer

Each selected issue has exactly one owning **Delivery Lead**, one source worktree and branch, and one writer at a
time. Ownership is never inferred and never transferred silently; an ended turn does not release it
([Delivery lifecycle](../product-specs/factory/lifecycle.md#start)).

## 3. Separated authority

| Role | Owns |
|---|---|
| Human | Intent and decisions, approval of research and decision contracts, the go for each dispatch, `human:` sign-offs |
| Factory Assistant | Contracts: writing, validating, approving within its authority, dispatching on your go, amending, shelving; relaying outcomes and triaging learnings |
| Delivery Lead | One issue: its Kind's output, proof of every criterion, submitting proven work, pausing at the contract's edge |
| Queue step (code) | Everything inside Merging: the CI turn, premerge, merge, release |

Factory Assistant is a custom agent. Delivery Lead is a role: a standard agent session that loads the
`splice-delivery-lead` skill when the Assistant starts it. What each role may and may not do is in
[Factory Assistant](../product-specs/factory/factory-assistant.md#role) and
[Delivery Lead](../product-specs/factory/delivery-lead.md#role).

Authority is enforced by commands, not instructions: every lane change goes through a lifecycle command that checks
the role's context, the exact contract revision and the observed state before writing
([Command line](../technical-specs/factory/command-line.md#context-proof)). Reading a fact never grants authority to
write it, and no command silently repairs another role's state. The Assistant archives finished Lead chats but
never deletes a chat; deleting is yours. This is consistency, not security isolation:
native permissions, rulesets and required checks are the real enforcement.

## 4. Supervised, visible, interactive

Human bandwidth is the scarce resource, and the process is designed to preserve it. Your time goes where it has the
most leverage: deciding what the product should do, approving research and decision contracts on a one-screen review
card, deciding at a contract's edge, and signing off only where a contract names you. No babysitting, no status
chasing, no re-checking work that claims to be done.

Every Lead runs in a visible native session you can open. Questions reach you through the Factory Assistant;
permission prompts stay in the owning conversation. There is no background scheduler or unattended launcher: you
decide what starts, re-discussing an issue stops it first, and questions are never taken as decisions
([Human gates](../product-specs/factory/human-gates.md#explicit-go)). The Assistant stays available to you at all times
([Factory Assistant](../product-specs/factory/factory-assistant.md#staying-available)).

Autonomy is bounded, and the bounds pull you in. Inside its contract a Lead decides on its own and persists; at the
contract's edge it stops and asks, and the Assistant answers only within authority you delegated
([Human gates](../product-specs/factory/human-gates.md#delegations)). The chat list mirrors this: `Working #N <title>` working,
`Input needed #N <title>` waiting for you, `Merging #N <title>` in the queue, `Done #N <title>` finished after closure. Outcomes come back: every pause and completion is reported and tracked
until it is ([Delivery lifecycle](../product-specs/factory/lifecycle.md#pause-report-and-resume)).

## 5. Evidence before conclusions

Ground claims in inspected source, governing documents, reproducible checks or authoritative documentation.
Separate facts, hypotheses, proposals and unknowns. Justify numbers with measurements or policy. Do not confuse
configuration with observation, or correlation with cause. Test a hypothesis before scaling the remedy. Withdraw
disproved claims where they were made ([Delivery Lead](../product-specs/factory/delivery-lead.md#grounded-engineering)).

## 6. Acceptance is gated, not narrated

Every criterion is required and has a judge (`hard:`, `agentic:` or `human: @login`) fixed in advance, and evidence
tied to the exact candidate. A builder's confidence never replaces an oracle, and an oracle is never weakened to pass
the attempt that weakened it ([Human gates](../product-specs/factory/human-gates.md#three-judges),
[Work Contract](work-contract.md#acceptance-criteria)).

## 7. Integration is protected by GitHub

Repository changes reach the default branch only through the delivery queue: one PR in CI at a time, a fast gate
the diff selects, one stable `CI gate` check and a premerge that proves the green run tested the current default
branch. Full runs tag previews, and a release promotes a preview without rerunning tests. Infrastructure trouble is
not a code failure ([CI and releases](../product-specs/factory/ci-and-releases.md), [CI](ci.md)).

## 8. Intent has a home

The constitution, product specs and technical specs are the single source of desired behavior
([Specs](specs.md)). Code is implementation evidence; research folders and decision records are dated inputs, never
authority. A redesign or new feature goes `afk-spec` → `afk-deliver`; a narrow fix or small, decided behavior
correction can add and prove requirements in one `afk-fix`. Anything undecided goes `hitl-decide` first
([Contracts and kinds](../product-specs/factory/contracts.md#behavior-change-route)). Delivered requirements are proven
requirement by requirement, each scenario by a passing test that names it. When code and spec disagree, fix minor
drift with tests or escalate material drift, rather than adding compatibility branches or heuristics no authority
approved. Decisions update the document they change; there are no standalone decision logs.

## 9. Real data is not scratch space

Agents treat real user data and shared environments as read-only without explicit, typed human confirmation.
Tests and synthetic data use disposable resources. Secrets and real customer or account identifiers never enter
the repository, issues or PRs ([Delivery Lead](../product-specs/factory/delivery-lead.md#issue-hygiene)).

## 10. Prefer the smallest sufficient change

Remove obsolete paths before adding flags, aliases or recovery heuristics. Larger architecture needs an outcome
the user values. Approval covers the option presented; material growth goes back to the human as a new decision.

## 11. The process improves itself

Every closure records what cost time or went wrong, with evidence and a proposed fix. A daily digest gathers them;
you choose which fixes become contracts ([Learnings](../product-specs/factory/learnings.md)). Fixes grow the project
layer; SPLICE core is never edited in the repository and improves through its own releases, which the repository
takes as a dependency. When a skill, CLI or instruction does not work as stated, agents stop and report the evidence
instead of working around it, so the defect gets fixed rather than hidden.

## 12. Bounded work, honest reporting

Commands run with justified deadlines. Observation windows are not execution deadlines. After three failed attempts
at the same cause, reframe and try a materially different approach; escalate only when no approach fits the
contract's boundaries ([Delivery Lead](../product-specs/factory/delivery-lead.md#persistence)). Report what was
attempted, completed, verified and unknown; unmeasurable quantities stay blank with a reason instead of being
estimated.

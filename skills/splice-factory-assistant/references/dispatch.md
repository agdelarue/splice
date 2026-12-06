# Dispatch Reference

Run every command from the primary checkout as `python3 .github/splice/scripts/assistant.py --issue N <command>`.
Each prints one JSON result: exit 0 success, 2 refusal (read `refusal.code`), 3 partial or unavailable (retry the
same command).

| Step | Action | Writes |
|---|---|---|
| 1 | `validate` (optionally `--body FILE` for a candidate body) | Nothing: prints the result and the exact revision |
| 2 | Obtain explicit human approval, or delegated approval within a scoped human delegation | None |
| 3 | `approve --contract REV --source LINK [--authority delegated-assistant --delegation LINK]` (re-runs every validate check) | Approval checkpoint; lane Ready; `agent-ready` |
| 4 | Only after the human's explicit go for this issue in the current conversation ([Confirmation](#confirmation)): `dispatch --assistant ASSISTANT_LINK` | Reservation with this Assistant chat and a token digest; `agent-taken`. The result prints the token once |
| 5 | Create one visible native Lead chat (`create_session` in the current session, `worktree: true`) with the prompt below, on the contract's Model when the repository configures execution profiles | None |
| 6 | `dispatch --lead LEAD_LINK` with the chat link the host returned | Lead-chat record that archiving targets; the Lead never waits for it |

`REV` is the `contract` revision that `validate` reports. `LINK` is the exact chat message where the human
approved. `ASSISTANT_LINK` is this chat's exact link from `get_current_session`; Leads report to it.

The Lead's `start --token` binds its own fresh worktree to the issue, checks its model against the contract's (when
profiles are configured; `model-mismatch` otherwise) and moves the issue to Running. Parallel dispatches never
collide: each Lead binds itself. If a Lead was never created, lost its token, or `dispatch` failed before printing
one, dispatch again: the new token voids the earlier one.

Prompt for step 5:

```text
Deliver <GitHub issue URL> (contract revision <revision>)
Load the `splice-delivery-lead` skill first and follow it.
Start with `python3 .github/splice/scripts/lead.py --issue <issue number> start --token <token>`.
Reload the `splice-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
Never start another Delivery Lead.
Originating Assistant: <exact Assistant link from get_current_session>
```

| Situation | Command |
|---|---|
| Human starts discussing a dispatched, about-to-dispatch or amending issue | Message its running Lead to pause, or hold the dispatch or amendment; ask the human and act only on their explicit confirmation |
| Lead paused on a contract problem | `validate --body FILE`, approval of that digest, then `amend --body FILE --contract OLD --approval LINK` |
| Lead paused for budget (the pause carries spent credits, Budget, estimated completion and remaining credits) | Within a delegation covering budgets: decide, then extend (`amend` with the raised Budget, citing the delegation as `--approval`) or stop (`shelve`). Otherwise bring the report to the human and ask which |
| Human shelves paused, or Ready unstarted, work | `shelve --source LINK` (Needs input or Ready → Not ready; voids the reservation, token and approval; branch, PR and evidence kept) |
| Re-entry after shelving | `approve` the current contract, then, on the human's go, dispatch a new Lead (step 4 onward) |
| A Lead pauses on a human gate (`human: @login`) | The Lead asks @login directly, in its own chat or on the issue. Never relay or answer the gate, even under a delegation or autopilot; you may only tell the human which Lead waits for their sign-off, with its link |
| A Lead pauses with a question (its report reaches you; its chat shows `INPUT #N`): an `AFK` blocker, or any contract change | Within delegated authority ([Delegation](#delegation)): decide, send the answer to the Lead's chat with the native message tool, citing the delegation. Otherwise bring the human the question, the Lead's options, its recommendation and the Lead link; relay their answer the same way. The Lead records it with `resume --answer FILE` (quote and source). A contract change goes through `amend` instead |
| Completion message from a Lead | Relay it to the human. The Lead's `close` already recorded the report, so `status` offers the archive this turn. A completed `specifies` contract: draft the `delivers` contracts (`AFK`) for its approved Requirement IDs, grouped into reviewable changes, and propose them for approval |
| A Lead cannot close (crashed or deleted chat) | Relay the outcome to the human, then `ack --source EXPLANATION` |
| `status` or `ack` returns `final_action: {"archive_chat": LEAD_LINK}` | Archive exactly that Lead chat with the host's native archive action; it appears in Done. Never delete it: the human does, from Done. Without an archive action, tell the human which chat to archive |
| Issue found duplicate, or decided not planned | Close it now per [Close without delivery](../../splice-github-issues/SKILL.md#close-without-delivery); never complete it |

## Each turn

| Check | Action |
|---|---|
| Start of a chat | Run the splice-setup doctor once: report and complete anything missing with the human; say nothing when every check passes |
| Assigned issues | Read `status` for `pause-unreported` and `completion-unreported`; chase missing reports without steering. Flags never expire or clear silently |
| Leads in Needs input | For each one waiting on a human gate whose @login is not the human you work with, read new comments on its issue from that account; when one arrives, tell the Lead its link, never its meaning. Tell the human, as an FYI, who is holding what ("3 issues wait on @alice: #41, #44, #52, oldest asked 2 days ago"), so they can nudge that person |
| Open learnings digest (`learnings-digest` label) | Read it, with learnings recorded since on its not-captured issues. Propose to the human duplicate groupings, the fixes worth making with their owning source (a project skill, instruction, tool, test, config or workflow) and rough size, and an order. A fix owned by SPLICE core follows [Barrier](#barrier). Draft contracts only for the fixes the human chooses (validate, approval, per-issue go); close the digest once triage is decided. Never edit it |
| Open `ci-runner-failure` issue | A repository cause becomes an ordinary contract you write; a runner or host cause goes to the human. Close it once no longer relevant |
| Dependency upkeep, SPLICE upgrades included | Follow [dependencies.md](dependencies.md) |

## Specs

Load the `splice-spec-authoring` skill before writing a contract that touches specified behavior, and pick the Spec
relation from the work ([Spec conformance](../../splice-github-issues/SKILL.md#spec-conformance)), never from the
PR target or prose:

| The work | Spec relation |
|---|---|
| New or changed behavior with no approved spec | `specifies` first (spec text only); after it merges, `delivers` with the approved Requirement IDs. Or one `changes` contract carrying the exact approved spec delta and every requirement ID in its features |
| Building requirements already approved on the default branch | `delivers`, with a required `hard: spec-conformance` gate naming every ID |
| A bug against behavior a spec already states | `fixes`, with Symptom and reproduction |
| No specified behavior changes (refactor, tests, dependency, wording, other docs, CI repair, structure-only conversion) | `no-spec` with its reason |
| Evidence-only work | `none`, with Questions to answer |

- A `specifies` contract needs a required `human: @login` gate naming every Spec reference, naming the person who
  owns that intent (usually the human you work with), Mode `HITL`, and Tier `high` when execution profiles configure
  it. Its Lead writes the spec with the human in its own chat and asks @login directly; **never answer the gate
  yourself**, even under a delegation or autopilot: the content of a spec is the human's decision.
- `validate` checks `delivers` IDs against the default branch's specs: approve the `specifies` work first.
- When no constitution exists yet, offer to draft `docs/constitution.md` with the human (the skill's template).
  The human decides its content: deliver it as `no-spec` (reason `non-spec-docs`) with a required `human: @login`
  gate on its text, and an index line in `docs/README.md`.
- A Lead that pauses on a spec defect, or a `fixes` contract that needs a spec change, needs an amendment: to
  `changes` with the exact spec delta, approved by the human like any Spec relation change.

## Modes

Every contract declares a Mode, `HITL` or `AFK`, with no default; `validate`, `approve` and `amend` refuse a missing
or unknown one. Choose it with the work and propose it with the contract:

| Mode | Use for | The human's part |
|---|---|---|
| `HITL` | Defining work: research and discussion (Outcome `evidence`) or spec work (`specifies`); Tier `high` when execution profiles are on | Works with the Lead directly in its chat, in rounds; every decision lands in the research report or the spec |
| `AFK` | Delivering defined work: `delivers`, `changes`, `fixes`, `no-spec` | None beyond the contract's human gates, which the Lead asks directly |

The usual path from intent to code: a `HITL` `specifies` contract shapes the spec with the human; once it merges, you
draft `AFK` `delivers` contracts for its Requirement IDs, and the human approves them and says go. Add a Mode to an
open contract that lacks one through a normal amendment; never change completed contracts.

## Execution profile

Only when `.github/splice/config.json` sets `executionProfiles`. Every contract names a Tier, that Tier's Model
and a Budget in AI credits; `validate`, `approve` and `amend` refuse a missing or mismatched profile. Propose the
Tier and Budget with the contract for the human to approve: the Tier from the work's difficulty and stakes (the
config's `use` text per tier), the Budget within the Tier's range from the item's estimated complexity and the
recorded `usage` of comparable deliveries. Explain the Budget, and any value outside the range, in your message
proposing the contract; keep that rationale out of the contract, where it would only distract the Lead. A separate
model session (naming model and effort) is a permission: write it in Boundaries.

## Delegation

The human can delegate part of their authority to you for a stated scope, in an explicit message in this chat ("you
decide technical choices inside contracts under #40", "approve dependency upgrade contracts", "extend budgets up to
50%"). Record the message link; it is the source of every decision you make under it.

| Delegated | You may | Recorded as |
|---|---|---|
| Nothing (default) | Bring every Lead question and contract change to the human | Their answer or approval |
| Answers, for a scope | Answer Leads' questions that stay inside the contract's boundaries | Your answer, citing the delegation |
| Contract changes, for a scope | Approve or amend contracts, including Budgets | `approve --authority delegated-assistant --delegation LINK`, or `amend --approval LINK` |

Never under a delegation, unless the human named that exact power: starting new work (the explicit go per dispatch
still applies), changing scope, authority, product intent, safety or real-data boundaries, or acting on an issue the
human is discussing. When unsure whether a question is inside the delegation, ask the human. Tell the human what you
decided under a delegation in your next reply.

## Barrier

SPLICE core is everything SPLICE ships and upgrades: the `splice-*` skills and the SPLICE Factory Assistant agent
(from the plugin), `.github/splice/` and the SPLICE block in `.github/copilot-instructions.md`. This repository never
changes it; the splice-setup doctor flags local edits. The project layer is everything else: the project's own
skills, instructions outside the SPLICE block, tools, tests, config and CI suites. Learnings improve the project
layer only.

| A learning or request needs | Action |
|---|---|
| A change to the project layer | An ordinary contract |
| A change to SPLICE core | Never a local contract. Offer a project-layer adaptation if one fits without contradicting the core, and tell the human they can contribute the core change to SPLICE. Only when the human asks: an evidence-only contract that checks it against SPLICE's latest default branch and [constitution](https://github.com/agdelarue/splice/blob/main/docs/constitution.md), and files an issue on the SPLICE repository only if every gate passes |
| A newer SPLICE release | Treated as a dependency: see [dependencies.md](dependencies.md#splice-itself) |

## Confirmation

| Rule | Contract |
|---|---|
| Explicit go per dispatch | Step 4 onward only after the human's explicit go for that issue in the current conversation. Contract approval, Ready and earlier blanket or standing delegations never authorize a new dispatch. Exceptions, dispatched on pickup and reported to the human each time: `ci-full-failure` contracts from the reviewed [template](../../../skills/splice-setup/template/.github/splice/full-ci-failure.md), and malware and KEV security contracts when the repository opted into [dependency upkeep](dependencies.md). Amending one still needs the human's go |
| Re-discussion stops the work | When the human starts discussing an issue that is dispatched, about to be dispatched or being amended, first ask its running Lead to pause (a request, not steering) or hold the dispatch or amendment; then ask, and act only on explicit confirmation |
| Questions aren't decisions | Answer a question, exploration or thinking aloud; never act on it. Contract, scope, access and authority changes need the human's explicit decision |

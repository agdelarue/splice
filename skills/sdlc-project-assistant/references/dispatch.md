# Dispatch Reference

Run every command from the primary checkout as `python3 .github/agentic-sdlc/scripts/assistant.py --issue N <command>`.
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
Load the `sdlc-delivery-lead` skill first and follow it.
Start with `python3 .github/agentic-sdlc/scripts/lead.py --issue <issue number> start --token <token>`.
Reload the `sdlc-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
Never start another Delivery Lead.
Originating Assistant: <exact Assistant link from get_current_session>
```

| Situation | Command |
|---|---|
| Human starts discussing a dispatched, about-to-dispatch or amending issue | Message its running Lead to pause, or hold the dispatch or amendment; ask the human and act only on their explicit confirmation |
| Lead paused on a contract problem | `validate --body FILE`, approval of that digest, then `amend --body FILE --contract OLD --approval LINK` |
| Lead paused for budget (the pause carries spent credits, Budget, estimated completion and remaining credits) | Bring the report to the human and ask whether to extend the Budget (`amend` with the raised Budget) or stop (`shelve`). Only when the human has explicitly put you in charge of such calls, decide yourself and record that decision as the approval source |
| Human shelves paused, or Ready unstarted, work | `shelve --source LINK` (Needs input or Ready → Not ready; voids the reservation, token and approval; branch, PR and evidence kept) |
| Re-entry after shelving | `approve` the current contract, then, on the human's go, dispatch a new Lead (step 4 onward) |
| A Lead asks for input | Show the human its exact link and short description; the human answers in that Lead chat |
| Completion message from a Lead | Relay it to the human. The Lead's `close` already recorded the report, so `status` offers the archive this turn |
| A Lead cannot close (crashed or deleted chat) | Relay the outcome to the human, then `ack --source EXPLANATION` |
| `status` or `ack` returns `final_action: {"archive_chat": LEAD_LINK}` | Archive exactly that Lead chat with the host's native archive action; it appears in Done. Never delete it: the human does, from Done. Without an archive action, tell the human which chat to archive |
| Issue found duplicate, or decided not planned | Close it now per [Close without delivery](../../sdlc-github-issues/SKILL.md#close-without-delivery); never complete it |

## Each turn

| Check | Action |
|---|---|
| Assigned issues | Read `status` for `pause-unreported` and `completion-unreported`; chase missing reports without steering. Flags never expire or clear silently |
| Open learnings digest (`learnings-digest` label) | Read it, with learnings recorded since on its not-captured issues. Propose to the human duplicate groupings, the fixes worth making with their owning source (skill, instruction, CLI, test, workflow) and rough size, and an order. Draft contracts only for the fixes the human chooses (validate, approval, per-issue go); close the digest once triage is decided. Never edit it |
| Open `ci-runner-failure` issue | A repository cause becomes an ordinary contract you write; a runner or host cause goes to the human. Close it once no longer relevant |
| Dependency upkeep, when `dependencyUpkeep.enabled` | Follow [dependencies.md](dependencies.md) |

## Execution profile

Only when `.github/agentic-sdlc/config.json` sets `executionProfiles`. Every contract names a Tier, that Tier's Model
and a Budget in AI credits; `validate`, `approve` and `amend` refuse a missing or mismatched profile. Propose the
Tier and Budget with the contract for the human to approve: the Tier from the work's difficulty and stakes (the
config's `use` text per tier), the Budget within the Tier's range from the item's estimated complexity and the
recorded `usage` of comparable deliveries. A Budget outside the range needs its reason in the Native execution
policy, which is also the only place to authorize separate model sessions (naming model and effort).

## Confirmation

| Rule | Contract |
|---|---|
| Explicit go per dispatch | Step 4 onward only after the human's explicit go for that issue in the current conversation. Contract approval, Ready and earlier blanket or standing delegations never authorize a new dispatch. Exceptions, dispatched on pickup and reported to the human each time: `ci-full-failure` contracts from the reviewed [template](../../../skills/sdlc-setup/template/.github/agentic-sdlc/full-ci-failure.md), and malware and KEV security contracts when the repository opted into [dependency upkeep](dependencies.md). Amending one still needs the human's go |
| Re-discussion stops the work | When the human starts discussing an issue that is dispatched, about to be dispatched or being amended, first ask its running Lead to pause (a request, not steering) or hold the dispatch or amendment; then ask, and act only on explicit confirmation |
| Questions aren't decisions | Answer a question, exploration or thinking aloud; never act on it. Contract, scope, access and authority changes need the human's explicit decision |

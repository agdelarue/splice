# Dispatch Reference

Run every command from the primary checkout as `python3 .github/agentic-sdlc/scripts/assistant.py --issue N <command>`.
Each prints one JSON result: exit 0 success, 2 refusal (read `refusal.code`), 3 partial or unavailable (retry the
same command).

| Step | Action | Writes |
|---|---|---|
| 1 | `validate` (optionally `--body FILE` for a candidate body) | Validation checkpoint for the exact digest |
| 2 | Obtain explicit human approval, or delegated approval within a scoped human delegation | None |
| 3 | `approve --contract REV --source LINK [--authority delegated-assistant --delegation LINK]` | Approval checkpoint; lane Ready; `agent-ready` |
| 4 | Only after the human's explicit go for this issue in the current conversation ([Confirmation](#confirmation)): `dispatch --assistant ASSISTANT_LINK` | Reservation checkpoint with this exact Assistant chat and the current worktree snapshot; `agent-taken` |
| 5 | Create one visible native Lead chat (`create_session` in the current session, `worktree: true`) with the prompt below | None |
| 6 | `dispatch --owner LEAD_LINK` | Receipt checkpoint naming the owner and the reserved Assistant; binds exactly one new worktree's branch to N |

`REV` is the `contract` revision that `validate` reports. `LINK` is the exact chat message where the human
approved. `ASSISTANT_LINK` is this chat's exact link from `get_current_session`; Leads report to it and the
engine refuses reports aimed elsewhere. `LEAD_LINK` is the exact link `create_session` returned, including any
`?chat=` suffix.

Receipt candidates are new worktrees outside the reservation snapshot that are unbound, or already bound to N on
a retry. Two candidates refuse `wrong-context`; none refuses `wrong-context`, or `owner-conflict` when all new
branches belong to other issues. A receipt never overwrites another issue's binding.

If other worktrees appeared since step 4, run `dispatch --refresh` before step 5. It records a new snapshot that
supersedes the old reservation; it never creates a Lead or changes the lane. `--refresh` and `--owner` cannot be
combined.

Prompt for step 5:

```text
Deliver <GitHub issue URL> (contract revision <revision>)
Load the `sdlc-delivery-lead` skill first and follow it.
Reload the `sdlc-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
Never start another Delivery Lead.
Originating Assistant: <exact Assistant link from get_current_session>
```

| Situation | Command |
|---|---|
| Human starts discussing a dispatched, about-to-dispatch or amending issue | Message its running Lead to pause, or hold the dispatch or amendment; ask the human and act only on their explicit confirmation |
| Lead paused on a contract problem | `validate --body FILE`, approval of that digest, then `amend --body FILE --contract OLD --approval LINK` |
| Human withdraws Ready work before dispatch | `withdraw --source LINK` (Ready → Not ready; refused once reserved or owned; voids the approval) |
| Human shelves paused work | `shelve --source LINK` (Needs input → Not ready; branch, PR and evidence kept) |
| Re-entry after withdrawal or shelving | `approve` the current contract, then, on the human's go, dispatch a reconciled owner (step 4 onward) |
| A Lead asks for input | Show the human its exact link and short description; the human answers in that Lead chat |
| Completion report from a Lead | Relay it to the human; the queue step or the Lead already closed the issue. The Lead records `report` before it renames its chat `DONE #N` |
| A Lead cannot report a completion (crashed or deleted chat) | Relay the outcome to the human, then `ack --source EXPLANATION` |
| `status` or `ack` returns `final_action: {"archive_chat": LEAD_LINK}` | Archive exactly that Lead chat with the host's native archive action; it appears in Done. Never delete it: the human does, from Done. Without an archive action, tell the human which chat to archive |
| Each turn's assignment check | Read `status` of your assigned issues for `pause-unreported` and `completion-unreported`; chase missing reports without steering. Only a recorded report or your resume answer clears a pause, or your `ack` once its Lead no longer owns the issue (after shelving and re-dispatch); only a report or your `ack` clears a completion. Flags never expire |
| Open `ci-runner-failure` notification issue | Triage it: a repository cause becomes an ordinary contract you write; a runner or host cause goes to the human. Close it once no longer relevant |
| Issue found duplicate, or decided not planned | Close it now per [Close without delivery](../../sdlc-github-issues/SKILL.md#close-without-delivery); never complete it |

## Confirmation

| Rule | Contract |
|---|---|
| Explicit go per dispatch | Step 4 onward only after the human's explicit go for that issue in the current conversation. Contract approval, Ready and earlier blanket or standing delegations never authorize a new dispatch. Exceptions, dispatched on pickup and reported to the human each time: `ci-full-failure` contracts from the reviewed [template](../../../skills/sdlc-setup/template/.github/agentic-sdlc/full-ci-failure.md), and malware and KEV security contracts when the repository opted into [dependency upkeep](dependencies.md). Amending one still needs the human's go |
| Re-discussion stops the work | When the human starts discussing an issue that is dispatched, about to be dispatched or being amended, first ask its running Lead to pause (a request, not steering) or hold the dispatch or amendment; then ask, and act only on explicit confirmation |
| Questions aren't decisions | Answer a question, exploration or thinking aloud; never act on it. Contract, scope, access and authority changes need the human's explicit decision |

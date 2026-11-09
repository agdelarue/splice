# Dispatch Reference

Run every command from the primary checkout as `python3 .github/agentic-sdlc/scripts/assistant.py --issue N <command>`.
Each prints one JSON result: exit 0 success, 2 refusal (read `refusal.code`), 3 partial or unavailable (retry the
same command).

| Step | Action | Writes |
|---|---|---|
| 1 | `validate` (optionally `--body FILE` for a candidate body) | Validation checkpoint for the exact digest |
| 2 | Obtain explicit human approval, or delegated approval within a scoped human delegation | None |
| 3 | `approve --contract REV --source LINK [--authority delegated-assistant --delegation LINK]` | Approval checkpoint; lane Ready; `agent-ready` |
| 4 | `dispatch` | Reservation checkpoint with the current worktree snapshot; `agent-taken` |
| 5 | Create one visible native Lead chat (`create_session` in the current session, `worktree: true`) with the prompt below | None |
| 6 | `dispatch --owner LEAD_LINK` | Receipt checkpoint naming the owner; binds exactly one new worktree's branch to N |

`REV` is the `contract` revision that `validate` reports. `LINK` is the exact chat message where the human
approved. `LEAD_LINK` is the exact link `create_session` returned, including any `?chat=` suffix.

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
| Lead paused on a contract problem | `validate --body FILE`, approval of that digest, then `amend --body FILE --contract OLD --approval LINK` |
| Human shelves paused work | `shelve --source LINK` (Needs input → Not ready; branch, PR and evidence kept) |
| Re-entry after shelving | `approve` the current contract, then dispatch a reconciled owner (step 4 onward) |
| A Lead asks for input | Show the human its exact link and short description; the human answers in that Lead chat |
| Completion report from a Lead | Relay it to the human; the queue step or the Lead already closed the issue. Archive the Lead chat once it is renamed `DONE #N` |

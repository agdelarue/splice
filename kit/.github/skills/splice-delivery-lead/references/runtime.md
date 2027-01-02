# Lead Runtime

- `start` fast-forwards a clean, unbound fresh worktree when its HEAD is an ancestor of the current remote default
  branch, then proceeds. It refuses dirty worktrees, branches with their own commits, or branches bound to an issue.
- `status` fetches the remote comparison commit locally without moving HEAD or changing delivery state.
- `general-purpose` sub-agents inherit your model; `explore` and `task` sub-agents don't, so pass them your model or
  do the work yourself.
- Credentials, real data and host capacity are not isolated between parallel Leads.
- A watcher or observer finishing never authorizes resume. Human waits need their recorded answer; a delivery hold
  separately needs explicit authorization for that hold and current revision.

## Rollback

For an approved rollback to an earlier **release version**, keep the current default branch's engine
through merge. Before applying, identify the primary checkout with `git worktree list --porcelain`;
verify it is clean, on the default branch at its remote tip and holds the exact outgoing pin and CLI.
From the assigned worktree root, invoke `python3 <primary>/.github/skills/splice-cli/scripts/splice.py`
with the ordinary arguments for preview, matching apply, repeat preview, doctor, plan, proof, queue and watch.
Keep the working directory in the assigned worktree and the primary checkout read-only. The downgraded
executable cannot run premerge commands. After merge use the worktree's newly pinned CLI for closure.

Keep all pin checks. Stop on skew or if the verified engine is unavailable. This route does not support
rolling back between pins with the same release version (for example, stable to its own preview): the
manifest then identifies the worktree's older pin. Never force dispatch or change the pin by hand.

## Unavailable question forms

If the form is unavailable or auto-answered by the host (including "The user is not available" in Autopilot or
auto-reply mode), that result is not a human answer: post the full question and its real options visibly in this
Lead chat, explain the host limitation and ask the human to use interactive mode with auto-reply disabled to answer.
Then stay in Input needed and end the turn without choosing, recording an answer or resuming.
Never claim a blocking form or input-needed badge that the host did not leave open.
Never say a question is open or pending unless the host shows it waiting for the human's input.

While waiting on the human, end every turn, including agent-started turns, with the question addressed to the human
as "you", never a report to the Assistant.

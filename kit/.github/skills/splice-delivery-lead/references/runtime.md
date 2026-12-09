# Lead Runtime

- `start` requires HEAD at the current remote default-branch commit. If it refuses because this fresh worktree is
  behind, fast-forward it to the commit the refusal names and retry with the same token; never rewrite own commits.
- `status` fetches the remote comparison commit locally without moving HEAD or changing delivery state.
- `general-purpose` sub-agents inherit your model; `explore` and `task` sub-agents don't, so pass them your model or
  do the work yourself.
- Credentials, real data and host capacity are not isolated between parallel Leads.
- A watcher or observer finishing is not permission to resume a paused delivery; only the recorded answer is.

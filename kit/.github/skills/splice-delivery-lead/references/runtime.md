# Lead Runtime

- `general-purpose` sub-agents inherit your model; `explore` and `task` sub-agents don't, so pass them your model or
  do the work yourself.
- Credentials, real data and host capacity are not isolated between parallel Leads.
- A watcher or observer finishing is not permission to resume a paused delivery; only the recorded answer is.

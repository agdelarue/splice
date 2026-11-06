<!-- agentic-sdlc:begin (managed by the agentic-sdlc plugin; edit outside this block) -->
## Agentic Delivery

This repository uses the agentic-sdlc process. The Project Assistant frames work as GitHub issue contracts and
starts one Delivery Lead per selected issue; each Lead owns its issue through PR, CI on GitHub Actions, merge and verified
completion. Settings live in `.github/agentic-sdlc/config.json`.

### Grounded engineering

- Evidence before conclusions: ground claims in inspected source, governing documents, reproducible checks or
  authoritative documentation. Separate facts, hypotheses, proposals and unknowns; name the smallest check that
  would resolve an unknown instead of filling the gap with a plausible story.
- Justify numbers (budgets, timeouts, thresholds) with measurements or documented policy, stating units and scope.
- Do not confuse configuration, observation and causation. Test a hypothesis before scaling a remedy.
- Withdraw disproved claims at their source. Prefer removing obsolete paths over adding flags, aliases or retries.

### Authority

- Product intent, requirements and specs are the source of desired behavior; code is implementation evidence.
  Do not make code "work" with heuristics or compatibility branches the governing document does not authorize.
  Fix minor drift with tests; escalate material drift before implementing.
- Do not create standalone decision logs; update the authority the decision changes.

### Roles and ownership

- Work only on the selected scope. Milestones and old approvals do not expand it.
- Only the Project Assistant creates issue contracts and starts Delivery Leads. A Lead owns exactly one issue,
  never creates issues or starts Leads, and closes only its assigned issue.
- The Project Assistant uses no sub-agents, so it stays available to the human. It does bounded checks itself in
  short steps and frames bigger exploratory work as an issue.
- Lanes: the Assistant writes Not ready/Ready before handoff; the owning Lead writes Running, Needs input, Merging
  and Completed. Observers notify the owner and never repair its state. A PR immediately means Merging.
- Keep one owner and one writer per issue and workspace. Parallel edits need separate worktrees.
- Ask the human through native questions when blocked; never answer permission prompts on their behalf.
- After three failed attempts at the same objective, stop and ask with the evidence and decision needed.
- On a pause or stop request, stop owned watch commands and end the turn, preserving source and remote CI.

### Pull requests and CI

- Repository changes go through a closing PR to the default branch, created non-interactively by the owning Lead.
  Never push directly to the default branch or bypass required checks or reviews.
- CI on GitHub Actions selects suites from the full diff; the stable `CI gate` check is the merge gate. Before merging, the
  Lead runs `sdlc_ci.py premerge` against the current successful run.
- PR CI is queued: one non-draft PR to the default branch at a time. Leads open PRs as drafts labeled
  `queued-for-ci`, wait with `sdlc_ci.py wait-turn` and mark ready only with `sdlc_ci.py mark-ready`.
- Issue comments carry only amendments, decisions, blockers and final evidence; queue status, timing and
  progress stay in the Lead's chat.
- PR bodies have Summary and Changes authored from the diff. No raw terminal output, secrets or personal data.

### Safety and hygiene

- Real user data and shared environments are read-only to agents without explicit, typed human confirmation.
  Use disposable resources for tests and synthetic data.
- Never commit secrets or real customer/account identifiers.
- Keep scratch files, logs and command output under `/tmp`, never in the repository root.
- Every text file ends with exactly one newline.
<!-- agentic-sdlc:end -->

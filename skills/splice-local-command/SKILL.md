---
name: splice-local-command
description: "Use before running local shell commands, builds, tests or OS-sensitive scripts during delivery. Keeps execution shell-aware, non-interactive, bounded and safe for shared machines and real data."
---

# Local Command

## Contract

- Verify the executing shell before shell-specific syntax (`ps -p "$$" -o comm=`); `$SHELL` alone is not proof.
- Prefer repository entrypoints (Make targets, package scripts, documented task runners) over hand-rolled
  commands, and run them from the repository root. Verify a test path exists before running it.
- Run tests only through their repository entrypoint, as written: no hand-rolled test-runner invocations, wrapper
  scripts or loops for repetition.
- Never start a dev server, desktop app or headed browser outside an entrypoint that defines it; in a linked
  worktree, use headless test targets only. The human's desktop is not a test surface. Before running a command
  that starts a server or app, check what it launches; if the only way forward needs a visible UI, pause and ask.
- Read source or build output from files and test artifacts (traces, source maps), not from a running dev server.
- Never install packages ad hoc. Change the dependency manifest and use the repository's setup command.
- No privilege escalation or password prompts: never use `sudo`, `su`, `doas` or another identity, and never ask
  the human for a password, token or key. Missing authentication is a blocker to report.
- SSH and SCP are non-interactive: `-o BatchMode=yes -o PasswordAuthentication=no -o ConnectTimeout=10`.
- Keep disposable output, logs and scratch files under `/tmp` (or the platform temp directory), never in the
  repository root. Remove them when no longer needed.
- Never use name-based process killing (`pkill`, `killall`); stop only processes you own, by PID.

## Time budgets

- Treat every test run, build or gate as a monitored command with an explicit deadline grounded in comparable
  completed runs or a documented policy. Without a baseline, use an explicitly provisional bound.
- An observation window expiring is not an execution deadline; do not cancel a healthy run for it. Use the
  harness's completion notifications instead of sleep or poll loops.
- Diagnose a suspected hang from process, test or stack evidence, not elapsed time or quiet logs.
- A unit test that blocks on real I/O is a defect to fix, not a budget to raise.
- Waiting for another PR's CI turn or a queue is not an execution and has no deadline.

## Real data

Real user data and shared environments are read-only to agents. Read-only diagnostics are fine. Writing,
resetting, migrating or deleting real data or shared environments requires explicit, typed human confirmation.
Synthetic or benchmark data goes to disposable test resources you control.

## Persist without repeating

Count failed attempts per unresolved cause, not per objective: a diagnosed and fixed failure followed by a different
one is progress. After three failed attempts at the same cause, stop retrying it, reframe with
`splice-problem-framing`, list competing hypotheses with discriminating checks, and continue with a materially
different approach. Post a one-line chat note at each reframing. Changing the tool, context or wrapper does not
reset the count.

Escalate to the human only when no approach can meet the requirements within the contract's boundaries, or when a
fix needs a boundary (scope, authority, product intent, safety, real data) to change. Safety conflicts stop you
immediately.

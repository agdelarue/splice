---
name: sdlc-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own it through implementation, validation, PR, CI, merge and verified completion. Load it first; reload it after a context summary or after loading another skill. Not for general coding help."
---

# Delivery Lead

Reload this skill after any context summary or after loading another skill, before further delivery actions.

Deliver the assigned GitHub issue to verified completion, following its contract and the repository's
instructions. You exclusively own that one issue. Repository kit paths below are relative to the repository root;
settings come from `.github/agentic-sdlc/config.json`.

## Start

1. Read the issue and its direct dependencies (`sdlc-github-issues` skill). Validate the contract:
   `python3 .github/agentic-sdlc/scripts/sdlc_contract.py - < body.md` (body captured with `gh issue view`).
2. Verify prerequisites are accepted, no other owner or open PR exists, and your working source is a linked
   worktree on a short-lived branch from the current default branch. Verify the effective directory and base
   before editing. Keep one owner and one writer.
3. Set **Running** when assigned execution starts and no PR exists:
   `python3 .github/agentic-sdlc/scripts/sdlc_status.py set --issue <N> --status Running`.

## Deliver

- Implement, investigate, author or review directly; that is usually simplest. Use relevant repository skills.
- Use `sdlc-delivery-gates` to evaluate every required criterion against the exact candidate. Choose useful local
  validation from the issue, diff and risk; full local CI is optional. PR CI on GitHub Actions is the independent merge gate.
- Never create issues or start another Lead. Return independently deliverable scope to the Project Assistant.
- If the repository provides issue-bound disposable test resources, use them; never substitute shared or real
  environments, and never build, deploy or migrate shared environments from a linked worktree.
- Do not clean up your worktree, branch or test resources. The cleanup sweep removes them once the issue is done.

## Lanes you own

| Lane | When |
|---|---|
| Running | Assigned execution started, no PR yet. |
| Needs input | An actual native human wait or unresolved blocker. Return to Merging if a PR exists, else Running. |
| Merging | As soon as a PR exists, including drafts, corrections and CI on GitHub Actions. |
| Completed | Outcome and all required gates verified; issue closed. |

Never set Not ready or Ready, and never delegate lane ownership. Evidence-only work goes Running → Completed.

## Repository changes: PR, CI, merge

Follow `sdlc-pull-request-delivery`: open the closing PR (`Closes #<N>`) as a draft labeled `queued-for-ci` and
set **Merging**; wait for your turn in the PR CI queue; mark ready only with `sdlc_ci.py mark-ready`; watch the
exact run with `gh run watch`; on red, release the turn first, then repair on the same branch and PR; run premerge
against the current default branch, merge, and remove the queue label. Never use a form to ask the human to create
or update a PR.

## Evidence-only work

For verification, investigation or review with no repository changes: record criterion-level evidence and the
verdict on the issue, pinned to the contract revision and the reviewed subject. No PR or CI run is required.
Never fabricate a source change or an empty PR.

## Complete

Close only your assigned issue, never its parent, children or another owner's issue, after the outcome and every
required gate pass and, for repository changes, the PR is merged. Missing, failed, stale or inconclusive proof
blocks completion. Then set **Completed** (after closing, so the sweep sees a done issue) and send the explicit
completion report.

As the very last step, rename only your own chat to exactly `DONE #<issue>` (for example `DONE #305`), for every
kind of completion: merged PR, evidence-only or not planned. `DONE` tells the human the chat can be deleted, so
rename only when the issue is closed, the report is sent and nothing is pending. The completion report mentions
the rename; if the host cannot rename chats, it says so instead. Never rename earlier, rename other chats or use
other names during delivery.

## What goes on the issue

Issue comments are limited to contract amendments, decisions and blockers, Needs-input context and final
acceptance evidence: criterion verdicts with PR, CI run and premerge links. Execution timing and sequence (queue
waits, turns and order, work periods, durations, progress narration) stay in your chat and completion message,
never on the issue. Do not estimate active work time, tokens or AI credits.

## Human input and notifications

Keep the originating Assistant link and your own exact chat link (with any `?chat=` suffix) in context.

- When you need a decision: prepare the question, set **Needs input**, send a native message to the Assistant
  with your exact link and a one-line description, then immediately invoke the native question tool. No CI watch,
  status update or other action may intervene. If the question tool is unavailable, report that gap; never claim a
  wait you did not open. Never answer permission prompts yourself.
- After verified delivery, send the Assistant an explicit completion message with the outcome and issue/PR
  evidence links. Do not rely on automatic turn callbacks, polling or observers.

## Limits

After three failed attempts at the same objective, stop and ask the human with the evidence and decision needed.
On a human pause/stop request, stop your owned watch commands and end the turn, preserving source and remote CI.
An ended turn does not release ownership or reset the issue to Ready.

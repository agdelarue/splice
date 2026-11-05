# Process

How work flows from a conversation to an accepted outcome. Roles and their authority are defined in
[Principles](principles.md); contract format in [Work Contract](work-contract.md); CI in [CI](ci.md).

## Overview

```mermaid
flowchart TD
    H["Human"] <--> A["Project Assistant"]
    A -->|"creates contract"| I["GitHub issue (Ready)"]
    A -->|"bounded help"| T1["Task Agent"]
    I --> R["agent-taken reservation"]
    R --> L["Delivery Lead: visible native session + worktree"]
    L -->|"bounded help"| T2["Task Agent"]
    L -->|"needs input"| H
    L --> G{"Repository changes?"}
    G -->|"no"| E["Evidence + verdict on the issue"]
    G -->|"yes"| P["Closing PR -> hosted CI -> CI gate -> premerge -> squash merge"]
    E --> C["Issue closed, lane Completed"]
    P --> C
    C -->|"completion report"| A
    C -.->|"post-checkout sweep"| S["Worktree + branch removed"]
```

## Lanes

The GitHub Project **Status** field projects each issue's delivery state.

| Lane | Writer | Meaning |
|---|---|---|
| Not ready | Project Assistant | Details unresolved or approval missing. |
| Ready | Project Assistant | Defined, approved and selected; may still wait on dependencies. |
| Running | Delivery Lead | Execution started; no PR yet. |
| Needs input | Delivery Lead | An actual human wait or unresolved blocker. |
| Merging | Delivery Lead | A PR exists: drafts, CI, repair, update and merge. |
| Completed | Delivery Lead | Outcome and every required gate verified; issue closed. |

```mermaid
stateDiagram-v2
    [*] --> NotReady
    NotReady --> Ready: approved + selected
    Ready --> Running: Lead starts
    Running --> Merging: PR opened
    Running --> NeedsInput: human wait
    Merging --> NeedsInput: human wait
    NeedsInput --> Running: resolved, no PR
    NeedsInput --> Merging: resolved, PR exists
    Running --> Completed: evidence-only, gates pass
    Merging --> Completed: merged, gates pass
```

Labels: `agent-intake` marks new contracts from the form, `agent-ready` marks approved selected work, and
`agent-taken` is the single dispatch reservation. A label is a marker, not a lock or a lane.

## 1. Intake (Project Assistant)

1. Frame the request (`sdlc-problem-framing`): is it a decision, a defect or a new outcome? What does the user
   experience? What is the smallest sufficient change?
2. Search for an existing issue with the same outcome. Rework stays on its issue.
3. Write the [work contract](work-contract.md) and validate it with `sdlc_contract.py`.
4. Decompose only when outcomes need separate ownership or acceptance: a parent with sub-issues and explicit
   blocking edges, each with a stated reason. Assign milestones explicitly.
5. With the human's approval and selection, label `agent-ready` and set **Ready**.

"This is ready, schedule it" authorizes the Assistant to create the contracts, set Ready and start eligible
Leads without another per-issue approval. It never authorizes unrelated backlog.

## 2. Dispatch (Project Assistant)

For each executable Ready issue whose blockers are accepted:

1. Check ownership: no `agent-taken`, no open PR, no known Lead.
2. Add `agent-taken` and read it back.
3. Snapshot `git worktree list --porcelain` in the primary checkout.
4. Native `create_session` in the current session with `worktree: true` and the prompt
   `Load the sdlc-delivery-lead skill and follow it as your role definition. Deliver <issue URL>. Originating Project
   Assistant: <link>`.
5. Snapshot the worktree list again and bind the new branch:
   `git config branch.<branch>.agentic-sdlc-issue <N>`. If the result is ambiguous, skip the binding and report it.
6. Keep the exact Lead link and show it to the human.

Independent issues may run in parallel, one Lead and worktree each. Dependent issues wait. Passive grouping
parents never dispatch. Failed creation clears the reservation only once it is confirmed that no Lead started.

## 3. Delivery (Delivery Lead)

1. Validate the contract, prerequisites, ownership and the worktree's base. Set **Running**.
2. Do the work. Use Task Agents only for bounded help, and integrate their results yourself.
3. Evaluate every required gate against the exact candidate (`sdlc-delivery-gates`).
4. Evidence-only work: record criterion-level evidence and the verdict on the issue, close it and set
   **Completed**.
5. Repository changes: open the closing PR non-interactively and set **Merging**. Watch CI with `gh run watch`,
   repair on the same branch, run `sdlc_ci.py premerge`, squash-merge, verify closure and set **Completed**.
6. Send the Assistant an explicit completion report with evidence links.

When a human decision is needed: set **Needs input**, message the Assistant with the Lead link, then immediately
open the native question. The human answers in the Lead's conversation.

### Timing

At each cut, stop or rework round, the Lead appends a keyed timing comment with explicit work-period
timestamps, elapsed time and CI elapsed time from actual run attempt timestamps (overlaps counted once). Active
work time, tokens and AI credits stay blank as not natively measurable.

## 4. Completion and relay (Project Assistant)

The Assistant trusts the Lead's verified report, tells the human, and retires the Lead chat with a native action
or asks the human to archive it. It does not re-run acceptance or write lanes.

## 5. Resource cleanup

Nobody cleans up by hand. The local `post-checkout` hook starts `sdlc_clean.py --apply` from the primary checkout
whenever a linked worktree is created. The sweep removes worktrees and branches of **done** issues only (closed
and Completed, closed as not planned, or closed and not on the Project). It retains anything that is dirty,
locked, protected, unmapped, open, or whose local or remote tip differs from the merged PR head. Run it without
`--apply` to preview.

## Rework, steering and restarts

- A higher-level review that finds the original criteria unmet reopens the same issue and resumes the original
  Lead. A new outcome is a new issue.
- To steer an in-flight change: hold the merge, update the issue, message the owning Lead, and have it
  acknowledge the new contract revision and rerun the affected gates.
- An unreachable owner is not assumed gone. Restart only with human authorization, preserved evidence and an
  explicit ownership handover.

## Pausing

On a pause or stop request, each role stops its own watch commands and ends its turn. Source and remote CI are
preserved. Resuming requires explicit direction; observer completion is not a resume signal.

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

## 4. Completion and relay (Project Assistant)

The Assistant trusts the Lead's verified report, tells the human, and retires the Lead chat with a native action
or asks the human to archive it. It does not re-run acceptance or write lanes.

## 5. Resource cleanup

Every Lead works in its own linked worktree on its own `agents/…` branch. Nobody removes those by hand: a guarded
sweep (`.github/agentic-sdlc/scripts/sdlc_clean.py`) removes them once their issue is done. Agents never clean up.

### When it runs

The `install.py git-hook` step installs a local `post-checkout` hook in the primary checkout. Git runs it whenever
a linked worktree is created, which happens at every dispatch. The hook starts the sweep in the background from
the primary checkout and returns immediately, so dispatch is never delayed or failed by it.

```mermaid
sequenceDiagram
    autonumber
    participant PA as Project Assistant
    participant Git as Git (primary checkout)
    participant Hook as post-checkout hook
    participant Sweep as sdlc_clean.py --apply
    participant GH as GitHub
    PA->>Git: dispatch issue 41: create worktree agents/…41
    Git->>Hook: worktree created
    Hook-)Sweep: start in background, log to .git/agentic-sdlc-clean.log
    Sweep->>GH: issue 41 is open
    Note over Sweep: nothing to remove yet
    Note over PA,GH: Lead 41 delivers: PR merged, issue closed, lane Completed
    PA->>Git: dispatch issue 42: create worktree agents/…42
    Git->>Hook: worktree created
    Hook-)Sweep: start in background
    Sweep->>GH: issue 41 is closed and Completed
    Sweep->>Git: remove remote branch, worktree, local branch, config of 41
    Sweep-->>PA: Lead chat for issue 41 can be retired
```

Removal is therefore one dispatch behind delivery. To clean up immediately, or to see what would happen, run it
yourself from the primary checkout:

```bash
python3 .github/agentic-sdlc/scripts/sdlc_clean.py               # preview: JSON line per target, changes nothing
python3 .github/agentic-sdlc/scripts/sdlc_clean.py --apply       # remove eligible targets
python3 .github/agentic-sdlc/scripts/sdlc_clean.py --issue 41    # limit to one issue
```

Only one applying sweep runs at a time (a lock in the Git directory); a concurrent one reports
`another delivery sweep is running` and exits. If GitHub cannot be queried, the sweep stops before touching
anything.

### What it considers, and when an issue counts as done

Targets are every worktree plus every local branch that is not checked out. Each is mapped to its issue, never
by guessing from the branch name:

```mermaid
flowchart TD
    T["Target: worktree or local branch"] --> P{"Primary checkout, default /<br/>release-* / protected branch,<br/>or the worktree running the sweep?"}
    P -->|"yes"| K1["Keep"]
    P -->|"no"| MP{"Merged PR from this branch?"}
    MP -->|"yes"| TIP{"Local tip = merged PR head?"}
    TIP -->|"no: work added after merge"| K2["Keep"]
    TIP -->|"yes"| PI["Issues the PR closes"]
    MP -->|"no"| BD{"Branch bound to an issue?<br/>branch.X.agentic-sdlc-issue"}
    BD -->|"no"| U["Unmapped: keep"]
    BD -->|"yes"| BI["Bound issue<br/>(evidence-only work)"]
    PI --> CF{"Binding agrees with the PR?"}
    CF -->|"no"| K3["Keep: conflict"]
    CF -->|"yes"| DONE
    BI --> DONE{"Issue done?"}
    DONE -->|"closed + lane Completed"| E["Eligible"]
    DONE -->|"closed as not planned"| E
    DONE -->|"closed, not on the Project"| E
    DONE -->|"open, or closed in another lane"| K4["Keep"]
    classDef keep fill:#fdf3e1,stroke:#c99a1a
    classDef ok fill:#eef7ee,stroke:#3c8d40
    class K1,K2,K3,K4,U keep
    class E ok
```

The binding is written by the Project Assistant at dispatch
(`git config branch.<branch>.agentic-sdlc-issue <N>`). A missing binding is safe: the branch is mapped through its
merged PR, or kept as unmapped.

### Safety checks and removal order

An eligible target is still kept if removing it could lose work or disturb something in use:

```mermaid
flowchart TD
    E["Eligible target"] --> L{"Worktree locked?"}
    L -->|"yes"| K["Keep, with reason"]
    L -->|"no"| D{"Uncommitted or untracked changes?"}
    D -->|"yes"| K
    D -->|"no"| H{"An installed Git hook runs<br/>from inside this worktree?"}
    H -->|"yes"| K
    H -->|"no"| R{"Remote branch tip differs from<br/>the merged PR head / local tip?"}
    R -->|"yes"| K
    R -->|"no"| A{"--apply?"}
    A -->|"no"| W["Report would-remove"]
    A -->|"yes"| S1["1 · Delete remote branch<br/>(lease on the expected tip)"]
    S1 --> S2["2 · git worktree remove<br/>(never forced)"]
    S2 --> S3["3 · Delete local branch<br/>(only if still at the expected tip)"]
    S3 --> S4["4 · Drop tracking ref and<br/>branch config"]
    S4 --> RT["Report removed + Lead chat to retire"]
    classDef keep fill:#fdf3e1,stroke:#c99a1a
    class K keep
```

- The local branch is deleted last, so a sweep interrupted midway leaves a target the next sweep still finds.
  Any failure reports `partial` with what remains and exits nonzero.
- Processes still running inside a removed worktree are listed in the report; they are never signaled.
- Afterwards, leftover `branch.agents/*` config entries whose branch no longer exists are removed too.
- Each target produces one JSON line with `result` (`would-remove`, `removed`, `skipped`, `unmapped`, `partial`)
  and a `reason`. The final line lists the Lead chats to retire, which the Assistant archives or asks you to.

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

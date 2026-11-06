# Process

How work flows from a conversation to an accepted outcome. Roles and their authority are defined in
[Principles](principles.md); contract format in [Work Contract](work-contract.md); CI in [CI](ci.md).

## Overview

```mermaid
flowchart LR
    H(["You"]) <--> A["Project<br/>Assistant"]
    A -->|"contract"| I["Issue<br/>Ready"]
    I -->|"agent-taken"| L["Lead<br/>own chat + worktree"]
    L -->|"repo change"| P["PR → CI gate<br/>→ merge"]
    L -->|"evidence only"| E["Verdict<br/>on issue"]
    P --> C["Closed<br/>Completed"]
    E --> C
    C -->|"report"| A
    C -.->|"next dispatch"| S["Sweep removes<br/>worktree + branch"]
    L -.->|"needs input"| H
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
flowchart LR
    NR["Not ready"] -->|"approved +<br/>selected"| RD["Ready"]
    RD -->|"Lead starts"| RU["Running"]
    RU -->|"PR opened"| ME["Merging"]
    ME -->|"merged,<br/>gates pass"| CO["Completed"]
    RU -->|"evidence only,<br/>gates pass"| CO
    RU <-.->|"human wait"| NI["Needs input"]
    ME <-.->|"human wait"| NI
    classDef assistant fill:#fff4d6,stroke:#c99a1a
    classDef lead fill:#e8f0fe,stroke:#3b6fd8
    class NR,RD assistant
    class RU,ME,NI,CO lead
```

Yellow lanes are written by the Project Assistant, blue lanes by the owning Lead. Needs input returns to Merging
when a PR exists, otherwise to Running.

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

The Assistant stays available to you throughout: it uses no sub-agents and does only short, bounded checks
itself. Bigger exploratory work (a deep investigation, a review, a mockup) becomes its own issue, delivered by a
Lead; evidence-only issues close without a PR.

## 2. Dispatch (Project Assistant)

For each executable Ready issue whose blockers are accepted:

1. Check ownership: no `agent-taken`, no open PR, no known Lead.
2. Add `agent-taken` and read it back.
3. Snapshot `git worktree list --porcelain` in the primary checkout.
4. Native `create_session` in the current session with `worktree: true` and this prompt:

   ```text
   Load the sdlc-delivery-lead skill first and follow it.
   Reload the sdlc-delivery-lead skill after any context summary or after loading another skill, before further
   delivery actions.
   Deliver <issue URL> at contract revision <sha256:…>.
   Never start another Delivery Lead.
   Originating Project Assistant: <exact chat link>
   ```
5. Snapshot the worktree list again and bind the new branch:
   `git config branch.<branch>.agentic-sdlc-issue <N>`. If the result is ambiguous, skip the binding and report it.
6. Keep the exact Lead link and show it to the human.

Independent issues may run in parallel, one Lead and worktree each. Dependent issues wait. Passive grouping
parents never dispatch. Failed creation clears the reservation only once it is confirmed that no Lead started.

## 3. Delivery (Delivery Lead)

1. Validate the contract, prerequisites, ownership and the worktree's base. Set **Running**.
2. Do the work.
3. Evaluate every required gate against the exact candidate (`sdlc-delivery-gates`).
4. Evidence-only work: record criterion-level evidence and the verdict on the issue, close it and set
   **Completed**.
5. Repository changes: open the closing PR as a draft labeled `queued-for-ci` and set **Merging**. Wait for the
   turn in the [PR CI queue](ci.md#pr-ci-queue), mark ready with `sdlc_ci.py mark-ready`, watch CI with
   `gh run watch`, and on red release the turn and repair on the same branch. On green, run `sdlc_ci.py premerge`,
   squash-merge, remove the label, verify closure and set **Completed**.
6. Send the Assistant an explicit completion report with evidence links, then rename the Lead chat to
   `DONE #<issue>` as the very last step, so you know it can be deleted.

Queue status lines, timing and progress stay in the Lead's chat. The issue receives only amendments, decisions,
blockers, Needs-input context and the final acceptance evidence.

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
flowchart LR
    T["Worktree or<br/>local branch"] --> P{"Protected?"}
    P -->|"yes"| K["Keep"]
    P -->|"no"| MP{"Merged PR?"}
    MP -->|"yes"| TIP{"Tip = PR head?"}
    TIP -->|"no"| K
    TIP -->|"yes"| PI["Issue the<br/>PR closes"]
    MP -->|"no"| BD{"Bound to<br/>an issue?"}
    BD -->|"no"| K
    BD -->|"yes"| BI["Bound issue"]
    classDef keep fill:#fdf3e1,stroke:#c99a1a
    class K keep
```

- **Protected** means the primary checkout, the default branch, `release-*`, any branch-protection or ruleset
  pattern, or the worktree running the sweep.
- **Tip = PR head**: commits added after the merge mean unmerged work, so the target is kept.
- **Bound** means `git config branch.<branch>.agentic-sdlc-issue <N>`, written by the Assistant at dispatch. It maps
  evidence-only work that has no PR. A binding that contradicts the PR's closing issue is kept as a conflict.

Once mapped, the issue decides:

| Issue state | Result |
|---|---|
| Closed, lane Completed | Eligible |
| Closed as not planned | Eligible |
| Closed, not on the Project | Eligible |
| Open, or closed in another lane | Keep |

The binding is written by the Project Assistant at dispatch
(`git config branch.<branch>.agentic-sdlc-issue <N>`). A missing binding is safe: the branch is mapped through its
merged PR, or kept as unmapped.

### Safety checks and removal order

An eligible target is still kept if removing it could lose work or disturb something in use:

```mermaid
flowchart LR
    E["Eligible"] --> L["Not locked"] --> D["No uncommitted<br/>changes"] --> H["No Git hook<br/>runs from it"] --> R["Remote tip<br/>matches"] --> OK["Safe to remove"]
    classDef ok fill:#eef7ee,stroke:#3c8d40
    class OK ok
```

Any failed check keeps the target and reports the reason.

Without `--apply` the sweep reports `would-remove` and stops. With it, removal runs in this order:

```mermaid
flowchart LR
    S1["1 · Remote branch<br/>(lease on tip)"] --> S2["2 · Worktree<br/>(never forced)"] --> S3["3 · Local branch<br/>(only at tip)"] --> S4["4 · Tracking ref<br/>+ config"] --> RT["Report +<br/>Lead chat to retire"]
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

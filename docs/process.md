# Process

How work flows from a conversation to an accepted outcome. Every lane change happens through a lifecycle command
of `splice.py`, SPLICE's one command line (skill `splice-cli`, run as `python3 <plugin>/skills/splice-cli/scripts/splice.py`), which checks the facts before acting
and refuses otherwise. Roles
and their authority are in [Principles](principles.md); the contract format in [Work Contract](work-contract.md);
product and technical specs in [Specs](specs.md); CI in [CI](ci.md).

## Overview

```mermaid
flowchart LR
    H(["You"]) <--> A["Factory<br/>Assistant"]
    A -->|"validate · approve"| I["Issue<br/>Ready"]
    A -->|"dispatch<br/>on your go"| L["Lead<br/>own chat + worktree"]
    L -->|"start · prove · queue"| Q["Queue step<br/>CI · premerge · merge"]
    L -->|"complete<br/>hitl-decide"| C["Closed<br/>Completed"]
    Q --> C
    C -->|"close, DONE,<br/>report"| A
    L -.->|"pause: needs input"| H
```

| Who | Does | With |
|---|---|---|
| Factory Assistant | Writes every contract; approves it on your go (`afk-research`, `hitl-decide`) or itself when it traces to something you accepted (`afk-spec`, `afk-deliver`, `afk-fix`); dispatches Leads on your go, amends and shelves, archives finished Lead chats, triages the learnings digest | `splice.py assistant` |
| Delivery Lead | Works inside its contract, with you in its chat (`hitl-`) or alone (`afk-`): produces its Kind's output, proves every criterion, submits proven work; pauses at the contract's edge; closes with learnings and a report | `splice.py lead` |
| Queue step | Everything inside Merging: CI turn, current default branch, premerge, merge, release | Run inside every mutating CLI command |
| You | Approve research and decision contracts on their review card, make every decision (in `hitl-decide` chats and at contracts' edges), sign off `human:` criteria, give the go for each dispatch, grant permissions | Native chat answers |

## Lanes And Commands

The GitHub Project **Status** field is the lifecycle. PR existence is not a lane.

```mermaid
flowchart LR
    NR["Not ready"] -->|"approve"| RD["Ready"]
    RD -->|"start"| RU["Running"]
    RD -->|"shelve"| NR
    RU -->|"queue"| ME["Merging"]
    ME -->|"merge"| CO["Completed"]
    ME -->|"release"| RU
    RU -->|"complete"| CO
    RU -->|"pause"| NI["Needs input"]
    NI -->|"resume"| RU
    NI -->|"shelve"| NR
    classDef assistant fill:#fff4d6,stroke:#c99a1a
    classDef lead fill:#e8f0fe,stroke:#3b6fd8
    classDef queue fill:#f1ecfb,stroke:#7a5bc7
    class NR,RD assistant
    class RU,NI lead
    class ME,CO queue
```

| Transition | Command | Actor | Refuses without |
|---|---|---|---|
| Not ready → Ready | `approve` | Assistant | A valid contract and a recorded approval of its exact revision |
| Ready → Running | `start --token T` | Lead | The current dispatch token, a fresh worktree it binds to the issue, the contract's model (with execution profiles), accepted prerequisites |
| Ready → Not ready | `shelve` | Assistant | A recorded human decision; no Lead started yet. Voids the reservation, token and approval |
| Running → Merging | `queue` | Lead | An `afk-` Kind, a clean pushed head and current passing proof of every criterion |
| Merging → Completed | `merge` | Queue step | Green current-head CI, the current default branch included, a successful premerge |
| Merging → Running | `release` | Queue step | (On red CI, a premerge refusal, a conflict or a pause request) |
| Running → Completed | `complete` | Lead | A `hitl-decide` Kind: no PR or own diff, every criterion proven, and its decision record |
| Running → Needs input | `pause` | Lead | A reason and the accountable next actor |
| Needs input → Running | `resume` | Same Lead | The exact answer, or an approved amendment |
| Needs input → Not ready | `shelve` | Assistant | A recorded human decision; nothing queued |

Contracts change only in Not ready or Needs input, through `amend`. `status` shows each role the lane, whether the
observed state is consistent, and the commands it may run now. Every result is one JSON object; exit 0 is success,
2 a refusal with a code, 3 partial (retry the same command). Records are checkpoint comments on the issue and
commit statuses on the PR head, written and verified by the engine; labels are projections, never authority.

An issue closed as a duplicate or not planned is **Closed, not delivered**: off the Project, terminal, never
counted as completion. The Assistant closes it in one pass (the duplicate takes the original's milestone) and
removes its card; a card left behind shows as the `undelivered-card` discrepancy.

## 1. Intake (Factory Assistant)

1. Classify the request: a decision (something still undecided), a defect (the product does not do what was
   decided) or a new outcome (already decided by your request or an accepted source). The class picks the Kind.
   What does the user experience? What is the smallest sufficient change?
2. Search for an existing issue with the same outcome. Rework stays on its issue.
3. Write the [contract](work-contract.md): what and why, never how, with its Kind. A behavior change goes
   `afk-spec` (the spec is written from the accepted source its References cite: your request, an approved PRD, an
   accepted research recommendation) → `afk-deliver` (the approved requirements are built); only something
   undecided goes `hitl-decide` first (you decide the what, in a decision record) ([Specs](specs.md)). Before proposing a contract, check
   every claim it makes about existing code against the code. Run `splice.py assistant --issue N validate`, which checks
   it and writes nothing.
4. Decompose only when outcomes need separate ownership or acceptance: a parent with sub-issues and explicit
   blocking edges, each with a stated reason. Once a direction is decided, file every known step at once and show
   you the map. Assign milestones explicitly.
5. `approve` moves the issue to **Ready**. For `afk-research` and `hitl-decide` contracts, the Assistant shows
   you a one-screen contract review card in chat and approves only on your go (`--authority human`). `afk-spec`,
   `afk-deliver` and `afk-fix` contracts trace to something you already accepted (a decision record, approved
   requirements, a reproduced symptom): the Assistant approves the contract itself (`--authority assistant`,
   citing that acceptance). Anything needing a new decision becomes a `hitl-decide` first. You can delegate
   approval for a scoped set of work; the record then names that delegation. Ready records approval and selection,
   not a dispatch. Changed your mind before dispatch? `shelve` returns it to Not ready and voids the approval.

The Assistant stays available to you throughout: it uses no sub-agents, never waits on long tasks and does only
short, bounded checks itself (no watch commands, sleeps or poll loops). Bigger exploratory work or monitoring (a
deep investigation, a review, a mockup, watching a long run) becomes its own `afk-research` contract, delivered
by a Lead as a research folder.

**You stay in control of what starts.** Three rules keep a fast assistant from running ahead of you:

| Rule | Why it matters |
|---|---|
| **Explicit go per dispatch.** A Lead starts only on your go for that issue, in the current conversation. Approval, Ready and earlier standing delegations never start work | Approving a contract and deciding to spend agent time on it now are different decisions; parallel Leads multiply the cost of a wrong start |
| **Re-discussion stops the work.** When you start discussing an issue that is running, about to start or being amended, the Assistant first asks its Lead to pause (or holds the action), then acts only on your confirmation | A Lead never keeps building on a premise you are questioning |
| **Questions aren't decisions.** Questions, explorations and thinking aloud get answers, never actions | You can think out loud with the Assistant without triggering work |

Two kinds of contract are dispatched on pickup without a per-issue go, and reported to you each time: the
`ci-full-failure` contract the full-run reporter files (a broken default branch blocks everyone), and, with
[dependency upkeep](dependencies.md), malware and actively exploited (KEV) security fixes. Amending them still
needs your go.

## 2. Dispatch (Factory Assistant)

For each Ready issue whose prerequisites are accepted, on your explicit go (the full procedure is in the
`splice-factory-assistant` skill's dispatch reference):

1. `dispatch --assistant ASSISTANT_LINK` reserves the issue (`agent-taken`), records the Assistant chat the Lead
   reports to, and prints a one-time start token.
2. Native `create_session` opens a visible Lead chat with its own worktree (on the contract Tier's model, when
   the repository configures [execution profiles](work-contract.md#execution-profile)) and this prompt, with
   `<plugin root>` the absolute path of the SPLICE plugin root:

   ```text
   Deliver <issue URL> (contract revision <revision>)
   Load the `splice-delivery-lead` skill first and follow it.
   Start with `python3 <plugin root>/skills/splice-cli/scripts/splice.py lead --issue <N> start --token <token>`.
   Reload the `splice-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
   Never start another Delivery Lead.
   Originating Assistant: <exact Assistant link>
   ```
3. `dispatch --lead LEAD_LINK` records the Lead chat, which is the one archived at the end.

The Lead's `start --token` binds its own worktree's branch to the issue (`branch.<branch>.splice-issue`);
its CLI refuses to run anywhere else. A new dispatch voids an unused token. Because each Lead binds itself,
several Leads can be dispatched back to back without confusing their worktrees.

Independent issues run in parallel, one Lead and worktree each. Dependent issues wait. Grouping parents never
dispatch.

## 3. Delivery (Delivery Lead)

1. `start --token T` binds the worktree and acknowledges the exact contract revision: **Running**. The chat is
   renamed `Lead #N <title>`.
2. Produce the Kind's output within the contract. Delivered specs are proven requirement → named scenario →
   passing spec-marked test, with `splice.py specs --contract` checking the change against the Kind. Then copy the
   `proof_template` from `status` (each criterion's exact id and subject, its Criterion text verbatim) and record
   the verdicts with `proof --results FILE`.
3. `hitl-decide`: `complete --contract REV --decision-record URL` closes the issue as **Completed**, with no PR;
   the checkpoint freezes the decision record's full text.
4. Every `afk-` Kind: commit, then `queue`. It pushes the head to the remote branch named after the issue
   number (never cut short by a slow pre-push hook), opens or reuses a draft PR closing the issue, stamps the proven
   head and moves to **Merging**. `status` then shows the PR number.
5. `watch` runs queue steps until the PR merges (**Completed**) or is released back to **Running** with the
   failure evidence. On release, repair on the same branch, prove the affected criteria and `queue` again; the PR
   keeps its place in age order.
6. Close the loop (below).

### At the contract's edge

The Lead decides everything the contract already decides. It persists through failures, reframing after three
failed attempts at the same cause instead of repeating itself. It stops only when the work needs a decision that
isn't its to make: the contract is ambiguous, wrong about the code, or missing a case; no approach fits inside the
boundaries; or a fix exists but would cross one (scope, authority, product intent, safety, real data). It never
decides on your behalf just to keep moving.

```mermaid
flowchart LR
    W["Lead working<br/>within contract"] --> E{"Needs a decision<br/>outside it?"}
    E -->|"no"| W
    E -->|"yes"| P["pause + report<br/>chat: INPUT #N"]
    P --> H["Assistant answers within its<br/>delegation, or asks you"]
    H --> R["resume<br/>chat: Lead #N"]
    R --> W
```

What reaches you, and where, depends on the contract's [Kind](work-contract.md#kinds). A `hitl-` Lead works with
you in plain chat, one topic at a time, takes every decision from you and pauses toward the Assistant only for a
contract change. An `afk-` Lead works alone and pauses only for budget, a tooling or environment failure, a boundary
conflict or a spec defect. In both, the Lead asks the person a `human:` criterion names directly; the Assistant
never relays or answers it.

`pause` moves the issue to **Needs input**; the Lead sends the Assistant its question with context, options and a
recommendation, records it with `report --body FILE`, and the chat is renamed `INPUT #N <title>`. Those questions
reach you through one front door, the Assistant:

- **Within authority you delegated** for that scope (for example "you decide technical choices inside contracts under
  #40"), the Assistant answers itself, citing your delegation, and tells you what it decided.
- **Otherwise** it brings you the question, the Lead's options and its recommendation, and relays your answer.
- **Contract changes** go through `amend`: the Assistant validates the new revision and records your approval, or its
  own under a delegation covering contract changes.

Starting new work and changing scope, authority, product intent, safety or real-data boundaries stay with you
unless you delegated that exact power. `resume --answer FILE` (or on the amended revision) restores
`Lead #N <title>` and invalidates any proof the change affects.

### Closing the loop

Reports are tracked, not hoped for: each pause that needs the Assistant and each acceptance raises a flag on the
issue's `status` (`pause-unreported`, `completion-unreported`) that never expires or clears silently. A finished
Lead closes in three steps, each offered by the CLI as its `final_action`:

```mermaid
flowchart LR
    A["Completed"] --> C["1 · close<br/>learnings + report"]
    C --> D["2 · rename chat<br/>DONE #N"]
    D --> M["3 · message the<br/>Assistant, last"]
    M --> X["Assistant archives<br/>the Lead chat"]
```

| Step | Guarantee |
|---|---|
| `close --learnings FILE --report FILE` | Records the closure learnings (what cost time or went wrong, evidence, cost, proposed fix and its owner), the completion report and a `usage` record. Clears `completion-unreported` |
| `DONE #N` rename, then the message | The chat list shows the Lead is finished; the Assistant finds everything already recorded when the message arrives |
| `archive_chat` | Offered to the Assistant once `close` (or its `ack`) is recorded: it archives exactly that Lead chat into Done. Only you delete chats |
| `ack --source EXPLANATION` | The Assistant's fallback when a Lead cannot close (crashed or deleted chat): it relays the outcome itself |

Code checks the records; sending, renaming and archiving are host actions the agents perform and never claim
without doing. Leads rename their chat only to names the CLI offers, never to host title suggestions.

### Learning loop

Every closure records learnings, even an explicit "none". A daily **Learnings Digest** workflow (no agent, no
contract) gathers new entries into one `learnings-digest` issue, grouped by category, with the issues that recorded
none. The Assistant reads it on its next turn and proposes duplicate groupings, the fixes worth making with their
owner and size, and an order. Only the fixes you choose become contracts, approved and dispatched like any other
work. Fixes land in the project layer: the project's own skills, instructions, tools, tests, config and CI suites.
SPLICE core is never changed in the repository; when only SPLICE itself could fix something, the Assistant says so,
offers a project-layer adaptation if one fits, and leaves contributing it to SPLICE to you. SPLICE releases reach the
repository as a dependency, through the [dependency dashboard](dependencies.md#splice-is-a-dependency-too).

Queue status, timing and progress stay in the Lead's chat. The issue receives only checkpoints, amendments,
decisions, blockers and the final acceptance evidence.

## 4. The Queue Step

Everything inside Merging is code. Every mutating CLI command, from any role, first runs exactly one queue step
under a host-wide lock; `watch` repeats them. A step reconciles GitHub state, then settles the PR in CI (merge or
release) and promotes the next one if the slot is free.

```mermaid
flowchart LR
    S["Queued: stamped<br/>draft PR"] -->|"slot free,<br/>oldest first"| P["Promote: merge default<br/>branch, mark ready"]
    P --> C{"CI gate"}
    C -->|"green"| M["Premerge,<br/>merge, close"]
    C -->|"red / cancelled"| R["Release:<br/>draft, Running"]
    M --> N["Promote next"]
    R --> N
```

- **One PR in CI at a time.** A non-draft PR without a reservation has its run cancelled and is drafted.
- **Only proven work enters.** Only a current-head stamp written by `queue` authorizes promotion; a hand-added
  `queued-for-ci` label is removed.
- **Never waits on a Lead.** Releasing, merging and promoting are code; a stopped or reworking Lead never holds the
  line. Any role's next command advances the queue.
- **Fair order.** Fixes for an open full-CI failure first, then the oldest first-opened PR.
- **Broken default branch.** Two consecutive failed full runs after an open failure issue freeze ordinary
  promotions until it is fixed; failure fixes still go through.
- **Runner outages aren't failures.** With self-hosted runners, a run cancelled because no registered runner for
  its labels was online keeps its slot: the step reruns it to start when a runner returns, and opens or comments on
  one `ci-runner-failure` notification issue. The PR is never sent back for rework it doesn't need.
- **Proof survives a moving default branch.** A clean merge of the default branch keeps the proof; it needs fresh CI,
  not local re-testing. Own edits or conflict resolutions need new proof and a new `queue`.

## 5. Resource cleanup

Every Lead works in its own linked worktree on its own local branch, and its queued work lives on the remote
branch named after the issue number. Nobody removes those by hand: a guarded
sweep (`splice.py clean`) removes them once their issue is done. Agents never clean up.

### When it runs

`splice.py doctor` writes a local `post-checkout` hook in the primary checkout's clone (never committed) that runs
this plugin's `splice.py`, re-checking its path on every run, so plugin updates apply without reinstalling. Git runs it whenever
a linked worktree is created, which happens at every dispatch. The hook starts the sweep in the background from
the primary checkout and returns immediately, so dispatch is never delayed or failed by it.

```mermaid
sequenceDiagram
    autonumber
    participant PA as Factory Assistant
    participant Git as Git (primary checkout)
    participant Hook as post-checkout hook
    participant Sweep as splice.py clean --apply
    participant GH as GitHub
    PA->>Git: dispatch issue 41: create worktree agents/…41
    Git->>Hook: worktree created
    Hook-)Sweep: start in background, log to .git/splice-clean.log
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

Removal is therefore one dispatch behind delivery. To clean up immediately, or to see what would happen, ask the
Factory Assistant: it runs the sweep from the primary checkout, previewing first:

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py clean               # preview: JSON line per target, changes nothing
python3 <plugin>/skills/splice-cli/scripts/splice.py clean --apply       # remove eligible targets
python3 <plugin>/skills/splice-cli/scripts/splice.py clean --issue 41    # limit to one issue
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
    MP -->|"yes"| TIP{"Tip in<br/>PR head?"}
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
- **Tip in PR head**: the local tip equals the merged PR head or is one of its ancestors. Commits added after the
  merge mean unmerged work, so the target is kept.
- **Bound** means `git config branch.<branch>.splice-issue <N>`, written at dispatch. A bound branch is matched
  to the merged PR from remote branch `N`, and that remote branch is the one removed. The binding also maps
  `hitl-decide` work, which has no PR. A binding that contradicts the PR's closing issue is kept as a conflict.

Once mapped, the issue decides:

| Issue state | Result |
|---|---|
| Closed, lane Completed | Eligible |
| Closed as not planned | Eligible |
| Closed, not on the Project | Eligible |
| Open, or closed in another lane | Keep |

A missing binding is safe: the branch is mapped through a merged PR of the same name, or kept as unmapped.

### Safety checks and removal order

An eligible target is still kept if removing it could lose work or disturb something in use:

```mermaid
flowchart LR
    E["Eligible"] --> L["Not locked"] --> D["No uncommitted<br/>changes"] --> H["No Git hook<br/>runs from it"] --> R["Remote tip<br/>matches"] --> C["Lead<br/>closed"] --> OK["Safe to remove"]
    classDef ok fill:#eef7ee,stroke:#3c8d40
    class OK ok
```

Any failed check keeps the target and reports the reason. **Lead closed** keeps a finished Lead's worktree until
its `close` (or the Assistant's `ack`) is recorded (`closure-pending`), so the Lead can still close from it.

Without `--apply` the sweep reports `would-remove`, with the project cleanup calls it would make, and stops. With
it, removal runs in this order:

```mermaid
flowchart LR
    S0["0 · Project cleanup<br/>(optional, per issue)"] --> S1["1 · Remote branch<br/>(lease on tip)"] --> S2["2 · Worktree<br/>(never forced)"] --> S3["3 · Local branch<br/>(only at tip)"] --> S4["4 · Tracking ref<br/>+ config"] --> RT["Report +<br/>Lead chat to retire"]
```

- **Project cleanup (optional).** `cleanup.command` in `.github/splice/config.json` names a project command the
  sweep runs for each issue of a target it judges done, before removing anything:
  `<command> <issue> <worktree path> <branch>` (the worktree path is empty for a branch without one), from the
  primary checkout, with `SPLICE_ISSUE`, `SPLICE_WORKTREE` and `SPLICE_BRANCH` also set. Use it for per-issue
  resources outside Git, for example a disposable test stack bound to the issue. A failing command keeps the whole
  target (`kept`, with the command's last output line) and exits nonzero, never half-cleaning; the next sweep calls
  it again, so make it safe to repeat. `doctor` checks the named command exists.

  ```json
  "cleanup": {"command": "tools/teardown-issue-stack"}
  ```
- The local branch is deleted last, so a sweep interrupted midway leaves a target the next sweep still finds.
  Any failure reports `partial` with what remains and exits nonzero.
- Processes still running inside a removed worktree are listed in the report; they are never signaled.
- Afterwards, leftover `branch.agents/*` config entries whose branch no longer exists are removed too.
- Each target produces one JSON line with `result` (`would-remove`, `removed`, `kept`, `skipped`, `unmapped`, `partial`)
  and a `reason`. The final line lists the done issues' Lead chats; the Assistant archives each one once its report
  is recorded, and you delete them from Done.

## Rework, steering and restarts

- A red run or premerge refusal releases the PR to Running; the same Lead repairs the same branch and PR.
- A higher-level review that finds the original criteria unmet reopens the same issue and resumes the original
  Lead. A new outcome is a new issue.
- To steer an in-flight change: the Lead pauses, the Assistant amends the contract with your approval, and the Lead
  resumes on the new revision and re-proves the affected criteria.
- Shelving (`shelve`) returns paused work, or Ready work nobody started, to Not ready and releases its owner,
  keeping branch, PR and evidence. Re-entry needs a fresh approval and your go for a new dispatch; there is no
  shortcut back to Running.

## Pausing

On a pause or stop request, the Lead runs `pause`, stops its owned commands and ends its turn. Source and remote
CI are preserved. A pause while queued or in CI is a recorded request: the next queue step releases the PR, then
applies Needs input. Resuming requires an explicit answer; an ended turn never resets work to Ready.

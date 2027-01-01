---
type: design-spec
summary: "How work flows from a conversation to an accepted outcome: lanes, commands, intake, dispatch, delivery, the queue step, cleanup and rework."
covers: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/ci-queue.md", "docs/technical-specs/factory/cleanup-sweep.md", "docs/technical-specs/factory/command-line.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md", "docs/technical-specs/factory/delivery-records.md"]
---

# Process

The flow below uses this repository's installed 0.39.0 decision contract. In the 0.40.0 [From idea to design](idea-to-design.md)
flow, saving an exploration uses the queue; keeping nothing needs verified completion without a PR.
You review the exact version, what stays and what's excluded. A change to any of them returns
publication to the Worker for fresh review and proof without holding the CI lane.

How work flows from a conversation to an accepted outcome. Every lane change happens through a lifecycle command
of `splice.py`, SPLICE's one command line (skill `splice-cli`), which checks the facts before acting and refuses
otherwise; the Factory Assistant and the Leads run it, never you. This page walks the flow; the rules are in the
specs: [Delivery lifecycle](../product-specs/factory/lifecycle.md), [Factory Assistant](../product-specs/factory/factory-assistant.md),
[Delivery Lead](../product-specs/factory/delivery-lead.md) and [Human gates](../product-specs/factory/human-gates.md).
Each role's authority is in [Factory Assistant](../product-specs/factory/factory-assistant.md#role) and
[Delivery Lead](../product-specs/factory/delivery-lead.md#role); the contract format in
[Work Contract](work-contract.md); product and technical specs in [Specs](specs.md); CI in [CI](ci.md).

## Overview

```mermaid
flowchart LR
    H(["You"]) <--> A["Factory<br/>Assistant"]
    A -->|"file"| NR["Issue<br/>Draft"]
    NR -->|"chat review<br/>validate · approve"| I["Issue<br/>Approved"]
    A -->|"dispatch<br/>on your go"| L["Lead<br/>own chat + worktree"]
    L -->|"start · prove · queue"| Q["Queue step<br/>CI · premerge · merge"]
    L -->|"complete<br/>hitl-decide"| C["Closed<br/>Done"]
    Q --> C
    C -->|"close, Done,<br/>report"| A
    L -.->|"pause: needs input"| H
```

| Who | Does | With |
|---|---|---|
| Factory Assistant | Writes, approves (on your go, or itself when the contract traces to something you accepted), dispatches, amends and shelves contracts; closes grouping parents once their sub-issues are completed; archives finished Lead chats; triages the learnings digest; once, on your go for its exact preview and while nothing is active, runs the repair of earlier publications | `splice.py assistant`, `splice.py repair` |
| Delivery Lead | Works inside its contract, with you in its chat (`hitl-`) or alone (`afk-`): produces its Kind's output, proves every criterion, submits proven work; pauses only for human input; closes with learnings and a report | `splice.py lead` |
| Queue step | Everything inside Merging: CI turn, current default branch, premerge, merge, release | Run inside every mutating CLI command |
| You | Approve research, decision and spec shaping contracts, make product decisions, sign off `human:` criteria, give the go for each dispatch, grant permissions | Native chat answers; issue comments for sign-off |

## Lanes And Commands

The GitHub Project **Status** field is the lifecycle. PR existence is not a lane.

```mermaid
flowchart LR
    NR["Draft"] -->|"approve"| RD["Approved"]
    RD -->|"start"| RU["Working"]
    RD -->|"shelve"| NR
    RU -->|"queue"| ME["Merging"]
    ME -->|"merge"| CO["Done"]
    ME -->|"release"| RU
    RU -->|"complete"| CO
    RU -->|"pause"| NI["Input needed"]
    NI -->|"resume"| RU
    NI -->|"shelve"| NR
    classDef assistant fill:#fff4d6,stroke:#c99a1a
    classDef lead fill:#e8f0fe,stroke:#3b6fd8
    classDef queue fill:#f1ecfb,stroke:#7a5bc7
    class NR,RD assistant
    class RU,NI lead
    class ME,CO queue
```

The Assistant owns Draft and Approved, the Lead owns Working and Input needed, and the queue step owns Merging. Each
transition is one command that checks the role, the exact contract revision and the observed state before writing;
what each one requires and refuses is in [Delivery lifecycle](../product-specs/factory/lifecycle.md#lanes). `status`
shows each role the lane, any discrepancy and the commands it may run now
([Delivery lifecycle](../product-specs/factory/lifecycle.md#status-guidance)). Results, exit codes and refusal codes are
in [Command line](../technical-specs/factory/command-line.md#lifecycle-results); the records the commands write are in
[Delivery records](../technical-specs/factory/delivery-records.md). Contracts change only in Draft or Input needed,
through `amend`.

An issue closed as a duplicate or not planned is **Closed, not delivered**: off the Project, terminal, never
counted as completion.

## 1. Intake (Factory Assistant)

1. The Assistant classifies your request: spec text you want to shape yourself, a decision (something still
   undecided), something broken needing a narrow
   fix or small behavior correction, or a redesign or new feature (already decided). The class picks the Kind
   ([Factory Assistant](../product-specs/factory/factory-assistant.md#intake)).
2. It searches for an existing issue with the same outcome. Rework stays on its issue.
3. It writes the [contract](work-contract.md): what and why, never how, with its Kind. A redesign or new feature goes
   `afk-spec` → `afk-deliver`; a narrow fix or small, decided behavior correction can use one `afk-fix` that adds and
   proves requirements in the same pull request. Anything undecided goes `hitl-decide` first, unless you shape the
   spec text yourself with a Lead in a `hitl-spec`
   ([Contracts and kinds](../product-specs/factory/contracts.md#behavior-change-route)). It checks every claim about
   existing code against the code, then validates the contract, which writes nothing.
4. It decomposes only when outcomes need separate ownership or acceptance: a parent with sub-issues and explicit
   blocking edges, every known step filed at once, with the map shown to you. Milestones are assigned explicitly,
   never inferred. The parent is never dispatched; once every sub-issue is closed as completed, `close-parent`
   closes it as completed. A sub-issue closed as not planned or duplicate proves nothing
   ([Delivery lifecycle](../product-specs/factory/lifecycle.md#planning-parents)).
5. Before presenting any proposed contract, it files the issue in **Draft** with
   `assistant file --title=TITLE --body FILE`. The CLI generates and returns the one-screen review card, including
   the issue number and link; the Assistant shows that summary as plain chat text, never a review form or an
   unfiled proposal. You discuss it and give approval, changes, hold, rejection or dispatch go in your own words;
   your decisions are recorded on that same issue, each with its authority and a short summary of what you decided,
   never your words, and no copy of the reply is kept. Changes produce a validated revision and
   updated card on the same issue. Approval with specified edits and explicit go, directly or in reply to an
   approve-and-start offer, applies to the verified, validated amended revision: the updated card is a receipt,
   not another question, and dispatch follows when eligible. Edits alone or approval alone grant no dispatch;
   a separate hold still applies. Hold keeps a new proposal in Draft; rejection closes it as not planned
   with the reason and removes its Project item, never counting as delivery.
6. `approve` moves the issue to **Approved**. Research, decision and spec shaping contracts require your approval;
   the others trace to something you already accepted and the Assistant approves them itself
   ([Contracts and kinds](../product-specs/factory/contracts.md#approval-and-amendment)). Filing and showing a card
   grant no approval or dispatch. Approved records approval, not a dispatch; changed your mind before dispatch?
   `shelve` returns it to Draft.

The Assistant stays available to you throughout: it never waits on long tasks and turns bigger exploratory work or
monitoring into an `afk-research` contract ([Factory Assistant](../product-specs/factory/factory-assistant.md#staying-available)).

**You stay in control of what starts.** A Lead starts only on your explicit go for that issue; discussing a running
or pending issue pauses or holds it first; and questions get answers, never actions. The only work dispatched on
pickup is the full-run failure fix and malware and actively exploited security fixes, each reported to you. The
rules are in [Human gates](../product-specs/factory/human-gates.md#explicit-go).

## 2. Dispatch (Factory Assistant)

For each Approved issue with no open blocker, on your explicit go (a blocker closed as not planned or duplicate no
longer blocks):

1. `dispatch --assistant ASSISTANT_LINK` (with `--verified-model=ID` after checking the effective model
   when profiles apply) reserves the issue, records the Assistant chat the Lead reports to, and
   prints a one-time start token.
2. Native `create_session` opens a visible Lead chat with its own worktree (on the reserved model, when the
   repository configures [execution profiles](work-contract.md#execution-profile)) and a prompt like this:

   ```text
   Deliver <issue URL> (contract revision <revision>)
   Read `.github/instructions/splice.instructions.md`, then load the `splice-delivery-lead` skill and follow it.
   Start, from your worktree's root, with `python3 .github/skills/splice-cli/scripts/splice.py lead --issue <N> start --token=<token>`.
   Reload the `splice-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
   Never start another Delivery Lead.
   Originating Assistant: <exact Assistant link>
   ```
3. `dispatch --lead LEAD_LINK` records the Lead chat, which is the one archived at the end.

A SPLICE upgrade (label `splice-upgrade`) changes the SPLICE every Lead runs, so it dispatches only when no other issue
is Working, Input needed or Merging (`upgrade-not-idle`), and nothing else dispatches until it completes
(`upgrade-active`). Every command that writes delivery records refuses `untrusted-author` unless `gh` runs as a login
in `delivery.trustedAuthors`, and a checkout behind the default branch's SPLICE refuses `version-skew` until pulled
([Delivery lifecycle](../product-specs/factory/lifecycle.md#splice-upgrades-run-alone)).

The Lead's `start` binds its own worktree's branch to the issue, so several Leads can be dispatched back to back
without confusing their worktrees. Independent issues run in parallel, one Lead and worktree each; dependent issues
wait; grouping parents never dispatch. The dispatch and start rules are in
[Delivery lifecycle](../product-specs/factory/lifecycle.md#dispatch).

**Upgrade priority:** one informed reply may approve a requested SPLICE upgrade and
authorize starting that exact issue, revision and target when idle. Reserved work counts as busy too. While it
finishes, new ordinary starts are held, but mandatory full-run repairs and malware or KEV contracts retain their
exceptions. Normal turns and Lead completions trigger rechecks, never a polling wait or a repeated go for the
unchanged upgrade. The outgoing Assistant finishes upgrade closure and Lead archival before switching to the actual
Factory Assistant; the successor needs your fresh go for held ordinary work. The complete path is in
[Installation](installation.md#upgrading-splice).

## 3. Delivery (Delivery Lead)

1. `start --token=T` binds the worktree and acknowledges the exact contract revision: **Working**. The chat is
   renamed `Working #N <title>`.
2. The Lead produces the Kind's output within the contract, runs the local commands the
   [test plan](ci.md#test-plan) selects, and records a verdict for every criterion with `proof`.
3. `hitl-decide`: `complete` closes the issue as **Done** with its decision record, and no PR.
4. `hitl-spec` and every `afk-` Kind: `queue` pushes the head to the branch named after the issue, opens or reuses a
   draft PR closing the issue and moves it to **Merging**, offering the chat rename `Merging #N <title>`.
5. `watch` runs queue steps until the PR merges (**Done**) or is released back to **Working** with the failure
   evidence and the offered chat rename `Working #N <title>`; the Lead repairs on the same branch and queues again.
6. The Lead closes the loop (below).

Proof and queue rules are in [Delivery lifecycle](../product-specs/factory/lifecycle.md#proof-and-queue).

### At the contract's edge

The Lead makes technical choices within the contract and persists through failures. If existing authority can
answer a question, the Lead asks the Assistant by message while **Working**. The Assistant cites the contract,
approved specs, recorded decisions or applicable delegation. This neither pauses work nor changes the contract.

```mermaid
flowchart TD
    W["Lead: Working"] -->|"clarification"| C["Assistant cites existing authority"]
    C -->|"still Working"| W
    W -->|"only you can decide"| P["Lead pauses: Input needed"]
    P --> N["Notify Assistant: issue and chat link only<br/>Record notification"]
    N --> H["Lead asks you directly in its chat"]
    H -->|"decision"| A["Record answer"]
    H -->|"human sign-off"| S["Named account's own issue comment<br/>on the exact candidate"]
    S --> A
    A -->|"contract changes"| M["Assistant amends with approval"]
    M --> R["Lead resumes"]
    A -->|"contract unchanged"| R
    R --> W
```

**Planned: delivery holds.** If you or the originating Assistant ask a running Lead to hold, it stops consequential
work and its own watches, leaving work and remote checks intact. Once applied, the board and chat both say
**Input needed**. In Merging the queue blocks promotion and merge first and finishes release before the rename.
Status explains why and who can release the hold. No question or form is implied. Only you or the originating
Assistant within its authority can explicitly release that particular hold. The same Lead resumes only when
other gates are satisfied. If you decide to stop instead, the Assistant can shelve safely without losing the work
or calling it done. See [Delivery lifecycle](../product-specs/factory/lifecycle.md#delivery-holds).

For both `hitl-` and `afk-` [Kinds](work-contract.md#kinds), **direct human input** is for changed intent, wider boundaries,
no solution after different approaches, Budget beyond delegation or a `human:` sign-off. Only you can choose
between or change Decided points. The Lead skips clarification, pauses, notifies the Assistant with just the
issue and chat link, records that notification and asks you directly in its own chat's question form with options
and a recommendation. An unavailable or automatically answered form is not your decision.
The Assistant points you there without relaying the question or contacting the waiting Lead except for a hold you request.

The Lead asks for `human:` sign-off last, on the exact candidate. If the named account isn't yours, the Lead
addresses that person on the issue. Only the named account's own issue comment answering the review can pass
the criterion ([Human gates](../product-specs/factory/human-gates.md#human-sign-off)).
The Lead records the answer before resuming. If it changes the contract, the Assistant must first `amend`
with approval based on that record. See [Delivery Lead](../product-specs/factory/delivery-lead.md#at-the-contracts-edge) and
[Delivery lifecycle](../product-specs/factory/lifecycle.md#pause-report-and-resume).

### Closing the loop

Reports are tracked, not hoped for: an unreported pause or completion stays flagged on the issue's `status` until it
is recorded. A finished Lead closes in three steps, each offered by the CLI:

```mermaid
flowchart LR
    A["Done"] --> C["1 · close<br/>learnings + report"]
    C --> D["2 · rename chat<br/>Done #N &lt;title&gt;"]
    D --> M["3 · message the<br/>Assistant, last"]
    M --> X["Assistant archives<br/>the Lead chat"]
```

When a Lead cannot close (a crashed or deleted chat), the Assistant acknowledges the outcome itself. Only you delete
chats. See [Delivery lifecycle](../product-specs/factory/lifecycle.md#complete-and-close).

Every offered name retains the issue title: `Working #N <title>`, `Input needed #N <title>`,
`Merging #N <title>` and, only after `close`, `Done #N <title>`. Leads use only the CLI's offered name.

The lane naming upgrade first adds current configuration keys alongside the earlier ones with the same option
ids in its PR, so the old engine can still prove, queue and merge it. After merge its new-release `close` previews
the in-place Status option renames and lane-valued edits to all existing delivery-record comments, including its
own. Only your go applies that shared migration, with no other reserved or active issue. Items keep their Status
option ids; comments keep their ids and URLs, with all non-lane fields byte for byte unchanged. Closure changes no
files: the new engine ignores leftover old configuration keys, doctor reports them, and an ordinary cleanup
contract removes them through the normal queue. Repeating either step is a no-op; readers accept only current lane
and record values, never aliases. The rules are in
[Installation and doctor](../product-specs/factory/installation.md#lane-naming-upgrades).

### Learning loop

Every closure records learnings, even an explicit "none". A daily **Learnings Digest** workflow gathers new entries
into one `learnings-digest` issue; the Assistant reads it on its next turn and proposes groupings, fixes worth making
and an order. Only the fixes you choose become contracts. Fixes only SPLICE itself can make (`fix_owner: splice`)
have their own digest section and stay listed in later digests until you report them to SPLICE or reject them.

**Planned learning-loop improvements:** triage will distinguish a verified existing report from an evidenced,
delivered fix. Several findings will be able to cite the same issue while keeping their own sources and outcomes;
a similar title or closed issue alone will not prove delivery, and delivery in SPLICE will not imply your pinned
release contains it. Assistant status on completed issues will expose eligible outcome recording without reopening
work. The digest will use bounded publication comments when needed, keeping every unresolved finding reachable
across updates and closure, even when carryover alone exceeds an issue body. New sources will be marked collected
only after their complete publication is verified, with partial writes recoverable without duplication. These
are approved requirements, not available behavior yet.

Fixes land in the project layer; SPLICE's own
files in the repository change only with an upgrade, and SPLICE releases arrive as a dependency through the
[dependency dashboard](dependencies.md#splice-is-a-dependency-too). See [Learnings](../product-specs/factory/learnings.md).

## 4. The Queue Step

Everything inside Merging is code. Ordinary mutating commands run one queue step after their checks;
`watch` repeats steps. A step settles the PR in CI (merge or release) and promotes the next one if the slot is free.
`status`, `card` and `validate` never advance the queue. A failed private-state check stops
`watch` before it tries to take the lease, even when another PR is first.
One step runs at a time per repository, under a lease on GitHub (`refs/splice/queue-lease`) that a step takes and
releases by compare and swap and that expires if its holder dies, so Leads on different machines never interleave.
Only a Lead's own branch PR in this repository is queued: a fix that arrives from an outside contributor is adopted on
the Lead's branch.

```mermaid
flowchart LR
    S["Queued: stamped<br/>draft PR"] -->|"slot free,<br/>oldest first"| P["Promote: merge default<br/>branch, mark ready"]
    P --> C{"CI gate"}
    C -->|"green"| M["Premerge,<br/>merge, close"]
    C -->|"red / cancelled"| R["Release:<br/>draft, Working"]
    M --> N["Promote next"]
    R --> N
```

One PR is in CI at a time, only proven work enters, the lane never waits on a Lead, failure fixes go first, and a
runner outage is not a failure. The overview page is [CI](ci.md#single-ci-lane); the rules are in
[CI and releases](../product-specs/factory/ci-and-releases.md#single-ci-lane) and
[CI queue](../technical-specs/factory/ci-queue.md).

## 5. Resource cleanup

Every Lead works in its own linked worktree on its own local branch, and its queued work lives on the remote branch
named after the issue number. Nobody removes those by hand: a guarded sweep (`splice.py clean`) removes them once
their issue is done. Agents never clean up.

### When it runs

`splice.py doctor` writes a local `post-checkout` hook in the primary checkout's clone (never committed); it runs the
primary checkout's own `.github/skills/splice-cli/scripts/splice.py`. Git runs it whenever a linked worktree is created, which happens at every dispatch; the hook starts the sweep in the background
and returns immediately, so dispatch is never delayed or failed by it.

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
    Note over PA,GH: Lead 41 delivers: PR merged, issue closed, lane Done
    PA->>Git: dispatch issue 42: create worktree agents/…42
    Git->>Hook: worktree created
    Hook-)Sweep: start in background
    Sweep->>GH: issue 41 is closed and Done
    Sweep->>Git: remove remote branch, worktree, local branch, config of 41
    Sweep-->>PA: Lead chat for issue 41 can be retired
```

Removal is therefore one dispatch behind delivery. To clean up immediately, or to see what would happen, ask the
Factory Assistant: it runs the sweep from the primary checkout, previewing first:

```bash
python3 .github/skills/splice-cli/scripts/splice.py clean               # preview: JSON line per target, changes nothing
python3 .github/skills/splice-cli/scripts/splice.py clean --apply       # remove eligible targets
python3 .github/skills/splice-cli/scripts/splice.py clean --issue 41    # limit to one issue
```

### What it removes

Each worktree and local branch is mapped to its issue through a merged PR or the branch's binding, never by guessing
from the name; it is removed only when that issue is done and nothing could be lost.

```mermaid
flowchart LR
    T["Worktree or<br/>local branch"] --> P{"Protected?"}
    P -->|"yes"| K["Keep"]
    P -->|"no"| MP{"Merged PR?"}
    MP -->|"yes"| TIP{"Local tip is PR head<br/>or its ancestor?"}
    TIP -->|"no"| K
    TIP -->|"yes"| PI["Issue the<br/>PR closes"]
    MP -->|"no"| BD{"Bound to<br/>an issue?"}
    BD -->|"no"| K
    BD -->|"yes"| BI["Bound issue"]
    classDef keep fill:#fdf3e1,stroke:#c99a1a
    class K keep
```

```mermaid
flowchart LR
    E["Eligible"] --> L["Not locked"] --> D["No uncommitted<br/>changes"] --> H["No Git hook<br/>runs from it"] --> R["Remote tip<br/>matches"] --> C["Completion report<br/>or Assistant ack"] --> OK["Safe to remove"]
    classDef ok fill:#eef7ee,stroke:#3c8d40
    class OK ok
```

```mermaid
flowchart LR
    S0["0 · Project cleanup<br/>(optional, per issue)"] --> S1["1 · Remote branch<br/>(lease on tip)"] --> S2["2 · Worktree<br/>(never forced)"] --> S3["3 · Local branch<br/>(only at tip)"] --> S4["4 · Tracking ref<br/>+ config"] --> RT["Report +<br/>Lead chat to retire"]
```

A finished Lead's worktree is kept until its completion report or an Assistant `ack` is recorded, so it can still
close from it. The final line of the report lists the Lead chats of the targets removed, or that a preview would
remove; the Assistant archives each one, and you delete them from Done. The
user-visible rules are in [Delivery lifecycle](../product-specs/factory/lifecycle.md#cleanup-of-done-work); mapping,
done decision, safety checks, removal order and results are in
[Cleanup sweep](../technical-specs/factory/cleanup-sweep.md).

**Project cleanup (optional).** For per-issue resources outside Git, such as a disposable test stack bound to the
issue, name a project command; the sweep runs it for each done issue before removing anything, and a failing command
keeps the whole target for the next sweep, so make it safe to repeat
([Cleanup sweep](../technical-specs/factory/cleanup-sweep.md#cleanup-command)):

```json
"cleanup": {"command": "tools/teardown-issue-stack"}
```

## Rework, steering and restarts

- A red run or premerge refusal releases the PR to Working; the same Lead repairs the same branch and PR.
- A higher-level review that finds the original criteria unmet reopens the same issue and resumes the original
  Lead. A new outcome is a new issue.
- To steer an in-flight change: the Lead pauses, the Assistant amends the contract with your approval, and the Lead
  resumes on the new revision and re-proves the affected criteria.
- Shelving returns paused work, or Approved work nobody started, to Draft and releases its owner, keeping branch, PR
  and evidence. Re-entry needs a fresh approval and your go for a new dispatch
  ([Delivery lifecycle](../product-specs/factory/lifecycle.md#shelve)).

## Pausing

On a pause or stop request, the Lead pauses, stops its owned commands and ends its turn. Source and remote CI are
preserved. A pause while queued or in CI is a recorded request the next queue step applies. Resuming requires an
explicit answer; an ended turn never resets work to Approved.

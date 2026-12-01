---
marp: true
title: agentic-sdlc
description: Agentic delivery on the stack you already have
paginate: true
size: 16:9
style: |
  section {
    font-family: Inter, "Segoe UI", Helvetica, Arial, sans-serif;
    font-size: 25px;
    padding: 48px 72px;
    color: #1d2433;
    background: #ffffff;
  }
  h1 { color: #1d2433; font-size: 46px; }
  h2 { color: #3b6fd8; font-size: 36px; margin-bottom: 18px; }
  table { font-size: 22px; }
  th { background: #e8f0fe; }
  code { font-size: 0.85em; }
  img[alt~="diagram"] {
    display: block; margin: 8px auto 16px; max-width: 100%; max-height: 250px;
    background: #ffffff; padding: 12px; border-radius: 10px;
  }
  .why {
    background: #f3f7ff; border-left: 6px solid #3b6fd8; border-radius: 8px;
    padding: 10px 22px; font-size: 22px;
  }
  .why strong:first-child { color: #3b6fd8; }
  .why ul { margin: 4px 0; }
  section.lead { background: linear-gradient(135deg, #1d2a4a 0%, #3b6fd8 100%); color: #ffffff; }
  section.lead h1, section.lead h2, section.lead strong { color: #ffffff; }
  section.lead p, section.lead li { color: #dfe7fb; }
  .kicker { color: #7a8396; font-size: 17px; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: -10px; }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 40px; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 18px; }
  .stats div { background: #f3f7ff; border-radius: 12px; padding: 14px 20px; font-size: 21px; color: #3a4252; }
  .stats b { display: block; font-size: 54px; color: #3b6fd8; line-height: 1.1; }
  .board { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin: 10px 0 18px; }
  .board div { background: #f4f6fb; border-radius: 10px; padding: 10px; min-height: 150px; font-size: 17px; }
  .board b { display: block; font-size: 16px; color: #5b6578; text-transform: uppercase; margin-bottom: 8px; }
  .board span { display: block; background: #ffffff; border: 1px solid #c9d5f2; border-radius: 6px; padding: 6px 8px; margin-bottom: 6px; }
  .board span.you { background: #fff4d6; border-color: #c99a1a; }
  .board span.ok { background: #eef7ee; border-color: #3c8d40; }
  .board small { display: block; color: #7a8396; font-size: 14px; margin-top: 2px; }
  pre { font-size: 21px; line-height: 1.35; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# agentic-sdlc

## Ship more, supervise less.

One assistant you talk to. Delivery Leads that take each change from request to merged, with proof. All on GitHub Copilot and GitHub, which you already have.

---

<p class="kicker">The problem</p>

## Agents write code fast. Shipping it safely is still on you.

<div class="cols">
<div>

**What happens today**

- Work lives in chat history and gets lost
- One agent juggles several changes at once
- "Done" means the model stopped talking
- Long procedures are followed loosely
- CI runs collide, merges race, `main` breaks

</div>
<div>

**What it costs you**

- Re-explaining context, again and again
- Untangling edits that stepped on each other
- Re-checking work that was "finished"
- Process drift you only notice later
- Fixing a broken `main` instead of building

</div>
</div>

---

<p class="kicker">The promise</p>

## Talk to one assistant. Get merged, verified outcomes.

![diagram](deck/diagrams/01-idea.svg)

<div class="why">

**Why it matters**
- You spend your time on **decisions**, not on supervising agents.
- Work **keeps moving in parallel** while you do something else.
- Every result arrives **with proof**: the PR, the green checks, the evidence per criterion.

</div>

---

<p class="kicker">At a glance</p>

## What you get

<div class="stats">
<div><b>1</b>assistant to talk to, always available</div>
<div><b>1</b>Lead per issue, as many in parallel as you need</div>
<div><b>6</b>lanes on one board show where everything stands</div>
<div><b>3</b>kinds of gates define done: hard, agentic, human</div>
<div><b>1</b>required check guards <code>main</code></div>
<div><b>0</b>new services to run, host or pay for</div>
</div>

---

<p class="kicker">The promise</p>

## Nothing new to run, host or trust

![diagram](deck/diagrams/02-stack.svg)

<div class="why">

**Why it matters**
- **No new service** to host, secure or pay for: no server, scheduler or database.
- It uses the **permissions, rulesets and checks you already govern** on GitHub.
- Your work stays **plain GitHub issues and PRs**. Stop using the plugin and nothing is locked in.

</div>

---

<p class="kicker">Principles</p>

## Six rules, each one protecting you

| Principle | Why you care |
|---|---|
| **GitHub is the record** | Work survives closed chats, context limits and restarts. Anyone can see it. |
| **One owner per issue** | Clear accountability. No two agents editing the same thing. |
| **You stay in control** | Nothing starts without your go. Decisions come to you; nothing approves or answers on your behalf. |
| **Done is gated** | "Finished" means proven. You stop re-checking agent claims. |
| **GitHub enforces integration** | `main` stays green because a required check guards it, not good intentions. |
| **Evidence over narrative** | You get links to proof, not confident summaries. |

---

<p class="kicker">Principles</p>

## An assistant that always listens. Leads that own the outcome.

![diagram](deck/diagrams/03-roles.svg)

<div class="why">

**Why it matters**
- The Assistant runs **no background sub-agents**, so it is never stuck while you wait. You can steer it at any moment.
- Each Lead **owns one issue end to end**: nothing gets lost between hand-offs, and you know who to ask.
- Each role is **a few lines of skill plus a CLI**: the rules live in code, not in long prompts.

</div>

---

<style scoped>img[alt~="diagram"] { max-height: 120px; } table { font-size: 20px; } .why { font-size: 20px; }</style>

<p class="kicker">Principles</p>

## Commands, not procedures: hard gates for agents too

![diagram](deck/diagrams/11-commands.svg)

| Command | Refuses unless |
|---|---|
| `approve` | The contract is valid and your approval of its exact revision is recorded |
| `start` | This chat was dispatched for this issue, in its bound worktree |
| `queue` | The head is clean and every required criterion has current passing proof |
| `merge` (code) | CI is green on the exact head with current `main` merged in, and premerge passes |

<div class="why">

**Why it matters**: agents drift from long instructions. Here every step is a command that **checks before it acts**, so the process holds even when an agent does not, and you can always ask `status` what is allowed next.

</div>

---

<style scoped>img[alt~="diagram"] { max-height: 110px; }</style>

<p class="kicker">Process</p>

## From request to done, in five stages

![diagram](deck/diagrams/04-lifecycle.svg)

| Stage | Who | What happens |
|---|---|---|
| **Contract** | Assistant + you | Framed, written as an issue contract, validated; your approval recorded on its exact revision |
| **Dispatch** | Assistant, on your go | Reserved; a Lead starts in its own chat and worktree, bound to the issue |
| **Build** | Lead | Implements, then records proof of every required criterion |
| **Integrate** | Code | Queue step: one PR in CI, premerge against current `main`, merge |
| **Done** | Code + Lead | Issue closed; the Lead records learnings and report, renames its chat `DONE #N`; it's archived |

---

<p class="kicker">Process</p>

## Every change starts as a contract

<div class="cols">
<div>

```text
### Work
Users can export a report as CSV.

### Verifiable outcome
AC-1  Every visible column, in order
AC-2  Commas and quotes round-trip
AC-3  Product owner accepts names

### Gates
AC-1 | required | hard: test_csv_export
AC-2 | required | hard: test_csv_escaping
AC-3 | required | human: product owner
```

</div>
<div class="why">

**Why it matters**
- You approve **once, up front**: scope, boundaries and what "done" means.
- The Lead knows **exactly when it is finished**, so no gold-plating and no early stops.
- Eight standard sections, **checked automatically**. Any later edit changes the contract's fingerprint, so stale evidence is caught.
- It lives on the issue, so it **outlives every chat**.

</div>
</div>

---

<p class="kicker">Process</p>

<style scoped>img[alt~="diagram"] { max-height: 190px; } table { font-size: 20px; }</style>

## Done means proven, not claimed

![diagram](deck/diagrams/05-gates.svg)

| Gate | Decided by | Example |
|---|---|---|
| **Hard** | A deterministic local tool | New tests fail before the change and pass after |
| **Agentic** | An independent reviewer with a fixed rubric | "No unresolved correctness finding in the diff" |
| **Human** | A named person | Product owner approves the column names |

<div class="why">

**Why it matters**: agents tend to report success early. `queue` **refuses until every required criterion is proven**, review is never done by the builder, and **you weigh in only where the judgment is yours**. CI, premerge and merge are added by code on every change.

</div>

---

<p class="kicker">Process</p>

## Your board: everything in flight, at a glance

<div class="board">
<div><b>Not ready</b><span>#47 Dark mode<small>needs details</small></span></div>
<div><b>Ready</b><span>#42 CSV button<small>waits for #41</small></span></div>
<div><b>Running</b><span>#45 Settings page</span><span>#48 Audit log</span></div>
<div><b>Needs input</b><span class="you">#46 Pricing copy<small>waiting on you</small></span></div>
<div><b>Merging</b><span>#41 Export service<small>in CI</small></span><span>#49 Docs<small>queued</small></span></div>
<div><b>Completed</b><span class="ok">#39 Login fix</span><span class="ok">#40 Timeouts</span></div>
</div>

<div class="why">

**Why it matters**
- One GitHub Project board answers **"what's happening?"** without asking anyone.
- **Needs input** is your to-do list; everything else is moving without you.
- Lanes change **only through commands** that check the facts first. Nobody edits the board by hand.

</div>

---

<p class="kicker">Process</p>

## Autonomous inside the contract. You at its edge.

![diagram](deck/diagrams/09-input.svg)

<div class="cols">
<div>

**A decision, as it reaches you**

> **Large reports take 40 s to export.**
> **A. Stream the file**: starts instantly, small change.
> **B. Background job + email**: handles huge reports, more moving parts.
> **I'd take A**: it fixes what users feel today.

</div>
<div class="why">

**Why it matters**
- Inside its contract a Lead **decides and persists on its own**; at the edge it **stops and asks**, never guesses to keep moving.
- Questions open **in the Lead's chat**, with full context; the chat is renamed **`INPUT #N`** so you see who's waiting.
- You get **outcomes and a recommendation**, never auto-approved decisions or permissions.

</div>
</div>

---

<p class="kicker">Process</p>

<style scoped>table { font-size: 21px; }</style>

## Nothing starts without your go

| Rule | What it prevents |
|---|---|
| **Approve ≠ start.** Approval says the contract is right; your **go** per issue says spend agent time on it now | A backlog you approved launching all at once; parallel cost you didn't choose |
| **Re-discussing an issue pauses it first.** The Lead pauses, or the dispatch is held, until you confirm | A Lead building on a premise you're questioning |
| **Questions aren't decisions.** Thinking aloud gets answers, never actions | Work triggered by a passing thought |
| **Reports are tracked.** Every pause and completion is flagged until the Lead's report is recorded | Outcomes lost in a chat you never opened |

<div class="why">

**Why it matters**: a fast assistant is only useful if it never **runs ahead of you**. You can approve a backlog, think out loud, change your mind (`shelve`), and still decide exactly what runs. Only urgent, pre-reviewed fixes (a broken `main`, an actively exploited vulnerability) start on pickup, and you're told each time.

</div>

---

<p class="kicker">Process</p>

## Parallel work, single-file CI, run by code

![diagram](deck/diagrams/06-integration.svg)

<div class="why">

**Why it matters**
- Leads code **in parallel**; only the final validation runs **one PR at a time**.
- Once queued, **code owns the rest**: promotion, CI, premerge, merge, release. No Lead ever holds the line.
- Only proven work enters: a **stamp written by `queue`** authorizes a PR; a hand-added label is removed.
- A red run is **released back to its Lead** and the next PR starts at once. Waiting PRs use no runners.
- An **offline runner isn't a code failure**: the PR keeps its turn, reruns when runners return, and you get one notification issue.

</div>

---

<p class="kicker">Process</p>

<style scoped>table { font-size: 20px; } .why { font-size: 20px; }</style>

## Why one PR in CI at a time beats running them all at once

| | CI side by side | Single-file CI |
|---|---|---|
| **Is a green run still valid at merge?** | No: the first merge moves `main`, so every other green run is stale and must rerun | Yes: each run tests the exact `main` it merges into |
| **Runs cancelled mid-flight** | Often: updating a branch to the new `main` cancels the run in progress | Never: each run finishes uninterrupted |
| **Runner time** | Wasted on stale and cancelled runs; jobs fight for runners and time out | Spent once per change, on a result that counts |
| **State of `main`** | Can break when two "green" PRs conflict | Stays green: every merge was validated against it |

<div class="why">

**Why not GitHub's merge queue?** It exists only for organization repositories, and private ones need Enterprise Cloud. **This queue works on any repository**, including personal private ones, with labels and drafts you already have.

</div>

---

<p class="kicker">Process</p>

## A repository that maintains itself

![diagram](deck/diagrams/10-upkeep.svg)

<div class="why">

**Why it matters**
- Finished worktrees and branches **disappear on their own**. Nothing unmerged, uncommitted or still open is ever deleted.
- **Full runs on `main`** test every suite and tag each green commit as a preview; blessing one releases it without rerunning tests.
- A full-run failure **files a fix contract**; two failures in a row **freeze ordinary merges** until it is fixed.
- Finished Lead chats are **archived into Done** once they close; you delete them when you choose.
- **It learns**: every closure records what cost time and a proposed fix; a daily digest lets you pick the fixes worth making.
- Optional **dependency upkeep**: alerts and a report-only dashboard become ordinary contracts, never bot PRs.

</div>

---

<p class="kicker">In action</p>

## One request, a few moments of your time

![diagram](deck/diagrams/07-one-request.svg)

<div class="why">

**Why it matters**
- You **ask**, **approve** and **say go**. Branching, building, testing, CI, merging and reporting are handled.
- The issue keeps a **clean record**: the contract, your decisions, the final evidence.
- The Lead's chat keeps the play-by-play; once its report is recorded it is archived into Done for you to delete.

</div>

---

<p class="kicker">In action</p>

## More throughput, without collisions

![diagram](deck/diagrams/08-parallel.svg)

<div class="why">

**Why it matters**
- Each Lead works in **its own worktree and branch**, so parallel changes never overwrite each other.
- **Dependencies are respected**: #42 starts only once #41 is merged.
- You are **interrupted only for real decisions**, and you answer right in that Lead's chat.

</div>

---

<p class="kicker">Get started</p>

## Running on your repository in minutes

1. **Install the plugin**: *Chat: Install Plugin from Source* → `agdelarue/agentic-sdlc`
2. **Set up your repository**: ask the Project Assistant *"Set up agentic delivery in this repository."* Every step is previewed before anything changes.
3. **Ask for your first change**: approve the contract, say go, follow the Lead link, read the report.

<div class="why">

**Why it matters**: setup uses only what you already have: issue forms, a Project board, a ruleset and GitHub Actions on your existing runners.

</div>

---

<!-- _class: lead -->

## The value, in one sentence

# You state outcomes and make decisions. Agents deliver them in parallel, through gates GitHub enforces.

- Less supervision, more shipped
- Proof with every result
- A `main` that stays green
- Nothing new to run

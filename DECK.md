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
- CI runs collide, merges race, `main` breaks
- You chase agents for status

</div>
<div>

**What it costs you**

- Re-explaining context, again and again
- Untangling edits that stepped on each other
- Re-checking work that was "finished"
- Fixing a broken `main` instead of building
- Your attention, all day, on supervision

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
| **You stay in control** | Decisions come to you. Nothing approves or answers on your behalf. |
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
- The Lead role is **a skill any chat can load**, so it works reliably from one definition.

</div>

---

<p class="kicker">Process</p>

## Always know where everything stands

![diagram](deck/diagrams/04-lifecycle.svg)

<div class="why">

**Why it matters**
- Status lives on a **GitHub Project board** (Not ready, Ready, Running, Needs input, Merging, Completed), not in chat scrollback.
- **Needs input** shows you at a glance which issues are waiting on you.
- Finished worktrees and branches are **swept away automatically**: no clutter to clean up.

</div>

---

<p class="kicker">Process</p>

## Done means proven, not claimed

![diagram](deck/diagrams/05-gates.svg)

<div class="why">

**Why it matters**
- Agents tend to report success early. **Hard gates** (tests, CI) cannot be talked past.
- **Independent review** catches what tests miss, without the builder grading its own work.
- **You only weigh in where the judgment is genuinely yours.** Everything else is checked for you.

</div>

---

<p class="kicker">Process</p>

## Parallel work, single-file CI

![diagram](deck/diagrams/06-integration.svg)

<div class="why">

**Why it matters**
- Leads code **in parallel**; only the final validation runs **one PR at a time**.
- Waiting PRs sit as drafts, so they **use no runners** until their turn.
- On a red run the Lead **frees the turn first**, so one failure never blocks everyone else.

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

<p class="kicker">In action</p>

## One request takes two moments of your time

![diagram](deck/diagrams/07-one-request.svg)

<div class="why">

**Why it matters**
- You **ask** and you **approve**. Branching, building, testing, CI, merging and reporting are handled.
- The issue keeps a **clean record**: the contract, your decisions, the final evidence.
- The Lead's chat keeps the play-by-play, and is renamed `DONE #42` when you can delete it.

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
3. **Ask for your first change**: approve the contract, follow the Lead link, read the report.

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


---
marp: true
title: agentic-sdlc
description: Agentic delivery on the stack you already have
paginate: true
size: 16:9
style: |
  section {
    font-family: Inter, "Segoe UI", Helvetica, Arial, sans-serif;
    font-size: 26px;
    padding: 56px 72px;
    color: #1d2433;
    background: #ffffff;
  }
  h1 { color: #1d2433; font-size: 48px; }
  h2 { color: #3b6fd8; font-size: 38px; margin-bottom: 24px; }
  table { font-size: 24px; }
  th { background: #e8f0fe; }
  code { font-size: 0.85em; }
  blockquote { border-left: 6px solid #3b6fd8; color: #3a4252; font-size: 28px; }
  img[alt~="diagram"] {
    display: block; margin: 12px auto 24px; max-width: 100%; max-height: 330px;
    background: #ffffff; padding: 12px; border-radius: 10px;
  }
  section.lead { background: linear-gradient(135deg, #1d2a4a 0%, #3b6fd8 100%); color: #ffffff; }
  section.lead h1, section.lead h2, section.lead strong { color: #ffffff; }
  section.lead p { color: #dfe7fb; }
  .kicker { color: #7a8396; font-size: 18px; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: -12px; }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 40px; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# agentic-sdlc

## One assistant. Many delivery leads. Your existing stack.

Supervised, parallel, gated software delivery with GitHub Copilot and GitHub.

---

<p class="kicker">Problem</p>

## Agents can write code. Delivery is the hard part.

<div class="cols">
<div>

**Today**

- Work lives in chat history, then vanishes
- One agent juggles several changes
- "Done" means the model stopped talking
- CI runs overlap, merges race
- You chase agents for status

</div>
<div>

**What delivery needs**

- A durable record of every piece of work
- One owner and one workspace per change
- Done means gates passed, with evidence
- Integration protected by real checks
- You decide; agents do the rest

</div>
</div>

---

<p class="kicker">Value</p>

## You talk to one assistant. It runs delivery.

![diagram](deck/diagrams/01-idea.svg)

> You state outcomes and make decisions. The Project Assistant records the work and starts a Delivery Lead per issue. Leads build, validate, merge and report back.

---

<p class="kicker">Value</p>

## Built on what you already have

![diagram](deck/diagrams/02-stack.svg)

| Already there | What we add |
|---|---|
| Chats, sessions, worktrees, questions, skills | 1 agent, the Lead role, 8 skills |
| Issues, Projects, PRs, Actions, rulesets | Contract form, CI gate and queue, 4 small scripts |

No new service, scheduler or database.

---

<p class="kicker">Principles</p>

## Six rules everything follows

| | Principle | In practice |
|---|---|---|
| 1 | **GitHub is the record** | Every piece of work is an issue contract |
| 2 | **One owner per issue** | One Lead, one worktree, one branch |
| 3 | **You stay in control** | Decisions come to you; nothing answers for you |
| 4 | **Done is gated** | Required gates pass on the exact candidate |
| 5 | **GitHub enforces integration** | PR only, required `CI gate`, current `main` |
| 6 | **Evidence over narrative** | Claims are checked, not asserted |

---

<p class="kicker">Principles</p>

## Two roles, clear authority

![diagram](deck/diagrams/03-roles.svg)

- The **Project Assistant** frames, records and dispatches. It never blocks on background work, so it is always available to you.
- A **Delivery Lead** is a standard agent session that loads the Lead skill and owns one issue to completion.

---

<p class="kicker">Process</p>

## From request to done

![diagram](deck/diagrams/04-lifecycle.svg)

Every issue moves through six visible lanes on a GitHub Project: **Not ready → Ready → Running → Merging → Completed**, with **Needs input** when a decision is required. Finished worktrees and branches are swept away automatically.

---

<p class="kicker">Process</p>

## The contract defines done

![diagram](deck/diagrams/05-gates.svg)

Each acceptance criterion names its gate before work starts. Prefer **hard gates**; use **agentic** review and **human** decisions for what tools cannot judge. An agent's opinion never overrides a failed check.

---

<p class="kicker">Process</p>

## Integration GitHub can enforce

![diagram](deck/diagrams/06-integration.svg)

One PR in CI at a time. CI picks suites from the diff, and a single required `CI gate` decides. Before merging, the Lead proves the run tested the current `main`.

---

<p class="kicker">In action</p>

## One request, end to end

![diagram](deck/diagrams/07-one-request.svg)

You spend two moments: asking and approving. The issue holds the contract and the evidence; the Lead's chat holds the progress.

---

<p class="kicker">In action</p>

## Many at once, without collisions

![diagram](deck/diagrams/08-parallel.svg)

Independent issues run in parallel, each in its own chat and worktree. Dependent work waits until its prerequisite is merged. When a Lead needs you, you answer in its chat.

---

<p class="kicker">Get started</p>

## Three steps

1. **Install the plugin**: *Chat: Install Plugin from Source* → `agdelarue/agentic-sdlc`
2. **Set up your repository**: ask the Project Assistant *"Set up agentic delivery in this repository."* Each step is previewed before it applies.
3. **Ask for your first change**: approve the contract, follow the Lead link, read the report.

---

<!-- _class: lead -->

## In one sentence

# You state outcomes and make decisions. Agents deliver them, in parallel, through gates GitHub enforces.

Details: README · docs/principles.md · docs/process.md · docs/work-contract.md · docs/ci.md

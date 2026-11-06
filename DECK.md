---
marp: true
title: agentic-sdlc
description: Supervised agentic delivery on GitHub with one Project Assistant and many Delivery Leads
paginate: true
size: 16:9
style: |
  section {
    font-family: Inter, "Segoe UI", Helvetica, Arial, sans-serif;
    font-size: 25px;
    padding: 48px 64px;
    color: #1d2433;
    background: #ffffff;
  }
  h1 { color: #1d2433; font-size: 46px; }
  h2 { color: #3b6fd8; font-size: 36px; margin-bottom: 18px; }
  h3 { color: #5b6578; font-size: 26px; }
  strong { color: #1d2433; }
  table { font-size: 20px; }
  th { background: #e8f0fe; }
  code { font-size: 0.85em; }
  blockquote { border-left: 6px solid #3b6fd8; color: #3a4252; font-size: 26px; }
  img[alt~="diagram"] { display: block; margin: 0 auto; max-width: 100%; max-height: 400px; background: #ffffff; padding: 10px; border-radius: 10px; }
  img[alt~="tall"] { max-height: 560px; }
  section.lead { background: linear-gradient(135deg, #1d2a4a 0%, #3b6fd8 100%); color: #ffffff; }
  section.lead h1, section.lead h2, section.lead strong { color: #ffffff; }
  section.lead p { color: #dfe7fb; }
  section.divider { background: #f4f6fb; }
  section.divider h1 { color: #3b6fd8; }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 36px; }
  .small { font-size: 20px; color: #5b6578; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# agentic-sdlc

## One assistant. Many delivery leads. GitHub does the rest.

A GitHub Copilot plugin for supervised, continuous, agent-driven delivery:
from a conversation to merged, verified outcomes.

---

## The problem with "just ask the agent"

<div class="cols">
<div>

**What usually happens**

- Requests live in chat history, then vanish
- One agent juggles several changes in one checkout
- "Done" means the model stopped talking
- CI is optional, runs overlap, merges race, `main` drifts
- Questions get answered by guesswork
- Stale branches and worktrees pile up

</div>
<div>

**What we want instead**

- Every piece of work is a recorded **contract**
- Each change has **one owner** and its own workspace
- "Done" means **gates passed with evidence**
- Integration is **protected by GitHub**
- **You** make the decisions, and only those
- Cleanup happens **by itself**, safely

</div>
</div>

---

## The experience: you talk to one Project Assistant

![diagram](deck/diagrams/01-value.svg)

> You describe outcomes and make decisions. The Assistant records the work, dispatches a Delivery Lead per issue, and reports back. Leads run the whole build, PR, CI and merge loop and ask you only when it matters.

---

## What changes for you

| Instead of… | You get… |
|---|---|
| Re-explaining context every session | A GitHub issue contract that holds scope, gates and dependencies |
| Babysitting one agent at a time | Several Leads in parallel, each in its own chat and worktree |
| Reviewing whether "done" is true | Criterion-level evidence, a green `CI gate` and premerge proof |
| Untangling conflicting edits | One owner and one writer per issue, dependencies respected |
| Answering vague prompts | Real decisions, framed as outcomes with a recommendation |
| Cleaning up branches by hand | A guarded sweep that removes only finished work |

**Your job:** intent, approval, answers. **Everything else is mechanics.**

---

<!-- _class: divider -->

# Goals & principles

---

## Goals

1. **Continuous delivery by agents, supervised by a human**: many small outcomes flowing to `main`.
2. **GitHub-native**: issues, Projects, PRs, Actions and rulesets are the system of record. No extra service.
3. **Verifiable completion**: every outcome is accepted against explicit gates on the exact candidate.
4. **Safe parallelism**: independent work runs concurrently; dependent work waits for accepted prerequisites.
5. **Human attention where it matters**: decisions and permissions stay with you, in context.
6. **Portable**: installs into any repository, with any language and any test runner.

---

## Principles (1/2)

| # | Principle | In practice |
|---|---|---|
| 1 | **GitHub is the system of record** | Issues are contracts; no epic files, no shadow ledgers. |
| 2 | **One owner, one writer** | One Lead per issue, one worktree and branch, never silently transferred. |
| 3 | **Separated authority** | The Assistant frames and dispatches, Leads deliver. Nobody repairs another's state. |
| 4 | **Supervised, visible, interactive** | Every Lead is a chat you can open. The Assistant never blocks on sub-agents. Nothing answers for you. |
| 5 | **Evidence before conclusions** | Facts, hypotheses and unknowns are separated; numbers are justified. |
| 6 | **Acceptance is gated, not narrated** | Required gates with fixed pass rules; a completion claim is just a submission. |

---

## Principles (2/2)

| # | Principle | In practice |
|---|---|---|
| 7 | **Integration is protected by GitHub** | PR-only, diff-scoped CI, one stable `CI gate`, premerge against current `main`. |
| 8 | **Intent has a home** | Constitution, PRDs and specs define desired behavior; code is evidence. |
| 9 | **Real data is not scratch space** | Shared environments are read-only to agents without typed confirmation. |
| 10 | **Smallest sufficient change** | Remove before adding; larger architecture must buy a user-visible outcome. |
| 11 | **Bounded effort, honest reporting** | Three failed attempts means stop and ask; unmeasurable stays blank. |

<p class="small">Full text: docs/principles.md</p>

---

## The cast

![diagram tall](deck/diagrams/02-roles.svg)

---

## Who may do what

| | Human | Project Assistant | Delivery Lead |
|---|:-:|:-:|:-:|
| Decide intent, approve scope | ✅ | frames options | asks |
| Create issue contracts | — | ✅ | returns scope |
| Start Leads | — | ✅ | — |
| Lanes `Not ready` / `Ready` | — | ✅ before handoff | — |
| Lanes `Running` → `Completed` | — | — | ✅ own issue |
| Open PR, merge, close issue | — | — | ✅ own issue |
| Bounded checks | — | ✅ directly, short steps | ✅ its own choice of tooling |
| Bigger exploration (investigation, review, mockup) | — | frames it as an issue | delivers it |
| Answer questions & permissions | ✅ | — | — |

<p class="small">Roles describe responsibility. Enforcement comes from GitHub (rulesets, required checks) and native permissions.</p>

---

<!-- _class: divider -->

# The process

---

## A day in the life

![diagram tall](deck/diagrams/03-day.svg)

---

![bg right:42% contain](deck/diagrams/04-intake.svg)

## 1 · Intake: from request to contract

- **Framing** first: is it a defect, a real decision, or an outcome that already has an issue?
- Internal vocabulary is translated into what you would actually experience.
- Real choices come as 2–3 outcome-shaped options, always including the smallest one, with a recommendation.
- The contract is written, structure-checked, and becomes **Ready** only once you approve and select it.

---

## The work contract

<div class="cols">
<div>

Eight required sections, created from the issue form and checked by `sdlc_contract.py`:

1. **Work**: outcome, why, deliverable
2. **Boundaries**: in/out, paths, environments
3. **Verifiable outcome**: observable criteria
4. **Gates**: criterion-level evaluators
5. **References & dependencies**
6. **PR target**: the default branch
7. **Native execution policy**
8. **Escalation**: who decides, when to stop

</div>
<div>

Each gate is one row:

```text
Criterion | Consequence | Evaluator
  | Subject/inputs | Pass rule | Evidence

AC-1 | required | tests/test_export.py
  | head vs main | fails before, passes after
  | CI run link
AC-2 | required | independent review
  | PR diff at head | no open finding
  | verdict comment
```

The contract's SHA-256 is its **revision**.
Evidence cites it; amendments invalidate it.

</div>
</div>

---

## Planning with native GitHub structure

![diagram](deck/diagrams/05-planning.svg)

Parent = combined outcome · sub-issues = owned deliverables · blockers say *why* · milestones = release membership · parents never dispatch.

---

![bg right:40% contain](deck/diagrams/06-dispatch.svg)

## 2 · Dispatch: one Lead per issue

- Only **Ready**, executable issues with **accepted** blockers are eligible; grouping parents never dispatch.
- Existing ownership is reported, never duplicated.
- The `agent-taken` label reserves the issue and is read back before launch.
- A native `create_session` opens a **visible chat** in its **own worktree**.
- The new branch is bound to the issue in git config, so cleanup can find it later.
- You get the Lead's link immediately.

---

## The Lead is a role, not an agent

- Native `create_session` opens a **visible chat** with its own **Git worktree**, but it cannot select a custom agent.
- So the Lead's role ships as the **`sdlc-delivery-lead` skill**, and the launch prompt loads it, and reloads it after a context summary:

```text
Load the sdlc-delivery-lead skill first and follow it.
Reload the sdlc-delivery-lead skill after any context summary or after loading another skill,
before further delivery actions.
Deliver https://github.com/<owner>/<repo>/issues/42 at contract revision sha256:…
Never start another Delivery Lead.
Originating Project Assistant: <exact chat link>
```

- So a Delivery Lead is a **role, not an agent**: a standard agent session that loads the skill. One definition, nothing to drift.
- You can open the Lead chat at any time, read its full history and answer its questions there.

---

![bg right:38% contain](deck/diagrams/07-lanes.svg)

## Lanes: one status per issue

| Lane | Written by | Meaning |
|---|---|---|
| Not ready | Assistant | details or approval missing |
| Ready | Assistant | approved and selected |
| Running | Lead | executing, no PR yet |
| Needs input | Lead | genuine human wait |
| Merging | Lead | PR open: CI, repair, merge |
| Completed | Lead | gates verified, closed |

`agent-ready` = selected · `agent-taken` = reservation · a PR **immediately** means Merging · an ended turn never resets work to Ready.

---

## 3 · Delivery: the Lead's loop

![diagram](deck/diagrams/08-lead-loop.svg)

Evidence-only work (investigation, verification, review) completes **without** a PR, and never with an empty one.

---

## Gates & evidence

<div class="cols">
<div>

**What counts**

- Deterministic tests and tools first
- Independent, read-only judgment where needed, with a verdict per criterion
- A human decision when the contract says so
- Evidence tied to the **exact** candidate and contract revision

</div>
<div>

**What never counts**

- "Looks good" from the builder
- Green generic CI as proof of a specific outcome
- Skipped, canceled or stale results
- A pass rule weakened during the attempt
- Closed children as proof of the parent

</div>
</div>

Rework stays on the **same issue** and resumes the **same owner**; a new outcome is a new issue.

---

## 4 · Continuous integration on GitHub Actions

![diagram](deck/diagrams/09-ci.svg)

- The **full base…head diff** maps to areas; unmapped paths select **every** suite, so only reviewed config narrows CI.
- `CI gate` fails on any missing, failed, canceled or skipped **selected** job, and on unwired jobs.
- No label or comment can waive it.

---

## PR CI queue: one PR in CI at a time

![diagram](deck/diagrams/17-queue.svg)

Ready-to-validate PRs wait as **drafts labeled `queued-for-ci`**, oldest first; drafts allocate no CI jobs. `mark-ready` is the only way in, and yields if an older PR got there first. On red, the Lead frees the turn **before** repairing. Queue status stays in the Lead's chat, never on the issue.

---

## Premerge: tested against the main you merge into

![diagram](deck/diagrams/10-premerge.svg)

The run name records the immutable subject `CI <pr> <head> <base>`; the ruleset enforces "up to date" server-side too.

---

## Parallel delivery, safely

![diagram](deck/diagrams/11-parallel.svg)

Independent issues run **concurrently** in separate worktrees; dependent issues wait until their blockers are **accepted**.

---

## Human in the loop, without being the bottleneck

![diagram](deck/diagrams/12-input.svg)

Questions arrive **in context**, in the Lead's own chat; the Assistant only points you there. Nothing is auto-approved.

---

## 5 · Cleanup that runs itself: when

![diagram](deck/diagrams/16-cleanup-lifecycle.svg)

Every dispatch creates a worktree, which triggers a background sweep. Finished work is removed one dispatch later, and never by an agent.

---

## 5 · Cleanup that runs itself: what

![diagram](deck/diagrams/13-cleanup.svg)

Previews by default · one sweep at a time · stops if GitHub is unreachable · keeps primary, protected, dirty, locked, open or mismatched targets, each with a reason.

---

## Releases: exact commits, full validation

![diagram](deck/diagrams/14-release.svg)

A nightly run validates the latest `main` with every suite; a failure opens a triage issue.

`gh workflow run release.yml -f commit=<sha> -f tag=v1.2.3` · later merges never retarget X · an empty tag validates only · existing tags never move.

---

<!-- _class: divider -->

# Mechanics & installation

---

## What's in the box

![diagram](deck/diagrams/15-kit.svg)

<p class="small">Agent Plugins 1.0 layout · repository scripts use only the Python standard library, git and gh · managed files are replaced on upgrade, your config never is.</p>

---

## Getting started

<div class="cols">
<div>

**1 · Install the plugin**

```text
Chat: Install Plugin from Source
https://github.com/agdelarue/agentic-sdlc
```

or `copilot plugin install agdelarue/agentic-sdlc`

**2 · Bootstrap your repository**

> "Set up agentic delivery in this repository."

The Assistant previews each step before applying:
files → labels → Project → ruleset → hook → doctor.

</div>
<div>

**3 · Deliver**

> "Users need CSV export of reports."

- Approve the contract
- Follow the Lead link
- Answer when asked
- Read the completion report

Collaborators get the plugin recommended
through `.github/copilot/settings.json`.

</div>
</div>

---

## Deliberately not included

- **Unattended launching** or automatic ownership recovery: a human supervises the Assistant.
- **Tool-call hooks posing as enforcement**: GitHub rulesets and required checks enforce; roles guide.
- **Project-specific test environments**: repositories plug in their own per-issue disposable services.
- **Token or credit accounting** beyond what the harness exposes: unmeasurable stays blank.
- **Planning files as execution ledgers**: GitHub holds status; documents hold intent.

---

<!-- _class: lead -->

## The value, in one sentence

# You state outcomes and make decisions. One Project Assistant turns them into recorded, verifiable work, runs delivery in parallel, and brings back merged results with evidence.

docs/principles.md · docs/process.md · docs/work-contract.md · docs/ci.md · docs/installation.md

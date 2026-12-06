---
marp: true
title: SPLICE
description: A software factory to build code you can trust. Review proofs, not code.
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
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin: 10px 0 22px; }
  .two div { background: #fff4d6; border-left: 6px solid #c99a1a; border-radius: 10px; padding: 14px 22px; font-size: 21px; }
  .two strong { display: block; font-size: 28px; color: #1d2433; margin-bottom: 6px; }
  .uses { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 12px 0 22px; }
  .uses div { background: #f4f6fb; border-radius: 10px; padding: 12px 14px; font-size: 18px; color: #3a4252; }
  .uses strong { display: block; font-size: 21px; color: #1d2433; margin-bottom: 6px; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

<style scoped>
  section { justify-content: flex-start; padding-top: 60px; }
  h1 { font-size: 120px; letter-spacing: 0.06em; margin-bottom: 0; line-height: 1; white-space: nowrap; }
  h2 { font-size: 34px; margin-top: -14px; }
  .tag { font-size: 62px; font-weight: 800; color: #ffffff; margin: 80px 0 0; letter-spacing: 0.01em; line-height: 1.1; }
  .sum { font-size: 25px; line-height: 1.42; color: #dfe7fb; margin: 36px 0 0; max-width: 1136px; }
  .ben { display: flex; justify-content: space-between; margin-top: 40px; }
  .ben div { white-space: nowrap; font-size: 21px; font-weight: 700; color: #ffffff; display: flex; align-items: center; gap: 10px; }
  .ben b { flex: none; display: inline-block; width: 40px; height: 40px; border-radius: 50%; background: rgba(255,255,255,0.16); border: 1.5px solid rgba(255,255,255,0.55); color: #ffffff; text-align: center; line-height: 38px; font-size: 21px; }
  h1 img[alt="strands"] { height: 100px; width: auto; vertical-align: -6px; margin-left: 14px; opacity: 0.6; }
</style>

# SPLICE ![strands](deck/diagrams/splice-strands.svg)

## A software factory to build code you can trust.

<p class="tag">Review proofs, not code.</p>

<p class="sum">SPLICE turns what you want built into contracts, and contracts into proven, merged code. Agents work freely within each contract's boundaries, while the factory holds them to its proof and the record, so the codebase stays one you can trust, and every change one you can inspect.</p>

<div class="ben">
<div><b>S</b>Supervised</div>
<div><b>P</b>Parallel</div>
<div><b>L</b>Learning</div>
<div><b>I</b>Inspectable</div>
<div><b>C</b>Contract-bound</div>
<div><b>E</b>Evidence-gated</div>
</div>

---

<style scoped>
  section { padding-top: 26px; padding-bottom: 20px; }
  h2 { margin: 0 0 8px; font-size: 30px; white-space: nowrap; }
  img[alt="factory"] { display: block; height: 600px; width: auto; max-width: 100%; margin: 0 auto 8px; }
  .head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .head h2 { margin: 0; }
  .legend { font-size: 15px; color: #3a4252; white-space: nowrap; }
  .legend b { display: inline-block; width: 21px; height: 21px; border-radius: 50%; background: #3b6fd8; color: #fff; text-align: center; line-height: 21px; font-size: 12.5px; margin: 0 4px 0 9px; }
  .legend span:first-child b:first-child { margin-left: 0; }
</style>

<div class="head">

## The SPLICE Factory

<div class="legend"><span><b>S</b>Supervised <b>P</b>Parallel <b>L</b>Learning <b>I</b>Inspectable <b>C</b>Contract-bound <b>E</b>Evidence-gated</span></div>

</div>

![factory](deck/diagrams/splice-factory.svg)

---

<p class="kicker">The pain</p>

<style scoped>
  .pains { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 12px; }
  .pains div { background: #fff4ef; border-left: 6px solid #c0392b; border-radius: 10px; padding: 10px 14px; font-size: 17px; line-height: 1.33; color: #3a4252; }
  .pains strong { display: block; font-size: 21px; color: #1d2433; margin-bottom: 4px; }
  .sum { margin-top: 22px; background: #1d2a4a; color: #ffffff; border-radius: 10px; padding: 14px 22px; font-size: 22px; }
  .sum b { color: #ffffff; }
</style>

## Without structure, agent work erodes the codebase.

<div class="pains">
<div><strong>Drift</strong>Scope creeps mid-run; side changes ride along with the fix.</div>
<div><strong>Polluted context</strong>Long chats, stale plans and old delivery notes crowd out what the code should be.</div>
<div><strong>Docs rot</strong>Code changes faster than its docs; the next agent reads the stale docs as truth.</div>
<div><strong>Fake "done"</strong>Success reported early; tests skipped, weakened or never run.</div>
<div><strong>Review bottleneck</strong>No one can read every diff; the reviewer becomes the throttle and the weak point.</div>
<div><strong>Babysitting</strong>Watching sessions, chasing status, answering the same questions again.</div>
<div><strong>Collisions</strong>Agents share a checkout; parallel merges break <code>main</code>.</div>
<div><strong>Lost lessons</strong>Chats vanish; the same mistakes repeat and cost shows up after the fact.</div>
</div>

<div class="sum"><b>The result:</b> a codebase nobody fully trusts, harder to maintain with every change.</div>

---

<p class="kicker">What it takes</p>

<style scoped>
  .needs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 14px; }
  .needs div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 10px 16px; font-size: 17px; line-height: 1.33; color: #3a4252; }
  .needs strong { display: block; font-size: 22px; color: #1d2433; margin-bottom: 6px; line-height: 1.2; }
  .needs em { display: block; font-style: normal; margin-top: 6px; color: #2f5bb7; font-weight: 600; font-size: 15px; }
</style>

## What an effective software factory must guarantee

<div class="needs">
<div><strong>Bounded work</strong>Every change agreed up front: scope, boundaries, what done means, a budget. Written for you, not by you.<em>kills drift</em></div>
<div><strong>Verifiable work</strong>Done means proven per criterion, by something other than the builder's word.<em>kills fake "done"</em></div>
<div><strong>Docs that stay true</strong>Specs match the code at every merge; agents work from what the system is and should be.<em>kills docs rot, polluted context</em></div>
<div><strong>No collisions</strong>An isolated workspace per change, and one integration line that keeps <code>main</code> green.<em>kills collisions</em></div>
<div><strong>Human time for decisions only</strong>Shape the what, decide at the edges. No babysitting, no re-reading diffs.<em>kills the review bottleneck, babysitting</em></div>
<div><strong>A record and a loop</strong>Every delivery recorded and measured; the factory improves from evidence.<em>kills lost lessons</em></div>
</div>

---

<p class="kicker">What it takes</p>

<style scoped>
  .rec { display: grid; grid-template-columns: 1fr 150px 1fr; gap: 0; align-items: stretch; margin-top: 14px; }
  .rec .box { border-radius: 12px; padding: 14px 22px; font-size: 19px; line-height: 1.4; color: #3a4252; }
  .rec .what { background: #eef7ee; border: 2px solid #3c8d40; }
  .rec .how { background: #f3f7ff; border: 2px solid #3b6fd8; }
  .rec h3 { margin: 0 0 2px; font-size: 25px; color: #1d2433; }
  .rec .sub { font-size: 16px; color: #5b6578; margin-bottom: 8px; }
  .rec ul { margin: 0; padding-left: 20px; }
  .rec .tag { margin-top: 10px; font-weight: 700; font-size: 18px; }
  .rec .what .tag { color: #2e7d32; } .rec .how .tag { color: #2f5bb7; }
  .rec .link { display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; font-size: 15px; color: #5b6578; padding: 0 10px; }
  .rec .link b { font-size: 30px; color: #8a919c; line-height: 1; }
  .why { font-size: 19px; margin-top: 16px; }
</style>

## Two systems of record: what is built, and how it was delivered

<div class="rec">
<div class="box what">
<h3>The repository: the what</h3>
<div class="sub">What exists, or should</div>
<ul>
<li>The code</li>
<li>Specs: requirements with IDs and scenarios</li>
<li>Tests marked with those IDs</li>
<li>The constitution</li>
<li>Research folders: dated inputs, never authority</li>
</ul>
<div class="tag">Current state only. What agents read.</div>
</div>
<div class="link"><b>⇄</b>a contract names requirement IDs; its proof is their marked tests passing</div>
<div class="box how">
<h3>GitHub issues: the delivery</h3>
<div class="sub">How one change was agreed and delivered</div>
<ul>
<li>The contract and its approval</li>
<li>Decision records you accepted</li>
<li>Proofs, decisions at the edge</li>
<li>Closure report, learnings, usage</li>
<li>The PR, its checks, the merge</li>
</ul>
<div class="tag">Closed when done. What you audit.</div>
</div>
</div>

<div class="why">

**Why it matters**: delivery history is noise for the next agent. Old plans, abandoned options and superseded decisions mislead it. SPLICE keeps that history on the issue and keeps the repository about the present: specs hold no delivery notes, and a decision updates the spec it changes. A Lead gets its one contract; the specs and tests give it the rest.

</div>

---

<p class="kicker">How SPLICE is built</p>

<style scoped>
  .lev { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 10px; }
  .lev div { background: #f4f6fb; border-radius: 10px; padding: 12px 18px; font-size: 17.5px; line-height: 1.38; color: #3a4252; }
  .lev strong { display: block; font-size: 22px; color: #1d2433; margin-bottom: 4px; }
  .lev em { display: block; font-style: normal; margin-top: 8px; color: #2f5bb7; font-weight: 700; font-size: 17px; }
  .lev .own { background: #f4f1fb; border: 2px solid #7a5bc7; }
  .lev .own em { color: #5b3fa6; }
  .chain { display: grid; grid-template-columns: 1fr 26px 1fr 26px 1fr 26px 1fr; align-items: center; margin-top: 20px; }
  .chain div { background: #1d2a4a; color: #ffffff; border-radius: 10px; padding: 10px 14px; font-size: 17px; line-height: 1.3; text-align: center; min-height: 66px; display: flex; align-items: center; justify-content: center; }
  .chain div:last-child { background: #3b6fd8; }
  .chain span { text-align: center; font-size: 24px; color: #8a919c; }
</style>

## Three levers, one chain of trust

<div class="lev">
<div><strong>GitHub Copilot harness</strong>Agent sessions and sub-sessions, a Git worktree per session, skills, a model per Lead, messages between chats.<em>→ isolated agents, in parallel</em></div>
<div><strong>GitHub</strong>Issues and forms, a Project board, Actions, a required check, a ruleset, Renovate and Dependabot.<em>→ the record, the gate, the CI</em></div>
<div class="own"><strong>SPLICE's opinions</strong>Specs with requirement IDs and marked tests; contracts of five kinds with acceptance criteria and a budget; a CLI that enforces the lifecycle.<em>→ the verifiable what</em></div>
</div>

<div class="chain">
<div>You focus on the verifiable what</div><span>→</span>
<div>Every contract provably implemented</div><span>→</span>
<div>A codebase you trust, kept current</div><span>→</span>
<div>Confidence to run many Leads at once</div>
</div>


---

<p class="kicker">How work flows</p>

<style scoped>
  .flow { display: grid; grid-template-columns: 1fr 26px 1fr 26px 1fr 26px 1fr; align-items: stretch; margin-top: 10px; }
  .flow > div { border-radius: 10px; padding: 10px 14px; font-size: 16.5px; line-height: 1.33; color: #3a4252; }
  .flow strong { display: block; font-size: 19px; color: #1d2433; margin-bottom: 4px; }
  .flow small { display: block; margin-top: 6px; font-size: 14px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
  .flow .you, .flow .hitl { background: #fff4d6; border-top: 6px solid #c99a1a; }
  .flow .you small, .flow .hitl small { color: #8a6a10; }
  .flow .spec { background: #eef7ee; border-top: 6px solid #3c8d40; } .flow .spec small { color: #2e7d32; }
  .flow .afk { background: #f3f7ff; border-top: 6px solid #3b6fd8; } .flow .afk small { color: #2f5bb7; }
  .flow > span { display: flex; align-items: center; justify-content: center; color: #8a919c; font-size: 24px; }
  .why { font-size: 18.5px; margin-top: 16px; }
</style>

## You agree on the what. SPLICE writes the contracts.

<div class="flow">
<div class="you"><strong>Say what you want</strong>Talk to the Factory Assistant. It frames the problem, writes the contract and shows you a one-screen review card.<small>you + Assistant</small></div><span>→</span>
<div class="hitl"><strong>Decide it: <code>hitl-decide</code></strong>A Lead talks it through with you in plain chat, one topic at a time. Every decision is yours; you accept the decision record.<small>human in the loop</small></div><span>→</span>
<div class="spec"><strong>Specify it: <code>afk-spec</code></strong>A Lead writes the spec from your record; an independent review checks it matches. The spec is the agreed what.<small>away from keyboard</small></div><span>→</span>
<div class="afk"><strong>Build it: <code>afk-deliver</code></strong>Leads build the approved requirements alone and prove each one with its marked test.<small>away from keyboard</small></div>
</div>

<div class="why">

**Why it matters**: you never write a contract. Your time goes where judgment is needed, deciding the what; the rest runs without you. You review the card for research and decisions; spec, deliver and fix contracts trace to what you accepted, so the Assistant approves those contracts itself, and every start still needs your go. Writing good contracts is SPLICE's job, and it improves at it: every closure records cost and rework.

</div>

---

<p class="kicker">C · I · Contract-bound and inspectable</p>

<style scoped>img[alt~="diagram"] { max-height: 112px; margin: 2px auto 8px; } table { font-size: 15.5px; } td:first-child { width: 16%; white-space: nowrap; } .why { font-size: 17px; }</style>

## Specs say what to build. Tests prove it was built.

![diagram](deck/diagrams/13-specs.svg)

| Kind | Produces | Required proof |
|---|---|---|
| `afk-research` | One new `research/<date>-<slug>/` folder; it never chooses | A criterion naming the folder |
| `hitl-decide` | A decision record agreed with you; no PR | Your acceptance of the record |
| `afk-spec` | Spec changes only, from an accepted record or code truth | An independent review: the spec matches its source |
| `afk-deliver` | Code for approved requirement IDs, or no specified change | Each scenario's marked test passes: `spec-conformance` |
| `afk-fix` | A fix and its regression test | Fails before, passes after; restored IDs named |

<div class="why">

**Why it matters**: the specs record **the what**, in the repository; the issue records **its contractual delivery**. The Kind's prefix is the mode: `hitl-` works with you, `afk-` works alone. "Done" is a passing test per requirement (one `SHALL` each, with Given/When/Then scenarios), checked in the Lead's proof and in CI.

</div>


---

<p class="kicker">Specs stay true</p>

<style scoped>
  .rot { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 10px; }
  .rot div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 12px 18px; font-size: 17px; line-height: 1.38; color: #3a4252; }
  .rot .adopt { background: #eef7ee; border-color: #3c8d40; }
  .rot strong { display: block; font-size: 21px; color: #1d2433; margin-bottom: 6px; }
  .rot ul { margin: 0; padding-left: 18px; }
  .why { font-size: 18.5px; margin-top: 16px; }
</style>

## Docs that never rot: keeping specs true is part of the proof

<div class="rot">
<div><strong>Every behavior change carries its spec</strong><ul><li>Decided with you, specified, then built: <code>hitl-decide</code> → <code>afk-spec</code> → <code>afk-deliver</code></li><li>A spec change may touch nothing but specs</li><li>A feature turns <code>implemented</code> only with its marked tests passing</li><li>Leads resolve or record any drift in the area they touch</li></ul></div>
<div><strong>Code checks it, every time</strong><ul><li>The spec check runs in the Lead's proof and in CI on every PR</li><li>Schema, links, index coverage, requirement-to-test conformance</li><li>A delivery with no requirement IDs cannot touch a spec</li></ul></div>
<div class="adopt"><strong>Works on existing repositories</strong><ul><li>Touch it, convert it: legacy docs are listed, never failed</li><li>The first change to a document brings it to the spec format</li><li>Specs grow where the work happens, and get better the more areas you touch</li></ul></div>
</div>

<div class="why">

**Why it matters**: on most AI-driven projects, docs rot is the default: agents change code faster than anyone updates the docs, and the next agent trusts the stale docs. In SPLICE it is built in, not a chore you remember.

</div>

---

<p class="kicker">C · Contract-bound</p>

<style scoped>pre { font-size: 17px; line-height: 1.3; } .why { font-size: 21px; }</style>

## Every change runs on a contract SPLICE writes

<div class="cols">
<div>

```text
### Goal
Users can export a report as CSV.

### Kind
afk-deliver

### Boundaries
Decided:  quoted CSV, UTF-8 (decision record #57)
In scope: reports/export/, its tests
Out of scope: other formats, the report UI

### Acceptance criteria
AC-1  REPORT-EXPORT-1, -2 hold
      hard: spec-conformance
AC-2  Commas and quotes round-trip
      hard: test_csv_escaping

### References
Spec: reports/export.md · #57

### Tier and Budget
medium, 400
```

</div>
<div class="why">

**Why it matters**
- The Assistant **writes it for you**, from your conversation, a decision record or an approved spec.
- **Decided** carries your decisions: the Lead builds on them, never reopens them.
- Every criterion is **required** and names its judge: a test, a review, or you.
- **Checked automatically**; any later edit changes the contract's fingerprint, so stale evidence is caught.

</div>
</div>

---

<p class="kicker">Inside SPLICE</p>

<style scoped>
  .roles { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px; }
  .roles > div { border-radius: 12px; padding: 12px 20px; font-size: 18px; line-height: 1.38; color: #3a4252; }
  .roles .as { background: #f3f7ff; border-top: 6px solid #3b6fd8; }
  .roles .ld { background: #f3f7ff; border-top: 6px solid #0f8b8d; }
  .roles h3 { margin: 0 0 2px; font-size: 24px; color: #1d2433; }
  .roles .sub { font-size: 15.5px; color: #5b6578; margin-bottom: 6px; }
  .roles ul { margin: 0; padding-left: 20px; }
  .roles code { font-size: 0.82em; }
  .why { font-size: 19px; margin-top: 16px; }
</style>

## Two roles, each a dozen lines of skill

<div class="roles">
<div class="as">
<h3>SPLICE Factory Assistant</h3>
<div class="sub">The agent you talk to · owns contracts</div>
<ul>
<li>Writes every contract; shows you a review card for research and decisions</li>
<li>Approves spec, deliver and fix contracts itself: they trace to what you accepted</li>
<li>Asks <code>assistant.py status</code>; runs only what it allows</li>
<li>Dispatches a Lead only on your go</li>
<li>Answers Leads within what you delegated; brings the rest to you</li>
<li>Uses no sub-agents, so it is always free to listen</li>
<li>Never steers delivery, code, PRs or CI</li>
</ul>
</div>
<div class="ld">
<h3>Delivery Lead</h3>
<div class="sub">One per issue · own chat, worktree and branch</div>
<ul>
<li>Starts with <code>lead.py start</code>; runs only what <code>status</code> allows</li>
<li>Proves every requirement with its marked, passing test</li>
<li>Never edits a contract or a spec on its own authority</li>
<li><code>hitl-</code>: decides with you in plain chat, one topic at a time. <code>afk-</code>: works alone, pauses only when blocked</li>
<li>Done: <code>close</code> with learnings and a report, then <code>DONE #N</code></li>
</ul>
</div>
</div>

<div class="why">

**Why it matters**: the skills only say who you are and to ask the CLI. The rules of the lifecycle live in code, so a short prompt can't be followed loosely, and nothing drifts after a context summary.

</div>

---

<p class="kicker">Inside SPLICE</p>

<style scoped>
  .cmds { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 6px; }
  .cmds table { font-size: 16px; width: 100%; display: table; }
  .cmds td:first-child { white-space: nowrap; width: 30%; }
  .cmds h3 { margin: 0 0 6px; font-size: 20px; color: #1d2433; }
  .why { font-size: 18px; margin-top: 12px; }
</style>

## The commands agents run

<div class="cmds">
<div>

### Assistant: `assistant.py --issue N`

| Command | What it does |
|---|---|
| `status` | State, and the commands allowed now |
| `validate` | Checks a contract; writes nothing |
| `approve` | Records the approval of the exact revision: yours, or its own for traced kinds |
| `dispatch` | Reserves the issue, then records the Lead chat |
| `amend` | Replaces the contract with an approved revision |
| `shelve` | Back to Not ready, on your decision |
| `ack` | Settles a completion its Lead can't close |

</div>
<div>

### Lead: `lead.py --issue N`

| Command | What it does |
|---|---|
| `start` | Binds this worktree, checks the model: Running |
| `proof` | Records each criterion's evidence |
| `queue` | Submits the proven, pushed head: Merging |
| `watch` | Runs the lane until merged or released |
| `pause` · `resume` | To Needs input with your question, and back |
| `report` | Records the question sent to the Assistant |
| `complete` | `hitl-decide`: freezes the decision record you accepted |
| `close` | Learnings, usage and the final report |

</div>
</div>

<div class="why">

Each command prints **one JSON result**: exit 0 done, 2 **refused with a reason code**, 3 partial. GitHub Actions run the rest of the engine: the CI gate, the spec check and the learnings digest; a worktree hook runs cleanup.

</div>

---

<p class="kicker">Code runs the factory</p>

<style scoped>
  img[alt="cli"] { display: block; width: 100%; height: auto; margin: 6px 0 14px; }
  .why { font-size: 19px; }
</style>

## Every step is a command that checks before it acts

![cli](deck/diagrams/splice-cli.svg)

<div class="why">

**Why it matters**: agents forget long instructions and wander. Here the rules live in code: each command proves who runs it and where, re-reads the contract's exact revision and the issue's state, writes its record, then acts. Out of order, it refuses with a code and moves nothing. Any agent, or you, can ask `status` what is allowed next.

</div>

---

<p class="kicker">The splice</p>

<style scoped>img[alt~="diagram"] { max-height: 230px; } .why { font-size: 20px; }</style>

## Parallel work, a single CI lane, run by code

![diagram](deck/diagrams/06-integration.svg)

<div class="why">

**Why it matters**
- Leads code **in parallel**; only the final validation runs in **a single CI lane**, one PR at a time.
- Once queued, **code owns the rest**: promotion, CI, premerge, merge, release. No Lead ever holds the line.
- Only proven work enters: a **stamp written by `queue`** authorizes a PR; a hand-added label is removed.
- A red run is **released back to its Lead** and the next PR starts at once. Waiting PRs use no runners.
- An **offline runner isn't a code failure**: the PR keeps its turn, reruns when runners return, and you get one notification issue.

</div>


---

<p class="kicker">The splice</p>

<style scoped>
  .lane { display: grid; grid-template-columns: 190px 1fr; gap: 14px; align-items: center; margin: 10px 0; }
  .lane .lab { font-size: 17px; line-height: 1.3; color: #5b6578; }
  .lane .lab b { display: block; font-size: 20px; color: #1d2433; }
  .steps { display: flex; align-items: center; gap: 8px; flex-wrap: nowrap; }
  .steps div { background: #f3f7ff; border: 1.5px solid #9db6ea; border-radius: 9px; padding: 7px 11px; font-size: 15.5px; line-height: 1.3; color: #1d2433; }
  .steps div small { display: block; color: #5b6578; font-size: 13px; }
  .steps .ok { background: #eef7ee; border-color: #3c8d40; }
  .steps .ko { background: #fff4ef; border-color: #c0392b; }
  .steps .gate { background: #efe9fb; border-color: #7a5bc7; }
  .steps span { color: #8a919c; font-size: 20px; }
  .steps i { font-style: normal; font-size: 13px; font-weight: 700; color: #2e7d32; }
  .steps i.r { color: #c0392b; }
  .why { font-size: 18.5px; margin-top: 14px; }
</style>

## Two speeds of CI: fast merges, a release that stays healthy

<div class="lane"><div class="lab"><b>Every PR</b>fast gate, one at a time</div>
<div class="steps"><div>CI scope<small>maps changed paths to suites</small></div><span>→</span><div>Selected fast suites<small>only what the diff touches</small></div><span>→</span><div class="gate">CI gate<small>the one required check</small></div><span>→</span><div class="ok">Merge<small>into <code>main</code></small></div></div></div>

<div class="lane"><div class="lab"><b>Every few hours</b>full run of <code>main</code> (default 4 h)</div>
<div class="steps"><div>Untested head<small>at most once per interval</small></div><span>→</span><div>Every suite<small>slow ones included</small></div><span>→</span><i>green</i><div class="ok">Preview tag<small><code>vX.Y.Z-preview.N</code></small></div><span>→</span><div class="ok">Release<small>bless, no rerun</small></div></div></div>

<div class="lane"><div class="lab"></div>
<div class="steps" style="margin-left: 372px"><i class="r">red</i><div class="ko">Failure contract<small>filed automatically</small></div><span>→</span><div class="ko">A Lead fixes it<small>dispatched on pickup; its PR goes first</small></div></div></div>

<div class="why">

**Why it matters**: a single CI lane is only as fast as each run. PRs run only the suites their diff selects, so merges stay quick; the full run checks everything out of the merge path. A red full run becomes a contract a Lead picks up without waiting for your go, its fix jumps the line, and two red runs in a row freeze ordinary merges. **Release health maintains itself.**

</div>

---

<p class="kicker">L · Learning</p>

<style scoped>
  .loop { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0; margin-top: 14px; }
  .loop > div { position: relative; background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 10px 14px; margin-right: 26px; font-size: 16.5px; line-height: 1.35; color: #3a4252; }
  .loop > div:not(:last-child)::after { content: "→"; position: absolute; right: -24px; top: 38%; color: #8a919c; font-size: 22px; }
  .loop > div:last-child { margin-right: 0; background: #eef7ee; border-color: #3c8d40; }
  .loop .you { background: #fff4d6; border-color: #c99a1a; }
  .loop strong { display: block; font-size: 20px; color: #1d2433; margin-bottom: 4px; }
  .loop small { display: block; margin-top: 6px; color: #5b6578; font-size: 14px; }
  .back { margin: 10px 26px 0; border: 2px dashed #8a919c; border-top: none; height: 18px; border-radius: 0 0 12px 12px; }
  .backlab { text-align: center; font-size: 15px; color: #5b6578; margin-top: 4px; }
  .why { font-size: 18.5px; margin-top: 14px; }
</style>

## Every delivery teaches the factory

<div class="loop">
<div><strong>Close</strong>The Lead records what cost time or tokens, the evidence, and a proposed fix with its owner.<small>Even "none" is recorded, with usage per run</small></div>
<div><strong>Digest</strong>A daily workflow gathers new learnings into one issue, grouped by category.<small>No agent, no contract</small></div>
<div><strong>Triage</strong>The Assistant groups duplicates and proposes the fixes worth making, with owner, size and order.</div>
<div class="you"><strong>You pick</strong>Only the fixes you choose become contracts, approved and dispatched like any work.</div>
<div><strong>Project layer</strong>The fix lands in the project's own skills, instructions, tools, tests, config or CI suites.</div>
</div>
<div class="back"></div>
<div class="backlab">the next deliveries run on the improved factory</div>

<div class="why">

**Why it matters**: the factory improves from measured friction, not opinions, and you stay in charge of every change. Contracts sharpen too: tiers and budgets are sized from the recorded usage and rework of comparable deliveries. SPLICE core is never edited in the repository: what only SPLICE can fix arrives later as a SPLICE release, through dependency upkeep.

</div>

---

<p class="kicker">L · Learning</p>

<style scoped>
  .tracks { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; margin-top: 12px; }
  .tracks > div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 12px 18px; font-size: 17px; line-height: 1.38; color: #3a4252; }
  .tracks .sec { background: #fff4ef; border-color: #c0392b; }
  .tracks .own { background: #f4f1fb; border-color: #7a5bc7; }
  .tracks strong { display: block; font-size: 22px; color: #1d2433; margin-bottom: 2px; }
  .tracks .sub { font-size: 14.5px; color: #5b6578; margin-bottom: 6px; }
  .tracks ul { margin: 0; padding-left: 18px; }
  .why { font-size: 18.5px; margin-top: 16px; }
</style>

## The stack stays current, SPLICE included

<div class="tracks">
<div class="sec"><strong>Security</strong><div class="sub">Dependabot and malware alerts, read every Assistant turn</div>
<ul><li>Each alert becomes a security issue</li><li>Malware and actively exploited: dispatched on pickup, reported to you</li><li>Fix deadlines from 1 day (malware) to 180 (low)</li></ul></div>
<div><strong>Upgrades</strong><div class="sub">A daily Renovate dashboard, report only</div>
<ul><li>One upgrade issue per ecosystem, at release planning</li><li>Releases younger than 7 days held back</li><li>Proof: the ecosystem's tests pass and each major's upgrade guide is addressed</li></ul></div>
<div class="own"><strong>SPLICE itself</strong><div class="sub">A dependency like any other</div>
<ul><li>The installed release is pinned; Renovate tracks new ones</li><li>Always a whole release, on your go, with the release notes</li><li>One contract upgrades the kit and adapts the project layer</li></ul></div>
</div>

<div class="why">

**Why it matters**: detection is automated, but bots never open PRs that compete for the lane. Every update is a contract, proven and merged through the single CI lane like any other work, so the stack never drifts out of support and no update reaches <code>main</code> unproven.

</div>

---

<p class="kicker">Code runs the factory</p>

<style scoped>table { font-size: 18.5px; } td:first-child { width: 17%; white-space: nowrap; } td:nth-child(2) { width: 27%; }</style>

## The machinery runs on its own

| When | Machinery | What it guarantees |
|---|---|---|
| Every command | Lifecycle CLIs | No step out of order; every step recorded on the issue |
| Every PR | `CI gate`, the required check | Nothing reaches `main` unproven; one PR in CI at a time |
| Every push, hourly | Full runs | Every suite on `main`; green commits become previews; red files a fix contract |
| Daily | Learnings Digest | What each delivery taught, gathered for you to pick fixes |
| Daily | Dependency Dashboard, Dependabot | Upgrades and vulnerabilities, **SPLICE's own releases included**, become contracts you choose |
| Every new worktree | Cleanup hook | Finished worktrees and branches removed; nothing unmerged is touched |
| Every chat | `doctor` | The factory checks itself; anything missing is completed with you |
| Always | Ruleset | No direct push, no force push, no way around the gate |

---

<p class="kicker">Get started</p>

## Running on your repository in minutes

1. **Install the plugin**: `copilot plugin install agdelarue/splice`, or in VS Code *Chat: Install Plugin from Source* → `agdelarue/splice`
2. **Chat with the SPLICE Factory Assistant** in your repository: it checks what is in place and completes the setup with you. Every step is previewed before anything changes.
3. **Ask for your first change**: approve the contract, say go, follow the Lead link, read the report.

<div class="why">

**Why it matters**: setup uses only the platforms' native building blocks: issue forms, a Project board, a ruleset and GitHub Actions. From then on every chat starts with the same check, so the factory stays complete.

</div>

---

<!-- _class: lead -->

## Appendix

# The previous deck, for review

Slides 3 to 32 of the earlier version, in their original order, minus those moved into the main deck: the contract, specs, CLI enforcement, CI lane, machinery and get started slides.

---

<p class="kicker">SPLICE</p>

<style scoped>
  section { padding-top: 34px; }
  h2 { margin: 0 0 4px; }
  img[alt="splice line"] { display: block; width: 100%; height: auto; margin: 0 0 10px; }
  .props { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
  .props div { background: #f3f7ff; border-top: 5px solid #3b6fd8; border-radius: 8px; padding: 8px 10px; font-size: 14.5px; line-height: 1.3; color: #3a4252; }
  .props b { display: inline-block; background: #3b6fd8; color: #fff; border-radius: 50%; width: 26px; height: 26px; text-align: center; line-height: 26px; font-size: 15px; margin-right: 6px; }
  .props strong { font-size: 16.5px; color: #1d2433; }
  .props p { margin: 6px 0 0; }
</style>

## Many strands, one proven line

![splice line](deck/diagrams/splice-line.svg)

<div class="props">
<div><b>S</b><strong>Supervised</strong><p>Nothing starts without your go; decisions outside a contract come back to you.</p></div>
<div><b>P</b><strong>Parallel</strong><p>One Lead per issue, each in its own worktree and branch, as many at once as the work allows.</p></div>
<div><b>L</b><strong>Learning</strong><p>Every delivery is measured and teaches the factory; you pick the fixes.</p></div>
<div><b>I</b><strong>Inspectable</strong><p>Every contract, decision, proof and learning is recorded on the issue.</p></div>
<div><b>C</b><strong>Contract-bound</strong><p>Scope, gates, model and budget agreed up front; Leads act freely within them.</p></div>
<div><b>E</b><strong>Evidence-gated</strong><p>Done means proven per criterion, then spliced into <code>main</code> through one CI lane.</p></div>
</div>

---

<p class="kicker">The problem</p>

## Agents produce fast. Trusting what they produce is still on you.

<div class="cols">
<div>

**What happens today**

- Work lives in chat history and gets lost
- One agent juggles several changes at once
- "Done" means the model stopped talking
- Long procedures are followed loosely
- Nobody fully reviews it all: debt and slop pile up

</div>
<div>

**What it costs you**

- Re-explaining context, again and again
- Untangling edits that stepped on each other
- Re-checking work that was "finished"
- Process drift you only notice later
- Cleaning up after work that looked finished

</div>
</div>

---

<p class="kicker">The promise</p>

## Talk to one SPLICE Factory Assistant. Get proven, merged outcomes.

![diagram](deck/diagrams/01-idea.svg)

<div class="why">

**Why it matters**
- You spend your time on **decisions**, not on supervising agents.
- Work **keeps moving in parallel** while you do something else.
- Every result arrives **with proof**: the PR, the green checks, the evidence per criterion.

</div>

---

<p class="kicker">S · Your role</p>

<style scoped>.two { grid-template-columns: repeat(3, 1fr); gap: 18px; } .two div { font-size: 19px; } .two strong { font-size: 24px; } .why { font-size: 19.5px; }</style>

## Your bandwidth is the scarce resource. SPLICE spends it only where it matters.

<div class="two">
<div><strong>1 · Shape and approve the contract</strong>What gets done, why, its boundaries, budget, and the gates that define done. Then say go. This is where your time has the most leverage.</div>
<div><strong>2 · Decide at the edge</strong>Only when a Lead runs out of contract: a gap, a boundary to move, a budget reached. It comes to you with options and a recommendation.</div>
<div><strong>3 · Review proof, if it's yours</strong>Hard and agentic gates prove every criterion. You review only where the contract names you in a human gate.</div>
</div>

<div class="why">

**Everything else stays off your plate**: no babysitting, no status chasing, no re-checking "done". You delegate what the Assistant may decide for you, a waiting Lead shows as **`INPUT #N`**, and every outcome comes back as a recorded report with evidence. Fewer interactions, each with maximum impact.

</div>

---

<p class="kicker">At a glance</p>

## What you get

<div class="stats">
<div><b>1</b>Factory Assistant to talk to, always available</div>
<div><b>1</b>Lead per issue, as many in parallel as you need</div>
<div><b>6</b>lanes on one board show where everything stands</div>
<div><b>3</b>kinds of gates define done: hard, agentic, human</div>
<div><b>1</b>required check guards <code>main</code></div>
<div><b>0</b>new services to run, host or pay for</div>
</div>

---

<p class="kicker">The stack</p>

## Built on GitHub Copilot and GitHub. Nothing new to run.

![diagram](deck/diagrams/02-stack.svg)

<div class="why">

**Why it matters**
- **No new service** to host, secure or pay for: no server, scheduler or database.
- Enforcement comes from **GitHub's own permissions, rulesets and required checks**.
- Your work stays **plain GitHub issues and PRs**. Stop using the plugin and nothing is locked in.

</div>

---

<p class="kicker">The factory floor</p>

## A Factory Assistant that always listens. Leads that own the outcome.

![diagram](deck/diagrams/03-roles.svg)

<div class="why">

**Why it matters**
- The Factory Assistant runs **no background sub-agents**, so it is never stuck while you wait. You can steer it at any moment.
- Each Lead **owns one issue end to end**: nothing gets lost between hand-offs, and you know who to ask.
- Each role is **a few lines of skill plus a CLI**: the rules live in code, not in long prompts.

</div>

---

<style scoped>img[alt~="diagram"] { max-height: 110px; }</style>

<p class="kicker">The line</p>

## From request to done, in five stages

![diagram](deck/diagrams/04-lifecycle.svg)

| Stage | Who | What happens |
|---|---|---|
| **Contract** | Factory Assistant + you | Framed, written as an issue contract, validated; your approval recorded on its exact revision |
| **Dispatch** | Factory Assistant, on your go | Reserved; a Lead starts in its own chat and worktree, bound to the issue |
| **Build** | Lead | Implements, then records proof of every required criterion |
| **Splice** | Code | Single CI lane: one PR in CI at a time, premerge against current `main`, merge |
| **Done** | Code + Lead | Issue closed; the Lead records learnings and report, renames its chat `DONE #N`; it's archived |

---

<p class="kicker">The line</p>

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
- Lanes change **only through the SPLICE CLI**, which checks the facts first. Nobody edits the board by hand.

</div>

---

<p class="kicker">S · Supervised</p>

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

<p class="kicker">S · Supervised</p>

<style scoped>img[alt~="diagram"] { max-height: 130px; } blockquote { font-size: 18px; } .why { font-size: 19px; }</style>

## Autonomous inside the contract. You at its edge.

![diagram](deck/diagrams/09-input.svg)

<div class="cols">
<div>

**A decision, as it reaches you**

> **CSV export p95 is 40 s; the gateway times out at 30 s.**
> **A. Stream the response**: first byte under 1 s, constant memory; one endpoint changes.
> **B. Async job + emailed link**: no size limit; adds a job queue, file storage and email.
> **Recommend A**: covers 99% of current exports (up to 1M rows) within the timeout; B only if larger reports appear.

</div>
<div class="why">

**Why it matters**
- Inside its contract a Lead **decides and persists on its own**; at the edge it **stops and asks**, never guesses to keep moving.
- Questions come to the **Factory Assistant**, with the Lead's full context: it answers **within the authority you delegated**, or brings you options and a recommendation (left).
- **Budget reached** is an edge too: the Lead pauses with progress and an estimate; extend or stop.

</div>
</div>

---

<p class="kicker">S · Supervised</p>

<style scoped>table { font-size: 21px; } td:first-child { width: 36%; }</style>

## You choose what the Factory Assistant may decide for you

By default, every question a Lead can't settle within its contract comes to you. You can hand some of those decisions to the Factory Assistant with one chat message that names the scope.

| Your message to the Assistant | The Assistant then decides | Still yours |
|---|---|---|
| *(none)* | Nothing alone: it brings you each question with options and a recommendation | Everything |
| "Decide technical choices for issues under #40." | Technical questions inside those contracts | Scope, product behavior, new work |
| "Approve dependency upgrades, and extend budgets by up to 50%." | Those approvals and budget extensions | Everything else |

<div class="why">

**Why it matters**: you stop being the bottleneck without losing control. Each decision the Assistant makes this way is recorded with a link to your message, and reported in its next reply. Starting new work, and changing scope, product intent, safety or real data, always need your explicit say.

</div>

---

<p class="kicker">C · Example contract · research</p>

<style scoped>
  section { padding: 30px 56px 26px; }
  h2 { font-size: 30px; margin: 14px 0 8px; }
  .issue { border: 1px solid #d0d7de; border-radius: 10px; background: #ffffff; font-size: 13.5px; line-height: 1.33; color: #1f2328; overflow: hidden; }
  .issue .head { background: #f6f8fa; border-bottom: 1px solid #d0d7de; padding: 7px 14px; font-size: 17px; font-weight: 700; }
  .issue .head span { color: #59636e; font-weight: 400; }
  .issue .head i { font-style: normal; font-size: 11px; font-weight: 600; color: #ffffff; background: #1a7f37; border-radius: 10px; padding: 1px 8px; margin-left: 8px; vertical-align: middle; }
  .issue b { display: block; font-size: 11.5px; font-weight: 800; letter-spacing: 0.05em; text-transform: uppercase; color: #1f2328; margin-bottom: 1px; }
  .issue .meta { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; padding: 6px 14px; border-bottom: 1px solid #eaeef2; background: #fbfcfd; }
  .issue .body { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; padding: 6px 14px 2px; }
  .issue .sec { margin-bottom: 6px; }
  .issue ul { margin: 0; padding-left: 18px; } .issue li { margin: 0; }
  .issue .gates { padding: 0 14px 8px; }
  .issue table { display: table; width: 100%; table-layout: fixed; font-size: 12px; margin: 0; }
  .issue th, .issue td { padding: 2px 6px; white-space: normal; vertical-align: top; }
  .issue th { background: #f6f8fa; font-size: 11px; }
  .issue th:nth-child(1) { width: 7%; } .issue th:nth-child(2) { width: 10%; } .issue th:nth-child(3) { width: 21%; }
  .issue th:nth-child(4) { width: 22%; } .issue th:nth-child(5) { width: 24%; } .issue th:nth-child(6) { width: 16%; }
  .hard { background: #ddf4ff; color: #0550ae; border-radius: 4px; padding: 0 4px; font-weight: 700; }
  .soft { background: #fff8c5; color: #7d4e00; border-radius: 4px; padding: 0 4px; font-weight: 700; }
  .caption { font-size: 16px; color: #3a4252; margin-top: 8px; }
</style>

## A research contract: evidence, no code change

<div class="issue">
<div class="head">Recommend a vector store for semantic search <span>#57</span><i>Ready</i></div>
<div class="meta"><div><b>Outcome</b>evidence</div><div><b>Spec relation</b>none</div><div><b>PR target</b>none (evidence only)</div><div><b>Tier</b>high</div><div><b>Model</b>claude-opus-5.5</div><div><b>Budget (AI credits)</b>1,000</div></div>
<div class="body">
<div>
<div class="sec"><b>Work</b>Choose the vector store for semantic search over the support-ticket corpus, so the search feature (#60) is built on a measured choice. Deliverable: a recommendation report with benchmark data, posted on this issue.</div>
<div class="sec"><b>Verifiable outcome</b><ul><li>AC-1 Each candidate measured on the sample: p95 query latency, recall@10 against exact search, index build time, memory.</li><li>AC-2 Every factual claim in the report cites a primary source.</li><li>AC-3 Candidates compared on cost, latency, operations and migration effort, ending in one recommendation.</li><li>AC-4 @agdelarue accepts the recommendation.</li></ul></div>
</div>
<div>
<div class="sec"><b>Boundaries</b>In: pgvector, Qdrant and Weaviate, self-hosted in local Docker, on the anonymized 100k-document sample. Out: managed or paid services, paid licenses, production data, any repository change. Allowed: one separate review session on <code>gpt-6.1-sol</code> for the AC-2 source review.</div>
<div class="sec"><b>References and dependencies</b>Search requirements, §2 (p95 under 100 ms). Parent: #55 Semantic search. Blocks #60. No blockers.</div>
</div>
</div>
<div class="gates"><b>Gates</b><table><tr><th>Criterion</th><th>Consequence</th><th>Evaluator</th><th>Subject/inputs</th><th>Pass rule</th><th>Evidence</th></tr><tr><td>AC-1</td><td>required</td><td><span class="hard">hard:</span> bench/run.py</td><td>100k sample, 3 candidates, same host</td><td>all four metrics per candidate; a rerun lands within 5%</td><td>script and raw CSV</td></tr><tr><td>AC-2</td><td>required</td><td><span class="hard">hard:</span> link checker</td><td>links in the report</td><td>every link resolves</td><td>checker output</td></tr><tr><td>AC-2</td><td>required</td><td><span class="soft">agentic:</span> read-only source review</td><td>report against its cited sources</td><td>no unsupported claim</td><td>verdict comment</td></tr><tr><td>AC-3</td><td>required</td><td><span class="soft">agentic:</span> trade-off rubric</td><td>final report</td><td>every rubric item rated; none "missing"</td><td>verdict comment</td></tr><tr><td>AC-4</td><td>required</td><td><span class="soft">human:</span> @agdelarue</td><td>final report</td><td>explicit acceptance</td><td>approval comment link</td></tr></table></div>
</div>

---

<p class="kicker">C · Example contract · delivery</p>

<style scoped>
  section { padding: 30px 56px 26px; }
  h2 { font-size: 30px; margin: 14px 0 8px; }
  .issue { border: 1px solid #d0d7de; border-radius: 10px; background: #ffffff; font-size: 13.5px; line-height: 1.33; color: #1f2328; overflow: hidden; }
  .issue .head { background: #f6f8fa; border-bottom: 1px solid #d0d7de; padding: 7px 14px; font-size: 17px; font-weight: 700; }
  .issue .head span { color: #59636e; font-weight: 400; }
  .issue .head i { font-style: normal; font-size: 11px; font-weight: 600; color: #ffffff; background: #1a7f37; border-radius: 10px; padding: 1px 8px; margin-left: 8px; vertical-align: middle; }
  .issue b { display: block; font-size: 11.5px; font-weight: 800; letter-spacing: 0.05em; text-transform: uppercase; color: #1f2328; margin-bottom: 1px; }
  .issue .meta { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; padding: 6px 14px; border-bottom: 1px solid #eaeef2; background: #fbfcfd; }
  .issue .body { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; padding: 6px 14px 2px; }
  .issue .sec { margin-bottom: 6px; }
  .issue ul { margin: 0; padding-left: 18px; } .issue li { margin: 0; }
  .issue .gates { padding: 0 14px 8px; }
  .issue table { display: table; width: 100%; table-layout: fixed; font-size: 12px; margin: 0; }
  .issue th, .issue td { padding: 2px 6px; white-space: normal; vertical-align: top; }
  .issue th { background: #f6f8fa; font-size: 11px; }
  .issue th:nth-child(1) { width: 7%; } .issue th:nth-child(2) { width: 10%; } .issue th:nth-child(3) { width: 21%; }
  .issue th:nth-child(4) { width: 22%; } .issue th:nth-child(5) { width: 24%; } .issue th:nth-child(6) { width: 16%; }
  .hard { background: #ddf4ff; color: #0550ae; border-radius: 4px; padding: 0 4px; font-weight: 700; }
  .soft { background: #fff8c5; color: #7d4e00; border-radius: 4px; padding: 0 4px; font-weight: 700; }
  .caption { font-size: 16px; color: #3a4252; margin-top: 8px; }
</style>

## A delivery contract: one PR, proven before merge

<div class="issue">
<div class="head">Per-key rate limiting <span>#58</span><i>Ready</i></div>
<div class="meta"><div><b>Outcome</b>pull-request</div><div><b>Spec relation</b>delivers</div><div><b>PR target</b>main</div><div><b>Tier</b>medium</div><div><b>Model</b>gpt-6.1-sol</div><div><b>Budget (AI credits)</b>400</div></div>
<div class="body">
<div>
<div class="sec"><b>Work</b>Implement per-key rate limiting as specified, so one client can no longer starve the others during traffic spikes. Deliverable: the middleware and its spec-marked tests, merged to <code>main</code>.</div>
<div class="sec"><b>Verifiable outcome</b><ul><li>AC-1 A key over its limit gets 429 with a <code>Retry-After</code> header in seconds.</li><li>AC-2 Limits apply per API key and reset each minute; other keys are unaffected.</li><li>AC-3 Added latency stays within 2 ms at p95.</li><li>AC-4 API-RATE-1 to API-RATE-4 hold: every scenario has a passing test marked with its ID, and the feature is <code>implemented</code>.</li></ul></div>
</div>
<div>
<div class="sec"><b>Boundaries</b>In: <code>src/api/middleware/</code>, <code>tests/api/</code>, config defaults. Out: per-plan quotas, UI, gateway configuration, changes to existing clients' behavior. No production data.</div>
<div class="sec"><b>Requirement IDs · Spec references</b>API-RATE-1, API-RATE-2, API-RATE-3, API-RATE-4 · <code>docs/product-specs/api/rate-limits.md#per-key-rate-limiting</code></div>
<div class="sec"><b>References and dependencies</b>Blocked by #41 (key store): a technical prerequisite, the limiter reads keys from it.</div>
</div>
</div>
<div class="gates"><b>Gates</b><table><tr><th>Criterion</th><th>Consequence</th><th>Evaluator</th><th>Subject/inputs</th><th>Pass rule</th><th>Evidence</th></tr><tr><td>AC-1</td><td>required</td><td><span class="hard">hard:</span> tests/api/test_rate_limit.py</td><td>candidate head vs main</td><td>new tests fail on main, pass at head</td><td>test output</td></tr><tr><td>AC-2</td><td>required</td><td><span class="hard">hard:</span> same tests, fake clock</td><td>59 s, 60 s and two-key cases</td><td>every case passes</td><td>test output</td></tr><tr><td>AC-3</td><td>required</td><td><span class="hard">hard:</span> bench/api_latency.py</td><td>10k requests, head vs main, same host</td><td>p95 delta at most 2 ms</td><td>benchmark output</td></tr><tr><td>AC-4</td><td>required</td><td><span class="hard">hard:</span> spec-conformance</td><td>API-RATE-1 to API-RATE-4</td><td><code>splice_specs.py --contract</code> passes; each scenario's marked test fails on main, passes at head</td><td>spec check and test output</td></tr></table></div>
</div>
<p class="caption">Same template, checked by <code>validate</code> before you approve. Research leans on <span class="soft">agentic</span> and <span class="soft">human</span> gates; delivery is <span class="hard">hard</span>-gated down to each requirement of its spec. One criterion can have several gates (AC-2 in #57).</p>

---

<p class="kicker">C · Contract-bound</p>

<style scoped>table { font-size: 21px; } .why { font-size: 20px; }</style>

## The right model and budget for each contract

| Tier | For | Model | Budget range (AI credits) |
|---|---|---|---|
| **low** | Wording, guidance and small changes | Your fast model | 25 – 200 |
| **medium** | Features and fixes, the usual default | Your default model | 150 – 800 |
| **high** | Key decisions and hard problems | Your strongest model, high effort | 250 – 3,500 |

<div class="why">

**Why it matters**
- The Factory Assistant proposes **tier and budget per contract**, sized from comparable deliveries, and explains the figure; you approve them with the contract.
- `start` **refuses to run a Lead on another model** than its contract names.
- At its budget a Lead **pauses with progress and an estimate**: you extend or stop, or the Assistant does within the authority you delegated.
- Every closure **records usage** (credits, model calls, time, rework), mirrored to the board, so budgets calibrate over time.

</div>

---

<p class="kicker">E · Evidence-gated</p>

<style scoped>img[alt~="diagram"] { max-height: 190px; } table { font-size: 20px; }</style>

## Done means proven, not claimed

![diagram](deck/diagrams/05-gates.svg)

| Gate | Decided by | Example |
|---|---|---|
| **Hard** | A deterministic local tool | New tests fail before the change and pass after |
| **Agentic** | An independent reviewer with a fixed rubric | "No unresolved correctness finding in the diff" |
| **Human** | A named GitHub account, by its own comment | `human: @alice` approves the column names |

<div class="why">

**Why it matters**: agents tend to report success early. `queue` **refuses until every required criterion is proven**, review is never done by the builder, and **you weigh in only where the judgment is yours**. CI, premerge and merge are added by code on every change.

</div>

---

<p class="kicker">P · Parallel</p>

## More throughput, without collisions

![diagram](deck/diagrams/08-parallel.svg)

<div class="why">

**Why it matters**
- Each Lead works in **its own worktree and branch**, so parallel changes never overwrite each other.
- **Dependencies are respected**: #42 starts only once #41 is merged.
- You are **interrupted only for real decisions**, and they reach you through the Factory Assistant.

</div>

---

<p class="kicker">The splice</p>

<style scoped>table { font-size: 20px; } .why { font-size: 20px; }</style>

## Why a single CI lane beats running them all at once

| | CI side by side | Single CI lane |
|---|---|---|
| **Is a green run still valid at merge?** | No: the first merge moves `main`, so every other green run is stale and must rerun | Yes: each run tests the exact `main` it merges into |
| **Runs cancelled mid-flight** | Often: updating a branch to the new `main` cancels the run in progress | Never: each run finishes uninterrupted |
| **Runner time** | Wasted on stale and cancelled runs; jobs fight for runners and time out | Spent once per change, on a result that counts |
| **State of `main`** | Can break when two "green" PRs conflict | Stays green: every merge was validated against it |

<div class="why">

**On GitHub Enterprise Cloud?** GitHub's merge queue gives the same guarantee server-side, for organization repositories: public on any plan, private on Enterprise Cloud. The single CI lane is for **every other repository**, including personal private ones, with nothing extra to run. Handing the lane to merge queue where available is planned ([#1](https://github.com/agdelarue/splice/issues/1)).

</div>

---

<p class="kicker">L · Learning</p>

<style scoped>img[alt~="diagram"] { max-height: 150px; } .three { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin: 6px 0 16px; } .three div { background: #f4f6fb; border-radius: 10px; padding: 10px 14px; font-size: 17.5px; color: #3a4252; } .three strong { display: block; font-size: 21px; color: #1d2433; margin-bottom: 4px; }</style>

## It measures itself and gets better with every delivery

![diagram](deck/diagrams/12-loop.svg)

<div class="three">
<div><strong>Measured</strong>Every delivery records AI credits, model calls, active and elapsed time, rework cycles and budget pauses, mirrored to the board.</div>
<div><strong>Learned</strong>Every closure records what cost time or went wrong, with evidence and a proposed fix owned by a project skill, instruction, tool, test or workflow.</div>
<div><strong>Improved</strong>The fixes you choose ship as ordinary contracts into your project layer: new and sharper project skills, instructions, tools and tests. Budgets calibrate from recorded usage.</div>
<div><strong>Upgraded</strong>SPLICE itself is a dependency: the daily dashboard lists new releases, and you take a whole release as one contract. Your repository never edits SPLICE's core.</div>
</div>

<div class="why">

**Why it matters**: the factory adapts to your project instead of staying as configured on day one, and it keeps up with SPLICE as SPLICE improves. It gets cheaper and more reliable with use, and you decide every change.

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

<p class="kicker">Beyond software</p>

## Software first, and any project that lives in files

<div class="uses">
<div><strong>Software</strong>Features, fixes, refactors. Gates: tests, CI, independent review.</div>
<div><strong>Whitepaper</strong>Research questions in parallel, then drafting. Gates: cited sources, coverage review, your sign-off.</div>
<div><strong>Proposal or deck</strong>Sections owned by separate Leads. Gates: links, rendering, reviewer rubric.</div>
<div><strong>Investigation</strong>Evidence-only work: findings and a verdict, no change merged.</div>
</div>

<div class="why">

**Why it matters**: software is the factory's main line, but the discipline (agreed outcome, independent proof, one owner per piece) works wherever the output is versioned files. Evidence-only work ends in a recorded verdict instead of a pull request.

</div>

---

<p class="kicker">Principles</p>

<style scoped>table { font-size: 21px; } td:nth-child(2) { white-space: nowrap; text-align: center; font-weight: 700; color: #3b6fd8; }</style>

## Seven rules, each one protecting you

| Principle | | Why you care |
|---|---|---|
| **GitHub is the record** | C | Work survives closed chats, context limits and restarts. Anyone can see it. |
| **One owner per issue** | P · I | Clear accountability. No two agents editing the same thing. |
| **You stay in control** | S | Nothing starts without your go. Decisions come to you; nothing approves or answers on your behalf. |
| **Done is gated** | E | "Finished" means proven. You stop re-checking agent claims. |
| **GitHub enforces integration** | E | `main` stays green because a required check guards it, not good intentions. |
| **Evidence over narrative** | E | You get links to proof, not confident summaries. |
| **The process improves itself** | L | Every closure teaches the factory; you choose which fixes ship. |

---

<p class="kicker">Limits</p>

<style scoped>table { font-size: 21px; } td:first-child { width: 30%; }</style>

## What SPLICE does not do

| It does not | Instead |
|---|---|
| **Launch work unattended** | Leads start only on your go, from the Factory Assistant's chat. There is no scheduler. |
| **Run a server-side queue** | The CI lane advances on the next CLI command or a Lead's `watch`; with no command running, queued work waits. |
| **Sandbox agents** | The CLIs keep agents consistent; GitHub rulesets, required checks and native permissions enforce integration. |
| **Provide test environments** | Give Leads a repository command for per-issue services; each issue's must be isolated. |
| **Account beyond the harness** | Usage comes from the Copilot session log; when it can't be read, usage is recorded as partial, never guessed. |

---

<!-- _class: lead -->

<style scoped>h1 { font-size: 40px; line-height: 1.25; } li { font-size: 24px; }</style>

## SPLICE, in one sentence

# You approve contracts and review proofs. Agents deliver in parallel and splice proven work into `main`.

- **S**upervised: nothing starts without your go
- **P**arallel: more done at once
- **L**earning: better with every delivery, and you choose the fixes
- **I**nspectable: every decision, proof and learning on record
- **C**ontract-bound: never past what you approved
- **E**vidence-gated: proof with every result, no slop, no debt

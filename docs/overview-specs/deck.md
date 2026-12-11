---
type: overview-spec
summary: "The whole SPLICE solution as Marp presentation slides."
covers: ["docs/constitution.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/dependency-upkeep.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/test-plan.md"]
---

<!--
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
-->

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
<div class="hitl"><strong>Decide it, if open: <code>hitl-decide</code></strong>Only when something is undecided: a Lead talks it through with you in plain chat, one topic at a time. Every decision is yours; you accept the decision record.<small>human in the loop</small></div><span>→</span>
<div class="spec"><strong>Specify it: <code>afk-spec</code></strong>A Lead writes the spec from your decision record or what you already accepted; an independent review checks it matches. The spec is the agreed what.<small>away from keyboard</small></div><span>→</span>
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
<div><strong>Every behavior change carries its spec</strong><ul><li>Specified, then built: <code>afk-spec</code> → <code>afk-deliver</code>, after <code>hitl-decide</code> only when something is undecided</li><li>A spec change may touch nothing but specs</li><li>A feature turns <code>implemented</code> only with its marked tests passing</li><li>Leads resolve or record any drift in the area they touch</li></ul></div>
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
<li>Asks <code>splice.py assistant status</code>; runs only what it allows</li>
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
<li>Starts with <code>splice.py lead start</code>; runs only what <code>status</code> allows</li>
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

### Assistant: `splice.py assistant --issue N`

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

### Lead: `splice.py lead --issue N`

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
<div class="steps"><div>Untested head<small>at most once per interval</small></div><span>→</span><div>Every suite<small>slow ones included</small></div><span>→</span><i>green</i><div class="ok">Preview tag<small><code>vX.Y.Z-preview.N</code></small></div><span>→</span><div class="ok">Release<small>promote, no rerun</small></div></div></div>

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
<ul><li>The repository pins one release; Renovate tracks new ones</li><li>Always a whole release, on your go, with the release notes</li><li>One PR moves the pin and SPLICE's files, its workflows included, and adapts the project layer</li></ul></div>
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

1. **Install the plugin once per machine, from any directory**: run `copilot plugin marketplace add agdelarue/splice`, then `copilot plugin install splice@splice`; or in VS Code use [this marketplace install link](https://vscode.dev/redirect?url=vscode%3A%2F%2Fchat-plugin%2Finstall%3Fsource%3Dagdelarue%252Fsplice%26plugin%3Dsplice) and confirm the marketplace and plugin.
2. **Run `/splice-init` in each repository** to set it up. Every step is previewed before anything changes.
3. **Chat with the SPLICE Factory Assistant** in your repository: it checks what is in place and completes the setup with you.
4. **Ask for your first change**: approve the contract, say go, follow the Lead link, read the report.

<div class="why">

**Why it matters**: setup uses only the platforms' native building blocks: issue forms, a Project board, a ruleset and GitHub Actions. From then on every chat starts with the same check, so the factory stays complete.

</div>

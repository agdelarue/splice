---
marp: true
type: design-spec
summary: "The whole SPLICE solution as Marp presentation slides."
covers: ["docs/constitution.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/delivery-lead.md", "docs/product-specs/factory/dependency-upkeep.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/test-plan.md", "docs/technical-specs/factory/ci-queue.md", "docs/technical-specs/factory/cleanup-sweep.md", "docs/technical-specs/factory/command-line.md", "docs/technical-specs/factory/delivery-records.md"]
---

<!--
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
  pre { font-size: 21px; line-height: 1.35; }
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
  h1 + p { position: absolute; top: 70px; left: 72%; margin: 0; }
  img[alt="strands"] { height: 100px; width: auto; opacity: 0.6; }
</style>

# SPLICE

![strands](deck/diagrams/splice-strands.svg)

The delivery examples use the installed 0.39.0 pin. In the 0.40.0 kit, [Exploration](idea-to-design.md)
replaces decision-only work: publish a reviewed comparison or keep nothing, without authorizing a build.

## A software factory to build code you can trust.

<p class="tag">Review proofs, not code.</p>

<p class="sum">The goal: help you and AI discover what is worth building, deliver it and learn from use. You steer the product. For delivery, agents work within approved contracts and prove each change before it merges.</p>

<div class="ben">
<div><b>S</b>Supervised</div>
<div><b>P</b>Parallel</div>
<div><b>L</b>Learning</div>
<div><b>I</b>Inspectable</div>
<div><b>C</b>Contract-bound</div>
<div><b>E</b>Evidence-gated</div>
</div>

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
<div><strong>Collisions</strong>Agents and teammates share a checkout; parallel merges break <code>main</code>.</div>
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
<div><strong>Intent and implementation</strong>Approved features may be unbuilt. Delivery proves implemented behavior with passing marked tests.<em>helps spot drift</em></div>
<div><strong>No collisions</strong>An isolated workspace per change, and one integration line that keeps <code>main</code> green.<em>kills collisions</em></div>
<div><strong>Human time for decisions only</strong>Shape the what, decide at the edges. No babysitting, no re-reading diffs.<em>kills the review bottleneck, babysitting</em></div>
<div><strong>A record and a loop</strong>Every delivery recorded and measured; the factory improves from evidence.<em>kills lost lessons</em></div>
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
<li>Specs: overview, product and technical</li>
<li>Tests marked with requirement IDs</li>
<li>The constitution</li>
<li>Research folders: dated inputs, never authority</li>
</ul>
<div class="tag">Current state only. What agents read.</div>
</div>
<div class="link"><b>⇄</b>delivery links each requirement it builds to passing marked tests</div>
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
<div class="own"><strong>SPLICE's opinions</strong>Specs with requirement IDs and marked tests; contracts of six Kinds with acceptance criteria, a Tier and a Budget; one CLI that enforces the lifecycle.<em>→ the verifiable what</em></div>
</div>

<div class="chain">
<div>You focus on the verifiable what</div><span>→</span>
<div>Every completed contract proven against its criteria</div><span>→</span>
<div>A codebase you trust, kept current</div><span>→</span>
<div>Confidence to run many Leads at once</div>
</div>

---

<p class="kicker">How work flows</p>

<style scoped>
  .flow { display: grid; grid-template-columns: 1fr 26px 1fr 26px 1fr 26px 1fr; align-items: stretch; margin-top: 10px; }
  .flow > div { border-radius: 10px; padding: 10px 14px; font-size: 16px; line-height: 1.32; color: #3a4252; }
  .flow strong { display: block; font-size: 19px; color: #1d2433; margin-bottom: 4px; }
  .flow small { display: block; margin-top: 6px; font-size: 14px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; }
  .flow .you, .flow .hitl { background: #fff4d6; border-top: 6px solid #c99a1a; }
  .flow .you small, .flow .hitl small { color: #8a6a10; }
  .flow .spec { background: #eef7ee; border-top: 6px solid #3c8d40; } .flow .spec small { color: #2e7d32; }
  .flow .afk { background: #f3f7ff; border-top: 6px solid #3b6fd8; } .flow .afk small { color: #2f5bb7; }
  .flow > span { display: flex; align-items: center; justify-content: center; color: #8a919c; font-size: 24px; }
  .why { font-size: 18px; margin-top: 14px; }
</style>

## You agree on the what. SPLICE writes the contracts.

<div class="flow">
<div class="you"><strong>Say what you want</strong>Talk to the Factory Assistant. It frames the problem, files the contract in Draft and shows you its review card.<small>you + Assistant</small></div><span>→</span>
<div class="hitl"><strong>Decide or shape it, if open</strong><code>hitl-decide</code>: a Lead talks an open choice through with you, one topic at a time, until you accept its decision record. <code>hitl-spec</code>: you shape the spec text yourself with a Lead.<small>human in the loop</small></div><span>→</span>
<div class="spec"><strong>Specify it: <code>afk-spec</code></strong>A Lead writes the spec from your decision record or what you already accepted; an independent review checks it matches. A <code>hitl-spec</code> skips this step.<small>away from keyboard</small></div><span>→</span>
<div class="afk"><strong>Build it: <code>afk-deliver</code></strong>Leads build the approved requirements alone and prove each one with its marked test. A narrow fix goes straight to <code>afk-fix</code>.<small>away from keyboard</small></div>
</div>

<div class="why">

**Why it matters**: you never write a contract. Your time goes where judgment is needed, deciding the what; the rest runs without you. You approve research, decision and spec-shaping contracts from their card; spec, deliver and fix contracts that trace to what you accepted the Assistant approves itself, and every start still needs your go. Writing good contracts is SPLICE's job, and it improves at it: every closure records cost and rework.

</div>

---

<p class="kicker">C · I · Contract-bound and inspectable</p>

<style scoped>img[alt~="diagram"] { max-height: 128px; margin: 0 auto 4px; } table { font-size: 14.5px; } td:first-child { width: 15%; white-space: nowrap; } .why { font-size: 16.5px; padding: 6px 20px; }</style>

## Specs describe intent. Delivery proves what was built.

![diagram](deck/diagrams/13-specs.svg)

| Kind | Produces | Required proof |
|---|---|---|
| `afk-research` | One new `research/<date>-<slug>/` folder; it never chooses | A criterion naming the folder |
| `hitl-decide` | A decision record agreed with you; no PR | Your acceptance of the record |
| `hitl-spec` | Spec changes you shape with a Lead in its chat | Your acceptance of the final spec diff on the proven head |
| `afk-spec` | Spec changes only, from an accepted source or code truth | An independent review: the spec matches its source |
| `afk-deliver` | Code for approved requirement IDs, or no specified change | Passing marked tests for every scenario delivered, or proof no specified behavior changes |
| `afk-fix` | A narrow fix, its missing requirements and a regression test | Fails before, passes after; restored or added IDs named |

<div class="why">

**Why it matters**: `hitl-` works with you; `afk-` works alone. Completing a spec contract can leave approved requirements unbuilt. Delivery must prove each requirement it implements, scenario by scenario.

</div>

---

<p class="kicker">Specs stay true</p>

<style scoped>
  .lvl { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 8px; }
  .lvl > div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 10px 16px; font-size: 15.5px; line-height: 1.34; color: #3a4252; }
  .lvl .ov { background: #fff4d6; border-color: #c99a1a; }
  .lvl .tech { background: #f4f1fb; border-color: #7a5bc7; }
  .lvl strong { display: block; font-size: 20px; color: #1d2433; }
  .lvl code { font-size: 0.8em; }
  .lvl .sub { font-size: 13.5px; color: #5b6578; margin-bottom: 4px; }
  .lvl em { display: block; font-style: normal; margin-top: 6px; color: #2f5bb7; font-weight: 700; font-size: 14.5px; }
  .lvl .ov em { color: #8a6a10; } .lvl .tech em { color: #5b3fa6; }
  .fmt { display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; margin-top: 12px; align-items: stretch; }
  .fmt pre { margin: 0; font-size: 13.5px; line-height: 1.32; border-radius: 10px; }
  .fmt .why { font-size: 15.5px; margin: 0; padding: 8px 18px; }
</style>

## A spec level for each reader, one format the spec check enforces

<div class="lvl">
<div class="ov"><strong>Overview</strong><div class="sub"><code>docs/design-specs/</code> · the level people read</div>Freeform prose, diagrams, examples and slides, like this deck. Each page lists in <code>covers</code> the specs it describes; it holds no requirements, describes today and labels the rest planned.<em>Why: people need the whole picture, not hundreds of requirements.</em></div>
<div><strong>Product specs</strong><div class="sub"><code>docs/product-specs/&lt;domain&gt;/</code> · what a user observes</div>Features with a status (<code>proposed</code>, <code>approved</code>, <code>implemented</code>), each grouping requirements with stable IDs. The detailed, mechanical level contracts deliver.<em>Why: the agreed what, precise enough to test.</em></div>
<div class="tech"><strong>Technical specs</strong><div class="sub"><code>docs/technical-specs/&lt;domain&gt;/</code> · contracts, data, invariants</div>The same format for what users never see; each lists in <code>implements</code> the product requirement IDs it realizes.<em>Why: what must stay true beneath the surface when the code changes.</em></div>
</div>

<div class="fmt">

```markdown
## Report export
Status: approved

### REPORT-EXPORT-1: Quoted fields

WHEN a field holds a comma, the export SHALL quote it.

#### Scenario: comma in a name

Given a customer named "Doe, Jane",
When the report is exported,
Then the name field reads "Doe, Jane" in quotes.
```

<div class="why">

**The format**: a stable ID heading, exactly one mandatory statement in an EARS form as shown above, and named Given/When/Then scenarios. Tests carry the ID: `@pytest.mark.spec("REPORT-EXPORT-1")`.

**Detailed specs win**: where an overview page disagrees with a product or technical spec, it is corrected in the same PR; the spec check lists every page covering a changed spec.

</div>
</div>

---

<p class="kicker">Specs stay true</p>

<style scoped>
  .rot { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 10px; }
  .rot div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 12px 18px; font-size: 16.5px; line-height: 1.36; color: #3a4252; }
  .rot .adopt { background: #eef7ee; border-color: #3c8d40; }
  .rot strong { display: block; font-size: 21px; color: #1d2433; margin-bottom: 6px; }
  .rot ul { margin: 0; padding-left: 18px; }
  .why { font-size: 18.5px; margin-top: 16px; }
</style>

## Checking for drift between intent and implementation

<div class="rot">
<div><strong>Every behavior change carries its spec</strong><ul><li>Specified, then built: <code>afk-spec</code> or <code>hitl-spec</code> → <code>afk-deliver</code>, after <code>hitl-decide</code> only when something is undecided</li><li>A spec contract touches only the specs and the README entry page</li><li>A feature turns <code>implemented</code> only with its marked tests passing</li><li>Leads resolve or record any drift in the area they touch</li></ul></div>
<div><strong>Code checks it, every time</strong><ul><li>The spec check runs in the Lead's proof and in CI whenever a PR touches the specs</li><li>Schema, links, index coverage, requirement-to-test conformance</li><li>A delivery naming no requirement IDs changes no specified behavior</li><li>A reworded numbered <code>implemented</code> feature needs an independent review saying it still mirrors the code</li><li>An existing unnumbered feature may keep its status without IDs or tests only on an independent cleanup review: every behavior's meaning stays unchanged</li></ul></div>
<div class="adopt"><strong>Works on existing repositories</strong><ul><li>Touch it, convert it: legacy docs are listed, never failed</li><li>The first change to a document brings it to the spec format</li><li>Specs grow where the work happens, and get better the more areas you touch</li></ul></div>
</div>

<div class="why">

**Why it matters**: the spec check looks for test markers on new or changed implemented features. The Lead must show passing runs for delivered behavior. Unchanged older features can still lack proof.

</div>

---

<p class="kicker">C · Contract-bound</p>

<style scoped>
  .cc { display: grid; grid-template-columns: 1.12fr 1fr; gap: 34px; align-items: center; margin-top: 4px; }
  img[alt="contract"] { display: block; width: 100%; height: auto; }
  .why { font-size: 20px; }
</style>

## Every change runs on a contract SPLICE writes

<div class="cc">
<div>

![contract](deck/diagrams/contract-card.svg)

</div>
<div class="why">

**Why it matters**
- The Assistant **writes it for you**, from your conversation, a decision record or an approved spec, in six sections.
- **Decided** carries your decisions: the Lead builds on them, never reopens them.
- Every criterion is **required** and names its judge: a test (`hard`), an independent review (`agentic`), or you (`human`).
- **Checked automatically**; any later edit changes the contract's revision, so stale approval and proof are caught.

</div>
</div>

---

<p class="kicker">Inside SPLICE</p>

<style scoped>
  .roles { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px; }
  .roles > div { position: relative; border-radius: 12px; padding: 12px 20px; font-size: 17.5px; line-height: 1.36; color: #3a4252; }
  .roles .as { background: #f3f7ff; border-top: 6px solid #3b6fd8; }
  .roles .ld { background: #f3f7ff; border-top: 6px solid #0f8b8d; }
  .roles h3 { margin: 0 0 2px; font-size: 24px; color: #1d2433; }
  .roles .sub { font-size: 15.5px; color: #5b6578; margin-bottom: 6px; }
  .roles ul { margin: 0; padding-left: 20px; }
  .roles code { font-size: 0.82em; }
  .roles .note { position: absolute; right: 20px; bottom: 4px; font-size: 12px; font-weight: 700; text-align: right; }
  .roles .as .note { color: #8053a6; }
  .roles .ld .note { color: #0f8b8d; }
  .why { font-size: 19px; margin-top: 16px; }
</style>

## Two roles, short skills, the rules in code

<div class="roles">
<div class="as">
<h3>SPLICE Factory Assistant</h3>
<div class="sub">The agent you talk to · owns contracts</div>
<ul>
<li>Writes every contract, files it in Draft and shows you its review card</li>
<li>You approve research, decisions and spec shaping; it approves itself the spec, deliver and fix contracts that trace to what you accepted</li>
<li>Asks <code>splice.py assistant status</code>; runs only what it allows</li>
<li>Dispatches a Lead only on your go</li>
<li>Answers Leads from existing authority; points you to a Lead waiting on you</li>
<li>Uses no sub-agents, so it is always free to listen; never steers a delivery</li>
</ul>
<div class="note">custom agent + <code>splice-factory-assistant</code> skill</div>
</div>
<div class="ld">
<h3>Delivery Lead</h3>
<div class="sub">One per issue · own chat, worktree and branch</div>
<ul>
<li>Starts with <code>splice.py lead start</code>; runs only what <code>status</code> allows</li>
<li>Proves each requirement it implements with passing marked tests</li>
<li>Never edits a contract or a spec on its own authority</li>
<li><code>hitl-</code>: works with you in plain chat, one topic at a time. <code>afk-</code>: works alone</li>
<li>Asks you only in five cases: changed intent, wider boundaries, no convergence, more Budget, a <code>human:</code> sign-off</li>
<li>Done: <code>close</code> with learnings and a report, then <code>Done #N &lt;title&gt;</code></li>
</ul>
<div class="note">generic agent + <code>splice-delivery-lead</code> skill</div>
</div>
</div>

<div class="why">

**Why it matters**: the skills only say who you are and to ask the CLI. The rules of the lifecycle live in code, so a short prompt can't be followed loosely, and nothing drifts after a context summary.

</div>

---

<p class="kicker">Inside SPLICE</p>

<style scoped>
  .cmds { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 4px; }
  .cmds table { font-size: 14px; width: 100%; display: table; }
  .cmds td, .cmds th { padding: 3px 10px; }
  .cmds td:first-child { white-space: nowrap; width: 28%; }
  .cmds h3 { margin: 0 0 4px; font-size: 19px; color: #1d2433; }
  .why { font-size: 16.5px; margin-top: 10px; padding: 6px 20px; }
</style>

## The commands agents run

<div class="cmds">
<div>

### Assistant: `splice.py assistant`

| Command | What it does |
|---|---|
| `status` | State, and the commands allowed now |
| `validate` | Checks a contract; writes nothing |
| `file` · `intake` | Files a contract in Draft with its review card, or boards one filed elsewhere |
| `card` | Reads the filed contract's card at any stage or after closure, with recorded delivery facts, learnings and usage; changes nothing |
| `approve` | Records the approval of the exact revision: yours, or its own for traced Kinds |
| `dispatch` | Reserves the issue with a one-time start token, then records the Lead chat |
| `amend` | Replaces the contract with an approved revision |
| `shelve` | Back to Draft, on your decision |
| `ack` | Settles a completion its Lead can't close |

</div>
<div>

### Lead: `splice.py lead --issue N`

| Command | What it does |
|---|---|
| `start` | Binds this fresh worktree, checks the token: Working |
| `proof` | Records each criterion's evidence |
| `queue` | Submits the proven, pushed head: Merging |
| `watch` | Runs the lane until merged or released |
| `pause` · `report` | Input needed for a hold or human decision; report only the latter |
| `answer` · `resume` | Summarize your decision; back to Working once all waits clear, each hold explicitly released |
| `complete` | `hitl-decide`: freezes the decision record you accepted |
| `close` | Learnings, usage and the final report |

</div>
</div>

<div class="why">

Each command prints **one JSON result**: exit 0 done, 2 **refused with a reason code**, 3 partial or state unavailable. GitHub Actions run the rest of the engine: the CI gate, the spec check and the learnings digest; a worktree hook runs cleanup.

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

**Why it matters**: agents forget long instructions and wander. Here the rules live in code: each command proves who runs it and where, re-reads the contract's exact revision and the issue's state, writes its record, then acts. Out of order, it refuses with a code and moves nothing. Any agent can ask `status` what is allowed next, and tell you.

</div>

---

<p class="kicker">P · Parallel</p>

<style scoped>
  .team { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 10px; }
  .team div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 10px 16px; font-size: 16px; line-height: 1.36; color: #3a4252; }
  .team strong { display: block; font-size: 20px; color: #1d2433; margin-bottom: 4px; }
  .team code { font-size: 0.82em; }
  .note { margin-top: 14px; background: #fff4d6; border-left: 6px solid #c99a1a; border-radius: 8px; padding: 8px 20px; font-size: 16.5px; color: #3a4252; }
  .why { font-size: 18px; margin-top: 12px; }
</style>

## Many people, one repository, nobody steps on anyone

<div class="team">
<div><strong>One owner per issue</strong>Dispatch reserves the issue with a single-use start token; one Lead binds it to one fresh worktree. A second start, or a stale token, is refused.</div>
<div><strong>Separate workspaces</strong>Every Lead codes in its own chat, Git worktree and branch. Nobody shares a checkout, so parallel work never collides while it is built.</div>
<div><strong>One CI lane, across machines</strong>One PR in CI at a time, merged only green with current <code>main</code> merged in. The queue step runs under a lease held on GitHub, so steps from different machines never interleave.</div>
<div><strong>One shared state</strong>The board and the issue's records are the truth. Lanes move only through lifecycle commands that re-read them first, so everyone's <code>status</code> sees the same thing.</div>
<div><strong>Trusted authors only</strong>Only accounts in <code>delivery.trustedAuthors</code> (the owner by default) write delivery records. Anyone else's lifecycle writes refuse with <code>untrusted-author</code>.</div>
<div><strong>One SPLICE for everyone</strong>SPLICE comes with each checkout. A checkout behind the default branch's pin refuses with <code>version-skew</code> until pulled, and a SPLICE upgrade runs alone.</div>
</div>

<div class="note"><b>Not isolated:</b> credentials, real data and host capacity are shared by every Lead on a machine; tests use disposable resources.<br/><b>SPLICE upgrades:</b> one informed reply for a named release; safe checkout update and actual Factory Assistant handoff at completion. Held ordinary work needs your fresh go.</div>

---

<p class="kicker">The splice</p>

<style scoped>img[alt~="diagram"] { max-height: 230px; } .why { font-size: 20px; }</style>

## Parallel work, a single CI lane, run by code

![diagram](deck/diagrams/06-integration.svg)

<div class="why">

**Why it matters**
- Leads code **in parallel**; only the final validation runs in **a single CI lane**, one PR at a time.
- Once queued, **code owns the rest**: promotion, CI, premerge, merge. No Lead ever holds the line.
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
<div class="steps"><div>Untested head<small>once per interval; release commits at once</small></div><span>→</span><div>Every suite<small>slow ones included</small></div><span>→</span><i>green</i><div class="ok">Preview tag<small><code>vX.Y.Z-preview.N</code></small></div><span>→</span><div class="ok">Release<small>you <code>/promote</code>; no rerun</small></div></div></div>

<div class="lane"><div class="lab"></div>
<div class="steps" style="margin-left: 372px"><i class="r">red</i><div class="ko">Failure contract<small>filed automatically</small></div><span>→</span><div class="ko">A Lead fixes it<small>dispatched on pickup; its PR goes first</small></div></div></div>

<div class="why">

**Why it matters**: a single CI lane is only as fast as each run. PRs run only the suites their diff selects, so merges stay quick; the full run checks everything out of the merge path. A red full run becomes a contract a Lead picks up without waiting for your go, its fix jumps the line, and two red runs in a row freeze ordinary merges. **Release health maintains itself.**

</div>

---

<p class="kicker">Code runs the factory</p>

<style scoped>
  .sweep { display: grid; grid-template-columns: 1fr 26px 1fr 26px 1fr 26px 1fr; align-items: stretch; margin-top: 10px; }
  .sweep > div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 10px 14px; font-size: 15.5px; line-height: 1.34; color: #3a4252; }
  .sweep > div:last-child { background: #eef7ee; border-color: #3c8d40; }
  .sweep strong { display: block; font-size: 19px; color: #1d2433; margin-bottom: 4px; }
  .sweep code { font-size: 0.82em; }
  .sweep > span { display: flex; align-items: center; justify-content: center; color: #8a919c; font-size: 24px; }
  .guards { margin-top: 14px; background: #f4f1fb; border-left: 6px solid #7a5bc7; border-radius: 8px; padding: 8px 22px; font-size: 16px; line-height: 1.4; color: #3a4252; }
  .guards b { color: #5b3fa6; }
  .guards ul { margin: 4px 0 0; padding-left: 20px; columns: 2; column-gap: 34px; }
  .why { font-size: 17.5px; margin-top: 12px; }
</style>

## Done work cleans itself up

<div class="sweep">
<div><strong>The Lead closes</strong>Its delivery merged and Done, the Lead runs <code>close</code>: learnings, usage, report. The Assistant archives its chat.</div><span>→</span>
<div><strong>Any new worktree</strong>The next dispatch creates a worktree; the clone's hook starts <code>clean --apply</code> in the background and returns at once.</div><span>→</span>
<div><strong>Project resources first</strong>Where <code>cleanup.command</code> is set, it tears down what the project made for the issue, such as its test stack.</div><span>→</span>
<div><strong>Then Git</strong>The remote branch, the worktree, the local branch and its config are removed, in that order. Nobody does it by hand.</div>
</div>

<div class="guards"><b>Guarded: it never removes work in progress</b>
<ul>
<li>Only closed issues: Done, not planned, or off the board</li>
<li>Kept until the Lead closed or the Assistant acked: <code>closure-pending</code></li>
<li>Kept with uncommitted or untracked changes</li>
<li>Kept unless the tips match the merged PR head</li>
<li>A failing cleanup command keeps the whole target</li>
<li>Protected branches and the main checkout skipped</li>
</ul></div>

<div class="why">

**Why it matters**: parallel work leaves debris: dozens of worktrees, branches and test stacks. Here it disappears on its own once the work is truly done, and the Assistant can preview a sweep any time with `splice.py clean`.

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
  .why { font-size: 18px; margin-top: 14px; }
</style>

## Every delivery teaches the factory

<div class="loop">
<div><strong>Close</strong>The Lead records what cost time or tokens, the evidence, and a proposed fix with its owner.<small>Even "none" is recorded, with the delivery's usage</small></div>
<div><strong>Digest</strong>A daily workflow gathers new learnings into one issue, grouped by category.<small>No agent, no contract</small></div>
<div><strong>Triage</strong>The Assistant groups duplicates and proposes the fixes worth making, citing the evidence and how certain it is.</div>
<div class="you"><strong>You pick</strong>Only the fixes you choose become contracts, approved and dispatched like any work.</div>
<div><strong>Project layer</strong>The fix lands in the project's own skills, instructions, tools, tests, config or CI suites.</div>
</div>
<div class="back"></div>
<div class="backlab">the next deliveries run on the improved factory</div>

<div class="why">

**Why it matters**: the factory improves from measured friction, not opinions, and you stay in charge of every change. Contracts sharpen too: Budgets are sized from the recorded usage of comparable deliveries. SPLICE core is never edited in the repository: what only SPLICE can fix is proposed, on your go, as an issue on SPLICE's repository, and arrives later as a SPLICE release.

</div>

---

<p class="kicker">L · Learning</p>

<style scoped>
  .tracks { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; margin-top: 12px; }
  .tracks > div { background: #f3f7ff; border-top: 6px solid #3b6fd8; border-radius: 10px; padding: 12px 18px; font-size: 16.5px; line-height: 1.36; color: #3a4252; }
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
<ul><li>Alerts are triaged into security issues</li><li>Malware and actively exploited: dispatched on pickup, reported to you</li><li>Fix deadlines from 1 day (malware) to 180 (low)</li></ul></div>
<div><strong>Upgrades</strong><div class="sub">A daily Renovate dashboard; no bot pull requests</div>
<ul><li>Pending updates filed automatically as Draft contracts, one per ecosystem</li><li>Releases younger than 7 days held back</li><li>Proof: the ecosystem's tests pass and each major's upgrade guide is addressed</li></ul></div>
<div class="own"><strong>SPLICE itself</strong><div class="sub">A dependency like any other</div>
<ul><li>The repository pins one release; the dashboard lists new ones</li><li>Always a whole release, on your go, run alone while no other delivery is in progress</li><li>One PR moves the pin and SPLICE's files, its workflows included, and adapts the project layer</li></ul></div>
</div>

<div class="why">

**Why it matters**: detection is automated, but bots never open PRs that compete for the lane. Every update is a contract, proven and merged through the single CI lane like any other work, so the stack never drifts out of support and no update reaches <code>main</code> unproven.

</div>

---

<p class="kicker">Code runs the factory</p>

<style scoped>table { font-size: 17.5px; } td:first-child { width: 17%; white-space: nowrap; } td:nth-child(2) { width: 27%; }</style>

## The machinery runs on its own

| When | Machinery | What it guarantees |
|---|---|---|
| Every command | Lifecycle CLI | No step out of order; every step recorded on the issue |
| Every PR | `CI gate`, the required check | Only proven contracts enter the queue; one PR in CI at a time |
| Every push, hourly | Full runs | Every suite on `main`; green commits become previews; red files a fix contract |
| Daily | Learnings Digest | What each delivery taught, gathered for you to pick fixes |
| Daily | Dependency Dashboard | Upgrades filed as Draft contracts; **SPLICE's own releases** listed for your go |
| Every Assistant turn | Dependabot alerts | Vulnerabilities become security contracts, low ones join the next upgrade |
| Every new worktree | Cleanup hook | Done worktrees, branches and project resources removed; nothing in progress is touched |
| Every chat | `doctor` | The factory checks itself; anything missing becomes a contract |
| Always | Ruleset | No direct push, no force push, no way around the gate |

---

<p class="kicker">Get started</p>

## Running on your repository in minutes

1. **Install the plugin once per machine, from any directory**: run `copilot plugin marketplace add agdelarue/splice`, then `copilot plugin install splice@splice`; or in VS Code use [this marketplace install link](https://vscode.dev/redirect?url=vscode%3A%2F%2Fchat-plugin%2Finstall%3Fsource%3Dagdelarue%252Fsplice%26plugin%3Dsplice) and confirm the marketplace and plugin.
2. **Run `/splice-init` in each repository**: check → install → merge → gate. Fresh setup verifies the installer, preserves existing assets and guides optional shared Lead defaults on supporting releases. Review the numbered results and approve the summary separately. It merges its setup PR, requires the gate and completes doctor. No follow-on setup contract.
3. **Open a new chat with the SPLICE Factory Assistant** once installation says DONE 4.4 / 4.4.
4. **Ask for your first change**: approve the contract, say go, follow the Lead link, read the report.

<div class="why">

**Why it matters**: setup uses only the platforms' native building blocks: issue forms, a Project board, a ruleset and GitHub Actions. Teammates need nothing but the repository, and every chat starts with the same check, so the factory stays complete.

</div>

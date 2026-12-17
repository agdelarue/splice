---
type: product-spec
domain: splice
summary: "What SPLICE is, who it serves and the principles that guide its decisions."
implements: []
depends_on: []
---

# SPLICE constitution

## What SPLICE is

SPLICE is a supervised software factory built on GitHub Copilot and GitHub. It turns a backlog into proven
changes: a human approves each piece of work as a contract and decides at its edges; agents deliver contracts in
parallel, each in isolation, and prove them before they are spliced into the default branch through a single CI
lane.

It is a thin process layer. GitHub and the Copilot harness provide the platform; SPLICE adds the contract format,
role skills and a small engine that enforces the lifecycle.

Installed in a repository, SPLICE has two layers. Its core (the `splice-*` skills and agent, the engine and the
SPLICE instructions block) is taken as a dependency: it is never edited in the repository and changes only by
upgrading to a whole new release, which the owner chooses. Around it, the factory grows the repository's own project
layer (skills, instructions, tools and tests) from what its deliveries teach it, through the same contracts as any
other work.

## Who it serves

- People and teams who own a GitHub repository and want agents to deliver real work while they keep control of
  what starts, what is accepted and what it costs.
- Software first; also research and decision records, recorded in the repository and on its issues.
- Not those who want agents to run unattended, or a hosted service.

## Core beliefs

1. **The human decides; agents deliver.** Approval, the go to start and decisions at a contract's edge are human,
   or delegated by an explicit, scoped human message.
2. **Done is proven, not claimed.** Every required criterion has evidence on the exact candidate; judgment is
   checked by someone other than the builder.
3. **Rules live in code.** Agents run commands that check the facts and refuse; long procedures in prompts drift.
4. **Native first.** Use what GitHub and the Copilot harness already provide; add only what is missing.
5. **GitHub is the record.** Issues, pull requests, checks and comments are the memory; chats are temporary.
6. **Parallel work, one line.** Many owners at once, each isolated; one proven change at a time into the default
   branch.
7. **The factory improves from evidence.** Learnings come from real deliveries; the owner picks which become
   changes.
8. **Intent has a home.** The specs are the source of desired behavior; code is implementation evidence.

## Guiding principles

| Principle | Means | Does not mean |
|---|---|---|
| Supervised | Human bandwidth is preserved: the human shapes and approves contracts, starts work, and decides only where a decision is theirs | Approving every step, watching Leads work, or chasing status |
| Parallel | One Lead per issue, as many at once as the work allows, each with its own chat, worktree and branch | Several agents on one issue or one checkout, or a sandbox or security boundary |
| Learning | Every closure records what cost time and a proposed fix; the owner picks which ship, into the project layer | Editing SPLICE core in place, changing anything without approval, or applying releases automatically |
| Inspectable | Every contract, approval, decision, proof, closure and learning is recorded on the issue | Reading agent transcripts, or trusting a chat's summary |
| Contract-bound | Goal, boundaries, acceptance criteria, tier and budget are agreed up front | A rigid plan: contracts are amended, with approval, when facts change |
| Evidence-gated | Required criteria are proven on the exact candidate before integration | Trusting summaries, or reading every line of code by hand |
| Thin layer | Short skills, a standard-library engine, GitHub-native configuration | A platform, server, database or custom interface |
| Honest failure | Refuse, pause and report with evidence | Retries, fallbacks or guesses that hide a defect |

## What belongs in SPLICE

SPLICE is the factory, not the craft. It owns how work is contracted, started, proven, integrated, recorded and
improved; it does not teach how to engineer software. A change belongs in SPLICE when all of these hold:

- It would help any repository that uses SPLICE, whatever its language, stack or domain.
- It strengthens one of the principles above, or removes cost without weakening any.
- It uses GitHub, the Copilot harness or the engine; it needs no new service.
- It is the smallest change that solves the problem, with evidence from real deliveries.

## What does not belong

- Software-engineering practice: how to debug, refactor, design, review for security or performance, test a
  stack or plan a roadmap. These belong in a repository's project layer, as its own skills and instructions, where
  the factory's contracts and acceptance criteria can use them.
- Project-specific tools, stacks, frameworks, test environments or domain rules. They belong in that repository's
  project layer.
- Anything that needs a server, daemon, database or hosted service.
- Anything that starts work, accepts a result or spends budget without the human's go or a scoped delegation.
- Platforms other than GitHub and GitHub Copilot.
- Workarounds that hide failures: silent retries, compatibility shims, guessed values.

## Non-goals

- Unattended or scheduled launching of work.
- A sandbox or security boundary for agents. GitHub permissions, rulesets and required checks ideally enforce
  integration. Repositories whose GitHub plan lacks rulesets and branch protection are still supported, with a
  visible warning: GitHub does not enforce the gate there, so only SPLICE's queue does.
- Hosting, a server-side queue, or any dashboard beyond a GitHub Project.
- Cost accounting beyond what the Copilot harness exposes.
- Contributing on the owner's behalf. Nothing is sent to SPLICE unless the owner asks.

## Living document

The SPLICE maintainer owns this document and alone changes it, through an ordinary reviewed change to this
repository. Proposals arrive as issues. A requested change that conflicts with this document is raised as a
conflict, never worked around.

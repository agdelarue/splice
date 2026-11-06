# agentic-sdlc

A GitHub Copilot agent plugin for **supervised agentic delivery on GitHub**. You talk to one **Project
Assistant**. It turns your requests into GitHub issue contracts and starts one **Delivery Lead** per selected
issue, each in its own visible chat and Git worktree. A Lead owns its issue end to end: implementation, validation,
the closing PR, CI on GitHub Actions, merge and verified completion. The Assistant itself uses no sub-agents, so
it is always available to you.

**What it solves**

| Without it | With it |
|---|---|
| Requests live in chat history and get lost | Every piece of work is a recorded GitHub issue contract |
| One agent juggles several changes in one checkout | One owner, one worktree and one branch per issue, in parallel |
| "Done" means the model stopped talking | Done means the required gates passed, with evidence |
| CI is optional, runs overlap and merges race | A PR CI queue (one PR in CI at a time), a stable `CI gate` and a premerge check against the current default branch |
| You chase agents for status | The Assistant reports outcomes; Leads ask you only for real decisions |
| Stale branches and worktrees pile up | A guarded sweep removes finished work automatically |

## How it works

```mermaid
flowchart LR
    H["You"] <--> A["Project Assistant<br/>agent"]
    A -->|"issue contract, Ready"| I["GitHub issue"]
    A -->|"Deliver issue"| L1["Agent skilled as<br/>Delivery Lead #1"]
    A -->|"Deliver issue"| L2["Agent skilled as<br/>Delivery Lead #2"]
    L1 --> P1["PR -> CI gate -> merge"]
    L2 --> E2["evidence-only verdict"]
    P1 & E2 -->|"completion report"| A
```

1. You describe an outcome to the **Project Assistant**. It frames it, drafts a work contract and asks you to
   approve.
2. It records the contract as a GitHub issue, marks it Ready and starts an **agent skilled as Delivery Lead** in a
   new chat with its own worktree, then gives you the link.
3. The Lead implements, validates, opens the closing PR, watches CI, proves the passing run tested the current
   default branch, merges and closes the issue. Evidence-only work ends with a verdict instead of a PR.
4. If a decision is needed, the Lead asks you in its own chat. When done, it reports back to the Assistant, which
   tells you.
5. Independent issues run in parallel; dependent ones wait for their prerequisites. Finished worktrees and
   branches are swept away automatically.

Learn more:

- [Principles](docs/principles.md): ownership, authority, evidence and safety rules.
- [Process](docs/process.md): lanes, intake, dispatch, delivery, completion, cleanup and rework.
- [Work Contract](docs/work-contract.md): the eight issue sections and gate rows.
- [CI](docs/ci.md): diff-scoped suites, the aggregate gate, premerge and releases.
- [Presentation deck](DECK.md): the whole solution as Marp slides (`make deck` exports HTML; diagram
  sources live in `deck/diagrams/`, re-rendered with `make deck-diagrams`).

## What you get

| Component | Contents |
|---|---|
| Agent | `Project Assistant` (`com.github.copilot/agents/`) |
| Role | **Delivery Lead**: a standard agent session that loads the `sdlc-delivery-lead` skill |
| Skills | `sdlc-delivery-lead`, `sdlc-github-issues`, `sdlc-delivery-gates`, `sdlc-pull-request-delivery`, `sdlc-problem-framing`, `sdlc-product-authority`, `sdlc-local-command`, `sdlc-setup` (`skills/`) |
| Repository kit | Installed into each repository by `sdlc-setup`: work-contract issue form, CI with a stable `CI gate` and a PR queue, nightly full CI with failure triage, exact-commit release workflow, PR template, Copilot instructions block, and stdlib-only scripts for contracts, lanes, CI scope/premerge and cleanup |
| GitHub setup | Agent labels, a Project with six delivery lanes, a default-branch ruleset |

## How it's built

Running an SDLC with agents, at a high degree of automation and in parallel, takes more than a capable model. It
needs human control points, memory that outlives a chat, isolated workspaces, gates that cannot be talked past,
and clean-up of everything left behind. Nearly all of it already exists natively in the GitHub Copilot harness
and in GitHub. The plugin assembles those capabilities and adds only a thin process layer.

### Native capability map

| Category | Responsibility | GitHub Copilot harness | GitHub |
|---|---|---|---|
| **Human control** | Conversation and intent | Chat with the Project Assistant agent | — |
| | Decisions and permissions | Native question tool and permission prompts, answered only by you | — |
| | Attention and steering | Notifications; any Lead chat can be opened, read and answered | — |
| **Memory and context** | Working memory | Sessions with history, compaction and resume | — |
| | Durable work memory | — | Issues: contract, comments, keyed evidence records |
| | Project knowledge | Custom instructions; skills loaded on demand | Product and spec documents versioned in the repository |
| | Focused context per task | Each Lead starts a fresh session from its issue link | — |
| **Planning** | Work contract | — | Issue forms |
| | Decomposition and ordering | — | Sub-issues and blocked-by dependencies |
| | Release scope | — | Milestones |
| **Orchestration and parallelism** | Delegation to owners | `create_session`: one visible chat per Lead | — |
| | Coordination | `send_message`, `get_session_context`, `list_sessions` | — |
| | Status and ownership | — | Project Status field; labels |
| | Serialized PR CI | — | Draft PRs (no CI jobs) and the `queued-for-ci` label; `ready_for_review` starts checks |
| **Isolation** | Source isolation | Per-session Git worktree | One branch per issue |
| | Execution safety | Tool permissions, approval prompts, sandboxing where available | Least-privilege workflow tokens |
| **Execution** | Making changes | Edit, search and terminal tools; GitHub MCP tools | `gh` CLI, REST and GraphQL APIs |
| **Agentic gates** (judgment) | Criterion evaluation | The Lead evaluates each required gate on the exact candidate | Evidence recorded on the issue |
| | Independent review | A separate Lead session delivers an evidence-only review issue | Review issue with verdict comment |
| | Human decision | Native question when the contract requires one | — |
| **Hard gates** (enforced) | Automated checks | The Lead watches the run (`gh run watch`) | GitHub Actions on your runners; required `CI gate` check |
| | Merge protection | — | Ruleset: PR required, up-to-date branch, squash only, no force push |
| **Integration and release** | Change proposal | — | Pull requests with closing keywords (`Closes #N`) |
| | Merge | — | Squash merge |
| | Release | — | Manually started workflow, exact-commit tags, Releases with generated notes |
| | Nightly full validation | — | Scheduled workflow; failures open a triage issue |
| **Lifecycle hygiene** | Knowing what is done | — | Issue state and Project lane |
| | Removing finished work | — | Remote branch deletion (worktrees removed locally by a Git hook) |
| **Limits** | Model and usage | Model selection; harness-enforced limits | Workflow timeouts and concurrency groups |
| **Distribution** | Packaging and updates | Agent plugins, marketplaces, plugin updates | Plugin repository; `.github/copilot/settings.json` recommends it |

### Process layer

| Category | What the plugin adds |
|---|---|
| **Human control** | Role authority (Assistant, Lead); an Assistant that never blocks on sub-agents; `sdlc-problem-framing` turns choices into outcome-shaped decisions |
| **Memory and context** | The eight-section work contract; managed instructions block; keyed records such as `ci-premerge`; issues hold decisions and evidence, chats hold timing and progress |
| **Planning** | `sdlc_contract.py` structure check; readiness and dependency rules in `sdlc-github-issues` |
| **Orchestration and parallelism** | Dispatch procedure (reserve, start the Lead, bind its branch); lane writer rules; `sdlc_status.py` with readback; PR CI queue (`sdlc_ci.py wait-turn` / `mark-ready`) |
| **Isolation** | One owner and one writer per issue; real-data and shared-environment rules |
| **Agentic gates** | `sdlc-delivery-gates`: gate rows, exact-subject evidence, independent judgment, no weakening mid-attempt |
| **Hard gates** | `ci.yml` scope → suites → `CI gate` (`sdlc_ci.py`); premerge check against the current default branch; ruleset setup |
| **Integration and release** | `sdlc-pull-request-delivery` procedure; `release.yml` exact-commit validation and publication; `nightly.yml` with failure triage |
| **Lifecycle hygiene** | `sdlc_clean.py` guarded sweep, triggered by a `post-checkout` hook; finished Lead chats renamed `DONE #<issue>` |
| **Distribution** | `sdlc-setup`: installer, GitHub setup and readiness check |

### Design choices

- **Visible sessions, not hidden sub-agents.** Leads are native chats you can open and answer in. The Assistant
  uses no sub-agents, so it never stops listening to you while background work runs. Bigger exploratory work
  becomes an issue for a Lead. Questions and permission prompts are never answered automatically.
- **The Lead is a role, not an agent.** Native session creation cannot select a custom agent, so a Delivery
  Lead is a standard agent session whose launch prompt loads the `sdlc-delivery-lead` skill. There is deliberately
  no Delivery Lead agent: one definition, no picker entry that could drift from it.
- **Vendored, versioned kit.** GitHub Actions only sees the repository, so the CI script (`sdlc_ci.py`) must live
  there. The contract, lane and cleanup scripts are copied alongside it so agents, the git hook and humans share
  stable paths and one version per repository. Upgrades replace these managed files and never touch your
  configuration.
- **No hooks in the plugin.** Enforcement comes from GitHub (required checks, rulesets) and native permissions,
  not from tool-call hooks that only look like enforcement.

## Try it

1. Install the plugin: **Chat: Install Plugin from Source** → `https://github.com/agdelarue/agentic-sdlc`
   (or `copilot plugin install agdelarue/agentic-sdlc`).
2. Open your repository, choose **Project Assistant**, and say *"Set up agentic delivery in this repository."*
   Review each preview and approve the steps.
3. Merge the setup PR, then ask for your first change. Approve the contract, follow the Lead link, and answer
   any questions in that Lead's chat.

Details: [Installation](docs/installation.md).

## Limits

- Unattended or scheduled launching of Leads, and automatic ownership recovery.
- Project-specific test environments. If your repository needs per-issue disposable services, give Leads a
  repository command for them; the process expects them to be isolated per issue.
- Model, token or credit accounting beyond what the harness exposes.

## Developing this plugin

```bash
make check     # ruff lint + format check + pytest
```

Register the clone with `chat.pluginLocations` to try changes live. Bump `version` in `plugin.json` and
`.github/plugin/marketplace.json` together. Tests also guard manifest validity, skill references, link integrity
and freedom from any source-application traces.

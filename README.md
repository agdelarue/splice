# agentic-sdlc

A GitHub Copilot agent plugin for **supervised agentic delivery on GitHub**. You talk to one **Project
Assistant**. It turns your requests into GitHub issue contracts and starts one **Delivery Lead** per selected
issue, each in its own visible chat and Git worktree. A Lead owns its issue end to end: implementation, validation,
the closing PR, CI on GitHub Actions, merge and verified completion. **Task Agents** handle bounded side work.

**What it solves**

| Without it | With it |
|---|---|
| Requests live in chat history and get lost | Every piece of work is a recorded GitHub issue contract |
| One agent juggles several changes in one checkout | One owner, one worktree and one branch per issue, in parallel |
| "Done" means the model stopped talking | Done means the required gates passed, with evidence |
| CI is optional and merges race | A stable `CI gate` and a premerge check against the current default branch |
| You chase agents for status | The Assistant reports outcomes; Leads ask you only for real decisions |
| Stale branches and worktrees pile up | A guarded sweep removes finished work automatically |

## How it works

```mermaid
flowchart LR
    H["You"] <--> A["Project Assistant<br/>agent"]
    A -->|"issue contract, Ready"| I["GitHub issue"]
    A -.->|"bounded help"| T1["Task Agent"]
    T1 -.->|"results"| A
    A -->|"Deliver issue"| L1["Agent skilled as<br/>Delivery Lead #1"]
    A -->|"Deliver issue"| L2["Agent skilled as<br/>Delivery Lead #2"]
    L1 -.->|"bounded help"| T2["Task Agent"]
    T2 -.->|"results"| L1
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
| Agents | `Project Assistant`, `Task Agent` (`com.github.copilot/agents/`) |
| Role | **Delivery Lead**: a standard agent session that loads the `sdlc-delivery-lead` skill |
| Skills | `sdlc-delivery-lead`, `sdlc-github-issues`, `sdlc-delivery-gates`, `sdlc-pull-request-delivery`, `sdlc-supporting-tasks`, `sdlc-problem-framing`, `sdlc-product-authority`, `sdlc-local-command`, `sdlc-setup` (`skills/`) |
| Repository kit | Installed into each repository by `sdlc-setup`: work-contract issue form, CI with a stable `CI gate`, exact-commit release workflow, PR template, Copilot instructions block, and stdlib-only scripts for contracts, lanes, CI scope/premerge and cleanup |
| GitHub setup | Agent labels, a Project with six delivery lanes, a default-branch ruleset |

## How it's built

Each SDLC responsibility is delegated to a native capability of the GitHub Copilot harness or GitHub. The plugin
contributes only the process layer that binds them together.

### Native capability map

| Responsibility | GitHub Copilot harness | GitHub |
|---|---|---|
| Conversation with the human | Chat with the Project Assistant custom agent | — |
| Session memory and context | Built-in sessions: history, compaction, resume | — |
| Durable record of the work | — | Issues created from the work-contract issue form |
| Breakdown and ordering | — | Sub-issues and blocked-by dependencies |
| Release membership | — | Milestones |
| Delivery status | — | Project Status field with six lanes |
| Selection and dispatch reservation | — | Labels: `agent-ready`, `agent-taken` |
| Role definitions | Custom agents and on-demand skills | — |
| Parallel delegation | `create_session`: one visible chat per Lead | — |
| Workspace isolation | Per-session Git worktree (`worktree: true`) | One branch per issue |
| Supporting help | Subagents for Task Agents | — |
| Coordination between agents | `send_message`, `get_session_context`, `list_sessions` | — |
| Human questions and permissions | Native question tool, permission prompts, notifications | — |
| Repository conventions | Custom instructions (`copilot-instructions.md`) | — |
| Doing the work | Built-in edit, search and terminal tools; GitHub MCP tools | `gh` CLI, REST and GraphQL APIs |
| Change proposal and review | — | Pull requests with closing keywords (`Closes #N`) |
| Local validation | Terminal runs the repository's own tests | — |
| CI validation | Lead watches the run (`gh run watch`) | GitHub Actions on your CI runners, the `CI gate` check |
| Merge protection | — | Ruleset: PR required, `CI gate`, up-to-date branch, squash only, no force push |
| Evidence and audit trail | Session transcripts | Issue comments, PR checks, commit history |
| Releases | — | Manually started workflow, exact-commit tags, Releases with generated notes |
| Cleanup of finished work | — | Issue state and Project lane decide what is done (worktrees removed by a local Git hook) |
| Model and usage limits | Model selection and harness-enforced limits | — |
| Distribution of the process | Agent plugins: install, update, marketplace | Private repository hosts the plugin; `.github/copilot/settings.json` recommends it |

### Process layer

| Layer | Adds |
|---|---|
| 2 agents + 9 skills | Who may do what, the lane rules, how to frame decisions, gate and deliver |
| Issue form + `config.json` | The work-contract shape and the repository's CI suites, labels and Project IDs |
| `ci.yml` / `release.yml` | Diff-scoped suites, the stable `CI gate`, exact-commit releases |
| 4 small scripts | Contract check, lane write with readback, CI scope/gate/premerge/release, guarded cleanup |
| Instructions block | Shared rules every agent in the repository follows |

### Design choices

- **Visible sessions, not hidden subagents.** Leads are native chats you can open and answer in. Questions and
  permission prompts are never answered automatically.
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

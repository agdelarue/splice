# agentic-sdlc

A GitHub Copilot agent plugin for **supervised agentic delivery on GitHub**. You talk to a **Project Assistant**.
It turns requests into GitHub issue contracts and starts one **Delivery Lead** per selected issue, each in its
own visible chat and Git worktree. A Lead owns its issue end to end: implementation, validation, the closing PR,
hosted CI, merge and verified completion. **Task Agents** handle bounded side work for either.

Everything runs on what you already have: VS Code with Copilot, GitHub issues, Projects, rulesets and Actions on
GitHub-hosted runners. There is no extra service, scheduler or database.

## What you get

| Component | Contents |
|---|---|
| Agents | `Project Assistant`, `Delivery Lead`, `Task Agent` (`com.github.copilot/agents/`) |
| Skills | `sdlc-delivery-lead`, `sdlc-github-issues`, `sdlc-delivery-gates`, `sdlc-pull-request-delivery`, `sdlc-supporting-tasks`, `sdlc-problem-framing`, `sdlc-product-authority`, `sdlc-local-command`, `sdlc-setup` (`skills/`) |
| Repository kit | Installed into each repository by `sdlc-setup`: work-contract issue form, CI with a stable `CI gate`, exact-commit release workflow, PR template, Copilot instructions block, and stdlib-only scripts for contracts, lanes, CI scope/premerge and cleanup |
| GitHub setup | Agent labels, a Project with six delivery lanes, a default-branch ruleset |

## Quick start

1. Install the plugin: **Chat: Install Plugin from Source** → `https://github.com/agdelarue/agentic-sdlc`
   (or `copilot plugin install agdelarue/agentic-sdlc`).
2. Open your repository, choose **Project Assistant**, and say *"Set up agentic delivery in this repository."*
   Review each preview and approve the steps.
3. Merge the setup PR, then ask for your first change. Approve the contract, follow the Lead link, and answer
   any questions in that Lead's chat.

Details: [Installation](docs/installation.md).

## How it works

```mermaid
flowchart LR
    H["You"] <--> A["Project Assistant"]
    A -->|"issue contract, Ready"| I["GitHub issue"]
    A -->|"Deliver <issue>"| L1["Delivery Lead #1"]
    A -->|"Deliver <issue>"| L2["Delivery Lead #2"]
    L1 --> P1["PR -> CI gate -> merge"]
    L2 --> E2["evidence-only verdict"]
    P1 & E2 -->|"completion report"| A
```

- [Principles](docs/principles.md): ownership, authority, evidence and safety rules.
- [Process](docs/process.md): lanes, intake, dispatch, delivery, completion, cleanup and rework.
- [Work Contract](docs/work-contract.md): the eight issue sections and gate rows.
- [CI](docs/ci.md): diff-scoped suites, the aggregate gate, premerge and releases.
- [Presentation deck](DECK.md): the whole solution as Marp slides (`make deck` exports HTML; diagram
  sources live in `deck/diagrams/`, re-rendered with `make deck-diagrams`).

## Design choices

- **Visible sessions, not hidden subagents.** Leads are native chats you can open and answer in. Questions and
  permission prompts are never answered automatically.
- **Roles as skills.** Native session creation cannot select an agent, so the Lead's role lives in the
  `sdlc-delivery-lead` skill and the Assistant's launch prompt loads it. The `Delivery Lead` agent is a thin entry
  point to the same skill.
- **Vendored, versioned kit.** CI cannot read an installed plugin, so the scripts are copied into
  `.github/agentic-sdlc/` and marked managed. Upgrades replace managed files and never touch your configuration.
- **No hooks in the plugin.** Enforcement comes from GitHub (required checks, rulesets) and native permissions,
  not from tool-call hooks that only look like enforcement.

## Not included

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

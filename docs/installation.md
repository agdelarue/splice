# Installation

Install the plugin, then open a chat with the **SPLICE Factory Assistant**. It checks your repository and walks you
through completing the setup, one previewed step at a time. From then on the factory runs, learns from its
deliveries and keeps itself and its dependencies current.

## What you install

SPLICE has two parts. You install the plugin; the SPLICE Factory Assistant installs the repository kit with you.

| | Plugin | Repository kit |
|---|---|---|
| **What it is** | The factory's know-how: the SPLICE Factory Assistant agent, the `splice-*` skills that tell each role how to work, and the installer | The factory's machinery: the CLIs that enforce the lifecycle, the CI, release, learnings and dependency workflows, the contract form, the research folder rules and the config |
| **Where it lives** | In your Copilot install, once per person | In your repository under `.github/`, committed like any code |
| **Used by** | Copilot, in your chats | Agents, people, the Git hook and GitHub Actions |
| **Why there** | The same roles work across all your repositories | GitHub Actions only sees the repository, and everyone working in it must run the same CLI version |

Together they are **SPLICE core**, and your repository never edits it; it changes only with a SPLICE upgrade. Your
repository grows its own **project layer** around it: its skills, instructions, tools, tests, config and CI suites.
That is where the factory's learnings land.

| Layer | Contents | Changed by |
|---|---|---|
| SPLICE core | The `splice-*` skills and agent (plugin); `.github/splice/` except `config.json`; the SPLICE block in `.github/copilot-instructions.md` | SPLICE upgrades only. `doctor` flags local edits |
| Project layer | Everything else, including `.github/splice/config.json`, the seeded workflows and forms, and your own skills and instructions | You and the learning loop, through ordinary contracts |

### What is in the plugin

The plugin follows [Agent Plugins 1.0](https://agent-plugins.org/). That format standardizes skills; components
only one client understands go under that client's reverse-domain folder, so the Copilot agent lives in
`com.github.copilot/`.

```text
plugin.json                       # manifest: name, version, license
.github/plugin/marketplace.json   # lets this repository act as a plugin marketplace
com.github.copilot/agents/        # the SPLICE Factory Assistant agent
skills/                           # the splice-* role and knowledge skills, loaded on demand
  splice-setup/                   # the installer: scripts/ and template/ (the repository kit)
docs/, DECK.md, tests/            # documentation, deck and tests (not loaded by Copilot)
```

## Before you start

- GitHub Copilot in VS Code, with agent plugins enabled (`chat.plugins.enabled`).
- `git` and Python 3.11+.
- The GitHub CLI, logged in with the `repo` and `project` scopes: `gh auth login`, then
  `gh auth refresh -s project`.
- A GitHub repository with an `origin` remote.

## 1. Install the plugin

Use any one of these:

| Where | How |
|---|---|
| VS Code | Command Palette → **Chat: Install Plugin from Source** → `https://github.com/agdelarue/splice` |
| Copilot CLI | `copilot plugin install agdelarue/splice` |
| Marketplace | `copilot plugin marketplace add agdelarue/splice`, then install `splice@splice` |
| Local clone (plugin development) | Add the clone's path to `chat.pluginLocations` in VS Code settings |

**SPLICE Factory Assistant** now appears in the agent picker.

## 2. Chat with the SPLICE Factory Assistant

Open your repository (its main folder, not a worktree), start a chat with the **SPLICE Factory Assistant** and say
hello, or ask for anything. Its first step in every chat is `doctor`, a read-only check of the factory. In a new
repository everything is missing, so it tells you what it will set up and goes through it with you. Each step shows
a preview and changes nothing until you approve:

| Step | What it does |
|---|---|
| Files | Writes the repository kit into `.github/` (see [layout](#repository-layout-after-install)). It asks which model to use for low, medium and high tiers, so each contract carries a tier and a budget. |
| Labels | Creates the labels the process uses. |
| Project | Creates a GitHub Project board with the six lanes. |
| Ruleset | Protects the default branch: PR required, the `CI gate` check, squash merges, no force push. |
| Alerts | Turns on Dependabot alerts, with automatic fix PRs off: fixes arrive as contracts. |
| Hook | Installs a local Git hook that cleans up finished worktrees and branches. |

If your repository already has CI, the Assistant helps you move those jobs into the new `pr-merge.yml`.

## 3. Merge the setup PR

Commit the new files through a normal pull request. It is also the first run of the `CI gate` check.

## 4. Deliver your first change

1. Ask the Assistant for something small and real. It writes the contract as a GitHub issue.
2. A research or decision contract: approve it on its review card. Other contracts trace to something you already
   accepted, and the Assistant approves the contract itself. Then say go.
3. A Delivery Lead opens in its own chat and worktree. It proves every criterion, and its PR goes through the
   single CI lane into `main`.
4. Follow along on the Project board, or by chat name: `Lead #N` working, `INPUT #N` waiting on a decision,
   `DONE #N` finished.

From then on, every new chat starts with the same `doctor` check. When everything is in place it says nothing;
when something broke (a deleted label, an unlinked Project, a version skew) it tells you and fixes it with you.

## What runs on its own

| Machinery | What it does |
|---|---|
| Lifecycle CLIs | Every step of a delivery is a command that checks the facts and refuses anything out of order |
| PR Merge | The `CI gate` required check, one PR at a time |
| Preview Release, Check and Bless | Full runs on the default branch tag previews; a failure files a fix contract; you bless releases |
| Learnings Digest | Daily: gathers what each delivery learned into one issue for the Assistant to triage with you |
| Dependency Dashboard | Daily: lists available upgrades of your dependencies and of SPLICE itself; Dependabot alerts cover security |
| Cleanup hook | Removes finished worktrees and branches |

## Teammates

- The plugin is suggested to them when they open the repository (from `.github/copilot/settings.json`).
- Add each person's GitHub login to `delivery.trustedAuthors` in `.github/splice/config.json`.
- Each person installs the cleanup hook in their own clone; the Assistant offers it, since `doctor` reports it.

## Upgrading SPLICE

SPLICE is a dependency of your repository. `.github/splice/VERSION` pins the installed release, and the Dependency
Dashboard lists newer ones next to your other dependencies. You can also just ask: *"Upgrade SPLICE."*

1. The Assistant shows the release notes since your version, including any change your project layer must adapt to.
2. On your go, it is one whole-release contract: everyone working in the repository updates their SPLICE plugin
   (VS Code: **Chat: Update Plugins**; Copilot CLI: `copilot plugin update splice`), and a Lead upgrades the
   repository kit and adapts the project layer in one PR.
3. Until both sides match, `doctor` names who is behind: the repository kit, or a person's plugin.

## Uninstalling

Uninstall the plugin from VS Code or the Copilot CLI. In the repository, remove `.github/splice/`, the SPLICE block in
`.github/copilot-instructions.md`, `.github/copilot/settings.json` if unused, the contract form, `research/README.md` and the workflows you
no longer want. Delete the ruleset in repository settings, and remove `.git/hooks/post-checkout` (restoring
`post-checkout.legacy` if present).

## Reference

### Setup commands

The Assistant runs these scripts from the plugin's `skills/splice-setup/scripts/`. You can run them yourself with
`--target <repo>`; each previews until you add `--apply`.

| Step | Command | Options |
|---|---|---|
| Files | `install.py files` | `--execution-profiles low=MODEL,medium=MODEL,high=MODEL` (recommended): a tier (which sets the model) and an AI-credit [budget](work-contract.md#execution-profile) per contract. |
| Labels | `github_setup.py labels` | |
| Project | `github_setup.py project` | `--number N` to reuse a Project, `--new` to force one. With execution profiles, also creates the usage fields. |
| Ruleset | `github_setup.py ruleset` | Private repositories need a plan that supports rulesets. |
| Alerts | `github_setup.py alerts` | |
| Hook | `install.py git-hook` | Chains an existing `post-checkout` hook as `post-checkout.legacy`. |
| Doctor | `install.py doctor` | Read-only. `kit-version` names which side is behind; `core-intact` flags local edits to SPLICE core; `contract-form` flags a missing contract form; `specs` checks the spec indexes and the Spec check job. |

The lifecycle CLIs act with your `gh` login; setup adds it to `delivery.trustedAuthors`. The SPLICE Factory
Assistant uses the native session tools (`create_session`, `send_message`, `list_sessions`, `get_session_context`,
`archive_chat`); Leads use `rename_chat`.

### Repository layout after install

```text
.github/
  splice/                  # SPLICE core, except config.json
    config.json            # yours: default branch, labels, trusted authors, Project, specs, research, CI suites, profiles
    VERSION, README.md     # the installed SPLICE release
    full-ci-failure.md     # the failure contract template
    scripts/               # assistant.py, lead.py, status.py, delivery/ engine,
                           # splice_ci.py, splice_clean.py, splice_common.py, splice_learnings.py,
                           # splice_specs.py (the spec check)
    hooks/post-checkout    # .git/hooks/post-checkout (install.py git-hook) runs it
  workflows/pr-merge.yml              # seeded: PR fast gate; scope -> suites -> CI gate
  workflows/preview-release.yml       # seeded: full runs on the default branch; tags previews
  workflows/preview-release-check.yml # seeded: files the failure contract
  workflows/preview-release-bless.yml # seeded: releases a qualifying preview
  workflows/learnings-digest.yml      # seeded: daily digest of closure learnings
  workflows/dependency-dashboard.yml  # seeded: daily report-only dashboard of upgrades, SPLICE included
  renovate.json                       # seeded: dashboard settings and SPLICE tracking
  ISSUE_TEMPLATE/contract.yml # seeded: the contract form
  pull_request_template.md # seeded
  copilot/settings.json    # seeded: recommends the SPLICE plugin to collaborators
  copilot-instructions.md  # the SPLICE block only; the rest is yours
docs/README.md, docs/product-specs/README.md, docs/technical-specs/README.md
                           # seeded when absent: the spec indexes (see Specs)
research/README.md         # seeded when absent: the research folder rules
```

Seeded files are written once and then belong to your project layer; upgrades never overwrite them, and the
release notes say when one needs a change.

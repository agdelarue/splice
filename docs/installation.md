# Installation

SPLICE has two parts:

- **The plugin**, installed once per person in VS Code or the Copilot CLI. It adds the Factory Assistant and its skills.
- **The repository kit**, installed once per repository and committed like any code. It adds the lifecycle CLIs,
  the workflows and the work-contract form that agents, people and GitHub Actions share.

You install the plugin yourself; the Factory Assistant then installs the kit for you.

## What is in the plugin

The plugin follows [Agent Plugins 1.0](https://agent-plugins.org/). That format standardizes skills; components
only one client understands go under that client's reverse-domain folder, so the Copilot agent lives in
`com.github.copilot/`.

```text
plugin.json                       # manifest: name, version, license
.github/plugin/marketplace.json   # lets this repository act as a plugin marketplace
com.github.copilot/agents/        # the Factory Assistant agent
skills/                           # role and knowledge skills, loaded on demand
  splice-setup/                   # the installer: scripts/ and template/ (the repository kit)
docs/, DECK.md, tests/            # documentation, deck and tests (not loaded by Copilot)
```

The repository kit is copied from `skills/splice-setup/template/` into your repository during setup; see the
[layout after install](#repository-layout-after-install).

## Before you start

- VS Code with GitHub Copilot, agent plugins enabled (`chat.plugins.enabled`).
- `git` and Python 3.11+.
- The GitHub CLI, logged in with the `repo` and `project` scopes: `gh auth login`, then
  `gh auth refresh -s project`.
- A GitHub repository with an `origin` remote. While the SPLICE repository is private, you need read access to it.

## 1. Install the plugin

Use any one of these:

| Where | How |
|---|---|
| VS Code | Command Palette → **Chat: Install Plugin from Source** → `https://github.com/agdelarue/splice` |
| Copilot CLI | `copilot plugin install agdelarue/splice` |
| Marketplace | `copilot plugin marketplace add agdelarue/splice`, then install `splice@splice` |
| Local clone (plugin development) | Add the clone's path to `chat.pluginLocations` in VS Code settings |

**Factory Assistant** now appears in the agent picker.

## 2. Set up your repository

Open your repository in VS Code (its main folder, not a worktree), choose **Factory Assistant** and say:

> Set up SPLICE in this repository.

It walks you through these steps. Each one shows a preview first and changes nothing until you approve:

| Step | What it does |
|---|---|
| Files | Writes the kit into `.github/` (see [layout](#repository-layout-after-install)). It asks which model to use for low, medium and high tiers, so each contract carries a model and a budget. |
| Labels | Creates the labels the process uses. |
| Project | Creates a GitHub Project board with the six lanes. |
| Ruleset | Protects the default branch: PR required, the `CI gate` check, squash merges, no force push. |
| Hook | Installs a local Git hook that cleans up finished worktrees and branches. |
| Doctor | Checks that everything is in place. |

If your repository already has CI, the Assistant helps you move those jobs into the new `pr-merge.yml`.

## 3. Merge the setup PR

Commit the new files through a normal pull request. It is also the first run of the `CI gate` check.

## 4. Deliver your first change

1. Ask the Factory Assistant for something small and real. It writes the contract as a GitHub issue.
2. Approve the contract, then say go.
3. A Delivery Lead opens in its own chat and worktree. It proves every criterion, and its PR goes through the
   single CI lane into `main`.
4. Follow along on the Project board, or by chat name: `Lead #N` working, `INPUT #N` waiting on a decision,
   `DONE #N` finished.

## Teammates

- The plugin is suggested to them when they open the repository.
- Add each person's GitHub login to `delivery.trustedAuthors` in `.github/splice/config.json`.
- Each person installs the cleanup hook in their own clone: ask the Factory Assistant to install the SPLICE git hook.

## Upgrading

Update the plugin (VS Code: **Chat: Update Plugins**; Copilot CLI: `copilot plugin update splice`), then ask the Factory Assistant to upgrade the
repository kit. Managed files are replaced; your config, workflows and templates are kept. `doctor` reports a
version mismatch until you upgrade.

## Uninstalling

Uninstall the plugin from VS Code or the Copilot CLI. In the repository, remove `.github/splice/`, the SPLICE block in
`.github/copilot-instructions.md`, `.github/copilot/settings.json` if unused, the work form and the workflows you
no longer want. Delete the ruleset in repository settings, and remove `.git/hooks/post-checkout` (restoring
`post-checkout.legacy` if present).

## Reference

### Setup commands

The Assistant runs these scripts from the plugin's `skills/splice-setup/scripts/`. You can run them yourself with
`--target <repo>`; each previews until you add `--apply`.

| Step | Command | Options |
|---|---|---|
| Files | `install.py files` | `--execution-profiles low=MODEL,medium=MODEL,high=MODEL` (recommended): a tier, model and AI-credit [budget](work-contract.md#execution-profile) per contract. `--dependency-upkeep`: opt into [dependency upkeep](dependencies.md). |
| Labels | `github_setup.py labels` | |
| Project | `github_setup.py project` | `--number N` to reuse a Project, `--new` to force one. With execution profiles, also creates the usage fields. |
| Ruleset | `github_setup.py ruleset` | Private repositories need a plan that supports rulesets. |
| Alerts (optional) | `github_setup.py alerts` | With dependency upkeep: Dependabot alerts on, automatic fix PRs off. |
| Hook | `install.py git-hook` | Chains an existing `post-checkout` hook as `post-checkout.legacy`. |
| Doctor | `install.py doctor` | Read-only. |

The lifecycle CLIs act with your `gh` login; setup adds it to `delivery.trustedAuthors`. The Factory Assistant
uses the native session tools (`create_session`, `send_message`, `list_sessions`, `get_session_context`,
`archive_chat`); Leads use `rename_chat`.

### Repository layout after install

```text
.github/
  splice/
    config.json            # yours
    VERSION, README.md     # managed
    full-ci-failure.md     # managed: the failure contract template
    scripts/               # managed: assistant.py, lead.py, status.py, delivery/ engine,
                           #          splice_ci.py, splice_clean.py, splice_common.py
    hooks/post-checkout    # managed; .git/hooks/post-checkout (install.py git-hook) runs it
  workflows/pr-merge.yml              # seeded: PR fast gate, draft-gated; scope -> suites -> CI gate
  workflows/preview-release.yml       # seeded: full runs on the default branch; tags previews
  workflows/preview-release-check.yml # seeded: files the failure contract
  workflows/preview-release-bless.yml # seeded: releases a qualifying preview
  workflows/learnings-digest.yml      # seeded: daily digest of closure learnings for triage
  workflows/dependency-dashboard.yml  # optional (--dependency-upkeep): report-only Renovate dashboard
  renovate.json                       # optional (--dependency-upkeep)
  ISSUE_TEMPLATE/work.yml  # seeded: the work contract form
  pull_request_template.md # seeded
  copilot/settings.json    # seeded: recommends this plugin to collaborators
  copilot-instructions.md  # managed block only
```

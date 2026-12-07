# Installation

Install the plugin, then open a chat with the **SPLICE Factory Assistant**. It checks your repository and walks you
through completing the setup, one previewed step at a time. From then on the factory runs, learns from its
deliveries and keeps itself and its dependencies current. The rules behind every step are in
[Installation and doctor](product-specs/factory/installation.md); this guide shows how to go through them.

## What you install

You install one thing: the SPLICE plugin. It holds all of SPLICE: the SPLICE Factory Assistant agent, the `splice-*`
skills that tell each role how to work, and SPLICE's one command line, `splice.py` in the `splice-cli` skill, which
runs every lifecycle step, the CI scope and gate, the spec check, the cleanup sweep, setup and `doctor`. Your
repository gets no SPLICE code; the SPLICE Factory Assistant sets it up with you so it holds only:

| In your repository | What it is |
|---|---|
| `.github/splice/config.json` | Your settings, and `spliceVersion`: the one SPLICE version the repository pins |
| Thin workflows | Their SPLICE jobs call SPLICE's reusable workflows at the pinned tag; your own CI jobs sit beside them ([CI](ci.md)) |
| SPLICE core files | The contract form `.github/ISSUE_TEMPLATE/contract.yml` and the SPLICE block in `.github/copilot-instructions.md`, replaced by every upgrade |
| Seeded files | PR template, `copilot/settings.json`, the spec and research indexes, the dependency dashboard settings |

**SPLICE core** (the plugin, its reusable workflows, the contract form and the SPLICE block) changes only with a
SPLICE upgrade; everything else in the repository is your **project layer**, where the factory's learnings land.
Project-specific rules for issues belong in your own instructions, not in the contract form. What install writes,
and what it never touches again, is in
[Installation and doctor](product-specs/factory/installation.md#what-install-writes).

**You never run `splice.py`.** The Factory Assistant, the Leads, the per-clone Git hook and the reusable workflows
run it; you talk to the Assistant. SPLICE assumes no build tool and adds no Makefile targets or wrappers: the project
commands in `config.json` are any shell command your project chooses
([Installation and doctor](product-specs/factory/installation.md#no-human-entry-point-and-no-build-tool)).

**One pin, run as pinned.** Every `splice.py` command runs the release the checkout pins: a newer plugin runs the
pinned release, an older one refuses and asks you to update. That is what lets a Lead deliver a SPLICE upgrade in its
own worktree while everyone else keeps working ([Pinned execution](technical-specs/factory/pinned-execution.md)).

### What is in the plugin

The plugin follows [Agent Plugins 1.0](https://agent-plugins.org/). That format standardizes skills; components
only one client understands go under that client's reverse-domain folder, so the Copilot agent lives in
`com.github.copilot/`.

```text
plugin.json                       # manifest: name, version, license
.github/plugin/marketplace.json   # lets this repository act as a plugin marketplace
.github/workflows/splice-*.yml    # SPLICE's reusable workflows, called by repositories at a release tag
com.github.copilot/agents/        # the SPLICE Factory Assistant agent
skills/                           # the splice-* role and knowledge skills, loaded on demand
  splice-cli/                     # all SPLICE code: scripts/splice.py, the scripts/delivery/ engine, template/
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

Open your repository (its main folder, not a worktree), pick the **SPLICE Factory Assistant** and say hello, or ask
for anything. Its first step in every chat is a silent `splice.py doctor` check of the factory. When everything is in
place it says nothing. In a new repository everything is missing, so it tells you what it will set up and goes through
it with you. Each step shows a preview and changes nothing until you approve:

| Step | What you get |
|---|---|
| Files | The config with the SPLICE pin, the thin workflows and the seeded files (see [layout](#repository-layout-after-install)). The Assistant asks which model to use for the low, medium and high tiers, so each contract carries a tier and a budget. |
| Labels | The labels the process uses. |
| Project | A GitHub Project board with the six lanes and the usage fields. |
| Ruleset | The default branch protected by exactly the `gate / CI gate` check; an existing ruleset is updated rather than duplicated. |
| Alerts | Dependabot alerts on, automatic fix PRs off: fixes arrive as contracts. |

What each step does and refuses is in
[Installation and doctor](product-specs/factory/installation.md#setup-steps). `doctor` also writes this clone's
cleanup hook (`.git/hooks/post-checkout`, never committed) and keeps it pointing at your plugin
([Installation and doctor](product-specs/factory/installation.md#per-clone-hook)). If your repository already has CI,
the Assistant adopts it with you (below).

### Adopting a repository with existing CI

Your jobs keep running; they move under SPLICE's scope and gate. The Assistant runs each step and walks it with you
([Installation and doctor](product-specs/factory/installation.md#adopting-a-repository-with-existing-ci)):

1. **Inventory** the existing workflows and jobs: what each runs, when, and on which runners.
2. **Draft the test plan** (`splice.py plan --propose`: suites, stages and path rules from your workflows), and
   agree each suite's local command.
3. **Wire each job** into `pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate`: it needs `scope`, runs only
   when scope selects its suite, checks out the candidate and is listed in the gate's `needs` (the snippet is in
   [CI](ci.md#adding-a-suite)). Jobs that legitimately skip are declared in the plan
   ([Test plan](product-specs/factory/test-plan.md#verdicts-and-skipped-jobs)).
4. **Set `ci.runsOn`** to your runner labels; install renders it into SPLICE's calls.
5. **Update the ruleset**: on your go, the Assistant makes your existing ruleset require exactly `gate / CI gate` (an
   old required check name would block every PR), never adding a second one.
6. **Review the plan** the Assistant shows from `splice.py plan --explain`: for sample paths, which areas, suites,
   PR jobs, full jobs and local commands each selects.
7. **`doctor` all green**: the Assistant reruns it until every check passes. The setup PR's own CI run, through
   `gate / CI gate`, is the end-to-end proof before you merge it.

## 3. Merge the setup PR

Commit the new files through a normal pull request. It is also the first run of the `gate / CI gate` check.

## 4. Deliver your first change

1. Ask the Assistant for something small and real. It writes the contract as a GitHub issue.
2. A research or decision contract: approve it on its review card. Other contracts trace to something you already
   accepted, and the Assistant approves the contract itself. Then say go.
3. A Delivery Lead opens in its own chat and worktree. It proves every criterion, and its PR goes through the
   single CI lane into `main`.
4. Follow along on the Project board, or by chat name: `Lead #N` working, `INPUT #N` waiting on a decision,
   `DONE #N` finished.

From then on, every new chat starts with the same silent `doctor` check. When something broke (a deleted label, an
unlinked Project, a version skew) it tells you and fixes it with you. The full list of checks is in
[Installation and doctor](product-specs/factory/installation.md#doctor).

## What runs on its own

| Machinery | What it does |
|---|---|
| `splice.py` | Every step of a delivery is a command that checks the facts and refuses anything out of order ([Process](process.md)) |
| PR Merge | The `gate / CI gate` required check, one PR at a time ([CI](ci.md)) |
| Preview Release, Check and Bless | Full runs on the default branch tag previews; a failure files a fix contract; you bless releases |
| Learnings Digest | Daily: gathers what each delivery learned into one issue for the Assistant to triage with you |
| Dependency Dashboard | Daily: lists available upgrades of your dependencies and of SPLICE itself; Dependabot alerts cover security ([Dependency Upkeep](dependencies.md)) |
| Cleanup hook | Removes finished worktrees and branches, after your optional per-issue cleanup command succeeds ([Process](process.md#5-resource-cleanup)) |

## Teammates

- The plugin is suggested to them when they open the repository (from `.github/copilot/settings.json`).
- Add each person's GitHub login to `delivery.trustedAuthors` in `.github/splice/config.json`.
- Each person's first chat with the Assistant writes the cleanup hook in their clone (`doctor` does it).
- Everyone's plugin must be at least the version the repository pins; an older one is refused and told to update
  ([Installation and doctor](product-specs/factory/installation.md#teammates-and-version-skew)).

## Upgrading SPLICE

SPLICE is a dependency of your repository. `spliceVersion` in `.github/splice/config.json` pins the release, and the
Dependency Dashboard lists newer ones next to your other dependencies. You can also just ask: *"Upgrade SPLICE."*

1. The Assistant shows the release notes since your version, including any change your project layer must adapt to,
   and asks you to update your SPLICE plugin to that release (VS Code: **Chat: Update Plugins**; Copilot CLI:
   `copilot plugin update splice`). Your work continues meanwhile: a newer plugin runs each checkout's pinned release.
2. On your go, it is one whole-release contract, delivered by a Lead like any dependency upgrade. In its worktree the
   Lead runs `splice.py install --apply`, which moves the pin and every SPLICE workflow tag together; from then on its
   worktree runs the new release, and its PR's CI calls the new tag. It adapts the project layer, proves its
   criteria, and the queue merges it.
3. Everyone else working in the repository updates their plugin: once `main` pins the new release, an older plugin is
   refused with that instruction.

The rules are in [Dependency upkeep](product-specs/factory/dependency-upkeep.md#splice-upgrades) and
[Installation and doctor](product-specs/factory/installation.md#upgrades).

## Uninstalling

Uninstall the plugin from VS Code or the Copilot CLI. In the repository, remove `.github/splice/`, the SPLICE block in
`.github/copilot-instructions.md`, `.github/copilot/settings.json` if unused, the contract form, `research/README.md`
and the workflows you no longer want. Delete the ruleset in repository settings, and remove
`.git/hooks/post-checkout` (restoring `post-checkout.legacy` if present).

## Reference

### Setup commands

The Factory Assistant runs these through `python3 <plugin>/skills/splice-cli/scripts/splice.py <command>`; each
previews until it adds `--apply`, on your go for that step.

| Step | Command |
|---|---|
| Files | `install`, with `--execution-profiles low=MODEL,medium=MODEL,high=MODEL` (recommended; see [execution profile](work-contract.md#execution-profile)). On an existing repository it upgrades. |
| Labels | `github-setup labels` |
| Project | `github-setup project` (`--number N` reuses a Project, `--new` forces one) |
| Ruleset | `github-setup ruleset` (private repositories need a plan that supports rulesets) |
| Alerts | `github-setup alerts` |
| Doctor | `doctor` (writes only this clone's hook) |

Every option and refusal is in [Command line](technical-specs/factory/command-line.md#tool-commands) and
[Installation and doctor](product-specs/factory/installation.md#setup-steps); every `doctor` check is in
[Installation and doctor](product-specs/factory/installation.md#doctor). The lifecycle commands act with your `gh`
login; setup adds it to `delivery.trustedAuthors`. The SPLICE Factory Assistant uses the native session tools
(`create_session`, `send_message`, `list_sessions`, `get_session_context`, `archive_chat`); Leads use `rename_chat`.

### Repository layout after install

```text
.github/
  splice/config.json                  # yours: spliceVersion (the pin), default branch, labels, trusted authors,
                                      # Project, specs, research, CI suites, profiles
  workflows/pr-merge.yml              # PR fast gate: SPLICE's scope -> your suite jobs + SPLICE's spec check -> gate
  workflows/preview-release.yml       # full runs on the default branch; tags previews
  workflows/preview-release-check.yml # files the failure contract
  workflows/preview-release-bless.yml # releases a qualifying preview
  workflows/learnings-digest.yml      # daily digest of closure learnings
  workflows/dependency-dashboard.yml  # daily report-only dashboard of upgrades, SPLICE included
  renovate.json                       # dashboard settings; tracks the SPLICE pin
  ISSUE_TEMPLATE/contract.yml         # SPLICE core: the contract form, replaced by every upgrade
  pull_request_template.md
  copilot/settings.json               # recommends the SPLICE plugin to collaborators
  copilot-instructions.md             # the SPLICE block only; the rest is yours
docs/README.md, docs/product-specs/README.md, docs/technical-specs/README.md
                                      # seeded when absent: the spec indexes (see Specs)
research/README.md                    # seeded when absent: the research folder rules
```

Every other file is written once and then belongs to your project layer; the release notes say when one needs a
change ([Pinned execution](technical-specs/factory/pinned-execution.md#repository-contents)). SPLICE's reusable
workflows run from the SPLICE repository, so it must be readable by your repository's GitHub Actions (SPLICE is
public). The configuration keys are in [Configuration](technical-specs/factory/configuration.md).

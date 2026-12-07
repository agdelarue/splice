# Installation

Install the plugin, then open a chat with the **SPLICE Factory Assistant**. It checks your repository and walks you
through completing the setup, one previewed step at a time. From then on the factory runs, learns from its
deliveries and keeps itself and its dependencies current.

## What you install

You install one thing: the SPLICE plugin. It holds all of SPLICE: the SPLICE Factory Assistant agent, the `splice-*`
skills that tell each role how to work, and SPLICE's one command line, `splice.py` in the `splice-cli` skill, which
runs every lifecycle step, the CI scope and gate, the spec check, the cleanup sweep, setup and `doctor`. Your
repository gets no SPLICE code; the SPLICE Factory Assistant sets it up with you so it holds only:

| In your repository | What it is |
|---|---|
| `.github/splice/config.json` | Your settings, and `spliceVersion`: the one SPLICE version the repository pins |
| Thin workflows | `pr-merge.yml`, `preview-release*.yml`, `learnings-digest.yml`, `dependency-dashboard.yml`: their SPLICE jobs call SPLICE's reusable workflows at the pinned tag (`agdelarue/splice/.github/workflows/splice-*.yml@v<pin>`), which run the same `splice.py`; your own CI jobs sit beside them |
| SPLICE core files | The contract form `.github/ISSUE_TEMPLATE/contract.yml` and the SPLICE block in `.github/copilot-instructions.md`: written by `install` and replaced by every upgrade |
| Seeded files | PR template, `copilot/settings.json`, the spec and research indexes, the dependency dashboard settings |

**SPLICE core** is the plugin, its reusable workflows, the contract form and the SPLICE block in
`.github/copilot-instructions.md`; it changes only with a SPLICE upgrade. The lifecycle commands depend on the
contract form's exact format, so `doctor` (`contract-form`) flags a missing or locally edited form and `install`
restores it. Project-specific rules for issues, such as what must never be posted, belong in your own instructions,
not in the form. Everything in the repository is your **project layer**: its config, workflows,
forms, skills, instructions, tools and tests. That is where the factory's learnings land.

**No human entry point, no build tool.** `splice.py` is run only by the SPLICE framework itself: the Factory
Assistant, the Leads, the per-clone Git hook and the reusable workflows. You talk to the Assistant; you never run
`splice.py` yourself. SPLICE assumes no build tool and ships or recommends no Makefile targets or wrappers. The
project commands in `config.json` (each suite's `local` command, `narrow`, `cleanup.command`, `ci.scopeCommand`) are
any shell command your project chooses. A Makefile `test` target is only one of the hints setup reads to infer the
default test command.

**One pin, run as pinned.** Every `splice.py` command runs the release the checkout pins. When your plugin is newer,
it runs the pinned release, fetched once from its tag; when it is older, it refuses and asks you to update the plugin.
So the main checkout and each Lead's worktree run their own branch's pin, which is what lets a Lead deliver a SPLICE
upgrade. CI runs SPLICE at the workflows' tag, so `doctor` also checks that every SPLICE workflow tag equals the pin.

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

| Step | What it does |
|---|---|
| Files | Writes the config with the SPLICE pin, the thin workflows and the seeded files (see [layout](#repository-layout-after-install)). It asks which model to use for low, medium and high tiers, so each contract carries a tier and a budget. |
| Labels | Creates the labels the process uses. |
| Project | Creates a GitHub Project board with the six lanes. |
| Ruleset | Protects the default branch: PR required, exactly the `gate / CI gate` check, squash merges, no force push. An existing ruleset is updated rather than duplicated. |
| Alerts | Turns on Dependabot alerts, with automatic fix PRs off: fixes arrive as contracts. |

`doctor` also writes this clone's cleanup hook (`.git/hooks/post-checkout`, never committed), pointing at your
plugin's `splice.py`, and re-checks it after plugin updates. If your repository already has CI, the Assistant adopts
it with you (see below).

### Adopting a repository with existing CI

Your jobs keep running; they move under SPLICE's scope and gate. The Assistant runs each step and walks it with you:

1. **Inventory** the existing workflows and jobs: what each runs, when, and on which runners.
2. **Draft the test plan** (`splice.py plan --propose`: suites, stages and path rules from your workflows), and
   agree each suite's local command.
3. **Wire each job** into `pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate`: `needs: scope`, run only when
   scope selects its suite (`if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`), check out
   `${{ inputs.ref || github.sha }}`, and list it in the gate's `needs`. Declare jobs that legitimately skip as
   `skippable` or `exemptWhenTargeted` ([CI](ci.md#skipped-jobs)).
4. **Set `ci.runsOn`** to your runner labels; install renders it into SPLICE's calls.
5. **Update the ruleset**: `github-setup ruleset`, on your go, updates your existing ruleset to require exactly `gate / CI gate`
   (an old required check name would block every PR), never adding a second one.
6. **Review the plan** the Assistant shows from `splice.py plan --explain`: for a docs file, an unmapped path and one
   path per rule (or paths you name), which areas, suites, PR jobs, full jobs and local commands it selects.
7. **`doctor` all green**: the Assistant reruns it until every check passes. The setup PR's own CI run, through `gate / CI gate`, is the end-to-end
   proof before you merge it.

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
unlinked Project, a version skew) it tells you and fixes it with you.

## What runs on its own

| Machinery | What it does |
|---|---|
| `splice.py` | Every step of a delivery is a command that checks the facts and refuses anything out of order |
| PR Merge | The `gate / CI gate` required check, one PR at a time |
| Preview Release, Check and Bless | Full runs on the default branch tag previews; a failure files a fix contract; you bless releases |
| Learnings Digest | Daily: gathers what each delivery learned into one issue for the Assistant to triage with you |
| Dependency Dashboard | Daily: lists available upgrades of your dependencies and of SPLICE itself; Dependabot alerts cover security |
| Cleanup hook | Removes finished worktrees and branches, after the project's optional cleanup command (`cleanup.command`, e.g. tearing down an issue's test stack) succeeds for each done issue |

## Teammates

- The plugin is suggested to them when they open the repository (from `.github/copilot/settings.json`).
- Add each person's GitHub login to `delivery.trustedAuthors` in `.github/splice/config.json`.
- Each person's first chat with the Assistant writes the cleanup hook in their clone (`doctor` does it).
- Everyone's plugin must be at least the version the repository pins; an older one is refused and told to update.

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

## Uninstalling

Uninstall the plugin from VS Code or the Copilot CLI. In the repository, remove `.github/splice/`, the SPLICE block in
`.github/copilot-instructions.md`, `.github/copilot/settings.json` if unused, the contract form, `research/README.md`
and the workflows you no longer want. Delete the ruleset in repository settings, and remove
`.git/hooks/post-checkout` (restoring `post-checkout.legacy` if present).

## Reference

### Setup commands

The Factory Assistant runs these through `python3 <plugin>/skills/splice-cli/scripts/splice.py <command>`; each
previews until it adds `--apply`, on your go for that step.

| Step | Command | Options |
|---|---|---|
| Files | `install` | `--execution-profiles low=MODEL,medium=MODEL,high=MODEL` (recommended): a tier (which sets the model) and an AI-credit [budget](work-contract.md#execution-profile) per contract. On an existing repository it upgrades: one change moving the pin and the workflow tags. |
| Labels | `github-setup labels` | |
| Project | `github-setup project` | `--number N` to reuse a Project, `--new` to force one. Also creates the usage fields. |
| Ruleset | `github-setup ruleset` | Updates an existing repository ruleset that requires status checks (its required checks become exactly the gate) instead of adding one; reports organization rulesets and classic protection it cannot change. Private repositories need a plan that supports rulesets. |
| Alerts | `github-setup alerts` | |
| Doctor | `doctor` | Writes only this clone's hook. `version-pin` fails when your plugin is older than the pin and notes a pending upgrade when it is newer; `workflow-tags` checks every SPLICE workflow tag equals the pin; `workflow-runners` checks every SPLICE call passes the configured runner (`ci.runsOn`); `tiers` checks configured execution-profile tiers include `high`; `legacy-kit` flags SPLICE code an earlier version copied in; `cleanup` checks the optional project cleanup command exists; `test-plan` checks the test plan (`splice.py plan --propose` drafts one from existing workflows); `gate-needs`, `scope-control`, `candidate-checkout` and `plan-references` check `pr-merge.yml` wires it (every suite job in the gate's needs, run only when scope selects its suite, testing the candidate; named jobs and commands exist); `required-check` checks the default branch requires exactly `ci.gateJob`; `usage-fields` checks the Project has every usage field with its type and options; `contract-form` checks the contract form equals the pinned release's (missing or edited fails); `specs`, `pr-workflow` and `preview-release-workflow` check the seeded pieces. |

The lifecycle commands act with your `gh` login; setup adds it to `delivery.trustedAuthors`. The SPLICE Factory
Assistant uses the native session tools (`create_session`, `send_message`, `list_sessions`, `get_session_context`,
`archive_chat`); Leads use `rename_chat`.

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

Every other file is written once and then belongs to your project layer: upgrades move the pin and the SPLICE
workflow tags, replace the contract form and refresh the managed SPLICE block in `.github/copilot-instructions.md`,
and the release notes say when a file needs a change. SPLICE's reusable workflows run from the SPLICE
repository, so it must be readable by your repository's GitHub Actions (SPLICE is public).

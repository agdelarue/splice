---
name: splice-setup
description: "Set up, upgrade or fix SPLICE in a Git repository: its configuration and version pin, the thin workflows calling SPLICE's reusable workflows, the contract form, research and spec indexes, managed Copilot instructions, agent labels, the delivery-lane Project, the default-branch ruleset and this clone's cleanup hook. Use when doctor reports a failing check, when a repository lacks .github/splice/config.json, when upgrading SPLICE, or when asked to set up SPLICE or agentic delivery."
---

# SPLICE Setup

The procedure to make a repository ready for the Factory Assistant to dispatch Delivery Leads, or to fix what
`doctor` reports. All commands are the one SPLICE command line from the `splice-cli` skill:

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py <command> --target <repo> ...
```

`splice.py` is run only by the SPLICE framework (the Factory Assistant, Leads, the per-clone Git hook and the
reusable workflows), never by the human: never ask them to run it, and never add a Makefile target, script or other
wrapper for it. SPLICE assumes no build tool. The project commands in `config.json` (suite `local` commands,
`narrow`, `cleanup.command`, `ci.scopeCommand`) are any shell command the project chooses; a Makefile `test` target
is only one hint when inferring the default test command.

`<plugin>` is the SPLICE plugin root, two folders above this file. Run setup from the target repository's **primary
checkout**; an upgrade Lead runs `install` and `doctor` in its own worktree (Python 3.11+, `git`, `gh` authenticated with the `repo` and `project` scopes). Every step previews by
default: show the human the preview in plain words and get explicit approval before each `--apply`, one step at a
time. Steps that change GitHub settings (Project, ruleset) affect everyone on the repository. Bootstrap work is done
directly by the coordinator; no issue contract is needed to install the process itself.

## What lives where

SPLICE's code lives only in the plugin: nothing of it is copied into the repository. The repository holds:

| Kind | Files | Behavior |
|---|---|---|
| config | `.github/splice/config.json`, holding `spliceVersion`, the one SPLICE version it pins | Seeded once, then yours; `install` moves only the pin. |
| thin workflows | `workflows/pr-merge.yml`, `preview-release.yml`, `preview-release-check.yml`, `preview-release-bless.yml`, `learnings-digest.yml`, `dependency-dashboard.yml` | Seeded once, then yours. Their SPLICE jobs call `agdelarue/splice/.github/workflows/splice-*.yml@v<pin>`; your jobs sit beside them. `install` moves only the tags. |
| core | `ISSUE_TEMPLATE/contract.yml`, the contract form the lifecycle commands parse | Written by `install` and replaced by every upgrade; `doctor` (`contract-form`) flags a missing or edited form. Project-specific issue rules go in the project's own instructions, never in the form. |
| seeded | `renovate.json`, `pull_request_template.md`, `copilot/settings.json`, the spec indexes `docs/README.md`, `docs/product-specs/README.md`, `docs/technical-specs/README.md`, and `research/README.md` | Created only when absent; existing files are kept. |
| block | `.github/copilot-instructions.md` | Only the `splice:begin`/`end` block is inserted or replaced. |

Every SPLICE command runs the release the checkout pins (fetched once when the plugin is newer) and refuses when the
plugin is older than the pin. `install` always runs as the installed plugin and moves the pin to it.

## 1. Repository files

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py install --target <repo>            # preview
python3 <plugin>/skills/splice-cli/scripts/splice.py install --target <repo> --apply
```

The pin and the workflow tags are this plugin's version. The default branch comes from `origin/HEAD` (override
`--default-branch`). `delivery.trustedAuthors` is set to your authenticated `gh` login: the engine trusts only
checkpoints and statuses written by these accounts; add teammates' logins if several people run the commands. The
test command is inferred from `package.json`, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target
(override `--test-command`). With no match the test job fails with a message until configured: CI must never pass
silently.

**Execution profiles (recommended).** Ask the human which model each tier should run on (`low` for wording and small
changes, `medium` for features and fixes, `high` for key decisions and hard problems), then add
`--execution-profiles low=MODEL,medium=MODEL,high=MODEL`, so Leads run on the Tier's model. With or without it,
every contract fills Tier and Budget (`<tier>, <AI credits>`), Leads pause when the Budget is reached, and they
record usage at closure. The starting budget ranges (low 25–200, medium 150–800, high 250–3500 credits) can be tuned
in `config.json`. Without the option there is no model per tier; `doctor` keeps recommending it.

**Your CI jobs.** Keep the repository's jobs, moved into `pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate`
jobs. Each project job belongs to a suite in `config.json` `ci.suites`: it `needs: scope`, runs
`if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`, checks out `${{ inputs.ref || github.sha }}`, and is
listed in the `gate` job's `needs`. The gate passes `toJSON(needs)` to SPLICE, which refuses a configured job the
gate does not depend on and requires every applicable one to succeed. `scope` also outputs `areas`, `base` and
`candidate`. A `pr-merge.yml` that already exists is kept; the preview says what it lacks.

**The test plan.** `ci.suites` is the project's test plan (plugin `docs/ci.md`, Test plan): each suite's CI jobs,
its local command and the stages where it must pass (`local` before the Lead's proof, `pr` in the fast gate, `full`
in full runs), with `areas` and `areaRules` selecting suites by changed files (a rule's `add` adds suites, for
example a dependency audit on lock-file changes). Setup seeds `checks` (the detected test command, also local) and
`specs`. On an existing repository, run `splice.py plan --propose` and walk the draft with the human, suite by
suite: confirm each suite's stages, add the local command a Lead should run (and a `narrow` command where the
project has a test selector), and the path rules; then write it into `config.json`. A job that runs several suites
reports a `verdicts` output per suite.

Review the rendered `pr-merge.yml` and `config.json` with the human, then commit through a normal PR.

**Adopting a repository with existing CI.** Walk these with the human, one previewed step at a time:

1. Inventory the existing workflows and jobs: what each runs, on which events and paths, and on which runners.
2. `splice.py plan --propose`: draft suites, stages and area rules from them; agree each suite's local command.
3. Move each job into `pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate`, under scope control:
   `needs: scope`, `if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')` (`scope-control`), checking out
   `${{ inputs.ref || github.sha }}` (`candidate-checkout`), and listed in the gate's `needs` (`gate-needs`). A job
   that legitimately skips is declared `skippable` or `exemptWhenTargeted` in its suite.
4. Set `ci.runsOn` to the repository's runner labels, then `install --apply` renders it into SPLICE's calls.
5. `github-setup ruleset`: the preview updates the existing ruleset to require exactly `gate / CI gate`, replacing
   an old required check (which would block every PR), never adding a second ruleset (`required-check`).
6. `splice.py plan --explain` (or `--explain PATH ...`): review with the human which areas, suites, PR jobs, full jobs
   and local commands each sample path selects, before any PR.
7. `doctor` until every check passes; then the setup PR's own CI run, through `gate / CI gate`, is the end-to-end
   proof before merging it.

## 2. GitHub

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py github-setup labels  --target <repo> [--apply]
python3 <plugin>/skills/splice-cli/scripts/splice.py github-setup project --target <repo> [--number N | --new] [--title T] [--apply]
python3 <plugin>/skills/splice-cli/scripts/splice.py github-setup ruleset --target <repo> [--apply]
python3 <plugin>/skills/splice-cli/scripts/splice.py github-setup alerts  --target <repo> [--apply]
```

- `labels`: creates or updates `agent-intake`, `agent-ready`, `agent-taken`, `queued-for-ci`, `ci-full-failure`,
  `ci-runner-failure`, `dependencies`, `security`, `learnings-digest` and `learnings-collected`.
- `project` (required: the lifecycle reads and writes its Status lanes): reuses the Project recorded in
  `config.json`, uses `--number`, or creates one (`--new` forces a new one); it is linked to the repository, sets
  its Status options to the six lanes, and records IDs in `config.json`. An existing Project with other Status
  options needs `--replace-status-options`; that clears statuses that used removed options, so confirm with the
  human first. It also creates the missing usage fields `Tier` (single select of the configured tiers, else `low`,
  `medium` and `high`), `Model`, `Effort` (text), `Budget`, `AI credits used`, `Agent-min`, `Elapsed min`
  (number) and `Resource coverage` (single select); an existing field of another type or lacking options is only
  reported.
- `ruleset`: requires a PR, the `gate / CI gate` check (`ci.gateJob`, branch up to date) and squash merges on the
  default branch, and blocks deletion and force pushes. When a repository ruleset already requires status checks,
  it updates that ruleset instead of adding one: its required checks become exactly the gate, SPLICE's rules it lacks
  are added and its other rules and bypass list are kept; the preview shows the checks it required. Organization
  rulesets and classic branch protection requiring other checks are reported for their owners to change. In a
  repository holding SPLICE's source (SPLICE's own, or a fork publishing it), it also creates the `splice release
  tags` ruleset, refusing to update or delete `v*` tags (creating them stays allowed, for previews and bless), and
  enables GitHub immutable releases. Private repositories need a plan that supports rulesets;
  report a 403 as a limitation rather than working around it.
- `alerts`: Dependabot alerts on, its automatic fix PRs off; fixes arrive as contracts. With the seeded dependency
  dashboard (which also tracks SPLICE's own releases), this is dependency upkeep, part of every install.

Commit the updated `config.json` after `project --apply`.

## 3. Verify

```bash
python3 <plugin>/skills/splice-cli/scripts/splice.py doctor --target <repo>
```

All checks should report `ok: true`. `doctor` writes only this clone's `.git/hooks/post-checkout`, never committed:
it holds this plugin's resolved `splice.py` path, chains an existing hook as `post-checkout.legacy`, and on
linked-worktree creation starts `splice.py clean --apply` in the background, so done deliveries' worktrees and
branches are removed without agent action. Each run re-checks the path, so it follows plugin updates. Checks to read:

| Check | Fails when |
|---|---|
| `version-pin` | The plugin is older than `spliceVersion` (update it). A newer plugin passes, noting the pending upgrade. |
| `workflow-tags` | A call of SPLICE's reusable workflows is not at `v<pin>`, or no workflow calls them. |
| `legacy-kit` | An earlier SPLICE copy (`.github/splice/scripts/`, `hooks/`, `VERSION`) or a workflow running it remains. |
| `pr-workflow`, `preview-release-workflow` | `pr-merge.yml` or `preview-release.yml` lacks a SPLICE job, the run-name, the `suites` input, `actions: write` on select, or `ci.gateJob` naming its gate. |
| `workflow-runners` | A call of SPLICE's reusable workflows does not pass the configured runner (`ci.runsOn`) as `runs-on`, or `ci.runsOn` is not a label or a list of labels. |
| `cleanup` | A project cleanup command is named (`cleanup.command`) but its program is missing; the command is optional. |
| `test-plan` | The test plan is missing (`ci.suites`), invalid or incomplete: no suite runs locally, a gate job belongs to no suite, a suite lacks a stage or a local suite a command, or a `narrow` command is missing. |
| `gate-needs` | A job of a suite is missing from the gate's `needs` (the gate refuses every run) or from `pr-merge.yml`. |
| `scope-control` | A suite job does not need `scope`, its `if:` does not test its suite in `needs.scope.outputs.suites` (it runs on every PR; declared `skippable`/`exemptWhenTargeted` jobs may use their own condition), or it tests an unknown suite (it never runs). |
| `candidate-checkout` | A suite job checks out the event's commit instead of `${{ inputs.ref \|\| github.sha }}` or scope's `candidate`, so full runs would not test the commit they tag. |
| `plan-references` | `skippable` or `exemptWhenTargeted` names a job missing from the workflow, or `ci.scopeCommand`'s program is missing. |
| `required-check` | The default branch (its rulesets and classic protection, read through `gh`) does not require exactly `ci.gateJob`: a missing requirement leaves merges unprotected, and another required check, such as an old gate name, blocks every PR. `github-setup ruleset` previews the fix. |
| `release-tags` | Only in a repository holding SPLICE's source: no active tag ruleset refusing update and deletion of `v*` tags, or immutable releases off. |
| `usage-fields` | The Project lacks a usage field, or one has another type or lacks options: usage records skip them. `github-setup project --apply` creates missing ones. |
| `tiers` | `executionProfiles.tiers` is set without `high`, the Tier of every `hitl-` contract. |
| `contract-form` | The contract form is missing or differs from the pinned release's (a local edit): `install --apply` restores it. |
| `specs`, `instructions`, `dependency-upkeep` | A seeded piece is missing or incompatible. |
| `project`, `labels`, `trusted-authors`, `gh-auth`, `git-hook` | GitHub or this clone is not ready. |

The SPLICE Factory Assistant runs `doctor` silently at the start of every chat: it says nothing when every check
passes, and otherwise walks these steps with the human. Then confirm with a real but small issue: the Assistant
writes and validates a contract, approves it and, on your go, dispatches a Lead. The Lead proves its criteria and
queues; the queue step runs the PR through `scope / CI scope` and `gate / CI gate`, merges, and the issue ends
Completed.

## Upgrade

SPLICE is a dependency of the repository: the Dependency Dashboard lists newer releases, grouping the pin and the
workflow tags as one SPLICE update. An upgrade is a whole-release contract delivered by a Lead (see the Factory
Assistant's dependencies reference): the human first updates their plugin, which keeps running each checkout's pinned
release; the Lead runs `splice.py install --apply` in its worktree, which moves `spliceVersion` and every SPLICE
workflow tag together and keeps your files, so its worktree and its PR's CI run the new release; the queue merges it,
and everyone else updates their plugin. The preview also flags:

- A repository from before SPLICE ran from the plugin: `install` removes `.github/splice/scripts/`, `hooks/`,
  `VERSION`, `README.md` and `full-ci-failure.md`, and names each workflow still running `.github/splice/scripts/`.
  Replace those steps with the template's calls of SPLICE's reusable workflows in the same PR, set `ci.gateJob` to
  `gate / CI gate`, then rerun `github-setup ruleset --apply` so the ruleset requires the new check name.
- `config.json` without `delivery.trustedAuthors`, the `specs` suite or `executionProfiles`.
- No contract form, or an edited one (`ISSUE_TEMPLATE/contract.yml`): `install` writes SPLICE's; move any project
  rule it held into the project's own instructions. `validate`, `approve` and `amend` refuse the old work form
  (`work.yml`). Contracts already approved in the old form keep moving; the Factory
  Assistant rewrites every open contract into the new form through a normal amendment.
- An existing `docs/README.md` that is not a spec index is kept; the spec check skips index coverage until it is
  converted (`type: index`, the root domain, one line per tree index) when the repository adopts specs.
- Superseded SPLICE workflows (`nightly.yml`, `release.yml`, `ci.yml`, `full-ci.yml`, `full-ci-failure.yml`,
  `bless.yml`): adopt the new ones and delete the old.

## Recommend the plugin to collaborators

The seeded `.github/copilot/settings.json` registers this plugin's marketplace and enables it by default for the
repository. Collaborators need read access to the plugin repository, and GitHub Actions in the repository must be
allowed to use SPLICE's public reusable workflows.

---
name: splice-setup
description: "Install, upgrade or verify the SPLICE repository kit in a Git repository: contract form, research folder rules, lifecycle CLIs, PR Merge fast gate, Preview Release full runs with previews, bless and failure reporting, managed Copilot instructions, agent labels, the delivery-lane Project, the default-branch ruleset and the local cleanup hook. Use when a repository lacks .github/splice/config.json, when upgrading the plugin, or when asked to set up SPLICE or agentic delivery."
---

# SPLICE Setup

Bootstraps a repository so the Factory Assistant can dispatch Delivery Leads. Scripts live beside this file:
`scripts/install.py` and `scripts/github_setup.py` (Python 3.11+, `git`, authenticated `gh` with `repo` and
`project` scopes). Run them from the target repository's **primary checkout**. Every step previews by default;
show the human the preview and get explicit approval before each `--apply`. Steps that change GitHub settings
(Project, ruleset) affect everyone on the repository.

## 1. Repository files

```bash
python3 <skill-dir>/scripts/install.py files --target <repo>            # preview
python3 <skill-dir>/scripts/install.py files --target <repo> --apply
```

| Kind | Files | Behavior |
|---|---|---|
| managed | `.github/splice/{scripts/,hooks/,full-ci-failure.md,README.md,VERSION}` | Created or replaced on every apply; scripts a newer kit retired are removed. |
| seeded | `config.json`, `workflows/pr-merge.yml`, `workflows/preview-release.yml`, `workflows/preview-release-check.yml`, `workflows/preview-release-bless.yml`, `workflows/dependency-dashboard.yml`, `renovate.json`, `ISSUE_TEMPLATE/contract.yml`, `pull_request_template.md`, `copilot/settings.json`, the spec indexes `docs/README.md`, `docs/product-specs/README.md`, `docs/technical-specs/README.md`, and `research/README.md` (the research folder rules) | Created only when absent; existing files are kept. |
| block | `.github/copilot-instructions.md` | Only the `splice:begin`/`end` block is inserted or replaced. |

The default branch comes from `origin/HEAD` (override `--default-branch`). `delivery.trustedAuthors` in the
config is set to your authenticated `gh` login: the engine trusts only checkpoints and statuses written by these
accounts. Add teammates' logins if several people run the CLIs. The CI test command is inferred from
`package.json`, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target (override `--test-command`). With no
match the test job fails with a message until configured: CI must never pass silently.

**Execution profiles (recommended).** Ask the human which model each tier should run on (`low` for wording and small
changes, `medium` for features and fixes, `high` for key decisions and hard problems), then add
`--execution-profiles low=MODEL,medium=MODEL,high=MODEL`. Every contract then fills Tier and Budget
(`<tier>, <AI credits>`); Leads run on the Tier's model, pause when the budget is reached, and record usage at closure. The starting
budget ranges (low 25–200, medium 150–800, high 250–3500 credits) can be tuned in `config.json`. Without the option,
contracts carry no budget; `doctor` keeps recommending it.

If the repository already has a CI workflow, keep it: install `pr-merge.yml`, then move the existing jobs into it.
If a `pr-merge.yml` already exists, it is kept and the preview flags it when it lacks the gate. Then merge the
template's `scope` and `CI gate` jobs into it, and list the existing jobs in `config.json` `ci.suites` and in the
gate's `needs`.

Review the rendered `pr-merge.yml` and `config.json` with the human, then commit through a normal PR. Bootstrap work is
done directly by the coordinator; no issue contract is needed to install the process itself.

## 2. GitHub

```bash
python3 <skill-dir>/scripts/github_setup.py labels  --target <repo> [--apply]
python3 <skill-dir>/scripts/github_setup.py project --target <repo> [--number N | --new] [--title T] [--apply]
python3 <skill-dir>/scripts/github_setup.py ruleset --target <repo> [--apply]
python3 <skill-dir>/scripts/github_setup.py alerts  --target <repo> [--apply]
```

- `alerts`: Dependabot alerts on, its automatic fix PRs off; fixes arrive as contracts. With the seeded dependency
  dashboard (which also tracks SPLICE's own releases), this is dependency upkeep, part of every install.

- `labels`: creates or updates `agent-intake`, `agent-ready`, `agent-taken`, `queued-for-ci`, `ci-full-failure`,
  `ci-runner-failure`, `dependencies`, `security`, `learnings-digest` and `learnings-collected`.
- `project` (required: the lifecycle reads and writes its Status lanes): reuses the Project recorded in `config.json`, uses `--number`, or creates one (`--new` forces a new
  one); it is linked to the repository, sets its Status options to the six
  lanes, and records IDs in `config.json`. An existing Project with other Status options needs
  `--replace-status-options`; that clears statuses that used removed options, so confirm with the human first.
  When `config.json` sets `executionProfiles`, it also creates the missing usage fields `Tier` (single select of the
  configured tiers), `Model`, `Effort` (text), `Budget`, `AI credits used`, `Agent-min`, `Elapsed min` (number) and
  `Resource coverage` (single select); an existing field of another type or lacking options is only reported.
- `ruleset`: requires a PR, the `CI gate` check (branch up to date) and squash merges on the default branch, and
  blocks deletion and force pushes. Private repositories need a plan that supports rulesets; report a 403 as a
  limitation rather than working around it.

Commit the updated `config.json` after `project --apply`.

## 3. Local cleanup hook (per clone)

```bash
python3 <skill-dir>/scripts/install.py git-hook --target <repo> [--apply]
```

It installs a small `post-checkout` wrapper that runs the primary checkout's tracked
`.github/splice/hooks/post-checkout` on every checkout, so kit upgrades take effect without reinstalling. That
hook starts `splice_clean.py --apply` in the background whenever a linked worktree is created, so done deliveries'
worktrees and branches are removed without agent action. An existing hook is chained as `post-checkout.legacy`. Preview the sweep at any time:
`python3 .github/splice/scripts/splice_clean.py`.

## 4. Verify

```bash
python3 <skill-dir>/scripts/install.py doctor --target <repo>
```

All checks should report `ok: true`. The SPLICE Factory Assistant runs `doctor` at the start of every chat, so a
missing or broken piece is reported and completed with the human, and nothing is said when every check passes.
`kit-version` names the side that is behind (the repository kit or this person's plugin); `contract-form` flags a
missing contract form; `core-intact` flags local edits to SPLICE core, which this repository never changes. Then confirm with a real but small issue: the Assistant writes and validates
a contract, approves it and, on your go, dispatches a Lead. The Lead proves its criteria and queues; the queue step
runs the PR through `CI scope` and `CI gate`, merges, and the issue ends Completed.

## Upgrade

SPLICE is a dependency of the repository: the Dependency Dashboard lists newer releases, and the upgrade is a whole
release delivered as a contract (see the Factory Assistant's dependencies reference). After updating the plugin, rerun `install.py files` (preview, then apply). Managed files and the instructions
block update, and retired scripts are removed; your config and seeded files are untouched, so the preview flags
what they need:

- The PR merge workflow (`ci.workflow` in `config.json`) lacking the run-name `#<issue> · PR <pr> · <head>/<base>`,
  the `suites` input or the gate job: copy them from the template. The queue step cannot merge, and the preview
  release cannot call it, until it is updated.
- Workflows installed under earlier names (`ci.yml`, `full-ci.yml`, `full-ci-failure.yml`, `bless.yml`) are kept
  and stay configured; the new names are not seeded beside them, since both copies would run. To adopt the new
  names, follow Renaming a workflow in the plugin's `docs/ci.md`.
- `config.json` without `delivery.trustedAuthors`: add the `gh` logins that run the lifecycle CLIs.
- No contract form (`ISSUE_TEMPLATE/contract.yml`): copy it from the template; `validate`, `approve` and `amend`
  refuse the old work form (`work.yml`), naming the contract form (`doctor` checks `contract-form`). Contracts
  already approved in the old form keep moving; the Factory Assistant rewrites every open contract into the new form
  through a normal amendment. Completed contracts are never changed.
- No `research/README.md`: it is seeded when absent. `"research": "research"` in `config.json` sets the research
  root (`null` turns the research rules off); research-only PRs select the `docs` CI area.
- An existing `docs/README.md` that is not a spec index is kept; the spec check skips index coverage until it is
  converted (`type: index`, the root domain, one line per tree index) when the repository adopts specs.
- A PR merge workflow without the Spec check job (`specs`, running `splice_specs.py`), or `config.json` without the
  `specs` suite, its `specs` area and the `docs/` area rule: copy them from the template so the `CI gate` covers
  the specs. The spec indexes under `docs/` are seeded when absent; `specs` in `config.json` sets the docs root and
  the root domain (default: the repository name).
- Superseded workflows (`nightly.yml` → `preview-release.yml`, `release.yml` → `preview-release-bless.yml`): adopt
  the new ones and delete the old.

Then run `doctor`; it checks the same things. Other missing config keys use their defaults.

## Recommend the plugin to collaborators

The seeded `.github/copilot/settings.json` registers this plugin's marketplace and enables it by default for the
repository. Collaborators need read access to the plugin repository.

---
name: sdlc-setup
description: "Install, upgrade or verify the agentic-sdlc repository kit in a Git repository: work-contract form, lifecycle CLIs, PR Merge fast gate, Preview Release full runs with previews, bless and failure reporting, managed Copilot instructions, agent labels, the delivery-lane Project, the default-branch ruleset and the local cleanup hook. Use when a repository lacks .github/agentic-sdlc/config.json, when upgrading the plugin, or when asked to set up agentic delivery."
---

# SDLC Setup

Bootstraps a repository so the Project Assistant can dispatch Delivery Leads. Scripts live beside this file:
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
| managed | `.github/agentic-sdlc/{scripts/,hooks/,full-ci-failure.md,README.md,VERSION}` | Created or replaced on every apply; scripts a newer kit retired are removed. |
| seeded | `config.json`, `workflows/pr-merge.yml`, `workflows/preview-release.yml`, `workflows/preview-release-check.yml`, `workflows/preview-release-bless.yml`, `ISSUE_TEMPLATE/work.yml`, `pull_request_template.md`, `copilot/settings.json` | Created only when absent; existing files are kept. |
| block | `.github/copilot-instructions.md` | Only the `agentic-sdlc:begin`/`end` block is inserted or replaced. |

The default branch comes from `origin/HEAD` (override `--default-branch`). `delivery.trustedAuthors` in the
config is set to your authenticated `gh` login: the engine trusts only checkpoints and statuses written by these
accounts. Add teammates' logins if several people run the CLIs. The CI test command is inferred from
`package.json`, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target (override `--test-command`). With no
match the test job fails with a message until configured: CI must never pass silently.

**Execution profiles (recommended).** Ask the human which model each tier should run on (`low` for wording and small
changes, `medium` for features and fixes, `high` for key decisions and hard problems), then add
`--execution-profiles low=MODEL,medium=MODEL,high=MODEL`. Every contract then declares a Tier, its Model and a Budget
in AI credits; Leads run on that model, pause when the budget is reached, and record usage at closure. The starting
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
```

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
`.github/agentic-sdlc/hooks/post-checkout` on every checkout, so kit upgrades take effect without reinstalling. That
hook starts `sdlc_clean.py --apply` in the background whenever a linked worktree is created, so done deliveries'
worktrees and branches are removed without agent action. An existing hook is chained as `post-checkout.legacy`. Preview the sweep at any time:
`python3 .github/agentic-sdlc/scripts/sdlc_clean.py`.

## 4. Verify

```bash
python3 <skill-dir>/scripts/install.py doctor --target <repo>
```

All checks should report `ok: true`. Then confirm with a real but small issue: the Assistant writes and validates
a contract, records your approval and dispatches a Lead. The Lead proves its criteria and queues; the queue step
runs the PR through `CI scope` and `CI gate`, merges, and the issue ends Completed.

## Upgrade

After updating the plugin, rerun `install.py files` (preview, then apply). Managed files and the instructions
block update, and retired scripts are removed; your config and seeded files are untouched, so the preview flags
what they need:

- The PR merge workflow (`ci.workflow` in `config.json`) lacking the run-name `#<issue> · PR <pr> · <head>/<base>`,
  the `suites` input or the gate job: copy them from the template. The queue step cannot merge, and the preview
  release cannot call it, until it is updated.
- Workflows installed under earlier names (`ci.yml`, `full-ci.yml`, `full-ci-failure.yml`, `bless.yml`) are kept
  and stay configured; the new names are not seeded beside them, since both copies would run. To adopt the new
  names, follow Renaming a workflow in the plugin's `docs/ci.md`.
- `config.json` without `delivery.trustedAuthors`: add the `gh` logins that run the lifecycle CLIs.
- Superseded workflows (`nightly.yml` → `preview-release.yml`, `release.yml` → `preview-release-bless.yml`): adopt
  the new ones and delete the old.

Then run `doctor`; it checks the same things. Other missing config keys use their defaults.

## Recommend the plugin to collaborators

The seeded `.github/copilot/settings.json` registers this plugin's marketplace and enables it by default for the
repository. Collaborators need read access to the plugin repository.

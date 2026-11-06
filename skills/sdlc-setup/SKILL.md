---
name: sdlc-setup
description: "Install, upgrade or verify the agentic-sdlc repository kit in a Git repository: work-contract form, CI on GitHub Actions with the CI gate, release workflow, delivery scripts, managed Copilot instructions, agent labels, the delivery-lane Project, the default-branch ruleset and the local cleanup hook. Use when a repository lacks .github/agentic-sdlc/config.json, when upgrading the plugin, or when asked to set up agentic delivery."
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
| managed | `.github/agentic-sdlc/{scripts/,hooks/,README.md,VERSION}` | Created or replaced on every apply. |
| seeded | `config.json`, `workflows/ci.yml`, `workflows/nightly.yml`, `workflows/release.yml`, `ISSUE_TEMPLATE/work.yml`, `pull_request_template.md`, `copilot/settings.json` | Created only when absent; existing files are kept. |
| block | `.github/copilot-instructions.md` | Only the `agentic-sdlc:begin`/`end` block is inserted or replaced. |

The default branch comes from `origin/HEAD` (override `--default-branch`). The CI test command is inferred from
`package.json`, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target (override `--test-command`). With no
match the test job fails with a message until configured: CI must never pass silently.

If a `ci.yml` already exists, it is kept and the preview flags it when it lacks the gate. Then merge the
template's `scope` and `CI gate` jobs into it, and list the existing jobs in `config.json` `ci.suites` and in the
gate's `needs`.

Review the rendered `ci.yml` and `config.json` with the human, then commit through a normal PR. Bootstrap work is
done directly by the coordinator; no issue contract is needed to install the process itself.

## 2. GitHub

```bash
python3 <skill-dir>/scripts/github_setup.py labels  --target <repo> [--apply]
python3 <skill-dir>/scripts/github_setup.py project --target <repo> [--number N | --new] [--title T] [--apply]
python3 <skill-dir>/scripts/github_setup.py ruleset --target <repo> [--apply]
```

- `labels`: creates or updates `agent-intake`, `agent-ready`, `agent-taken`, `queued-for-ci` and
  `nightly-ci-failure`.
- `project`: reuses the Project recorded in `config.json`, uses `--number`, or creates one (`--new` forces a new
  one); it is linked to the repository, sets its Status options to the six
  lanes, and records IDs in `config.json`. An existing Project with other Status options needs
  `--replace-status-options`; that clears statuses that used removed options, so confirm with the human first.
- `ruleset`: requires a PR, the `CI gate` check (branch up to date) and squash merges on the default branch, and
  blocks deletion and force pushes. Private repositories need a plan that supports rulesets; report a 403 as a
  limitation rather than working around it.

Commit the updated `config.json` after `project --apply`.

## 3. Local cleanup hook (per clone)

```bash
python3 <skill-dir>/scripts/install.py git-hook --target <repo> [--apply]
```

It installs a `post-checkout` hook that starts `sdlc_clean.py --apply` in the background whenever a linked
worktree is created, so done deliveries' worktrees and branches are removed without agent action. An existing hook
is chained as `post-checkout.legacy`. Preview the sweep at any time:
`python3 .github/agentic-sdlc/scripts/sdlc_clean.py`.

## 4. Verify

```bash
python3 <skill-dir>/scripts/install.py doctor --target <repo>
```

All checks should report `ok: true`. Then confirm with a real but small issue: the Assistant creates a contract,
marks it Ready and dispatches a Lead. The Lead's PR shows `CI scope` and `CI gate`, and the issue ends Completed.

## Upgrade

After updating the plugin, rerun `install.py files` (preview, then apply). Managed files and the instructions
block update; your config and seeded files are untouched. Compare the template for any new seeded content worth
adopting.

## Recommend the plugin to collaborators

The seeded `.github/copilot/settings.json` registers this plugin's marketplace and enables it by default for the
repository. Collaborators need read access to the plugin repository.

# Installation

## Requirements

- VS Code with GitHub Copilot and agent plugins enabled (`chat.plugins.enabled`), using the **Copilot** agent
  harness. The Project Assistant needs the native session tools (`create_session`, `send_message`,
  `get_current_session`, `list_sessions`, `get_session_context`) and, to file finished Lead chats into Done, the
  native `archive_chat` action. Leads use the native `rename_chat` action.
- `git`, Python 3.11+, and the GitHub CLI authenticated with `repo` and `project` scopes
  (`gh auth refresh -s project`). The lifecycle CLIs act with this login; it must be listed in
  `delivery.trustedAuthors` (setup adds yours).
- A GitHub repository with an `origin` remote. Rulesets on private repositories require a plan that supports
  them.

## 1. Install the plugin

Pick one:

- **VS Code**: Command Palette → **Chat: Install Plugin from Source** → `https://github.com/agdelarue/agentic-sdlc`.
- **Copilot CLI**: `copilot plugin install agdelarue/agentic-sdlc`.
- **Marketplace**: `copilot plugin marketplace add agdelarue/agentic-sdlc`, then install `agentic-sdlc@agentic-sdlc`.
- **Local development**: add the clone to `chat.pluginLocations` in VS Code settings.

The repository is private; installers need read access to it.

Check that **Project Assistant** appears in the agent picker, and that the
`sdlc-setup` skill is listed.

## 2. Bootstrap a repository

Open the target repository's primary checkout, pick **Project Assistant**, and ask:

> Set up agentic delivery in this repository.

The Assistant uses the `sdlc-setup` skill. Each step previews first and asks before applying:

| Step | Command | Effect |
|---|---|---|
| Files | `install.py files` | Work form; PR Merge, Preview Release, Preview Release Check, Preview Release Bless and Learnings Digest workflows; lifecycle CLIs, PR template, config, scripts, Copilot instructions block, plugin recommendation. Add `--execution-profiles low=MODEL,medium=MODEL,high=MODEL` (recommended) so every contract carries a tier, model and AI-credit [budget](work-contract.md#execution-profile), and `--dependency-upkeep` to opt into [dependency upkeep](dependencies.md). |
| Labels | `github_setup.py labels` | `agent-intake`, `agent-ready`, `agent-taken`, `queued-for-ci`, `ci-full-failure`, `ci-runner-failure`, `dependencies`, `security`, `learnings-digest`, `learnings-collected`. |
| Project | `github_setup.py project` | Project with the six lanes, linked to the repository; IDs recorded in config. With `executionProfiles` configured, also the usage fields (`Tier`, `Model`, `Effort`, `Budget`, `AI credits used`, `Agent-min`, `Elapsed min`, `Resource coverage`). |
| Ruleset | `github_setup.py ruleset` | Default branch requires a PR, the `CI gate` check from GitHub Actions (branch up to date) and squash merges; no deletion or force push, no bypass. |
| Alerts (optional) | `github_setup.py alerts` | With dependency upkeep: Dependabot alerts on, Dependabot's automatic fix PRs off. |
| Hook | `install.py git-hook` | Local `post-checkout` wrapper that runs the tracked `.github/agentic-sdlc/hooks/post-checkout`, which sweeps done deliveries. |
| Verify | `install.py doctor` | Read-only readiness report. |

Commit the generated files through a normal PR. That first PR also exercises the CI gate.

You can run the scripts yourself from the plugin directory (`skills/sdlc-setup/scripts/`) with
`--target <repo>`. Add `--apply` once the preview looks right.

## 3. First delivery

1. Ask the Assistant for a small, real change. It writes and validates the contract, you approve in chat, and
   `approve` records that approval and moves the issue to Ready.
2. Say go for that issue. The Assistant dispatches a Delivery Lead in a new chat with its own worktree, bound to
   the issue, and shows you the link.
3. The Lead runs `start`, implements, records its proof plan and passing results, then `queue`. Its `watch` runs
   the queue step: promotion, fast-gate CI, premerge, merge and closure (Completed). It runs `close` (closure
   learnings and report), renames its chat `DONE #<issue>` and messages the Assistant, which archives the chat.
4. The next worktree creation sweeps the finished worktree and branch.

At any point, `python3 .github/agentic-sdlc/scripts/status.py --issue N --role assistant` shows the lane, whether
the state is consistent and what may happen next.

## Upgrading

Update the plugin (VS Code **Chat: Update Plugins**, or `copilot plugin update agentic-sdlc`), then ask the
Assistant to upgrade the repository kit (`install.py files`). Managed scripts and the instructions block are
replaced. Your `config.json`, workflows and templates are kept. `doctor` reports a version mismatch until you
upgrade. Workflows installed under earlier names keep working; see [Renaming a workflow](ci.md#renaming-a-workflow)
to adopt the new ones.

## Uninstalling

Uninstall the plugin from the client. In the repository, remove `.github/agentic-sdlc/`, the managed block in
`.github/copilot-instructions.md`, `.github/copilot/settings.json` if unused, the work form and the workflows you
no longer want. Delete the ruleset in repository settings, and remove `.git/hooks/post-checkout` (restoring
`post-checkout.legacy` if present).

## Repository layout after install

```text
.github/
  agentic-sdlc/
    config.json            # yours
    VERSION, README.md     # managed
    full-ci-failure.md     # managed: the failure contract template
    scripts/               # managed: assistant.py, lead.py, status.py, delivery/ engine,
                           #          sdlc_ci.py, sdlc_clean.py, sdlc_common.py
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

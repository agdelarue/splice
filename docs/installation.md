# Installation

## Requirements

- VS Code with GitHub Copilot and agent plugins enabled (`chat.plugins.enabled`), using the **Copilot** agent
  harness. The Project Assistant needs the native session tools (`create_session`, `send_message`,
  `get_current_session`, `list_sessions`, `get_session_context`).
- `git`, Python 3.11+, and the GitHub CLI authenticated with `repo` and `project` scopes
  (`gh auth refresh -s project`).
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
| Files | `install.py files` | Work form, CI, nightly and release workflows, PR template, config, scripts, Copilot instructions block, plugin recommendation. |
| Labels | `github_setup.py labels` | `agent-intake`, `agent-ready`, `agent-taken`, `queued-for-ci`, `nightly-ci-failure`. |
| Project | `github_setup.py project` | Project with the six lanes, linked to the repository; IDs recorded in config. |
| Ruleset | `github_setup.py ruleset` | Default branch requires a PR, the `CI gate` check and squash merges. |
| Hook | `install.py git-hook` | Local `post-checkout` hook that sweeps done deliveries. |
| Verify | `install.py doctor` | Read-only readiness report. |

Commit the generated files through a normal PR. That first PR also exercises the CI gate.

You can run the scripts yourself from the plugin directory (`skills/sdlc-setup/scripts/`) with
`--target <repo>`. Add `--apply` once the preview looks right.

## 3. First delivery

1. Ask the Assistant for a small, real change. It drafts the contract, you approve, and it marks the issue Ready.
2. It reserves the issue and starts a Delivery Lead in a new chat with its own worktree, then shows you the link.
3. The Lead sets Running and works. It opens the PR as a queued draft (Merging), waits for its CI turn, marks it
   ready, watches CI, runs premerge, merges, closes the issue (Completed), reports back and renames its chat
   `DONE #<issue>`.
4. The next worktree creation sweeps the finished worktree and branch.

## Upgrading

Update the plugin (VS Code **Chat: Update Plugins**, or `copilot plugin update agentic-sdlc`), then ask the
Assistant to upgrade the repository kit (`install.py files`). Managed scripts and the instructions block are
replaced. Your `config.json`, workflows and templates are kept. `doctor` reports a version mismatch until you
upgrade.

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
    scripts/               # managed: sdlc_contract, sdlc_status, sdlc_ci, sdlc_clean, sdlc_common
    hooks/post-checkout    # managed; installed into .git/hooks by install.py git-hook
  workflows/ci.yml         # seeded: draft-gated; scope -> suites -> CI gate
  workflows/nightly.yml    # seeded: daily full CI; failures open a triage issue
  workflows/release.yml    # seeded: exact-commit validation and publication
  ISSUE_TEMPLATE/work.yml  # seeded: the work contract form
  pull_request_template.md # seeded
  copilot/settings.json    # seeded: recommends this plugin to collaborators
  copilot-instructions.md  # managed block only
```

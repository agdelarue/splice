---
name: splice-init
description: "Install SPLICE, a supervised software factory on GitHub Copilot and GitHub, into the current repository through a setup PR. Use when the user runs /splice-init [version] or asks to install or set up SPLICE in a repository."
---

# Install SPLICE

SPLICE lives in each repository, pinned to one release: its skills and code (`.github/skills/splice-*`), the SPLICE
Factory Assistant agent, `.github/instructions/splice.instructions.md`, the contract form and `.splice/config.json`.
This skill only installs it; the repository's own copy runs everything afterwards.

Run, from the repository root (`<skill>` is this skill's folder):

```bash
python3 <skill>/scripts/splice_init.py [--version X.Y.Z]
```

1. If it prints `"installed": true`, SPLICE is already installed: tell the human to use the SPLICE Factory Assistant
   agent (upgrades and every other change are contracts it files), and stop.
2. Otherwise it previews, as JSON lines, what the release (the latest unless the human named a version) would write,
   and the two GitHub steps every issue read needs: the agent labels and the delivery Project (a new one, or the
   existing Project `--project-number N` names). Without a choice, the sole linked Project is proposed by name,
   number and URL. A missing Board with Status columns is part of that preview. The release infers existing
   `delivery.statusPrefix` from recent PR commit statuses and `issueBindingKey` from Git branch bindings.
   Show the proposed keys and any unresolved-key questions to the human; ask for unresolved values and pass
   `--status-prefix VALUE` and `--issue-binding-key VALUE`. Defaults are possible human choices, not observations.
   Rerun the preview with those choices, then show the human the files, keys and GitHub changes and ask for approval.
   The selected Project's lane preview shows every source lane, card count, target or unresolved question, and
   affected historical record-comment counts. Walk through each lane with the human; never guess unresolved
   targets. Write the resolved mapping as JSON and re-preview with `--lane-map FILE`. Obtain the human's go for
   the complete preview, then retain that file and pass `--confirm <preview digest>` on apply. Changed cards,
   comments or targets require a new preview and go. Adoption preserves the board, every card's mapped status
   and comment identities and unrelated bytes; it refuses while any issue is reserved or active.
3. On approval, rerun with `--apply` (and the same options): it creates or adopts the labels and the Project,
   records the Project in `.splice/config.json`, writes the files on the branch `splice/setup` and opens the setup
   PR. Give the human the PR link. It merges through the repository's existing checks and review. If a step fails,
   nothing is written and the checkout returns to its branch.
4. After the merge, the human opens a new chat with the SPLICE Factory Assistant agent, which runs doctor and files
   the Finalize SPLICE setup contract (workflows, test plan, GitHub settings) for a Lead to deliver.

Rules:

- Write nothing beyond what the script writes, and never merge the setup PR yourself.
- A repository set up by an earlier SPLICE layout (`.github/splice/config.json`) is migrated by an upgrade Lead in its
  worktree with `--apply --no-pr`, inside that Lead's contract, not here.
- An `error` line stops the install: report it to the human as printed.
- SPLICE runs on Linux, macOS and WSL2, with Python 3.11+, git and gh authenticated with the `repo` and `project`
  scopes (`gh auth refresh -s project`). Versions before 0.28.0 can't be installed this way.
- The default branch is read from the remote; if it can't be, ask the human and pass `--default-branch NAME`.
- Keep the requested release: a release that cannot supply a pre-install configuration preview reports that
  limitation rather than installing files to make its preview work.

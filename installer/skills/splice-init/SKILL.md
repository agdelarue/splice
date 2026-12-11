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
   and the two GitHub steps every issue read needs: the agent labels and the delivery Project (a new Project titled
   `SPLICE - <repository name>`,
   regardless of existing linked Projects). A new Board with Status columns is part of that preview. `--project-number N` is
   only for reinstalling onto an already SPLICE-shaped Project: exactly the six delivery lanes and required fields.
   That Project is reused unchanged, including its views; any other shape is refused with guidance to omit the
   number and create a new Project titled `SPLICE - <repository name>`. Existing boards, cards and delivery-record
   comments are never converted.
   The release infers the repository's own SPLICE history's existing
   `delivery.statusPrefix` from recent PR commit statuses and `issueBindingKey` from Git branch bindings.
   For each key with no history candidates, it uses the default (`splice/delivery` and `splice-issue`) without
   asking; one candidate is proposed unchanged. Ask only when several candidates exist for a key, and pass the
   human's choice with `--status-prefix=VALUE` or `--issue-binding-key VALUE`, then rerun the preview.
   Show the human the files, proposed keys and GitHub changes and ask for approval.
3. On approval, rerun with `--apply` (and the same options): it sets up the labels and the new Project
   (or records the unchanged numbered reinstall Project),
   records the Project in `.splice/config.json`, writes the files on the branch `splice/setup` and opens the setup
   PR. Give the human the PR link. It merges through the repository's existing checks and review. If a step fails,
   nothing is written and the checkout returns to its branch.
   In the final report, relay any `auto-add-sub-issues` recommendation from the Project step: once the Board is
   in place, tell the human to turn off **Auto-add sub-issues to project** in the Project's **Workflows** settings,
   using the workflow's settings link from the result (or the Project's Workflows page if its number is unreadable).
   It creates cards that aren't contracts, outside the delivery lanes. This is guidance only: never disable,
   delete or edit the workflow yourself, and do not block installation on its state.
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

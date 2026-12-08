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
2. Otherwise it previews, as JSON lines, what the release (the latest unless the human named a version) would write.
   Show the human the version, the files and any notes in plain words, and ask for approval.
3. On approval, rerun with `--apply`: it writes the files on the branch `splice/setup` and opens the setup PR. Give
   the human the PR link. It merges through the repository's existing checks and review.
4. After the merge, the human opens a new chat with the SPLICE Factory Assistant agent, which runs doctor and files
   the Finalize SPLICE setup contract (workflows, test plan, GitHub settings) for a Lead to deliver.

Rules:

- Write nothing beyond what the script writes, and never merge the setup PR yourself.
- A repository set up by an earlier SPLICE layout (`.github/splice/config.json`) is migrated by an upgrade Lead in its
  worktree with `--apply --no-pr`, inside that Lead's contract, not here.
- An `error` line stops the install: report it to the human as printed.
- SPLICE runs on Linux, macOS and WSL2, with Python 3.11+, git and an authenticated gh.

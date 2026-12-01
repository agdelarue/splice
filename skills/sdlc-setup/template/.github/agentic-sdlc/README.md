# agentic-sdlc repository kit

Installed by the agentic-sdlc plugin's `sdlc-setup` skill.

| Path | Ownership |
|---|---|
| `scripts/`, `hooks/`, `full-ci-failure.md`, `VERSION`, this README | Managed: replaced on upgrade. Do not edit locally. `.git/hooks/post-checkout` (from `install.py git-hook`) runs the tracked `hooks/post-checkout` on every checkout. |
| `config.json` | Yours: default branch, labels, trusted authors, Project IDs and CI suites/areas. |
| `.github/workflows/pr-merge.yml`, `preview-release.yml`, `preview-release-check.yml`, `preview-release-bless.yml`, `learnings-digest.yml` | Seeded once, then yours. Keep the `CI gate` job and its needs in sync with `config.json`. |
| `.github/ISSUE_TEMPLATE/work.yml`, `.github/pull_request_template.md` | Seeded once, then yours. |
| `.github/copilot-instructions.md` | Only the `agentic-sdlc:begin`/`end` block is managed. |

Scripts (Python 3.11+ standard library, `git` and authenticated `gh`). Every lifecycle CLI prints one JSON
result: exit 0 success, 2 refusal, 3 partial or unavailable.

| Script | Use |
|---|---|
| `assistant.py --issue N <command>` | Project Assistant, primary checkout: `status`, `validate`, `approve`, `dispatch`, `amend`, `shelve`, `ack`. |
| `lead.py --issue N <command>` | Delivery Lead, its own worktree: `status`, `start`, `proof`, `queue`, `pause`, `report`, `resume`, `complete`, `watch`, `close`. |
| `status.py --issue N --role lead\|assistant` | Read-only state, consistency and the commands that role may run now. |
| `delivery/` | The lifecycle engine: contract checks, GitHub records, transitions and the local queue step. |
| `sdlc_ci.py <command>` | Used by the workflows: PR scope and gate, full-run selection, preview tags, bless, failure reports. |
| `sdlc_clean.py [--apply] [--issue N]` | Preview (default) or remove done deliveries' worktrees and branches. |
| `sdlc_learnings.py [--dry-run]` | Used by the Learnings Digest workflow: adds the closure learnings of issues closed as completed and not yet labelled `learnings-collected` to the one open `learnings-digest` issue, then labels them collected. `--dry-run` prints the digest and writes nothing. |

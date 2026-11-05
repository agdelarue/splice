# agentic-sdlc repository kit

Installed by the agentic-sdlc plugin's `sdlc-setup` skill.

| Path | Ownership |
|---|---|
| `scripts/`, `hooks/`, `VERSION`, this README | Managed: replaced on upgrade. Do not edit locally. |
| `config.json` | Yours: default branch, labels, Project IDs and CI suites/areas. |
| `.github/workflows/ci.yml`, `release.yml` | Seeded once, then yours. Keep the `CI gate` job and its needs in sync with `config.json`. |
| `.github/ISSUE_TEMPLATE/work.yml`, `.github/pull_request_template.md` | Seeded once, then yours. |
| `.github/copilot-instructions.md` | Only the `agentic-sdlc:begin`/`end` block is managed. |

Scripts (Python 3.11+ standard library, `git` and authenticated `gh`):

| Script | Use |
|---|---|
| `sdlc_contract.py BODY\|-` | Validate a work-contract issue body; `--supporting-task FILE` validates a Task Agent assignment. |
| `sdlc_status.py get\|set --issue N [--status LANE]` | Read or write the issue's Project lane with readback. |
| `sdlc_ci.py scope\|aggregate` | Used by CI: select suites from the diff; fail the gate unless every selected job succeeded. |
| `sdlc_ci.py premerge --issue N --pr P --run R` | Prove the current head passed the gate against the current default branch; records `ci-premerge`. |
| `sdlc_ci.py release-candidate\|publish` | Used by the release workflow. |
| `sdlc_clean.py [--apply] [--issue N]` | Preview (default) or remove done deliveries' worktrees and branches. |

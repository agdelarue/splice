---
name: splice-cli
description: "SPLICE's one command line, splice.py, and all SPLICE code: the lifecycle engine, CI scope and gate, the spec check, the worktree sweep, the learnings digest, setup, doctor and GitHub setup. Use to run any SPLICE command; the role skills say which commands their role runs."
---

# SPLICE command line

All SPLICE code lives in this skill; nothing of it is copied into a repository. Run it as:

```sh
python3 <plugin>/skills/splice-cli/scripts/splice.py <command> [arguments]
```

`<plugin>` is the SPLICE plugin's root folder, two folders above this file. SPLICE's reusable workflows run the same
file from the SPLICE repository at the tag the repository pins, and `splice.py doctor` writes this clone's
`.git/hooks/post-checkout` with its resolved path. Requires Python 3.11+, `git` and an authenticated `gh`.

| Command | Use |
|---|---|
| `lead --issue N <command>` | Delivery Lead, in its own worktree: `status`, `start`, `proof`, `queue`, `pause`, `report`, `resume`, `complete`, `watch`, `close`. |
| `assistant --issue N <command>` | SPLICE Factory Assistant, in the primary checkout: `status`, `validate`, `approve`, `dispatch`, `amend`, `shelve`, `ack`. |
| `status --issue N --role lead\|assistant` | Read-only state, consistency and the commands that role may run now. |
| `ci <action>` | Run by SPLICE's reusable workflows: `scope`, `aggregate`, `full-candidate`, `preview-tag`, `bless-candidate`, `bless`, `full-failure`, `failure-ready`. |
| `clean [--apply] [--issue N]` | Preview (default) or remove done deliveries' worktrees and branches, first running the project's optional cleanup command (`cleanup.command`) for each done issue; a failing command keeps that target. |
| `usage [--since DATE] [--output FILE]` | Every recorded delivery usage record (tier, budget, model, credits, minutes, rework) of closed issues as CSV. Read-only. |
| `learnings [--dry-run]` | Adds the closure learnings of issues closed as completed and not yet labelled `learnings-collected` to the one open `learnings-digest` issue, then labels them collected. |
| `plan [--base REV] [--issue N]` / `plan --propose` | The test plan for your diff: the local commands to run before `proof` (each recorded for the exact head and base), the PR suites and jobs CI will run, the full suites. `--propose` drafts a test plan from an existing repository's workflows for the human to review. Read-only. |
| `specs [--base REV] [--contract FILE]` | The spec check: schema, requirements and scenarios, links, index coverage and requirement/test conformance against the base (default `origin/<defaultBranch>`); with `--contract`, the change against that issue body's Kind. One JSON report; exit 1 on errors. |
| `doctor [--target DIR]` | One JSON line per readiness check, exit 1 when any fails. Writes only this clone's post-checkout hook. |
| `install [--target DIR] [--apply] ...` | Sets SPLICE up in a repository, or upgrades a checkout to this plugin's version: one change bumping the pin and every SPLICE workflow tag. Runs in the primary checkout or a Lead's worktree. Previews unless `--apply`. |
| `github-setup labels\|project\|ruleset\|alerts [--apply]` | Agent labels, the delivery Project and its lanes, the default-branch ruleset requiring `gate / CI gate`, Dependabot alerts. |

Lifecycle commands print one JSON result: exit 0 success, 2 refusal, 3 partial or unavailable.

## One pin, run as pinned

Each checkout pins one SPLICE version: `spliceVersion` in `.github/splice/config.json`, the same version as the
`@vX.Y.Z` tag its workflows call SPLICE's reusable workflows at. Every command runs that pinned release:

- When this plugin is newer than the checkout's pin, `splice.py` runs the pinned release instead, fetched once from
  its tag (with `gh`) into `${XDG_CACHE_HOME:-~/.cache}/splice/<version>/` and checked against its `plugin.json`.
  So the primary checkout and every Lead worktree run their own branch's pin.
- When this plugin is older than the pin, commands refuse (`version-skew` for the lifecycle commands): update your
  plugin. Never work around a skew.
- `install` always runs as this plugin: it moves the checkout's pin and every SPLICE workflow tag to this plugin's
  version, in the primary checkout (setup) or in a Lead's worktree (an upgrade delivered as a contract).
- In CI, SPLICE runs at the workflow tag, which must equal the pin; `doctor` checks it.

The engine sits in `scripts/delivery/`; seeded project files in `template/`; the full CI failure contract in
`assets/full-ci-failure.md`.

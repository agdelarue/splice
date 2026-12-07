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
| `ci <action>` | Run by SPLICE's reusable workflows: `scope`, `aggregate`, `full-candidate`, `preview-tag`, `bless-candidate`, `bless`, `full-failure`. |
| `clean [--apply] [--issue N]` | Preview (default) or remove done deliveries' worktrees and branches. |
| `learnings [--dry-run]` | Adds the closure learnings of issues closed as completed and not yet labelled `learnings-collected` to the one open `learnings-digest` issue, then labels them collected. |
| `specs [--base REV] [--contract FILE]` | The spec check: schema, requirements and scenarios, links, index coverage and requirement/test conformance against the base (default `origin/<defaultBranch>`); with `--contract`, the change against that issue body's Kind. One JSON report; exit 1 on errors. |
| `doctor [--target DIR]` | One JSON line per readiness check, exit 1 when any fails. Writes only this clone's post-checkout hook. |
| `install [--target DIR] [--apply] ...` | Sets SPLICE up in a repository, or upgrades it to this plugin's version: one change bumping the pin and every SPLICE workflow tag. Previews unless `--apply`. |
| `github-setup labels\|project\|ruleset\|alerts [--apply]` | Agent labels, the delivery Project and its lanes, the default-branch ruleset requiring `gate / CI gate`, Dependabot alerts. |

Lifecycle commands print one JSON result: exit 0 success, 2 refusal, 3 partial or unavailable.

## One pin

The repository pins one SPLICE version: `spliceVersion` in `.github/splice/config.json`, the same version as the
`@vX.Y.Z` tag its workflows call SPLICE's reusable workflows at. Every command working on the repository refuses
(`version-skew` for the lifecycle commands) when this plugin's version differs, and names who must update: the
repository (`install --apply`, one PR) or your plugin. Never work around a skew.

The engine sits in `scripts/delivery/`; seeded project files in `template/`; the full CI failure contract in
`assets/full-ci-failure.md`.

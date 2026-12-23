---
name: splice-init
description: "Install SPLICE, a supervised software factory on GitHub Copilot and GitHub, into the current repository: one visible procedure that checks, installs, merges its setup PR and turns on the gate. Use when the user runs /splice-init [version] or asks to install or set up SPLICE in a repository."
---

# Install SPLICE

SPLICE lives in each repository, pinned to one release: its skills and code (`.github/skills/splice-*`), its reusable
workflows, the SPLICE Factory Assistant agent, `.github/instructions/splice.instructions.md`, the contract form and
`.splice/config.json`. This skill installs it in this chat, from the numbered summary to "open the SPLICE Factory
Assistant"; the repository's own copy runs everything afterwards. No follow-on setup contract is needed.

Run, from the repository root (`<skill>` is this skill's folder):

```bash
python3 <skill>/scripts/splice_init.py [--version X.Y.Z] [--project-number N]
```

Use this skill only from the trusted SPLICE marketplace. In Copilot CLI only, when the active host
identifies this as the registered `splice@splice` from the publisher, supports a named update and
policy and consent permit it, include `--cli-update` on the initial call. This permits only
[`copilot plugin update splice`](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference)
if step 1.1 finds it stale. Never infer permission or host identity from a binary on PATH. In
[VS Code](https://code.visualstudio.com/docs/agent-customization/agent-plugins) use host plugin management,
not a CLI installation. Never modify the plugin yourself, update all plugins or bypass policy.

An update on disk is not activation. Never continue in the old skill after an update. If the host
verifiably activates the published plugin and can reinvoke its skill, repeat the original invocation
there, starting at 1.1. Otherwise stop for a restart or new session and the same invocation, including
any requested version. No `--continue` on a freshness failure. A completed pin gets only the next steps
it supports, never an install or upgrade. For interrupted setup use the original checkout and progress.

## Showing the procedure

The script prints the procedure exactly as the person sees it: the summary block, then for each sub-step 1.1 to 4.4
a bold banner `**=== SPLICE INSTALL · STEP x.y / 4.4 · <name> ===**` with its results directly below, and an empty
line between steps. Relay its output verbatim, line for line, as it arrives:

- Start the chat with the summary block: no introductory line before it and no commentary between steps.
- Result markers: `✓` done, `↷` skipped with its reason, `…` waiting (show only the latest waiting line of a step:
  it is replaced, not repeated), `✗` failed with its fix and the rerun that resumes there, `?` a question with its
  recommended answer.
- Steps 3.1 (checks) and 3.2 (review) poll GitHub until they finish; run the script so you can keep relaying
  its lines while it waits.

## What each exit code asks of you

| Exit | Meaning | You |
|---|---|---|
| 0 | Installed (the last lines are `**=== SPLICE INSTALL · DONE 4.4 / 4.4 ===**` and the next instruction), or SPLICE was already installed (step 1.1 says so and nothing changed) | Only at 4.4 open a new chat with the SPLICE Factory Assistant agent when your host can, otherwise tell the person to. At 1.1 stop. |
| 1 | Stopped at a `✗` (or a declined approval) | Help the person with the fix the line names. Once fixed, rerun with `--continue` in this chat; a later `/splice-init` resumes there too. Nothing is rolled back. |
| 2 | One or more `?` questions | Ask the person in plain chat, with the recommended answer, then rerun with `--continue` and their answer. |
| 3 | Step 2.2 found existing CI to wire | Wire it as below, then rerun with `--continue`. |

Answers to a `?`, passed with `--continue`:

| Question | Option |
|---|---|
| 2.1: shared Lead defaults | `--execution-profiles=VALUE` for preview; repeat that exact value with `--confirm-profiles=DIGEST` only after confirmation |
| 2.1: explicitly install without profiles, or cancel setup | `--no-profiles`, or `--cancel-selection` and stop |
| 2.1: the command running existing tests that cannot be inferred | `--test-command=CMD` |
| 2.1: which conflicting `delivery.statusPrefix` to keep | `--status-prefix=VALUE` |
| 2.1: which conflicting `issueBindingKey` to keep | `--issue-binding-key=VALUE` |
| 2.6: shared defaults changed since confirmation | Refresh access, compare again and use `--confirm-profiles=DIGEST` only after separate confirmation, or restore the original choices |
| 2.6: the summary approval | `--approve`, or `--decline` |

At 2.1 follow the verified target's displayed guide privately. Refresh selectable Lead IDs from the
signed-in host and compare all three models and ranges before asking for confirmation. Recheck access
at confirmation; if any choice is unavailable or changed, stop and preview again. Pass only the shared
tier JSON, never a catalog, credentials, private paths or personal overrides. On an older target offering
models only, verify each ID the same way and preview `routine=MODEL,standard=MODEL,critical=MODEL` with
that release's ranges. Explain unsupported requests before writes; never infer consent to drop them.
No personal writes, Assistant model change, settings contract or second PR. Never combine this decision
with `--approve`. At 2.6 obtain separate approval to submit and merge the exact setup PR and require the
gate. A changed summary needs new approval.

## Wiring existing CI (step 2.2, exit 3)

The script has inventoried the existing workflows and jobs (shown as `found existing CI` lines), kept their runner
as `ci.runsOn`, seeded SPLICE's thin workflows and saved `splice.py plan --propose`'s draft test plan as
`splice-init-proposal.json` in the Git directory (`git rev-parse --git-common-dir`). On `splice/setup`:

1. Write the draft's suites, areas and area rules into `.splice/config.json` (`ci.suites`, `ci.areas`,
   `ci.areaRules`), keeping SPLICE's `checks` and `specs` suites, and give each suite the local command its notes
   name.
2. Move each listed job into `.github/workflows/pr-merge.yml` beside SPLICE's `scope`, `specs` and `gate` jobs, under
   scope control: `needs: scope`, `if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`, checking out
   `${{ inputs.ref || github.sha }}`, and listed in the gate's `needs`. In the original workflow remove only its
   `pull_request` trigger (the file only when no other trigger remains), so each job keeps running once.
3. Rerun with `--continue`: the script verifies the wiring with doctor's checks (`pr-workflow`, `test-plan`,
   `workflow-runners`, `gate-needs`, `scope-control`, `candidate-checkout`, `plan-references`), shows which suites
   sample paths select (`splice.py plan --explain`) and commits it to the setup PR.

## Rules

- The 2.6 approval covers exactly the setup branch content its summary showed: a change made afterwards, staged,
  unstaged or committed, makes the script show a new summary instead of pushing, and it merges only the head it
  pushed. Its writing steps refuse a checkout holding changes outside the installation, so your own changes are
  never committed, pushed or undone. It checks the setup PR's text with the release's publication check, signs in
  only through `gh`, and step 4.2 relays doctor's author-address and privacy guidance.
- Write nothing beyond what the script writes and the step 2.2 wiring. Never merge the setup PR, push to the default
  branch or change GitHub settings yourself: the script does it after the 2.6 approval.
- The delivery Project is a new one titled `SPLICE - <repository name>`, with its six lanes and Board, whatever
  Projects are already linked; existing boards, cards and delivery-record comments are never converted.
  `--project-number N` is only for reinstalling onto a Project that already has exactly SPLICE's six lanes,
  required fields and a Board grouped by Status; any other Project is refused before anything is written.
- SPLICE runs on Linux, macOS and WSL2, with Python 3.11+, git and gh authenticated with the `repo` and `project`
  scopes. The default branch is read from the remote, never asked. Versions before 0.28.0 can't be installed this
  way.
- A repository set up by an earlier SPLICE layout (`.github/splice/config.json`) is migrated by an upgrade Lead in its
  worktree with `--apply --no-pr`, inside that Lead's contract, not here.

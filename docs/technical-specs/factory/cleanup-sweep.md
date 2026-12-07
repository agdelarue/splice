---
type: technical-spec
domain: factory
summary: "The guarded sweep that removes done deliveries' worktrees and branches, and the project cleanup command it runs."
implements: ["LIFE-CLEAN-2", "LIFE-CLEAN-3", "LIFE-CLEAN-4"]
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/delivery-records.md"]
---

# Cleanup sweep

Every Lead works in its own linked worktree on its own local branch, and its queued work lives on the remote branch
named after the issue number. `splice.py clean` removes them once their issue is done. The per-clone hook starts
`clean --apply` from the primary checkout whenever a linked worktree is created; the Factory Assistant may run it too,
previewing first. Agents never remove these resources by hand.

Each target prints one JSON line `{"worktree", "branch", "result", "reason"?, "issues"?, "pr"?, "prs"?, "remote"?,
"config"?, "cleanup"?, "processes"?}` with `result` one of `would-remove`, `removed`, `kept`, `skipped`, `unmapped`
or `partial`. The last line is `{"retire-lead-chats": [...], "apply": <bool>}`.

## Sweep run
Status: implemented

### CLEAN-RUN-1: Preview by default

WHILE `clean` runs without `--apply`, it SHALL remove nothing and report each eligible target as `would-remove` with
the remote branch, branch config and cleanup calls it would remove or run.

#### Scenario: preview of a done delivery

Given a done issue's worktree and branches,
When `splice.py clean` runs,
Then its line reads `would-remove` with `remote`, `config` and `cleanup`, and the worktree still exists.

### CLEAN-RUN-2: One applying sweep

WHEN `clean --apply` starts while another applying sweep holds `splice-clean.lock` in the Git common directory, it
SHALL print `{"result": "skipped", "reason": "another delivery sweep is running"}` and exit 0 without inspecting
anything.

#### Scenario: two worktrees created at once

Given a sweep already applying,
When the hook starts a second `clean --apply`,
Then the second reports the sweep already running and exits 0.

### CLEAN-RUN-3: Fail closed

IF the sweep cannot read the repository's branch config or map branches to GitHub pull requests and issues, THEN it
SHALL print one `failed` line with the reason and exit 1 before acting on any target.

#### Scenario: GitHub unreachable

Given `gh` cannot reach GitHub,
When `splice.py clean --apply` runs,
Then it prints `{"result": "failed", "reason": "GitHub mapping unavailable: ..."}`, removes nothing and exits 1.

### CLEAN-RUN-4: One issue

WHERE `--issue N` is given, the sweep SHALL report and act on only the targets and orphan branch config mapped to
issue `N`.

#### Scenario: limited sweep

Given done issues 41 and 42,
When `splice.py clean --apply --issue 41` runs,
Then only issue 41's resources are removed.

### CLEAN-RUN-5: Exit status

WHEN the sweep finishes, it SHALL exit 1 when any target was `kept` or `partial` or orphan config could not be
removed, and 0 otherwise, `skipped` and `unmapped` targets included.

#### Scenario: open issue skipped

Given only a worktree whose issue is open,
When `splice.py clean --apply` runs,
Then its line reads `skipped` and the exit code is 0.

## Targets and mapping
Status: implemented

### CLEAN-MAP-1: Targets

WHEN the sweep inventories a clone, it SHALL take as targets every registered worktree and every local branch no
worktree has checked out.

#### Scenario: branch without worktree

Given a local branch `agents/41-fix` not checked out anywhere,
When the sweep runs,
Then it reports a line for `refs/heads/agents/41-fix` with no worktree.

### CLEAN-MAP-2: Protected targets

IF a target is the primary checkout, the worktree running the sweep, or on the default branch, a `release-*` branch,
or a branch matching a branch-protection rule or an enabled branch ruleset, THEN the sweep SHALL report it `skipped`
and leave it untouched.

#### Scenario: ruleset-protected branch

Given an enabled ruleset including `refs/heads/stable`,
When the sweep runs,
Then the `stable` branch is skipped as protected.

### CLEAN-MAP-3: Mapping to an issue

WHEN the sweep maps a target, it SHALL use only its binding `branch.<branch>.<issueBindingKey>` and the merged pull
requests of its remote branch (the issue number for a bound branch with merged pull requests, else the local name),
reporting `unmapped` for a detached head, an invalid binding, or no binding and no merged pull request, never guessing
from the branch name.

#### Scenario: unbound branch

Given a local branch with no binding and no merged pull request,
When the sweep runs,
Then the branch is reported `unmapped`.

### CLEAN-MAP-4: Merged head must contain the tip

IF a target's local tip is neither the merged pull request's head nor an ancestor of it, or its binding contradicts
the issues that pull request closes, THEN the sweep SHALL report it `skipped`.

#### Scenario: commits after merge

Given a branch whose PR merged and one more local commit made afterwards,
When the sweep runs,
Then it skips the branch: the local branch tip differs from the merged PR head.

## Done decision
Status: implemented

### CLEAN-DONE-1: Issue done

The sweep SHALL treat a mapped issue as done only when it is closed and either closed as not planned, in the
Completed lane, or not on the configured Project, reporting every other target `skipped` with the issue's state.

#### Scenario: closed in another lane

Given a closed issue whose Project lane is Running,
When the sweep runs,
Then its target is skipped: closed but its Project lane is Running.

### CLEAN-DONE-2: Closure pending

WHILE a done issue's latest acceptance has neither a completion report nor an Assistant `ack`, the sweep SHALL skip its
targets with `closure-pending`.

#### Scenario: Lead has not closed

Given an issue merged and closed whose Lead has not run `close`,
When the sweep runs,
Then the Lead's worktree is skipped with `closure-pending`.

## Safety checks
Status: implemented

### CLEAN-SAFE-1: Work in use is kept

IF a done target's worktree is locked, has uncommitted or untracked changes, or is named by one of the clone's Git
hooks, THEN the sweep SHALL skip it with the reason.

#### Scenario: untracked file

Given a done issue's worktree with an untracked file,
When the sweep runs,
Then the target is skipped: the worktree has uncommitted or untracked changes.

### CLEAN-SAFE-2: Remote tip matches

IF the remote branch exists and its tip differs from the merged pull request's head, or from the local tip when there
is no merged pull request, THEN the sweep SHALL skip the target.

#### Scenario: remote moved

Given a merged PR whose remote branch received a later push,
When the sweep runs,
Then the target is skipped: the remote branch tip differs from the merged PR head.

### CLEAN-SAFE-3: Processes listed, never signaled

WHEN processes have their working directory inside a target's worktree, the sweep SHALL list their ids under
`processes` and never signal them.

#### Scenario: shell left open

Given a shell whose working directory is inside a done worktree,
When the sweep previews the target,
Then the line lists the shell's process id and the shell keeps running.

## Removal
Status: implemented

### CLEAN-REMOVE-1: Removal order

WHEN `clean --apply` removes a done target, it SHALL run the cleanup calls, then delete the remote branch with a lease
on its expected tip, remove the worktree without forcing, delete the local branch only at its inventoried tip, delete
its remote-tracking ref, and remove its branch config section when the branch is under `branchPrefix`.

#### Scenario: full removal

Given a done issue 41 with worktree, local branch `agents/41-fix`, remote branch `41` and binding config,
When `splice.py clean --apply` runs,
Then each is removed in that order and the line reads `removed`.

### CLEAN-REMOVE-2: Partial removal

IF a removal step fails, THEN the sweep SHALL stop removing that target and report it `partial` with what remains,
the local branch being removed last so a later sweep finds the target again.

#### Scenario: worktree refuses removal

Given a done target whose worktree Git refuses to remove,
When `splice.py clean --apply` runs,
Then the line reads `partial` naming the worktree and the local branch, and the exit code is 1.

### CLEAN-REMOVE-3: Orphan branch config

WHEN the sweep finds a `branch.<branch>` config section under `branchPrefix` whose local branch no longer exists, it
SHALL remove the section, report it `would-remove` in a preview, and skip it when the branch was created meanwhile.

#### Scenario: config left behind

Given `branch.agents/40-docs.splice-issue` set and no branch `agents/40-docs`,
When `splice.py clean --apply` runs,
Then the config section is removed.

### CLEAN-RETIRE-1: Lead chats to retire

WHEN the sweep finishes, its last line SHALL list, under `retire-lead-chats`, the issues, worktree and branch of every
target it removed, or would remove in a preview.

#### Scenario: chats after a sweep

Given done issue 41 removed by the sweep,
When the sweep finishes,
Then `retire-lead-chats` lists issue 41 with its worktree and branch.

## Cleanup command
Status: implemented

### CLEAN-CMD-1: Call contract

WHERE `cleanup.command` is set, the sweep SHALL run, for each issue of a done target and before removing anything of
it, `<command> <issue> <worktree path> <branch>` (an empty quoted path for a branch without worktree) through the
shell from the primary checkout, with `SPLICE_ISSUE`, `SPLICE_WORKTREE` and `SPLICE_BRANCH` set, Git's repository
selector variables removed, and at most 900 seconds per call.

#### Scenario: test stack teardown

Given `"cleanup": {"command": "tools/teardown-issue-stack"}` and done issue 41 with worktree `/w/41`,
When `splice.py clean --apply` runs,
Then `tools/teardown-issue-stack 41 /w/41 agents/41-fix` runs from the primary checkout with `SPLICE_ISSUE=41`.

### CLEAN-CMD-2: Failing command keeps the target

IF a cleanup call fails or times out, THEN the sweep SHALL remove nothing of that target and report it `kept` with
the call's last output line, so the next sweep calls it again.

#### Scenario: teardown fails

Given a cleanup command that exits 1 printing `stack busy`,
When `splice.py clean --apply` runs,
Then the target is `kept` with reason ending `stack busy`, its worktree and branches remain, and the exit code is 1.

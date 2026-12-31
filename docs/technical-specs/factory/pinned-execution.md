---
type: technical-spec
domain: factory
summary: "How a repository runs one SPLICE, the release its default branch pins: the SPLICE files in each checkout, the version check, install and upgrade, CI identity, doctor's pin checks, the per-clone hook and SPLICE installed in itself."
implements: ["INSTALL-EXP-1", "INSTALL-EXP-2", "INSTALL-INIT-1", "INSTALL-INIT-2", "INSTALL-INIT-3", "INSTALL-INIT-4", "INSTALL-INIT-5", "INSTALL-FILES-1", "INSTALL-FILES-2", "INSTALL-FILES-3", "INSTALL-FILES-4", "INSTALL-FILES-5", "INSTALL-FILES-6", "INSTALL-FILES-7", "INSTALL-SETUP-1", "INSTALL-DOCTOR-3", "INSTALL-DOCTOR-4", "INSTALL-DOCTOR-6", "INSTALL-DOCTOR-12", "INSTALL-DOCTOR-17", "INSTALL-DOCTOR-18", "INSTALL-HOOK-1", "INSTALL-HOOK-2", "INSTALL-HOOK-3", "INSTALL-HOOK-5", "INSTALL-TEAM-1", "INSTALL-TEAM-3", "INSTALL-UPGRADE-2", "INSTALL-UPGRADE-3", "INSTALL-UPGRADE-10", "INSTALL-UPGRADE-11", "INSTALL-UPGRADE-12", "INSTALL-UPGRADE-13", "INSTALL-UPGRADE-14", "INSTALL-UPGRADE-15", "INSTALL-UPGRADE-16", "INSTALL-UPGRADE-17", "INSTALL-UPGRADE-18", "INSTALL-UPGRADE-19", "INSTALL-UPGRADE-20", "INSTALL-DOCTOR-20", "INSTALL-FILES-8", "INSTALL-FILES-9", "INSTALL-LOCAL-2", "INSTALL-LOCAL-3", "INSTALL-REMOVE-1", "INSTALL-PLATFORM-1", "LIFE-CLEAN-1", "INSTALL-COMPLETE-1", "INSTALL-COMPLETE-2", "INSTALL-COMPLETE-3", "ASSIST-UPGRADE-12"]
depends_on: ["docs/product-specs/factory/installation.md", "docs/product-specs/factory/factory-assistant.md", "docs/technical-specs/factory/configuration.md"]
---

# One SPLICE per repository

SPLICE is installed in the repository. In the current layout its SPLICE-owned files are byte for byte the pinned release's `kit/.github/`
tree: the skills `.github/skills/splice-*/`, the reusable workflows `.github/workflows/splice-*.yml`, the agent
`.github/agents/splice-factory-assistant.agent.md`, the instructions `.github/instructions/splice.instructions.md`
and the contract form `.github/ISSUE_TEMPLATE/splice-contract.yml`. All SPLICE code is in
`.github/skills/splice-cli/scripts/` (the entry `splice.py` and the engine `delivery/`), beside the release manifest
`.github/skills/splice-cli/version.json` (`name`, `version`, `repository`) and the seed templates
`.github/skills/splice-cli/templates/`. The configuration `.splice/config.json` pins the release: `spliceVersion`
and `spliceCommit`, the release's exact commit. The pinned release is a release, tagged `v<version>`, or a preview
release, tagged `v<version>-preview.<n>`, whose `spliceVersion` is the tag without its `v` (`1.5.0-preview.2`) and
whose `version.json` names the release version `<version>` (`1.5.0`) it was validated as. Project-owned seeded files, among them the thin workflows calling the
installed reusable workflows locally (`uses: ./.github/workflows/splice-<name>.yml`), come from the installed
templates.

Each checkout therefore holds the SPLICE of its commit, its CI included. There is no launcher, no per-machine cache
and no run-time fetch of SPLICE: only `/splice-init`, `splice.py upgrade` and the upgrade Lead's `lead proof` and
`lead queue` fetch a release from SPLICE's repository, by tag, verified against its commit, to install or replace
SPLICE's files and to verify the upgrade they produce. Everything else an installed repository needs to function, locally or in CI (the lifecycle commands,
doctor's `splice-files`, `setup`'s templates, CI's kit check and every reusable workflow), uses what is installed, so
it keeps working when SPLICE's repository is private or unreachable. The one exception is doctor in an upgraded
worktree, which runs the target release that the upgrade Lead's `lead proof` or `lead queue` already fetched and
verified, and never fetches.

## The repository's one version
Status: implemented

Outside GitHub Actions, `splice.py` compares the checkout's SPLICE with `spliceVersion` on
`origin/<defaultBranch>:.splice/config.json`, falling back to the checkout's own pin when that is unreadable (before
the setup pull request merges). The checkout's SPLICE is the checkout's own `spliceVersion` when its `version.json`
names that pin's release version (the pin without a `-preview.<n>` suffix), and otherwise its `version.json`
version. A pin's release version is what a `version.json` must name to hold that pin. Versions order as
`<major>.<minor>.<patch>`, and a preview release `<version>-preview.<n>` comes after every earlier release and every
preview release of `<version>` with a lower `<n>`, and before release `<version>`.

### PIN-RUN-1: A newer checkout runs the default branch's SPLICE

WHEN `splice.py` runs a command other than `install` outside GitHub Actions in a checkout whose SPLICE is newer than the default branch's pin, it SHALL replace itself with the default branch's `splice.py`, extracted with Git, running the same command and arguments with `SPLICE_DISPATCHED` set.

#### Scenario: upgrade Lead's worktree

Given `origin/main` pinning 1.4.0 and a Lead worktree where `splice.py upgrade 1.5.0 --apply` installed SPLICE 1.5.0,
When the Lead runs `splice.py lead --issue 9 status`,
Then SPLICE 1.4.0 from `origin/main` answers the command.

#### Scenario: upgrade Lead's worktree on a later preview release

Given `origin/main` pinning `1.5.0-preview.2` and a Lead worktree where `splice.py upgrade 1.5.0-preview.3 --apply` installed that preview release, both `version.json` naming 1.5.0,
When the Lead runs `splice.py lead --issue 9 status`,
Then SPLICE `1.5.0-preview.2` from `origin/main` answers the command.

### PIN-RUN-2: Checkout of the command

WHEN `splice.py` decides which SPLICE runs a command, it SHALL read the pins of the checkout containing the command's `--target` directory, or the current directory without one.

#### Scenario: doctor on another checkout

Given the current directory outside any checkout and `--target` naming a checkout,
When `splice.py doctor --target DIR` runs,
Then the version check compares with the pin on that checkout's default branch.

### PIN-RUN-3: Extraction once per tree

WHEN the default branch's SPLICE is needed, `splice.py` SHALL use `<git-common-dir>/splice/engines/<tree>/`, where `<tree>` is the Git tree of `origin/<defaultBranch>:.github/skills/splice-cli`, extracting it there with `git archive` only when absent, and refuse unless its `version.json` names the default branch's pin's release version.

#### Scenario: second command reuses the extraction

Given the default branch's SPLICE already extracted for its current tree,
When a second command in the newer worktree runs,
Then nothing is extracted again.

### PIN-RUN-4: A fetched release must be the release

IF a fetched release tag does not point to the expected commit (the pinned `spliceCommit`, or the commit `ls-remote` reported for the tag), or the fetched tree's `kit/.github/skills/splice-cli/version.json` names another version than the tag's release version (`<version>` for `v<version>` and `v<version>-preview.<n>`), THEN `splice.py` SHALL refuse to use it and keep nothing of the fetch.

#### Scenario: moved tag

Given an upgrade worktree pinning 1.5.0 at commit `a1…` and a tag `v1.5.0` now pointing to `b2…`,
When the upgrade's verification fetches the pinned release,
Then it fails, stating that tag `v1.5.0` points to `b2…`, not the pinned commit.

#### Scenario: preview release declaring the previous release

Given a tag `v1.5.0-preview.1` whose commit's `kit/.github/skills/splice-cli/version.json` says 1.4.0,
When `splice.py upgrade 1.5.0-preview.1` fetches it,
Then it refuses, stating that tag `v1.5.0-preview.1` does not hold version 1.5.0, and keeps nothing of the fetch.

### PIN-RUN-5: An older checkout refuses

IF the checkout's SPLICE is older than the default branch's pin, THEN every command that loads the configuration to act on the repository (`lead`, `assistant`, `status`, `ci`, `clean`, `plan`, `learnings`, `usage`, `setup`, `upgrade`, and `specs` in a configured checkout) SHALL refuse, saying `this checkout has SPLICE <running> but <branch> pins <pin>: pull <branch> and start a new chat`.

#### Scenario: teammate behind

Given `origin/main` pinning 1.5.0 and a checkout holding SPLICE 1.4.0,
When the Factory Assistant runs `splice.py assistant --issue 3 status`,
Then the command refuses `version-skew`, asking to pull main and start a new chat.

#### Scenario: teammate on the preview release main promoted

Given `origin/main` pinning 1.5.0 and a checkout pinning `1.5.0-preview.2`, both `version.json` naming 1.5.0,
When the Factory Assistant runs `splice.py assistant --issue 3 status`,
Then the command refuses `version-skew`, asking to pull main and start a new chat.

### PIN-RUN-6: Missing pin

IF the configuration pins no SPLICE version, THEN every command that loads the configuration to act on the repository SHALL refuse, naming `/splice-init`.

#### Scenario: configuration without a pin

Given a configuration without `spliceVersion`,
When `splice.py plan` runs,
Then it reports blocked: the configuration pins no SPLICE version, install SPLICE with /splice-init.

### PIN-RUN-7: No bytecode beside the committed code

WHEN `splice.py` runs, it SHALL write no Python bytecode beside SPLICE's committed code, and run fetched or extracted SPLICE with bytecode writing disabled.

#### Scenario: clean working tree

Given a checkout with SPLICE installed and a clean working tree,
When the Assistant runs `splice.py status`,
Then `git status` still reports a clean working tree, with no `__pycache__` under `.github/skills/`.

## Explicit upgrade completion
Status: implemented

The completion operation realizes
[Installation and doctor](../../product-specs/factory/installation.md#primary-checkout-at-upgrade-completion)
without changing ordinary command routing or read-only guarantees. No command name or record representation is
prescribed here.

### PIN-COMPLETE-1: Completion alone may advance the checkout

The system SHALL limit automatic primary-checkout advancement to explicit completion of a merged SPLICE upgrade.

#### Scenario: status observes an old checkout

Given an upgrade has merged and the primary checkout is behind,
When `status` or another read-only command runs,
Then it does not fetch, pull, advance or otherwise mutate the checkout, and the ordinary version-skew refusal still applies.

#### Scenario: startup doctor is not completion

Given a new Assistant starts in a checkout older than the default branch's pin,
When startup doctor runs,
Then it reports skew under the ordinary recovery rules and performs no automatic checkout update.

### PIN-COMPLETE-2: Verify fast-forward preconditions

WHEN considering automatic advancement of the primary checkout, upgrade completion SHALL verify a clean worktree and index, the checked-out default branch and strict ancestry of its head to the remote default branch's current head.

#### Scenario: strict ancestor

Given the primary checkout is clean on the default branch at a strict ancestor of its remote head,
When completion updates it,
Then the update is a fast-forward to that remote head without a merge commit or rewritten history.

#### Scenario: unsafe or unverifiable precondition

Given any precondition fails or cannot be verified, including dirt, another branch, detached HEAD, ahead or divergent history or an unavailable remote head,
When completion evaluates advancement,
Then it leaves the checkout untouched and reports the failed or unavailable condition and manual recovery rather than guessing safety.

#### Scenario: equal heads

Given the clean primary checkout is already at the remote default branch's head,
When completion evaluates advancement,
Then it reports already current without an update.

### PIN-COMPLETE-3: Closure remains reachable after merge

WHEN the upgrade moves the default branch's pin, explicit upgrade completion SHALL retain access to that upgrade's closure and Lead-archive guidance for the outgoing Assistant even if the primary checkout is still older.

#### Scenario: safe primary checkout

Given the merged upgrade's Lead has closed and the primary checkout can fast-forward,
When the outgoing Assistant completes the upgrade,
Then it receives the update outcome and that Lead's archive action before handing over.

#### Scenario: unsafe primary checkout

Given the merged upgrade's Lead has closed but local work prevents updating the primary checkout,
When the outgoing Assistant completes the upgrade,
Then it can still finish completion and retrieve that Lead's archive guidance while reporting manual recovery and preserving local work.

This is a completion-only scope for the just-merged upgrade, not permission to run arbitrary lifecycle commands
from an old checkout, repair unrelated doctor failures, start new work or bypass migration approvals. The outgoing
Assistant's work ends with completion and handoff; the successor uses its own agent definition.

## Installed SPLICE in CI
Status: implemented

### PIN-CI-1: Actions run the installed code

WHILE `GITHUB_ACTIONS` is `true`, `splice.py` SHALL run the code it is, the SPLICE installed in the checked-out commit, without handing over or fetching.

#### Scenario: pin moved without the files

Given a pull request whose head pins 1.5.0 while still holding SPLICE 1.4.0's installed files,
When the scope job runs,
Then it fails: the installed SPLICE is 1.4.0 but the pin is 1.5.0; `splice.py upgrade 1.5.0 --apply` installs that release's files with the pin, in one change.

### PIN-CI-2: The scope job checks SPLICE's files against the base

WHEN the scope job of `splice-scope.yml` runs with `check-kit` true for a pull request whose head keeps its base's `spliceVersion` and `spliceCommit`, it SHALL run the `splice.py ci kit-check` installed at the pull request's base commit, never the head's, and fail when any of the head's SPLICE-owned files is missing, differing or stale against the base's, reading nothing from SPLICE's repository.

#### Scenario: hand edit

Given a PR editing `.github/skills/splice-delivery-lead/SKILL.md` by hand,
When the scope job runs,
Then the kit check fails, naming that file as differing from the base's pinned release.

#### Scenario: edited reusable workflow

Given a PR editing the installed `.github/workflows/splice-gate.yml`,
When the scope job runs,
Then the kit check fails, naming that file as differing from the base's pinned release.

#### Scenario: edited check code

Given a PR editing both a SPLICE skill and the kit check code in its installed `splice.py`,
When the scope job runs,
Then the base's kit check runs, and fails naming both files.

## The pin in CI
Status: implemented

### PIN-CI-4: Actions refuse a pin of another release

WHILE `GITHUB_ACTIONS` is `true`, `splice.py` SHALL refuse unless the release version of the checkout's `spliceVersion` equals the version of the code it runs.

#### Scenario: preview release pin

Given a pull request whose head pins `1.5.0-preview.2` and holds that preview release's installed files, whose `version.json` names 1.5.0,
When the scope job runs,
Then it does not refuse on the pin.

### PIN-CI-3: An upgrade's files name its pin

WHEN the scope job of `splice-scope.yml` runs with `check-kit` true for a pull request whose head moves `spliceVersion` or `spliceCommit`, it SHALL fail unless the head's installed `.github/skills/splice-cli/version.json` names the release version of the head's `spliceVersion` (the pin without a `-preview.<n>` suffix), compared as text, applying no other rule to the head's SPLICE-owned files, pin or workflow calls and leaving them to the upgrade's verification (PIN-EQUAL-3).

#### Scenario: upgrade pull request

Given a PR that ran `splice.py upgrade 1.5.0 --apply` on a base pinning 1.4.0,
When the scope job runs,
Then the kit check passes, reporting the pin moving from 1.4.0 to 1.5.0 for the upgrade's verification.

#### Scenario: upgrade to a preview release

Given a PR that ran `splice.py upgrade 1.5.0-preview.2 --apply` on a base pinning 1.4.0, its installed `version.json` naming 1.5.0,
When the scope job runs,
Then the kit check passes, reporting the pin moving from 1.4.0 to `1.5.0-preview.2` for the upgrade's verification.

#### Scenario: upgrade to a release owning a new path

Given a base pinning 1.4.0, which owns no `.github/workflows/splice-*.yml`, and a PR that ran `splice.py upgrade 1.5.0 --apply`, which installs them,
When the scope job runs,
Then the kit check passes without judging those files by 1.4.0's owned paths.

## Install and upgrade
Status: implemented

### PIN-INSTALL-1: Install runs as a fetched release

WHEN `install` runs, `splice.py` SHALL run it as the copy invoked, refuse unless that copy runs from a release's source tree holding `kit/.github/`, and require `--commit`, the release's commit the pin records.

#### Scenario: installed copy

Given a repository with SPLICE installed,
When someone runs its `.github/skills/splice-cli/scripts/splice.py install --commit <sha>`,
Then it refuses: install runs as a fetched SPLICE release, through `/splice-init` or `splice.py upgrade`.

### PIN-INSTALL-2: Pin, commit and tags move together

WHEN `install --apply` runs, it SHALL write the release's SPLICE-owned files, its reusable workflows included, and set `spliceVersion` and `spliceCommit`, keeping the rest of the configuration text as written except the additive lane-key handoff specified in [Installation and doctor](../../product-specs/factory/installation.md#lane-naming-upgrades), in the same working-tree change.

#### Scenario: upgrade from 1.4.0

Given a checkout pinning 1.4.0 whose thin workflows call `./.github/workflows/splice-*.yml`,
When SPLICE 1.5.0's `install --apply` runs on it,
Then `spliceVersion` is `1.5.0`, `spliceCommit` is 1.5.0's commit, the SPLICE-owned files, `.github/workflows/splice-*.yml` included, are 1.5.0's, and the thin workflows are unchanged.

#### Scenario: scoped lane-key addition

Given a lane naming upgrade whose configuration has earlier lane keys,
When its target release's `install --apply` runs,
Then it adds current keys alongside the earlier ones with the same option ids while preserving all other non-pin configuration text, and neither the board nor delivery records change before merge.

### PIN-INSTALL-5: Remote calls become local

WHEN `install` runs on a checkout whose workflows call SPLICE's reusable workflows remotely (`uses: <repository>/.github/workflows/splice-<name>.yml@<ref>`), it SHALL rewrite each such `uses:` to `./.github/workflows/splice-<name>.yml`, previewing every rewrite and changing nothing else in those workflows beyond the release's other specified, previewed migrations.

#### Scenario: upgrade from a release with remote calls

Given a checkout whose customized `pr-merge.yml` calls `agdelarue/splice/.github/workflows/splice-scope.yml@v0.32.0` beside its own jobs, inputs, secrets, permissions and comments,
When a release with local calls runs `install --apply` on it,
Then that call reads `uses: ./.github/workflows/splice-scope.yml` and every other line of the file is unchanged.

#### Scenario: preview names the rewrites

Given the same checkout,
When the upgrade previews,
Then it lists each remote call it would rewrite, by workflow and job, and writes nothing.

### PIN-INSTALL-4: Repository root target

IF `install`, `setup`, `upgrade` or `doctor` is given a `--target` that is not the root of a Git checkout, THEN it SHALL refuse; the root of a Lead's linked worktree is accepted.

#### Scenario: subdirectory target

Given `--target` naming `src/` inside a checkout,
When `splice.py doctor` runs,
Then it refuses: `--target` must be the repository root.

### PIN-DOCTOR-1: Workflow calls are local

WHEN `doctor` runs in a checkout keeping the default branch's pin, its `workflow-calls` check SHALL pass only when at least one workflow calls the installed reusable workflows and every call of a `splice-*.yml` reusable workflow is local, naming no repository and no tag.

#### Scenario: one remote call left behind

Given a checkout whose Preview Release still calls `agdelarue/splice/.github/workflows/splice-full-select.yml@v1.4.0`,
When `splice.py doctor` runs,
Then `workflow-calls` fails, naming that call and `splice.py upgrade <pin> --apply`, which rewrites it.

### PIN-DOCTOR-3: SPLICE files byte for byte

WHEN `doctor` runs in a checkout keeping the default branch's pin, its `splice-files` check SHALL pass only when the checkout's SPLICE-owned files equal those committed on `origin/<defaultBranch>`, read with Git and never fetched from SPLICE's repository, naming each missing, differing and stale file and `splice.py upgrade <pin> --apply` as the fix.

#### Scenario: stale file

Given a checkout holding `.github/skills/splice-old/` that the default branch does not hold,
When `splice.py doctor` runs,
Then `splice-files` fails, naming `stale .github/skills/splice-old/SKILL.md`.

#### Scenario: SPLICE's repository unreachable

Given a checkout whose SPLICE-owned files equal the default branch's and no access to SPLICE's repository,
When `splice.py doctor` runs,
Then `splice-files` passes without reaching SPLICE's repository.

## Upgrading to a release or a preview release
Status: implemented

### PIN-INSTALL-3: Upgrade runs the target's install

WHEN `splice.py upgrade <version>` runs, it SHALL fetch the tag `v<version>` from SPLICE's repository (`repository` in `version.json`, or the Git source `SPLICE_SOURCE`), verify it holds that release or preview release, and run that release's `splice.py install --target <checkout> --commit <sha>`, adding `--version <version>` for a preview release, which may move the pin back to an earlier release.

#### Scenario: rollback

Given a checkout pinning 1.5.0,
When `splice.py upgrade 1.4.0 --apply` runs,
Then SPLICE 1.4.0's install writes its files, tags, pin and commit.

#### Scenario: preview release

Given a checkout pinning 1.4.0 and a tag `v1.5.0-preview.2` whose commit declares 1.5.0,
When `splice.py upgrade 1.5.0-preview.2 --apply` runs,
Then it fetches the tag `v1.5.0-preview.2` and runs that commit's `splice.py install --target <checkout> --commit <sha> --version 1.5.0-preview.2`.

### PIN-INSTALL-7: Only release and preview release versions

IF `splice.py upgrade` is given a version that matches neither `<major>.<minor>.<patch>` nor `<major>.<minor>.<patch>-preview.<n>`, THEN it SHALL refuse, naming both forms, before fetching anything.

#### Scenario: a branch name

Given a checkout pinning 1.4.0,
When `splice.py upgrade main` runs,
Then it refuses, naming the release and preview release forms, nothing is fetched and the checkout is unchanged.

#### Scenario: a tag of another form

Given a checkout pinning 1.4.0,
When `splice.py upgrade 1.5.0-rc.1` runs,
Then it refuses, naming the release and preview release forms, nothing is fetched and the checkout is unchanged.

### PIN-INSTALL-8: A preview release's install pins its preview version

WHEN a release's `install` runs with `--version <version>-preview.<n>`, it SHALL refuse unless `<version>` is its own `version.json` version, and otherwise set `spliceVersion` to `<version>-preview.<n>` instead of its own version.

#### Scenario: preview release pin

Given SPLICE 1.5.0's source at the commit `v1.5.0-preview.2` points to,
When its `install --apply --commit <sha> --version 1.5.0-preview.2` runs on a checkout,
Then `spliceVersion` is `1.5.0-preview.2` and `spliceCommit` is `<sha>`.

#### Scenario: version of another release

Given SPLICE 1.5.0's source,
When its `install --apply --commit <sha> --version 1.6.0-preview.1` runs,
Then it refuses and writes nothing.

### PIN-INSTALL-6: A release checks what it installs

WHEN a release's `splice.py install --check --target <checkout> --commit <sha>` runs, it SHALL write nothing, print one JSON line per check (its name, `ok` and a detail) of whether the checkout's SPLICE-owned files, by that release's own owned paths, its pin and its workflow calls are what that release's `install --apply` writes for `<sha>`, accepting as `spliceVersion` its own version or a preview release of it, and exit nonzero when any check fails.

#### Scenario: upgraded worktree

Given a worktree where SPLICE 1.5.0's `install --apply` ran,
When 1.5.0's `install --check` runs on it with 1.5.0's commit,
Then every line has `ok` true and it exits 0.

#### Scenario: upgraded worktree on a preview release

Given a worktree where SPLICE 1.5.0's `install --apply --version 1.5.0-preview.2` ran with the commit `v1.5.0-preview.2` points to,
When 1.5.0's `install --check` runs on it with that commit,
Then every line has `ok` true and it exits 0.

#### Scenario: a file differing from the release

Given the same worktree with a line added by hand to `.github/skills/splice-delivery-lead/SKILL.md`,
When 1.5.0's `install --check` runs on it,
Then the SPLICE files line has `ok` false naming that file, nothing is written, and it exits nonzero.

## Doctor's pin checks
Status: implemented

### PIN-DOCTOR-2: Version pin check

WHEN `doctor` runs, its `version-pin` check SHALL fail when this SPLICE differs from the default branch's pin or, in a checkout keeping the default branch's pin, when `spliceVersion` is neither a release version nor a preview release version or `spliceCommit` is not a 40-hex commit.

#### Scenario: newer worktree

Given an upgrade Lead's worktree holding SPLICE 1.5.0 while `origin/main` pins 1.4.0,
When the default branch's SPLICE runs `doctor` there,
Then `version-pin` fails with the worktree's target release against main's pin, explaining that the newer worktree is expected until the upgrade merges without telling the caller to run `splice.py`, and passes only once the upgrade merged.

#### Scenario: checkout keeping a preview release pin

Given a checkout keeping `origin/main`'s pin `1.5.0-preview.2` and its 40-hex commit, whose installed `version.json` names 1.5.0,
When `splice.py doctor` runs,
Then `version-pin` passes.

### PIN-DOCTOR-4: An upgraded worktree is checked by its release

WHEN `doctor` runs in a checkout whose `spliceVersion` or `spliceCommit` differs from the default branch's, its `upgrade-release` check SHALL pass only when the release kept for the checkout's `spliceCommit` (PIN-EQUAL-6) passes its own `install --check` on the checkout, relaying that release's failing lines, and fail naming `lead proof` when no such release is kept, fetching nothing and running none of its own checks of SPLICE-owned files and workflow calls (`splice-files` and `workflow-calls`) there.

#### Scenario: a release that changes a doctor check

Given `origin/main` pinning 1.4.0, whose doctor checks remote calls at the pinned tag as `workflow-tags`, and an upgrade worktree whose Lead's `lead proof` verified 1.5.0, which checks local calls as `workflow-calls`,
When the default branch's SPLICE runs `doctor` there,
Then `upgrade-release` passes on 1.5.0's own lines, `workflow-tags` is not run, and only `version-pin` fails until the upgrade merges.

#### Scenario: before the upgrade's proof

Given an upgrade worktree after `splice.py upgrade 1.5.0 --apply` and no 1.5.0 kept by a `lead proof` or `lead queue`,
When `doctor` runs there,
Then `upgrade-release` fails, naming `lead proof` as what verifies the target release, and nothing is fetched.

## Per-clone hook
Status: implemented

### PIN-HOOK-1: Hook written by doctor

WHEN `doctor` runs, it SHALL write the clone's `post-checkout` hook in Git's hooks path, marked `splice-clean-hook`, resolving at run time the primary checkout (the parent of the Git common directory) and its `.github/skills/splice-cli/scripts/splice.py`, rewriting a SPLICE hook of other content and never committing it, subject to preserving existing chained files.

#### Scenario: hook with an embedded path

Given a SPLICE hook naming a plugin path,
When `splice.py doctor` runs,
Then the `git-hook` check reports the hook refreshed to resolve the primary checkout's `splice.py`.

### PIN-HOOK-2: Existing hook chained

WHEN `doctor` finds a `post-checkout` hook it did not write, it SHALL preserve its contents and permissions at `post-checkout.pre-splice`, which the SPLICE hook runs first and whose exit status it returns; when `post-checkout.pre-splice` already exists, the `git-hook` check fails with a preserving fix instead and both hooks stay as they are.

#### Scenario: project hook kept

Given a project `post-checkout` hook without a worktree sweep and no `post-checkout.pre-splice`,
When `splice.py doctor` runs,
Then the project hook becomes `post-checkout.pre-splice` and still runs on every checkout.

### PIN-HOOK-3: Sweep on worktree creation

WHEN Git creates a linked worktree and the primary checkout holds `splice.py`, the hook SHALL start `splice.py clean --apply` from the primary checkout, detached in the background with its output appended to `splice-clean.log` in the Git common directory, never delaying or failing the checkout.

#### Scenario: dispatch creates a worktree

Given a clone with the SPLICE hook,
When the Factory Assistant creates a Lead worktree,
Then `git worktree add` returns at once and a sweep appends to `.git/splice-clean.log`.

### PIN-HOOK-4: Competing cleanup is chained visibly

WHEN doctor or setup finds a foreign worktree-sweeping `post-checkout` hook, it SHALL report its overlap and the preserving chaining default without a replace-or-chain question, with doctor applying the chain only when no file would be overwritten.

#### Scenario: sweeping hook without a legacy file

Given a foreign worktree-sweeping `post-checkout` hook and no `post-checkout.legacy`,
When doctor or setup inspects the hooks,
Then setup reports the preserving chain and doctor keeps the hook at `post-checkout.pre-splice` with its contents and permissions and installs the SPLICE wrapper, without creating a legacy file or asking a question.

#### Scenario: sweeping hook with a legacy file

Given a foreign worktree-sweeping `post-checkout` hook and an existing `post-checkout.legacy`,
When doctor inspects and chains the hook,
Then the original hook's contents and permissions and `post-checkout.legacy` are preserved, with any unsafe file collision failing explicitly instead of overwriting either.

## Exploration layout
Status: implemented

For pins shipping [Exploration interfaces](exploration.md), the following rule qualifies the inventory
throughout this document (including self-installation) and replaces PIN-LAYOUT-4 only as to canvas code.

### PIN-EXP-1: Sole code-location exception

WHEN the pin ships Exploration, SPLICE SHALL keep all installed SPLICE code in `.github/skills/splice-cli/scripts/` except the pinned kit's canvas provider and rendering code in `.github/extensions/splice-exploration/`, keeping `.splice/` configuration-only.

#### Scenario: extra engine copy

Given the exact kit extension and a second copy of lifecycle code outside the CLI skill,
When verifying the layout,
Then only the kit canvas exception applies and the additional engine copy remains forbidden.

### PIN-EXP-2: One release inventory

WHEN the target includes Exploration, SPLICE SHALL install and verify its shared skill and complete workspace extension byte for byte as part of the same kit, including in SPLICE's own installed factory.

#### Scenario: candidate differs from installed pin

Given a new renderer under development in the kit,
When checking a PR that keeps the installed pin,
Then the installed renderer must still match the default branch and only a verified upgrade can install the new one.

## Repository contents
Status: implemented

### PIN-LAYOUT-1: Seeded files are the repository's

WHEN `setup` runs, it SHALL write each seeded file (caller workflows, Renovate configuration, PR template, spec indexes, research README) from the installed `.github/skills/splice-cli/templates/` only when absent, keeping an existing one with notes, while `install` writes the configuration only when the repository has none.

#### Scenario: customized PR Merge kept

Given a repository whose `pr-merge.yml` adds its own jobs and calls the installed reusable workflows locally,
When an upgrade applies,
Then the file is unchanged.

### PIN-LAYOUT-2: SPLICE-owned contract form

WHEN `install` runs, it SHALL write `.github/ISSUE_TEMPLATE/splice-contract.yml` as the release's exact content, the `splice-files` check and the CI kit check failing whenever the file is missing or differs from it.

#### Scenario: edited form

Given a repository whose contract form was edited locally,
When `splice.py doctor` runs,
Then `splice-files` fails naming the form, and `splice.py upgrade <pin> --apply` restores it.

### PIN-LAYOUT-3: SPLICE's instructions file

WHEN `install` runs, it SHALL write SPLICE's always-on rules as `.github/instructions/splice.instructions.md` with the frontmatter `applyTo: "**"` and leave `.github/copilot-instructions.md` untouched except for removing an earlier layout's managed SPLICE block.

#### Scenario: authors' instructions

Given a repository whose `.github/copilot-instructions.md` holds only the authors' rules,
When `install --apply` runs,
Then that file is unchanged and `.github/instructions/splice.instructions.md` holds the release's rules.

### PIN-LAYOUT-4: All SPLICE code in one skill

The system SHALL keep all SPLICE code in `.github/skills/splice-cli/scripts/`, with none elsewhere in the repository and only SPLICE configuration in `.splice/`.

#### Scenario: earlier copies removed

Given a repository holding `.github/splice/scripts/` from an earlier layout,
When `install --apply` runs,
Then the folder is removed and `legacy-layout` passes once no workflow runs it.

## SPLICE checking itself
Status: implemented

SPLICE's own repository is installed exactly like any other: its root `.github/skills/splice-*`,
`.github/workflows/splice-*.yml`, agent, instructions and contract form are `kit/.github/` at its pinned release and
run its factory, while `kit/` is the product under development, proven by its tests, spec check and canary CI.

### PIN-SELF-1: Own source is exempt from the pin

WHERE the checkout is SPLICE's own source at the running version (its `kit/.github/skills/splice-cli/version.json` names the running version), the system SHALL run its own checks there without refusing on the checkout's pin.

#### Scenario: a version bump PR

Given SPLICE's repository pinning `0.27.0` and a PR whose `kit` says `0.28.0`,
When the PR's `make check` or canary runs SPLICE's spec check from the PR's `kit` code,
Then the check runs instead of refusing on the pin.

#### Scenario: any other repository

Given a project repository pinning `0.27.0` and SPLICE `0.28.0` code run directly against it,
When a command loads its configuration,
Then it refuses on the pin, as every other repository does.

### PIN-SELF-2: SPLICE installs itself from its kit

WHERE the repository is SPLICE's own source, the system SHALL install SPLICE there from `kit/.github/` at its pinned release like any repository, so its factory runs the root `.github/skills`, `.github/agents` and `.github/workflows/splice-*.yml` and never the product under development in `kit/.github/`.

#### Scenario: a session in SPLICE's repository

Given SPLICE's repository pinning 0.27.0 while `kit/` holds 0.28.0 work in progress,
When a Copilot session starts at the repository root,
Then the SPLICE Factory Assistant and skills it loads are 0.27.0's, because hosts discover project skills and agents only in the repository root's `.github/skills` and `.github/agents` (the Copilot CLI also walks up from the working directory to the Git root, never down).

#### Scenario: a PR changing a reusable workflow

Given SPLICE's repository pinning 0.33.0 and a PR changing `kit/.github/workflows/splice-gate.yml`,
When the PR's CI runs,
Then its `gate / CI gate` check runs the root `.github/workflows/splice-gate.yml` installed from 0.33.0.

### PIN-SELF-3: The reusable workflows' source is in the kit

WHERE the repository is SPLICE's own source, the system SHALL hold its reusable workflows' source only in `kit/.github/workflows/splice-*.yml`, the root `.github/workflows/splice-*.yml` being the installed copy of its pinned release.

#### Scenario: a release

Given SPLICE's repository releasing 0.34.0 while pinning 0.33.0,
When a repository installs 0.34.0,
Then its `.github/workflows/splice-*.yml` are 0.34.0's `kit/.github/workflows/splice-*.yml`, and SPLICE's own root copies stay 0.33.0's until its upgrade contract.

## SPLICE's files equal the pin
Status: implemented

SPLICE's files never "never change": they always equal the release the pin names (`spliceVersion` and
`spliceCommit`), so an upgrade, which writes the new release's files with the new pin, passes, and every other edit
is refused. A pull request's CI runs the workflows of its own commit, so its kit check
(PIN-CI-2) is early feedback: the guarantee a pull
request's own changes cannot defeat is local: `lead proof` and `lead queue` run the default branch's SPLICE, never
the pull request's, and the queue step's premerge, the only route to the default branch, accepts only the head that
proof covers and compares a head keeping the pin with the default branch.

### PIN-EQUAL-1: Premerge compares with the default branch

WHEN the queue step's premerge checks a holder whose head keeps the default branch's `spliceVersion` and `spliceCommit`, it SHALL refuse it with `splice-core-edited` unless the head commit's SPLICE-owned files equal the default branch's, comparing the two commits' trees with the default branch's SPLICE, never the head's.

#### Scenario: a hand edit that passed CI

Given a holder whose head edits `.github/workflows/splice-scope.yml` to skip the kit check, and whose run passed,
When premerge checks it,
Then the premerge status is `failure`, the PR is released with `splice-core-edited` naming that file, and nothing merges.

#### Scenario: an ordinary change

Given a holder changing only project files,
When premerge checks it,
Then the SPLICE-owned files equal the default branch's and premerge goes on to its other checks.

#### Scenario: a newer release's files without moving the pin

Given a holder keeping the default branch's pin 1.4.0 whose head copies 1.5.0's SPLICE-owned files in,
When premerge checks it,
Then it is released with `splice-core-edited`, naming each file differing from or stale against the default branch's, and nothing merges.

### PIN-EQUAL-2: Proof and queue refuse early

WHEN `lead proof` or `lead queue` runs in a worktree keeping the default branch's pin, it SHALL refuse with `splice-core-edited`, writing nothing, unless the worktree's SPLICE-owned files equal the default branch's and every thin workflow calls SPLICE's reusable workflows locally.

#### Scenario: a contract edits a SPLICE skill

Given a Lead whose branch edits `.github/ISSUE_TEMPLATE/splice-contract.yml`,
When it runs `lead proof`,
Then the command refuses with `splice-core-edited`, naming that file, and records no proof.

## An upgrade is judged by its own release
Status: implemented

While an upgrade is not merged, whether its SPLICE-owned files, pin and workflow calls are correct is decided by the
target release's own checks, fetched at its tag and verified against its commit, never by the running release's
built-in rules, so a release can change what SPLICE owns, its pin format or its checks.

### PIN-EQUAL-7: Proof and queue refuse an upgrade early

WHEN `lead proof` or `lead queue` runs in a worktree whose pin differs from the default branch's, it SHALL refuse with `splice-core-edited`, writing nothing, unless the target release's own checks pass as PIN-EQUAL-3 states.

#### Scenario: an upgrade Lead

Given an upgrade Lead's worktree after `splice.py upgrade 1.5.0 --apply`,
When it runs `lead proof`,
Then the comparison uses release 1.5.0's own checks and passes.

### PIN-EQUAL-3: The upgrade Lead verifies the upgrade with its release's own checks

WHEN `lead proof` or `lead queue` runs in a worktree that moves `spliceVersion` or `spliceCommit`, the system SHALL fetch the release the worktree pins by its tag from SPLICE's repository, verified against `spliceCommit` (PIN-RUN-4), run that fetched release's `install --check` (PIN-INSTALL-6) on the worktree, never the worktree's installed copy, and refuse with `splice-core-edited`, writing nothing and relaying the failing lines, unless it passes.

#### Scenario: upgrade plus a tweak

Given an upgrade Lead's worktree that ran `splice.py upgrade 1.5.0 --apply` and then edited `.github/skills/splice-delivery-lead/SKILL.md`,
When the Lead runs `lead proof`,
Then it refuses with `splice-core-edited`, naming that file as differing from release 1.5.0, and records no proof.

#### Scenario: pin bumped by hand

Given a worktree moving `spliceVersion` and `spliceCommit` to 1.5.0 and its `version.json` to 1.5.0 without 1.5.0's other files,
When the Lead runs `lead proof`,
Then it refuses with `splice-core-edited`, naming every file differing from release 1.5.0.

#### Scenario: upgrade to a release owning a new path

Given `origin/main` pinning 1.4.0, which owns no `.github/workflows/splice-*.yml`, and an upgrade worktree after `splice.py upgrade 1.5.0 --apply`, which installs them,
When the Lead runs `lead proof`,
Then 1.5.0's own check judges those files and passes, and no rule of 1.4.0 about its owned paths refuses or fails the command.

#### Scenario: installed check code edited

Given an upgrade worktree after `splice.py upgrade 1.5.0 --apply` whose installed `.github/skills/splice-cli/scripts/splice.py` was then edited so its own `install --check` always passes,
When the Lead runs `lead proof`,
Then the fetched 1.5.0 runs the check, and the command refuses with `splice-core-edited`, naming that file.

#### Scenario: release promoted from the pinned preview release

Given `origin/main` pinning `1.5.0-preview.2` at commit `c0…` and an upgrade worktree after `splice.py upgrade 1.5.0 --apply`, `v1.5.0` having been promoted on `c0…`,
When the Lead runs `lead proof`,
Then it fetches the tag `v1.5.0`, verified against `c0…`, 1.5.0's own check passes with only `spliceVersion` changed, and the upgrade is proven.

#### Scenario: SPLICE's repository unreachable during an upgrade

Given an upgrade worktree whose release cannot be fetched,
When the Lead runs `lead proof`,
Then it refuses, naming the failed fetch, and only that upgrade waits; no other command needs SPLICE's repository.

### PIN-EQUAL-4: Premerge merges only the verified upgrade

WHEN premerge checks a holder whose head moves `spliceVersion` or `spliceCommit`, it SHALL fetch nothing, apply none of its own rules to the head's SPLICE-owned files, pin or workflow calls, and refuse with `proof-stale` unless the upgrade Lead's current proof carries to that exact head.

#### Scenario: edit pushed after the upgrade's proof

Given an upgrade PR whose head gained a commit editing a SPLICE skill after `lead proof`,
When premerge checks it,
Then it refuses with `proof-stale` and nothing merges.

#### Scenario: proven upgrade to a release owning a new path

Given a default branch pinning 1.4.0 and a holder upgrading to 1.5.0, which installs `.github/workflows/splice-*.yml` that 1.4.0 does not own, whose current proof carries to its head,
When premerge checks it,
Then it does not refuse with `splice-core-edited` and goes on to its other checks.

### PIN-EQUAL-5: The target's pin is read as text

WHILE a worktree's `spliceVersion` or `spliceCommit` differs from the default branch's, the default branch's SPLICE SHALL take them as text, fetching the tag `v<spliceVersion>` for proof and queue, and refuse on their form only through the target release's own checks.

#### Scenario: a release that changes the pin format

Given `origin/main` pinning 1.4.0, whose own pin check accepts only `<major>.<minor>.<patch>`, and an upgrade worktree pinning `1.5.0-preview.2` installed by that release,
When the Lead runs `lead status`, then `lead proof`,
Then neither command refuses on the pin's form, proof fetches the tag `v1.5.0-preview.2`, and that release's own check decides whether the pin is correct.

### PIN-EQUAL-6: The verified release is kept for doctor

WHEN `lead proof` or `lead queue` has fetched and verified a release (PIN-RUN-4), the system SHALL keep that release's source tree at `<git-common-dir>/splice/releases/<spliceCommit>/`, written only after the verification succeeded, as the only release doctor's `upgrade-release` check runs.

#### Scenario: doctor after the upgrade's proof

Given an upgrade worktree whose Lead's `lead proof` fetched and verified 1.5.0,
When `doctor` runs there without access to SPLICE's repository,
Then `upgrade-release` runs 1.5.0's `install --check` from `<git-common-dir>/splice/releases/<1.5.0's commit>/`.

#### Scenario: failed verification keeps nothing

Given a tag `v1.5.0` pointing to another commit than the worktree's `spliceCommit`,
When `lead proof` fetches it,
Then nothing is kept under `<git-common-dir>/splice/releases/`, and doctor's `upgrade-release` still fails naming `lead proof`.

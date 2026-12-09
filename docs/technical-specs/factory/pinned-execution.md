---
type: technical-spec
domain: factory
summary: "How a repository runs one SPLICE, the release its default branch pins: the SPLICE files in each checkout, the version check, install and upgrade, CI identity, doctor's pin checks, the per-clone hook and SPLICE installed in itself."
implements: ["INSTALL-INIT-1", "INSTALL-INIT-2", "INSTALL-INIT-3", "INSTALL-INIT-4", "INSTALL-INIT-5", "INSTALL-FILES-1", "INSTALL-FILES-2", "INSTALL-FILES-3", "INSTALL-FILES-4", "INSTALL-FILES-5", "INSTALL-FILES-6", "INSTALL-FILES-7", "INSTALL-SETUP-1", "INSTALL-DOCTOR-3", "INSTALL-DOCTOR-4", "INSTALL-DOCTOR-6", "INSTALL-DOCTOR-12", "INSTALL-DOCTOR-17", "INSTALL-DOCTOR-18", "INSTALL-HOOK-1", "INSTALL-HOOK-2", "INSTALL-HOOK-3", "INSTALL-HOOK-5", "INSTALL-TEAM-1", "INSTALL-TEAM-3", "INSTALL-UPGRADE-2", "INSTALL-UPGRADE-3", "INSTALL-REMOVE-1", "INSTALL-PLATFORM-1", "LIFE-CLEAN-1"]
depends_on: ["docs/product-specs/factory/installation.md", "docs/technical-specs/factory/configuration.md"]
---

# One SPLICE per repository

SPLICE is installed in the repository. Its SPLICE-owned files are byte for byte the pinned release's `kit/.github/`
tree: the skills `.github/skills/splice-*/`, the agent `.github/agents/splice-factory-assistant.agent.md`, the
instructions `.github/instructions/splice.instructions.md` and the contract form
`.github/ISSUE_TEMPLATE/splice-contract.yml`. All SPLICE code is in `.github/skills/splice-cli/scripts/` (the entry
`splice.py` and the engine `delivery/`), beside the release manifest `.github/skills/splice-cli/version.json`
(`name`, `version`, `repository`). The configuration `.splice/config.json` pins the release: `spliceVersion` and
`spliceCommit`, the release's exact commit. Project-owned seeded files, among them thin workflows calling SPLICE's
reusable workflows at the tag `v<pin>`, come from the release's `kit/templates/`.

Each checkout therefore holds the SPLICE of its commit. There is no launcher, no per-machine cache and no run-time
fetch of SPLICE code: only `/splice-init`, `splice.py upgrade` and the checks that compare files with a release
(doctor's `splice-files`, `setup`'s templates) fetch a release, by tag, verified against its commit.

## The repository's one version
Status: implemented

Outside GitHub Actions, `splice.py` compares its own version (its `version.json`) with `spliceVersion` on
`origin/<defaultBranch>:.splice/config.json`, falling back to the checkout's own pin when that is unreadable (before
the setup pull request merges).

### PIN-RUN-1: A newer checkout runs the default branch's SPLICE

WHEN `splice.py` runs a command other than `install` outside GitHub Actions in a checkout whose SPLICE is newer than the default branch's pin, it SHALL replace itself with the default branch's `splice.py`, extracted with Git, running the same command and arguments with `SPLICE_DISPATCHED` set.

#### Scenario: upgrade Lead's worktree

Given `origin/main` pinning 1.4.0 and a Lead worktree where `splice.py upgrade 1.5.0 --apply` installed SPLICE 1.5.0,
When the Lead runs `splice.py lead --issue 9 status`,
Then SPLICE 1.4.0 from `origin/main` answers the command.

### PIN-RUN-2: Checkout of the command

WHEN `splice.py` decides which SPLICE runs a command, it SHALL read the pins of the checkout containing the command's `--target` directory, or the current directory without one.

#### Scenario: doctor on another checkout

Given the current directory outside any checkout and `--target` naming a checkout,
When `splice.py doctor --target DIR` runs,
Then the version check compares with the pin on that checkout's default branch.

### PIN-RUN-3: Extraction once per tree

WHEN the default branch's SPLICE is needed, `splice.py` SHALL use `<git-common-dir>/splice/engines/<tree>/`, where `<tree>` is the Git tree of `origin/<defaultBranch>:.github/skills/splice-cli`, extracting it there with `git archive` only when absent, and refuse unless its `version.json` names the default branch's pin.

#### Scenario: second command reuses the extraction

Given the default branch's SPLICE already extracted for its current tree,
When a second command in the newer worktree runs,
Then nothing is extracted again.

### PIN-RUN-4: A fetched release must be the release

IF a fetched release tag does not point to the expected commit (the pinned `spliceCommit`, or the commit `ls-remote` reported for the tag), or the fetched tree's `kit/.github/skills/splice-cli/version.json` names another version, THEN `splice.py` SHALL refuse to use it and keep nothing of the fetch.

#### Scenario: moved tag

Given a configuration pinning 1.4.0 at commit `a1…` and a tag `v1.4.0` now pointing to `b2…`,
When doctor fetches the pinned release for `splice-files`,
Then the check fails, stating that tag `v1.4.0` points to `b2…`, not the pinned commit.

### PIN-RUN-5: An older checkout refuses

IF the checkout's SPLICE is older than the default branch's pin, THEN every command that loads the configuration to act on the repository (`lead`, `assistant`, `status`, `ci`, `clean`, `plan`, `learnings`, `usage`, `setup`, `upgrade`, and `specs` in a configured checkout) SHALL refuse, saying `this checkout has SPLICE <running> but <branch> pins <pin>: pull <branch> and start a new chat`.

#### Scenario: teammate behind

Given `origin/main` pinning 1.5.0 and a checkout holding SPLICE 1.4.0,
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

### PIN-CI-1: Actions run the called code

WHILE `GITHUB_ACTIONS` is `true`, `splice.py` SHALL run the code it is (SPLICE's checkout at the reusable workflow's commit) without handing over, and refuse unless the repository's `spliceVersion` equals that code's version, naming the tag `v<pin>` the workflows must call.

#### Scenario: workflow tag behind the pin

Given a repository pinning 1.5.0 whose PR Merge still calls `splice-scope.yml@v1.4.0`,
When the scope job runs,
Then it fails: call SPLICE's workflows at v1.5.0 with that release's files, in one change.

### PIN-CI-2: The scope job checks SPLICE's files

WHEN the scope job of `splice-scope.yml` runs with `check-kit` true, it SHALL run `splice.py ci kit-check --kit ../splice/kit` and fail when the repository's SPLICE-owned files differ from that kit (missing, differing or stale) or `spliceCommit` is not the commit of that SPLICE checkout (the release tag's commit; `job.workflow_sha` names the tag object of an annotated tag, so it is not compared).

#### Scenario: pin bumped without the files

Given a PR moving `spliceVersion` and the workflow tags to 1.5.0 but keeping 1.4.0's SPLICE files,
When the scope job runs at `v1.5.0`,
Then the kit check fails, naming each differing file.

#### Scenario: hand edit

Given a PR editing `.github/skills/splice-delivery-lead/SKILL.md` by hand,
When the scope job runs,
Then the kit check fails, naming that file as differing from the pinned release.

#### Scenario: annotated release tag

Given a repository pinning 1.5.0 at the commit its annotated tag `v1.5.0` points to,
When the scope job runs at `v1.5.0`,
Then the kit check compares `spliceCommit` with that commit, not with the tag object, and passes.

## Install and upgrade
Status: implemented

### PIN-INSTALL-1: Install runs as a fetched release

WHEN `install` runs, `splice.py` SHALL run it as the copy invoked, refuse unless that copy runs from a release's source tree holding `kit/templates/`, and require `--commit`, the release's commit the pin records.

#### Scenario: installed copy

Given a repository with SPLICE installed,
When someone runs its `.github/skills/splice-cli/scripts/splice.py install --commit <sha>`,
Then it refuses: install runs as a fetched SPLICE release, through `/splice-init` or `splice.py upgrade`.

### PIN-INSTALL-2: Pin, commit and tags move together

WHEN `install --apply` runs, it SHALL write the release's SPLICE-owned files, set `spliceVersion` and `spliceCommit`, keeping the rest of the configuration text as written except the additive lane-key handoff specified in [Installation and doctor](../../product-specs/factory/installation.md#lane-naming-upgrades), and move every call of SPLICE's reusable workflows in `.github/workflows/` to the tag `v<version>`, in the same working-tree change.

#### Scenario: upgrade from 1.4.0

Given a checkout pinning 1.4.0 whose workflows call `splice-*.yml@v1.4.0`,
When SPLICE 1.5.0's `install --apply` runs on it,
Then `spliceVersion` is `1.5.0`, `spliceCommit` is 1.5.0's commit, the SPLICE-owned files are 1.5.0's and every SPLICE call is `@v1.5.0`.

#### Scenario: scoped lane-key addition

Given a lane naming upgrade whose configuration has earlier lane keys,
When its target release's `install --apply` runs,
Then it adds current keys alongside the earlier ones with the same option ids while preserving all other non-pin configuration text, and neither the board nor delivery records change before merge.

### PIN-INSTALL-3: Upgrade runs the target's install

WHEN `splice.py upgrade <version>` runs, it SHALL fetch the tag `v<version>` from SPLICE's repository (`repository` in `version.json`, or the Git source `SPLICE_SOURCE`), verify it holds that release, and run that release's `splice.py install --target <checkout> --commit <sha>`, which may move the pin back to an earlier release.

#### Scenario: rollback

Given a checkout pinning 1.5.0,
When `splice.py upgrade 1.4.0 --apply` runs,
Then SPLICE 1.4.0's install writes its files, tags, pin and commit.

### PIN-INSTALL-4: Repository root target

IF `install`, `setup`, `upgrade` or `doctor` is given a `--target` that is not the root of a Git checkout, THEN it SHALL refuse; the root of a Lead's linked worktree is accepted.

#### Scenario: subdirectory target

Given `--target` naming `src/` inside a checkout,
When `splice.py doctor` runs,
Then it refuses: `--target` must be the repository root.

### PIN-DOCTOR-1: Workflow tags equal the pin

WHEN `doctor` runs, its `workflow-tags` check SHALL pass only when at least one workflow calls SPLICE's reusable workflows and every such call names the tag `v<spliceVersion>`.

#### Scenario: one call left behind

Given a checkout pinning 1.5.0 whose Preview Release still calls `splice-full-select.yml@v1.4.0`,
When `splice.py doctor` runs,
Then `workflow-tags` fails, naming that call and `splice.py upgrade 1.5.0 --apply`.

### PIN-DOCTOR-2: Version pin check

WHEN `doctor` runs, its `version-pin` check SHALL fail when `spliceVersion` is not a release version, `spliceCommit` is not a 40-hex commit, or this SPLICE differs from the default branch's pin.

#### Scenario: newer worktree

Given an upgrade Lead's worktree holding SPLICE 1.5.0 while `origin/main` pins 1.4.0,
When the default branch's SPLICE runs `doctor` there,
Then `version-pin` fails with the worktree's target release against main's pin, explaining that the newer worktree is expected until the upgrade merges without telling the caller to run `splice.py`, and passes only once the upgrade merged.

### PIN-DOCTOR-3: SPLICE files byte for byte

WHEN `doctor` runs, its `splice-files` check SHALL fetch the pinned release at its tag and `spliceCommit` and pass only when the repository's SPLICE-owned files equal that release's `kit/.github/` tree, naming each missing, differing and stale file and `splice.py upgrade <pin> --apply` as the fix.

#### Scenario: stale file

Given a repository holding `.github/skills/splice-old/` that the pinned release does not ship,
When `splice.py doctor` runs,
Then `splice-files` fails, naming `stale .github/skills/splice-old/SKILL.md`.

## Per-clone hook
Status: implemented

### PIN-HOOK-1: Hook written by doctor

WHEN `doctor` runs without an unresolved choice about an existing worktree-sweeping hook, it SHALL write the clone's `post-checkout` hook in Git's hooks path, marked `splice-clean-hook`, resolving at run time the primary checkout (the parent of the Git common directory) and its `.github/skills/splice-cli/scripts/splice.py`, rewriting a SPLICE hook of other content and never committing it.

#### Scenario: hook with an embedded path

Given a SPLICE hook naming a plugin path,
When `splice.py doctor` runs,
Then the `git-hook` check reports the hook refreshed to resolve the primary checkout's `splice.py`.

### PIN-HOOK-2: Existing hook without a worktree sweep chained

WHEN `doctor` finds a `post-checkout` hook it did not write that does not sweep worktrees, it SHALL move it to `post-checkout.legacy`, which the SPLICE hook runs first and whose exit status it returns; when `post-checkout.legacy` already exists, the `git-hook` check fails instead and both hooks stay as they are.

#### Scenario: project hook kept

Given a project `post-checkout` hook without a worktree sweep and no `post-checkout.legacy`,
When `splice.py doctor` runs,
Then the project hook becomes `post-checkout.legacy` and still runs on every checkout.

### PIN-HOOK-3: Sweep on worktree creation

WHEN Git creates a linked worktree and the primary checkout holds `splice.py`, the hook SHALL start `splice.py clean --apply` from the primary checkout, detached in the background with its output appended to `splice-clean.log` in the Git common directory, never delaying or failing the checkout.

#### Scenario: dispatch creates a worktree

Given a clone with the SPLICE hook,
When the Factory Assistant creates a Lead worktree,
Then `git worktree add` returns at once and a sweep appends to `.git/splice-clean.log`.

### PIN-HOOK-4: Competing cleanup hook files await consent

WHILE the human has not chosen replacement or explicit chaining for a foreign worktree-sweeping `post-checkout` hook, doctor and setup SHALL preserve the hook files in Git's hooks path.

#### Scenario: sweeping hook without a legacy file

Given a foreign worktree-sweeping `post-checkout` hook and no `post-checkout.legacy`,
When doctor or setup inspects the hooks,
Then `post-checkout` is unchanged and no `post-checkout.legacy` is created.

#### Scenario: sweeping hook with a legacy file

Given a foreign worktree-sweeping `post-checkout` hook and an existing `post-checkout.legacy`,
When doctor or setup inspects the hooks without a human choice,
Then both files remain unchanged.

## Repository contents
Status: implemented

### PIN-LAYOUT-1: Seeded files are the repository's

WHEN `setup` runs, it SHALL write each seeded file (caller workflows, Renovate configuration, PR template, spec indexes, research README) only when absent, keeping an existing one with notes, while `install` writes the configuration only when the repository has none.

#### Scenario: customized PR Merge kept

Given a repository whose `pr-merge.yml` adds its own jobs,
When an upgrade applies,
Then those jobs are kept and only the SPLICE tags change.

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

SPLICE's own repository is installed exactly like any other: its root `.github/skills/splice-*`, agent, instructions
and contract form are `kit/.github/` at its pinned release and run its factory, while `kit/` is the product under
development, proven by its tests, spec check and canary CI.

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

WHERE the repository is SPLICE's own source, the system SHALL install SPLICE there from `kit/.github/` at its pinned release like any repository, so its factory runs the root `.github/skills` and `.github/agents` and never the product under development in `kit/.github/`.

#### Scenario: a session in SPLICE's repository

Given SPLICE's repository pinning 0.27.0 while `kit/` holds 0.28.0 work in progress,
When a Copilot session starts at the repository root,
Then the SPLICE Factory Assistant and skills it loads are 0.27.0's, because hosts discover project skills and agents only in the repository root's `.github/skills` and `.github/agents` (the Copilot CLI also walks up from the working directory to the Git root, never down).

## SPLICE's files equal the pin
Status: implemented

SPLICE's files never "never change": they always equal the release the pin names (`spliceVersion` and
`spliceCommit`), so an upgrade, which writes the new release's files with the new pin, passes, and every other edit
is refused. CI enforces it with SPLICE's code at the called tag, never the repository's copy; `lead proof` and
`lead queue` refuse earlier, locally.

### PIN-EQUAL-1: The CI gate compares with the release at the pin

WHEN the scope job runs with `check-kit` true, it SHALL fail unless every SPLICE-owned file of the checkout equals the
called release's kit, `spliceCommit` is that release's commit and every call of SPLICE's reusable workflows is at the
tag of the pinned version.

#### Scenario: upgrade

Given a PR that ran `splice.py upgrade 1.5.0 --apply`, moving the files, the pin, its commit and the workflow tags,
When the scope job runs at `v1.5.0`,
Then the check passes.

#### Scenario: upgrade plus a tweak

Given the same PR also editing `.github/skills/splice-delivery-lead/SKILL.md` after the upgrade,
When the scope job runs at `v1.5.0`,
Then the check fails, naming that file as differing.

#### Scenario: pin bumped by hand

Given a PR moving `spliceVersion` and `spliceCommit` to 1.5.0 but keeping 1.4.0's files and workflow tags,
When the scope job runs,
Then the check fails, naming the differing files and every workflow call not at `v1.5.0`.

### PIN-EQUAL-2: Proof and queue refuse early

WHEN `lead proof` or `lead queue` runs, it SHALL refuse with `splice-core-edited`, writing nothing, unless the
worktree's SPLICE-owned files and SPLICE workflow tags equal the release its pin names: the default branch's SPLICE
files when the pin equals the default branch's, otherwise the pinned release fetched at its tag and commit.

#### Scenario: a contract edits a SPLICE skill

Given a Lead whose branch edits `.github/ISSUE_TEMPLATE/splice-contract.yml`,
When it runs `lead proof`,
Then the command refuses with `splice-core-edited`, naming that file, and records no proof.

#### Scenario: an upgrade Lead

Given an upgrade Lead's worktree after `splice.py upgrade 1.5.0 --apply`,
When it runs `lead proof`,
Then the comparison uses release 1.5.0 and passes.

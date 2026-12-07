---
type: technical-spec
domain: factory
summary: "How every checkout runs exactly the SPLICE release it pins, how install moves the pin, and what a repository keeps."
implements: ["INSTALL-FILES-1", "INSTALL-FILES-2", "INSTALL-FILES-3", "INSTALL-FILES-4", "INSTALL-FILES-5", "INSTALL-FILES-6", "INSTALL-FILES-7", "INSTALL-DOCTOR-3", "INSTALL-DOCTOR-4", "INSTALL-DOCTOR-6", "INSTALL-DOCTOR-12", "INSTALL-HOOK-1", "INSTALL-HOOK-2", "INSTALL-HOOK-3", "INSTALL-TEAM-3", "INSTALL-TEAM-5", "LIFE-CLEAN-1"]
depends_on: ["docs/product-specs/factory/installation.md", "docs/technical-specs/factory/configuration.md"]
---

# Pinned execution

All SPLICE code lives in the plugin's `splice-cli` skill: the single entry `scripts/splice.py`, the engine in
`scripts/delivery/`, the seeded files in `template/` and the failure contract template in `assets/`. A repository
keeps no SPLICE code. It keeps its configuration with one pin, `spliceVersion`; the files setup seeded, which are
then its own; the SPLICE core contract form `.github/ISSUE_TEMPLATE/contract.yml`; the managed SPLICE block in
`.github/copilot-instructions.md`; and thin workflows calling SPLICE's reusable workflows at the tag `v<pin>`.

## Pinned release
Status: implemented

### PIN-RUN-1: Newer plugin hands over

WHEN `splice.py` runs a command other than `install` outside GitHub Actions in a checkout whose `spliceVersion` is a
release older than the installed plugin, it SHALL replace itself with the pinned release's `splice.py` running the
same command and arguments, with `SPLICE_INSTALLED_VERSION` and `SPLICE_INSTALLED_ENTRY` naming the installed plugin.

#### Scenario: Lead worktree on an older pin

Given an installed plugin 1.5.0 and a Lead worktree whose configuration pins 1.4.0,
When the Lead runs `splice.py lead --issue 9 status`,
Then SPLICE 1.4.0 answers the command.

### PIN-RUN-2: Checkout of the command

WHEN `splice.py` decides which release runs a command, it SHALL read the pin of the checkout containing the command's
`--target` directory, or the current directory without one.

#### Scenario: doctor on another checkout

Given the current directory outside any checkout and `--target` naming a checkout pinning 1.4.0,
When `splice.py doctor --target DIR` runs on plugin 1.5.0,
Then SPLICE 1.4.0 runs the checks.

### PIN-RUN-3: Release cache

WHEN the pinned release is needed, `splice.py` SHALL use `<cache>/<version>/` when its `plugin.json` names that
version, and otherwise fetch the tag `v<version>` once, at depth 1, from SPLICE's GitHub repository (or the Git source
`SPLICE_SOURCE`) into that folder without its `.git`, where `<cache>` is `SPLICE_CACHE`, else
`${XDG_CACHE_HOME:-~/.cache}/splice`.

#### Scenario: second command reuses the cache

Given release 1.4.0 already fetched into the cache,
When a second command in a checkout pinning 1.4.0 runs,
Then no fetch happens.

### PIN-RUN-4: Tag must hold the release

IF the fetched tag's `plugin.json` names another version or the tag lacks `skills/splice-cli/scripts/splice.py`, THEN
`splice.py` SHALL refuse to run it and keep nothing of the fetch in the cache.

#### Scenario: mislabelled tag

Given tag `v1.4.0` whose `plugin.json` says `1.3.9`,
When a command needs release 1.4.0,
Then the command does not run, naming tag `v1.4.0` as not holding release 1.4.0.

### PIN-RUN-5: Older plugin refuses

IF the installed plugin, or the release it handed over to, is older than the checkout's pin, THEN every command that
loads the configuration to act on the repository (`lead`, `assistant`, `status`, `ci`, `clean`, `plan`, `learnings`,
`usage`, and `specs` in a configured checkout) SHALL refuse, saying `this checkout pins SPLICE <pin> and your plugin is <installed>: update
your SPLICE plugin to <pin>`.

#### Scenario: teammate behind

Given a checkout pinning 1.5.0 and an installed plugin 1.4.0,
When the Factory Assistant runs `splice.py assistant --issue 3 status`,
Then the command refuses `version-skew` asking to update the SPLICE plugin to 1.5.0.

### PIN-RUN-6: Missing pin

IF the configuration pins no SPLICE version, THEN every command that loads the configuration to act on the
repository SHALL refuse, naming the setup skill.

#### Scenario: configuration without a pin

Given a configuration without `spliceVersion`,
When `splice.py plan` runs,
Then it reports blocked: the configuration pins no SPLICE version.

### PIN-CI-1: Actions run the called code

WHILE `GITHUB_ACTIONS` is `true`, `splice.py` SHALL run the code of its own checkout without handing over, and refuse
unless the repository's `spliceVersion` equals that code's version, naming the tag `v<pin>` the workflows must call.

#### Scenario: workflow tag behind the pin

Given a repository pinning 1.5.0 whose PR Merge still calls `splice-scope.yml@v1.4.0`,
When the scope job runs,
Then it fails: call SPLICE's workflows at v1.5.0 or bump the pin, in one change.

## Install moves the pin
Status: implemented

### PIN-INSTALL-1: Install runs as the installed plugin

WHEN `install` runs, `splice.py` SHALL run it as the installed plugin whatever the checkout pins.

#### Scenario: upgrade in a Lead worktree

Given an installed plugin 1.5.0 and a Lead worktree pinning 1.4.0,
When the Lead runs `splice.py install --apply`,
Then plugin 1.5.0 performs the install.

### PIN-INSTALL-2: Pin and tags move together

WHEN `install --apply` runs, it SHALL set `spliceVersion` to the plugin's version, keeping the rest of the
configuration text as written, and move every call of SPLICE's reusable workflows in `.github/workflows/` to the tag
`v<version>`, in the same working-tree change.

#### Scenario: upgrade from 1.4.0

Given a checkout pinning 1.4.0 whose workflows call `splice-*.yml@v1.4.0`,
When plugin 1.5.0 runs `install --apply`,
Then `spliceVersion` is `1.5.0` and every SPLICE call is `@v1.5.0`.

### PIN-INSTALL-3: Never back

IF the checkout pins a version newer than the plugin running `install`, THEN `install` SHALL refuse without writing,
asking to update the plugin.

#### Scenario: older plugin installs

Given a checkout pinning 1.5.0,
When plugin 1.4.0 runs `install --apply`,
Then it refuses: install never moves the pin back.

### PIN-INSTALL-4: Repository root target

IF `install` or `doctor` is given a `--target` that is not the root of a Git checkout, THEN it SHALL refuse; the root
of a Lead's linked worktree is accepted.

#### Scenario: subdirectory target

Given `--target` naming `src/` inside a checkout,
When `splice.py install` runs,
Then it refuses: `--target` must be the repository root.

### PIN-DOCTOR-1: Workflow tags equal the pin

WHEN `doctor` runs, its `workflow-tags` check SHALL pass only when at least one workflow calls SPLICE's reusable
workflows and every such call names the tag `v<spliceVersion>`.

#### Scenario: one call left behind

Given a checkout pinning 1.5.0 whose Preview Release still calls `splice-full-select.yml@v1.4.0`,
When `splice.py doctor` runs,
Then `workflow-tags` fails, naming that call and `install --apply`.

### PIN-DOCTOR-2: Version pin check

WHEN `doctor` runs, its `version-pin` check SHALL fail when no version is pinned or the installed plugin is older
than the pin, and pass otherwise, noting when a newer plugin runs the pinned release.

#### Scenario: newer plugin

Given a checkout pinning 1.4.0 and an installed plugin 1.5.0,
When `splice.py doctor` runs,
Then `version-pin` passes, noting that plugin 1.5.0 runs SPLICE 1.4.0 through `splice.py`.

## Per-clone hook
Status: implemented

### PIN-HOOK-1: Hook written by doctor

WHEN `doctor` runs, it SHALL write the clone's `post-checkout` hook in Git's hooks path, marked `splice-clean-hook`
and naming the installed plugin's `splice.py`, rewriting it when that path changes and never committing it.

#### Scenario: plugin moved

Given a hook naming an older plugin path,
When `splice.py doctor` runs from a plugin at a new path,
Then the `git-hook` check reports the hook refreshed to run the new path.

### PIN-HOOK-2: Existing hook chained

WHEN `doctor` finds a `post-checkout` hook it did not write, it SHALL move it to `post-checkout.legacy`, which the
SPLICE hook runs first and whose exit status it returns; when `post-checkout.legacy` already exists, the `git-hook`
check fails instead and both hooks stay as they are.

#### Scenario: project hook kept

Given a project `post-checkout` hook and no `post-checkout.legacy`,
When `splice.py doctor` runs,
Then the project hook becomes `post-checkout.legacy` and still runs on every checkout.

### PIN-HOOK-3: Sweep on worktree creation

WHEN Git creates a linked worktree, the hook SHALL start `splice.py clean --apply` from the primary checkout,
detached in the background with its output appended to `splice-clean.log` in the Git common directory, never
delaying or failing the checkout.

#### Scenario: dispatch creates a worktree

Given a clone with the SPLICE hook,
When the Factory Assistant creates a Lead worktree,
Then `git worktree add` returns at once and a sweep appends to `.git/splice-clean.log`.

## Repository contents
Status: implemented

### PIN-LAYOUT-1: Seeded files are the repository's

WHEN `install` runs, it SHALL write each seeded file (configuration, caller workflows, Renovate configuration, PR
template, Copilot settings, spec indexes, research README) only when absent, keeping an existing one and only moving
its pin and SPLICE tags.

#### Scenario: customized PR Merge kept

Given a repository whose `pr-merge.yml` adds its own jobs,
When `install --apply` upgrades SPLICE,
Then those jobs are kept and only the SPLICE tags change.

### PIN-LAYOUT-2: Core contract form

WHEN `install` runs, it SHALL write `.github/ISSUE_TEMPLATE/contract.yml` as the running version's exact content,
the `doctor` check `contract-form` failing whenever the file is missing or differs from it.

#### Scenario: edited form restored

Given a repository whose contract form was edited locally,
When `install --apply` runs,
Then the form is replaced with SPLICE's and `contract-form` passes.

### PIN-LAYOUT-3: Managed instructions block

WHEN `install` runs, it SHALL insert or replace the SPLICE block between `<!-- splice:begin` and
`<!-- splice:end -->` in `.github/copilot-instructions.md`, keeping the project's other instructions, and refuse an
unbalanced block.

#### Scenario: project instructions kept

Given instructions with a project section and an outdated SPLICE block,
When `install --apply` runs,
Then the project section is unchanged and the block is SPLICE's current one.

### PIN-LAYOUT-4: No SPLICE code in the repository

WHEN `install` finds SPLICE code in the repository (`.github/splice/scripts`, `.github/splice/hooks`,
`.github/splice/VERSION`, `.github/splice/README.md`, `.github/splice/full-ci-failure.md`), it SHALL remove it, and
`doctor`'s `legacy-kit` check fails while any remains or a workflow still runs `.github/splice/scripts/`.

#### Scenario: copied scripts removed

Given a repository holding `.github/splice/scripts/`,
When `install --apply` runs,
Then the folder is removed and `legacy-kit` passes once no workflow runs it.

## SPLICE checking itself
Status: implemented

SPLICE's own repository pins a released SPLICE for its factory while its PRs carry newer code, which SPLICE's own
checks (tests, spec check, canary CI) must run.

### PIN-SELF-1: Own source is exempt from the pin

WHERE the checkout is SPLICE's own source at the running version (it holds `skills/splice-cli/scripts/splice.py` and
its `plugin.json` names the running version), the system SHALL run its own checks there without refusing on the
checkout's pin.

#### Scenario: a version bump PR

Given SPLICE's repository pinning `0.23.1` and a PR whose code and `plugin.json` say `0.24.0`,
When the PR's `make check` or canary runs SPLICE's spec check from the PR's code,
Then the check runs instead of refusing on the pin.

#### Scenario: any other repository

Given a project repository pinning `0.23.1` and SPLICE `0.24.0` code run directly against it,
When a command loads its configuration,
Then it refuses on the pin, as every other repository does.

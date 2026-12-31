---
type: product-spec
domain: factory
summary: "Installing a ready SPLICE factory with visible, automated /splice-init steps, file ownership, doctor checks, the per-clone hook, existing CI, teammates, upgrades, uninstalling and supported platforms."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/lead-settings.md"]
---

# Installation and doctor

SPLICE is installed into each repository and versioned with it, commit by commit. A person installs one thing once,
the SPLICE installer plugin, and runs `/splice-init` in a repository: the installer takes it through a setup pull
request to a working factory, ready for the SPLICE Factory Assistant. From then on SPLICE comes with every checkout,
and later repository changes, including every SPLICE upgrade, are contracts delivered by Leads.

In the current layout a repository holds two kinds of SPLICE files:

- **SPLICE-owned files**, byte for byte the pinned release's `kit/.github/` tree: every SPLICE skill under
  `.github/skills/splice-*/` (all SPLICE code is in `.github/skills/splice-cli/scripts/`, its release manifest in
  `.github/skills/splice-cli/version.json`, the seed templates in `.github/skills/splice-cli/templates/`), SPLICE's
  reusable workflows `.github/workflows/splice-*.yml`, the agent `.github/agents/splice-factory-assistant.agent.md`,
  the always-on rules `.github/instructions/splice.instructions.md` and the contract form
  `.github/ISSUE_TEMPLATE/splice-contract.yml`. Only installing and upgrading SPLICE writes them.
- **Project-owned files**: the configuration `.splice/config.json` (except its pin, `spliceVersion` and
  `spliceCommit`, which only an upgrade moves), and the files setup seeds from the installed templates: thin
  workflows calling the installed reusable workflows locally, spec and research indexes, the PR template and the
  Renovate configuration. `.splice/` holds SPLICE configuration only, never code.

SPLICE is installed, not used remotely: only `/splice-init` and the upgrade Lead reach SPLICE's repository. Everything else
a repository with SPLICE installed needs to function, on workstations and in CI, is in the repository.

SPLICE never modifies `.github/copilot-instructions.md`, which belongs to the project's authors. A new configuration
lists the installing person's `gh` login in `delivery.trustedAuthors`.

## Exploration installation
Status: implemented

### INSTALL-EXP-1: Included, not a personal prerequisite

WHEN installing a release supporting [Exploration](exploration.md), the installer SHALL include both the shared exploration skill and workspace canvas extension as pinned SPLICE-owned files, with use of the canvas optional.

#### Scenario: Markdown-only project

Given a project that uses only Markdown,
When the project installs Exploration,
Then every checkout includes both components without individual extension installation and doctor reports a missing component as an integrity failure.

### INSTALL-EXP-2: Safe changes of ownership

WHEN previewing an upgrade, rollback or removal, SPLICE SHALL identify changes to both components separately from retained project content and unrelated extensions, refusing unsafe collisions.

#### Scenario: return to a release without Exploration

Given a compatible rollback removing the shared skill and workspace provider,
When the reviewed change is applied,
Then only their release-owned files leave the installation, not the project boards, designs, experiments, research or neighboring extensions.

## Installing SPLICE
Status: implemented

### INSTALL-INIT-1: /splice-init shows the whole route first

WHEN a person runs `/splice-init`, the installer SHALL display the complete numbered installation summary before starting step 1.1, with no introductory line or intervening commentary.

#### Scenario: first look

Given a repository without SPLICE,
When the person runs `/splice-init`,
Then the chat starts with the summary defined under Installation display and proceeds directly to step 1.1.

### INSTALL-INIT-2: The setup pull request holds the complete factory

WHEN step 2.7 follows approval at step 2.6, the installer SHALL commit and push the complete local installation on `splice/setup` and open and link the setup pull request, including the release's SPLICE-owned files, the project-owned setup files and `.splice/config.json` pinning the release's version and commit and recording the delivery Project and test plan.

#### Scenario: approved install

Given steps 2.1 through 2.5 installed SPLICE 2.3.0 at commit `c0ffee…` and step 2.6 was approved,
When step 2.7 runs,
Then the linked setup PR includes the SPLICE files, project workflows and indexes, and configuration with `spliceVersion` 2.3.0, `spliceCommit` `c0ffee…`, the Project and the test plan.

### INSTALL-INIT-3: An installed repository is left alone

IF step 1.1 finds a completed installation, THEN the installer SHALL stop before freshness checks or changes, showing its pin and only next steps supported by that pin, including the SPLICE Factory Assistant.

#### Scenario: second run

Given a repository where SPLICE is installed,
When someone runs `/splice-init`,
Then it shows the pin and distinguishes supported shared configuration, personal preferences and upgrades, without updating even the plugin.

#### Scenario: older pin with a version argument

Given a completed pin without the three project commands,
When someone requests a newer version through `/splice-init`,
Then it reports the existing pin and points to its Assistant, neither offering unsupported commands nor changing the repository.

### INSTALL-INIT-4: The tag must hold the release

WHEN step 1.4 resolves the named release or by default the latest stable release, the installer SHALL verify that exact target's tag, fetched commit and declared version before installation writes, without substituting another target.

#### Scenario: mislabelled tag

Given a tag `v2.3.0` whose `version.json` says 2.2.9,
When `/splice-init 2.3.0` runs,
Then it refuses, stating that tag `v2.3.0` does not hold release 2.3.0.

#### Scenario: no release named

Given a repository passing steps 1.1 through 1.3,
When step 1.4 runs without a named version,
Then the installer resolves the latest stable release, not a newer preview, and verifies its tag and version before step 2.1.

### INSTALL-INIT-5: The installer is only an installer

The SPLICE plugin SHALL expose only the user-invocable `/splice-init [version]` skill and its installer resources, never project commands, roles or a shared runtime.

#### Scenario: plugin contents

Given the SPLICE plugin installed from its marketplace,
When a person lists its files,
Then they are `plugin.json` and `skills/splice-init/` (its `SKILL.md` and `scripts/splice_init.py`), and the installer's version never matters to a repository after `/splice-init`.

## Fresh installer
Status: implemented

### INSTALL-FRESH-1: Classify first

WHEN step 1.1 identifies fresh setup, the installer SHALL verify its active version against the trusted published installer distribution before setup writes, independently of the target release.

#### Scenario: current installer and older target

Given a verified current installer and an explicit supported older release,
When starting fresh,
Then the installer stays current and the exact earlier target goes to step 1.4.

#### Scenario: unexpected active build

Given an installer newer than the trusted published version or from an unverifiable source,
When comparing versions,
Then it stops with trusted reinstall guidance rather than silently downgrading or trusting the version string alone.

#### Scenario: unknown state or source

Given ambiguous setup progress, offline publication metadata or only an unpublished source head,
When readiness cannot be established,
Then setup stops before writes with the check to restore and the original invocation to retry.

### INSTALL-FRESH-2: Host update

IF the active installer is stale, THEN the installer SHALL update only itself automatically through a supported, permitted host mechanism and proceed only after verifying the published version is active.

#### Scenario: activation verified

Given a host allowing a named plugin update and verifying activation,
When the installer updates,
Then the verified installer rechecks setup state and continues the original request without rewriting itself or changing the requested release.

#### Scenario: unsupported or blocked update

Given no host update operation, denied consent, policy restrictions or a failed update,
When the active installer is stale,
Then it stops without setup writes, naming the affected plugin, active and required versions, host update or administrator action and rerun, never bypassing policy.

#### Scenario: installed but not active

Given an update succeeded on disk but the running version is old or cannot be verified,
When the installer checks activation,
Then it stops before setup and directs the person to restart the host or start a fresh session and repeat the original request, never assuming hot reload.

## Installer safeguards
Status: implemented

### INSTALL-INIT-6: Earlier releases are refused

IF `/splice-init` is asked for a SPLICE version before 0.28.0, THEN the installer SHALL refuse, naming the version and that only 0.28.0 and later install this way, and change nothing.

#### Scenario: an old version named

Given a person running `/splice-init 0.27.0`,
When the installer runs,
Then it prints "SPLICE versions before 0.28.0 can't be installed with /splice-init, not 0.27.0" and the checkout is unchanged.

### INSTALL-INIT-7: A failed install resumes without rollback

IF an installation sub-step fails, THEN the installer SHALL stop there with its fix and a resumable invocation preserving completed work, the original verified target and choices, and approvals only for unchanged previews.

#### Scenario: Project creation fails after labels

Given files and labels completed in steps 2.1 through 2.3 and step 2.4 fails,
When the installer reports the failure and the person fixes it and reruns `/splice-init`,
Then it keeps the files, branch and labels, marks completed steps in the summary and resumes at 2.4 without duplicating resources.

#### Scenario: partial installation has configuration

Given an interrupted run already wrote `.splice/config.json` but has not finished step 4.2,
When `/splice-init` runs again,
Then step 1.1 recognizes the partial run rather than declaring the factory installed, and resumes the unfinished sub-step.

#### Scenario: newer stable on resume

Given a partial install with a verified target and confirmed defaults,
When a newer stable exists at rerun,
Then it resumes the original release and commit without fresh-install retargeting or repeated questions for unchanged choices.

#### Scenario: conflicting rerun

Given a different requested target, moved tag or unverifiable saved progress,
When resuming,
Then it stops before more writes and explains how to recover the original setup rather than starting over.

### INSTALL-INIT-8: The default branch is read, never guessed

WHEN step 1.3 needs the repository's default branch, the installer SHALL read it from the remote, stopping with a fix when it cannot be read instead of guessing or asking the person to choose it.

#### Scenario: a clone without origin/HEAD

Given a clone with no `origin/HEAD` whose remote's default branch is `main`, checked out on `feature`,
When `/splice-init` runs,
Then the configuration's `defaultBranch` is `main`.

#### Scenario: remote unreadable

Given neither the remote's HEAD nor GitHub can supply the default branch,
When step 1.3 runs,
Then it fails with the access or remote fix and a resumable rerun, without guessing `main` or asking a default-branch question.

### INSTALL-INIT-9: Tools fail fast

WHEN step 1.2 runs, the installer SHALL verify the supported platform, Python 3.11 or newer, git and gh authenticated with both `repo` and `project` scopes before proceeding.

#### Scenario: missing Project scope

Given `gh` lacks `project`,
When step 1.2 checks the tools,
Then it stops there with the scope fix and rerun, before repository checks, release fetching or installation writes.

### INSTALL-INIT-10: Repository prerequisites fail fast

WHEN step 1.3 runs, the installer SHALL verify a clean checkout and repository admin rights together with the remote default branch before proceeding.

#### Scenario: dirty checkout

Given step 1.2 passed but the checkout has uncommitted changes,
When step 1.3 runs,
Then it stops with guidance to make the checkout clean before rerunning, leaving those changes intact.

## Installation procedure
Status: implemented

### INSTALL-FLOW-1: One chat follows four phases

WHEN installing SPLICE, the installer SHALL execute the following numbered sub-steps in order in the same `/splice-init` chat, opening no other chat until the Factory Assistant at 4.4.

| Phase | Step | Short name | Work |
|---|---|---|---|
| 1 Check | 1.1 | Earlier install | Stop for a completed install; resume a partial run; verify installer freshness only for fresh setup. |
| 1 Check | 1.2 | Tools | Supported platform, Python 3.11+, git, gh and its `repo` and `project` scopes. |
| 1 Check | 1.3 | Repository | Read the remote default branch; verify clean checkout and admin rights. |
| 1 Check | 1.4 | Release | Verify the named or latest stable release and its tag. |
| 2 Install | 2.1 | SPLICE files | Confirm supported shared Lead defaults before writing skills, agent, instructions, contract form, reusable workflows and configuration on `splice/setup`; resolve record keys and the test command only as needed. |
| 2 Install | 2.2 | Project files | Seed thin workflows, wire existing CI under the gate, and prepare spec and research indexes, PR template and Renovate configuration while preserving existing project assets. |
| 2 Install | 2.3 | Labels | Set up GitHub process labels. |
| 2 Install | 2.4 | Project | Create `SPLICE - <repository name>` with the six lanes, usage fields and Status-grouped Board; record its number in configuration and leave linked Projects untouched. |
| 2 Install | 2.5 | Security | Enable Dependabot alerts and disable automatic fix pull requests. |
| 2 Install | 2.6 | Your approval | Show the summary and obtain authorization to submit and merge the setup PR and set the ruleset. |
| 2 Install | 2.7 | Setup PR | Commit, push, open the setup PR and show its link. |
| 3 Merge | 3.1 | Checks | Show each setup PR check as it passes, including SPLICE's gate. |
| 3 Merge | 3.2 | Review | Wait for any required review, showing whom it waits on; skip with a reason when none is required. |
| 3 Merge | 3.3 | Merge | Merge the setup PR using the installer, never a direct push to the default branch. |
| 3 Merge | 3.4 | Pull | Pull the default branch after merge. |
| 4 Gate | 4.1 | Ruleset | Require the gate by updating an existing ruleset rather than duplicating it; report unchangeable rules and their fix. |
| 4 Gate | 4.2 | Doctor | Show each doctor check until all pass, including writing this clone's hook and showing how an existing hook is chained. |
| 4 Gate | 4.3 | Project setting | Guide the person to turn off Auto-add sub-issues to project, linking its settings. |
| 4 Gate | 4.4 | Open the Assistant | End installation and open a new chat with the SPLICE Factory Assistant. |

#### Scenario: brand-new repository

Given a clean new repository with tools and permissions ready,
When `/splice-init` runs,
Then it follows steps 1.1 through 4.4 in this chat, confirms supported Lead choices separately from summary approval, and opens only the final Assistant chat.

#### Scenario: existing repository

Given a repository with existing CI and linked Projects,
When `/splice-init` runs,
Then it wires that CI at 2.2 and leaves linked Projects untouched at 2.4 before merging the setup PR and turning on the gate, without a separate decision phase or Finalize contract.

### INSTALL-FLOW-2: Integration questions belong to unresolved integration

WHEN a sub-step finds overlaps with the repository, the installer SHALL show every overlap and the safe default it applies in that sub-step, asking an integration question only for conflicting earlier SPLICE record keys or a test command that cannot be inferred.

A safe default keeps everything that already works and removes nothing. Existing indexes, a dependency bot and
other agent assets are kept. Internal settings use SPLICE's defaults without questions, including the Project
title `SPLICE - <repository name>`. The summary approval at 2.6 is authorization, not a configuration question.

#### Scenario: existing assets have safe defaults

Given existing indexes, a dependency bot and other agents alongside unambiguous record keys and an inferable test command,
When their sub-steps run,
Then each overlap and preserving default is shown without a question, and SPLICE does not add a competing dependency bot.

#### Scenario: test command cannot be inferred

Given existing project tests whose command cannot be inferred,
When step 2.1 prepares the test plan,
Then it asks for that command in step 2.1 with the recommended answer justified by what it found, without asking internal settings or adding a decision phase.

### INSTALL-FLOW-3: Approval covers the remaining consequential work

WHEN step 2.6 runs, the installer SHALL present the setup PR contents including confirmed shared defaults, applied overlap defaults, record keys, test plan, GitHub changes already made and proposed ruleset for approval authorizing PR submission, installer merge and ruleset setup.

#### Scenario: approval granted

Given files are local and labels, Project and security settings already exist,
When the person approves the step 2.6 summary,
Then the installer proceeds to submit and merge the setup PR and set the ruleset without another approval for those actions.

#### Scenario: approval declined

Given steps 2.1 through 2.5 completed,
When the person declines at 2.6,
Then installation stops without submitting a PR, keeps the local work and the labels, Project and security settings, and does not roll them back.

#### Scenario: changed after approval

Given an approved summary and a later change to a selected model or range,
When submitting or merging even on resume,
Then earlier consent cannot cover the change and a new exact preview and approval are required.

### INSTALL-FLOW-5: Target capabilities

WHEN preparing step 2.1, the installer SHALL use the verified target's supported [Lead settings](lead-settings.md) choices for the original setup PR, applying only confirmed shared values.

#### Scenario: guided setup

Given a target supporting the guide,
When the person confirms the three tier models and ranges,
Then that exact configuration is previewed and written on the setup branch without personal writes, a separate contract or another PR.

#### Scenario: older target

Given an explicit supported release without guided ranges,
When the person requests custom ranges,
Then the installer explains the limitation before writes and offers only that release's supported setup, never passing unknown options or silently dropping choices.

#### Scenario: profiles declined

Given optional profiles,
When the person explicitly chooses setup without them,
Then the setup preview shows no profiles, unlike cancellation which stops setup before applying the selection.

### INSTALL-FLOW-4: The installer owns merge

WHEN the setup PR's checks and any required review have passed, the installer SHALL merge that PR itself and pull the default branch before attempting the ruleset.

#### Scenario: waiting for review

Given every check including the gate passed but the repository requires a review,
When step 3.2 runs,
Then it shows whom it waits on and does not merge until the review requirement passes, after which steps 3.3 and 3.4 merge and pull before 4.1.

#### Scenario: failing check

Given the setup PR's gate fails,
When step 3.1 observes the result,
Then it reports the failing check with its fix and resumable rerun and does not proceed to review or merge.

## Installation display
Status: implemented

The start summary is exactly this code block, with completed steps marked `✓` on a resumed run:

```text
=== SPLICE INSTALL · 4 phases · steps 1.1 → 4.4 ===
1 Check    1.1 Earlier install · 1.2 Tools · 1.3 Repository · 1.4 Release
2 Install  2.1 SPLICE files · 2.2 Project files · 2.3 Labels · 2.4 Project
           2.5 Security · 2.6 Your approval · 2.7 Setup PR
3 Merge    3.1 Checks · 3.2 Review · 3.3 Merge · 3.4 Pull
4 Gate     4.1 Ruleset · 4.2 Doctor · 4.3 Project setting · 4.4 Open the Assistant
```

### INSTALL-DISPLAY-1: Each sub-step stands out

WHEN a sub-step starts, the installer SHALL show a bold banner `**=== SPLICE INSTALL · STEP <current> / 4.4 · <short name> ===**` ending with a Markdown hard line break, its result lines immediately below with no empty line, and an empty line between steps.

#### Scenario: tools banner

Given step 1.1 finished,
When step 1.2 starts,
Then the chat shows the following banner and directly attached result, separated from step 1.1 by an empty line.

```markdown
**=== SPLICE INSTALL · STEP 1.2 / 4.4 · Tools ===**\
✓ 1.2 Tools: Linux, Python 3.12.7, git 2.47.1, gh 2.63.0 (`repo`, `project` scopes)
```

### INSTALL-DISPLAY-2: Results are immediate and numbered

WHEN a sub-step progresses, the installer SHALL report each result as it happens using the result marker followed by the step number and detail: `✓` done with what it did, `↷` skipped with its reason, `…` waiting with what it waits on updated in place, `✗` failed with its fix and resumable rerun, or `?` a question with its recommended answer inside that sub-step.

#### Scenario: files and checks are visible

Given project files include absent and existing files and PR checks complete at different times,
When steps 2.2 and 3.1 run,
Then each file is shown as written, kept or skipped with its reason and each check is shown as it passes, rather than only an aggregate end result.

#### Scenario: waiting progresses in place

Given step 3.2 waits on a required reviewer,
When the review progresses,
Then its numbered waiting line names whom it waits on and is updated in place until the done result.

### INSTALL-DISPLAY-3: The end names the final step

WHEN step 4.4 completes, the installer SHALL display `**=== SPLICE INSTALL · DONE 4.4 / 4.4 ===**` followed by the instruction to open a new chat with the SPLICE Factory Assistant.

#### Scenario: finished installation

Given step 4.3 finished and all doctor checks pass,
When installation ends at 4.4,
Then the final banner states DONE 4.4 / 4.4 and the next instruction opens the Assistant in a new chat.

## What SPLICE writes
Status: implemented

### INSTALL-FILES-1: SPLICE-owned files are the release's

WHEN a release is installed in a repository, the system SHALL write its `kit/.github/` tree byte for byte as the repository's SPLICE-owned files and treat `.splice/config.json` as project-owned except its pin.

#### Scenario: fresh install

Given a repository without SPLICE and release 2.3.0,
When SPLICE 2.3.0 is installed,
Then every file under the release's `kit/.github/` exists at the same path under the repository's `.github/` with identical bytes, and no SPLICE code exists outside `.github/skills/splice-cli/`.

### INSTALL-FILES-2: Existing files are the repository's

WHEN setup finds a file it seeds already present, setup SHALL keep it unchanged and note what it lacks for this SPLICE version, except for the installer's explicit integration of existing CI under scope and the gate at step 2.2.

#### Scenario: existing PR workflow

Given an existing `pr-merge.yml` without SPLICE's Spec check job,
When `splice.py setup` previews before the installer's CI integration,
Then it keeps the file and notes that the Spec check job and its gate need are missing for the installer to wire at step 2.2.

### INSTALL-FILES-3: Files, pin, commit and tags move together

WHEN an upgrade applies, the system SHALL replace the SPLICE-owned files, SPLICE's reusable workflows included, with the target release's and set `spliceVersion` and `spliceCommit` to the target's version and commit, in the same change.

#### Scenario: upgrade

Given a checkout pinning 2.2.0 whose thin workflows call the installed reusable workflows locally,
When `splice.py upgrade 2.3.0 --apply` runs there,
Then the SPLICE-owned files, `.github/workflows/splice-*.yml` included, are 2.3.0's and the pin reads 2.3.0 with 2.3.0's commit.

### INSTALL-FILES-4: Stale SPLICE files are removed

WHEN a release is installed over another, the system SHALL remove every SPLICE-owned file the new release does not hold.

#### Scenario: skill retired

Given a repository holding a SPLICE skill that release 2.3.0 no longer ships,
When SPLICE 2.3.0 is installed,
Then that skill's folder is removed and the preview names it as not part of SPLICE 2.3.0.

### INSTALL-FILES-5: The contract form is SPLICE-owned

WHEN a release is installed, the system SHALL write the contract form as `.github/ISSUE_TEMPLATE/splice-contract.yml`, the release's exact form.

#### Scenario: edited form

Given a contract form someone edited to add a project rule,
When the next upgrade applies,
Then the form is the release's again, and project-specific issue rules belong in the project's own instructions or templates.

### INSTALL-FILES-6: SPLICE's rules have their own instructions file

The system SHALL keep SPLICE's always-on rules in `.github/instructions/splice.instructions.md` with `applyTo: "**"`, never modify `.github/copilot-instructions.md`, and have every SPLICE role (the agent and each role skill) read that instructions file first.

#### Scenario: project instructions untouched

Given a repository whose `.github/copilot-instructions.md` holds the authors' own rules,
When SPLICE is installed or upgraded,
Then that file is byte for byte unchanged, and a Factory Assistant chat starts by reading `.github/instructions/splice.instructions.md`.

### INSTALL-FILES-8: Reusable workflows are installed

WHEN a release is installed, the system SHALL write SPLICE's reusable workflows as SPLICE-owned files `.github/workflows/splice-<name>.yml`, byte for byte the release's, which the project never edits.

#### Scenario: fresh install

Given a repository without SPLICE and release 2.3.0,
When SPLICE 2.3.0 is installed,
Then `.github/workflows/splice-scope.yml`, `splice-gate.yml` and every other reusable workflow of 2.3.0 exist with the release's bytes.

### INSTALL-FILES-9: Seed templates are installed

WHEN a release is installed, the system SHALL write the templates setup seeds from as SPLICE-owned files under `.github/skills/splice-cli/templates/`, byte for byte the release's.

#### Scenario: setup after install

Given a repository whose setup pull request merged,
When setup previews its seeded files,
Then it reads them from `.github/skills/splice-cli/templates/` in the checkout.

### INSTALL-FILES-7: An earlier layout is migrated

WHEN a release is installed in a repository set up by an earlier SPLICE layout, the system SHALL preview and apply its migration: move `.github/splice/config.json` to `.splice/config.json` with the pin and commit set, remove `.github/splice/`, the managed SPLICE block in `.github/copilot-instructions.md`, the earlier contract form and the plugin recommendation in the Copilot settings, point Renovate at the new configuration path, and name each workflow still running SPLICE code copied into the repository.

#### Scenario: legacy layout

Given a repository with `.github/splice/config.json`, a SPLICE block in `.github/copilot-instructions.md` and `.github/ISSUE_TEMPLATE/contract.yml`,
When the upgrade previews,
Then it lists the configuration move, the block removal (the rest of the file kept), the old form's removal and the `.github/splice/` folder's removal.

## Bringing existing docs into the spec system
Status: approved

This feature defines the docs-specific exception to keeping existing project files unchanged in
[Installation and doctor](#what-splice-writes). It is not yet built.
The document formats and placement are defined in [Specs and research](specs-and-research.md).

### INSTALL-DOCS-1: Installation converts existing Markdown

WHEN SPLICE is installed in a repository with loose Markdown under its configured specs root, the installation SHALL convert each such file into a product, technical or overview spec with the required frontmatter in the corresponding spec tree.

#### Scenario: existing guides

Given a repository with an observable-behavior guide, an implementation-invariants guide and a high-level explanation loose under its specs root,
When installation prepares its setup pull request,
Then each guide has the frontmatter of its respective product, technical or overview type and lives in the corresponding tree.

#### Scenario: configured specs root

Given a repository whose specs root is `handbook` and which holds a loose `handbook/guide.md`,
When installation prepares its setup pull request,
Then the guide is converted under `handbook` rather than a hard-coded `docs` directory.

### INSTALL-DOCS-2: Converted files are indexed

WHEN installation converts existing Markdown under the specs root, it SHALL register every converted file through the root, tree and applicable domain indexes using the index convention.

#### Scenario: guide in a new domain

Given a loose guide converted into a product spec in a domain without an index,
When installation prepares its setup pull request,
Then the guide is reachable from the root index through the tree and domain indexes, whose entries copy the target titles and summaries.

#### Scenario: existing root index

Given an existing root README under the specs root that does not follow the index schema,
When installation prepares its setup pull request,
Then that README becomes a schema-following root index registering the spec trees rather than leaving converted files outside index coverage.

### INSTALL-DOCS-3: Conversion preserves content

WHEN installation converts existing Markdown under the specs root, it SHALL preserve its content without rewriting it beyond the frontmatter, relocation and index registration needed to bring the folder into the spec system.

#### Scenario: dense guide

Given a loose guide whose content would benefit from restructuring,
When installation converts it,
Then its content is preserved rather than rewritten into a denser or reorganized specification.

### INSTALL-DOCS-4: Denser cleanup is separate work

WHEN a converted file needs denser cleanup beyond the minimum conversion, the system SHALL propose that cleanup as a separate issue contract.

#### Scenario: cleanup is not part of setup

Given a guide converted during installation whose content needs further cleanup,
When that cleanup is proposed,
Then the proposal is for its own contract rather than additional rewriting in the installation.

## Installed, not used remotely
Status: implemented

A repository with SPLICE installed functions without reaching SPLICE's repository: a private SPLICE, or a private
repository without access to SPLICE's, works the same. `/splice-init` and the Lead delivering an upgrade are the only
ones that fetch a SPLICE release, to install or replace SPLICE's files and verify them. The Dependency Dashboard's listing of newer
SPLICE releases is Renovate's own lookup, as for any dependency, which nothing needs to function
([Dependency upkeep](dependency-upkeep.md)); the release notes the Factory Assistant shows before an upgrade are
shown only when readable ([Factory Assistant](factory-assistant.md)); and contributing a learning as an issue
on SPLICE's repository is an optional contribution ([Learnings](learnings.md)).

### INSTALL-LOCAL-1: Thin workflows call the installed workflows

The system SHALL have the repository's thin workflows call SPLICE's reusable workflows only as the installed `./.github/workflows/splice-<name>.yml`, with no SPLICE repository name or version tag in any `uses:`.

#### Scenario: seeded PR Merge

Given a repository with SPLICE installed,
When setup seeds `pr-merge.yml`,
Then its SPLICE jobs call `./.github/workflows/splice-scope.yml`, `splice-specs.yml` and `splice-gate.yml`, and no `uses:` names SPLICE's repository or a tag.

### INSTALL-LOCAL-2: Only installing and upgrading reach SPLICE's repository

The system SHALL reach SPLICE's repository only from `/splice-init` and the upgrade Lead's `upgrade`, `lead proof` and `lead queue`, every other command, check and workflow using the files installed in the repository, except that doctor in an upgraded worktree runs the target release those proof and queue commands already fetched and verified.

#### Scenario: SPLICE's repository unreachable

Given a repository with SPLICE installed whose workstations and Actions cannot read SPLICE's repository,
When the Assistant and Leads deliver a contract through proof, CI and merge, and doctor, setup, full runs, previews, promotion and the learnings digest run,
Then each of them works, and none of them reads anything from SPLICE's repository.

#### Scenario: upgrading needs SPLICE's repository

Given the same repository,
When an upgrade Lead runs `splice.py upgrade 2.4.0`,
Then the upgrade refuses, naming the release it could not fetch, and nothing else is affected.

### INSTALL-LOCAL-3: SPLICE's files change only through an upgrade

IF a pull request changes a SPLICE-owned file other than through an upgrade to the release its pin names, THEN the system SHALL refuse to merge it, with a check that the pull request's own changes, to SPLICE's code or workflows included, cannot defeat.

#### Scenario: edited reusable workflow

Given a pull request that edits `.github/workflows/splice-scope.yml` so its CI skips the check of SPLICE's files, and whose CI passes,
When the queue's merge checks run,
Then the merge is refused, naming that file, using the default branch's SPLICE, not the pull request's.

#### Scenario: an upgrade

Given an upgrade pull request whose SPLICE-owned files and pin are release 2.4.0's, verified by its Lead's proof,
When its CI and the queue's merge checks run,
Then it merges.

#### Scenario: a newer release's files without an upgrade

Given a pull request keeping the pin at 2.2.0 that copies 2.3.0's SPLICE files in,
When the queue's merge checks run,
Then the merge is refused, naming each file that differs from the default branch's.

## Overview index setup
Status: implemented

### INSTALL-OVERVIEW-1: Every repository gets the overview level

WHEN setup seeds spec indexes, setup SHALL include the overview tree's index under the configured specs root when absent, preserving an existing overview index.

#### Scenario: fresh repository

Given a repository without spec indexes,
When setup applies,
Then the seeded indexes include `<specs root>/overview-specs/README.md` linked from the seeded root index.

#### Scenario: existing overview index

Given a repository with an overview index containing its own pages and root README covers,
When setup applies,
Then that index is kept unchanged.

## Completing installation
Status: implemented

The installer completes setup in the same chat. The Factory Assistant starts only after the setup PR is merged,
the default branch is pulled, the ruleset is configured and every doctor check passes.

### INSTALL-SETUP-1: Setup seeds the project's files

WHEN `splice.py setup` runs, it SHALL seed each absent project-owned file from the installed templates in `.github/skills/splice-cli/templates/`, reading nothing from SPLICE's repository, previewing unless `--apply` is given.

#### Scenario: seeding

Given step 2.1 wrote the SPLICE-owned files and the repository has no workflows calling SPLICE,
When the installer runs `splice.py setup` and then `splice.py setup --apply` in step 2.2,
Then the preview lists the thin workflows, spec and research indexes, PR template and Renovate configuration, and only the second run writes them.

### INSTALL-SETUP-2: No follow-on setup contract

WHEN `/splice-init` installs a repository, the installer SHALL complete setup without a follow-on Finalize SPLICE setup contract, including for a repository with existing CI.

#### Scenario: fresh install merged

Given `/splice-init` completed through step 4.4,
When the human opens a Factory Assistant chat,
Then the factory is ready for work and the Assistant files no Finalize SPLICE setup contract.

#### Scenario: existing CI adopted within installation

Given a repository whose existing CI was wired at step 2.2,
When the installer finishes doctor at 4.2,
Then the CI wiring and settings are ready without dispatching a setup Lead.

### INSTALL-SETUP-3: The required check waits for the gate workflow

IF the default branch does not yet hold a PR workflow calling SPLICE's gate, THEN `github-setup ruleset` SHALL refuse, so the gate is never required before the workflow that reports it exists.

#### Scenario: ruleset before the workflows merged

Given installation whose seeded workflows are not yet on the default branch,
When `github-setup ruleset` runs,
Then it refuses, stating that the gate workflow must be on the default branch first.

### INSTALL-START-1: Setup commands preview first

WHEN `install`, `setup`, `upgrade` or a `github-setup` step (`labels`, `project`, `ruleset`, `alerts`) runs without `--apply`, the system SHALL print each change it would make as a JSON line and change nothing.

#### Scenario: ruleset preview

Given a repository without a default-branch ruleset,
When the Lead runs `github-setup ruleset`,
Then the output describes the ruleset it would create and no ruleset exists afterwards.

### INSTALL-START-2: GitHub setup steps

WHEN installation reaches steps 2.3 through 2.5, the system SHALL configure the process labels, delivery Project and security settings as specified below before the summary approval at 2.6.

Step 2.3 creates or updates the process labels. Step 2.4 creates a new linked SPLICE delivery Project unless
maintaining the configured SPLICE Project or explicitly reinstalling onto an unchanged SPLICE-shaped Project,
records its number and identity in the configuration, and supplies its usage fields and Status-grouped Board.
The six lanes are exactly `Draft`, `Approved`, `Working`, `Input needed`, `Merging` and `Done`.
Step 2.5 turns Dependabot alerts on and automatic security fix pull requests off.

#### Scenario: Project with other lanes

Given an existing Project whose Status options differ from the six lanes and no configured SPLICE Project,
When setup previews without a Project number,
Then it proposes a new SPLICE Project and leaves the existing Project untouched, without a lane mapping.

#### Scenario: new delivery board

Given a repository without a delivery Project,
When step 2.4 runs `github-setup project --apply`,
Then the board and recorded configuration use exactly Draft, Approved, Working, Input needed, Merging and Done.

#### Scenario: earlier SPLICE board

Given a board still using earlier SPLICE lane names,
When setup inspects it,
Then those names do not satisfy the six-lane contract and the preserving rename is the explicit lane naming upgrade, not a read alias.

#### Scenario: alerts

Given a repository with Dependabot alerts off,
When `github-setup alerts --apply` runs,
Then alerts are on and automatic security fix pull requests are off, so fixes arrive as contracts.

### INSTALL-START-3: Preserve existing work's record keys

WHEN setup finds a repository's own SPLICE history with exactly one candidate for a record key, it SHALL preserve and display that key without a key-selection question rather than substitute SPLICE's default.

#### Scenario: existing work remains discoverable

Given the repository's own SPLICE work whose commit status contexts and branch bindings use keys different from SPLICE's defaults,
When step 2.1 resolves the keys,
Then the configuration uses those keys and the existing work remains discoverable.

#### Scenario: keys need a decision

Given the repository's own SPLICE history with several candidates for a record key,
When step 2.1 prepares the configuration,
Then it shows the conflicting candidates and asks only for the unresolved keys before applying them rather than silently choosing defaults.

### INSTALL-START-11: Default record keys without history

WHEN no candidate for a record key exists in the repository's own SPLICE history, setup SHALL use that key's default without asking the human to choose it.

#### Scenario: fresh repository

Given a repository with no SPLICE status contexts or branch bindings,
When setup previews and the human approves applying it,
Then it proposes and writes `splice/delivery` and `splice-issue` without record-key questions.

#### Scenario: only one key has history

Given a repository with a single history candidate for one record key and no candidates for the other,
When setup previews and the human approves applying it,
Then it preserves the observed key and uses the other key's default without record-key questions.

### INSTALL-START-4: Propose a new SPLICE Project

WHEN no Project has been explicitly selected for reinstall or recorded as the SPLICE Project, setup SHALL propose creating a new SPLICE delivery Project regardless of how many Projects are already linked to the repository.

#### Scenario: linked Project without a number

Given one linked Project and no selected or recorded Project,
When `/splice-init` or `github-setup project` previews without a Project number,
Then it proposes creating a new SPLICE Project rather than selecting the linked Project, and changes nothing.

#### Scenario: several linked Projects without a number

Given several linked Projects and no selected or recorded SPLICE Project,
When `/splice-init` or `github-setup project` previews without a Project number,
Then it proposes a new SPLICE Project without asking which existing Project to adopt.

#### Scenario: no linked Project

Given no linked Project and no selected or recorded SPLICE Project,
When setup previews,
Then it proposes a new SPLICE Project with the six delivery lanes and required fields.

#### Scenario: existing selection retained

Given one linked Project and an explicitly selected SPLICE-shaped reinstall Project or a configured SPLICE Project,
When `github-setup project` previews,
Then the existing selection is retained rather than replaced by the linked Project.

### INSTALL-START-5: A board with delivery lanes

WHEN installation reaches step 2.4 or the human approves maintenance of the configured SPLICE Project without a board view whose columns use Status, the system SHALL create a view named `Board` with board layout and columns grouped by that Project's Status field, except for an explicitly numbered reinstall that preserves its Project unchanged.

#### Scenario: installer previews the missing board

Given a repository without SPLICE and a proposal to create a new SPLICE Project,
When `/splice-init` previews,
Then it lists creation of `Board` with Status columns on the new Project and creates no view.

#### Scenario: setup applies the missing board

Given step 2.4 is creating a new Project or the human approved maintenance of the configured SPLICE Project,
When `github-setup project --apply` runs,
Then the Project has a `Board` view with board layout and columns using its six delivery Status options.

#### Scenario: suitable board already exists

Given a selected Project with a board view whose columns use Status,
When `github-setup project --apply` runs,
Then it keeps that view without creating a duplicate or changing existing views.

#### Scenario: reinstall requires an existing Board

Given a Project with exactly SPLICE's six lanes and required fields but only a table view,
When an explicitly numbered reinstall checks that Project,
Then it refuses with guidance to omit the number and create a complete new Project, leaving the table-only Project unchanged rather than deferring Board repair.

### INSTALL-START-6: Label previews show actual differences

WHEN `github-setup labels` previews, it SHALL distinguish missing labels, existing labels whose color or description differs and unchanged labels, showing the actual and proposed values for differences.

#### Scenario: label metadata differs

Given an existing process label whose color matches but whose description differs,
When `github-setup labels` previews,
Then it identifies the description change with its current and proposed values rather than claiming the color changes, and writes nothing.

#### Scenario: labels already match

Given process labels whose colors and descriptions match the desired values,
When `github-setup labels` previews,
Then those labels are reported as unchanged.

### INSTALL-START-7: Alerts previews reflect current settings

WHEN `github-setup alerts` previews, it SHALL read the current Dependabot alerts and automatic security fix pull request settings and report only the changes needed for alerts on and automatic fix pull requests off.

#### Scenario: alerts already configured

Given alerts on and automatic security fix pull requests off,
When `github-setup alerts` previews,
Then it reports both settings as unchanged and changes nothing.

#### Scenario: both settings differ

Given alerts off and automatic security fix pull requests on,
When `github-setup alerts` previews,
Then it reports enabling alerts and disabling automatic security fix pull requests, and changes nothing.

### INSTALL-START-8: The Assistant repairs a missing board

WHEN doctor reports a missing board with Status columns, the Factory Assistant SHALL preview `github-setup project` and apply that same step itself only on the human's approval, without requiring manual view creation.

#### Scenario: approved repair

Given a configured delivery Project missing a board with Status columns,
When the human approves the Assistant's `github-setup project` preview,
Then the Assistant runs `github-setup project --apply` and the Board view is created without a manual step.

#### Scenario: repair not approved

Given a missing Board view and an unapproved repair preview,
When the Assistant reports the proposed fix,
Then no view is created.

## Project workflow guidance
Status: implemented

### INSTALL-START-10: Guide the human to turn off automatic sub-issue cards

The system SHALL offer advisory-only guidance to turn off `Auto-add sub-issues to project` in the Project's Workflows settings (linking `<Project URL>/workflows/<number>` when known, otherwise `<Project URL>/workflows`) because it creates cards that aren't contracts outside the delivery lanes, after `github-setup project --apply` leaves a Board with an enabled or unreadable workflow (relayed in `/splice-init`'s final report), and by a non-failing doctor `recommendation` only when the configured Project's workflow reads as enabled, without ever writing to any Project workflow.

#### Scenario: setup finds the workflow enabled

Given a SPLICE Project whose automatic sub-issue workflow is enabled with a known number,
When `github-setup project --apply` creates or retains its Board,
Then its result guides the human to turn the workflow off with the workflow's settings link and reason, without changing any workflow.

#### Scenario: setup finds the workflow disabled

Given a SPLICE Project whose automatic sub-issue workflow is disabled,
When `github-setup project --apply` creates or retains its Board,
Then its result says nothing about that workflow and changes no workflow.

#### Scenario: setup cannot read the workflows

Given a SPLICE Project whose workflows cannot be read,
When `github-setup project --apply` creates or retains its Board,
Then its result still guides the human with the Project's Workflows page and reason, without failing or changing any workflow.

#### Scenario: doctor finds the workflow enabled

Given a configured SPLICE Project whose automatic sub-issue workflow is enabled with a known number,
When doctor runs,
Then it prints a non-failing recommendation with the workflow's settings link and reason, without changing any workflow.

#### Scenario: doctor finds the workflow disabled

Given a configured SPLICE Project whose automatic sub-issue workflow is disabled,
When doctor runs,
Then it says nothing about that workflow and changes no workflow.

#### Scenario: doctor cannot read the workflows

Given a configured SPLICE Project whose workflows cannot be read,
When doctor runs,
Then it neither recommends nor fails a check because of the workflow read and changes no workflow.

## Project titles
Status: implemented

### INSTALL-START-9: Name new Projects after their repository

WHEN installation creates or previews a new Project, the system SHALL name it `SPLICE - <repository name>` without asking about its title.

#### Scenario: repository name supplies the default

Given repository `octo/app` with no recorded Project,
When `github-setup project` previews and creates a new Project without `--title`,
Then the Project is titled `SPLICE - app` in both the preview and creation result.

#### Scenario: internal title needs no question

Given repository `octo/app` with no recorded Project,
When `/splice-init` prepares the new delivery Project,
Then its title is `SPLICE - app` without a title-selection question.

#### Scenario: installer uses the repository-specific title

Given repository `octo/app` without SPLICE,
When `/splice-init` previews the new delivery Project,
Then the preview uses the title `SPLICE - app`.

## Installation Project boundary
Status: implemented

Migration from earlier boards or another process's records is outside SPLICE's scope. The user may drive an
agent, even inside SPLICE as ordinary project work, to read previous boards and convert them. This does not
remove the lane naming upgrades below of SPLICE's own board and records or inference of the
repository's own SPLICE record keys (INSTALL-START-3).

### INSTALL-PROJECT-1: Existing Projects and records are untouched

WHEN installing or reinstalling SPLICE, the installer and its GitHub setup steps SHALL leave every existing Project, its fields, views, cards and card statuses, and existing delivery-record comments unchanged.

#### Scenario: other boards keep their history

Given linked Projects with custom lanes, cards and historical process records,
When a new SPLICE installation is previewed and approved for apply,
Then a separate SPLICE Project is created without adopting, mapping or changing those Projects or records.

#### Scenario: reinstall does not migrate

Given a SPLICE-shaped Project selected for reinstall and existing delivery-record comments,
When the approved reinstall applies,
Then the configuration records that Project without changing any existing Project, card status or record comment.

### INSTALL-PROJECT-2: A Project number is for reinstall only

WHEN `--project-number` selects an existing Project for installation, the installer SHALL accept it only as a reinstall onto a Project that already has exactly SPLICE's six lanes, required fields and a Board grouped by Status, so the existing Project remains unchanged and installation needs no later Board repair.

#### Scenario: explicit SPLICE-shaped reinstall

Given no installed `.splice/` and an explicitly numbered Project with exactly SPLICE's six lanes, required fields and a Board grouped by Status,
When the person previews and approves `/splice-init --project-number N`,
Then the installer reuses that Project unchanged and records it in the setup configuration instead of creating another Project.

### INSTALL-PROJECT-3: Refuse a non-SPLICE Project

IF an explicitly numbered reinstall Project lacks SPLICE's exact lanes, required fields or a Board grouped by Status, THEN the installer SHALL refuse without writes and explain that omitting the Project number creates a new complete SPLICE Project.

#### Scenario: custom lanes are not mapped

Given an explicitly numbered Project with `Todo`, `Doing` and `Done` lanes,
When `/splice-init --project-number N` previews or applies,
Then it refuses with guidance to omit the number for a new SPLICE Project and changes no checkout, Project or record.

#### Scenario: matching lanes but missing fields

Given an explicitly numbered Project with SPLICE's six lanes but a missing or incompatible required field,
When installation previews or applies,
Then it refuses with the same new-Project guidance rather than adding or changing fields on that Project.

#### Scenario: table-only reinstall cannot defer readiness

Given an explicitly numbered Project with SPLICE's lanes and required fields but no Board grouped by Status,
When installation checks that selection,
Then it refuses without changing the Project and explains that omitting the number creates a ready new Project, rather than promising later Board maintenance.

## Contract intake readiness
Status: implemented

### INSTALL-INTAKE-1: Unboarded contracts

WHEN doctor can read the configured Project and open issues, doctor SHALL report a failing `contract-intake` check listing every open valid contract without a delivery Project item and its `assistant intake --issue N` recovery command.

#### Scenario: contract outside the board

Given a configured Project and an open valid contract without an item,
When doctor checks contract intake,
Then its check fails, names that issue and its intake command, and changes no issue or lane.

#### Scenario: every contract on the board

Given no open valid contract is missing a Project item,
When doctor checks contract intake,
Then its `contract-intake` check passes.

#### Scenario: unreadable issues

Given open issues cannot be read,
When doctor checks contract intake,
Then the check fails explicitly as unreadable rather than reporting no missing contracts.

## Doctor
Status: implemented

Doctor prints one JSON line per check and is the readiness report the Factory Assistant reads.

### INSTALL-DOCTOR-1: The readiness report

WHEN doctor runs, doctor SHALL print one JSON line per check with its name, `ok` and a detail naming the fix, exit 1 when any check fails, and write nothing except this clone's post-checkout hook.

#### Scenario: one failing check

Given a repository where only the labels are missing,
When doctor runs,
Then the labels line has `ok` false and names the missing labels, every other check line has `ok` true, and doctor exits 1.

### INSTALL-DOCTOR-2: Not installed yet

IF the repository has no `.splice/config.json`, THEN doctor SHALL report only that SPLICE is not installed, naming `/splice-init`, and whether `gh` is authenticated.

#### Scenario: new repository

Given a repository without `.splice/config.json`,
When doctor runs,
Then it reports `installed` failing with `/splice-init` as the fix, and `gh-auth`.

### INSTALL-DOCTOR-4: workflow-calls

WHEN doctor runs in a checkout keeping the default branch's pin, doctor SHALL fail `workflow-calls` when any call of SPLICE's reusable workflows names a repository or a tag instead of the installed `./.github/workflows/splice-<name>.yml`, or no workflow calls them.

#### Scenario: one remote call

Given one workflow still calling `agdelarue/splice/.github/workflows/splice-scope.yml@v2.2.0`,
When doctor runs,
Then `workflow-calls` fails, naming that call and `splice.py upgrade <pin> --apply`, which makes it local.

### INSTALL-DOCTOR-5: workflow-runners

WHEN doctor runs, doctor SHALL fail `workflow-runners` when a call of SPLICE's reusable workflows does not pass the configured `ci.runsOn` as its runner, or `ci.runsOn` is neither a label nor a list of labels.

#### Scenario: self-hosted runners

Given `ci.runsOn` set to `["self-hosted", "linux"]` and a SPLICE call running on `ubuntu-latest`,
When doctor runs,
Then `workflow-runners` fails, naming the workflow and job.

### INSTALL-DOCTOR-6: legacy-layout

WHEN doctor runs, doctor SHALL fail `legacy-layout` while a file of an earlier SPLICE layout (`.github/splice/`, the managed block in `.github/copilot-instructions.md`, the earlier contract form, the plugin recommendation) or a workflow running SPLICE code copied into the repository remains.

#### Scenario: leftover folder

Given a repository still holding `.github/splice/scripts/`,
When doctor runs,
Then `legacy-layout` fails, naming the folder and `splice.py upgrade <pin> --apply`, which migrates it.

### INSTALL-DOCTOR-7: SPLICE workflow compatibility

WHEN doctor runs, doctor SHALL fail `pr-workflow` when the PR workflow lacks SPLICE's scope job, a gate job passing `toJSON(needs)` that `ci.gateJob` names, the run name the queue step validates or the `suites` input, and fail `preview-release-workflow` when the full-run workflow lacks its select job with `actions: write` or its preview tag job.

#### Scenario: renamed gate job

Given a PR workflow whose gate job is renamed while `ci.gateJob` still names the old check,
When doctor runs,
Then `pr-workflow` fails, naming `ci.gateJob` and the check name it should hold.

#### Scenario: select without write permission

Given a full-run workflow whose select job lacks `actions: write`,
When doctor runs,
Then `preview-release-workflow` fails, naming that permission.

### INSTALL-DOCTOR-8: test-plan

WHEN doctor runs, doctor SHALL fail `test-plan` when `ci.suites` is missing, invalid or incomplete, naming each gap, and pass listing the suites of each stage.

#### Scenario: no test plan

Given a configuration without `ci.suites`,
When doctor runs,
Then `test-plan` fails, stating that `ci.suites` is missing and that `splice.py plan --propose` drafts one.

#### Scenario: gate job outside the plan

Given a gate that needs a `lint` job no suite lists,
When doctor runs,
Then `test-plan` fails, naming `lint` as a gate job in no suite.

### INSTALL-DOCTOR-9: cleanup

WHEN doctor runs, doctor SHALL fail `cleanup` when `cleanup.command` is set but is not a command or its program does not exist, and pass when no cleanup command is set.

#### Scenario: missing teardown tool

Given `"cleanup": {"command": "tools/teardown-issue-stack"}` and no such file,
When doctor runs,
Then `cleanup` fails, naming the missing program.

### INSTALL-DOCTOR-10: trusted-authors

WHEN doctor runs, doctor SHALL fail `trusted-authors` when `delivery.trustedAuthors` is empty.

#### Scenario: no trusted login

Given a configuration whose `delivery.trustedAuthors` is empty,
When doctor runs,
Then `trusted-authors` fails, asking for the `gh` logins that run the lifecycle commands.

### INSTALL-DOCTOR-11: tiers

WHEN doctor runs, doctor SHALL fail `tiers` when execution profiles are configured without a `critical` tier after resolving legacy aliases, and pass with the default tiers when none are configured.

#### Scenario: no critical tier

Given execution profiles configuring only routine and standard,
When doctor runs,
Then `tiers` fails, stating that every `hitl-` contract is Tier critical.

#### Scenario: legacy high tier

Given execution profiles with an existing high tier and stored effort,
When doctor runs,
Then high resolves to critical, stored effort is ignored, and neither an absent literal critical key nor effort fails the tiers check.

#### Scenario: no execution profiles

Given a repository without execution profiles,
When doctor runs,
Then tiers passes with routine, standard and critical and their default ranges.

### INSTALL-DOCTOR-12: splice-files

WHEN doctor runs in a checkout keeping the default branch's pin, doctor SHALL fail `splice-files` unless the checkout's SPLICE-owned files equal, byte for byte, those of the default branch, without reaching SPLICE's repository, naming each missing, differing and stale file.

#### Scenario: local edit

Given a SPLICE skill with a line added by hand,
When doctor runs,
Then `splice-files` fails, naming that file as differing and `splice.py upgrade <pin> --apply` as the fix that restores it.

### INSTALL-DOCTOR-13: Seeded pieces

WHEN doctor runs, doctor SHALL fail `dependency-upkeep` when the dependency dashboard workflow or its settings are missing, and `specs` when a spec index or the PR workflow's Spec check job is missing.

#### Scenario: Spec check job removed

Given a PR workflow without the job calling SPLICE's spec check,
When doctor runs,
Then `specs` fails, naming the missing Spec check job.

### INSTALL-DOCTOR-14: project and labels

WHEN doctor runs, doctor SHALL fail `project` when no Project with its Status field and exactly the six current lane options is recorded and observed or that Project has no board view grouped by Status, and `labels` when a process label is missing from the repository.

#### Scenario: deleted label

Given a repository whose `agent-ready` label was deleted,
When doctor runs,
Then `labels` fails, naming `agent-ready`.

#### Scenario: earlier names on the board

Given a configured Project whose Status options include an earlier lane name instead of its current name,
When doctor inspects the Project,
Then `project` fails naming the differing lane and the explicit upgrade migration, without treating it as an alias or changing the board.

#### Scenario: board missing

Given a configured Project with its Status field but no board view using Status as columns,
When doctor runs,
Then `project` fails with "no Board view grouped by Status" and names `github-setup project` as the previewed fix.

### INSTALL-DOCTOR-15: gh-auth

WHEN doctor runs, doctor SHALL fail `gh-auth` when the GitHub CLI is not authenticated, and then skip the checks that read GitHub (labels, required check and usage fields).

#### Scenario: logged out

Given a clone where `gh auth status` fails,
When doctor runs,
Then `gh-auth` fails with `gh auth login` as the fix and no labels line is printed.

### INSTALL-DOCTOR-16: usage-fields

WHEN doctor runs with `gh` authenticated, doctor SHALL fail `usage-fields` when the Project lacks a usage field, or has one of another type or without the needed options, naming each problem and the setup command that creates missing fields.

#### Scenario: field missing

Given a Project without the Agent-min field,
When doctor runs,
Then `usage-fields` fails, naming Agent-min as missing.

### INSTALL-DOCTOR-17: platform

WHEN doctor runs, doctor SHALL fail `platform` on any platform other than Linux, macOS or WSL2.

#### Scenario: supported workstation

Given a macOS workstation,
When doctor runs,
Then `platform` passes as supported.

### INSTALL-DOCTOR-18: Installation finishes only when ready

WHEN step 4.2 runs doctor, the installer SHALL show every readiness check until all checks pass, stopping on a failure with its fix and resumable rerun rather than emitting a `finalize-setup` handoff.

#### Scenario: just installed

Given the setup PR merged, the default branch was pulled and the ruleset step completed,
When doctor finds a failing check at 4.2,
Then that numbered step shows the failing check and fix and installation stops there without handing work to a Lead.

#### Scenario: finished

Given all doctor checks pass,
When step 4.2 completes,
Then every check has been shown and installation proceeds to 4.3 without a `finalize-setup` line.

### INSTALL-DOCTOR-19: Identify the delivery Project

WHEN doctor reports on a configured delivery Project, it SHALL identify that Project by name, number and URL.

#### Scenario: configured SPLICE Project identified

Given the configuration records a newly created SPLICE Project or a SPLICE-shaped reinstall Project,
When doctor runs,
Then its `project` detail identifies the Project by name, number and URL.

## Doctor's pin checks
Status: implemented

### INSTALL-DOCTOR-3: version-pin

WHEN doctor runs, doctor SHALL fail `version-pin` when this checkout's SPLICE differs from the pin on the default branch or, in a checkout keeping that pin, when the configuration lacks a release or preview release `spliceVersion` or a 40-hex `spliceCommit`.

#### Scenario: preview release pin

Given a checkout keeping `origin/main`'s pin `2.3.0-preview.2` with that preview release's commit and SPLICE-owned files,
When doctor runs,
Then `version-pin` passes.

#### Scenario: checkout behind the default branch

Given a checkout holding SPLICE 2.2.0 while `origin/main` pins 2.3.0,
When doctor runs,
Then `version-pin` fails, telling the human to pull `main` and start a new chat.

#### Scenario: pin without its commit

Given a configuration pinning 2.3.0 without `spliceCommit`,
When doctor runs,
Then `version-pin` fails, naming `splice.py upgrade 2.3.0` as the fix.

### INSTALL-DOCTOR-20: upgrade-release

WHEN doctor runs in a checkout whose pin differs from the default branch's, doctor SHALL decide its SPLICE-owned files, pin and workflow calls in one `upgrade-release` check with the target release's own checks, as fetched and verified by the upgrade Lead's `lead proof` or `lead queue`, failing it with `lead proof` as the fix when that release has not been verified yet, and without fetching anything.

#### Scenario: a release that changes a doctor check

Given an upgrade worktree from a default branch pinning 2.2.0, whose doctor has a check 2.3.0 replaces, after its Lead's `lead proof` verified 2.3.0,
When doctor runs there,
Then `upgrade-release` reports 2.3.0's own checks passing, 2.2.0's replaced check is not run, and only `version-pin` fails until the upgrade merges.

#### Scenario: before the upgrade's proof

Given an upgrade worktree after `splice.py upgrade 2.3.0 --apply` and before any `lead proof`,
When doctor runs there,
Then `upgrade-release` fails, naming `lead proof`, and doctor reaches nothing outside the repository.

## Per-clone hook
Status: implemented

Doctor keeps a post-checkout hook in each clone that starts the cleanup sweep whenever a Lead's worktree is
created. It is never committed.

### INSTALL-HOOK-1: Doctor writes and refreshes the hook

WHEN doctor runs, doctor SHALL write this clone's `post-checkout` hook, which resolves the primary checkout's `.github/skills/splice-cli/scripts/splice.py` when it runs, rewriting an older SPLICE hook, and report `git-hook` as written, refreshed or current, subject to preserving existing chained files.

#### Scenario: hook from an earlier SPLICE

Given a SPLICE hook written by an earlier version that embedded a plugin path,
When doctor runs,
Then the hook resolves the primary checkout's `splice.py` at run time and `git-hook` reports refreshed.

### INSTALL-HOOK-2: An existing hook is chained

IF the clone already has a post-checkout hook SPLICE did not write, THEN doctor SHALL preserve it as `post-checkout.pre-splice`, which the SPLICE hook runs first, and fail `git-hook` without changing either file when both names already exist.

#### Scenario: project hook

Given a clone with its own post-checkout hook that does not sweep worktrees,
When doctor runs,
Then that hook is `post-checkout.pre-splice`, still runs on every checkout, and its exit status is the hook's.

#### Scenario: project hook chains its own legacy hook

Given a project post-checkout launcher whose script runs `post-checkout.legacy` next to its own path,
When doctor installs the SPLICE hook and Git creates a worktree,
Then the project hook runs exactly once and worktree creation finishes.

#### Scenario: both exist

Given a clone with a foreign `post-checkout` that does not sweep worktrees and a `post-checkout.pre-splice`,
When doctor runs,
Then `git-hook` fails with the file collision and a fix that preserves both hooks, rather than overwriting either or asking a replace-or-keep question.

### INSTALL-HOOK-6: Doctor repairs the earlier chain name

IF the clone has a SPLICE post-checkout hook and `post-checkout.legacy` but no `post-checkout.pre-splice`, THEN doctor SHALL rename `post-checkout.legacy` to `post-checkout.pre-splice` and report `git-hook` as refreshed.

#### Scenario: earlier chain repaired

Given a clone with a SPLICE post-checkout hook and an executable `post-checkout.legacy` but no `post-checkout.pre-splice`,
When doctor runs,
Then the project hook becomes `post-checkout.pre-splice` with its contents and permissions preserved, SPLICE runs it and preserves its exit status, and `git-hook` reports refreshed.

#### Scenario: both chained names already exist

Given a clone with a current SPLICE post-checkout hook and both `post-checkout.legacy` and `post-checkout.pre-splice`,
When doctor runs,
Then both chained files remain unchanged.

### INSTALL-HOOK-7: A chained hook cannot re-enter the chain

WHILE the SPLICE hook is running its chained project hook, the SPLICE hook SHALL use an environment re-entry guard to prevent a nested invocation from starting another chain.

#### Scenario: project hook invokes SPLICE again

Given a chained project hook that invokes `post-checkout` next to its own path,
When the SPLICE hook runs,
Then the project hook runs once, the nested SPLICE hook returns without chaining, and the outer hook preserves the project hook's exit status.

### INSTALL-HOOK-3: Only worktree creation starts a sweep

IF a checkout in the clone is not the creation of a linked worktree, THEN the hook SHALL start no sweep, returning the chained hook's exit status.

#### Scenario: ordinary branch switch

Given a clone with the hook,
When the human switches branches in the primary checkout,
Then no sweep starts and the checkout's result is unchanged.

#### Scenario: worktree created

Given a clone with the hook,
When the Assistant's dispatch creates a Lead worktree,
Then a sweep starts in the background, as the delivery lifecycle describes, without delaying the dispatch.

### INSTALL-HOOK-4: A competing cleanup hook is kept and chained

IF an existing post-checkout hook SPLICE did not write already sweeps worktrees, THEN doctor and setup SHALL show the overlap and apply preserving chaining as the default without a replace-or-chain question.

#### Scenario: existing cleanup discovered

Given a clone with a project post-checkout hook that already sweeps worktrees,
When doctor or setup inspects the clone,
Then it identifies the existing sweep and the preserving chaining default, and doctor chains it without asking a question.

### INSTALL-HOOK-5: Cleanup-hook preservation is visible

WHEN an existing worktree-sweeping hook is chained, doctor SHALL report the preserved hook's location and how it is chained, without removing or overwriting another hook.

#### Scenario: existing sweep preserved

Given a foreign post-checkout hook that sweeps worktrees and no chained file collision,
When doctor runs at 4.2,
Then the step reports the preserved hook at `post-checkout.pre-splice` and that it runs before SPLICE's hook.

#### Scenario: an existing legacy hook is preserved

Given a foreign worktree-sweeping post-checkout hook and an existing `post-checkout.legacy`,
When doctor installs the chaining wrapper,
Then the original hook's contents and permissions and the legacy file are preserved, and any unsafe file collision fails with its fix.

## Adopting a repository with an existing delivery process
Status: implemented

### INSTALL-ADOPT-10: Inventory competing delivery assets

WHEN doctor or setup inspects a repository, it SHALL inventory competing lifecycle CLIs, process skills and agents, additional contract forms, delivery configuration folders, existing post-checkout cleanup hooks and instructions overlapping `.github/instructions/splice.instructions.md`.

#### Scenario: another delivery process is present

Given a repository with another lifecycle CLI, process skills and agents, `.github/ISSUE_TEMPLATE/contract.yml` beside `splice-contract.yml`, another delivery configuration folder, a post-checkout cleanup hook and overlapping instructions,
When doctor or setup runs,
Then the inventory identifies each of those competing assets by its location and overlapping delivery responsibility.

#### Scenario: unrelated project assets

Given project skills, agents, configuration and instructions that do not overlap SPLICE's delivery process,
When doctor or setup inventories competing assets,
Then those unrelated assets are not reported as competing delivery assets.

### INSTALL-ADOPT-11: Preserve competing delivery assets

WHEN doctor or setup reports a competing delivery asset, it SHALL show the overlap and the preserving default, keeping the asset alongside SPLICE without removal or an integration question, and chaining a cleanup hook as specified above.

#### Scenario: a second contract form and overlapping instructions

Given a project-owned contract form beside `splice-contract.yml` and instructions overlapping `splice.instructions.md`,
When doctor or setup reports them,
Then each is shown as kept with its overlapping responsibility and the preserving default rather than removed or presented as a replace-or-keep question.

#### Scenario: competing cleanup

Given a project post-checkout hook that already sweeps worktrees,
When doctor or setup reports it,
Then the guidance shows the existing cleanup and its preserving chain as `post-checkout.pre-splice`, without asking the human to choose replacement or chaining.

## Adopting a repository with existing CI
Status: implemented

The repository's own CI jobs keep running; the installer wires them under SPLICE's scope and gate in step 2.2,
and doctor checks the wiring in step 4.2.

### INSTALL-ADOPT-1: gate-needs

WHEN doctor runs, doctor SHALL fail `gate-needs` when a job of a test plan suite is missing from the gate job's `needs` or from the PR workflow.

#### Scenario: unwired job

Given a suite listing job `unit` and a gate whose `needs` omit it,
When doctor runs,
Then `gate-needs` fails, naming `unit` and stating that the gate refuses every run.

### INSTALL-ADOPT-2: scope-control

WHEN doctor runs, doctor SHALL fail `scope-control` when a suite job does not need the scope job, its `if:` does not test one of its suites in the scope's selected suites (unless the suite declares it `skippable` or `exemptWhenTargeted`), or it tests a suite name the plan does not define.

#### Scenario: job runs on every PR

Given a suite job `unit` that needs scope but has no `if:` condition,
When doctor runs,
Then `scope-control` fails, stating that `unit` runs on every PR and showing the condition to add.

#### Scenario: misspelled suite

Given a job whose `if:` tests a suite name absent from `ci.suites`,
When doctor runs,
Then `scope-control` fails, stating that the job never runs.

### INSTALL-ADOPT-3: candidate-checkout

WHEN doctor runs, doctor SHALL fail `candidate-checkout` when a project suite job checks out the event's commit instead of `${{ inputs.ref || github.sha }}` or the scope's candidate, or calls a project reusable workflow without passing it.

#### Scenario: default checkout

Given a suite job using `actions/checkout` without a `ref`,
When doctor runs,
Then `candidate-checkout` fails, stating that full runs would not test the commit they tag.

### INSTALL-ADOPT-4: plan-references

WHEN doctor runs, doctor SHALL fail `plan-references` when a suite's `skippable` or `exemptWhenTargeted` names a job missing from the PR workflow, or the program of `ci.scopeCommand` does not exist.

#### Scenario: renamed job

Given a suite declaring `skippable: ["e2e-old"]` while the workflow names the job `e2e`,
When doctor runs,
Then `plan-references` fails, naming `e2e-old`.

### INSTALL-ADOPT-5: required-check

WHEN doctor runs with `gh` authenticated, doctor SHALL fail `required-check` unless the default branch's rulesets and classic protection together require exactly `ci.gateJob`, except that GitHub's explicit plan-limit 403 produces a non-blocking warning (`ok: true`, `warning: true`) naming the plan cause, the remedies (upgrade the plan or make the repository public) and the absence of GitHub gate enforcement, leaving only SPLICE's queue enforcing the gate.

#### Scenario: old required check

Given a ruleset requiring both `gate / CI gate` and an old `build` check,
When doctor runs,
Then `required-check` fails, stating that the extra check blocks every PR and that `github-setup ruleset` previews the fix.

#### Scenario: gate not required

Given a default branch with no required checks,
When doctor runs,
Then `required-check` fails, stating that merges are unprotected.

#### Scenario: private repository on an unsupported plan

Given GitHub answers the rules read with HTTP 403 asking to upgrade to GitHub Pro or make the repository public,
When doctor runs,
Then `required-check` is a passing warning naming the plan limitation, remedies and lack of GitHub enforcement, without a setup handoff.

#### Scenario: other unreadable rules

Given the rules read fails for authentication, access or another cause rather than the explicit plan limitation,
When doctor runs,
Then `required-check` still fails with guidance to check authentication and repository access.

### INSTALL-ADOPT-6: An existing ruleset is updated, never duplicated

WHEN `github-setup ruleset` finds a repository ruleset requiring status checks, the system SHALL update that ruleset so its required checks are exactly the gate, add SPLICE's missing rules and keep its other rules and bypass list, instead of adding a second ruleset.

#### Scenario: adopting a ruleset

Given a repository ruleset requiring `build` and `lint`,
When `github-setup ruleset --apply` runs on the human's go,
Then that ruleset requires only `gate / CI gate`, its other rules remain, and no other ruleset is created.

### INSTALL-ADOPT-7: Rules SPLICE cannot change are reported

IF an organization ruleset or classic branch protection requires checks other than the gate, THEN `github-setup ruleset` SHALL report them for their owners to change and never modify them.

#### Scenario: organization ruleset

Given an organization ruleset requiring `security-scan` on the default branch,
When `github-setup ruleset` runs,
Then the output reports that ruleset with a note to ask an organization admin, and it is unchanged.

### INSTALL-ADOPT-8: SPLICE's own ruleset

WHERE the plan supports rulesets and no repository ruleset requires status checks, `github-setup ruleset` SHALL create or update one ruleset on the default branch that requires a pull request, squash merges, exactly the gate check on an up-to-date branch, and blocks deletion and force pushes.

#### Scenario: unprotected repository

Given a repository without rulesets whose default branch holds the gate workflow,
When `github-setup ruleset --apply` runs,
Then the default branch requires a pull request, squash merges and `gate / CI gate`, and refuses force pushes.

### INSTALL-ADOPT-12: Ruleset setup on an unsupported plan

IF GitHub answers the rules read with its explicit plan-limit HTTP 403, THEN `github-setup ruleset` SHALL finish successfully without changing GitHub settings and print a warning naming the plan limitation, the remedies (upgrade the plan or make the repository public) and the lack of GitHub gate enforcement, leaving only SPLICE's queue enforcing the gate.

#### Scenario: preview on an unsupported plan

Given the gate workflow is on the default branch and GitHub's rules read returns the plan-limit 403,
When `github-setup ruleset` runs,
Then it reports the warning and changes nothing instead of failing setup.

#### Scenario: apply on an unsupported plan

Given the gate workflow is on the default branch and GitHub's rules read returns the plan-limit 403,
When `github-setup ruleset --apply` runs,
Then it reports the same warning and changes nothing instead of attempting a ruleset write.

### INSTALL-ADOPT-9: The adoption procedure

WHEN a repository with existing CI is installed, the installer SHALL integrate its existing workflows and jobs into the setup PR at step 2.2 by inventorying them, drafting the test plan with `splice.py plan --propose`, wiring each job under scope and the gate, preserving the existing runner in `ci.runsOn` and reviewing `splice.py plan --explain`, without a separate setup contract.

#### Scenario: repository with three CI jobs

Given a repository whose existing workflow runs lint, unit and e2e jobs,
When `/splice-init` reaches step 2.2,
Then it inventories the three jobs, prepares suites for them, wires them into the PR workflow and shows which suites sample paths select; steps 3.1 through 3.4 check, merge and pull that setup PR before step 4.1 requires the gate.

## Teammates and version skew
Status: implemented

A repository runs one SPLICE: the one its default branch pins. SPLICE comes with each checkout, so teammates need
nothing but the repository, and a checkout that is behind the default branch is refused until pulled.

### INSTALL-TEAM-1: Teammates need only the repository

WHEN a collaborator clones or pulls a repository with SPLICE installed, the system SHALL provide the Factory Assistant agent, the role skills and `splice.py` from the checkout itself, with no plugin to install and no plugin recommendation seeded.

#### Scenario: teammate opens the repository

Given a repository with SPLICE installed,
When a collaborator without the SPLICE plugin opens it in VS Code or the Copilot CLI,
Then the SPLICE Factory Assistant agent and the `splice-*` skills are available from the repository.

### INSTALL-TEAM-3: A checkout behind the default branch is refused

IF a command runs from a checkout whose SPLICE is older than the pin on the default branch, THEN the system SHALL refuse, lifecycle commands with `version-skew`, telling the human to pull the default branch and start a new chat.

#### Scenario: teammate behind

Given `origin/main` pins 2.3.0 and a teammate's checkout still holds SPLICE 2.2.0,
When their Assistant runs `status` on an issue,
Then the command refuses with `version-skew`: this checkout has SPLICE 2.2.0 but main pins 2.3.0, pull main and start a new chat.

### INSTALL-TEAM-4: The Assistant relays the skew

WHEN a command refuses with `version-skew`, the Factory Assistant's instructions SHALL require it to tell the human to pull the default branch and start a new chat, and never to work around the skew.

#### Scenario: skew in the main checkout

Given a `version-skew` refusal naming main's pin 2.3.0,
When the Assistant reads it,
Then it tells the human to pull main and start a new chat, so the instructions and the code are 2.3.0's, and runs no other lifecycle command meanwhile.

## Guided repository upgrade
Status: implemented

### UPGRADE-GUIDE-1: Pinned entry

The pinned release SHALL expose `/splice-upgrade [version]` as a user-invocable project skill routing to the existing [Factory Assistant](factory-assistant.md) whole-release contract, never requiring the installer.

#### Scenario: first adoption

Given an earlier installed release without this command,
When the person asks its Assistant to adopt a supporting release,
Then the existing upgrade route suffices and the new command becomes discoverable only with the new pin.

#### Scenario: repeat request

Given an outstanding upgrade proposal,
When the same request arrives through the skill,
Then it shows the existing proposal rather than opening another issue or PR.

### UPGRADE-GUIDE-2: Resolve before proceeding

WHEN invoked, the guide SHALL compare the current pin with the explicit target or eligible stable releases reported by [Dependency upkeep](dependency-upkeep.md), requiring a definite human choice before proposing a move.

#### Scenario: no move

Given no newer eligible release, unavailable listing, an invalid target or the current pin requested,
When reviewing options,
Then the guide explains which applies and leaves the pin and backlog unchanged, without selecting a preview or downgrade.

#### Scenario: explicit preview or rollback

Given an explicitly requested supported preview or earlier release,
When the guide identifies the direction and exact target,
Then it offers that target alone for normal review, never interpreting a version argument as approval.

### UPGRADE-GUIDE-3: Existing gates

WHEN proceeding with a proposal, the Assistant SHALL use the existing validated upgrade card, release disclosures, exact approval and explicit go for idle-only dispatch.

#### Scenario: busy or changed

Given informed approval and go in one reply but another reservation still active,
When the target or revision changes before idle,
Then no dispatch occurs and the revised proposal needs fresh review and authorization.

#### Scenario: missing notes or declined move

Given unreadable intervening notes,
When the Assistant presents the card,
Then it discloses the gap without blocking filing or waiving adaptation proof; cancellation or refusal grants no start.

### UPGRADE-GUIDE-4: Required adaptations only

WHEN reviewing a move in either direction, the guide SHALL account for documented interface changes across every intervening release, asking only for necessary migration choices and separating optional retuning.

#### Scenario: skipped versions

Given a configuration rename and workflow change affecting custom jobs, code, tests and specs across two releases,
When planning the migration,
Then all affected references and required choices are shown, preserving job behavior and shared model and range choices except for explicitly reviewed required changes.

#### Scenario: profiles absent

Given a repository without profiles moving to a release with the selection guide,
When no migration requires a choice,
Then profiles stay off without a tuning question; optional configuration is separate.

### UPGRADE-GUIDE-5: Isolated application

The guided upgrade SHALL use only the upgrade Lead's verified target preview and matching application through one ordinary queued PR and the existing completion and successor handoff.

#### Scenario: rollback without personal migration

Given a verified earlier target with different supported preferences,
When the approved rollback completes,
Then repeat preview is clean, the outgoing Assistant completes the handoff to the pinned Assistant, and no plugin, personal file or other repository changes.

#### Scenario: preview changed

Given a changed target commit or migration diff after preview,
When application is attempted,
Then stale application stops before writes and no unverified checkout is handed off.

## Upgrade Project usage fields
Status: implemented

### INSTALL-USAGE-1: Target-owned additions

WHEN an upgrade previews the configured delivery Project, the system SHALL preview only missing usage fields required by the verified target release, with their types and options, without shared writes.

#### Scenario: eight missing fields

Given a Project with the seven earlier usage fields and a verified target requiring fifteen,
When the upgrade previews,
Then exactly the eight missing fields and their target types and options are proposed without Project or checkout writes.

#### Scenario: different target and rollback

Given a different target requiring a new usage field or a rollback requiring fewer fields,
When the upgrade previews,
Then the target's own requirements determine additions and no existing field, option, value or unrelated setting is removed or replaced.

### INSTALL-USAGE-2: Approved additive application

WHEN the matching upgrade preview is approved and applied, the system SHALL add its missing usage fields with target types and options while preserving existing Project fields, options, values and unrelated settings.

#### Scenario: approved additions

Given an approved preview of eight missing fields,
When the upgrade applies and reads back the Project,
Then the target usage field check passes and a repeat preview proposes no additions.

#### Scenario: rollback preserves fields

Given an approved rollback requiring fewer fields,
When the upgrade applies,
Then existing fields, options and values survive unchanged.

### INSTALL-USAGE-3: Unverified state refuses writes

IF approval is missing, the Project field preview is stale, required fields are incompatible or state is unreadable, THEN the upgrade SHALL refuse application before checkout or Project writes.

#### Scenario: unapproved or changed Project

Given no approved preview or changed Project identity or existing fields,
When application is attempted,
Then no checkout or Project writes occur and the refusal identifies the approval or state to restore.

#### Scenario: incompatible or unavailable fields

Given a required field with an incompatible type or options, or unreadable Project state,
When the upgrade runs,
Then it reports the incompatibility or unavailable state without claiming success or changing the Project.

### INSTALL-USAGE-4: Recoverable partial additions

IF a field creation or readback fails, THEN the upgrade SHALL report incomplete application with recovery guidance that preserves completed additions without duplicating them.

#### Scenario: partial failure

Given one field added and the next creation fails,
When the failure is resolved and application resumes from unchanged approval,
Then the remaining fields are added once and verified without duplicating the completed field.

#### Scenario: incorrect readback

Given a created field whose readback has the wrong type,
When application verifies it,
Then application reports incomplete state and refuses further application until compatible state and approval are restored.

## Upgrades
Status: implemented

An upgrade is a contract like any change. Renovate's Dependency Dashboard lists a new SPLICE release; the Assistant
files the upgrade contract from its fixed template on the human's request, and the human's go dispatches it when
nothing else is in progress ([Delivery lifecycle](lifecycle.md)).

### INSTALL-UPGRADE-1: An upgrade is a contract

WHEN the Dependency Dashboard lists a new SPLICE release and the human asks for it, the Factory Assistant's instructions SHALL require it to file an upgrade contract from its fixed template, labelled `splice-upgrade`, so its dispatch waits until no other issue is Working, Input needed or Merging.

#### Scenario: new release listed

Given a repository pinning 2.2.0 and a Dependency Dashboard listing SPLICE 2.3.0,
When the human asks the Assistant to upgrade,
Then the Assistant files the SPLICE upgrade contract to 2.3.0 with the `splice-upgrade` label for approval.

### INSTALL-UPGRADE-2: Only upgrade runs another release

WHEN `splice.py upgrade <version>` runs, it SHALL fetch that release by its tag, verify that the tag's commit holds that version and run that release's `install` on the checkout, previewing unless `--apply` is given, while every other command keeps running the default branch's SPLICE.

#### Scenario: upgrade Lead

Given an upgrade Lead's worktree from a default branch pinning 2.2.0,
When the Lead runs `splice.py upgrade 2.3.0 --apply`,
Then SPLICE 2.3.0's install writes its files, reusable workflows included, pin and commit into the worktree, and the Lead's later `lead` commands still run SPLICE 2.2.0 from the default branch.

### INSTALL-UPGRADE-3: Rollback is an upgrade

WHEN the human wants an earlier SPLICE back, the system SHALL roll back through another upgrade contract whose `splice.py upgrade` names the earlier release, which may move the pin back.

#### Scenario: rolling back

Given a repository pinning 2.3.0,
When an upgrade contract to 2.2.0 runs `splice.py upgrade 2.2.0 --apply`,
Then the SPLICE-owned files, reusable workflows included, pin and commit are 2.2.0's.

### INSTALL-UPGRADE-10: Remote calls are rewritten to local calls

WHEN an upgrade applies to a repository whose thin workflows call SPLICE's reusable workflows remotely, at SPLICE's repository and a version tag, the system SHALL rewrite each such call to the installed `./.github/workflows/splice-<name>.yml`, previewed, preserving the project's own jobs and settings.

#### Scenario: upgrade from a release with remote calls

Given a repository whose `pr-merge.yml` calls `agdelarue/splice/.github/workflows/splice-gate.yml@v0.32.0` beside its own suite jobs, runner and permissions,
When its upgrade to a release with installed reusable workflows applies,
Then the gate call reads `./.github/workflows/splice-gate.yml`, its own jobs, runner and permissions are unchanged, and no `uses:` names SPLICE's repository or a version tag.

## Primary checkout at upgrade completion
Status: implemented

This explicit completion action is distinct from ordinary commands, startup doctor and teammate recovery under
[Installation and doctor](#teammates-and-version-skew). It grants no new migration permissions.

### INSTALL-COMPLETE-1: Advance only a safe primary checkout

WHEN completing a merged SPLICE upgrade, the system SHALL automatically fast-forward the primary checkout to the remote default branch only if it is clean, on that branch and strictly behind it, without a merge or rewrite.

#### Scenario: clean checkout behind

Given the upgrade merged and the clean primary checkout is on the default branch strictly behind its remote,
When explicit upgrade completion runs,
Then it fast-forwards that checkout to the remote default branch without requiring the human to pull.

### INSTALL-COMPLETE-2: Preserve unsafe checkout state

IF the primary checkout cannot meet the upgrade-completion fast-forward conditions, THEN the system SHALL leave its local work untouched.

#### Scenario: unsafe checkout

Given the primary checkout is dirty, on another branch, detached, ahead or diverged,
When upgrade completion considers updating it,
Then its files and local history remain untouched without stashing, switching branches, merging, resetting or rewriting.

#### Scenario: already current

Given the primary checkout already equals the remote default branch,
When upgrade completion runs,
Then no checkout update is performed.

### INSTALL-COMPLETE-3: Report update or recovery

WHEN upgrade completion considers the primary checkout, the system SHALL report whether it advanced, was already current or was left untouched, explaining the required manual recovery when unsafe.

#### Scenario: local work prevents update

Given local changes prevent a safe fast-forward,
When completion reports its outcome,
Then it identifies the unsafe condition and explains how the human can preserve the local work, update the default branch and start the new Factory Assistant, without claiming the checkout was updated.

#### Scenario: checkout advanced

Given the clean primary checkout was fast-forwarded during completion,
When completion reports its outcome,
Then it explicitly reports that update.

## Project integration specs during an upgrade

The project-integration obligation and fixed upgrade template criteria are owned by
[Dependency upkeep](dependency-upkeep.md#splice-upgrade-integration-points).

## Verifying an upgrade
Status: implemented

### INSTALL-UPGRADE-11: An upgrade is verified against its release

WHEN the upgrade Lead proves or queues a change moving the pin, the system SHALL verify its SPLICE-owned files against the release it pins, fetched from SPLICE's repository, refusing any difference.

#### Scenario: upgrade with a hand edit

Given an upgrade worktree that also edits a SPLICE skill by hand,
When its Lead runs `lead proof`,
Then it is refused, naming that skill as differing from the release, and nothing can be queued or merged.

### INSTALL-UPGRADE-13: An upgrade is judged by its own release

WHILE a change moving the pin is not merged, the system SHALL decide whether its SPLICE-owned files, pin and workflow calls are correct only with the target release's own checks, fetched by the upgrade Lead's `lead proof` and `lead queue` at the release's tag and verified against its commit, never with the rules built into the running release or the copy the change installs.

#### Scenario: a release that owns a new path

Given a repository pinning 2.2.0, which owns no `.github/workflows/splice-*.yml`, and an upgrade to 2.3.0, which installs them,
When its Lead runs `lead proof`,
Then 2.3.0's own checks judge those files and the upgrade is proven, without 2.2.0's owned paths refusing it.

#### Scenario: a release that changes the pin format

Given a repository pinning 2.2.0, whose own checks accept only `<major>.<minor>.<patch>`, and an upgrade to a release pinned as `2.3.0-preview.1`,
When its Lead runs its lifecycle commands, `lead proof` included,
Then none of them refuses on the pin's form, and that release's own checks decide whether the pin is correct.

#### Scenario: the change edits the check it would be judged by

Given an upgrade worktree to 2.3.0 whose installed SPLICE code was then edited so its check of SPLICE's files always passes,
When its Lead runs `lead proof`,
Then 2.3.0 as fetched and verified runs the check, and the upgrade is refused, naming the edited file.

### INSTALL-UPGRADE-12: Only the verified upgrade merges

WHEN the queue's merge checks see a change moving the pin, the system SHALL merge only the exact head its Lead's proof verified, fetching nothing.

#### Scenario: edit pushed after the verification

Given an upgrade pull request whose head gained a commit editing a SPLICE skill after its Lead's proof,
When the queue's merge checks run,
Then it is refused as not covered by proof, and nothing merges.

#### Scenario: a proven upgrade to a release that owns a new path

Given a repository pinning 2.2.0 and an upgrade to 2.3.0, which installs `.github/workflows/splice-*.yml` that 2.2.0 does not own, whose proof covers its head,
When the queue's merge checks run,
Then 2.2.0's rules about its own files do not refuse it, and it merges once its other checks pass.

## Upgrading to a preview release
Status: implemented

SPLICE publishes releases, tagged `v<version>` (for example `v2.3.0`), and preview releases, tagged
`v<version>-preview.<n>` (for example `v2.3.0-preview.2`), each the exact commit a full run validated, whose version
files declare `<version>` and which the human may promote into release `<version>`
([CI and releases](ci-and-releases.md)). A repository can upgrade to either, so the human can try a preview's exact
code before promoting it. Everything else about an upgrade is unchanged: the same contract, the same Lead, the same
fetch by tag verified against its commit and the same checks. Nothing else installs: no other tag, branch or commit,
and no mode following the default branch of SPLICE's repository.

### INSTALL-UPGRADE-14: Upgrade to a preview release

WHEN `splice.py upgrade <version>-preview.<n>` runs, it SHALL fetch that preview release by its tag `v<version>-preview.<n>`, verify that the tag's commit holds version `<version>` and run that preview release's `install` on the checkout, previewing unless `--apply` is given, exactly as for a release.

#### Scenario: upgrade Lead to a preview release

Given an upgrade Lead's worktree from a default branch pinning 2.2.0 and a preview release `v2.3.0-preview.2` whose commit declares 2.3.0,
When the Lead runs `splice.py upgrade 2.3.0-preview.2 --apply`,
Then that preview release's install writes its SPLICE-owned files, reusable workflows included, into the worktree, and the Lead's later `lead` commands still run SPLICE 2.2.0 from the default branch.

### INSTALL-UPGRADE-15: A preview release is pinned by its tag

WHEN an upgrade to a preview release applies, the system SHALL set `spliceVersion` to the preview release's full version `<version>-preview.<n>` and `spliceCommit` to its tag's commit.

#### Scenario: preview release pin

Given a checkout pinning 2.2.0,
When `splice.py upgrade 2.3.0-preview.2 --apply` runs there,
Then `spliceVersion` is `2.3.0-preview.2` and `spliceCommit` is the commit `v2.3.0-preview.2` points to.

### INSTALL-UPGRADE-16: A preview release must declare its version

IF a preview release's commit declares another version than its tag names, such as the previous release, THEN `splice.py upgrade` SHALL refuse it, stating that the tag does not hold that version, and write nothing.

#### Scenario: version not bumped at the preview's commit

Given a tag `v2.3.0-preview.1` whose commit's `version.json` still says 2.2.0,
When `splice.py upgrade 2.3.0-preview.1 --apply` runs,
Then it refuses, stating that tag `v2.3.0-preview.1` does not hold version 2.3.0, and the checkout is unchanged.

### INSTALL-UPGRADE-17: Only releases and preview releases install

IF `splice.py upgrade` names anything other than a release version `<major>.<minor>.<patch>` or a preview release version `<major>.<minor>.<patch>-preview.<n>`, such as a branch, a commit or another tag, THEN it SHALL refuse, naming the two accepted forms, and fetch and write nothing.

#### Scenario: the default branch of SPLICE's repository

Given an upgrade Lead's worktree,
When the Lead runs `splice.py upgrade main`,
Then it refuses, naming the release and preview release forms, and nothing is fetched or written.

#### Scenario: a commit

Given an upgrade Lead's worktree,
When the Lead runs `splice.py upgrade` with a commit of SPLICE's repository,
Then it refuses, naming the release and preview release forms, and nothing is fetched or written.

#### Scenario: another prerelease tag

Given SPLICE's repository with a tag `v2.3.0-rc.1`,
When the Lead runs `splice.py upgrade 2.3.0-rc.1`,
Then it refuses, naming the release and preview release forms, and nothing is fetched or written.

### INSTALL-UPGRADE-18: A preview release pin passes the checks

WHEN a repository pins a preview release, the system SHALL accept that pin wherever it accepts a release pin: the upgrade's proof, queue and merge checks, CI's check of SPLICE's files and doctor's `version-pin` and `splice-files`.

#### Scenario: merged preview release upgrade

Given an upgrade to `2.3.0-preview.2` whose Lead proved and queued it,
When its CI and the queue's merge checks run, and doctor then runs on the default branch pinning `2.3.0-preview.2`,
Then it merges, and `version-pin` and `splice-files` pass.

### INSTALL-UPGRADE-19: Preview releases order before their release

WHEN the system compares a checkout's SPLICE with the default branch's pin, it SHALL order a preview release `<version>-preview.<n>` after every earlier release and every preview release of `<version>` with a lower `<n>`, and before release `<version>`.

#### Scenario: teammate on an earlier preview release

Given `origin/main` pinning `2.3.0-preview.3` and a teammate's checkout pinning `2.3.0-preview.2`,
When the teammate's Factory Assistant runs a lifecycle command,
Then it refuses, telling the human to pull `main` and start a new chat.

#### Scenario: upgrade Lead to a later preview release

Given `origin/main` pinning `2.3.0-preview.2` and an upgrade Lead's worktree after `splice.py upgrade 2.3.0-preview.3 --apply`,
When the Lead runs `lead` commands,
Then they run SPLICE `2.3.0-preview.2` from the default branch.

### INSTALL-UPGRADE-20: The promoted release keeps the tried commit

WHEN a repository pinning a preview release upgrades to the release promoted from that preview, the system SHALL move only `spliceVersion` to the release version, keeping `spliceCommit` and every SPLICE-owned file unchanged.

#### Scenario: promoting what the human tried

Given a repository pinning `2.3.0-preview.2` at commit `c0ffee…` and release `v2.3.0` promoted from that preview,
When the upgrade contract to 2.3.0 runs `splice.py upgrade 2.3.0 --apply`,
Then `spliceVersion` reads `2.3.0`, `spliceCommit` still reads `c0ffee…`, and no SPLICE-owned file changes.

## Lane naming upgrades
Status: implemented

The lane names are defined in [Delivery lifecycle](lifecycle.md). The only accepted conversion is:

| Earlier name | Lane name |
|---|---|
| Not ready | Draft |
| Ready | Approved |
| Running | Working |
| Needs input | Input needed |
| Merging | Merging |
| Completed | Done |

These are migration inputs, never reader aliases. The upgrade remains a Lead-delivered contract under
INSTALL-UPGRADE-1 and INSTALL-UPGRADE-2. In its PR, `install` adds the current configuration keys alongside the
earlier ones with the same option ids. The old default-branch engine continues to prove, queue and merge that PR
using its own keys and unchanged board and records. After merge, the new release's `close` performs the shared
board and record migration, including the upgrade's own records. It makes no file change.

### INSTALL-LANES-1: Preview and human go

WHEN the lane naming upgrade runs, the system SHALL preview its configuration-key additions in the upgrade PR and its deferred Status-option and record-comment migration at new-release `close`, applying each step only on the human's go.

#### Scenario: preview changes nothing

Given a repository with earlier lane names on its board, in its configuration and in delivery records,
When the upgrade Lead previews `upgrade`,
Then it lists the additive configuration change and deferred closure migration without writing files, changing the shared board or editing comments.

#### Scenario: closure previews before shared edits

Given the upgrade PR merged with both sets of configuration keys and unchanged board and records,
When its Lead invokes the new release's `close` without the human's go for the migration,
Then the board and comment edits are previewed but not applied, and no file changes.

#### Scenario: no approval to change the shared board

Given a preview naming the shared Status options and delivery-record comments to change,
When the human has not given the go to apply it,
Then none of those changes is applied.

### INSTALL-LANES-2: No other active issue

IF any issue other than the upgrade's own is reserved, Working, Input needed or Merging, THEN the lane naming migration SHALL refuse with `upgrade-not-idle`, naming those issues and leaving the board, configuration and records unchanged.

#### Scenario: another Lead is working

Given an upgrade issue and another issue in Working,
When the upgrade's `close` attempts the lane naming migration,
Then it refuses with `upgrade-not-idle` naming that other issue and migrates nothing.

#### Scenario: another issue is reserved

Given an upgrade issue and another Approved issue with an unused dispatch reservation,
When the upgrade's `close` attempts the migration,
Then it refuses with `upgrade-not-idle` naming the reserved issue and migrates nothing.

#### Scenario: another Lead is paused or merging

Given an upgrade issue and another issue in either Input needed or Merging,
When the upgrade's `close` attempts the migration,
Then it refuses with `upgrade-not-idle` naming the other issue and migrates nothing.

#### Scenario: only the upgrade issue is active

Given only the upgrade's own issue is active and the human approved the preview,
When the upgrade's new-release `close` applies the migration,
Then its own active issue does not block the migration.

### INSTALL-LANES-3: Preserve every board item's lane

WHEN the approved lane naming migration applies at the upgrade's new-release `close`, it SHALL rename the existing Project Status options in place according to the conversion table, preserving option ids and every item's lane membership.

#### Scenario: items stay in their corresponding lanes

Given board items in each earlier lane and a known Status option id for each,
When the migration applies,
Then those same options have the new names with unchanged ids, and every item retains its original option rather than being moved or dropped.

### INSTALL-LANES-4: Migrate existing record comments

WHEN the approved lane naming migration applies at the upgrade's new-release `close`, it SHALL edit every existing delivery-record comment in place to replace old lane names in all lane-valued fields while leaving every other field byte for byte.

#### Scenario: existing comments retain their identity

Given an earlier delivery's open or closed issue has delivery-record comments with old lane fields,
When the migration applies,
Then those comments have the new lane names with their original comment ids and URLs, with no deletion or re-creation.

### INSTALL-LANES-5: Finish the upgrade issue's records at close

WHEN the upgrade Lead applies the approved migration through `close` under the new release after its PR merges, `close` SHALL include its own issue's remaining old-name delivery records in the in-place migration before normal record validation and closure, leaving no old lane-valued field on that issue.

#### Scenario: old engine records remain until merge

Given the upgrade's issue continued writing old-name records under the default branch's release until its PR merged,
When its Lead runs the new release's `close`,
Then its remaining old-name records are migrated without changing comment identity or unrelated fields, normal validation and closure succeed using only the new lane names, and subsequent readers accept no old names.

### INSTALL-LANES-6: Idempotent migration

WHEN the upgrade's configuration step or its `close` repeats changes that already landed, it SHALL leave already-migrated configuration, Status options and record comments unchanged without creating duplicate options or comments.

#### Scenario: upgrade applied twice

Given the upgrade already added the new configuration keys with the original option ids,
When the upgrade's configuration step applies again,
Then both key sets and their option ids remain unchanged, and the board and records are untouched.

#### Scenario: closure migration retried

Given `close` already migrated its issue's remaining records,
When that closure migration runs again,
Then it makes no further record edits and creates no replacement comments.

### INSTALL-LANES-7: No file changes at closure

WHEN the upgrade Lead runs the new release's `close`, it SHALL leave tracked files unchanged, including the old configuration keys left alongside the new ones.

#### Scenario: shared migration does not make a cleanup commit

Given the merged upgrade's configuration contains both sets of lane keys,
When the approved closure migration renames the board and edits records,
Then no tracked file changes, no cleanup commit or PR is created by `close`, and both configuration key sets remain.

### INSTALL-LANES-8: Report leftover keys

WHEN doctor finds earlier lane keys remaining in `project.statusField.options`, it SHALL report them as ignored leftover configuration whose removal belongs to an ordinary cleanup contract through the normal delivery queue.

#### Scenario: leftover keys after closure

Given the board and records use only current lane names but the configuration still holds earlier lane keys,
When doctor runs,
Then it names those leftover keys and the ordinary cleanup contract, without using them as lanes or requiring an out-of-band file change.

### INSTALL-LANES-9: Cleanup uses ordinary delivery

WHEN an approved cleanup contract removes the ignored earlier configuration keys, it SHALL deliver that removal through the normal proof and queue path rather than through `close` or a direct default-branch write.

#### Scenario: reviewed cleanup after upgrade

Given the upgrade closed and an ordinary cleanup contract has approval and the human's go,
When its Lead removes the ignored keys and delivers the change,
Then the current option ids and lane behavior are unchanged and the cleanup merges only through its proven PR in the normal queue.

## Tier migrations
Status: implemented

### INSTALL-UPGRADE-6: Tier upgrade preview

WHEN `upgrade` previews a release that uses routine, standard and critical against legacy tier data, it SHALL show the configuration key renames, removal of stored effort and the Project Tier option and selection migrations without writing configuration or Project data.

#### Scenario: preview legacy configuration and Project

Given configuration tiers low, medium and high with chosen models, ranges, uses and stored effort, and Project items selecting those legacy Tier options,
When the upgrade Lead previews the target release,
Then the preview shows low to routine, medium to standard and high to critical, effort removal and the matching Project option and selection changes, and writes nothing to those resources.

### INSTALL-UPGRADE-7: Tier upgrade apply

WHEN that upgrade applies, it SHALL migrate the configuration to canonical tier keys without effort and the Project Tier options and selections to their corresponding canonical names, preserving models, budget ranges, uses and unrelated configuration and Project data.

#### Scenario: apply legacy tier migration

Given the previewed tier migration,
When the upgrade Lead applies it,
Then configuration and Project Tier selections use routine, standard and critical, no configuration effort remains, the chosen models, ranges, uses and unrelated data are unchanged, and another preview shows no remaining tier alias migration.

## Release workflow naming migration
Status: implemented

The canonical paths are defined in [Reusable workflows](../../technical-specs/factory/reusable-workflows.md#release-workflow-names-and-compatibility).
Legacy release names are rewritten by a previewed project-file migration, not retained as aliases.
Each repository calls the installed workflows of its pinned release; upgrading migrates the calls with the pin.

### INSTALL-UPGRADE-8: Release naming migration previews first

WHEN `upgrade` previews a release using canonical promotion names against a repository using legacy release names, it SHALL show every thin-workflow filename, display name, job name, command, reference and reusable-call rename it would apply without writing any files.

#### Scenario: preview existing release workflows

Given a `preview-release-bless.yml` manual caller using `splice-bless.yml` and a `preview-release-promote.yml` comment caller, with project jobs and settings,
When the upgrade Lead previews the target release,
Then the preview shows the manual caller moving to `preview-release-manual-promote.yml` and calling `splice-release-promote.yml`, the distinct canonical display and release job names, and any legacy CI action calls becoming canonical, while the checkout is unchanged.

### INSTALL-UPGRADE-9: Release naming migration preserves project content

WHEN that upgrade applies, it SHALL migrate the repository's thin workflows to canonical promotion names and references in the same change as the pin and the installed reusable workflows, preserving project jobs, settings and release behavior.

#### Scenario: apply the previewed release renames

Given the previewed manual and comment callers with custom project jobs, runner settings, permissions, inputs and secrets,
When the upgrade Lead applies it,
Then the callers have distinct canonical names and references, no legacy manual caller remains at its old path, all custom jobs and settings retain their behavior with references following any renamed release job, and manual dispatch and `/promote` keep their existing checks.

#### Scenario: a customized caller filename

Given a manual caller at a project-chosen filename calling `splice-bless.yml`,
When upgrade previews and applies the canonical names,
Then its reusable call and release naming become canonical without losing the project's chosen filename, custom jobs or settings.

#### Scenario: destination already holds project content

Given both a legacy manual caller and a different existing file at its canonical destination,
When the naming migration is requested,
Then the conflict is reported without overwriting either file or losing project jobs and settings.

#### Scenario: canonical callers need no further rename

Given an applied naming migration,
When another upgrade preview inspects the same callers,
Then it proposes no remaining legacy release-name migration.

## Release compatibility
Status: implemented

These are rules for SPLICE's own releases, applied when a release is prepared and promoted. Each release keeps a
fixture of the previous minor (its delivery records and its seeded workflow calls) that the tests read with the new
code; a major release would add its migration and its tests.

### INSTALL-UPGRADE-4: Minor and patch releases stay compatible

WHEN SPLICE publishes a minor or patch release, the release SHALL keep the record and status formats and reusable workflow inputs working, applying any required project-file renames through the previewed `upgrade` migration together with the pin and the installed reusable workflows, without legacy aliases or hand edits.

#### Scenario: patch upgrade

Given a repository upgrading from 2.3.0 to 2.3.1,
When the upgrade pull request runs CI,
Then it passes with SPLICE-owned files, reusable workflows included, the pin and any previewed project-file renames changed together, without aliases or hand edits.

### INSTALL-UPGRADE-5: Major releases carry their migration

WHEN SPLICE publishes a major release, the release SHALL either read the earlier records of open contracts or have `upgrade` list the contracts to re-approve, and apply its migrations of project files through `upgrade`, previewed, in the same pull request as the pin and the installed reusable workflows, without legacy aliases.

#### Scenario: major upgrade

Given a repository upgrading from 2.3.0 to 3.0.0 with two contracts Approved,
When the upgrade Lead previews `splice.py upgrade 3.0.0`,
Then the preview shows every project file change together with the pin and the installed reusable workflows, either the two contracts keep working or they are listed for re-approval, and no legacy alias is needed.

## No human entry point and no build tool
Status: implemented

### INSTALL-TOOL-1: The human never runs splice.py

The setup skill SHALL state that `splice.py` is run only by the installer, the Factory Assistant, the Leads, the per-clone hook and the reusable workflows, never by the human, who is never asked to run it.

#### Scenario: fix needed

Given doctor reports a missing label,
When the Assistant explains the fix,
Then it is part of an ordinary repair contract's Lead work rather than a command for the human to type.

### INSTALL-TOOL-2: No wrappers

The system SHALL NOT add a Makefile target, script or other wrapper for `splice.py` to the repository.

#### Scenario: repository with a Makefile

Given a repository with a Makefile,
When setup applies,
Then the Makefile is unchanged and no SPLICE target or wrapper script exists outside `.github/skills/splice-cli/`.

### INSTALL-TOOL-3: The default test command is inferred

WHEN the system seeds a test plan for existing project tests, it SHALL infer the test command from the repository's own tooling (`package.json` with npm, pnpm or yarn, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target), asking in step 2.1 only when that command cannot be inferred rather than seeding a knowingly failing job.

#### Scenario: Go module

Given a repository with `go.mod` and no Makefile,
When setup previews,
Then the test command is `go test ./...`.

#### Scenario: nothing detected

Given existing project tests without an inferable command,
When installation prepares their test plan,
Then step 2.1 asks for their command before writing the test plan rather than leaving a failing job for another contract.

#### Scenario: brand-new repository

Given a brand-new repository without existing tests or test tooling,
When installation prepares its configuration,
Then it applies SPLICE's defaults without a test-command question, and installation still requires SPLICE's gate and every doctor check to pass.

## Uninstalling
Status: implemented

Uninstalling is a contract like any change, in this order: remove the ruleset's required check (the gate), then the
workflows calling SPLICE, then the SPLICE-owned files and `.splice/`; the labels and the Project may stay. Removing the
required check first keeps pull requests mergeable once the gate no longer reports.

### INSTALL-REMOVE-1: The hook goes quiet without SPLICE

IF the primary checkout no longer holds `.github/skills/splice-cli/scripts/splice.py`, THEN the hook SHALL still run a chained `post-checkout.pre-splice` and start no sweep.

#### Scenario: SPLICE removed

Given a clone whose primary checkout no longer holds SPLICE and a chained project hook,
When a worktree is created,
Then the project hook runs, no sweep starts and the checkout succeeds.

### INSTALL-REMOVE-2: The required check goes first

The setup skill SHALL document the uninstall order: remove the gate from the ruleset's required checks first, then the workflows calling SPLICE, then the SPLICE-owned files and `.splice/`, with the labels and the Project optional.

#### Scenario: uninstall contract

Given a human asking to remove SPLICE,
When the Lead follows the setup skill,
Then the ruleset stops requiring `gate / CI gate` before any SPLICE workflow is removed, and every pull request stays mergeable.

## Supported platforms
Status: implemented

### INSTALL-PLATFORM-1: Linux, macOS and WSL2

IF `splice.py` or the installer runs on a platform other than Linux, macOS or WSL2, THEN it SHALL refuse, naming the supported platforms and WSL2 on Windows.

#### Scenario: WSL 1

Given a WSL 1 distribution,
When the Assistant runs any `splice.py` command,
Then it refuses, stating that SPLICE runs on Linux, macOS and WSL2 and that the distribution must be converted to WSL2.

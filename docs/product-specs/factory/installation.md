---
type: product-spec
domain: factory
summary: "Installing the plugin, the Factory Assistant's silent doctor and previewed setup, what install and upgrades write, every doctor check, the per-clone hook, adopting existing CI, teammates and uninstalling."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md", "docs/product-specs/factory/specs-and-research.md", "docs/product-specs/factory/budget-and-usage.md"]
---

# Installation and doctor

The human installs one thing, the SPLICE plugin, and talks to the Factory Assistant. The Assistant checks the
repository at the start of every chat and walks any missing setup with the human, one previewed step at a time.
All SPLICE code stays in the plugin: the repository holds only its configuration with the one SPLICE version it
pins, seeded files, the core contract form, the managed instructions block and thin workflows that call SPLICE's
reusable workflows at the pinned tag.

## Setup steps
Status: implemented

The Factory Assistant runs doctor silently at the start of every chat and walks any failing check with the human,
one previewed and approved step at a time ([Factory Assistant](factory-assistant.md)). These are the steps it runs.

### INSTALL-START-1: Setup commands preview first

WHEN `install` or a `github-setup` step (`labels`, `project`, `ruleset`, `alerts`) runs without `--apply`, the system SHALL print each change it would make as a JSON line and change nothing.

#### Scenario: ruleset preview

Given a repository without a default-branch ruleset,
When the Assistant runs `github-setup ruleset`,
Then the output describes the ruleset it would create and no ruleset exists afterwards.

### INSTALL-START-2: GitHub setup steps

WHEN the human approves the GitHub setup steps, the system SHALL create or update the process labels, use or create a Project linked to the repository whose Status options are the six lanes and record it in the configuration, and turn Dependabot alerts on with automatic fix pull requests off.

#### Scenario: Project with other lanes

Given an existing Project whose Status options differ from the six lanes,
When the Assistant runs `github-setup project --number N --apply` without `--replace-status-options`,
Then the command stops, naming the differing options and the flag that would replace them.

#### Scenario: alerts

Given a repository with Dependabot alerts off,
When the Assistant runs `github-setup alerts --apply`,
Then alerts are on and automatic security fix pull requests are off, so fixes arrive as contracts.

## What install writes
Status: implemented

### INSTALL-FILES-1: Configuration and thin workflows, no code

WHEN install applies to a repository, install SHALL write `.github/splice/config.json` pinning `spliceVersion` to the plugin's version, thin workflows whose SPLICE jobs call SPLICE's reusable workflows at the tag `v<pin>`, the seeded files, the contract form and the managed instructions block, and no SPLICE engine code.

#### Scenario: fresh setup

Given a repository with no SPLICE files and a plugin at version 2.3.0,
When the Assistant runs `install --apply`,
Then the configuration pins 2.3.0, every SPLICE call in the workflows ends `@v2.3.0`, and no SPLICE script exists in the repository.

### INSTALL-FILES-2: Existing files are the repository's

WHEN install finds a seeded file already present, install SHALL keep it unchanged except for the pin and SPLICE workflow tags, and note in the preview what it lacks for this SPLICE version.

#### Scenario: existing PR workflow

Given an existing `pr-merge.yml` without SPLICE's Spec check job,
When install previews,
Then it keeps the file and notes that the Spec check job and its gate need are missing.

### INSTALL-FILES-3: Pin and tags move together

WHEN install applies to a repository that pins an older SPLICE version, install SHALL move the pin and every call of SPLICE's reusable workflows to the plugin's version in the same change.

#### Scenario: upgrade

Given a checkout pinning 2.2.0 whose workflows call SPLICE at `v2.2.0`,
When a 2.3.0 plugin runs `install --apply` there,
Then the pin reads 2.3.0 and every SPLICE call ends `@v2.3.0`.

### INSTALL-FILES-4: The pin never moves back

IF the checkout pins a newer SPLICE version than the installed plugin, THEN install SHALL refuse, telling the human to update the plugin to the pinned version.

#### Scenario: older plugin

Given a checkout pinning 2.3.0,
When a 2.2.0 plugin runs `install`,
Then install refuses, naming 2.3.0 as the plugin version to install.

### INSTALL-FILES-5: The contract form is SPLICE core

WHEN install runs, install SHALL write `.github/ISSUE_TEMPLATE/contract.yml` as the plugin release's contract form, replacing a missing or locally edited one.

#### Scenario: edited form

Given a contract form someone edited to add a project rule,
When install previews,
Then it marks the form for replacement with the release's form, whose only privacy rule is a generic line against posting credentials, and notes that project-specific issue rules belong in the project's own instructions.

### INSTALL-FILES-6: Only the managed block changes

WHEN install writes the instructions file, install SHALL insert or replace only the delimited SPLICE block in `.github/copilot-instructions.md`, keeping every line outside it, and refuse an unbalanced block.

#### Scenario: project instructions kept

Given instructions with the project's own rules above an older SPLICE block,
When install applies,
Then the project's rules are unchanged and the block holds this release's text.

### INSTALL-FILES-7: Earlier copies of SPLICE code are removed

WHEN install finds SPLICE code an earlier version copied into the repository, install SHALL remove those copies and name each workflow still running them, so the steps are replaced in the same change.

#### Scenario: legacy scripts

Given a repository with `.github/splice/scripts/` and a workflow running it,
When install previews,
Then it lists the folder for removal and names the workflow whose steps must call SPLICE's reusable workflows instead.

## Doctor
Status: implemented

Doctor prints one JSON line per check and is the readiness report the Factory Assistant reads.

### INSTALL-DOCTOR-1: The readiness report

WHEN doctor runs, doctor SHALL print one JSON line per check with its name, `ok` and a detail naming the fix, exit 1 when any check fails, and write nothing except this clone's post-checkout hook.

#### Scenario: one failing check

Given a repository where only the labels are missing,
When doctor runs,
Then the labels line has `ok` false and names the missing labels, every other line has `ok` true, and doctor exits 1.

### INSTALL-DOCTOR-2: Not set up yet

IF the repository has no SPLICE configuration, THEN doctor SHALL report only that SPLICE is not set up and whether `gh` is authenticated.

#### Scenario: new repository

Given a repository without `.github/splice/config.json`,
When doctor runs,
Then it reports `installed` failing with the setup steps to run, and `gh-auth`.

### INSTALL-DOCTOR-3: version-pin

WHEN doctor runs, doctor SHALL fail `version-pin` when the configuration pins no SPLICE version or the installed plugin is older than the pin, and pass when the plugin is newer, noting the pending upgrade.

#### Scenario: plugin older than the pin

Given a checkout pinning 2.3.0 and a 2.2.0 plugin,
When doctor runs,
Then `version-pin` fails, telling the human to update the plugin.

#### Scenario: plugin newer than the pin

Given a checkout pinning 2.2.0 and a 2.3.0 plugin,
When doctor runs,
Then `version-pin` passes and notes that upgrading the repository is a dependency upgrade the Dependency Dashboard lists.

### INSTALL-DOCTOR-4: workflow-tags

WHEN doctor runs, doctor SHALL fail `workflow-tags` when any call of SPLICE's reusable workflows is not at the tag `v<pin>`, or no workflow calls them.

#### Scenario: one stale tag

Given a pin of 2.3.0 and one workflow still calling SPLICE at `v2.2.0`,
When doctor runs,
Then `workflow-tags` fails, naming that call and telling the human to move the pin and tags together.

### INSTALL-DOCTOR-5: workflow-runners

WHEN doctor runs, doctor SHALL fail `workflow-runners` when a call of SPLICE's reusable workflows does not pass the configured `ci.runsOn` as its runner, or `ci.runsOn` is neither a label nor a list of labels.

#### Scenario: self-hosted runners

Given `ci.runsOn` set to `["self-hosted", "linux"]` and a SPLICE call running on `ubuntu-latest`,
When doctor runs,
Then `workflow-runners` fails, naming the workflow and job.

### INSTALL-DOCTOR-6: legacy-kit

WHEN doctor runs, doctor SHALL fail `legacy-kit` while SPLICE code an earlier version copied into the repository, or a workflow running it, remains.

#### Scenario: leftover copy

Given a repository still holding `.github/splice/scripts/`,
When doctor runs,
Then `legacy-kit` fails, naming the folder and the install step that removes it.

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

WHEN doctor runs, doctor SHALL fail `tiers` when execution profiles are configured without a `high` tier, and pass with the default tiers when none are configured.

#### Scenario: no high tier

Given execution profiles configuring only low and medium,
When doctor runs,
Then `tiers` fails, stating that every `hitl-` contract is Tier high.

### INSTALL-DOCTOR-12: contract-form

WHEN doctor runs, doctor SHALL fail `contract-form` when `.github/ISSUE_TEMPLATE/contract.yml` is missing or differs from the pinned release's form, naming `install --apply` as the fix.

#### Scenario: local edit

Given a contract form with a line added by hand,
When doctor runs,
Then `contract-form` fails, stating that the form differs from the release's and that project rules belong in the project's own instructions.

### INSTALL-DOCTOR-13: Seeded pieces

WHEN doctor runs, doctor SHALL fail `dependency-upkeep` when the dependency dashboard workflow or its settings are missing, `specs` when a spec index or the PR workflow's Spec check job is missing, and `instructions` when the managed SPLICE block is missing.

#### Scenario: Spec check job removed

Given a PR workflow without the job calling SPLICE's spec check,
When doctor runs,
Then `specs` fails, naming the missing Spec check job.

#### Scenario: block deleted

Given `.github/copilot-instructions.md` without the SPLICE block,
When doctor runs,
Then `instructions` fails.

### INSTALL-DOCTOR-14: project and labels

WHEN doctor runs, doctor SHALL fail `project` when no Project with its Status field is recorded in the configuration, and `labels` when a process label is missing from the repository.

#### Scenario: deleted label

Given a repository whose `agent-ready` label was deleted,
When doctor runs,
Then `labels` fails, naming `agent-ready`.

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

## Per-clone hook
Status: implemented

Doctor keeps a post-checkout hook in each clone that starts the cleanup sweep whenever a Lead's worktree is
created. It is never committed.

### INSTALL-HOOK-1: Doctor writes and refreshes the hook

WHEN doctor runs, doctor SHALL write this clone's `post-checkout` hook running the installed plugin's `splice.py`, rewriting it when the plugin's path changes, and report `git-hook` as written, refreshed or current.

#### Scenario: plugin moved by an update

Given a hook pointing at an earlier plugin path,
When doctor runs after a plugin update,
Then the hook runs the current plugin's `splice.py` and `git-hook` reports refreshed.

### INSTALL-HOOK-2: An existing hook is chained

IF the clone already has a post-checkout hook SPLICE did not write, THEN doctor SHALL move it to `post-checkout.legacy`, which the SPLICE hook runs first, and fail `git-hook` when both files already exist.

#### Scenario: project hook

Given a clone with its own post-checkout hook,
When doctor runs,
Then that hook is `post-checkout.legacy`, still runs on every checkout, and its exit status is the hook's.

#### Scenario: both exist

Given a clone with a foreign `post-checkout` and a `post-checkout.legacy`,
When doctor runs,
Then `git-hook` fails, asking the human to chain them by hand.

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

## Adopting a repository with existing CI
Status: implemented

The repository's own CI jobs keep running; they move under SPLICE's scope and gate. Doctor checks the wiring.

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

WHEN doctor runs with `gh` authenticated, doctor SHALL fail `required-check` unless the default branch's rulesets and classic protection together require exactly `ci.gateJob`.

#### Scenario: old required check

Given a ruleset requiring both `gate / CI gate` and an old `build` check,
When doctor runs,
Then `required-check` fails, stating that the extra check blocks every PR and that `github-setup ruleset` previews the fix.

#### Scenario: gate not required

Given a default branch with no required checks,
When doctor runs,
Then `required-check` fails, stating that merges are unprotected.

### INSTALL-ADOPT-6: An existing ruleset is updated, never duplicated

WHEN `github-setup ruleset` finds a repository ruleset requiring status checks, the system SHALL update that ruleset so its required checks are exactly the gate, add SPLICE's missing rules and keep its other rules and bypass list, instead of adding a second ruleset.

#### Scenario: adopting a ruleset

Given a repository ruleset requiring `build` and `lint`,
When the Assistant runs `github-setup ruleset --apply` on the human's go,
Then that ruleset requires only `gate / CI gate`, its other rules remain, and no other ruleset is created.

### INSTALL-ADOPT-7: Rules SPLICE cannot change are reported

IF an organization ruleset or classic branch protection requires checks other than the gate, THEN `github-setup ruleset` SHALL report them for their owners to change and never modify them.

#### Scenario: organization ruleset

Given an organization ruleset requiring `security-scan` on the default branch,
When the Assistant runs `github-setup ruleset`,
Then the output reports that ruleset with a note to ask an organization admin, and it is unchanged.

### INSTALL-ADOPT-8: SPLICE's own ruleset

WHERE no repository ruleset requires status checks, `github-setup ruleset` SHALL create or update one ruleset on the default branch that requires a pull request, squash merges, exactly the gate check on an up-to-date branch, and blocks deletion and force pushes.

#### Scenario: unprotected repository

Given a repository without rulesets,
When the Assistant runs `github-setup ruleset --apply`,
Then the default branch requires a pull request, squash merges and `gate / CI gate`, and refuses force pushes.

### INSTALL-ADOPT-9: The adoption procedure

WHEN the Factory Assistant adopts a repository with existing CI, the setup skill SHALL instruct it to walk with the human, one previewed step at a time: inventory the existing workflows and jobs, draft the test plan with `splice.py plan --propose`, wire each job under scope and the gate, set `ci.runsOn`, update the ruleset, review `splice.py plan --explain` together, and rerun doctor until every check passes, with the setup pull request's own CI run as the end-to-end proof.

#### Scenario: repository with three CI jobs

Given a repository whose existing workflow runs lint, unit and e2e jobs,
When the human asks the Assistant to set SPLICE up,
Then the Assistant inventories the three jobs, proposes suites for them, wires them into the PR workflow, shows which suites sample paths select, and opens the setup pull request only once doctor is green.

## Teammates and version skew
Status: implemented

### INSTALL-TEAM-1: The plugin is recommended to collaborators

WHEN install seeds `.github/copilot/settings.json`, the seeded settings SHALL register SPLICE's marketplace and enable the SPLICE plugin for the repository.

#### Scenario: teammate opens the repository

Given a repository set up by install,
When a collaborator opens it in VS Code with agent plugins enabled,
Then the SPLICE plugin is suggested to them.

### INSTALL-TEAM-2: The installer is trusted

WHEN install writes a new configuration, install SHALL list the authenticated `gh` login in `delivery.trustedAuthors`.

#### Scenario: first setup

Given the human's `gh` runs as @alice,
When install applies to a new repository,
Then `delivery.trustedAuthors` lists `alice`.

### INSTALL-TEAM-3: An older plugin is refused

IF a lifecycle command runs from a plugin older than the checkout's pin, THEN the system SHALL refuse with `version-skew`, naming the plugin version to install.

#### Scenario: teammate behind

Given main pins 2.3.0 and a teammate's plugin is 2.2.0,
When their Assistant runs `status` on an issue,
Then the command refuses with `version-skew`, telling them to update the SPLICE plugin to 2.3.0.

### INSTALL-TEAM-4: The Assistant names who updates

WHEN a command refuses with `version-skew`, the Factory Assistant's instructions SHALL require it to tell the human who must update what, and never to work around the skew.

#### Scenario: skew in the main checkout

Given a `version-skew` refusal naming plugin version 2.3.0,
When the Assistant reads it,
Then it tells the human to update their SPLICE plugin to 2.3.0 and runs no other lifecycle command meanwhile.

### INSTALL-TEAM-5: A newer plugin keeps working

WHILE the installed plugin is newer than a checkout's pin, the system SHALL run every command except `install` as the pinned release.

#### Scenario: plugin updated before the repository

Given a checkout pinning 2.2.0 and a 2.3.0 plugin,
When the Assistant runs `status`,
Then the command runs as SPLICE 2.2.0 and succeeds.

## Upgrades
Status: implemented

An upgrade is one whole-release `afk-deliver` contract filed on the human's go
([Factory Assistant](factory-assistant.md)); its Lead runs `install --apply` in its own worktree, which moves the
pin and every workflow tag together (INSTALL-FILES-3).

### INSTALL-UPGRADE-1: Everyone updates after the merge

WHEN an upgrade contract merges, the Factory Assistant's instructions SHALL require it to tell the human that everyone working in the repository must update their SPLICE plugin to the new pin.

#### Scenario: upgrade merged

Given an upgrade from 2.2.0 to 2.3.0 merged to the default branch,
When the Assistant relays the completion,
Then it tells the human that every teammate must update the plugin to 2.3.0, since an older one is refused.

## No human entry point and no build tool
Status: implemented

### INSTALL-TOOL-1: The human never runs splice.py

The setup skill SHALL state that `splice.py` is run only by the Factory Assistant, the Leads, the per-clone hook and the reusable workflows, never by the human, who is never asked to run it.

#### Scenario: fix needed

Given doctor reports a missing label,
When the Assistant explains the fix,
Then it previews and runs `github-setup labels` itself on the human's approval rather than telling the human a command to type.

### INSTALL-TOOL-2: No wrappers

The system SHALL NOT add a Makefile target, script or other wrapper for `splice.py` to the repository.

#### Scenario: repository with a Makefile

Given a repository with a Makefile,
When install applies,
Then the Makefile is unchanged and no SPLICE target or wrapper script exists.

### INSTALL-TOOL-3: The default test command is inferred

WHEN install seeds the test plan, install SHALL infer the default test command from the repository's own tooling (`package.json` with npm, pnpm or yarn, `uv.lock`, `go.mod`, `Cargo.toml` or a Makefile `test` target), and without a match seed a test job that fails with a message until the command is set.

#### Scenario: Go module

Given a repository with `go.mod` and no Makefile,
When install previews,
Then the test command is `go test ./...`.

#### Scenario: nothing detected

Given a repository with none of those files,
When install applies,
Then the seeded test job fails with a message asking for the test command, so CI never passes silently.

## Uninstalling
Status: implemented

Uninstalling removes the plugin, then the files install wrote, the ruleset and the clone's hook (restoring
`post-checkout.legacy` when present).

### INSTALL-REMOVE-1: The hook goes quiet without the plugin

IF the plugin's `splice.py` no longer exists, THEN the hook SHALL still run a chained `post-checkout.legacy` and start no sweep.

#### Scenario: plugin uninstalled first

Given a clone whose hook points at a removed plugin and a chained project hook,
When a worktree is created,
Then the project hook runs, no sweep starts and the checkout succeeds.

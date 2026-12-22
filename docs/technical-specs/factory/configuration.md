---
type: technical-spec
domain: factory
summary: "The schema of .splice/config.json: its keys, their defaults and the values SPLICE refuses."
implements: ["PLAN-SUITE-2", "PLAN-SELECT-1", "PLAN-SELECT-2", "CI-RUN-1", "SPEC-CONFIG-1", "SPEC-CONFIG-2", "SPEC-CODE-1", "SPEC-CODE-2", "CONTRACT-TIER-3", "BUDGET-PROFILE-1", "LEARN-LABEL-2", "INSTALL-DOCTOR-9", "INSTALL-DOCTOR-11", "INSTALL-START-3", "INSTALL-START-11", "LIFE-LANE-4", "INSTALL-LANES-1", "INSTALL-LANES-6", "INSTALL-LANES-7", "INSTALL-LANES-8", "INSTALL-LANES-9"]
depends_on: ["docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/pinned-execution.md"]
---

# Configuration

Every repository SPLICE runs in keeps one configuration file, `.splice/config.json`. It is the only place a
repository tells SPLICE about itself: the SPLICE release or preview release it pins, its default branch, labels,
Project, trusted authors, test plan, CI workflows, cleanup command, specs layout and execution profiles. SPLICE's
code reads it; nothing else in the repository configures SPLICE. The file is the project's, except its pin (`spliceVersion` and
`spliceCommit`), which only installing or upgrading SPLICE moves. `.splice/` holds SPLICE configuration only.

## Configuration file
Status: implemented

The file is one JSON object. Keys a repository leaves out take SPLICE's defaults:

| Key | Default | Meaning |
|---|---|---|
| `schemaVersion` | `1` | The configuration schema; only `1` is accepted |
| `spliceVersion` | none | The one SPLICE release the repository runs (see [One SPLICE per repository](pinned-execution.md)) |
| `spliceCommit` | none | The pinned release's exact commit (40 hex digits), which detects a moved tag |
| `defaultBranch` | `main` | The branch every PR targets and every full run validates |
| `branchPrefix` | `agents/` | The prefix of Lead branches whose Git config the sweep may remove |
| `issueBindingKey` | `splice-issue` | The Git config key binding a Lead branch to its issue: `branch.<branch>.<key>` |
| `labels` | see below | Label names by role |
| `project` | `null` | The delivery Project record written by `github-setup project` |
| `delivery` | see below | Trusted authors and the commit status prefix |
| `executionProfiles` | `null` | The Tier to model mapping, off when null |
| `specs` | `{"root": "docs", "domain": null}` | The docs root and the root domain |
| `research` | `research` | The research root; null turns the research rules off |
| `cleanup` | `{"command": null}` | The project command the sweep runs per done issue |
| `ci` | see below | The test plan, CI workflows and full-run settings |

`labels` maps the roles `intake`, `ready`, `taken`, `queued`, `fullFailure`, `runnerFailure`, `dependencies`,
`security`, `learningsDigest`, `learningsCollected` and `upgrade` to `agent-intake`, `agent-ready`, `agent-taken`,
`queued-for-ci`, `ci-full-failure`, `ci-runner-failure`, `dependencies`, `security`, `learnings-digest`,
`learnings-collected` and `splice-upgrade`. The `upgrade` label marks a SPLICE upgrade contract, which runs alone
([Delivery lifecycle](../../product-specs/factory/lifecycle.md)).

### CONFIG-FILE-1: Schema version

IF `.splice/config.json` is not a JSON object whose `schemaVersion` is `1`, THEN every SPLICE command that
reads it SHALL stop without acting on the repository, naming the file and schema version 1.

#### Scenario: unknown schema version

Given a configuration file with `"schemaVersion": 2`,
When a Lead runs `splice.py lead --issue 7 status`,
Then the command reports `state-unavailable`, naming the configuration file and schema version 1, and writes nothing.

### CONFIG-FILE-2: Defaults merged under the file

WHEN SPLICE loads the configuration, it SHALL merge the file over the defaults key by key, recursing into objects
present in both and taking the file's value whole for every list and scalar.

#### Scenario: one label renamed

Given a configuration whose `labels` object holds only `"queued": "in-ci"`,
When the queue step reads its labels,
Then the queue label is `in-ci` and every other label keeps its default name.

#### Scenario: list replaced whole

Given a configuration whose `ci.alwaysJobs` is `["scope", "lint"]`,
When the CI gate reads its always-run jobs,
Then it requires exactly `scope` and `lint`.

### CONFIG-FILE-3: Missing configuration refused

IF a command that works on a SPLICE repository (`lead`, `assistant`, `status`, `ci`, `clean`, `plan`, `learnings`,
`usage`) runs in a checkout without `.splice/config.json`, THEN it SHALL stop without acting, naming
`/splice-init`.

#### Scenario: sweep in an unconfigured clone

Given a Git checkout without `.splice/config.json`,
When `splice.py clean` runs,
Then it prints one failed result naming `/splice-init` and removes nothing.

## Delivery keys
Status: implemented

`delivery` holds `trustedAuthors` (default `[]`) and `statusPrefix` (default `splice/delivery`). `project`, once
`github-setup project` records it, is `{"owner", "number", "id", "url", "statusField": {"id", "options"}}`, where
`options` maps each lane name to its Status option id.

### CONFIG-DELIVERY-1: Trusted authors default to the owner

WHERE `delivery.trustedAuthors` is empty, the system SHALL trust only the login that owns the repository as the
author of delivery records, queue stamps and queue steps.

#### Scenario: no trusted authors configured

Given `delivery.trustedAuthors` is `[]` in repository `acme/shop`,
When a delivery record comment written by `bob` is read,
Then it is not trusted, and a record written by `acme` is.

### CONFIG-DELIVERY-2: Status contexts from the prefix

The system SHALL name its commit status contexts `<prefix>/queue`, `<prefix>/slot` and `<prefix>/premerge`, where
`<prefix>` is `delivery.statusPrefix` without a trailing slash.

#### Scenario: custom prefix

Given `delivery.statusPrefix` is `acme/delivery/`,
When `queue` stamps a proven head,
Then the stamp's context is `acme/delivery/queue`.

### CONFIG-DELIVERY-3: Incomplete Project record

IF `project` lacks its `id`, its Status field `id`, or an option id for any of the six lanes `Draft`, `Approved`,
`Working`, `Input needed`, `Merging` and `Done`, THEN every lane read or write SHALL be unavailable rather than
guessed.

#### Scenario: lane option missing

Given a `project` record whose Status options lack `Input needed`,
When a Lead runs `pause`,
Then the command reports `state-unavailable`, naming the missing lane and `github-setup project`.

### CONFIG-DELIVERY-4: Old lane keys ignored

WHEN the new engine reads `project.statusField.options`, it SHALL use only the six current lane keys, ignoring leftover earlier keys without reading their values or translating them into current lanes.

#### Scenario: old key alongside all current keys

Given a configuration with all six current lane option ids plus an earlier lane key,
When any SPLICE command reads that configuration,
Then the current keys alone supply the lane option ids, the earlier key is ignored rather than used as an alias, and doctor reports it as leftover configuration.

#### Scenario: old key cannot supply a missing current key

Given a configuration missing a current lane key but retaining its earlier counterpart,
When a command needs that lane,
Then CONFIG-DELIVERY-3 reports the missing current lane and does not read or translate the earlier key.

#### Scenario: conflicting leftover value

Given all current keys have valid option ids and an ignored earlier key has a different value,
When the new engine reads lane options,
Then only the current ids are used and the leftover value has no effect on lane behavior.

## Lane configuration migration
Status: implemented

The conversion table and human gate are in
[Installation and doctor](../../product-specs/factory/installation.md#lane-naming-upgrades).

### CONFIG-MIGRATE-1: Preserve option ids

WHEN the approved lane naming upgrade runs `install`, it SHALL add the current keys to `project.statusField.options` alongside the earlier keys with each pair mapped to the same option id, preserving unrelated configuration under the scoped exception in [One SPLICE per repository](pinned-execution.md#install-and-upgrade).

#### Scenario: configured board stays the same

Given a configuration mapping each earlier lane name to its Project Status option id,
When the upgrade's `install` applies in its PR,
Then both key sets map to the original option ids, the old engine can still prove, queue and merge using its original keys, and the board and records remain unchanged until new-release `close`.

#### Scenario: migrated configuration rerun

Given `project.statusField.options` already contains both key sets with the same corresponding option ids,
When the migration repeats,
Then it leaves both key sets and unrelated configuration unchanged without duplicate additions.

The new-release `close` makes no file change. It leaves earlier keys ignored for doctor to report and for an
ordinary cleanup contract to remove through its own proven PR in the normal queue. No reader uses those earlier
keys as aliases, either before or after that cleanup.

## Existing SPLICE record keys
Status: implemented

The defaults of `delivery.statusPrefix` and `issueBindingKey` apply when loading omitted configuration values and
when setup observes no history candidates for a key; they are not observations of existing history. Inference preserves that SPLICE history,
not another process's boards or records, and performs no lane or record migration.

### CONFIG-ADOPT-1: Infer from existing SPLICE records

WHEN setup inspects a repository's own SPLICE history, it SHALL infer candidate values for `delivery.statusPrefix` from commit status contexts on recent SPLICE pull requests and for `issueBindingKey` from SPLICE branch-binding Git configuration keys.

#### Scenario: nondefault keys observed

Given recent SPLICE PRs with `acme/delivery/queue`, `acme/delivery/slot` and `acme/delivery/premerge` contexts and SPLICE branch bindings `branch.agents/work.acme-issue = 7`,
When setup inspects the repository's own SPLICE history,
Then its proposed keys are `delivery.statusPrefix = acme/delivery` and `issueBindingKey = acme-issue`.

### CONFIG-ADOPT-2: Ask when history candidates compete

IF the repository's own observed SPLICE records hold several candidates for a record key, THEN setup SHALL ask the human which candidate to retain before writing it.

#### Scenario: competing status prefixes

Given recent SPLICE PRs whose delivery contexts use different prefixes and one unambiguous SPLICE branch-binding key,
When setup previews the configuration,
Then step 2.1 asks which conflicting status prefix to retain with a recommended answer and displays the inferred branch-binding key without a separate key question.

#### Scenario: competing branch-binding keys

Given recent SPLICE PRs with one delivery status prefix but several branch-binding Git configuration keys,
When setup prepares the configuration,
Then it asks for `issueBindingKey` and proposes the observed status prefix rather than silently taking `splice-issue`.

### CONFIG-ADOPT-4: Default keys with no history candidates

WHEN setup observes no history candidates for a record key, it SHALL resolve that key to its default (`delivery.statusPrefix = splice/delivery` or `issueBindingKey = splice-issue`) without a question.

#### Scenario: no observable SPLICE history

Given no SPLICE PR status contexts and no branch-binding Git configuration keys,
When setup previews and applies the configuration,
Then both keys are explicitly written with their defaults and no record-key question is emitted.

#### Scenario: no observable branch bindings

Given recent SPLICE PRs with one delivery status prefix but no branch-binding Git configuration keys,
When setup previews and applies the configuration,
Then it proposes the observed status prefix and writes `issueBindingKey = splice-issue` without a question.

#### Scenario: no observable status prefix

Given one SPLICE branch-binding Git configuration key but no SPLICE PR status contexts,
When setup previews and applies the configuration,
Then it proposes the observed binding key and writes `delivery.statusPrefix = splice/delivery` without a question.

### CONFIG-ADOPT-3: Persist the resolved record keys explicitly

WHEN installation writes its configuration at step 2.1, setup SHALL write both resolved record keys explicitly into `.splice/config.json`, preserving a single history candidate, defaulting an absent candidate and using the human's answer only when candidates conflict.

#### Scenario: approved existing keys

Given single history candidates `acme/delivery` and `acme-issue`,
When setup applies,
Then `.splice/config.json` explicitly contains both values without a key-selection question, preserving the identity of existing status contexts and branch bindings and displaying them in step 2.6's summary.

## CI keys
Status: implemented

`ci` holds the PR workflow `workflow` (default `.github/workflows/pr-merge.yml`) and full workflow `fullWorkflow`
(default `.github/workflows/preview-release.yml`) with their `workflowAliases` and `fullWorkflowAliases` (default
`[]`), `gateJob` (default `gate / CI gate`), `alwaysJobs` (default `["scope"]`), the test plan `suites`, `areas` and
`areaRules`, `fullRunIntervalHours` (default `4`), and the optional `revertAfterMinutes`, `scopeCommand` and
`runsOn` (default `ubuntu-latest`).

### CONFIG-CI-1: Workflow identity with aliases

WHEN SPLICE decides whether a GitHub Actions run belongs to the PR workflow or the full workflow, it SHALL accept a
run whose path, without any `@ref` suffix, is the configured file or one of that workflow's aliases.

#### Scenario: renamed workflow file

Given `ci.workflow` is `.github/workflows/pr.yml` and `ci.workflowAliases` is `[".github/workflows/ci.yml"]`,
When the queue step looks for the slot holder's run and finds a run of `.github/workflows/ci.yml@refs/pull/9/merge`,
Then that run counts as the holder's PR CI run.

### CONFIG-CI-2: Scalar CI settings validated

IF `ci.fullRunIntervalHours` is not a positive number, `ci.revertAfterMinutes` is neither null nor a positive whole
number, or `ci.scopeCommand` is neither null nor a nonempty shell command, THEN every command that reads the CI
configuration SHALL refuse, naming the setting.

#### Scenario: zero interval

Given `ci.fullRunIntervalHours` is `0`,
When `splice.py ci full-candidate` runs in a full run,
Then it refuses with `ci.fullRunIntervalHours must be a positive number`.

#### Scenario: boolean revert deadline

Given `ci.revertAfterMinutes` is `true`,
When `splice.py plan` runs,
Then it reports blocked, naming `ci.revertAfterMinutes`.

### CONFIG-CI-3: Runner setting

IF `ci.runsOn` is neither a nonempty runner label nor a nonempty list of nonempty labels, THEN `install`, `setup` and
`doctor` SHALL reject it: `install` and `setup` refuse and the `doctor` check `workflow-runners` fails.

#### Scenario: empty runner list

Given `ci.runsOn` is `[]`,
When `splice.py doctor` runs,
Then the `workflow-runners` check fails, naming `ci.runsOn`.

## Test plan keys
Status: implemented

`ci.suites` maps each suite name to an object with the keys `jobs` (workflow job ids), `stages` (any of `local`,
`pr`, `full`), `local` (shell command), `narrow` (shell command), `junit` (job id to JUnit artifact name globs),
`skippable` and `exemptWhenTargeted` (job ids), or to a plain list of job ids. A suite with only the `full` stage is
a full-only suite. `ci.areas` maps each area to the suites it selects (`"*"` for every suite); `ci.areaRules` is an
ordered list of `{"paths": [...], "area": "<area>", "add": [...]}` rules with an area, added suites, or both. The
defaults are the areas `{"docs": [], "full": ["*"]}` and the rules `{"area": "full", "paths": [".github/",
".splice/"]}` then `{"area": "docs", "paths": ["docs/", "*.md", "LICENSE"]}`, so a change to SPLICE's files, the
workflows or the configuration runs every suite.

### CONFIG-SUITE-1: Suite object keys and stages

IF a suite object has a key outside `jobs`, `stages`, `local`, `narrow`, `junit`, `skippable` and
`exemptWhenTargeted`, or its `stages` is not a nonempty list of `local`, `pr` and `full`, THEN every command that
reads the test plan SHALL refuse, naming the suite.

#### Scenario: misspelled stage

Given a suite `unit` with `"stages": ["local", "ci"]`,
When `splice.py plan` runs,
Then it reports blocked, naming `ci.suites.unit.stages`.

### CONFIG-SUITE-2: Stages need their commands and jobs

IF a suite has the `local` stage without a nonempty `local` command, a `local` command without the `local` stage, or
a `pr` or `full` stage without jobs, THEN the test plan SHALL be refused, naming the suite.

#### Scenario: local stage without command

Given a suite `unit` with `"stages": ["local", "pr"]`, `"jobs": ["unit"]` and no `local` key,
When `splice.py plan` runs,
Then it reports blocked: a local stage needs a local command.

### CONFIG-SUITE-3: Narrowing references

IF a suite's `narrow` is not a nonempty command of a suite with the `local` stage, or its `local` command contains
`{files}` without a `narrow` command, THEN the test plan SHALL be refused, naming the suite.

#### Scenario: files placeholder without narrowing

Given a suite with the `local` stage whose `local` is `pytest {files}` and which has no `narrow`,
When `splice.py plan` runs,
Then it reports blocked: `{files}` needs a narrow command that lists them.

### CONFIG-SUITE-4: Job references stay inside the suite

IF a suite's `junit`, `skippable` or `exemptWhenTargeted` names a job outside the suite's `jobs`, or `junit` maps a
job to an empty list of artifact names, THEN the test plan SHALL be refused, naming the suite and key.

#### Scenario: skippable foreign job

Given a suite `e2e` with `"jobs": ["e2e"]` and `"skippable": ["lint"]`,
When `splice.py ci aggregate` runs in the CI gate,
Then it refuses: `ci.suites.e2e.skippable` must list jobs of the suite.

### CONFIG-SUITE-5: Job-list form

WHEN a suite is a plain list of job ids, the system SHALL give it the `pr` and `full` stages (only `full` when
`ci.fullOnlySuites` names it), plus the `local` stage with the command `ci.localCommands` gives it.

#### Scenario: full-only list suite

Given `"suites": {"unit": ["unit"], "load": ["load"]}` and `"fullOnlySuites": ["load"]`,
When a PR's scope is computed,
Then `load` is never selected for the PR and runs only in full runs.

### CONFIG-SUITE-6: Job-list settings name job-list suites

IF `ci.fullOnlySuites` or `ci.localCommands` names a suite that is unknown or written in the object form, or
`ci.localCommands` maps a suite to an empty command, THEN the test plan SHALL be refused.

#### Scenario: stage given twice

Given an object-form suite `unit` with its own `stages` that `ci.fullOnlySuites` also lists,
When `splice.py plan` runs,
Then it reports blocked: give its stages in the suite, not in `fullOnlySuites`.

### CONFIG-AREA-1: Areas name known suites

IF an entry of `ci.areas` names a suite that is not in `ci.suites`, THEN the test plan SHALL be refused.

#### Scenario: area with an unknown suite

Given `"areas": {"web": ["ui"]}` and no suite `ui`,
When `splice.py plan` runs,
Then it reports blocked: `ci.areas.web names an unknown suite`.

### CONFIG-AREA-2: Area rule shape

IF an area rule lacks `paths`, has neither `area` nor `add`, has a key besides `paths`, `area` and `add`, names an
area missing from `ci.areas`, or adds an unknown suite, THEN the test plan SHALL be refused.

#### Scenario: rule with an undefined area

Given an area rule `{"area": "web", "paths": ["web/"]}` and no `web` entry in `ci.areas`,
When `splice.py plan --explain` runs,
Then it reports blocked: `ci.areaRules uses undefined areas: web`.

### CONFIG-AREA-3: Path patterns

WHEN an area rule pattern is matched against a repository-relative path, the system SHALL treat a pattern ending in
`/` as a directory prefix, a pattern containing `*`, `?` or `[` as a glob over the whole path in which `*` crosses
directories, and any other pattern as one exact path.

#### Scenario: glob across directories

Given an area rule with the pattern `*.md`,
When the path `docs/guide/intro.md` is classified,
Then the rule matches it.

## Cleanup, specs and research keys
Status: implemented

### CONFIG-CLEAN-1: Cleanup command value

IF `cleanup.command` is neither null nor a nonempty shell command, THEN the sweep and `doctor` SHALL reject it: the
sweep stops before inspecting any target and the `doctor` check `cleanup` fails.

#### Scenario: blank cleanup command

Given `"cleanup": {"command": " "}`,
When `splice.py clean` runs,
Then it prints one failed result, `cleanup.command must be a shell command or null`, and removes nothing.

### CONFIG-SPECS-1: Root domain

WHEN the spec check resolves the root domain, it SHALL use `specs.domain`, else the repository name in lowercase
kebab-case, falling back to `project` when the result is not a lowercase kebab-case domain.

#### Scenario: domain from the repository name

Given `"specs": {"root": "docs", "domain": null}` in repository `acme/Shop_Front`,
When the spec check runs,
Then documents directly under `docs/` must declare domain `shop-front`.

### CONFIG-SPECS-2: Plain directories

IF `specs.root` is not a plain repository-relative directory, or `research` is neither null nor one, THEN the spec
check SHALL refuse before reading any document.

#### Scenario: root outside the repository

Given `"specs": {"root": "../docs"}`,
When `splice.py specs` runs,
Then it prints an error naming `specs.root` and exits 1.

### CONFIG-SPECS-3: Research rules off

WHERE `research` is null, the spec check SHALL apply no research folder rule.

#### Scenario: research rules off

Given `"research": null`,
When a change edits a file under `research/`,
Then the spec check reports no research error.

## Opt-in code roots
Status: approved

`specs.codeRoots` is an optional list of repository-relative folders in `.splice/config.json`. A code root is a
folder whose files specs cannot link to, regardless of file extension. This setting adds to, rather than replaces,
the existing link rules.

### CONFIG-CODE-1: Code-root setting

WHERE a repository configures `specs.codeRoots`, the spec check SHALL interpret its entries as plain repository-relative directory paths.

#### Scenario: two code roots

Given `"specs": {"codeRoots": ["src", "tests"]}`,
When the spec check reads the configuration,
Then both `src` and `tests` identify code-root folders in that repository.

### CONFIG-CODE-3: Invalid code roots are refused

IF `specs.codeRoots` is not a list of plain repository-relative directory paths, THEN the spec check SHALL report a configuration error before checking documents.

#### Scenario: invalid directory

Given `"specs": {"codeRoots": ["../src"]}`,
When the spec check reads the configuration,
Then it reports an invalid code-root directory rather than checking a folder outside the repository.

#### Scenario: wrong setting type

Given `"specs": {"codeRoots": "src"}`,
When the spec check reads the configuration,
Then it reports that code roots must be a list.

### CONFIG-CODE-2: Off by default

WHEN `specs.codeRoots` is absent or an empty list, the spec check SHALL apply no code-root restriction.

#### Scenario: omitted setting

Given a configuration without `specs.codeRoots`,
When the spec check reads it,
Then no code roots are inferred from repository folder names.

#### Scenario: empty setting

Given `"specs": {"codeRoots": []}`,
When the spec check reads it,
Then no code-root restriction is enabled.

## Execution profiles
Status: implemented

`executionProfiles` is null or `{"tiers": {"<tier>": {"model", "budget": {"minimum", "maximum"}, "use"}}}`.
Without it every contract still declares a Tier and Budget over the default tiers `routine` (25 to 200 AI credits),
`standard` (150 to 800) and `critical` (250 to 3500).
`install --execution-profiles routine=MODEL,standard=MODEL,critical=MODEL` writes those tiers and ranges.
No execution setting controls reasoning effort.

### CONFIG-TIER-1: Tier entries validated

IF `executionProfiles` is not null and its `tiers` is not a nonempty object whose every tier has a nonempty `model`,
a `use` that is text when present, and a `budget` that when present has positive
whole `minimum` and `maximum` with `minimum` not above `maximum`, THEN the system SHALL refuse the configuration,
naming the tier.

#### Scenario: tier without a model

Given `"executionProfiles": {"tiers": {"routine": {}}}`,
When the Factory Assistant runs `validate` on a contract,
Then the command does not succeed and names tier `routine` as needing a model.

### CONFIG-TIER-2: Configured tiers replace the defaults

WHERE execution profiles are configured, the system SHALL accept only a configured tier name, after resolving legacy aliases, as a contract's Tier
and use that tier's model as the repository default for its Lead.

#### Scenario: explicit shared change

Given a confirmed configuration-only contract changing the Standard model,
When its PR changes that one default to another available ID,
Then configuration validation accepts the new ID without requiring a release-specific list or changing other tiers.

#### Scenario: unknown tier with profiles

Given execution profiles configuring only `routine`, `standard` and `critical`,
When a contract declares `Tier and Budget` as `xl, 400`,
Then validation refuses the contract with `Unknown Tier 'xl'`.

### CONFIG-TIER-3: Critical tier present

WHERE execution profiles are configured, `doctor` SHALL fail its `tiers` check unless a tier named `critical` exists after resolving legacy aliases.

#### Scenario: profiles without critical

Given execution profiles configuring only `routine` and `standard`,
When `splice.py doctor` runs,
Then the `tiers` check fails: every `hitl-` contract is Tier critical.

### CONFIG-TIER-4: Tier names describe work

WHEN validating configured tier names other than the legacy aliases accepted on reading, the system SHALL refuse names resembling reasoning-effort values (`low`, `medium`, `high`, `xhigh`, `max`) or version terms (`minor`, `major`, `patch`).

#### Scenario: effort-like name

Given execution profiles adding a tier named `xhigh`,
When the configuration is validated,
Then validation refuses that tier name rather than treating it as an execution setting.

#### Scenario: version-like name

Given execution profiles adding a tier named `minor`,
When the configuration is validated,
Then validation refuses that tier name.

### CONFIG-TIER-5: Existing configuration tier aliases

WHEN loading an existing execution-profile configuration, the system SHALL resolve `low`, `medium` and `high` keys as `routine`, `standard` and `critical` respectively without changing their models, budget ranges or uses.

#### Scenario: existing model mapping

Given execution profiles with low, medium and high keys and their chosen models, ranges and uses,
When a command loads the configuration,
Then it sees routine, standard and critical with those same values and no new tier-to-model choice.

### CONFIG-TIER-6: Stored effort ignored

WHEN loading a stored execution-profile tier containing `effort`, the system SHALL ignore that field without validating it or using it to select, configure or refuse a Lead.

#### Scenario: stored effort is not an execution setting

Given an existing high tier with model A and a stored effort value,
When the configuration is loaded for dispatch or start,
Then the resolved critical profile contains model A and its budget and use, and the stored effort has no effect.

### CONFIG-TIER-7: Selected fields only

The shared guide SHALL limit proposed edits to explicitly selected `model` and `budget` bounds for the three canonical Lead tiers, preserving existing aliases, uses and unrelated fields.

#### Scenario: legacy configuration

Given a `high` key with stored effort and a custom use,
When changing only Critical's maximum,
Then only that maximum changes under the existing key, without performing an upgrade migration.

#### Scenario: initial configuration

Given null profiles,
When proposing to enable them,
Then the preview explicitly includes creation of the three complete tier mappings with validated models and ranges, not an implicit partial activation.

## Declared test plan
Status: implemented

A repository declares its test plan whole: its suites and areas replace SPLICE's defaults rather than extending
them, so it can rename or drop the default `checks` suite.

### CONFIG-PLAN-1: Suites and areas replace the defaults

WHEN SPLICE loads a configuration that declares `ci.suites` or `ci.areas`, it SHALL take that object whole instead
of merging it into the defaults.

#### Scenario: default suite dropped

Given a configuration whose `ci.suites` declares only `check` and `specs`, and whose `ci.areas` declares only `docs`
and `full`,
When SPLICE loads the configuration,
Then its suites are exactly `check` and `specs` and its areas exactly `docs` and `full`, while an object it merges,
such as `labels`, keeps every default it does not override.

## Release version files
Status: implemented

`ci.versionFiles` lists the JSON files whose value must already hold a release's version before promote releases it,
as `{"path": "<file>", "key": "<dotted key>"}` (numbers index lists); absent or empty, promote checks no file.

### CONFIG-VERSION-1: Version files are validated

IF `ci.versionFiles` is not a list of objects with exactly a nonempty `path` and `key`, THEN loading the CI
configuration SHALL refuse it, naming the expected shape.

#### Scenario: missing key

Given `ci.versionFiles` holding `{"path": "plugin.json"}`,
When a CI command loads the configuration,
Then it refuses, naming `{"path": "<JSON file>", "key": "<dotted key>"}`.

### CONFIG-VERSION-2: Dotted keys reach into lists

WHEN promote reads a version file, it SHALL follow the dotted key through objects by name and lists by index.

#### Scenario: marketplace entry

Given `{"path": ".github/plugin/marketplace.json", "key": "plugins.0.version"}`,
When promote reads the file at the preview's commit,
Then it compares the first plugin entry's `version` with the release version.

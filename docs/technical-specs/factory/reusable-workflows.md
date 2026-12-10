---
type: technical-spec
domain: factory
summary: "The contracts of SPLICE's installed reusable workflows and the thin caller workflows setup seeds into a repository to call them locally."
implements: ["CI-GATE-1", "CI-GATE-2", "CI-GATE-4", "CI-GATE-5", "CI-RUN-1", "CI-FULL-2", "CI-FULL-4", "CI-FAIL-6", "PLAN-SCOPE-1", "PLAN-SCOPE-2", "SPEC-RUN-4", "DEP-DASH-1", "LEARN-DIGEST-6", "CI-READY-1", "CI-READY-2", "CI-READY-3", "CI-COMMENT-1", "CI-COMMENT-2", "CI-COMMENT-3", "CI-COMMENT-4", "CI-COMMENT-5", "CI-COMMENT-6", "CI-COMMENT-7", "CI-PROMOTE-1", "INSTALL-LOCAL-1", "CI-SELF-2"]
depends_on: ["docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/pinned-execution.md"]
---

# Reusable workflows

SPLICE's CI logic lives in reusable workflows installed in the repository: the SPLICE-owned
`.github/workflows/splice-*.yml`, byte for byte the pinned release's `kit/.github/workflows/`, written by
`/splice-init` and replaced only by `upgrade`. The repository's own thin workflows call them locally, `uses:
./.github/workflows/splice-<name>.yml`, naming no repository and no tag: the files in the commit are the pinned
release. Each reusable workflow runs the `splice.py` installed in the checked-out commit
(`.github/skills/splice-cli/scripts/splice.py`); no job checks out or fetches SPLICE's repository, so CI works
whether or not SPLICE's repository is reachable. The scope job also checks that a pull request leaves its base's
SPLICE-owned files unchanged unless it is an upgrade ([One SPLICE per repository](pinned-execution.md)).

| Reusable workflow | Caller job | Inputs | Outputs | Permissions |
|---|---|---|---|---|
| `splice-scope.yml` (job `CI scope`) | `scope` in PR Merge | `runs-on`, `ref`, `suites`, `check-kit` (default true) | `mode`, `suites`, `areas`, `candidate`, `base`, `targeted`, `project` | contents read |
| `splice-specs.yml` (job `Spec check`) | `specs` in PR Merge | `runs-on`, `ref`, `base` | none | contents read |
| `splice-gate.yml` (job `CI gate`) | `gate` in PR Merge | `runs-on`, `needs` | `candidate` | contents read |
| `splice-full-select.yml` (job `Select`) | `select` in Preview Release | `runs-on`, `ref` | `candidate`, `suites` | contents read, actions write |
| `splice-preview-tag.yml` (job `Tag preview`) | `tag-preview` in Preview Release | `runs-on`, `candidate`, `validated`; secret `release_token` | none | contents write, actions read |
| `splice-full-failure.yml` (job `Report`) | `report` in Preview Release Check | `runs-on`, `head`, `run`, `attempt`; secret `project_token` | none | contents read, actions read, issues write, pull-requests read |
| `splice-release-promote.yml` (jobs `Verify`, `Promote`) | `promote` in Preview Release Manual Promote | `runs-on`, `preview`, `bump`; secret `release_token` | none | contents write, actions read |
| `splice-release-ready.yml` (job `Release ready`) | `notify` in Preview Release Check | `runs-on`, `run` | none | contents read, actions read, issues write |
| `splice-promote.yml` (job `Comment promote`) | `promote` in Preview Release Comment Promote | `runs-on`; secret `release_token` | none | contents write, actions read, issues write |
| `splice-learnings.yml` (job `Learnings Digest`) | `digest` in Learnings Digest | `runs-on`, `dry_run` | none | contents read, issues write |
| `splice-dependency-dashboard.yml` (job `Dependency Dashboard`) | `dashboard` in Dependency Dashboard | `runs-on` | none | contents read, issues write, pull-requests read |

GitHub names a called job `<caller job> / <job name>`: the CI gate check is `gate / CI gate` and full-run selection
is `select / Select`.

## Common contract
Status: implemented

### WF-RUN-1: Runner input

WHEN a reusable workflow runs, every one of its jobs SHALL run on its `runs-on` input: a runner label, or a JSON list
of labels when the input starts with `[`, defaulting to `ubuntu-latest`.

#### Scenario: self-hosted labels

Given a caller passing `runs-on: '["self-hosted", "linux"]'`,
When `splice-scope.yml` runs,
Then its `CI scope` job requests a runner with the labels `self-hosted` and `linux`.

### WF-RUN-2: The installed SPLICE runs

WHEN a reusable workflow job that runs SPLICE code starts, it SHALL check out the calling repository at the job's
commit into `repo` without persisted credentials and run that checkout's installed
`.github/skills/splice-cli/scripts/splice.py`, never checking out or fetching SPLICE's repository.

#### Scenario: code of the commit

Given a repository pinning SPLICE 1.4.0, whose installed `splice-gate.yml` and `splice.py` are 1.4.0's,
When the gate job runs,
Then the `splice.py` it runs is the repository's installed file at the run's commit.

#### Scenario: SPLICE's repository unreachable

Given a private repository whose Actions cannot read SPLICE's repository,
When PR Merge and Preview Release run,
Then every SPLICE job runs and none of them checks out, fetches or calls anything from SPLICE's repository.

### WF-RUN-3: Declared permissions

The system SHALL give each reusable workflow, and the seeded caller job calling it, exactly the token permissions of
the table above.

#### Scenario: selection may cancel its run

Given the seeded Preview Release workflow,
When its `select` job calls `splice-full-select.yml`,
Then that job is granted `actions: write` and `contents: read` and nothing more.

## PR workflows
Status: implemented

### WF-SCOPE-1: Scope outputs for a PR

WHEN `splice-scope.yml` runs for a pull request to the default branch with an empty `ref`, it SHALL classify every
path of the complete diff between the PR's base and head and output `mode` (`full` when the selected suites are all
PR-stage suites, `scoped` when some, `docs` when none), `suites` (JSON list), `areas` (JSON list of area names),
`candidate` (the head commit), `base` (the base commit), `targeted` (`false`) and `project`.

#### Scenario: documentation-only PR

Given a PR changing only `README.md`, which maps to an area selecting no suite,
When the scope job runs,
Then `mode` is `docs`, `suites` is `[]` and `candidate` is the PR's head commit.

### WF-SCOPE-2: Scope outputs for an exact commit

WHEN `splice-scope.yml` runs with a `ref`, it SHALL require a commit reachable from the default branch and output
`mode` `exact` with every full-stage suite, or `targeted` with the named distinct `suites` when that input is set,
`areas` `[]`, `candidate` the commit, `base` empty and `targeted` accordingly.

#### Scenario: targeted rerun

Given `ref` set to a default-branch commit and `suites` set to `e2e`,
When the scope job runs,
Then `mode` is `targeted`, `suites` is `["e2e"]` and `targeted` is `true`.

### WF-SCOPE-3: Scope refusals

IF `splice-scope.yml` is given `suites` without `ref`, a `ref` that is not a default-branch commit, or a pull
request targeting another branch, THEN the scope job SHALL fail without outputs.

#### Scenario: suites on a PR

Given a pull request event and `suites` set to `unit`,
When the scope job runs,
Then it fails: suite overrides require an exact-commit run.

### WF-SCOPE-4: Project scope output

WHERE `ci.scopeCommand` is set, the scope job SHALL run it in the caller's checkout with the JSON object
`{mode, paths, areas, suites, candidate, base, targeted}` on standard input and output the JSON object it prints as
`project`, failing when the command fails or prints anything but one JSON object; without it `project` is `{}`.

#### Scenario: project matrix from scope

Given a `ci.scopeCommand` printing `{"shards": 3}`,
When the scope job runs on a PR,
Then the `project` output is `{"shards":3}`.

### WF-GATE-1: Gate inputs and check name

WHEN the caller's `gate` job calls `splice-gate.yml` with `needs: ${{ toJSON(needs) }}`, the reusable job `CI gate`
SHALL run `splice.py ci aggregate` on that input, so its check is named `gate / CI gate`, and output `candidate` as
the scope job's `candidate`.

#### Scenario: required check name

Given a repository whose ruleset requires `gate / CI gate`,
When a promoted PR's run finishes,
Then the required check is reported by the caller's `gate` job.

### WF-GATE-2: Gate wiring

IF the gate's `needs` lacks a job named in `ci.alwaysJobs` or in a suite of `ci.suites`, or the scope output
`suites` is missing or names an unknown suite, THEN the CI gate SHALL fail.

#### Scenario: job missing from the gate's needs

Given a suite job `lint` in `ci.suites` that the gate job does not list in `needs`,
When the gate runs,
Then it fails: the gate job does not depend on configured jobs: lint.

### WF-SPECS-1: Spec check job

WHEN `splice-specs.yml` runs, its `Spec check` job SHALL check out `ref` (or the event commit) with full history and
run `splice.py specs --base <base>`, an empty `base` checking the commit's structure only.

#### Scenario: exact-commit spec check

Given the Preview Release workflow validating a commit with an empty `base`,
When the `specs` job runs,
Then it checks schema, requirements, links and index coverage of that commit without conformance against a base.

## Full-run workflows
Status: implemented

### WF-SELECT-1: Selection job

WHEN `splice-full-select.yml` runs with `ref`, its `Select` job SHALL output the `candidate` to validate and the
targeted `suites`, both empty when the run has nothing to test, in which case it cancels its own run.

#### Scenario: head already tested

Given a push whose head a full run already validated,
When the selection job runs,
Then `candidate` is empty and the run is cancelled with a warning naming the earlier run.

### WF-TAG-1: Preview tag job

WHEN `splice-preview-tag.yml` runs, its `Tag preview` job SHALL tag `candidate` as the next preview only when it
equals `validated`, using `release_token` when given and the job token otherwise.

#### Scenario: validated commit differs

Given `candidate` and `validated` naming different commits,
When the tag job runs,
Then it fails and no tag is created.

### WF-FAIL-1: Failure report job

WHEN `splice-full-failure.yml` runs for a failed run, its `Report` job SHALL check out the default branch with full
history, file or update the failure contract for `head`, `run` and `attempt` with the job token, and only when a
contract was filed and `project_token` is set, approve it to Approved with that token.

#### Scenario: no project token

Given a failed automatic full run and no `project_token`,
When the report job runs,
Then it files the failure contract and leaves its approval to the Factory Assistant.

### WF-BLESS-1: Promote jobs

WHEN `splice-release-promote.yml` runs with `preview` and `bump` (default `minor`), its read-only `Verify` job SHALL check the
preview qualifies before its `Promote` job tags and publishes the release, using `release_token` when given.

#### Scenario: unqualified preview

Given a preview whose own full run did not pass every suite,
When the promote workflow runs,
Then `Verify` fails and `Promote` never starts.

### WF-NOTIFY-1: Notifications and Draft upgrade contracts

WHEN `splice-learnings.yml` or `splice-dependency-dashboard.yml` runs, it SHALL write only issues: the learnings
digest (nothing with `dry_run`), or the dependency dashboard issue of the pinned Renovate release and its ecosystem
upgrade contracts in the delivery Project's Draft lane, filed or refreshed under
[Dependency upkeep](../../product-specs/factory/dependency-upkeep.md#dependency-contracts), never a branch, pull
request or CI run.

#### Scenario: pending updates create reviewable work

Given the dashboard detects pending non-SPLICE updates for an ecosystem without an open upgrade contract,
When the dependency dashboard workflow runs,
Then it lists the updates in the dashboard and files an upgrade contract in Draft on the board for Assistant review.

#### Scenario: dashboard cannot push

Given a dashboard tick that would open a pull request,
When the dependency dashboard job runs with contents read and pull-requests read,
Then no branch or pull request is created.

## Seeded caller workflows
Status: implemented

Setup seeds `pr-merge.yml`, `preview-release.yml`, `preview-release-check.yml`, `preview-release-manual-promote.yml`, `preview-release-promote.yml`,
`learnings-digest.yml` and `dependency-dashboard.yml` under `.github/workflows/`, rendered from the installed
templates. They are the repository's own files after setup; their SPLICE calls are local, so an upgrade changes the
installed reusable workflows they call, and changes the callers only through its specified, previewed migrations,
such as rewriting the remote calls of a release before local calls
([One SPLICE per repository](pinned-execution.md#install-and-upgrade)) and the release naming migration below,
keeping the project's own jobs and settings.

### WF-CALLER-1: Local calls on the configured runner

WHEN setup renders a caller workflow, every call of a SPLICE reusable workflow SHALL be the local
`./.github/workflows/splice-<name>.yml`, naming no repository and no tag, with `runs-on` set to `ci.runsOn`.

#### Scenario: rendered PR Merge

Given SPLICE 1.4.0 installed and `ci.runsOn` `ubuntu-latest`,
When setup writes `pr-merge.yml`,
Then its `scope`, `specs` and `gate` jobs call `./.github/workflows/splice-scope.yml`, `splice-specs.yml` and
`splice-gate.yml` with `runs-on: "ubuntu-latest"`, and no `uses:` names SPLICE's repository or a `v1.4.0` tag.

### WF-CALLER-2: PR run subject

WHEN PR Merge runs for a pull request, its run name SHALL be `#<head branch> · PR <number> · <head sha>/<base sha>`,
and `Exact CI <ref>` when called for an exact commit.

#### Scenario: queued PR run

Given PR 12 from remote branch `41`,
When its fast gate starts,
Then the run is named `#41 · PR 12 · <full head sha>/<full base sha>`.

### WF-CALLER-3: Drafts allocate no jobs

WHILE a pull request is a draft, PR Merge SHALL skip its `scope` and `gate` jobs, so that every job needing scope
skips without a runner; it runs on `opened`, `synchronize`, `reopened` and `ready_for_review`.

#### Scenario: waiting draft

Given a stamped draft PR waiting in the queue,
When a commit is pushed to it,
Then PR Merge starts no job on a runner.

### WF-CALLER-4: PR Merge as an exact-commit validation

WHEN Preview Release calls PR Merge with `ref` and optional `suites`, PR Merge SHALL validate that commit with the
selected suites and output `validated_commit` as the gate's `candidate`.

#### Scenario: full validation

Given Preview Release selected commit `c0ffee...`,
When its `validate` job calls PR Merge,
Then every full-stage suite runs on `c0ffee...` and `validated_commit` is `c0ffee...` when the gate passes.

### WF-CALLER-5: Preview Release triggers

WHEN the default branch receives a push, the hourly schedule ticks at minute 41, or a dispatch names `ref` and
`suites`, Preview Release SHALL run select, validate and, only for an untargeted run whose validation passed,
tag-preview, naming the run `Full CI <sha>` or `Targeted CI <sha>`, selecting an untested current release head even
within the interval when its configured version files agree on a version newer than the newest release.

Other automatic heads retain the interval throttle and best-effort coverage by later pushes or scheduled ticks.
Selection never waits for the interval; its existing permissions and job timeout are unchanged.

#### Scenario: release commit within the interval

Given a push of an untested current head whose version files agree on `1.0.0`, newer than the newest release `v0.25.0`,
When the push run selects within the interval and no scheduled tick fires,
Then validate runs on that head and successful untargeted validation proceeds to tag-preview.

#### Scenario: non-release commit without a tick

Given a push of a non-release head within the interval,
When selection cancels the run and no later push or scheduled tick occurs,
Then no validation or preview is guaranteed for that head.

#### Scenario: targeted dispatch

Given a dispatch with `suites` set to `e2e`,
When Preview Release runs and validation passes,
Then the run is named `Targeted CI <sha>` and no preview tag is created.

### WF-CALLER-6: Full-run concurrency

WHILE an automatic Preview Release run is in progress, a newer automatic run SHALL wait in the single automatic
group, replacing any older pending one, while every dispatch runs in a group of its own.

#### Scenario: dispatch during an automatic run

Given an automatic full run in progress,
When a person dispatches Preview Release,
Then the dispatched run starts without waiting for the automatic one.

### WF-CALLER-7: Failure reporting trigger

WHEN a Preview Release run on the default branch completes, Preview Release Check SHALL call the failure report only
for a failed run of this repository triggered by `push` or `schedule`.

#### Scenario: cancelled selection

Given a Preview Release run that cancelled itself because it had nothing to test,
When it completes,
Then Preview Release Check reports nothing.

### WF-CALLER-8: Promote only from the default branch

WHEN Preview Release Manual Promote is dispatched from a ref other than the default branch, its `promote` job SHALL be skipped.

#### Scenario: dispatched from a topic branch

Given a dispatch of Preview Release Manual Promote on branch `41`,
When the workflow runs,
Then the promote job is skipped and nothing is tagged.

## Release-ready notification and comment handling
Status: implemented

This path extends [CI and releases](../../product-specs/factory/ci-and-releases.md#comment-driven-releases) in
every repository using SPLICE's preview and promotion workflows. It uses the repository's existing
[Configuration](configuration.md), including `delivery.trustedAuthors` and `ci.versionFiles`, not a separate list
of release approvers. The manual `splice-release-promote.yml` and Preview Release Manual Promote contracts above remain unchanged.

### WF-READY-1: Notification identity and candidate

WHEN notification handling processes a qualifying preview tag, it SHALL reconcile the repository's SPLICE release-ready issue keyed by release version with the newest qualifying preview's tag, exact commit and recorded full run, without duplicating the issue or replacing a newer preview with an older one.

#### Scenario: two previews of one version

Given an issue for `1.4.0` naming `v1.4.0-preview.1` and qualifying tag `v1.4.0-preview.2`,
When notification handling processes the newer tag and later repeats the older event,
Then only that issue exists for `1.4.0` and it still identifies `v1.4.0-preview.2`, its commit and its recorded run.

### WF-READY-2: Comment entry point and authority

WHEN an `issue_comment` creation event contains exactly `/promote` as its whole body without trimming, on an open SPLICE release-ready issue rather than a pull request or ordinary issue, the seeded caller SHALL handle it using the default branch's pinned SPLICE code and configuration, authorizing the comment's own author by `delivery.trustedAuthors` with the existing repository-owner default when that list is empty.

#### Scenario: no explicit trusted authors

Given repository `acme/shop` with `delivery.trustedAuthors` empty and an open release-ready issue,
When `acme` comments `/promote`,
Then the handler authorizes `acme` using the default branch's configuration, not the event actor or issue author's identity.

#### Scenario: configured trusted author

Given `delivery.trustedAuthors` naming `maintainer` and an open release-ready issue,
When `maintainer` comments `/promote`,
Then the handler authorizes that comment author to request promotion of the issue's named preview.

#### Scenario: untrusted commenter is refused

Given an open release-ready issue and a comment author not trusted by the default branch's configuration,
When that author comments `/promote`,
Then the handler creates no release tag or GitHub Release and comments the refusal reason on the still-open issue.

#### Scenario: unrelated comment is not a request

Given a comment on a pull request or ordinary issue, or a release-ready issue comment containing `/release`, `/promote` in prose, or `/promote` with surrounding whitespace,
When the comment event arrives,
Then it does not request promotion.

### WF-READY-3: Bind the request to one candidate

WHEN handling an authorized `/promote`, the system SHALL bind the request to the issue's named preview tag, commit and run, refusing without release writes if that identity changes or no longer matches the newest qualifying preview for the issue's version before release creation.

#### Scenario: newer preview during promotion

Given the handler read an issue naming `v1.4.0-preview.1` and its commit and run,
When `v1.4.0-preview.2` qualifies before release creation,
Then the handler refuses the stale request, comments the reason, leaves the issue open and releases neither preview.

#### Scenario: preview identity disagrees

Given a release-ready issue whose named commit or run does not match the preview tag's recorded identity,
When a trusted author comments `/promote`,
Then the handler refuses with the mismatch and creates no release tag or GitHub Release.

### WF-READY-4: Reuse the promote checks and publication

WHEN an authorized, current comment request reaches promotion, the system SHALL use the existing read-only promote verification and publication path for that exact preview, including full-run qualification, configured version files, newer-release checks, generated release notes and create-only tags, with the existing default bump and no tests or version-file edits.

#### Scenario: comment path passes existing verification

Given a current request naming a qualifying preview whose commit declares the release version,
When promote verification passes,
Then the existing publication path creates the release tag on that commit and publishes generated notes without a validation run or version-file change.

#### Scenario: existing promote verification refuses

Given a current request naming a preview that is non-qualifying, has mismatched version files or is no newer than the newest release,
When the existing verification runs,
Then its refusal reason is commented on the still-open issue and no release tag or GitHub Release is created.

### WF-READY-5: Notification settlement

WHEN comment-driven publication has produced both the release tag and GitHub Release, the system SHALL settle the notification by recording the comment author, request link, preview identity and resulting tag and Release links before closing it as completed.

#### Scenario: successful release is recorded before closing

Given a successful comment-driven promotion of `v1.4.0-preview.2`,
When the notification is settled,
Then the success comment identifies the requesting author, links their `/promote` comment, names the preview and links `v1.4.0` and its GitHub Release before the issue closes as completed.

### WF-READY-6: Notification permissions do not start a delivery

The release-ready workflow path SHALL use issue-write access for notification creation, updates and comments alongside the existing promote path's release permissions, without assigning a delivery lane or agent labels.

#### Scenario: repository other than SPLICE

Given another repository whose setup seeds SPLICE's preview and promote callers,
When its full run produces a qualifying preview,
Then it can publish a release-ready notification and handle a trusted `/promote` without a Project transition, contract approval or Delivery Lead.

## Release workflow names and compatibility
Status: implemented

The canonical manual path is Preview Release Manual Promote in `preview-release-manual-promote.yml`, calling
`splice-release-promote.yml` (Verify and Promote jobs). The comment path is Preview Release Comment Promote in
`preview-release-promote.yml`, calling `splice-promote.yml` (Comment promote job). These are separate entry points,
not two meanings for the same reusable workflow file.
They implement [CI and releases](../../product-specs/factory/ci-and-releases.md#release-naming); the previewed
`upgrade` migration and project-content preservation are defined in
[Installation and doctor](../../product-specs/factory/installation.md#release-workflow-naming-migration).

### WF-PROMOTE-1: Distinct canonical release workflows

The system SHALL expose the manual and comment release paths under the distinct canonical caller and reusable workflow names above with the inputs, permissions and release checks in this document's workflow table.

#### Scenario: manual and comment paths coexist

Given both release paths in one repository,
When the human inspects or dispatches Preview Release Manual Promote or comments `/promote`,
Then the manual path calls `splice-release-promote.yml` with `preview` and `bump`, and the comment path calls `splice-promote.yml` with its comment event, without a filename collision.

### WF-PROMOTE-2: Earlier manual workflow calls are migrated

The system SHALL rewrite earlier manual reusable workflow calls to `splice-release-promote.yml` through the previewed `upgrade` migration together with the pin and the installed reusable workflows, preserving inputs, secrets, permissions and release checks without retaining the earlier workflow as an alias.

#### Scenario: existing thin workflow after an upgrade

Given an existing `preview-release-bless.yml` calling `splice-bless.yml` with `runs-on`, `preview`, `bump` and `release_token`,
When upgrade migrates its filename and reusable call to the local `./.github/workflows/splice-release-promote.yml` with the pin and the workflow is dispatched on the default branch,
Then the canonical call verifies and promotes the preview with the same inputs and checks and promotion wording, with no earlier workflow alias.

#### Scenario: migrated call cannot bypass verification

Given a non-qualifying preview passed to the migrated manual caller,
When `splice-release-promote.yml` runs,
Then Verify refuses and Promote never starts, and no earlier reusable workflow alias exists.

### WF-PROMOTE-3: New callers use only canonical names

WHEN setup seeds release caller workflows, it SHALL use only the canonical names and calls above, without seeding or retaining a legacy alias file.

#### Scenario: fresh setup

Given a repository without release caller workflows,
When setup seeds them,
Then it writes `preview-release-manual-promote.yml` and `preview-release-promote.yml` with their distinct canonical display names and reusable calls, and no `preview-release-bless.yml`.

## SPLICE's own source and canary
Status: implemented

SPLICE's own repository is installed like any other: its root `.github/workflows/splice-*.yml` are the installed
copy of its pinned release, which its factory's thin workflows call locally, while their source, part of the product
under development, is `kit/.github/workflows/splice-*.yml`
([One SPLICE per repository](pinned-execution.md#splice-checking-itself)). GitHub calls a reusable workflow of the
same repository only from its `.github/workflows/` directory, so a PR's `kit/` workflows cannot be called before
their release: the `canary` suite runs the PR's own `kit/.github/skills/splice-cli/scripts/splice.py` CI commands in
jobs of SPLICE's PR Merge, and the `check` suite lints and tests the PR's `kit/.github/workflows/`.

### WF-CANARY-1: A canary gate does not depend on itself

WHEN the gate aggregation is given the name of the job running it (the `job` input of `splice-gate.yml`, or the
canary gate job running the PR's `splice.py ci aggregate`), a configured suite job, the aggregation SHALL count that
job as running instead of refusing it as missing from `needs`.

#### Scenario: canary gate

Given a `canary` suite whose jobs include `canary-gate`, and `canary-gate` running the PR's gate aggregation on its
own `toJSON(needs)` with its own name,
When every other required job succeeded,
Then the aggregation passes; without its name it refuses, naming `canary-gate` as a configured job the gate does not
depend on.

### WF-CANARY-2: Local calls are SPLICE calls

The wiring checks SHALL treat a call of a local `./.github/workflows/splice-*.yml` as a call of SPLICE's reusable
workflows, which pass the candidate themselves.

#### Scenario: local calls

Given PR Merge jobs calling `./.github/workflows/splice-scope.yml`, `splice-specs.yml` and `splice-gate.yml` with
`inputs.ref`,
When doctor runs `candidate-checkout`,
Then it does not ask them to pass `inputs.ref || github.sha`.

### WF-CANARY-3: The canary runs the PR's kit code

WHERE the repository is SPLICE's own source, WHEN the `canary` suite is selected, its jobs SHALL run the scope, spec
check and gate aggregation of the PR's `kit/.github/skills/splice-cli/scripts/splice.py` on the candidate, never the
installed copy.

#### Scenario: engine change

Given a PR changing `kit/.github/skills/splice-cli/scripts/delivery/` scope code,
When its canary jobs run,
Then they run the PR's changed scope code, while `gate / CI gate` runs the installed pinned release.

## Dashboard token
Status: implemented

A project that already runs Renovate with its own GitHub App or token keeps it for SPLICE's dependency dashboard.

### WF-DASH-1: Renovate runs with the caller's App, token or the job token

WHEN `splice-dependency-dashboard.yml` runs, it SHALL give Renovate the installation token it mints from the
optional `renovate_app_id` and `renovate_app_private_key` secrets when both are given, else the optional
`renovate_token` secret when given, else the job's `github.token`.

#### Scenario: an App

Given a caller passing its App's ID and private key,
When the dashboard job runs,
Then it mints the App's installation token and Renovate runs with it.

#### Scenario: nothing passed

Given a caller passing no secret,
When the dashboard job runs,
Then Renovate runs with the job token, whose contents and pull-request permissions are read-only.

### WF-DASH-2: The seeded caller passes the optional secrets

The seeded `dependency-dashboard.yml` SHALL pass the repository secrets `SPLICE_RENOVATE_APP_ID`,
`SPLICE_RENOVATE_APP_PRIVATE_KEY` and `SPLICE_RENOVATE_TOKEN` to the dashboard workflow, each empty when unset.

#### Scenario: setup

Given a repository whose workflows `setup` seeded,
When its owner adds the `SPLICE_RENOVATE_TOKEN` secret,
Then the next dashboard run uses that token with no workflow change.

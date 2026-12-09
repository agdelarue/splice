---
type: technical-spec
domain: factory
summary: "The contracts of SPLICE's reusable workflows and the thin caller workflows setup seeds into a repository."
implements: ["CI-GATE-1", "CI-GATE-2", "CI-GATE-4", "CI-GATE-5", "CI-RUN-1", "CI-FULL-2", "CI-FULL-4", "CI-FAIL-6", "PLAN-SCOPE-1", "PLAN-SCOPE-2", "SPEC-RUN-4", "DEP-DASH-1", "LEARN-DIGEST-6"]
depends_on: ["docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/configuration.md", "docs/technical-specs/factory/pinned-execution.md"]
---

# Reusable workflows

SPLICE's CI logic lives in reusable workflows in the SPLICE repository, `.github/workflows/splice-*.yml`. A
repository calls them from thin workflows of its own at the tag its pin names, `uses:
<SPLICE repository>/.github/workflows/splice-<name>.yml@v<spliceVersion>`. Each reusable workflow runs `splice.py`
from SPLICE's own checkout at the called commit (`kit/.github/skills/splice-cli/scripts/splice.py`), never the
repository's copy, so the caller's tag fixes the code CI runs; the scope job also checks that the repository's
SPLICE-owned files are that release's ([One SPLICE per repository](pinned-execution.md)).

| Reusable workflow | Caller job | Inputs | Outputs | Permissions |
|---|---|---|---|---|
| `splice-scope.yml` (job `CI scope`) | `scope` in PR Merge | `runs-on`, `ref`, `suites`, `check-kit` (default true) | `mode`, `suites`, `areas`, `candidate`, `base`, `targeted`, `project` | contents read |
| `splice-specs.yml` (job `Spec check`) | `specs` in PR Merge | `runs-on`, `ref`, `base` | none | contents read |
| `splice-gate.yml` (job `CI gate`) | `gate` in PR Merge | `runs-on`, `needs` | `candidate` | contents read |
| `splice-full-select.yml` (job `Select`) | `select` in Preview Release | `runs-on`, `ref` | `candidate`, `suites` | contents read, actions write |
| `splice-preview-tag.yml` (job `Tag preview`) | `tag-preview` in Preview Release | `runs-on`, `candidate`, `validated`; secret `release_token` | none | contents write, actions read |
| `splice-full-failure.yml` (job `Report`) | `report` in Preview Release Check | `runs-on`, `head`, `run`, `attempt`; secret `project_token` | none | contents read, actions read, issues write, pull-requests read |
| `splice-bless.yml` (jobs `Verify`, `Bless`) | `bless` in Preview Release Bless | `runs-on`, `preview`, `bump`; secret `release_token` | none | contents write, actions read |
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

### WF-RUN-2: Two checkouts

WHEN a reusable workflow job that runs SPLICE code starts, it SHALL check out the calling repository into `repo` and
SPLICE's repository at `job.workflow_sha` into `splice`, both without persisted credentials, and run
`splice/kit/.github/skills/splice-cli/scripts/splice.py` from `repo`.

#### Scenario: code at the called tag

Given a caller calling `splice-gate.yml@v1.4.0`,
When the gate job runs,
Then the `splice.py` it runs is SPLICE's file at the commit tagged `v1.4.0`.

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
contract was filed and `project_token` is set, approve it to Ready with that token.

#### Scenario: no project token

Given a failed automatic full run and no `project_token`,
When the report job runs,
Then it files the failure contract and leaves its approval to the Factory Assistant.

### WF-BLESS-1: Bless jobs

WHEN `splice-bless.yml` runs with `preview` and `bump` (default `minor`), its read-only `Verify` job SHALL check the
preview qualifies before its `Bless` job tags and publishes the release, using `release_token` when given.

#### Scenario: unqualified preview

Given a preview whose own full run did not pass every suite,
When the bless workflow runs,
Then `Verify` fails and `Bless` never starts.

### WF-NOTIFY-1: Report-only workflows

WHEN `splice-learnings.yml` or `splice-dependency-dashboard.yml` runs, it SHALL write only issues: the learnings
digest (nothing with `dry_run`), or the dependency dashboard issue of the pinned Renovate release, never a branch or
pull request.

#### Scenario: dashboard cannot push

Given a dashboard tick that would open a pull request,
When the dependency dashboard job runs with contents read and pull-requests read,
Then no branch or pull request is created.

## Seeded caller workflows
Status: implemented

Setup seeds `pr-merge.yml`, `preview-release.yml`, `preview-release-check.yml`, `preview-release-bless.yml`,
`learnings-digest.yml` and `dependency-dashboard.yml` under `.github/workflows/`. They are the repository's own files
after setup; only installing or upgrading SPLICE moves their SPLICE tags, with the pin.

### WF-CALLER-1: Calls at the pin on the configured runner

WHEN setup renders a caller workflow, every call of a SPLICE reusable workflow SHALL name SPLICE's repository, the tag
`v<spliceVersion>` and `runs-on` set to `ci.runsOn`.

#### Scenario: rendered PR Merge

Given SPLICE 1.4.0 and `ci.runsOn` `ubuntu-latest`,
When setup writes `pr-merge.yml`,
Then its `scope`, `specs` and `gate` jobs call `splice-*.yml@v1.4.0` with `runs-on: "ubuntu-latest"`.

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

### WF-CALLER-8: Bless only from the default branch

WHEN Preview Release Bless is dispatched from a ref other than the default branch, its `bless` job SHALL be skipped.

#### Scenario: dispatched from a topic branch

Given a dispatch of Preview Release Bless on branch `41`,
When the workflow runs,
Then the bless job is skipped and nothing is tagged.

## Canary calls
Status: implemented

SPLICE's own repository also calls its reusable workflows from the PR's code (`uses: ./.github/workflows/...`), so a
changed workflow or engine runs before its release. Its canary scope call passes `check-kit: false`: the PR's
unreleased kit is not the release its factory pins.

### WF-CANARY-1: A canary gate does not depend on itself

WHEN `splice-gate.yml` is called with input `job` naming the calling job, a configured suite job, the aggregation
SHALL count that job as running instead of refusing it as missing from `needs`.

#### Scenario: canary gate

Given a `canary` suite whose jobs include `canary-gate`, and `canary-gate` calling the local gate with its own
`toJSON(needs)` and `job: canary-gate`,
When every other required job succeeded,
Then the aggregation passes; without `job` it refuses, naming `canary-gate` as a configured job the gate does not
depend on.

### WF-CANARY-2: Local calls count as SPLICE calls

The wiring checks SHALL treat a call of a local `./.github/workflows/splice-*.yml` as a call of SPLICE's reusable
workflows, which pass the candidate themselves.

#### Scenario: canary jobs

Given canary jobs calling `./.github/workflows/splice-scope.yml`, `splice-specs.yml` and `splice-gate.yml` with the
PR's `inputs.ref`,
When doctor runs `candidate-checkout`,
Then it does not ask them to pass `inputs.ref || github.sha`.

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
Then Renovate runs with the job token, which can only edit the dashboard issue.

### WF-DASH-2: The seeded caller passes the optional secrets

The seeded `dependency-dashboard.yml` SHALL pass the repository secrets `SPLICE_RENOVATE_APP_ID`,
`SPLICE_RENOVATE_APP_PRIVATE_KEY` and `SPLICE_RENOVATE_TOKEN` to the dashboard workflow, each empty when unset.

#### Scenario: setup

Given a repository whose workflows `setup` seeded,
When its owner adds the `SPLICE_RENOVATE_TOKEN` secret,
Then the next dashboard run uses that token with no workflow change.

---
type: product-spec
domain: factory
summary: "The test plan: which suites a diff selects, what each stage enforces from the same plan, and how Leads and humans see it before any PR."
implements: []
depends_on: ["docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/lifecycle.md"]
---

# Test plan

The test plan is `ci.suites` in `.splice/config.json`, with the area rules that pick suites for a diff. Each
suite says how a Lead runs it locally, which CI jobs run it and at which stages it must pass; SPLICE enforces the
`local` stage in the Lead's proof, the `pr` stage in the PR fast gate and the `full` stage in full runs
([CI and releases](ci-and-releases.md)). Project commands in the plan are any shell command; SPLICE assumes no build
tool.

## Suites and stages
Status: implemented

### PLAN-SUITE-1: Each stage runs its selected suites

WHEN a diff selects suites, the system SHALL run at the `local` stage the selected suites with a `local` stage, at the `pr` stage the selected suites with a `pr` stage, and at every full run every suite with a `full` stage.

#### Scenario: local-only suite

Given a suite `browser` with stages `local` and `full`, selected by a diff,
When the Lead plans its proof and the pull request's fast gate runs,
Then the Lead must run `browser` locally and the fast gate does not run it.

### PLAN-SUITE-2: A coherent plan or none

IF a suite has no stage, runs in CI without jobs, has a `local` stage without a local command or a local command without a `local` stage, or names `skippable`, `exemptWhenTargeted` or `junit` jobs outside its own, THEN the system SHALL refuse the plan as invalid, naming the suite.

#### Scenario: local stage without a command

Given a suite with stage `local` and no `local` command,
When a Lead runs `splice.py plan`,
Then it fails naming that suite and no local commands are guessed.

## Selection by changed paths
Status: implemented

### PLAN-SELECT-1: First matching area

The system SHALL give each changed path the area of the first area rule with an `area` that matches it and select that area's suites, `"*"` selecting every suite.

#### Scenario: overlapping rules

Given area rules `full` for `.github/workflows/` listed before `docs` for `*.md`,
When a diff changes `.github/workflows/README.md`,
Then the path's area is `full` and every suite is selected.

### PLAN-SELECT-2: Rules that add suites

WHEN a changed path matches an area rule with `add`, the system SHALL select those suites on top of the path's area.

#### Scenario: lock file in an area

Given an area `web` selecting `lint` and `unit` and a rule adding `audit` for `*/package-lock.json`,
When a diff changes `web/package-lock.json` under `web/`,
Then `lint`, `unit` and `audit` are selected.

### PLAN-SELECT-3: Unmapped or empty selects everything

IF a changed path matches no area rule, or the diff is empty, THEN the system SHALL select every suite, except that an empty own diff requires no local command.

#### Scenario: unmapped path

Given a diff changing a path no area rule matches,
When the plan is computed,
Then every suite is selected.

### PLAN-SELECT-4: Committed changes only

The system SHALL compute the plan, the local results and the proof from the committed diff between the base and the head, with `splice.py plan` warning about and listing uncommitted changes and untracked files.

#### Scenario: new test file not committed

Given a Lead with an untracked new test file,
When it runs `splice.py plan`,
Then the result warns and lists the file under `untracked`, and the plan does not include it.

## Local proof
Status: implemented

### PLAN-LOCAL-1: Local results gate proof, queue and complete

IF any local command the test plan selects for the Lead's own diff has no recorded result for the exact head and base with at least one passed check and none failed, THEN `proof`, `queue` and `complete` SHALL refuse.

#### Scenario: missing required command

Given a diff that selects a suite with a local command,
When the Lead runs `proof` without a passing result for that command,
Then `proof` refuses with `invalid-plan` naming the command.

### PLAN-LOCAL-2: A new commit needs new results

IF the recorded local results name a head or base other than the current own diff's, THEN the system SHALL treat them as missing.

#### Scenario: commit after testing

Given passing local results for head A,
When the Lead commits head B and runs `proof` with the same results,
Then `proof` refuses until the commands are run and recorded for head B.

## Narrowing
Status: implemented

### PLAN-NARROW-1: Project narrowing command

WHERE a suite with a `local` stage has a `narrow` command, the system SHALL run it in the checkout with the changed paths on standard input and `SPLICE_BASE`, `SPLICE_HEAD`, `SPLICE_ISSUE`, `SPLICE_SUITE`, `SPLICE_AREAS` and `SPLICE_SUITES` in its environment, and require the commands it prints, or the test files it prints in place of `{files}` in the suite's local command.

#### Scenario: affected tests only

Given a suite whose local command is `npx playwright test {files}` and whose narrow command prints two test files,
When the Lead runs `splice.py plan`,
Then the local command lists exactly those two files.

### PLAN-NARROW-2: Nothing printed means nothing to run

WHEN a suite's `narrow` command prints nothing, the system SHALL require no local command for that suite.

#### Scenario: unaffected suite

Given a narrow command that prints nothing for a documentation change,
When the Lead runs `splice.py plan`,
Then that suite has no local command in the plan.

### PLAN-NARROW-3: A failing narrow is never guessed

IF a `narrow` command exits nonzero, THEN the system SHALL report the plan unavailable rather than guess the commands.

#### Scenario: broken selector

Given a narrow command that exits 1,
When the Lead runs `splice.py plan` or `proof`,
Then the plan is unavailable, naming the suite and the command's last output line.

## Seeing the plan
Status: implemented

### PLAN-SHOW-1: The plan for a diff

WHEN a Lead runs `splice.py plan` in its worktree, the system SHALL show the head and base, the areas the diff touches, the local commands to run, the PR suites and jobs, the full suites and the `commands` entries of the proof results file, without writing anything.

#### Scenario: before proof

Given a committed diff selecting one local suite and two PR suites,
When the Lead runs `splice.py plan`,
Then the result lists the local command, both PR suites with their jobs, the full suites and one proof command entry naming the head and base.

### PLAN-SHOW-2: Dry run on sample paths

WHEN `splice.py plan --explain [PATH ...]` runs, the system SHALL print, for each given path or, by default, for a docs file, an unmapped path and one path per area rule and per adding rule, its area and the suites, PR jobs, full suites and local commands it selects, plus every suite a full run runs.

#### Scenario: reviewing a new plan

Given a draft test plan with three area rules,
When `splice.py plan --explain` runs without paths,
Then the output has a sample for each rule, a docs file and an unmapped path, and a `full_run` entry listing every full suite.

## Drafting from existing workflows
Status: approved

### PLAN-SHOW-3: Test suites, not control jobs

WHEN `splice.py plan --propose` runs, the system SHALL draft suites from the repository's test jobs, excluding control jobs (scope, gate, select, tag-preview, dashboard and digest) and SPLICE's own jobs, with stages `pr` and `full` when their workflow runs on pull requests and `full` otherwise, and each workflow's pull request path filters as an area rule for its suites.

#### Scenario: adopting a repository

Given a repository whose `test.yml` runs job `unit` on pull requests filtered to `src/`,
When `splice.py plan --propose` runs,
Then the draft has a suite `unit` with stages `pr` and `full` and an area rule for `src/` selecting it.

#### Scenario: control jobs alongside tests

Given a workflow with a test job `unit`, control jobs scope, gate, select, tag-preview, dashboard and digest, and calls to SPLICE's reusable workflows,
When `splice.py plan --propose` runs,
Then only the test job contributes a suite; none of the control or SPLICE jobs becomes a suite.

#### Scenario: full-only tests

Given a scheduled workflow with a test job `scale` that does not run on pull requests,
When `splice.py plan --propose` runs,
Then the draft's `scale` suite has only the `full` stage.

### PLAN-SHOW-4: Preserve existing suite grouping

WHEN workflow job `if:` conditions express existing suite grouping, `splice.py plan --propose` SHALL preserve those suite names and their job membership in the draft.

#### Scenario: two jobs in one suite

Given jobs `unit-a` and `unit-b` whose `if:` conditions both test `contains(needs.scope.outputs.suites, 'python-unit')`,
When `splice.py plan --propose` runs,
Then the draft has one suite `python-unit` containing both jobs, rather than separate suites named after the jobs.

#### Scenario: one job serving multiple suites

Given a job `tests` whose `if:` condition selects it for either suite `unit` or suite `integration`,
When `splice.py plan --propose` runs,
Then the draft preserves both suite names with `tests` in each suite's jobs.

### PLAN-SHOW-5: Real candidate local commands

WHEN `splice.py plan --propose` notes candidate local commands, it SHALL use actual test-running commands from the workflow steps, not telemetry or report commands.

#### Scenario: reporting follows the tests

Given a test job that runs `pytest tests/unit` followed by telemetry and report steps,
When `splice.py plan --propose` runs,
Then its candidate local command is `pytest tests/unit`, not a telemetry or report command.

### PLAN-SHOW-6: Propose the repository's runner

WHEN `splice.py plan --propose` runs, it SHALL propose `ci.runsOn` from the existing workflows' `runs-on` setting.

#### Scenario: self-hosted runner labels

Given test jobs whose workflows use `runs-on: [self-hosted, linux, x64]`,
When `splice.py plan --propose` runs,
Then the proposed `ci.runsOn` is `["self-hosted", "linux", "x64"]`.

#### Scenario: hosted runner label

Given test jobs whose workflows use `runs-on: ubuntu-latest`,
When `splice.py plan --propose` runs,
Then the proposed `ci.runsOn` is `ubuntu-latest`.

### PLAN-SHOW-7: Explain code-based path selection

WHERE path-based suite selection lives in repository code rather than workflow path filters, `splice.py plan --propose` SHALL note that the path selection lives in code rather than workflow path filters.

#### Scenario: selector script instead of workflow path filters

Given workflows without pull request path filters whose scope job calls repository code to select suites from changed paths,
When `splice.py plan --propose` runs,
Then the draft notes that path selection lives in code rather than workflow path filters.

## Verdicts and skipped jobs
Status: implemented

### PLAN-VERDICT-1: Per-suite verdicts

WHEN a job of a selected suite succeeds and either reports a verdict for that suite in its `verdicts` output or is shared by several suites, the gate SHALL require that verdict to be `pass`.

#### Scenario: one job, two suites

Given a job running suites `browser` and `scale` that succeeds reporting `{"browser": "pass", "scale": "fail"}`,
When both suites are selected,
Then the gate fails naming `scale`.

### PLAN-VERDICT-2: Accepted skips

IF a job of a selected suite was skipped, THEN the gate SHALL accept it only when the suite lists it in `skippable` or a sibling job of the suite succeeded and reported `pass` for the suite.

#### Scenario: second shard skipped

Given a suite with jobs `shard-1` and `shard-2`, where `shard-1` reported `pass` for the suite and `shard-2` was skipped,
When the gate runs,
Then the suite passes.

### PLAN-VERDICT-3: Exempt on targeted runs

WHILE a run is targeted, the gate SHALL NOT require the selected suites' jobs listed in `exemptWhenTargeted`.

#### Scenario: coverage job on a targeted run

Given a suite whose coverage job is listed in `exemptWhenTargeted`,
When a targeted run of that suite skips the coverage job,
Then the gate passes for that suite.

## Project scope output
Status: implemented

### PLAN-SCOPE-1: Project command in the scope job

WHERE `ci.scopeCommand` is configured, the scope job SHALL run it with a JSON object holding `mode`, `paths`, `areas`, `suites`, `candidate`, `base` and `targeted` on standard input, and expose the JSON object it prints as the scope output `project`, which is `{}` without a command.

#### Scenario: shard matrix

Given a scope command that prints `{"ui_matrix": [1, 2]}`,
When the fast gate's scope job runs,
Then the scope output `project` holds that object for later jobs to read.

### PLAN-SCOPE-2: A failing scope command fails the scope

IF `ci.scopeCommand` exits nonzero or prints anything but one JSON object, THEN the scope job SHALL fail, naming the reason.

#### Scenario: invalid output

Given a scope command that prints plain text,
When the scope job runs,
Then the scope job fails and the gate blocks the pull request.

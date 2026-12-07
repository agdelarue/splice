# CI

SPLICE uses ordinary GitHub Actions with no custom actions or external services. The repository's workflows are
thin: their SPLICE jobs call SPLICE's reusable workflows (`agdelarue/splice/.github/workflows/splice-*.yml`) at the
tag the repository pins (`v<spliceVersion>`). Each reusable workflow checks out the repository and SPLICE at its own
commit, and runs `splice.py` from that SPLICE checkout, so CI runs exactly the SPLICE release the repository pins
(and refuses when the tag and `spliceVersion` differ). Your own jobs sit beside SPLICE's in the same files. GitHub names
a called job `<caller job> / <called job>`, so the gate check is `gate / CI gate`.

**Runners.** A called job runs where the reusable workflow says, not where the caller runs, so every SPLICE reusable
workflow takes a `runs-on` input: a runner label (default `ubuntu-latest`) or a JSON list of labels for self-hosted
runners, such as `'["self-hosted", "linux"]'`. Set `ci.runsOn` in `.github/splice/config.json` (a label or a list):
setup renders it into every SPLICE call and the seeded project job, and `splice.py doctor` (`workflow-runners`)
checks every SPLICE call passes it. Your own jobs choose their own `runs-on`.

| SPLICE reusable workflow | Called by | Runs |
|---|---|---|
| `splice-scope.yml` | `pr-merge.yml` job `scope` | `splice.py ci scope`: outputs `suites` (JSON list), `areas`, `candidate`, `base`, `mode`, `targeted`, `project` |
| `splice-specs.yml` | `pr-merge.yml` job `specs` | `splice.py specs --base <base>` |
| `splice-gate.yml` | `pr-merge.yml` job `gate`, with `needs: ${{ toJSON(needs) }}` | `splice.py ci aggregate` |
| `splice-full-select.yml` | `preview-release.yml` job `select` | `splice.py ci full-candidate` |
| `splice-preview-tag.yml` | `preview-release.yml` job `tag-preview` | `splice.py ci preview-tag` |
| `splice-full-failure.yml` | `preview-release-check.yml` job `report` | `splice.py ci full-failure` |
| `splice-bless.yml` | `preview-release-bless.yml` job `bless` | `splice.py ci bless-candidate`, then `bless` |
| `splice-learnings.yml` | `learnings-digest.yml` job `digest` | `splice.py learnings` |
| `splice-dependency-dashboard.yml` | `dependency-dashboard.yml` job `dashboard` | Renovate, report-only |

A called workflow never gets more permissions than its caller job grants, so each seeded caller job states the
permissions its SPLICE workflow needs. Six seeded workflows:

| Workflow | File | Does |
|---|---|---|
| PR Merge | `pr-merge.yml` | The PR fast gate: `scope` → selected suites → `gate`; also called by Preview Release on an exact commit |
| Preview Release | `preview-release.yml` | Full runs of the default branch head; tags green commits as previews |
| Preview Release Check | `preview-release-check.yml` | Files or updates the failure contract when a full run fails |
| Preview Release Bless | `preview-release-bless.yml` | Releases a qualifying preview, without rerunning tests |
| Learnings Digest | `learnings-digest.yml` | Daily: gathers closure learnings into one issue for triage |
| Dependency Dashboard | `dependency-dashboard.yml` | Report-only Renovate dashboard for [dependency upkeep](dependencies.md), SPLICE releases included |

Two kinds of validation, each with one job:

| | PR fast gate | Full run |
|---|---|---|
| Runs on | One promoted PR at a time | The default branch head, at most once per interval |
| Runs | The fast suites the PR's diff selects | Every suite, including full-only ones |
| Decides | Whether the PR may merge (`CI gate`) | Whether the commit becomes a preview you can release |
| Waits for the other | Never | Never |

## Single CI lane

Only one open PR to the default branch runs CI at a time. The queue is code inside the lifecycle CLIs, not a
workflow and not an agent procedure: every mutating `splice.py assistant`/`splice.py lead` command first runs one
queue step with your authenticated `gh`, under a host-wide lock, and `splice.py lead watch` repeats them.

```mermaid
flowchart LR
    Q["Lead: queue<br/>(proven head)"] --> W["Stamped draft PR<br/>waiting"]
    W -->|"slot free,<br/>oldest first"| P["Promote: merge default<br/>branch, mark ready"]
    P --> C{"CI gate"}
    C -->|"green"| M["Premerge, merge,<br/>close issue"]
    C -->|"red / cancelled"| R["Release: draft,<br/>back to Running"]
```

| Rule | Detail |
|---|---|
| Entry | Only a current-head `queue` stamp (a commit status written by the engine, naming its checkpoint) authorizes promotion. A hand-added `queued-for-ci` label is removed; a non-draft PR without a reservation has its run cancelled and is drafted. |
| Order | Fixes for an open full-CI failure first, then the oldest first-opened PR (PR number breaks ties). Rework keeps the PR's age but leaves the line until queued again. |
| Promotion | Merges the current default branch into the PR without changing its own diff, pushes, reserves the slot (`<prefix>/slot` status) and marks the PR ready, which starts the fast gate. |
| Settlement | Green: premerge checks the exact head, base, contract revision and run subject, then merges and closes the issue. Red, cancelled, a conflict, a premerge refusal or a pause: the PR is released to Running with the evidence, and the next PR is promoted in the same step. |
| Proof | Proof binds to the PR's own diff. A clean merge of the default branch keeps it valid; only fresh CI is needed. |
| Freeze | With an open full-CI failure issue and two consecutive failed full runs, the latest after the issue, ordinary promotions freeze; failure fixes proceed. |
| Waiting | Progress happens on the next CLI command or `watch`. An absent run is pending, not failed. No stuck-PR timer. |
| Runner outage | Self-hosted runners only. When the holder's run was cancelled with every cancelled job unclaimed, and the repository's registered runners for those labels are all offline, the step keeps the slot, reruns the same run (it starts when a runner returns) and comments once per attempt on the open `ci-runner-failure` issue, or opens one. `status` and `watch` report `ci-host-offline`. Jobs on GitHub-hosted labels never match, so their cancellations release as usual. |

The PR CI run name records the tested subject: `#<issue> · PR <pr> · <full head sha>/<full base sha>`, with the
issue taken from the head branch, which `queue` names exactly after the issue number.

### Why serialize CI when Leads work in parallel?

Leads build and prove in parallel; only the final check is serialized. Each PR is tested on top of the current
default branch, so a green run is proof of what will actually merge. Parallel PR runs would race: each merge makes
the others' results stale, and their runs get cancelled or rerun mid-flight. One slot means no wasted runs, no
merge skew, and a red run that clearly belongs to one PR.

### Single CI lane or GitHub merge queue?

GitHub's merge queue gives the same guarantee server-side, but it is available only for public repositories owned
by organizations and for private organization repositories on GitHub Enterprise Cloud. The single CI lane works on
any plan, including personal repositories, using your own `gh` login and no extra token. An opt-in mode that hands
the lane to GitHub's merge queue where it is available is tracked in
[#1](https://github.com/agdelarue/splice/issues/1).

## PR fast gate

```mermaid
flowchart LR
    PR["Promoted PR"] --> S["CI scope: classify<br/>the full diff"]
    S --> J["Selected fast<br/>suite jobs"]
    J --> G["CI gate<br/>(always runs)"]
    S --> G
```

| Job | Behavior |
|---|---|
| Triggers | `pull_request` types `opened`, `synchronize`, `reopened`, `ready_for_review`. On drafts, `scope` and `gate` skip, so every dependent job skips without allocating a runner. |
| `scope` | SPLICE's `splice.py ci scope` maps every changed path (both sides of renames) to an area and outputs the selected suites, candidate and base. A PR never selects full-only suites. |
| Suite jobs | Yours (and SPLICE's `specs`): `needs: scope`, run when their suite is selected: `if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`, on `${{ inputs.ref \|\| github.sha }}`. |
| `gate` | SPLICE's `splice.py ci aggregate`, given the caller's `toJSON(needs)`, fails unless `scope` and every job of every selected suite succeeded. A selected job that failed, was canceled or is missing blocks, and so does a configured job missing from its `needs`. A skipped job blocks unless the plan allows it (see [skipped jobs](#skipped-jobs)). |

Protect the default branch with the single required check **gate / CI gate** (`ci.gateJob`). Individual jobs come
and go with scope; the gate's name stays stable. No label, comment or agent decision can waive it.

## Test plan

The test plan is `ci.suites` in `.github/splice/config.json`. Each suite says how a Lead runs it locally, which CI
jobs run it, and at which stages it must pass; path rules pick the suites a diff needs. SPLICE enforces all three
stages from the same plan:

| Stage | Where | Enforced by |
|---|---|---|
| `local` | The Lead's worktree, before `proof` | `proof`, `queue` and `complete` refuse until every local command the diff selects has a recorded passing result for that exact head and base |
| `pr` | The PR fast gate, for the suites the diff selects | `gate / CI gate` requires every selected suite's jobs (and their per-suite verdicts) |
| `full` | Every full run of the default branch head | The gate of the full run requires every full suite; only such a run tags a preview, and bless releases only its preview |

```json
"ci": {
  "workflow": ".github/workflows/pr-merge.yml",
  "fullWorkflow": ".github/workflows/preview-release.yml",
  "workflowAliases": [],
  "fullWorkflowAliases": [],
  "gateJob": "gate / CI gate",
  "alwaysJobs": ["scope"],
  "suites": {
    "lint":    {"jobs": ["lint"], "stages": ["pr", "full"]},
    "unit":    {"jobs": ["test"], "stages": ["local", "pr", "full"], "local": "npm test"},
    "specs":   {"jobs": ["specs"], "stages": ["pr", "full"]},
    "audit":   {"jobs": ["dependency-audit"], "stages": ["pr", "full"]},
    "browser": {"jobs": ["vm-lane"], "stages": ["local", "full"],
                "local": "npx playwright test {files}", "narrow": "node tools/affected-e2e.js"},
    "scale":   {"jobs": ["vm-lane"], "stages": ["full"]},
    "image":   {"jobs": ["image"], "stages": ["full"]}
  },
  "fullRunIntervalHours": 4,
  "areas": {"specs": ["specs"], "docs": [], "web": ["lint", "unit", "browser", "specs"], "full": ["*"]},
  "areaRules": [
    {"area": "full", "paths": [".github/workflows/", ".github/splice/"]},
    {"area": "web", "paths": ["web/"]},
    {"area": "specs", "paths": ["docs/"]},
    {"area": "docs", "paths": ["research/", "*.md"]},
    {"paths": ["package-lock.json", "*/package-lock.json", "uv.lock"], "add": ["audit"]}
  ]
}
```

- **Suites.** `jobs`: the workflow job ids that run the suite; every one must be in the gate's `needs`. `stages`:
  one or more of `local`, `pr`, `full`. `local`: the shell command a Lead runs, required exactly when the suite has a
  `local` stage. A suite running in CI (`pr` or `full`) needs jobs; a `local`-only suite needs none.
- **Selection by changed files.** Each path takes the area of the first `areaRules` entry with an `area` that
  matches it; `areas` maps an area to its suites (`"*"`: every suite). Every matching rule's `add` adds suites on top
  of the path's area: above, a lock file changed under `web/` selects the web suites and `audit`. An unmapped path,
  or an empty PR diff, selects every suite. Each stage then keeps the selected suites it runs: the PR gate the `pr`
  ones, the Lead the `local` ones (an empty own diff requires no local command). Full runs run every `full` suite.
- **Patterns.** A pattern ending in `/` is a prefix, a pattern with `*?[` is a glob over the whole path (`*` crosses
  directories), anything else is an exact path.
- **Narrowing a local suite (optional).** `narrow`: a project command, such as an import-graph selector, run in the
  checkout with the changed paths on standard input (one per line) and `SPLICE_BASE`, `SPLICE_HEAD`, `SPLICE_ISSUE`
  and `SPLICE_SUITE` in its environment. It prints, one per line, the exact commands to run for that suite, or, when
  the suite's `local` command contains `{files}`, the test files to put there (smoke tests included if the project
  wants them). Printing nothing means that suite needs no local run for this diff; a failing `narrow` makes the plan
  unavailable rather than guessed. Without `narrow`, the suite's whole local command runs.
- **Narrowing input.** `narrow` also gets `SPLICE_AREAS` (JSON: each changed path → its area, `unmapped` for none)
  and `SPLICE_SUITES` (JSON: every suite the diff selects), so it never re-derives the area rules.
- **Committed changes only.** The plan, the local results and `proof` cover the committed diff from the base to the
  head: uncommitted changes and untracked files are not in it. `splice.py plan` warns and lists them (`untracked`);
  commit what belongs to the delivery, then plan again.
- **Test reports (optional).** `junit`: for each job of the suite, the names (globs) of the JUnit XML artifacts it
  uploads, for example `{"vm-lane": ["playwright-report-*"]}`. A full-run failure contract then lists each failing
  test of the jobs that failed, with the job that produced it.
- **A job reporting several suites.** One job may run several suites, like the `vm-lane` above. It reports a verdict
  per suite as a job output, `verdicts`, a JSON object such as `{"browser": "pass", "scale": "fail"}`. The gate
  requires the job to succeed and to report `pass` for every selected suite it runs; a missing verdict fails. A job
  that belongs to one suite may report `verdicts` too.
- <a id="skipped-jobs"></a>**Skipped jobs.** Projects skip jobs on purpose, for example a second shard a small diff
  does not need. The gate accepts a skipped job of a selected suite when the suite lists it in `skippable`
  (`"skippable": ["vm-lane-2"]`), or when a sibling job of the suite succeeded and reported `pass` for the suite in its
  `verdicts`. `exemptWhenTargeted` lists jobs not required at all on a targeted run (scope output `targeted`: an
  exact-commit run limited to some suites), such as a coverage job. A failed or canceled job still blocks.
- **Project scope output (optional).** `ci.scopeCommand`: a project command run inside the `scope` job (on the
  configured runner, in the repository checkout) when projects need more than the suites from the same selection,
  such as a shard matrix or runner requirements. It reads a JSON object on standard input (`mode`, `paths`, `areas`
  as path → area, `suites`, `candidate`, `base`, `targeted`) and prints a JSON object, exposed as the scope output
  `project` (`{}` without a command): `fromJSON(needs.scope.outputs.project).ui_matrix`.- Research-only PRs (the [research](specs.md#research) root) select the `docs` area, which runs no suites.
- The earlier form still works: `"suites": {"unit": ["test"]}` with `fullOnlySuites` (stage `full` only) and
  `localCommands` (suite → local command, adding the `local` stage).

To add a suite: add its job to `pr-merge.yml` beside SPLICE's jobs, with `needs: scope`,
`if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')` and a checkout of `${{ inputs.ref || github.sha }}`;
add the job to the gate's `needs`; add the suite to `ci.suites` with its stages and local command, and to the
relevant `areas`.

Setup seeds two suites: `checks` (the detected test command, at every stage when one is found) and `specs` (SPLICE's
spec check, `splice.py specs`, against the PR's base, at `pr` and `full`), so the gate covers the
[specs](specs.md). The `specs` area (`docs/`) selects it; an area that holds spec-marked tests should list it too,
and unmapped paths select it like every other suite. An exact-commit run checks structure only.

### The plan for a diff

A Lead runs `splice.py plan` in its worktree before `proof`. It shows the head and base, the areas the diff touches,
the local commands to run (narrowed), the PR suites and jobs CI will run, and the full suites, plus `proof_commands`:
the `commands` entries of the proof results file, each naming the command, head and base. Run every local command,
fill in `passed`, `failed` and `duration_seconds`, and record them with `proof --results FILE`. A result counts only
for the exact head and base it names, with at least one passed check and none failed; any new commit means
planning and running again. `splice.py lead status` shows the same local commands.

### Adopting on an existing repository

`splice.py doctor` checks the test plan (`test-plan`): `ci.suites` exists, the configuration is valid, at least one suite runs locally,
every job the gate depends on belongs to a suite, every suite has a stage, every local suite has a command, and each
`narrow` command exists. Doctor also checks the wiring in `pr-merge.yml`: every suite job is in the gate's `needs`
(`gate-needs`), needs `scope` and runs only when its suite is selected (`scope-control`), checks out the candidate
(`candidate-checkout`), and the plan's `skippable`, `exemptWhenTargeted` and `scopeCommand` names exist
(`plan-references`); and that the default branch requires exactly the gate (`required-check`).

`splice.py plan --explain [PATH ...]` is the dry run to review with the human before any PR: for each path (default:
a docs file, an unmapped path, and one path per area rule and per rule adding suites) it prints the area and the
suites, PR jobs, full jobs and local commands it selects, plus `full_run`, every full suite. A full run always runs
every full suite; per path, `full` lists the selected suites that also run in full runs.

`splice.py plan --propose` drafts a plan from the repository's workflows for the human to
review: each job (other than SPLICE's) becomes a suite, with stages `pr` and `full` when its workflow runs on pull
requests and `full` otherwise; each workflow's `pull_request` path filters become an area rule for its suites; each
job's last `run:` step is noted as a candidate local command.

## Renaming a workflow

Runs are recognized by file path, so a rename takes three steps, each merged through the queue:

| Step | Change | Why |
|---|---|---|
| 1. Announce | Add the new path to `workflowAliases` (or `fullWorkflowAliases`) | Runs under the new file are recognized as soon as the rename merges |
| 2. Rename | `git mv` the file, update `name:` and references to it (Preview Release calls PR Merge; Preview Release Check triggers on Preview Release's display name), and swap `workflow` with the alias | The queue keeps recognizing the in-flight PR runs under both names |
| 3. Retire | Remove the old path from the aliases | Once no PR run under the old file is unfinished; for Preview Release, once every preview made under it is released or no longer wanted |

A repository whose workflows still carry earlier SPLICE names (`ci.yml`, `full-ci.yml`, `full-ci-failure.yml`,
`bless.yml`) keeps them configured in `config.json`; rename them with these steps when convenient.

## Full runs and previews

`preview-release.yml` validates the default branch head with every suite and tags each green commit as a preview.

```mermaid
flowchart LR
    T["Push to default branch<br/>or hourly tick"] --> S{"Untested head,<br/>interval elapsed?"}
    S -->|"no"| X["Cancel the run"]
    S -->|"yes"| V["PR Merge on the exact<br/>commit, every suite"]
    V -->|"green"| P["Tag v X.Y.Z-preview.N"]
    V -->|"red"| F["File or update the<br/>failure contract"]
```

- **Selection** (`full-candidate`): the head is skipped if it is no longer the default-branch head, a full run
  already tested that exact commit, or the last full run started less than `fullRunIntervalHours` ago; the next push
  or hourly tick picks it up. Nothing sleeps on a runner waiting for the interval. A run that skips cancels itself
  (its `select` job has `actions: write`) with a warning naming the reason, so it never shows green with nothing
  tested; cancelled runs count as no validation, tag nothing and are never reported as failures.
- **Targeted runs**: a manual dispatch with a suite subset is named `Targeted CI` and never tags a preview.
- **Previews**: `preview-tag` tags the exact validated commit `v<next>-preview.<n>`, counting toward the version
  bump recorded on the latest release (minor by default). Tagging is idempotent per commit.
- **Qualifying for release**: a preview's run must be an untargeted full run whose `CI gate` and every validation
  job succeeded.

## Releases: bless a preview

`preview-release-bless.yml` (manual dispatch) releases a preview without running tests. It refuses unless that
preview's own full run passed every suite, full-only ones included, and names the newest preview that qualifies
instead. It tags the exact commit `vX.Y.Z` and publishes a GitHub Release with generated notes. An existing tag is
never moved.

```bash
gh workflow run preview-release-bless.yml -f preview=v1.4.0-preview.3 -f bump=minor
```

Creating a tag on a commit whose workflow files differ from every branch tip needs a token with `workflows`
permission. Set the `SPLICE_RELEASE_TOKEN` secret (a fine-grained token or app token with contents and workflows write,
and actions read) if the default `GITHUB_TOKEN` is refused; the workflows fall back to `GITHUB_TOKEN` otherwise.

## Full-run failures

`preview-release-check.yml` runs when a push or scheduled full run fails (never on success, skip or cancellation).
There is one failure contract per newest preview tag: a failure since the same newest preview comments on its open
`ci-full-failure` contract; otherwise the reporter files a new one from SPLICE's reviewed contract template
(`skills/splice-cli/assets/full-ci-failure.md` in the plugin), with the run link, tested commit, the range since the
newest preview, failed jobs and candidate commits. When suites name their JUnit artifacts (`junit` in the
[test plan](#test-plan)), it also lists each failing or erroring test of the failed attempt with its suite and job,
and keeps only the candidate commits whose diffs select a failing suite or touch a failing test's file. A test report
that cannot be read is named in the contract, never silently dropped. The contract is an `afk-fix`. Its revert rule
is the project's: with `ci.revertAfterMinutes` (for example `30`), the Lead reverts the identified culprit when no
fix-forward is merged within that many minutes of identification; without it, the culprit is reverted once identified
unless a local, obvious fix-forward is ready. Its Tier and Budget is `medium` (or
the first configured tier) with that tier's budget maximum (800 without execution profiles). It is the only automated
contract writer, and the filed contract passes the same validation as any other.

With the optional `SPLICE_PROJECT_TOKEN` secret (a token that can write issues and the delivery Project, whose
account is in `delivery.trustedAuthors`), the reporter also puts the contract it filed on the Project and approves it
to Ready (authority `full-failure-reporter`). Otherwise the Factory Assistant approves it and sets it Ready on pickup,
at low priority. A proven infrastructure or flaky cause that needs no repository change pauses the Lead toward the
Factory Assistant, which closes the issue. The Factory Assistant dispatches it on pickup, without waiting for a
per-issue go, and reports each dispatch to you; amending it needs your go. A PR that
closes it gets queue priority, and two consecutive failed full runs freeze ordinary promotions until it is fixed.

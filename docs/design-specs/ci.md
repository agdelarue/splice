---
type: design-spec
summary: "How SPLICE runs CI on GitHub Actions: the PR fast gate, full runs with previews, promoted releases and failure contracts."
covers: ["docs/product-specs/factory/ci-and-releases.md", "docs/product-specs/factory/test-plan.md", "docs/technical-specs/factory/ci-queue.md", "docs/technical-specs/factory/reusable-workflows.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md", "docs/technical-specs/factory/delivery-records.md"]
---

# CI

SPLICE uses ordinary GitHub Actions with no custom actions or external services. The repository's workflows are
thin: their SPLICE jobs call SPLICE's reusable workflows installed in the repository with the release it pins,
locally (`uses: ./.github/workflows/splice-<name>.yml`, never a SPLICE repository or tag), and those run the installed
`splice.py`. CI therefore never reaches SPLICE's repository: it works the same when SPLICE's repository is private or
unreachable. On a pull request, the scope job checks with the base's SPLICE that the SPLICE-owned files
(`.github/skills/splice-*`, `.github/workflows/splice-*.yml`, the agent, the instructions and the contract form) are
the base's, byte for byte, unless the pull request is an upgrade; and because a pull request's CI runs that pull
request's own workflow files, the queue's merge checks repeat the comparison with the default branch's SPLICE, and
an upgrade merges only at the head its Lead's proof verified against the release, so a hand edit or a pin moved
without its files never merges. Your own jobs sit beside SPLICE's in the same files. GitHub names a called job `<caller job> / <called job>`, so the gate check is
`gate / CI gate`. This page shows how to work with it; the rules are in
[CI and releases](../product-specs/factory/ci-and-releases.md) and [Test plan](../product-specs/factory/test-plan.md).

**Runners.** A called job runs where the reusable workflow says, not where the caller runs. Set `ci.runsOn` in
`.splice/config.json` to a runner label (default `ubuntu-latest`) or a list of labels for self-hosted runners,
such as `["self-hosted", "linux"]`: setup renders it into every SPLICE call and the seeded project job, and `doctor`
checks every SPLICE call passes it ([CI and releases](../product-specs/factory/ci-and-releases.md#runners)). Your own
jobs choose their own `runs-on`.

Seven seeded workflows call SPLICE's installed reusable workflows, each caller job granting the permissions its SPLICE workflow
needs. Which reusable workflow each calls, its inputs and outputs are in
[Reusable workflows](../technical-specs/factory/reusable-workflows.md).

| Workflow | File | Does |
|---|---|---|
| PR Merge | `pr-merge.yml` | The PR fast gate: `scope` → selected suites → `gate`; also called by Preview Release on an exact commit |
| Preview Release | `preview-release.yml` | Full runs of the default branch head; tags green commits as previews |
| Preview Release Check | `preview-release-check.yml` | Files or updates the failure contract when a full run fails |
| Preview Release Manual Promote | `preview-release-manual-promote.yml` | Releases a qualifying preview, without rerunning tests |
| Preview Release Comment Promote | `preview-release-promote.yml` | Handles exactly `/promote` on a release-ready issue through the same release checks |
| Learnings Digest | `learnings-digest.yml` | Daily: gathers closure learnings into one issue for triage |
| Dependency Dashboard | `dependency-dashboard.yml` | Lists updates, SPLICE releases included; automatically files or refreshes Draft ecosystem upgrade contracts for [dependency upkeep](dependencies.md), except SPLICE's own upgrades |

Dependency contract publishing needs the repository secret `SPLICE_PROJECT_TOKEN`, passed to the dashboard's
reusable workflow as `project_token`, belonging to a `delivery.trustedAuthors` account with issues and delivery
Project write access. Renovate credentials remain detection-only. If publishing cannot identify a trusted account
(including a forbidden account read with the job token), it refuses explicitly with `SPLICE_PROJECT_TOKEN` guidance
before changing any contract. Doctor recommends setting the secret or wiring it when missing, without failing
readiness; an unreadable secret-name list is reported as unknown, not as a missing secret.

Two kinds of validation, each with one job:

| | PR fast gate | Full run |
|---|---|---|
| Runs on | One promoted PR at a time | The default branch head, at most once per interval |
| Runs | The fast suites the PR's diff selects | Every suite, including full-only ones |
| Decides | Whether the PR may merge (`CI gate`) | Whether the commit becomes a preview you can release |
| Waits for the other | Never | Never |

## Single CI lane

Only one open PR to the default branch runs CI at a time. The queue is code inside the lifecycle CLIs, not a
workflow and not an agent procedure: ordinary mutating `splice.py assistant`/`splice.py lead` commands run one
queue step after their checks with your authenticated `gh`, while `splice.py lead watch` repeats steps.

```mermaid
flowchart LR
    Q["Lead: queue<br/>(proven head)"] --> W["Stamped draft PR<br/>waiting"]
    W -->|"slot free,<br/>oldest first"| P["Promote: merge default<br/>branch, mark ready"]
    P --> C{"CI gate"}
    C -->|"green"| M["Premerge, merge,<br/>close issue"]
    C -->|"red / cancelled"| R["Release: draft,<br/>back to Working"]
```

In short: only a PR its Lead queued with current proof enters; fixes for an open full-run failure go first, then the
oldest PR; promotion merges the current default branch in and starts the fast gate; green merges after a premerge
check, anything else releases the PR to its Lead with the evidence and promotes the next one. A clean merge of the
default branch keeps the proof valid, two consecutive failed full runs freeze ordinary promotions, and a self-hosted
runner outage keeps the slot instead of failing the PR. The rules are in
[CI and releases](../product-specs/factory/ci-and-releases.md#single-ci-lane); slot, order, promotion, settlement and
outage handling in [CI queue](../technical-specs/factory/ci-queue.md).

**Planned delivery hold:** the queue skips a held entry and blocks merge even on green. An authorized check
already running keeps the slot until it finishes. Release then leaves the draft and evidence with the same
Lead in Input needed.

In the 0.40.0 kit, publishing under `hitl-explore` requires confirmation of the exact head,
retained work and exclusions. Even a clean merge that changes that head sends the PR back
for review and proof, freeing the lane rather than starting another run.

The PR CI run name records the tested subject: `#<issue> · PR <pr> · <full head sha>/<full base sha>`.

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

SPLICE's `scope` job maps every changed path to an area and outputs the selected suites; your suite jobs run only
when their suite is selected; SPLICE's `gate` job fails unless `scope` and every selected job succeeded. Drafts start
no runners. Protect the default branch with the single required check **gate / CI gate** (`ci.gateJob`): individual
jobs come and go with scope, the gate's name stays stable, and no label, comment or agent decision can waive it. See
[CI and releases](../product-specs/factory/ci-and-releases.md#pr-fast-gate).

## Test plan

The test plan is `ci.suites` in `.splice/config.json`. Each suite says how a Lead runs it locally, which CI
jobs run it, and at which stages it must pass: `local` (the Lead's worktree, before `proof`), `pr` (the PR fast gate)
and `full` (every full run of the default branch). Path rules pick the suites a diff needs. SPLICE enforces all three
stages from the same plan ([Test plan](../product-specs/factory/test-plan.md#suites-and-stages)).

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
    {"area": "full", "paths": [".github/", ".splice/"]},
    {"area": "web", "paths": ["web/"]},
    {"area": "specs", "paths": ["docs/"]},
    {"area": "docs", "paths": ["research/", "*.md"]},
    {"paths": ["package-lock.json", "*/package-lock.json", "uv.lock"], "add": ["audit"]}
  ]
}
```

Reading this example:

- **Suites.** `jobs` are the workflow job ids that run the suite, `stages` where it must pass, `local` the command a
  Lead runs. `browser` runs locally and in full runs; `scale` and `image` only in full runs.
- **Selection.** A path under `web/` takes the `web` area and selects its suites; a lock file changed there also adds
  `audit`. An unmapped path, or an empty diff, selects every suite. Research-only PRs (the
  [research](specs.md#research) root) select the `docs` area, which runs no suites
  ([Test plan](../product-specs/factory/test-plan.md#selection-by-changed-paths)).
- **Narrowing.** `narrow` is an optional project command, such as an import-graph selector, that prints the exact
  tests a diff needs, here substituted for `{files}`
  ([Test plan](../product-specs/factory/test-plan.md#narrowing)).
- **One job, several suites.** `vm-lane` runs both `browser` and `scale` and reports a verdict per suite. Jobs that
  legitimately skip, such as a second shard, are declared with `skippable` or `exemptWhenTargeted`
  ([Test plan](../product-specs/factory/test-plan.md#verdicts-and-skipped-jobs)).
- **More.** Optional `junit` artifact names make a full-run failure contract list each failing test, and
  `ci.scopeCommand` adds a project output to the `scope` job, such as a shard matrix
  ([Test plan](../product-specs/factory/test-plan.md#project-scope-output)).

Every key, its validation and the earlier job-list form are in
[Configuration](../technical-specs/factory/configuration.md#test-plan-keys).

Setup seeds two suites: `checks` (the detected test command, at every stage when one is found) and `specs` (SPLICE's
spec check, at `pr` and `full`), so the gate covers the [specs](specs.md). An area that holds spec-marked tests should
list `specs` too.

### Adding a suite

Add its job to `pr-merge.yml` beside SPLICE's jobs, then list it in the gate's `needs`:

```yaml
  lint:
    needs: scope
    if: contains(fromJSON(needs.scope.outputs.suites), 'lint')
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          ref: ${{ inputs.ref || github.sha }}
      - run: npm run lint
```

Then add the suite to `ci.suites` with its stages and local command, and to the relevant `areas`. `doctor` checks
the wiring ([Installation and doctor](../product-specs/factory/installation.md#adopting-a-repository-with-existing-ci)).

### The plan for a diff

A Lead runs `splice.py plan` in its worktree before `proof`: it shows the areas the diff touches, the local commands
to run (narrowed), the PR suites and jobs CI will run, and the full suites, plus the entries the Lead fills in with
each command's results. A result counts only for the exact head and base it names; any new commit means planning and
running again. Only committed changes are in the plan
([Test plan](../product-specs/factory/test-plan.md#local-proof)).

### Adopting on an existing repository

`/splice-init` follows the [adoption procedure](installation.md#adopting-a-repository-with-existing-ci). Two
views help you review it: `splice.py plan --propose` drafts a plan from your existing workflows, and
`splice.py plan --explain [PATH ...]` shows, for sample paths, the area and the suites, PR jobs, full jobs and local
commands each selects ([Test plan](../product-specs/factory/test-plan.md#seeing-the-plan)). `doctor` checks the plan and
its wiring in `pr-merge.yml` ([Installation and doctor](../product-specs/factory/installation.md#doctor)).

## Renaming a workflow

Runs are recognized by file path, so a rename takes three steps, each merged through the queue:

| Step | Change | Why |
|---|---|---|
| 1. Announce | Add the new path to `workflowAliases` (or `fullWorkflowAliases`) | Runs under the new file are recognized as soon as the rename merges |
| 2. Rename | `git mv` the file, update `name:` and references to it (Preview Release calls PR Merge; Preview Release Check triggers on Preview Release's display name), and swap `workflow` with the alias | The queue keeps recognizing the in-flight PR runs under both names |
| 3. Retire | Remove the old path from the aliases | Once no PR run under the old file is unfinished; for Preview Release, once every preview made under it is released or no longer wanted |

A repository whose PR and full workflows still carry earlier SPLICE names (`ci.yml`, `full-ci.yml`,
`full-ci-failure.yml`) keeps them configured in `config.json`; rename them with these steps when convenient.
Release naming is separate: `upgrade` previews and migrates legacy release caller names and calls, preserving
project jobs and settings together with the pin and the installed reusable workflows. Earlier names are migrated, not retained as
aliases; new files use only canonical names
([Reusable workflows](../technical-specs/factory/reusable-workflows.md#release-workflow-names-and-compatibility),
[Installation and doctor](../product-specs/factory/installation.md#release-workflow-naming-migration)).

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

A head already tested, or a run within `fullRunIntervalHours` of the last one, cancels itself with a warning; the
next push or hourly tick picks it up. A manual dispatch with a suite subset is a `Targeted CI` run and never tags a
preview. See [CI and releases](../product-specs/factory/ci-and-releases.md#full-runs-and-previews).

## Releases: promote a preview

Comment exactly `/promote` on the release-ready notification issue to promote its named preview. The separate
Preview Release Comment Promote workflow (`preview-release-promote.yml`, calling `splice-promote.yml`) handles the
comment. Preview Release Manual Promote (`preview-release-manual-promote.yml`, calling `splice-release-promote.yml`)
remains the manual fallback, with the same `preview` and `bump` inputs.

The manual dispatch releases a preview without running tests, only when that preview's own
full run passed every suite, and names the newest preview that qualifies otherwise
([CI and releases](../product-specs/factory/ci-and-releases.md#releases)).

```bash
gh workflow run preview-release-manual-promote.yml -f preview=v1.4.0-preview.3 -f bump=minor
```

A release's version is a reviewed change: when the project keeps its version in files, list them in
`ci.versionFiles`, and promote refuses a preview whose commit does not already hold the release version there
([CI and releases](../product-specs/factory/ci-and-releases.md#release-version)). The bump lands in a PR first.

```json
"versionFiles": [{"path": "package.json", "key": "version"}]
```

Creating a tag on a commit whose workflow files differ from every branch tip needs a token with `workflows`
permission. Set the `SPLICE_RELEASE_TOKEN` secret (a fine-grained token or app token with contents and workflows write,
and actions read) if the default `GITHUB_TOKEN` is refused; the workflows fall back to `GITHUB_TOKEN` otherwise.

## Full-run failures

When a full run fails, `preview-release-check.yml` files an `afk-fix` contract (or comments on the open one for the
same newest preview) with the run, the tested commit, the failed jobs, the failing tests when suites name their JUnit
artifacts, and the candidate commits. The Assistant dispatches it on pickup and reports each dispatch to you; a PR
that closes it gets queue priority.

Two settings shape it:

- `ci.revertAfterMinutes` (for example `30`): how long a fix-forward may take before the Lead reverts the identified
  culprit.
- The optional `SPLICE_PROJECT_TOKEN` secret (a token that can write issues and the delivery Project, whose account is
  in `delivery.trustedAuthors`): the reporter then puts its contract on the Project and approves it to Approved itself.

The reporter is the only automated contract writer, and its contract passes the same validation as any other, with
Tier `standard` (or the first configured tier) at that tier's budget maximum. A cause proven to be infrastructure or a
flaky test, needing no repository change, pauses the Lead toward the Assistant, which closes the issue. The rules are
in [CI and releases](../product-specs/factory/ci-and-releases.md#full-run-failures).

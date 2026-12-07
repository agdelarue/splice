# CI

SPLICE uses ordinary GitHub Actions with no custom actions or external services. The repository's workflows are
thin: their SPLICE jobs call SPLICE's reusable workflows (`agdelarue/splice/.github/workflows/splice-*.yml`) at the
tag the repository pins (`v<spliceVersion>`). Each reusable workflow checks out the repository and SPLICE at its own
commit, and runs `splice.py` from that SPLICE checkout, so CI runs exactly the SPLICE release the repository pins
(and refuses when the tag and `spliceVersion` differ). Your own jobs sit beside SPLICE's in the same files. GitHub runs
a called job on the caller's runners and names it `<caller job> / <called job>`, so the gate check is
`gate / CI gate`. The project jobs default to `runs-on: ubuntu-latest`; change `runs-on` to use self-hosted or larger
runners.

| SPLICE reusable workflow | Called by | Runs |
|---|---|---|
| `splice-scope.yml` | `pr-merge.yml` job `scope` | `splice.py ci scope`: outputs `suites` (JSON list), `areas`, `candidate`, `base`, `mode`, `targeted` |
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
| `gate` | SPLICE's `splice.py ci aggregate`, given the caller's `toJSON(needs)`, fails unless `scope` and every job of every selected suite succeeded. A selected job that was skipped, canceled, failed or missing blocks; so does a configured job missing from its `needs`. |

Protect the default branch with the single required check **gate / CI gate** (`ci.gateJob`). Individual jobs come
and go with scope; the gate's name stays stable. No label, comment or agent decision can waive it.

## Configuring suites

`.github/splice/config.json`:

```json
"ci": {
  "workflow": ".github/workflows/pr-merge.yml",
  "fullWorkflow": ".github/workflows/preview-release.yml",
  "workflowAliases": [],
  "fullWorkflowAliases": [],
  "gateJob": "gate / CI gate",
  "alwaysJobs": ["scope"],
  "suites": {"lint": ["lint"], "unit": ["test"], "specs": ["specs"], "e2e": ["e2e"], "scale": ["load-test"]},
  "fullOnlySuites": ["e2e", "scale"],
  "fullRunIntervalHours": 4,
  "areas": {"specs": ["specs"], "docs": [], "frontend": ["lint", "unit", "specs"], "full": ["*"]},
  "areaRules": [
    {"area": "full", "paths": [".github/workflows/", ".github/splice/"]},
    {"area": "frontend", "paths": ["web/"]},
    {"area": "specs", "paths": ["docs/"]},
    {"area": "docs", "paths": ["research/", "*.md"]}
  ]
}
```

- `workflow`, `fullWorkflow`: the PR Merge and Preview Release files the queue, freeze, schedule, tagging and
  bless recognize. `*Aliases` lists other files that count as the same workflow during a rename.
- `suites`: suite name → workflow job ids. Every job must also be in the gate's `needs`.
- `fullOnlySuites`: slow suites that run only in full CI, never in the PR fast gate.
- `areas`: area → suites. `"*"` means every PR suite.
- `localCommands` (optional): suite name → the local command that runs it, for example
  `{"unit": "npm test", "lint": "npm run lint"}`. Required local proof: a Lead's `status` lists the commands for the
  suites its own diff selects, and `proof`, `queue` and `complete` refuse without a recorded passing result of each
  (at least one passed check, none failed). More local proof checks: [Local proof](#local-proof).
- `areaRules`: first match wins. A pattern ending in `/` is a prefix, a pattern with `*?[` is a glob over the whole
  path (`*` crosses directories), anything else is an exact path.
- An unmapped path or an empty diff selects **every** PR suite. Only mapped paths can narrow CI.
- Research-only PRs (the [research](specs.md#research) root) select the `docs` area, which runs no suites.

To add a suite: add the job to `pr-merge.yml` with `needs: scope` and its `if:` condition, add it to the gate's
`needs`, and add it to `suites` and the relevant `areas`.

Setup seeds a `specs` suite: job `specs` calls SPLICE's spec check (`splice.py specs`) against the PR's base, so the
gate covers the [specs](specs.md). The `specs` area (`docs/`) selects it; an area that holds spec-marked tests
should list it too (above, `frontend`), and unmapped paths select it like every other PR suite. An exact-commit run
checks structure only.

## Local proof

Before `proof`, a Lead runs the project's local proof commands its own diff selects and records each result; `proof`,
`queue` and `complete` refuse without a passing result of every one. Besides `ci.localCommands`, the project declares
them in `.github/splice/config.json`:

```json
"localProof": {
  "checks": [
    {"command": "npm test", "paths": ["web/"]},
    {"command": "uv run pytest tests/integration", "paths": ["src/storage/", "*.sql"]},
    {"command": "make lint"}
  ],
  "selector": null
}
```

- `checks`: each command with the path patterns that select it (patterns as in `areaRules`; no `paths`: any change).
- `selector` (optional): the project's own tooling, for example test impact analysis. It runs in the checkout with
  the changed paths on standard input, one per line, and `SPLICE_BASE`, `SPLICE_TIP` (empty for the working tree)
  and `SPLICE_ISSUE` in its environment, and prints the declared commands to run, one per line. It replaces the
  path-pattern selection; a command it prints that `checks` does not declare, or a failing selector, makes the
  commands unavailable rather than guessed.

`splice.py lead status` lists the selected commands under `local_proof` and in its `proof_template`.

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
newest preview, failed jobs and candidate commits. The contract is an `afk-fix`. Its Tier and Budget is `medium` (or
the first configured tier) with that tier's budget maximum (800 without execution profiles). It is the only automated
contract writer, and the filed contract passes the same validation as any other.

With the optional `SPLICE_PROJECT_TOKEN` secret (a token that can write issues and the delivery Project, whose
account is in `delivery.trustedAuthors`), the reporter also puts the contract it filed on the Project and approves it
to Ready (authority `full-failure-reporter`). Otherwise the Factory Assistant approves it and sets it Ready on pickup,
at low priority. A proven infrastructure or flaky cause that needs no repository change pauses the Lead toward the
Factory Assistant, which closes the issue. The Factory Assistant dispatches it on pickup, without waiting for a
per-issue go, and reports each dispatch to you; amending it needs your go. A PR that
closes it gets queue priority, and two consecutive failed full runs freeze ordinary promotions until it is fixed.

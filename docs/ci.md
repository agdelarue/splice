# CI

The kit uses ordinary GitHub Actions with no custom actions or external services. It works on any runner: the
template defaults to `runs-on: ubuntu-latest`; change `runs-on` to use self-hosted or larger runners.

## PR CI queue

Only one open PR to the default branch runs CI at a time, so PR runs never overlap or compete for runners.
Ready-to-validate PRs wait as **drafts labeled `queued-for-ci`**, oldest first. Draft events allocate no CI jobs;
marking a PR ready starts its checks.

```mermaid
flowchart LR
    O["Open PR as draft<br/>+ queued-for-ci"] --> W["wait-turn<br/>read-only"]
    W -->|"PR ahead"| W
    W -->|"your turn"| U["Merge default<br/>branch, push"]
    U --> M["mark-ready"]
    M -->|"waiting / yielded"| W
    M -->|"ready"| C["CI runs"]
    C -->|"green"| P["premerge →<br/>merge → unlabel"]
    C -->|"red"| R["Unlabel, back to draft,<br/>repair, relabel"]
    R --> W
```

| Rule | Detail |
|---|---|
| Who holds the turn | Any open non-draft PR to the default branch, regardless of age or label. Otherwise the oldest draft labeled `queued-for-ci`, by first-opened time (PR number breaks ties). Unlabeled drafts are outside the queue. |
| Waiting | `sdlc_ci.py wait-turn --pr N` only reads GitHub. It prints `waiting for PR #X` when the PR ahead changes and returns when two reads a few seconds apart both grant the turn. |
| Becoming ready | Only `sdlc_ci.py mark-ready --pr N --ref SHA`. It waits, bounded, for GitHub to show the pushed head and its finished draft run; re-checks the turn; marks ready; then checks twice that no older PR went non-draft. If one did, it returns to draft (label kept), cancels its own ready run and reports `yielded` (exit 3). Any failure after marking ready also returns to draft. |
| CI red | The Lead removes the label **before** returning to draft, freeing the turn during rework, and relabels when the fix is ready. Its first-opened age is kept. |
| Done | After merge, or if the PR closes unmerged, the label is removed. It is the only queue artifact on GitHub. |
| Stuck holder | The human resumes its Lead or returns that PR to draft. Offline runners pause the line. No stuck-PR timer, priority override or docs-only bypass. |

The queue is cooperative: it relies on Leads following it, not on a GitHub lock. A human who marks a PR ready
directly takes the turn, and queued PRs wait behind it. Nightly and release validation call `ci.yml` directly and
never queue.

## Pipeline

```mermaid
flowchart LR
    PR["non-draft PR to default branch"] --> S["CI scope: classify full base...head diff"]
    S --> J1["suite jobs (if selected)"]
    S --> J2["..."]
    J1 --> G["CI gate (always runs)"]
    J2 --> G
    S --> G
```

| Job | Behavior |
|---|---|
| Triggers | `pull_request` types `opened`, `synchronize`, `reopened`, `ready_for_review`. On drafts, `scope` and `CI gate` skip, so every dependent job skips without allocating a runner. |
| `CI scope` | `sdlc_ci.py scope` maps every changed path (both sides of renames) to an area and outputs the selected suites, candidate and base. |
| Suite jobs | Run when their suite is selected: `if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`. |
| `CI gate` | `if: always()` on non-drafts. `sdlc_ci.py aggregate` fails unless `scope` and every job of every selected suite succeeded. A selected job that was skipped, canceled, failed or missing blocks. It also fails if a configured job is not in its `needs`. |

Protect the default branch with the single required check **CI gate**. Individual jobs come and go with scope;
the gate's name stays stable.

The run name `CI <pr> <head-sha> <base-sha>` records the immutable tested subject. The premerge check reads it.

## Configuring suites

`.github/agentic-sdlc/config.json`:

```json
"ci": {
  "workflow": ".github/workflows/ci.yml",
  "gateJob": "CI gate",
  "alwaysJobs": ["scope"],
  "suites": {"lint": ["lint"], "unit": ["test"], "e2e": ["e2e"], "scale": ["load-test"]},
  "releaseOnlySuites": ["scale"],
  "areas": {"docs": [], "frontend": ["lint", "unit", "e2e"], "full": ["*"]},
  "areaRules": [
    {"area": "full", "paths": [".github/workflows/", ".github/agentic-sdlc/"]},
    {"area": "frontend", "paths": ["web/"]},
    {"area": "docs", "paths": ["docs/", "*.md"]}
  ]
}
```

- `suites`: suite name → workflow job ids. Every job must also be in the gate's `needs`.
- `releaseOnlySuites`: run only for release validation, never on PRs.
- `areas`: area → suites. `"*"` means every PR suite.
- `areaRules`: first match wins. A pattern ending in `/` is a prefix, a pattern with `*?[` is a glob over the whole
  path (`*` crosses directories), anything else is an exact path.
- An unmapped path or an empty diff selects **every** PR suite. Only mapped paths can narrow CI.

To add a suite: add the job to `ci.yml` with its `if:` condition, add it to the gate's `needs`, and add it to
`suites` and the relevant `areas`.

## Premerge

```bash
python3 .github/agentic-sdlc/scripts/sdlc_ci.py premerge --issue N --pr P --run R
```

Requires an open, non-draft, same-repository PR to the default branch; the run to be this PR's CI for the current
head; the recorded tested base to equal the current default-branch head; a successful `CI gate`; a PR that closes
only issue N (or has a `Refs #N` line); and a valid contract on issue N. It writes a keyed `ci-premerge` record on
the issue. A moved default branch means updating the branch and waiting for fresh CI. The ruleset's
"require branches to be up to date" setting enforces the same rule on the server.

## Releases

`release.yml` (manual dispatch from the default branch) takes an exact commit SHA and an optional tag:

1. `release-candidate` verifies the commit is reachable from the default branch.
2. The reusable `ci.yml` runs every suite, including release-only ones, against that commit.
3. With a tag and a successful gate, `publish` creates the tag on exactly that commit and a release with generated
   notes. An existing tag on another commit is never moved.

Later merges never retarget a selected candidate.

## Nightly full CI

`nightly.yml` runs once a day on the default branch head, skipping a commit that the last successful nightly run
already covered (`daily-candidate`). It calls `ci.yml` with every suite, including release-only ones.

A failed nightly run (never a successful, skipped or cancelled one) opens `[CI] Nightly full CI failed`, labeled
`nightly-ci-failure`, `bug` and `agent-intake`, with the run link, tested commit and failed jobs. If that issue is
already open, it adds a comment instead. Only that final job has `issues: write`. Triage: fix runner or
infrastructure faults directly; turn a real regression into a work contract for a Lead.

## Why not label-based skips

No label, comment or agent decision can waive the gate. Narrowing happens only through reviewed configuration of
path areas. Documentation-only diffs legitimately select no suites, and the gate still runs and passes on `scope`.

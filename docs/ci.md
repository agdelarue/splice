# CI

The kit uses ordinary GitHub Actions with no custom actions or external services. It works on any runner: the
template defaults to `runs-on: ubuntu-latest`; change `runs-on` to use self-hosted or larger runners.

## Pipeline

```mermaid
flowchart LR
    PR["pull_request to default branch"] --> S["CI scope: classify full base...head diff"]
    S --> J1["suite jobs (if selected)"]
    S --> J2["..."]
    J1 --> G["CI gate (always runs)"]
    J2 --> G
    S --> G
```

| Job | Behavior |
|---|---|
| `CI scope` | `sdlc_ci.py scope` maps every changed path (both sides of renames) to an area and outputs the selected suites, candidate and base. |
| Suite jobs | Run when their suite is selected: `if: contains(fromJSON(needs.scope.outputs.suites), '<suite>')`. |
| `CI gate` | `if: always()`. `sdlc_ci.py aggregate` fails unless `scope` and every job of every selected suite succeeded. A selected job that was skipped, canceled, failed or missing blocks. It also fails if a configured job is not in its `needs`. |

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

## Why not label-based skips

No label, comment or agent decision can waive the gate. Narrowing happens only through reviewed configuration of
path areas. Documentation-only diffs legitimately select no suites, and the gate still runs and passes on `scope`.

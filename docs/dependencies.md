# Dependency Upkeep

Keeps every dependency supported and free of known high and critical vulnerabilities, SPLICE itself included, using
the same contracts, Leads and queue as any other work. It is part of every install: setup seeds the dashboard
workflow and `renovate.json`, and `splice.py github-setup alerts` turns on Dependabot alerts.

**Why it matters:** dependency bots open PRs on their own schedule, outside your priorities, and each one competes
for CI. Here, detection is automated but every change is an `afk-deliver` contract: it is reviewed, proven and
merged through the queue like everything else, and only urgent security work skips the line.

## SPLICE is a dependency too

`spliceVersion` in `.github/splice/config.json` pins the SPLICE release, and `renovate.json` tracks it against
SPLICE's GitHub releases, so a newer SPLICE shows up on the dashboard like any other update. You can also ask the
SPLICE Factory Assistant to upgrade at any time. An upgrade is always a whole release: the Assistant shows the
release notes since your version and asks you to update your plugin (it keeps running each checkout's pinned
release); on your go, one contract's Lead moves the pin and every SPLICE workflow tag together in one PR and adapts
your project layer. Everyone working in the repository then updates their plugin: once `main` pins the new release, an
older plugin is refused with that instruction. SPLICE's code never lives in your repository, so an upgrade never has local changes to merge.

## Two tracks

```mermaid
flowchart LR
    A["Dependabot and<br/>malware alerts"] -->|"each Assistant turn"| S["Security issue"]
    D["Renovate dashboard<br/>(report only)"] -->|"release planning"| U["One upgrade issue<br/>per ecosystem"]
    S --> L["Lead delivers<br/>through the queue"]
    U --> L
```

| | Security | Upgrade |
|---|---|---|
| Trigger | An open Dependabot or malware alert, read by the Assistant each turn | Release planning: the Assistant reads the Dependency Dashboard |
| Unit | Malware and KEV alerts: one issue per triage. Other critical, high and medium alerts: one issue per triage. Low alerts join the next upgrade | One issue and PR per ecosystem (one lockfile or manifest family) with pending updates |
| Approval | The Assistant alone for malware and actively exploited (CISA KEV) fixes, dispatched on pickup and reported to you; you for everything else | You |
| Proof, before merge | The advisory no longer applies to the PR head's locks, or a recorded waiver | The ecosystem's tests pass; each major's upgrade-guide items are addressed; held items recorded in the PR |

Handling times run from the alert (or its KEV listing) to the fix on the default branch: malware within 1 day,
KEV 7 days, critical 14, high or unscored 30, medium 90, low 180 (normally the next upgrade issue).

## Detection

| Source | Setup | Behavior |
|---|---|---|
| Dependabot alerts | `splice.py github-setup alerts` enables alerts and disables Dependabot's automatic fix PRs | The Assistant reads open alerts with one read-only `gh api` call per turn and files security issues |
| Dependency Dashboard | `dependency-dashboard.yml` (daily, and on demand) runs Renovate with `.github/renovate.json` | Renovate lists available updates in one dashboard issue and never opens a branch or PR (`dependencyDashboardApproval`); releases younger than 7 days are held back so registries can withdraw compromised ones |

The workflow runs on the job's own `github.token` with **contents: read, issues: write, pull-requests: read**: it can
edit the dashboard issue but never push a branch or open a PR, so a stray dashboard tick fails instead of creating
work outside the queue. No GitHub App or extra secret is needed.

The dashboard issue is a notification, not a contract: it never gets a lane or an `agent-*` label, and nobody ticks
or edits it. If it is more than 2 days stale at release planning, the Assistant tells you before filing.

## Holds

A major update whose breaking changes need separate product or data work can be held with your agreement. The
upgrade PR records each held item with its reason and, where the project publishes one, its support end date. The
next release planning carries held items forward, nearest support end first.

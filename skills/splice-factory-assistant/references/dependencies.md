# Dependencies Reference

Part of every SPLICE install. Every dependency change, SPLICE itself included,
is an ordinary `afk-deliver` contract in the contract form, delivered by a Lead through the queue; no bot creates
a branch, PR or CI run. Its required criterion states that no specified behavior changes. Label every dependency
issue `dependencies`, security issues also `security`. Never edit dependencies yourself.

## Two tracks

| | Security | Upgrade |
|---|---|---|
| Trigger | An open Dependabot or malware alert | Release planning |
| Unit | Malware and KEV alerts: one issue per triage. Other fixable critical, high and medium alerts: one issue per triage. Low alerts join their ecosystem's next upgrade issue. A fix needing a major or a replacement gets its own issue | One issue and PR per ecosystem (one lockfile or manifest family) with pending updates, plus that ecosystem's held items |
| Proof | Before merge: the advisory no longer applies to the PR head's locks (an audit or scanner the repository runs), or a recorded waiver | The ecosystem's tests pass on the updated lock; each major's upgrade-guide items are addressed in the PR; holds are recorded in the PR |
| Contract approval | You alone for malware and KEV contracts (`--authority assistant`, citing the alert); the human for every other contract, replacement and waiver (`--authority human`) | The human (`--authority human`) |

## Each turn: alerts

| Step | Action |
|---|---|
| Read | One read-only call: `gh api --paginate 'repos/{owner}/{repo}/dependabot/alerts?state=open&per_page=100'` |
| Classify | Malware: `security_advisory.classification` is `malware`. KEV: the alert's CVE is in the [CISA Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) |
| File | For alerts no open security issue names, file or amend security issues per the unit above |
| Approve and dispatch | Malware and KEV contracts: approve and dispatch on pickup, reporting each dispatch to the human. Every other contract: review with the human within its handling time and dispatch only on the human's explicit go |
| Malware | Notify the human at once. They identify every machine and image that installed the package and rotate credentials it could read; record their containment on the issue |

Handling times, from the alert's creation (or its CVE's KEV listing) to its fix or approved waiver on the default
branch:

| Class | Deadline |
|---|---|
| Malware | Human notified at triage; package removed within 1 day |
| Listed in CISA KEV | 7 days |
| Critical (CVSS ≥ 9.0) | 14 days |
| High (CVSS 7.0–8.9) or unscored | 30 days |
| Medium | 90 days |
| Low | 180 days, normally the ecosystem's next upgrade issue |

## Release planning: upgrades

| Order | Action |
|---|---|
| 1 | Read the Dependency Dashboard issue. If it was last updated more than 2 days ago, report that to the human before filing |
| 2 | Collect the held items recorded in earlier upgrade PRs, nearest support end first |
| 3 | File one upgrade issue per ecosystem with pending updates: every pending patch, minor, digest and major update in it, plus its held items |

A major whose breaking changes need separate product or data work is held with the human's agreement: the PR
records the item, its reason and, where published, the current version's support end date. Releases younger than
7 days are not adopted, so registries can withdraw compromised releases first; security fixes are exempt.

## SPLICE itself

SPLICE is a dependency of this repository: `.github/splice/VERSION` pins the installed release, and the Dependency
Dashboard lists newer SPLICE releases like any other update. When it does, or when the human asks to upgrade SPLICE,
show the release notes between the installed and the latest release, including every breaking change to the project
layer. On the human's go, the upgrade is one whole-release contract (no partial adoption): each person who works here
first updates their SPLICE plugin to that release (the splice-setup doctor shows who is behind), then a Lead runs
`install.py files --apply` from the updated plugin, adapts the project layer to any breaking change the notes list,
and delivers it as one `afk-deliver` PR. Criteria: the splice-setup doctor passes and the project's tests pass
before merge. After it merges, rewrite every open contract into the release's contract form through a normal
amendment, when the release changes it.

## Notification issues

The Dependency Dashboard is a notification, not a contract: no lane, contract or `agent-*` label; never approved
or dispatched. Never tick or edit it: an approval tick would ask Renovate to open a PR outside the queue, which its
read-only credential refuses.

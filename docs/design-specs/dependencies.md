---
type: design-spec
summary: "How dependency upkeep keeps every dependency supported and free of known high and critical vulnerabilities, SPLICE itself included."
covers: ["docs/product-specs/factory/dependency-upkeep.md"]
---

# Dependency Upkeep

Keeps every dependency supported and free of known high and critical vulnerabilities, SPLICE itself included, using
the same contracts, Leads and queue as any other work. It is part of every SPLICE setup: `/splice-init`
seeds the dashboard workflow and `renovate.json`, and turns on Dependabot alerts. The rules are in
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md).

**Why it matters:** dependency bots open PRs on their own schedule, outside your priorities, and each one competes
for CI. Here, detection is automated but every change is an `afk-deliver` contract: it is reviewed, proven and
merged through the queue like everything else, and only urgent security work skips the line.

## SPLICE is a dependency too

`spliceVersion` in `.splice/config.json` pins the SPLICE release, and a Renovate custom manager in `renovate.json`
reads it and tracks it against SPLICE's GitHub releases, so a newer SPLICE shows up on the dashboard like any other
update. You can also ask the SPLICE Factory Assistant to upgrade at any time. An upgrade is always a whole release,
delivered by one contract (label `splice-upgrade`) that runs alone: its Lead runs `splice.py upgrade <version>`, which
writes the release's SPLICE files, its reusable workflows included, the pin and its commit together. SPLICE's files are
never edited by hand, so an upgrade never has local changes to merge. You can also upgrade to a SPLICE preview
release to try it before it is promoted; while you pin one, the dashboard lists the releases newer than it, the one
promoted from it included. The step-by-step is in [Installation](installation.md#upgrading-splice); the rules
in [Dependency upkeep](../product-specs/factory/dependency-upkeep.md#splice-upgrades).

**Informed upgrade path:** the seven-day dashboard hold and its existing exception
stay unchanged. For a young release you specifically request, its age and early-adoption consequence accompany the
validated card, alongside notes or their unavailability. One reply can approve and authorize starting that exact
upgrade when idle (`assistant authorize` records the go). Approval with precise tier and budget edits applies to
the verified, validated amended revision for that same disclosed target; its updated card is a receipt, not a
second question. Other changes or a different target need fresh informed review, and a separate hold still applies.
Contract approval grants no installation-preview approval or human sign-off. Current work finishes first, with mandatory repair and
security exceptions preserved while waiting. Missing notes waive no upgrade proof. Completion and the switch to the
new Factory Assistant are described in [Installation](installation.md#upgrading-splice).

**Integration coverage:** each delivery to SPLICE records every project-facing interface change and its old-to-new
mapping in `interface-changes.json`, and the spec check reports an unrecorded removal; generated release notes carry
all those mappings. A whole-release upgrade
accounts for every affected configuration, workflow, code, test and spec reference. Independent review checks both
correctness and completeness against all intervening releases, including stale references outside the diff.
Missing mappings, unsupported edits, omissions and intended product behavior changes cannot pass. One review may
establish both `interface-only` (complete documented adaptations only) and `mirrors` (implemented text matches
candidate code and tests), with both findings and passing marked-test proof still required where applicable.
See [Dependency upkeep](../product-specs/factory/dependency-upkeep.md#splice-upgrade-integration-points).

**Planned docs conversion (approved, not built):** an upgrade will also convert existing loose Markdown under the
configured specs root into indexed product, technical or overview specs, adding frontmatter and moving files without
rewriting their content. Denser cleanup will be proposed as a separate issue contract. See
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#managed-docs-during-a-splice-upgrade).

The lane naming upgrade first adds current keys alongside earlier configuration keys in its PR, preserving the
old engine's delivery path. Its new-release `close` previews the shared-board and in-place record migration,
including its own records, for the human's go with no other issue active. Closure changes no files: the new engine
ignores leftover old configuration keys, doctor reports them, and an ordinary cleanup contract removes them through
the normal queue; see [Installation and doctor](../product-specs/factory/installation.md#lane-naming-upgrades).

## Two tracks

```mermaid
flowchart LR
    A["Dependabot and<br/>malware alerts"] -->|"each Assistant turn"| S["Security issue"]
    D["Renovate dashboard"] -->|"pending updates detected"| U["One Draft upgrade contract<br/>per ecosystem"]
    S --> L["Lead delivers<br/>through the queue"]
    U --> L
```

| | Security | Upgrade |
|---|---|---|
| Trigger | An open Dependabot or malware alert, read by the Assistant each turn | Dashboard detection automatically files Draft contracts for Assistant review, without waiting for release planning |
| Unit | Security issues per triage; low alerts join the next upgrade | One open contract per ecosystem with pending updates, refreshed rather than duplicated |
| Approval | The Assistant alone for malware and actively exploited (CISA KEV) fixes, dispatched on pickup and reported to you; you for everything else | You |
| Proof | The advisory no longer applies to the PR's locks | The ecosystem's tests pass and each major's upgrade guide is addressed |

Each severity has a handling time, from one day for malware to the next upgrade issue for low alerts. A malware
alert also reaches you at once, so you can contain it on every machine that installed the package. Units, proof,
approval and handling times are in
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#dependency-contracts), followed there by security
handling.

Automatic filing changes neither approval nor dispatch: the Assistant reviews the Draft contracts, and work starts
only under the existing approval and explicit-go rules. SPLICE's own whole-release upgrades keep their separate
rules above.

## Detection

Dependabot alerts are read by the Assistant once per turn, with Dependabot's own fix PRs turned off. The
`dependency-dashboard.yml` workflow (daily, and on demand) lists available updates in one dashboard issue and
automatically files or refreshes one Draft upgrade contract per ecosystem with pending updates, except SPLICE's own
releases. It never opens a branch, PR or CI run, and holds back releases younger than 7 days, with the existing
exception for SPLICE's own releases in its own repository, so registries can withdraw compromised ones.
By default Renovate runs on the job's own `github.token`, with no GitHub App or extra secret.
If your project already runs Renovate as a GitHub App, keep it: set the `SPLICE_RENOVATE_APP_ID` and
`SPLICE_RENOVATE_APP_PRIVATE_KEY` repository secrets and the job mints the App's installation token, or set
`SPLICE_RENOVATE_TOKEN` to a stored token. A stray dashboard tick never creates a branch or PR.
The dashboard issue remains a notification, not a contract: it gets no delivery lane, approval or dispatch.
The separate upgrade contracts appear in Draft on the board for review. See
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#detection) and the dashboard section after it.

## Holds

A major update whose breaking changes need separate product or data work can be held with your agreement. The
upgrade PR records each held item with its reason and, where published, its support end date; the ecosystem's next
upgrade contract carries it forward, nearest support end first
([Dependency upkeep](../product-specs/factory/dependency-upkeep.md#dependency-contracts)).

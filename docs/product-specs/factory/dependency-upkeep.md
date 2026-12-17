---
type: product-spec
domain: factory
summary: "How every dependency, SPLICE included, stays supported and free of known high and critical vulnerabilities through ordinary contracts, Leads and the CI lane."
implements: []
depends_on: ["docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/lifecycle.md"]
---

# Dependency upkeep

Dependency upkeep is part of every SPLICE setup. Detection is automated, but no bot creates a branch, pull request or CI
run: every dependency change is a contract a Lead delivers through the CI lane like any other work, and only urgent
security work skips the line. Two tracks feed it: security, from alerts read each Assistant turn, and upgrades, from
pending updates detected by the dashboard and automatically filed as Draft contracts for Assistant review.
SPLICE's own upgrades keep their separate rules below.

## Detection
Status: implemented

### DEP-DETECT-1: Alerts on, automatic fix pull requests off

WHEN `splice.py github-setup alerts --apply` runs, the system SHALL enable the repository's Dependabot alerts and disable Dependabot's automatic security fix pull requests, a run without `--apply` only previewing that change.

#### Scenario: enabling detection

Given a repository with Dependabot automatic security fixes enabled,
When `github-setup alerts --apply` runs,
Then Dependabot alerts are enabled and automatic security fix pull requests are disabled.

### DEP-DETECT-2: Alerts read each turn

The system SHALL instruct the Factory Assistant to read the open Dependabot alerts with one read-only call each turn and file or amend security issues for alerts that no open security issue names.

#### Scenario: new high alert

Given a new open high-severity alert that no open issue names,
When the Assistant's turn starts,
Then the instructions tell it to file a security contract naming that alert.

## Dependency dashboard
Status: implemented

### DEP-DASH-1: Detection files upgrade contracts

WHEN the daily or on-demand Dependency Dashboard workflow detects pending dependency updates other than SPLICE's own releases, the system SHALL automatically file their upgrade contracts in the delivery Project's Draft lane for Factory Assistant review, without waiting for release planning or creating a branch, pull request or CI run.

#### Scenario: updates detected without release planning

Given pending GitHub Actions updates eligible under the release-age hold and no open upgrade contract for that ecosystem,
When the dashboard workflow detects them without any Assistant release-planning turn,
Then an upgrade contract appears in Draft on the board for Assistant review, with no branch, pull request or CI run.

#### Scenario: stray tick

Given someone ticks an update on the dashboard issue,
When the dashboard workflow runs,
Then no branch, pull request or CI run is created.

#### Scenario: no pending updates

Given no pending dependency updates other than SPLICE's own releases,
When the dashboard workflow runs,
Then no ecosystem upgrade contract is filed.

### DEP-DASH-2: Young releases held back

The Dependency Dashboard SHALL hold back releases younger than 7 days, except SPLICE's own releases in SPLICE's own repository, so that registries can withdraw compromised dependencies before an upgrade adopts them.

#### Scenario: release published yesterday

Given a dependency release published one day ago,
When the dashboard workflow runs,
Then that release is not offered as an update yet.

#### Scenario: SPLICE adopts its own published release

Given SPLICE's own repository and a SPLICE release published one day ago,
When the dashboard workflow runs,
Then that SPLICE release is offered immediately, while every other dependency there and every dependency in other repositories keeps the 7-day release age.

### DEP-DASH-3: The dashboard is a notification

The system SHALL instruct the Factory Assistant to treat the dashboard issue as a notification: no lane, contract or agent label, never approved or dispatched.

#### Scenario: dashboard on the board

Given the dashboard issue exists,
When the Assistant reviews an automatically filed upgrade contract,
Then the instructions give the dashboard issue itself no lane, contract or agent label, approval or dispatch.

### DEP-DASH-4: Stale dashboard reported

The system SHALL instruct the Factory Assistant, when the dashboard was last updated more than 2 days before upgrade review, to tell the human before reviewing upgrade contracts.

#### Scenario: failed dashboard runs

Given a dashboard last updated three days ago,
When the Assistant starts reviewing upgrade contracts,
Then the instructions tell it to tell the human the dashboard is stale before reviewing them.

### DEP-DASH-5: SPLICE releases on the dashboard

The Dependency Dashboard SHALL list newer SPLICE releases against the pinned `spliceVersion`, read from `.splice/config.json` by a Renovate custom manager on SPLICE's GitHub releases, grouping the pin as one SPLICE update.

#### Scenario: new SPLICE release

Given a repository pinning SPLICE `1.2.0` and a published SPLICE release `1.3.0` older than 7 days,
When the dashboard workflow runs,
Then the dashboard lists a SPLICE update to `1.3.0`.

## Dependency publishing token
Status: implemented

### DEP-DASH-7: Unidentified or untrusted publishers refuse explicitly

WHEN dependency contract publishing cannot identify an account in `delivery.trustedAuthors`, the system SHALL refuse with guidance naming `SPLICE_PROJECT_TOKEN` before filing or amending any contract.

#### Scenario: account read forbidden

Given pending updates and a token whose account read returns HTTP 403,
When dependency contract publishing runs,
Then it refuses with the explicit project-token guidance and no contract is filed or changed.

#### Scenario: existing contract and account read forbidden

Given an existing upgrade contract, pending updates and a token whose account read returns HTTP 403,
When dependency contract publishing runs,
Then it refuses with the explicit project-token guidance and the existing contract is unchanged.

#### Scenario: untrusted account

Given pending updates and a publishing account absent from `delivery.trustedAuthors`,
When dependency contract publishing runs,
Then it refuses with the explicit project-token guidance and no contract is filed or changed.

### DEP-DASH-8: Doctor recommends the dependency publishing token

WHEN an installed dependency dashboard workflow passes no project token or its repository lacks the `SPLICE_PROJECT_TOKEN` secret, doctor SHALL recommend configuring `SPLICE_PROJECT_TOKEN` without changing readiness.

#### Scenario: workflow omits the token

Given an installed dependency dashboard workflow without a project token mapping, even if an unrelated job has one,
When doctor runs,
Then it recommends passing `SPLICE_PROJECT_TOKEN` as `project_token` without failing a readiness check.

#### Scenario: repository secret absent

Given an installed dependency dashboard workflow passing the project token but no repository secret named `SPLICE_PROJECT_TOKEN`,
When doctor runs,
Then it recommends configuring that secret without failing a readiness check.

#### Scenario: workflow and secret configured

Given an installed dependency dashboard workflow passing the project token and a repository secret named `SPLICE_PROJECT_TOKEN`,
When doctor runs,
Then it makes no missing-project-token recommendation.

### DEP-DASH-9: Unreadable secret names remain unknown

WHEN doctor cannot read the repository's secret names, doctor SHALL report that limitation rather than infer that `SPLICE_PROJECT_TOKEN` is missing, without changing readiness.

#### Scenario: secret names forbidden

Given an installed dependency dashboard workflow and a forbidden repository secret-name read,
When doctor runs,
Then it reports that it cannot read the secret names without claiming the token is missing or failing a readiness check.

#### Scenario: unreadable secret-name response

Given an installed dependency dashboard workflow and an unreadable secret-name response,
When doctor runs,
Then it reports that it cannot read the secret names without claiming the token is missing or failing a readiness check.

## SPLICE preview release pins on the dashboard
Status: implemented

A repository may pin a SPLICE preview release, `<version>-preview.<n>`, to try it before it is promoted
([Installation and doctor](installation.md#upgrading-to-a-preview-release)).

### DEP-DASH-6: Releases newer than a preview release pin

WHILE `spliceVersion` pins a SPLICE preview release, the Dependency Dashboard SHALL list the SPLICE releases newer than that preview release, the release promoted from it included.

#### Scenario: preview release promoted

Given a repository pinning SPLICE `1.3.0-preview.2` and a published SPLICE release `1.3.0` older than 7 days,
When the dashboard workflow runs,
Then the dashboard lists a SPLICE update to `1.3.0`.

#### Scenario: no newer release

Given a repository pinning SPLICE `1.3.0-preview.2` and a newest published SPLICE release `1.2.0`,
When the dashboard workflow runs,
Then the dashboard lists no SPLICE update.

## Dependency contracts
Status: implemented

### DEP-CONTRACT-1: Every change is an ordinary contract

The system SHALL make every dependency change an ordinary `afk-deliver` contract whose required criterion states that no specified behavior changes, labelled `dependencies` and, for security work, also `security`, delivered by a Lead through the queue rather than edited by the Factory Assistant.

#### Scenario: upgrade filed

Given pending updates for one ecosystem,
When the dashboard files the upgrade,
Then the issue is an `afk-deliver` contract labelled `dependencies` whose required criterion states that no specified behavior changes and that a Lead delivers through the CI lane.

### DEP-CONTRACT-2: Security units

The system SHALL instruct the Factory Assistant, triaging open alerts, to file malware and KEV alerts as one issue per triage, other fixable critical, high and medium alerts as one issue per triage, a fix needing a major update or a replacement as its own issue, and add low alerts to their ecosystem's next upgrade issue.

#### Scenario: mixed alerts

Given one KEV alert, two high alerts and one low alert,
When the Assistant triages them,
Then the instructions tell it to file one KEV issue and one issue for both high alerts, the low alert joining the next upgrade.

### DEP-CONTRACT-3: Upgrade units

WHEN the dashboard detects pending updates other than SPLICE's own releases, the system SHALL maintain one open upgrade contract per ecosystem, carrying every pending patch, minor, digest and major update of that ecosystem and its held items, refreshing the existing contract through the ordinary lifecycle's amendment rules as updates change rather than filing duplicates.

#### Scenario: two ecosystems

Given pending updates for npm packages and for GitHub Actions,
When the dashboard detects the updates,
Then two upgrade contracts appear in Draft, one per ecosystem, each carrying all its pending updates and held items.

#### Scenario: changed updates in an existing Draft

Given an open Draft upgrade contract for GitHub Actions and a changed set of pending updates,
When the dashboard detects the changed set,
Then the existing contract is refreshed with the current pending updates and held items, without a duplicate issue.

#### Scenario: unchanged detection

Given an open upgrade contract whose updates and held items match the dashboard,
When the dashboard detects the same updates again,
Then the same contract remains without a duplicate issue.

#### Scenario: existing contract beyond Draft

Given an ecosystem's open upgrade contract has progressed beyond Draft,
When the dashboard detects changed updates for that ecosystem,
Then updating that contract follows the ordinary lifecycle's amendment rules without duplicating it or bypassing approval or dispatch.

#### Scenario: updates after a completed upgrade

Given an ecosystem's previous upgrade contract is completed and new pending updates exist,
When the dashboard detects the new updates,
Then a new upgrade contract appears in Draft for that ecosystem.

### DEP-CONTRACT-4: Security proof before merge

The system SHALL instruct the Factory Assistant to require, as a security contract's proof before merge, that the advisory no longer applies to the pull request head's lock files, or a recorded waiver the human approved.

#### Scenario: fixed advisory

Given a security contract for one advisory,
When its Lead records proof,
Then the instructions require evidence that the repository's audit or scanner no longer reports that advisory on the pull request head.

### DEP-CONTRACT-5: Upgrade proof before merge

The system SHALL instruct the Factory Assistant to require, as an upgrade contract's proof before merge, the ecosystem's tests passing on the updated lock, each major update's upgrade-guide items addressed in the pull request and every held item recorded in it.

#### Scenario: major update

Given an upgrade contract including a major update,
When its Lead records proof,
Then the instructions require the pull request to show how each upgrade-guide item was addressed.

### DEP-CONTRACT-6: Holds

WHERE the human agrees to hold a major update whose breaking changes need separate product or data work, the system SHALL have the held item recorded in the upgrade pull request with its reason and, where published, its support end date, and carry it into the ecosystem's next upgrade contract, nearest support end first.

#### Scenario: held major

Given a major update held in the last upgrade pull request with a support end date,
When the dashboard files or refreshes the next upgrade contract for that ecosystem,
Then the contract lists the held item in it, ordered by its support end.

### DEP-CONTRACT-7: Filing is not approval or dispatch

The system SHALL leave automatically filed upgrade contracts subject to the existing contract review, approval and explicit-go dispatch rules.

#### Scenario: automatic Draft awaits review

Given the dashboard has automatically filed an ecosystem upgrade contract in Draft,
When no Assistant review, approval or human dispatch go has occurred,
Then the contract remains Draft with no Delivery Lead started.

## Security handling
Status: implemented

### DEP-SEC-1: Handling times

The system SHALL instruct the Factory Assistant to plan each security fix, or its approved waiver, to reach the default branch within its handling time from the alert's creation or its KEV listing: malware within 1 day, KEV within 7 days, critical within 14, high or unscored within 30, medium within 90 and low within 180.

#### Scenario: critical alert

Given a critical alert created on the 1st,
When the Assistant plans its security contract,
Then the instructions make the contract due on the default branch by the 15th.

### DEP-SEC-2: Who approves security work

The system SHALL instruct the Factory Assistant to approve a malware or KEV security contract itself with authority `assistant` citing the alert, while every other security contract, replacement and waiver needs the human's approval.

#### Scenario: high alert

Given a high-severity, non-KEV security contract,
When the Assistant has validated it,
Then the instructions tell it to show the contract to the human and approve it only on their go.

### DEP-SEC-3: Malware reaches the human at once

The system SHALL instruct the Factory Assistant, when an alert is classified as malware, to notify the human at once so that they identify every machine and image that installed the package and rotate the credentials it could read, and to record their containment on the issue.

#### Scenario: malicious package

Given a Dependabot alert classified as malware,
When the Assistant reads it,
Then the instructions tell it to tell the human immediately and record their containment on the issue.

## SPLICE upgrades
Status: implemented

### DEP-SPLICE-1: One whole-release upgrade contract

The system SHALL instruct the Factory Assistant to make a SPLICE upgrade one `afk-deliver` contract from its fixed upgrade template, labelled `splice-upgrade` and dispatched on the human's go, whose Lead runs `splice.py upgrade <version> --apply` in its worktree, moving the SPLICE-owned files, SPLICE's reusable workflows included, and the pin together in one pull request and adapting the project layer to the release's breaking changes, including project tests that read installed SPLICE files while preserving the requirements they prove.

#### Scenario: upgrade pull request

Given an approved SPLICE upgrade contract to `1.3.0`,
When its Lead runs `splice.py upgrade 1.3.0 --apply` in its worktree,
Then the SPLICE-owned files, `.github/workflows/splice-*.yml` included, `spliceVersion` and `spliceCommit` move to `1.3.0` together, so that the pull request's CI runs the installed `1.3.0`.

#### Scenario: project tests read the installed release

Given project tests that read installed SPLICE files whose shape changes in the target release,
When the Assistant frames the upgrade contract,
Then its scope includes adapting those tests while preserving the requirements they prove.

## SPLICE upgrade integration points
Status: implemented

This feature owns the project-integration obligation for whole-release SPLICE upgrades. The installation,
Assistant, spec-check and release rules refer here rather than defining another upgrade obligation.

### DEP-SPLICE-3: Release notes name project-facing interface changes

WHEN release notes are generated, they SHALL carry every recorded project-facing interface change and its old-to-new adaptation from the deliveries included in that release.

#### Scenario: integration interfaces renamed

Given a release renaming a chained hook file, a configuration key, a workflow input and a command,
When its release notes are generated from the included deliveries' recorded mappings,
Then they carry all four old-to-new mappings without reconstructing the changes at release time.

#### Scenario: a recorded mapping is missing from generated notes

Given a delivery recording a command rename that is included in a release,
When generated notes omit that mapping,
Then the notes do not satisfy the release-note requirement.

### DEP-SPLICE-4: Upgrade scope includes integration specs

The fixed SPLICE upgrade contract template SHALL include adapting every affected project configuration, workflow, code, test and spec reference to the documented interface changes across the intervening releases while preserving the project's intended behavior.

#### Scenario: hook integration and its spec

Given release notes naming a hook-file rename and a project whose hook installer and technical spec name the old file,
When the Assistant frames the upgrade contract,
Then its scope includes finding and adapting both the installer and the spec to the named interface without changing the project's intended behavior.

### DEP-SPLICE-5: Upgrade criteria distinguish interface adaptation from behavior change

The fixed SPLICE upgrade contract template SHALL require independent read-only review of the correctness and completeness of all project adaptations against the intervening releases' documented mappings, including affected references outside the diff, rather than prohibit all spec text changes through its no-specified-behavior-change criterion.

#### Scenario: upgrade criteria permit a reviewed interface rename

Given a SPLICE upgrade requiring a project spec to follow a named interface rename,
When the Assistant frames its criteria,
Then the criteria require the complete integration review, permitting only documented adaptations with no unsupported edits, omissions or changes to intended product behavior.

#### Scenario: untouched stale spec

Given a documented hook-file rename and an upgrade diff adapting the installer but leaving an old reference in an untouched project spec,
When the independent reviewer checks affected references across the project,
Then the review fails for the omitted spec adaptation even though every edited line is correct.

#### Scenario: complete rename

Given documented renames with all affected configuration, workflow, code, test and spec references adapted and intended behavior preserved,
When independent review checks the candidate and references outside its diff against every intervening release,
Then the review can pass with evidence for both correctness and completeness.

### DEP-SPLICE-6: Interface mappings are recorded with delivery

WHEN a delivery changes a project-facing SPLICE interface, it SHALL record the changed interface and its old-to-new adaptation as part of that delivery.

#### Scenario: command rename delivered

Given a delivery renaming a project-facing command,
When the change is delivered,
Then its record names the old command, replacement command and required adaptation for subsequent generated release notes.

#### Scenario: change delivered without its mapping

Given a delivery changing a project-facing configuration key without recording its old-to-new adaptation,
When that delivery is evaluated,
Then it does not satisfy the interface-recording requirement rather than deferring discovery to release time.

## Managed docs during a SPLICE upgrade
Status: approved

The minimum conversion and separate cleanup rules are defined in
[Installation and doctor](installation.md#bringing-existing-docs-into-the-spec-system).

### DEP-DOCS-1: Upgrade converts existing docs

WHEN a SPLICE upgrade encounters loose Markdown under the repository's configured specs root, the upgrade SHALL include the same minimum conversion into indexed product, technical or overview specs as installation, preserving content and proposing denser cleanup as a separate contract.

#### Scenario: upgrade adopts existing guides

Given a repository upgrading SPLICE with loose Markdown under its configured specs root,
When the upgrade pull request is prepared,
Then every such file has the required frontmatter, is placed in its corresponding spec tree and registered through its indexes, without a content rewrite.

#### Scenario: further cleanup identified

Given a guide converted by the upgrade which would benefit from denser cleanup,
When that cleanup is proposed,
Then it is proposed as a separate issue contract rather than performed in the upgrade.

## SPLICE upgrade proof
Status: implemented

### DEP-SPLICE-2: Upgrade proof

The system SHALL instruct the Factory Assistant to give a SPLICE upgrade contract pre-merge criteria requiring every local command of the project's test plan and the default branch engine's doctor checks to pass on the upgraded worktree, except `release-tags` while immutable releases are off by decision, `version-pin` for the target pin, `upgrade-release`, whose target-release checks `lead proof` and `lead queue` themselves run and enforce, and individually explained diagnostics caused by authorized configuration migrations the old engine cannot recognize, each backed by its migration and target-release evidence.

Whether the upgrade's SPLICE-owned files, pin and workflow calls are correct is decided by the target release's own
checks, which the upgrade Lead's `lead proof` and `lead queue` fetch and verify, never by the default branch engine's
rules ([Installation and doctor](installation.md)). The target release's setup and full doctor run only after merge,
not as pre-merge acceptance criteria, because every other command keeps running the default branch's SPLICE.

#### Scenario: unrelated pre-merge doctor failure

Given an upgraded worktree with a failing doctor check unrelated to the allowed exceptions,
When the Lead runs the default branch engine's doctor before merge,
Then the contract requires that check to pass before merge.

#### Scenario: expected pre-merge doctor failures

Given an upgraded worktree whose target release differs from the default branch's pin and a decision keeping immutable releases off,
When the Lead proves the upgrade before merge,
Then the criteria allow `version-pin`, `release-tags` and `upgrade-release`, requiring all other checks to pass unless individually justified by an authorized configuration migration, and every local test-plan command to pass.

#### Scenario: a target release that changes what SPLICE owns or checks

Given an upgrade to a release that installs files under a path the default branch's release does not own and replaces one of its doctor checks,
When the Assistant frames the upgrade contract,
Then its criteria do not require the default branch engine's checks of SPLICE's files, pin or workflow calls, leaving them to the target release's own checks that `lead proof` and `lead queue` run.

#### Scenario: old engine cannot recognize migrated configuration

Given an authorized configuration migration that removes a tier name the default branch engine's doctor requires,
When the Lead proves the upgrade before merge,
Then the criteria allow that diagnostic only with evidence identifying the migration and the target release's supported configuration, without requiring target-release setup or doctor before merge.

---
type: product-spec
domain: factory
summary: "The PR fast gate, the single CI lane, full runs and previews, release-ready notifications and comment-driven promotion, full-run failure contracts and the runners SPLICE's workflows use."
implements: []
depends_on: ["docs/product-specs/factory/test-plan.md", "docs/product-specs/factory/lifecycle.md"]
---

# CI and releases

SPLICE uses ordinary GitHub Actions. The repository's workflows are thin: their SPLICE jobs call SPLICE's reusable
workflows installed in the repository with the release it pins, beside the project's own jobs. Two kinds of validation never wait for each
other: the PR fast gate decides whether one pull request may merge, and the full run decides whether a default-branch
commit becomes a preview that can be released. Which suites run where is the [Test plan](test-plan.md).

For planned `hitl-explore` publication only, [Exploration](exploration.md) qualifies CI-LANE-4:
a changed head requires release for review instead of automatic promotion or rerun. The same gate,
release safeguards and ordering apply.

## PR fast gate
Status: implemented

### CI-GATE-1: Scope classifies the whole diff

WHEN the fast gate runs on a pull request to the default branch, the scope job SHALL map every changed path, both sides of renames included, to an area and output the selected suites that run at the `pr` stage, never a full-only suite.

#### Scenario: web change

Given a pull request changing only files of an area that selects the `lint` and `unit` suites, and a suite `scale` that runs only in full runs,
When the scope job runs,
Then its `suites` output is `lint` and `unit` and does not include `scale`.

### CI-GATE-2: One stable required check

The system SHALL decide whether a pull request may merge by one check, `gate / CI gate`, which `splice.py github-setup ruleset` makes the default branch's only required check.

#### Scenario: suites come and go

Given two pull requests that select different suites,
When each one's fast gate completes,
Then each reports the same `gate / CI gate` check and the ruleset requires no other.

### CI-GATE-3: Gate requires every selected job

IF the scope job or any job of a selected suite failed, was cancelled, is missing, or was skipped without the test plan allowing it, THEN the gate SHALL fail.

#### Scenario: selected job cancelled

Given a pull request selecting the `unit` suite whose job was cancelled,
When the gate runs,
Then `gate / CI gate` fails naming that job.

### CI-GATE-4: Unwired jobs block

IF a job the test plan names is missing from the gate's `needs`, THEN the gate SHALL fail naming the job.

#### Scenario: new suite not wired

Given a suite whose job was added to the workflow but not to the gate's `needs`,
When the gate runs,
Then it fails naming that job.

### CI-GATE-5: Drafts start no runners

WHILE a pull request is a draft, the fast gate SHALL skip its scope and gate jobs so that no dependent job allocates a runner.

#### Scenario: waiting queued PR

Given a queued pull request waiting as a draft,
When it is pushed,
Then the scope, suite and gate jobs all skip.

## Single CI lane
Status: implemented

Leads build and prove in parallel; only the final check is serialized, so each green run proves what will actually
merge. The lane is code inside every mutating lifecycle command, never a workflow or an agent procedure.

### CI-LANE-1: One pull request in CI

The system SHALL let only one open pull request to the default branch run CI at a time, cancelling the run of any non-draft pull request without the CI slot and returning it to draft.

#### Scenario: hand-readied pull request

Given one pull request holding the slot and another marked ready by hand,
When the next queue step runs,
Then the second one's run is cancelled and it is a draft again.

### CI-LANE-2: Only proven work enters

IF a pull request carries no current-head stamp written by `queue`, THEN the queue step SHALL leave it unpromoted and remove a hand-added `queued-for-ci` label.

#### Scenario: label added by hand

Given a draft pull request whose `queued-for-ci` label was added by hand,
When the next queue step runs,
Then the label is removed and the pull request is not promoted.

### CI-LANE-3: Fair order

WHEN the slot is free, the queue step SHALL promote fixes for an open full-run failure first, then the oldest first-opened queued pull request.

#### Scenario: failure fix jumps the line

Given two queued pull requests, the newer one closing the open `ci-full-failure` contract,
When the slot frees,
Then the newer one is promoted first.

### CI-LANE-4: Promotion and merge

WHEN the queue step promotes a pull request, it SHALL merge the current default branch into it, mark it ready to start the fast gate and, once the gate is green on the exact head and premerge checks the head, base, contract revision and run subject, merge it and move the issue to Done.

#### Scenario: green run

Given a promoted pull request whose gate passed on its current head,
When the next queue step runs,
Then the pull request is merged, its issue is closed and Done, and the next pull request is promoted.

### CI-LANE-5: Release on failure

IF the promoted pull request's run is red or cancelled, the default branch merge conflicts, premerge refuses or a pause is requested, THEN the queue step SHALL return it to draft, move its issue back to Working with the evidence and promote the next pull request in the same step.

#### Scenario: red run

Given a promoted pull request whose gate failed,
When the next queue step runs,
Then its issue is Working with the failing run as evidence and the slot goes to the next pull request.

### CI-LANE-6: Freeze on a broken default branch

WHILE a `ci-full-failure` contract is open and the two most recent completed full runs failed, the latest after the contract was filed, the queue step SHALL promote only pull requests that fix that failure.

#### Scenario: ordinary work waits

Given an open failure contract and two consecutive failed full runs,
When an ordinary queued pull request is next in line,
Then it is not promoted while a pull request closing the failure contract is.

### CI-LANE-7: Runner outages are not failures

IF the slot holder's run was cancelled before any runner claimed its jobs and every registered self-hosted runner for those labels is offline, THEN the queue step SHALL keep the slot, rerun the same run, record the outage once per attempt on one `ci-runner-failure` notification issue, and report `ci-host-offline` in `status` and `watch`.

#### Scenario: runner host down

Given a pull request in CI whose only self-hosted runner went offline before its jobs started,
When the next queue step runs,
Then the pull request keeps the slot, its run is requeued and the Lead is not asked for rework.

### CI-LANE-8: The lane never waits on a Lead

WHEN any role runs a mutating lifecycle command, the system SHALL first run one queue step, so that merging, releasing and promoting advance without the Lead that owns the pull request.

#### Scenario: Lead idle

Given a pull request whose gate turned green while its Lead's chat is idle,
When the Assistant runs `approve` on another issue,
Then that pull request is merged in the same command's queue step.

## Full runs and previews
Status: implemented

### CI-FULL-1: One validation per head and interval

WHEN a push to the default branch or the hourly tick starts a full run, the full-run selection SHALL validate the
default-branch head unless it is no longer the head, a full run already tested it, or the last full run started less
than `ci.fullRunIntervalHours` ago and the head does not declare one agreeing version in `ci.versionFiles` newer
than the newest release, cancelling skipped runs with a warning naming the reason.

A release commit bypasses only the interval, without waiting or depending on a scheduled tick. With no version
files configured, the interval applies unchanged. Other commits have best-effort coverage by later pushes or
scheduled ticks, not guaranteed eventual validation.

#### Scenario: release commit within the interval

Given a full run started one hour ago with a four-hour interval and the newest release is `v0.25.0`,
When an untested default-branch head whose version files all declare `1.0.0` is pushed and no scheduled tick fires,
Then its push run selects it immediately for validation despite the interval.

#### Scenario: second push within the interval

Given a full run that started one hour ago with a four-hour interval and a head declaring no newer agreeing release version,
When another push lands on the default branch,
Then the new run cancels itself naming the earlier run, and coverage by a later push or tick is best effort.

#### Scenario: non-release commit without a tick

Given an untested non-release head pushed within the interval,
When no later push or scheduled tick occurs,
Then no full validation of that head is guaranteed.

### CI-FULL-2: Every full suite

WHEN a full run validates a commit, the system SHALL run every suite with a `full` stage on that exact commit, full-only suites included.

#### Scenario: full-only suite

Given a suite that runs only in full runs,
When the default-branch head gets a full run,
Then that suite's jobs run and the full run's gate requires them.

### CI-FULL-3: Green full runs tag previews

WHEN an untargeted full run's gate passes, the system SHALL tag the exact validated commit `v<next>-preview.<n>`, once per commit.

#### Scenario: green head

Given the latest release `v1.3.0` promoted with the default bump, no `v1.4.0` preview yet and a green untargeted full run,
When the run finishes,
Then the commit is tagged `v1.4.0-preview.1`.

### CI-FULL-4: Targeted and cancelled runs tag nothing

IF a full run was dispatched by hand with a suite subset, or was cancelled, THEN the system SHALL neither tag a preview from it nor report a cancelled run as a failure.

#### Scenario: targeted run

Given a manual full run limited to one suite,
When it passes,
Then the run is named `Targeted CI` and no preview tag is created.

## Releases
Status: implemented

### CI-BLESS-1: Only a qualifying preview is released

IF the preview named to Preview Release Manual Promote was not produced by an untargeted full run whose gate and every validation job succeeded, THEN promote SHALL refuse, naming the newest preview that qualifies.

#### Scenario: preview from a partial run

Given a preview whose full run did not pass every suite,
When the human runs the promote workflow on it,
Then it refuses and names the newest qualifying preview, or says none qualifies yet.

### CI-BLESS-2: Promote runs no tests and moves no tag

WHEN promote releases a qualifying preview, it SHALL tag its exact commit `vX.Y.Z` and publish a GitHub Release with generated notes, without running tests and without moving an existing tag.

#### Scenario: promoting a preview

Given a qualifying preview `v1.4.0-preview.3`,
When the human runs promote with bump `minor`,
Then the same commit is tagged `v1.4.0` and a GitHub Release `v1.4.0` exists.

## Project-facing interface notes

The recording and generated-note obligations are defined in
[Dependency upkeep](dependency-upkeep.md#splice-upgrade-integration-points). Generated notes in CI-BLESS-2 carry
those delivery-recorded mappings; promotion does not reconstruct interface changes. Preview qualification,
human promotion, tests and immutable-tag behavior remain unchanged.

## Comment-driven releases
Status: implemented

Every SPLICE repository that promotes previews offers the same release-ready notification and comment-driven path.
The existing qualification, version-file and immutable-tag rules apply unchanged to both comment-driven and manual
promotion.

### CI-READY-1: One notification per release version

WHEN a full run tags a qualifying preview, the system SHALL open or update one release-ready notification issue for that release version to name its newest qualifying preview.

#### Scenario: first qualifying preview

Given a qualifying preview `v1.4.0-preview.1` and no release-ready issue for `1.4.0`,
When its full run tags it,
Then one release-ready issue for `1.4.0` names that preview.

#### Scenario: newer preview supersedes the notification

Given an open release-ready issue naming `v1.4.0-preview.1`,
When a full run tags qualifying preview `v1.4.0-preview.2`,
Then the same issue names `v1.4.0-preview.2` instead and no second issue for `1.4.0` is opened.

#### Scenario: repeated or older notification

Given a release-ready issue naming `v1.4.0-preview.2`,
When notification processing repeats for that preview or an older preview of `1.4.0`,
Then the same issue still names `v1.4.0-preview.2` and no duplicate is opened.

#### Scenario: run does not qualify

Given a targeted full run or a full run whose gate or validation jobs did not all succeed,
When that run finishes,
Then it opens no release-ready issue and supersedes no named preview.

### CI-READY-2: Notification identifies what will be released

The release-ready issue SHALL identify the release version, preview tag, exact commit and qualifying full run, with links to the preview, commit and run and instructions to comment exactly `/promote` to release that preview.

#### Scenario: inspect the candidate

Given a release-ready issue naming `v1.4.0-preview.2`,
When the human reads it,
Then they can follow its preview, commit and full-run links and see that exactly `/promote` releases the named preview.

### CI-READY-3: Notifications are not delivery contracts

The system SHALL keep release-ready issues outside the delivery lifecycle, with no delivery lane or agent labels.

#### Scenario: notification needs no Lead

Given a qualifying preview in a SPLICE repository,
When its release-ready issue is opened,
Then it is a notification, not an issue contract assigned a lane or an agent.

### CI-COMMENT-1: A trusted comment promotes the named preview

WHEN a trusted author from `delivery.trustedAuthors` comments exactly `/promote` as the whole text on an open release-ready issue, the system SHALL promote the preview that issue names through the existing promote rules.

#### Scenario: trusted human releases a preview

Given an open issue naming qualifying preview `v1.4.0-preview.2` whose version files agree and a trusted human author,
When that author comments exactly `/promote`,
Then the existing promote path releases that preview's exact commit as `v1.4.0` without a manual workflow dispatch or another test run.

### CI-COMMENT-2: Untrusted comments release nothing

IF a `/promote` commenter is not trusted, THEN the system SHALL refuse the request without creating a release tag or GitHub Release.

#### Scenario: another commenter

Given an open release-ready issue and a commenter outside the repository's trusted authors,
When that commenter posts `/promote`,
Then no release tag or GitHub Release is created.

### CI-COMMENT-3: Invalid or superseded candidates release nothing

IF the named preview fails the existing promote checks or is superseded while a comment is being processed, THEN the system SHALL refuse that request without releasing either the stale preview or a replacement.

#### Scenario: named preview no longer qualifies

Given a release-ready issue naming a preview whose recorded full run did not succeed in every validation job,
When a trusted author comments `/promote`,
Then promote refuses, names the newest qualifying preview or says none qualifies, and creates no release tag or GitHub Release.

#### Scenario: version files disagree

Given an issue naming `v1.4.0-preview.2` whose commit has a configured version file declaring `1.3.0`,
When a trusted author comments `/promote`,
Then promote refuses with the version-file mismatch and creates no release tag or GitHub Release.

#### Scenario: preview changes during processing

Given a trusted `/promote` being processed for an issue naming `v1.4.0-preview.1`,
When qualifying preview `v1.4.0-preview.2` supersedes it before release creation,
Then that request releases neither preview and a new comment is needed for the updated issue.

#### Scenario: release version is stale

Given an open issue naming a preview of a version no newer than the newest release,
When a trusted author comments `/promote`,
Then the existing version rule refuses it and no tag is moved or release created.

### CI-COMMENT-4: Refusals stay visible

WHEN a comment-driven promotion is refused, the system SHALL comment the reason on the release-ready issue and leave it open.

#### Scenario: refused request remains actionable

Given a `/promote` request refused for an untrusted author, a non-qualifying preview, a version mismatch or a superseded candidate,
When the refusal is reported,
Then the issue has a comment explaining that reason and remains open.

### CI-COMMENT-5: Successful promotion records its author and result

WHEN comment-driven promotion succeeds, the system SHALL comment on the issue identifying the promotion author and their `/promote` comment, the preview released, and links to the resulting release tag and GitHub Release.

#### Scenario: trace a release to the human request

Given a trusted author's `/promote` successfully releasing `v1.4.0-preview.2`,
When success is reported,
Then the issue links that author's request and the resulting `v1.4.0` tag and GitHub Release, naming the preview released.

### CI-COMMENT-6: Close only after success

WHEN comment-driven promotion succeeds and its result is recorded on the issue, the system SHALL close the release-ready issue as completed.

#### Scenario: successful notification is settled

Given the release tag and GitHub Release exist and the success comment links them,
When notification settlement finishes,
Then the release-ready issue is closed as completed.

### CI-COMMENT-7: Manual promotion remains available

The system SHALL preserve the manually dispatched Preview Release Manual Promote workflow with its existing inputs and release checks.

#### Scenario: human chooses the manual path

Given a qualifying preview whose version files agree,
When the human dispatches Preview Release Manual Promote on the default branch with that preview and the existing bump input,
Then the existing workflow can release it without a `/promote` comment.

## Full-run failures
Status: implemented

### CI-FAIL-1: One failure contract per newest preview

WHEN an automatic full run fails, the full-failure reporter SHALL file one `ci-full-failure` `afk-fix` contract for the newest preview tag, or comment on the open one filed since that same preview.

#### Scenario: second failure

Given an open failure contract filed since preview `v1.4.0-preview.2`,
When another full run fails before a newer preview exists,
Then the reporter comments on that contract and files no new one.

### CI-FAIL-2: Failing tests of the failed jobs

WHERE suites name their JUnit artifacts, the failure contract SHALL list each failing or erroring test from the artifacts of the jobs that failed in that attempt, with its suite and job.

#### Scenario: one failed shard

Given a full run where one of two jobs uploading JUnit reports failed,
When the reporter files the contract,
Then it lists the failing tests of that job only, each with the job's name.

### CI-FAIL-3: Narrowed candidate commits

WHEN the failure contract lists failing tests, it SHALL keep only the candidate commits since the newest preview whose diffs select a failing suite or touch a failing test's file.

#### Scenario: unrelated commit

Given a range with one commit touching documentation only and one touching the failing suite's area,
When the reporter files the contract,
Then only the second commit is listed as a candidate.

### CI-FAIL-4: Unreadable evidence is named

IF a test report, the failed jobs, the newest preview or the candidate range cannot be read, THEN the reporter SHALL still file the contract and name the unavailable evidence in it.

#### Scenario: expired artifact

Given a failed full run whose test artifact expired,
When the reporter files the contract,
Then the contract says the failing tests are unavailable and why.

### CI-FAIL-5: Revert rule

The failure contract SHALL state the project's revert rule: with `ci.revertAfterMinutes`, revert the identified culprit when no fix-forward merged within that many minutes of identification; without it, revert the culprit once identified unless a local, obvious fix-forward is ready.

#### Scenario: no deadline configured

Given a repository without `ci.revertAfterMinutes`,
When the reporter files a failure contract,
Then its revert rule says to revert once identified unless a local, obvious fix-forward is ready.

### CI-FAIL-6: Reporter approval

WHERE the `SPLICE_PROJECT_TOKEN` secret holds a token of a trusted author, WHEN the reporter files a failure contract, the reporter SHALL put it on the delivery Project and approve it to Approved with authority `full-failure-reporter`.

#### Scenario: no project token

Given a repository without `SPLICE_PROJECT_TOKEN`,
When the reporter files a failure contract,
Then the contract stays Draft for the Factory Assistant to approve on pickup.

## Runners
Status: implemented

### CI-RUN-1: One runner setting for every SPLICE job

The system SHALL pass `ci.runsOn`, a runner label or a list of labels defaulting to `ubuntu-latest`, as the `runs-on` input of every SPLICE reusable workflow call the repository's workflows make.

#### Scenario: self-hosted runners

Given `ci.runsOn` set to `["self-hosted", "linux"]`,
When setup renders the thin workflows,
Then every SPLICE call passes that list and its jobs run on those runners.

## Release version
Status: implemented

A release's version is set by a reviewed change, never by the release step: the bump lands through a PR before a
preview of it is promoted.

### CI-VERSION-1: Promote needs the version already declared

WHERE `ci.versionFiles` names version files, IF a preview's commit does not already hold the release version at
each named file's key, THEN promote SHALL refuse it, naming each mismatch, and create no tag or release.

#### Scenario: version not bumped yet

Given `ci.versionFiles` naming `plugin.json` key `version`, and preview `v0.24.0-preview.1` of a commit whose
`plugin.json` says `0.23.1`,
When the human promotes `v0.24.0-preview.1`,
Then promote refuses, naming `plugin.json version is '0.23.1', not '0.24.0'`, and no `v0.24.0` tag or release exists.

#### Scenario: version bumped in the PR

Given the same preview of a commit whose `plugin.json` says `0.24.0`,
When the human promotes it,
Then `v0.24.0` is tagged on that commit and published.

## SPLICE's own repository
Status: implemented

SPLICE is a SPLICE repository: its factory delivers SPLICE's own changes. Two SPLICEs coexist there: the pinned
release runs the factory, and each PR's code is proven by SPLICE's own checks before any release carries it.

### CI-SELF-1: The factory runs the pinned release

WHERE the repository is SPLICE's own, the system SHALL run its factory on a pinned, released SPLICE version installed
at the repository root, its reusable workflows included, so a PR's changes, `kit/` included, never run the factory
before they are released.

#### Scenario: a PR changes the gate

Given a PR changing SPLICE's gate code or `kit/.github/workflows/splice-gate.yml`,
When its CI runs,
Then the `gate / CI gate` check runs the installed pinned release's gate, and the factory's lifecycle commands keep
running the pinned release.

### CI-SELF-2: SPLICE's checks prove a PR's code

WHERE the repository is SPLICE's own, the system SHALL run, from the PR's code, the `check` suite (lint, workflow
lint of the repository's and the kit's workflows, tests and SPLICE's own spec check) for every change, research
included, and the `canary` suite, running the scope, spec check and gate of the PR's own `splice.py`, when
`.github/workflows/`, `.splice/`, `kit/.github/workflows/` or `kit/.github/skills/splice-cli/` change.

#### Scenario: engine change

Given a PR changing `kit/.github/skills/splice-cli/scripts/splice.py`,
When the plan is explained for that path,
Then it selects `check`, `specs` and the `canary` jobs.

#### Scenario: research change

Given a PR adding a research folder,
When the plan is explained for its path,
Then it selects `check`, since repository-wide tests read research folders.

### CI-SELF-3: Releases only through promote

WHERE the repository is SPLICE's own, the system SHALL publish a release only by promoting a preview whose full run
passed and whose version bump landed through a PR, never by a workflow tagging releases on pushes.

#### Scenario: a version bump merges

Given a merged PR moving the version files to `0.24.0`,
When main is pushed,
Then no release is tagged until a full run tags a preview of that commit and the human promotes it as `v0.24.0`.

### CI-SELF-4: Upgrading and rolling back the factory

WHERE the repository is SPLICE's own, the system SHALL move its factory to another release, newer for an upgrade or
earlier for a rollback, through an ordinary upgrade contract whose `splice.py upgrade` changes the SPLICE-owned files,
its reusable workflows included, the pin and its commit together.

#### Scenario: upgrade

Given SPLICE's repository pinning `0.33.0` and a promoted `v0.34.0`,
When the upgrade is delivered,
Then the root `.github/` SPLICE files, `.github/workflows/splice-*.yml` included, are `v0.34.0`'s `kit/.github/`, and `spliceVersion` and `spliceCommit` say `0.34.0` in the same change.

## Preview releases in SPLICE's own factory
Status: implemented

### CI-SELF-5: Trying a preview release in the factory

WHERE the repository is SPLICE's own, the system SHALL move its factory to a preview release, newer for an upgrade or
earlier for a rollback, through an ordinary upgrade contract whose `splice.py upgrade` changes the SPLICE-owned files,
the pin and its commit together.

#### Scenario: trying a preview release

Given SPLICE's repository pinning `0.33.0` and a preview release `v0.34.0-preview.2`,
When the upgrade to `0.34.0-preview.2` is delivered,
Then the root `.github/` SPLICE files, `.github/workflows/splice-*.yml` included, are `v0.34.0-preview.2`'s `kit/.github/`, `spliceVersion` says `0.34.0-preview.2` and `spliceCommit` names that preview release's commit, in the same change.

## Declared release version
Status: implemented

Where version files are configured, the version they declare names the release: a preview becomes that version,
which may skip versions (for example straight to 1.0.0) as long as it is newer than the newest release.

### CI-VERSION-2: Previews take the declared version

WHERE `ci.versionFiles` names version files, WHEN a full run tags a preview, the system SHALL name it after the
version those files declare at the commit, tagging nothing, without failing the run, when they disagree or declare
a version no newer than the newest release.

#### Scenario: a 1.0.0 bump

Given the newest release `v0.25.0` and a commit whose version files declare `1.0.0`,
When its full run passes,
Then the preview is `v1.0.0-preview.1`.

#### Scenario: no bump since the release

Given the newest release `v0.25.0` and a commit whose version files still declare `0.25.0`,
When its full run passes,
Then no preview is tagged, the run stays green, and the reason names the needed version bump.

### CI-VERSION-3: Promote accepts any newer declared version

WHERE `ci.versionFiles` names version files, promote SHALL accept a preview of any version newer than the newest
release whose commit declares it, and refuse one that is not newer.

#### Scenario: skipping to 1.0.0

Given the newest release `v0.24.0` and `v1.0.0-preview.1` of a commit declaring `1.0.0`,
When the human promotes it,
Then `v1.0.0` is tagged and published.

## Protected release tags
Status: implemented

`/splice-init` and upgrades fetch SPLICE releases by their `v*` tags, so in a repository holding SPLICE's source
(SPLICE's own, or a fork publishing it) those tags are created once and never moved or deleted, and releases are
immutable.

### CI-TAGS-1: Setup protects the tags

WHERE the repository holds SPLICE's source, WHEN `github-setup ruleset --apply` runs, it SHALL create, or update in
place, the `splice release tags` ruleset refusing the update and deletion of `refs/tags/v*` tags, and enable GitHub
immutable releases.

#### Scenario: a fork publishing SPLICE

Given a repository holding SPLICE's source with no tag ruleset and immutable releases off,
When `github-setup ruleset --apply` runs,
Then the ruleset `splice release tags` refuses updating and deleting `v*` tags, and immutable releases are on.

### CI-TAGS-2: Doctor checks the protection

WHERE the repository holds SPLICE's source, doctor SHALL report `release-tags`, failing unless an active tag ruleset
refuses the update and deletion of `v*` tags without refusing their creation and immutable releases are on; other
repositories get no such check.

#### Scenario: immutable releases off

Given SPLICE's repository with the tag ruleset but immutable releases off,
When doctor runs,
Then `release-tags` fails, naming immutable releases.

### CI-TAGS-3: Previews and promote only create tags

The system SHALL tag previews and releases only by creating new tags, never updating or deleting one, so both work
under the tag ruleset.

#### Scenario: a preview is tagged

Given the tag ruleset refusing update and deletion of `v*` tags,
When a full run tags `v0.27.0-preview.1`,
Then SPLICE creates the tag object and its ref and writes nothing to an existing tag.

## Release naming
Status: implemented

### CI-PROMOTE-1: One user-visible release name

The system SHALL use "promote" for turning a qualifying preview into a release in workflow and file names, commands, outputs, refusal messages and guidance, except when identifying names rewritten by the upgrade migration and unchanged requirement IDs.

#### Scenario: inspect either release path

Given a repository offering comment-driven releases and the manual fallback,
When the human reads their workflows, commands, results and guidance,
Then both paths say "promote", the manual and comment workflow names are distinct, and requirement IDs such as CI-BLESS-1 remain unchanged.

#### Scenario: a migrated call reports a refusal

Given an existing workflow migrated to canonical release names and a non-qualifying preview,
When the call is refused,
Then the refusal says the preview cannot be promoted, with the same qualification evidence as a canonical call.

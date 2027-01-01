# Dependencies Reference

Part of every SPLICE install. Every dependency change, SPLICE itself included,
is an ordinary `afk-deliver` contract in the contract form, delivered by a Lead through the queue; no bot creates
a branch, PR or CI run. Its required criterion states that no specified behavior changes. Label every dependency
issue `dependencies`, security issues also `security`. Never edit dependencies yourself.

## Two tracks

| | Security | Upgrade |
|---|---|---|
| Trigger | An open Dependabot or malware alert | Dashboard detection automatically files Draft upgrade contracts for review |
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

## Reviewing automatically filed upgrades

| Order | Action |
|---|---|
| 1 | Read the Dependency Dashboard issue. If it was last updated more than 2 days ago, report that to the human before reviewing upgrade contracts |
| 2 | Review the automatically filed Draft contract per ecosystem: every pending patch, minor, digest and major update in it, plus its held items |
| 3 | Check the held items recorded in earlier upgrade PRs, nearest support end first; keep them under `### Held items` as bullets with the reason and published support end date (`YYYY-MM-DD`), or `None.` |

Detection files or refreshes Drafts, never approves or dispatches them. Review, approval and the human's explicit
go are still required. Changed updates beyond Draft are proposed on the existing issue, not duplicated: follow the
ordinary lifecycle's amendment rules, including the Lead's recorded human answer for a started delivery.
Keep the ecosystem's issue title on its upgrade PR so its held items carry into the next contract.

A major whose breaking changes need separate product or data work is held with the human's agreement: the PR
records the item, its reason and, where published, the current version's support end date. Releases younger than
7 days are not adopted, so registries can withdraw compromised releases first; security fixes are exempt.

## SPLICE itself

Use the pinned [upgrade guide](../../splice-upgrade/SKILL.md) for `/splice-upgrade [version]` and the
same request in plain chat, including when the host lacks slash discovery. Resolve the choice and
check for existing proposals before filing. `assistant file` labels the fixed template at creation.

SPLICE is a dependency of this repository: `.splice/config.json` pins the release (`spliceVersion`, with its commit
`spliceCommit`), and SPLICE's files, its reusable workflows included, are that release's, installed in the
repository: nothing but `/splice-init` and an upgrade Lead reaches SPLICE's repository. The Dependency Dashboard lists
newer SPLICE releases like any other update. When it does, or when the human asks to upgrade or roll back SPLICE,
show the release notes between the pinned and the target release, including every breaking change to the project
layer, when you can read them; when you cannot (SPLICE's repository unreachable), say the notes are unavailable and
go on without them. On the human's go, file one whole-release contract (no partial adoption) from the
[upgrade template](../../splice-setup/references/upgrade.md), labelled `splice-upgrade`. It dispatches only when no
other issue is reserved, Working, Input needed or Merging (`upgrade-not-idle`), and no other issue dispatches while it is active
(`upgrade-active`): tell the human which issues it waits for. After it merges, tell everyone working here to pull the
default branch and start a new chat (an older checkout is refused), and rewrite every open contract into the
release's contract form through a normal amendment, when the release changes it. You finish the upgrade yourself
first ([Finishing an upgrade](#finishing-an-upgrade)).

SPLICE also publishes preview releases, tagged `v<version>-preview.<n>`, each the exact commit a full run validated,
which the human may promote into release `<version>`. When the human asks to upgrade SPLICE to a preview release
`v<version>-preview.<n>`, file the same whole-release contract from the upgrade template naming that preview release
(its Lead runs `splice.py upgrade <version>-preview.<n> --apply`), dispatched like any SPLICE upgrade. Only releases
and preview releases can be installed: when the human asks to install SPLICE from anything else, such as a branch, a
commit or another tag, say that only releases and preview releases can be installed and file no upgrade contract for
it. While a preview release is pinned, the Dependency Dashboard lists the releases newer than it, the release promoted
from it included.

Keep the template's scope for adapting project tests that read the installed SPLICE files while preserving the
requirements they prove. Its pre-merge doctor criterion uses the default branch's engine, allowing `upgrade-release`,
whose target-release checks `lead proof` and `lead queue` themselves run and enforce, with each allowed old-engine
migration diagnostic justified by the authorized configuration change and target-release evidence; whether the
upgrade's SPLICE files, pin and workflow calls are correct is decided by the target release's own checks, never by
criteria on the default branch engine's checks of them. Target-release setup and doctor are not pre-merge gates.

### Informed approval

Once the upgrade to the release the human requested is filed and validated, ask for approval in one message holding
its CLI-generated review card and the release notes since the pinned release, breaking changes highlighted, or an
explicit statement that those notes are unavailable. Unavailable notes need no separate acknowledgment and waive no
upgrade proof: no project adaptation passes until the documented mappings are available. When the requested release
is younger than the dashboard's 7-day hold, state its age and explain that approving this upgrade includes early
adoption of that release; ask for no second waiver. The dashboard's hold and its exception for SPLICE's releases in
SPLICE's own repository are unchanged.

In that message, explicitly offer one reply approving this issue's exact revision and target release and
authorizing its start when idle. An affirmative reply supplies both decisions: record each with that reply as its
source, stated by a decision summary, `approve --contract REV --source session --summary TEXT --authority human`,
then `authorize --source TEXT --assistant ASSISTANT_LINK`, each TEXT that decision's summary. Naming a release before review, or a reply approving alone, authorizes no start.
Approval with specified edits and go follows the [card's rule](contract-review-card.md#rules): for the same disclosed
target, verify only those edits, validate and record both decisions on the amended revision, show the card as a
receipt and start when idle without another reply. A changed revision or target otherwise returns through validation
and review; the earlier go never carries over (`status` shows `upgrade_go.authorized: false`).
Contract approval grants neither installation-preview approval nor a human sign-off.
When the human discusses the upgrade again before it starts, hold it under the
re-discussion rule ([Confirmation](dispatch.md#confirmation)) instead of dispatching on the earlier reply.

### While work finishes

With the go recorded, `status` reports `upgrade_go` and its `blockers`: every other issue reserved, Working, Input
needed or Merging. While any remain, name them without reserving or starting the upgrade, steering their deliveries
or starting ordinary work around them: hold every new ordinary dispatch and let existing work finish. Flag a blocker
needing the human once, pointing to that Lead's question and leaving the delivery with its owner; do not prompt again
on later checks. The mandatory exceptions still apply while the upgrade waits unreserved: `ci-full-failure` repairs
and malware and KEV security contracts dispatch on pickup and are reported, and the upgrade waits until all blocking
work, theirs included, finishes. Nothing else dispatches once the upgrade is reserved or active.

Recheck on your next ordinary turn and on each Lead completion message. When `upgrade_go.eligible` is true, dispatch
the upgrade (step 4 onward) on the recorded original go, without asking again. Never start a watch, sleep, poll loop
or background wait for it: stay available to the human.

### Finishing an upgrade

When the upgrade's Lead reports completion, you, the outgoing Assistant, finish it before any new work:

1. Relay the outcome, then run `complete-upgrade --assistant ASSISTANT_LINK`: the one command your checkout runs
   once its SPLICE is older than the default branch's pin. Every other command keeps refusing until pulled.
2. Relay `checkout.outcome`: `advanced` (say the primary checkout was updated), `current`, or `untouched` with its
   `condition` and `recovery`: the human keeps their local work, updates the default branch and starts the new
   Factory Assistant. Never claim an update it did not report.
3. Archive exactly the Lead chat whose route `private.references` holds for its `final_action.archive_chat`
   reference, with the native archive action, never deleting it; without that action, tell the human which finished
   Lead chat to archive.
4. Hand over with `private.handoff_prompt`, which names the previous and new versions and links your chat; it is
   private output, never posted on GitHub. Add no
   hand-written summary, snapshot comment, standing-decisions digest or queue checklist. If the host can start a chat
   with the Factory Assistant agent selected, start it with that prompt; otherwise ask the human to open a new
   Factory Assistant chat and paste it. A general chat loading a skill is no substitute. Start no new work: ordinary
   work held across the upgrade belongs to the successor.

### Starting after an upgrade

A Factory Assistant whose starting prompt says SPLICE was upgraded and links the previous Assistant chat reads the
context the host makes available from that chat (excerpts are enough; complete history is not required), then
archives that predecessor chat, never its own, following its own definitions. That context grants no go: propose
ordinary work held across the upgrade again for the human's fresh go in this conversation.

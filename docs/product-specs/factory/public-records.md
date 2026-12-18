---
type: product-spec
domain: factory
summary: "What SPLICE publishes about a delivery and what it keeps private: assignment identities, private routes and usage, one publication check for every publisher, private setup and Git attribution, reading earlier records and the separately authorized repair of past publications."
implements: []
depends_on: ["docs/product-specs/factory/lifecycle.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/installation.md", "docs/product-specs/factory/learnings.md", "docs/product-specs/factory/ci-and-releases.md"]
---

# Public records and private data

SPLICE stays public and GitHub stays its system of record: contracts, approvals, proofs, acceptances and closures
remain on the issue, where anyone can audit them. What a delivery publishes is limited to the facts that audit
needs and the decisions people reviewed. Details of the workstation, the conversations and the detailed usage
behind a delivery stay on the workstation that produced them.

Terms used below:

| Term | Meaning |
|---|---|
| Public record | Anything SPLICE or its agents write to GitHub (issue and pull request bodies and comments, labels, Project fields, commit statuses, refs, releases, workflow outputs and retained artifacts) and every command result, refusal or status output other than private output, since agents may quote it there |
| Private output | The result fields a local command hands only to its local caller and marks private: an archive route, the detailed usage export, the cleanup sweep's worktree paths and process diagnostics, and the repair inventory |
| Private local state | The per-clone store of facts SPLICE keeps off GitHub, shared by the clone's worktrees, never tracked by Git ([Private state and publication checks](../../technical-specs/factory/private-state.md)) |
| Assignment ID | A random identifier naming one Lead's ownership of one issue, derived from nothing about the workstation, checkout, branch, process or issue |
| Lease ID | A random identifier naming one queue step's hold on the repository's queue lease |
| Chat route | A link or identifier addressing an Assistant or Lead chat in the host |
| Private reference | A random identifier recorded publicly in place of a private fact (a chat route, a human reply, a question, a sent message), resolvable only in the private local state of the clone that recorded it |
| Publication check | The single check every publisher applies to content before it becomes a public record |

A private fact never grants authority. Approval, go, delegation, named-account sign-off, proof and acceptance are
judged only from public records, exactly as before; private local state lets the workstation that recorded a
decision show its human source again, route messages and archive the right chat, and nothing more.

Each feature below states one separately deliverable part: the assignment, routing, usage and lifecycle publication
features are delivered together first; the other publishers, setup and attribution next; reading earlier records
and history repair last, so that prevention ships and is adopted before any past publication is edited. No release
reaches an adopting repository with the new record shapes before it also reads the earlier ones.

## Assignment identity
Status: implemented

### PRIV-ASSIGN-1: Random assignment identity

WHEN a Lead's `start` succeeds, the Lead CLI SHALL identify that Lead's ownership in every public record by a new assignment ID drawn from a cryptographically secure random source, never by a checkout path, machine or process identifier, branch name or a digest of any of them.

#### Scenario: start records an assignment

Given a reserved issue and a Lead in a fresh linked worktree,
When the Lead runs `start`,
Then the start checkpoint names the owner by an assignment ID and contains no path, hostname, process identifier or branch-derived identity.

#### Scenario: same worktree name on two machines

Given two workstations whose Lead worktrees have the same path and branch name,
When each starts a different issue,
Then the two assignment IDs are unrelated and neither reveals the shared path or branch.

### PRIV-ASSIGN-2: Exact local worktree check

IF a Lead command other than `start` and `status` runs in a worktree whose private local assignment does not name both this exact worktree and the issue's current owner assignment ID, and the owner is not a legacy owner matched as in PRIV-COMPAT-2, THEN the Lead CLI SHALL refuse with `wrong-context` without writing anything.

#### Scenario: same branch name in another clone

Given issue 41 owned by an assignment recorded in one clone,
When `proof` for issue 41 runs in another clone's worktree on a branch of the same name,
Then the command refuses with `wrong-context`.

#### Scenario: second worktree of the same clone

Given issue 41 owned by an assignment recorded for one worktree of a clone,
When `queue` for issue 41 runs in another worktree of that clone,
Then the command refuses with `wrong-context`.

### PRIV-ASSIGN-3: Private assignment before the public checkpoint

WHEN `start` runs, the Lead CLI SHALL write the assignment to private local state before writing the start checkpoint, reusing an assignment already written there for the same reservation and worktree instead of drawing another.

#### Scenario: start response lost

Given a `start` that wrote its private assignment and its start checkpoint but lost the lane readback,
When the Lead runs `start` again with the same token,
Then the command finishes the transition under the same assignment ID and writes no second owner.

#### Scenario: checkpoint write fails

Given a `start` that wrote its private assignment but failed to write the start checkpoint,
When the Lead runs `start` again with the same token,
Then the start checkpoint is written with that same assignment ID.

### PRIV-ASSIGN-4: No ownership by guess

IF an issue's public owner is neither a matching private local assignment in the current worktree nor a legacy owner matched as in PRIV-COMPAT-2, THEN the Lead CLI SHALL refuse with `wrong-context` rather than adopt the ownership from a branch name, title, path or chat name.

#### Scenario: private state deleted

Given a Working issue whose Lead's private local state was deleted,
When that Lead runs `proof`,
Then the command refuses with `wrong-context`, naming shelving and a new dispatch as the way to reassign the issue.

### PRIV-ASSIGN-5: Reassignment draws a new identity

WHEN a shelved issue is dispatched again and started, the Lead CLI SHALL record a new assignment ID, leaving every earlier assignment inert for that issue.

#### Scenario: earlier Lead returns after reassignment

Given an issue shelved, dispatched again and started by a new Lead,
When the earlier Lead runs `proof` from its old worktree,
Then the command refuses with `wrong-context` and the new Lead remains the owner.

### PRIV-ASSIGN-6: Random queue lease holder

The queue step SHALL hold the repository's queue lease under a new lease ID per step, renewing or releasing only a lease whose recorded holder equals its own lease ID and recording no login, hostname or process identifier in the lease.

#### Scenario: same account on two workstations

Given one GitHub account running queue steps on two workstations,
When both contend for the lease,
Then each lease names only its own lease ID and neither step renews or releases the other's lease.

### PRIV-ASSIGN-7: Lease diagnostics without workstation details

WHEN queue lease acquisition reaches its wait bound, the queue step SHALL report the final observation by lease ID and expiry, stating whether that lease ID belongs to this clone's private local state, while still distinguishing a live holder from unconfirmed acquisition.

#### Scenario: own expired lease

Given a lease last observed with a lease ID recorded in this clone and an expiry in the past,
When acquisition times out,
Then the refusal names that lease ID and expiry, says it was taken by this clone and claims no live holder.

#### Scenario: no holder observed

Given final reads that observe no lease,
When acquisition times out,
Then the refusal reports unconfirmed acquisition without naming a holder or cause.

### PRIV-SETUP-2: Private local state is private

WHEN SPLICE first writes private local state in a clone, the system SHALL create it outside every tracked tree, readable only by the current user, and refuse to write a private fact where that cannot be verified.

#### Scenario: store tracked by Git

Given a store location that Git would track,
When a command would write a private fact there,
Then it refuses and writes nothing.

## Private routes and human input
Status: implemented

### PRIV-ROUTE-1: Chat routes stay private

WHEN the Assistant records its own chat or a Lead chat for an issue, the Assistant CLI SHALL keep the chat route in its private local state and write to the issue only a private reference to it.

#### Scenario: dispatch with the Assistant chat

Given an Approved issue,
When the Assistant runs `dispatch --assistant LINK`,
Then the reservation holds a private reference and the token digest, and no comment on the issue contains `LINK`.

#### Scenario: Lead chat recorded

Given a started issue,
When the Assistant runs `dispatch --lead LINK`,
Then the issue records that a Lead chat was recorded under a private reference, and its route appears only in the Assistant's private local state.

### PRIV-ROUTE-2: Human decisions are recorded without their raw reply

WHEN a lifecycle record cites a human chat reply as its source (an approval, hold, rejection, go, delegation or answer), the system SHALL publish the decision, its authority and a private reference while keeping the raw reply and its chat route in private local state.

#### Scenario: approval and go in two replies

Given the human approves a proposal in one chat reply and later says to dispatch it,
When the Assistant records both,
Then the approval record names `authority: human`, the exact revision and one private reference, the go is recorded separately with another, and neither record contains the replies or the chat route.

#### Scenario: one informed upgrade reply

Given a validated upgrade card asking to approve and start when idle,
When the human gives one affirmative reply,
Then approval and dispatch authorization stay two distinct decisions citing the same private reference, and go is never inferred from the approval record.

#### Scenario: delegated decision

Given a scoped delegation the human granted in the Assistant's chat,
When the Assistant approves under it,
Then the approval names `delegated-assistant` and a private reference to that delegation, never its chat route.

### PRIV-ROUTE-3: Questions stay in the Lead chat

WHEN a Lead pauses for the human, the system SHALL publish the direct-human case and a reason that passes the publication check, keeping the full question and its options in the Lead chat and private local state.

#### Scenario: boundary question

Given a Working Lead needing a boundary expansion whose question names local files and options,
When it pauses,
Then the pause records the `boundary-expansion` case, its reason and a private reference to the question, not the question text.

### PRIV-ROUTE-4: Answers publish their effect, not their words

WHEN a Lead records a human answer, the system SHALL publish the answered event, whether an amendment is required and a private reference to the quoted answer, never the quote or the Lead chat route.

#### Scenario: answer requiring an amendment

Given a human answer in the Lead's form that expands the boundaries,
When the Lead records it with `amendment: required`,
Then the answer record carries no quote, and the Assistant's amendment cites that answer record's URL as its source.

#### Scenario: clarifying answer

Given a human answer in the Lead's form that only clarifies the contract,
When the Lead records it with `amendment: none`,
Then the answer record names the answered pause, `amendment: none` and a private reference, with no quote or chat route, and a later resume cites that answer record.

### PRIV-ROUTE-5: Named-account sign-off stays public

WHEN a `human: @login` criterion is judged, the system SHALL keep the question on the issue mentioning `@login` and accept only that account's own public issue comment as sign-off, never a private reference or private record.

#### Scenario: private answer from the named human

Given a `human: @alice` criterion and Alice's answer recorded privately from the Lead's form,
When the Lead proves that criterion without a comment by @alice,
Then `proof` refuses the passing verdict.

### PRIV-ROUTE-6: Private facts grant no authority

IF a private reference, route or private record is missing, unreadable, names another issue or contradicts the public records, THEN the lifecycle commands SHALL decide only from the public records, refusing any action the public records do not authorize.

#### Scenario: private approval without a public one

Given private local state holding a human approval reply for an issue whose public records hold no approval of its current revision,
When the Assistant runs `dispatch`,
Then the command refuses with `approval-missing`.

#### Scenario: public answer whose private quote is lost

Given a recorded answer whose private reference no longer resolves in this clone,
When its Lead resumes,
Then resume is judged from the public answer and amendment records alone and the missing private fact is reported, not inferred.

### PRIV-ROUTE-7: Notifications and reports by reference

WHEN a Lead records a pause or completion report, the system SHALL publish the report content only after it passes the publication check and attest a sent Assistant notification by a private reference to the sent message, never by the chat route or the question.

#### Scenario: pause report

Given a Lead that sent its Assistant the issue and its chat link,
When it runs `report --body FILE`,
Then the report record attests the sent notification by a private reference, and `pause-unreported` clears.

### PRIV-ROUTE-8: Exact archive target or none

WHEN a Done issue's closure or acknowledgement is recorded, Assistant `status` SHALL offer `archive_chat` only for the Lead chat route its private local state recorded for that issue's current assignment, otherwise naming the issue and the Lead chat name for the human to archive.

#### Scenario: archive on the report turn

Given a Lead that ran `close` and an Assistant whose private local state recorded that Lead's chat,
When the Assistant runs `status`,
Then the final action is `archive_chat` naming exactly that route.

#### Scenario: route lost

Given a Done issue whose Lead chat route is absent from the Assistant's private local state,
When the Assistant runs `status`,
Then no `archive_chat` is offered and the result names the issue and `Done #N <title>` for the human, choosing no chat by name.

#### Scenario: only a superseded Lead's route remains

Given a Done issue reassigned once, whose private local state holds the earlier Lead's chat route but not the current Lead's,
When the Assistant runs `status`,
Then no `archive_chat` is offered for the earlier Lead's chat.

### PRIV-ROUTE-9: Handoff travels privately

WHEN an outgoing Factory Assistant hands off to its successor, the handoff SHALL carry its chat route only in the private handoff prompt, with no public record naming the predecessor or successor chat.

#### Scenario: upgrade handoff

Given a merged SPLICE upgrade and its outgoing Assistant,
When it hands off,
Then the successor receives the predecessor chat link in its prompt and no issue comment names either chat.

## Private usage detail
Status: implemented

### PRIV-USAGE-1: Public usage holds only Budget accounting

WHEN a Lead records usage at closure, the Lead CLI SHALL publish only the tier, effective Budget, total AI credits used, rework cycles, Budget pauses and coverage, keeping models, per-model credits, model calls, token counts and active and elapsed minutes in private local state.

#### Scenario: closure usage

Given a merged delivery whose session log names two models and their token counts,
When its Lead runs `close`,
Then the public usage record holds its total credits and coverage, and the models, tokens and minutes are only in private local state.

### PRIV-USAGE-2: Cumulative Budget from public totals

The Lead CLI SHALL count an issue's earlier spend from the public Budget pauses and usage records, so that a private detail being absent from a clone never lowers the counted spend.

#### Scenario: re-dispatched on another workstation

Given an earlier Lead on issue 41 recorded a public Budget pause at 600 AI credits on another workstation and was shelved,
When a new Lead on issue 41 has spent 50 credits in its own session,
Then its spend is 650 AI credits.

#### Scenario: public spend already reaches the Budget

Given public earlier spend equal to the Budget and no private usage detail in this clone,
When the new Lead runs `proof`,
Then `proof` refuses with `budget-reached`.

### PRIV-USAGE-3: Unavailable spend is never zero

IF a session's AI credits are unavailable, THEN the Lead CLI SHALL record and report that session's coverage as partial with a null total rather than zero, counting toward the Budget only the spend its public records show.

#### Scenario: earlier session without a total

Given an earlier session whose public usage record has a null total and partial coverage after a Budget pause at 300,
When a new Lead's spend is counted,
Then the earlier spend is 300, coverage is partial and no total is invented.

#### Scenario: current session unreadable

Given a Lead whose own session log cannot be read and no earlier public spend,
When it runs `status`,
Then `spent` is null and coverage partial, never zero, and no remaining Budget is claimed.

### PRIV-USAGE-4: Detailed mirror only on a verified private Project

WHERE the delivery Project mirrors usage, the Lead CLI SHALL write its Model, Agent-min and Elapsed min fields only after reading the Project as private, treating an unreadable or public visibility as public.

#### Scenario: public Project

Given a public delivery Project with every usage field,
When a Lead closes,
Then Tier, Budget, AI credits used and Resource coverage are mirrored and Model, Agent-min and Elapsed min are skipped and reported.

#### Scenario: visibility unreadable

Given a Project whose visibility cannot be read,
When a Lead closes,
Then the detailed fields are skipped as for a public Project.

### PRIV-USAGE-5: Export joins public totals with local detail

WHEN the Factory Assistant runs `splice.py usage`, the system SHALL export one row per public usage record with its public columns, filling detailed columns only from this clone's private local state and leaving them empty otherwise.

#### Scenario: delivery closed on another workstation

Given two usage records, one closed from this clone and one from another,
When the Assistant exports usage,
Then both rows carry their public totals and only the first carries models, tokens and minutes.

## Publication check for delivery records
Status: implemented

### PRIV-PUB-1: Every lifecycle write is checked

WHEN a lifecycle command is about to write a public record (a delivery record with all its nested fields, a contract body, a pull request body, an issue comment or a label), the system SHALL apply the publication check to the complete content before sending anything.

#### Scenario: learnings naming a local path

Given a learnings file whose evidence names an absolute path on the workstation,
When the Lead runs `close`,
Then the check fails before any closure record is written.

#### Scenario: nested field

Given a proof results file whose criterion evidence holds a chat route,
When the Lead runs `proof`,
Then the check fails on that nested field and no proof record is written.

### PRIV-PUB-2: Refusals never echo unsafe content

IF content fails the publication check, THEN the command SHALL refuse with `unsafe-content`, naming only the field path and the failed category, write nothing and print none of the failing content.

#### Scenario: report holding a chat route

Given a report body containing a chat route,
When the Lead runs `report --body FILE`,
Then the result names `report.content` and `chat-route` without the route, and nothing is written.

### PRIV-PUB-3: Signed bytes are never rewritten

The system SHALL NOT remove, mask or alter content to make it pass the publication check, so a contract revision, proof digest or other recorded digest only ever covers the bytes its author submitted.

#### Scenario: contract body with a chat link

Given a contract body whose References cite a chat link,
When the Assistant runs `file` or `amend`,
Then the command refuses with `unsafe-content`, the issue body is unchanged and the Assistant must submit a new body citing a same-repository source.

### PRIV-PUB-4: Copies and retries are checked again

WHEN a command copies a value from an earlier record, a legacy record or its own earlier attempt into a new write, the system SHALL apply the publication check to that copy and refuse rather than republish a failing value.

#### Scenario: retry of an interrupted closure

Given a `close` interrupted after its learnings were checked and written,
When it is retried with a report quoting a path from a legacy record,
Then the retry refuses with `unsafe-content` and the learnings already written are reused unchanged.

### PRIV-PUB-5: Useful citations pass

The publication check SHALL pass links and references to this repository's issues, pull requests, comments, commits, workflow runs and files, SPLICE's repository, repository-relative paths, requirement IDs, refusal codes and summarized command results.

#### Scenario: proof evidence

Given proof evidence citing a workflow run of this repository, `docs/product-specs/factory/lifecycle.md` and `LIFE-START-1` with the summary `21 passed`,
When the check runs,
Then it passes.

### PRIV-PUB-6: Command output follows the same rule

The system SHALL make every lifecycle and tool command result, refusal and status output pass the publication check, naming assignment IDs, private references and repository-relative paths instead of private values.

#### Scenario: wrong-context refusal

Given a Lead command refused with `wrong-context`,
When the result is printed,
Then it names the issue and the expected assignment ID and contains no absolute path.

### PRIV-PUB-7: Unrelated references and private context are a human review

The Factory Assistant's and Delivery Lead's instructions SHALL require reviewing every authored public text, and every earlier text it copies, for what the engine cannot recognize (private contacts, unrelated project references, raw logs, quoted human questions or replies, detailed usage figures and chat links of unfamiliar form) before writing it, citing instead a same-repository source or a short summary.

#### Scenario: quoted human reply in a PR body

Given a Lead about to quote the human's form answer in its PR body,
When it reviews the body,
Then the instructions tell it to state the decision and cite the answer record instead of the quote.

#### Scenario: Lead quoting another project

Given a Lead whose evidence came from a private repository unrelated to the issue,
When it writes its PR body,
Then the instructions tell it to summarize the result without naming that repository.

### PRIV-PUB-8: Private output stays with the local caller

WHEN a local command must hand a private value to its caller, it SHALL place it only in a result section marked private that the publication check exempts and the instructions forbid copying into a public record.

#### Scenario: archive route

Given a Done issue whose Lead chat route resolves in private local state,
When the Assistant runs `status`,
Then the route appears only in the private `archive_chat` action, and the rest of the result passes the publication check.

#### Scenario: sweep diagnostics

Given a sweep that keeps a worktree because a process uses it,
When the sweep reports it,
Then the worktree path and process diagnostics are private output and the public part names only the issue and branch.

## Publication check for other publishers
Status: implemented

### PRIV-OUT-1: Workflows and tools publish through the same check

WHEN SPLICE's workflows or tool commands publish the learnings digest, a release-ready notification, a full-run failure contract, release notes, interface mappings, workflow step summaries or retained artifacts, they SHALL apply the same publication check before writing and refuse failing new content without echoing it.

#### Scenario: release notes naming a workstation path

Given generated release notes whose interface mapping names an absolute path,
When the release workflow publishes them,
Then publication refuses with the field and category and creates no release.

### PRIV-OUT-2: Earlier content is withheld, not republished

WHEN a publisher copies an entry from an earlier record that fails the publication check, or whose free text was recorded before the publication check and author review existed, it SHALL publish an explicit withheld placeholder citing the source record and the failed category, or `unreviewed`, in place of that entry, keeping the entry unresolved and discoverable at its source.

#### Scenario: legacy learnings in the digest

Given a completed issue whose recorded learnings evidence names an absolute path,
When the digest publishes that entry,
Then the page shows a withheld placeholder linking the source checkpoint with category `local-path`, the entry stays unresolved and its source is still collected only after verified publication.

#### Scenario: legacy entry quoting a human reply

Given a learnings entry recorded by an earlier release whose text quotes a human reply and passes every engine category,
When the digest, which runs no agent review, publishes it,
Then the page shows `withheld:unreviewed` linking the source checkpoint instead of the text.

### PRIV-OUT-3: Installer and upgrade output

WHEN `/splice-init`, setup, doctor or `upgrade` writes a pull request, issue comment or summary, it SHALL apply the publication check to that content.

#### Scenario: setup summary

Given a setup run on a workstation whose clone path is under the user's home directory,
When setup writes its pull request body,
Then the body names repository-relative paths only.

## Private setup and Git attribution
Status: implemented

### PRIV-SETUP-1: Only approved setup contents

WHEN setup, `/splice-init` or `upgrade` applies, including after a late change or on a resumed run, it SHALL write only the files and values of the preview the human approved, stopping to show a new preview before writing anything else.

#### Scenario: late change after approval

Given an approved setup preview and a configuration value changed afterwards,
When setup applies,
Then it stops before writing the changed value and shows a new preview.

#### Scenario: resumed setup

Given setup interrupted after some approved steps,
When it resumes,
Then it writes only the approved remaining steps, preserving the completed ones.

### PRIV-SETUP-3: No credentials in URLs or output

IF a remote URL or configured value embeds a credential, THEN doctor SHALL report it by remote name without printing the credential, SPLICE authenticating only through `gh` and Git's credential helpers and copying no credential into a public record or command output.

#### Scenario: token in the remote URL

Given an `origin` URL embedding a personal access token,
When doctor runs,
Then it reports `origin` as embedding a credential and prints neither the token nor the full URL.

### PRIV-SETUP-4: Intended Git attribution

WHEN doctor runs in a clone, it SHALL report whether commits would be authored with a GitHub no-reply address and, if not, give guidance to set a repository-local no-reply address, without changing any global Git configuration.

#### Scenario: personal email as author

Given a clone whose effective `user.email` is a personal address,
When doctor runs,
Then it reports the author address as not no-reply, without printing the address, and shows the repository-local command, changing no configuration.

### PRIV-SETUP-5: Safeguards state who enforces them

The privacy guidance of setup and doctor SHALL label each safeguard as an engine control the CLI enforces, a human review an agent or the human performs, or a platform limit SPLICE cannot change.

#### Scenario: edit history

Given the guidance on comment edits,
When the human reads it,
Then GitHub's edit history and already-sent notifications are labeled platform limits, not engine controls.

## Reading earlier records
Status: implemented

### PRIV-COMPAT-1: Earlier record shapes stay readable

WHEN the system reads a record written by an earlier release in its recorded shape, including an owner holding a path and branch, chat links, questions, quotes and detailed usage, it SHALL accept it as a well-formed legacy record for state, ownership, Budget and closure while never copying its private values into a new public record or command output.

#### Scenario: status of an earlier delivery

Given a Done issue whose records were written by SPLICE 0.36.0 with a path owner and chat links,
When the Assistant runs `status` or `card`,
Then its state is derived as before and the output shows a legacy owner and private references in place of the path and links.

### PRIV-COMPAT-2: A delivery started under the earlier release continues

WHEN a Lead whose issue was started under the earlier release runs a new-release command in the same worktree, the Lead CLI SHALL match the legacy owner to this exact worktree locally and continue as that owner, identifying it in new records by the start checkpoint rather than its recorded path.

#### Scenario: upgrade closed under the new release

Given a SPLICE upgrade started and accepted under 0.36.0 whose Lead runs the new release's `close` in its worktree,
When closure records learnings, usage and the completion report,
Then they are accepted as that owner's closure, name the owner by its start checkpoint and repeat no path, chat link or quote.

#### Scenario: another worktree claims a legacy owner

Given an issue started under 0.36.0 in one worktree,
When a new-release Lead command for it runs in another worktree,
Then the command refuses with `wrong-context`.

### PRIV-COMPAT-3: Mixed-version history stays consistent

WHEN an issue holds records of both shapes, the system SHALL derive one state from them in comment order, counting each earlier session's spend once and keeping obligations, proofs and acceptances raised by either shape.

#### Scenario: pause before, answer after the upgrade

Given a legacy pause with its Lead chat and question followed by a new-shape notification report and answer,
When `status` reads the issue,
Then the pause is resolved by that answer and no legacy value appears in the output.

#### Scenario: one session in both shapes

Given a legacy Budget pause at 300 AI credits and a new-shape usage record of 420 from the same session,
When the issue's earlier spend is counted,
Then it is 420, not 720.

#### Scenario: legacy proof and acceptance

Given a legacy proof and acceptance followed by new-shape closure records,
When `status` reads the issue,
Then the proof keeps its recorded subject, the acceptance stays the closure's acceptance and its completion obligation clears only with the new completion report.

### PRIV-COMPAT-4: Reading never edits

The record readers SHALL NOT edit, delete or re-create an earlier record.

#### Scenario: upgrade adopted

Given a repository upgraded from 0.36.0 with legacy records on closed issues,
When status, card, usage and the digest read them,
Then every comment is unchanged.

## Authorized history repair
Status: implemented

History repair is the only route by which SPLICE edits past publications, separate from the lane naming migration and
from every upgrade. It edits current text in place on an explicit go for an exact preview; it never deletes
conversations, rewrites Git history or claims that a value is erased everywhere.

### PRIV-REPAIR-1: Explicit and separate

The system SHALL edit an earlier public record for privacy only through the `repair` tool command applying a preview the human approved, never during reads, lifecycle commands, upgrades or the lane naming migration.

#### Scenario: upgrade with legacy values

Given a repository with legacy chat links on closed issues,
When an upgrade and its `close` complete,
Then no comment is edited for privacy.

### PRIV-REPAIR-2: Private inventory and preview

WHEN `repair` runs without `--apply`, the system SHALL inventory the findings in this repository's issue and pull request bodies and comments into private local state and print a preview naming each item, its category, its proposed disposition and the preview's digest, without printing the original values or writing to GitHub.

#### Scenario: preview

Given closed issues whose records hold a path owner and chat links,
When the human runs `repair`,
Then the preview lists each comment, its categories and replacement kind with no original value, and no GitHub content changes.

### PRIV-REPAIR-3: Four kinds of material

The repair preview SHALL separate current text it can edit, earlier revisions held in GitHub's edit history, ambiguous material needing a human decision and copies it cannot reach, editing only current text.

#### Scenario: edited comment with history

Given a comment whose earlier revision held a chat link,
When the preview is shown,
Then it lists that comment's current text as repairable and its edit history as remaining, which `repair` does not claim to remove.

#### Scenario: copy in another repository

Given a value quoted in another repository's issue,
When the preview is shown,
Then that copy is reported as unreachable and not edited.

### PRIV-REPAIR-4: Eligible actor

IF `gh` is authenticated as a login outside the trusted authors or without permission to edit an item, THEN `repair --apply` SHALL refuse that item without editing it.

#### Scenario: comment by another account

Given an item written by another account that the current login cannot edit,
When repair applies,
Then that item is reported refused and left unchanged.

#### Scenario: untrusted login

Given `gh` authenticated as a login outside the trusted authors that can edit the items,
When repair applies,
Then every item is refused and nothing is edited.

### PRIV-REPAIR-5: Only while idle

IF any issue is reserved, Working, Input needed or Merging, or a queue step holds the lease, THEN `repair --apply` SHALL refuse with `repair-not-idle`, naming those issues and editing nothing.

#### Scenario: a delivery in progress

Given one Working issue,
When the human runs `repair --apply`,
Then it refuses with `repair-not-idle` naming that issue.

#### Scenario: reservation or live lease

Given only a reserved issue, or no active issue but a live queue lease,
When the human runs `repair --apply`,
Then it refuses with `repair-not-idle` and edits nothing.

### PRIV-REPAIR-6: Consent bound to the exact preview

WHEN `repair --apply` runs, the system SHALL require the approved preview's digest and edit only items whose current bytes and proposed replacement equal those in that preview, reporting every other item as stale.

#### Scenario: item changed after the preview

Given an approved preview and one listed comment edited afterwards,
When repair applies with that preview's digest,
Then that comment is reported stale and left unchanged, and the other items are repaired.

#### Scenario: replacement changed after the preview

Given an approved preview and a later release proposing a different replacement for one item,
When repair applies with that preview's digest,
Then that item is reported stale and left unchanged.

#### Scenario: preview digest missing

Given no approved preview digest,
When the human runs `repair --apply`,
Then it refuses and edits nothing.

### PRIV-REPAIR-7: Repairs preserve the record

WHEN repair edits a delivery record, it SHALL replace only the failing value spans with their deterministic replacements, preserving comment IDs, order, links, markers, operations, outcomes, Budget accounting, recorded contract revisions and proof subjects, so every reader derives the same state as before.

#### Scenario: repaired closed delivery

Given a Done issue whose records hold a path owner and chat links,
When repair applies,
Then its state, owner equality, usage totals, proof subjects and accepted revisions are unchanged and every comment keeps its URL.

### PRIV-REPAIR-8: Changed open contracts need fresh approval

WHEN repair changes the body of an open issue, the system SHALL treat the new body as a new contract revision requiring a fresh approval, never carrying over the earlier approval.

#### Scenario: Approved contract body repaired

Given an Approved issue whose body cites a chat link,
When repair replaces that link,
Then `status` reports the new revision unapproved and the Assistant must approve it again before dispatch.

### PRIV-REPAIR-9: Decisions and copies need their own disposition

The repair preview SHALL list each decision record, its full-text copy in an acceptance record and each digest copy as separate items whose disposition the human states explicitly, applying no default or bulk replacement to them.

#### Scenario: decision record with a chat link

Given a decision record and its acceptance copy both citing a chat link,
When the preview is shown,
Then both are listed for an explicit decision, and an apply without that decision leaves them unchanged.

#### Scenario: digest copy

Given a digest page copying a learnings entry that holds a path,
When the preview is shown,
Then the digest copy is a separate item from its source checkpoint, and deciding the source leaves the copy unchanged.

### PRIV-REPAIR-10: One repair at a time

WHILE `repair --apply` runs, it SHALL hold the repository's queue lease, so no queue step or second repair interleaves with its edits.

#### Scenario: two repairs

Given a repair applying on one workstation,
When a second repair or a queue step starts,
Then it waits for the lease or reports it unavailable, editing nothing.

### PRIV-REPAIR-11: Verified in place

WHEN repair edits an item, it SHALL read it back and verify the exact replacement bytes before the next edit, stopping and reporting on a mismatch.

#### Scenario: readback differs

Given an edit whose readback does not equal the replacement,
When repair verifies it,
Then repair stops, reports that item and applies no further edit.

### PRIV-REPAIR-12: Interrupted repairs resume, repeats change nothing

WHEN `repair --apply` is run again for the same preview, it SHALL verify already-repaired items by readback, finish only the remaining items and leave items already in their replacement form unchanged.

#### Scenario: interrupted after half the items

Given a repair interrupted after editing half its items,
When it is run again with the same preview digest,
Then the edited half is verified and unchanged and only the rest is edited.

#### Scenario: repeat after completion

Given a completed repair,
When it is run again,
Then it edits nothing and reports every item already repaired.

### PRIV-REPAIR-13: The report claims no erasure

WHEN a repair finishes, it SHALL report the items repaired, refused, stale and ambiguous and the material it cannot edit, stating that edit history, sent notifications and copies outside current text may still hold the original values.

#### Scenario: completed repair report

Given a completed repair with repaired and unreachable items,
When its report is printed,
Then it names the unreachable material and makes no claim that the values are erased.

### PRIV-REPAIR-14: Git history is reported, never rewritten

IF a finding is in committed content or a commit message, THEN repair SHALL report it without rewriting commits, force-pushing or editing tags.

#### Scenario: path in an old commit

Given a path in a committed file of an earlier release,
When the preview is shown,
Then the finding is reported as committed content and no Git history changes.

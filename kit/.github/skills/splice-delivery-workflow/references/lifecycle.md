# Delivery Lifecycle Reference

The lifecycle engine behind `splice.py` (skill `splice-cli`, run as `python3 .github/skills/splice-cli/scripts/splice.py`) enforces these rules; this page indexes them for runtime use.

## Lanes And Transitions

The six lanes of the GitHub Project Status field are the lifecycle. PR existence is not a lane.

| Transition | Command | Actor |
|---|---|---|
| New contract → Draft | `assistant file --title=TITLE --body FILE` (creates the issue and Project item) | Assistant |
| Externally filed contract → Draft | `assistant intake --issue N` (adds the Project item; retries reuse it) | Assistant |
| Draft → Approved | `approve` | Assistant |
| Approved → Approved (no prior approval, owner or reservation) | `approve` | Assistant |
| Approved → Working | `start --token=T` (binds the Lead's worktree, acknowledges the revision) | Lead |
| Working → Merging | `queue` | Lead |
| Merging → Working | `release` | Queue step |
| Merging → Done | `merge` | Queue step |
| Working → Done | `complete --contract REV` (confirmed keep-nothing `hitl-explore`, no PR) | Lead |
| Working → Input needed | `pause` | Lead |
| Input needed → Working | `resume` | Same Lead |
| Input needed or Approved (unstarted) → Draft | `shelve` (voids reservation, token and approval) | Assistant |
| Draft or Approved → Done (grouping parent, every sub-issue closed as completed) | `close-parent --source=TEXT` (closes it as completed; no acceptance checkpoint) | Assistant |

No-transition commands: Assistant `validate` and `card` (write nothing), `dispatch --assistant LINK` / `--lead LINK`, `amend`,
`ack --source=EXPLANATION`, `learning-outcome --entry K --result reported|rejected --source=SPLICE-ISSUE-LINK-OR-REASON`,
`learnings-review --learnings URL --entry K --verdict publishable|withheld [--category CATEGORY]` (one verdict for one
learnings entry recorded before author review existed, on its source issue, bound to the entry's current text;
`publishable` refuses `unsafe-content` for an entry failing the publication check),
`authorize --source TEXT --assistant LINK` (an Approved SPLICE upgrade's sourced go to start when idle, bound to its
revision and target; it reserves nothing) and `complete-upgrade --assistant LINK` (a Done SPLICE upgrade, from a
primary checkout older than the pin too: it writes no record, runs no queue step and fast-forwards that checkout
only when clean, on the default branch and strictly behind); Lead `proof --results FILE`, `report --body FILE --notification REF`,
`answer --answer FILE`, `close --learnings FILE --report FILE` and `watch`; both `status`; queue step `promote`.
`pause` in Merging records a request: the next queue step releases the PR to Working, then applies Input needed.
Contracts change only in Draft or Input needed; a started delivery's contract changes only from the human answer
its Lead recorded in Input needed (`amend --approval` that answer record's link).
A source the Assistant records (`approve --source`, `authorize --source`, `shelve --source`, `amend --approval`) is a
same-repository link or a decision summary (what the human decided, its effect and the reason given, in the
Assistant's words), never a reply quote or chat link; `approve --source session --summary TEXT` records a decision
given in the Assistant's own chat, and `--delegation SCOPE` states a delegation's scope the same way.

An issue closed as duplicate or not planned with no item in the delivery Project is `Closed, not delivered`: a
terminal state that allows only `status`, plus `card` for the Assistant, and is never completion. Closed that way but still carrying a card outside
Done, it is inconsistent with `undelivered-card`; the repair is removing the item from the Project.

`assistant --issue N card` reads the exact filed contract in every lane, after closure or in inconsistent state,
without writes or a queue step. Its contract summary is followed by one sourced row per recorded delivery
checkpoint, including closure, learnings, usage and learning outcomes only when recorded. Malformed trusted records
or an unavailable read refuse without a card. Assistant guidance always includes `card`; this authorizes no repair.

## Reporting, Chat Names And Closure

Dispatch records the originating Assistant's chat (`dispatch --assistant LINK`); Leads notify and report to it.
Records hold content (`report --body FILE --notification REF`, `answer --answer FILE`); sending the native message
and opening the native form are the agent's job, recorded only once done.

| Flag | Raised by | Cleared by |
|---|---|---|
| `pause-unreported` | Every direct-human pause, including a pause request in Merging (a legacy pause only when it named the recorded Assistant chat) | Lead `report --notification REF` attesting the notification already sent to the Assistant; never an answer |
| `completion-unreported` | Acceptance by merge or by a `hitl-explore` `complete` | Lead `close`, or Assistant `ack --source` when the Lead cannot close |

Flags are reporting obligations, not lanes or errors; they never expire, change the queue or clear silently. The
cleanup sweep keeps a completed issue's worktree until its `close` or `ack` is recorded (`closure-pending`).

`final_action` in a result is a host action the agent performs, never claims without doing. Chats appear in results
as private references; a result's `private.references` maps each one this clone's private local state resolves to
its route, for the local agent only. No record or local file keeps a question, option, sent message or reply. Never
copy the `private` section into a public record, message or PR.

| Result | `final_action` |
|---|---|
| `start`, `resume` to Working; observing your own queue release to Working | `{"rename_chat": "Working #N <title>"}` |
| Applied delivery hold, including after queue release | `{"rename_chat": "Input needed #N <title>"}`; a hold alone never opens a form |
| `queue` into Merging | `{"rename_chat": "Merging #N <title>"}` |
| `report` of a pause, or `status`, in Input needed before the human's answer is recorded | `{"rename_chat": "Input needed #N <title>", "open_form": {chat, case, reason, record}}` (`chat` a private reference, `reason` the pause's public reason): rename, then open the native question form in your own chat, asking the full question you prepared there; it is not open yet |
| Done, not closed | `close`: the command, a learnings template with its `categories`, and the report shape |
| `close` | `{"rename_chat": "Done #N <title>"}`, then `send_message` to the Assistant (its session a private reference), last |
| Assistant `status`/`ack` after `close` or `ack` | `{"archive_chat": "<private reference of the Lead chat recorded by dispatch --lead>"}`, archiving the route `private.references` holds for it; when this clone's private local state lacks that route, `{"archive_by_human": {issue, chat_name}}` instead: tell the human which chat to archive, choosing none yourself |
| Assistant `complete-upgrade` after the upgrade Lead's `close` | `{"archive_chat": ...}` as above, with `checkout` (`advanced`, `current` or `untouched` with its condition and recovery) and `handoff` (versions); the successor's starting prompt, which links your chat, is `private.handoff_prompt` |

**Closure learnings** (`close --learnings FILE`): `{"entries": [{category, what, evidence, cost, fix, fix_owner}]}`,
each a single line: what cost time or went wrong, its evidence (a command, file or link; no raw logs or secrets),
measured cost or `unknown`, and a proposed fix with its owning source: a project skill, instruction, tool, test, config, workflow or code, or
exactly `splice` when only a change to SPLICE itself would fix it (`close` refuses SPLICE named any other way). Never
propose or make an in-place edit of SPLICE-owned files (`.github/skills/splice-*`, the SPLICE agent,
`.github/instructions/splice.instructions.md`, the contract form, the logic of SPLICE's jobs): describe the change
SPLICE needs in the entry's `fix`, generic and free of project names or data; CI rejects edits of SPLICE's files.
An empty list means no learnings. A daily workflow gathers them into one `learnings-digest` issue for the Assistant.

## The Queue Step

Everything inside Merging is code, never an agent procedure: promotion, merging the default branch, CI, premerge,
merge and release. The queue step runs locally inside the role CLIs with your authenticated `gh`, under a
repository lease. After private-state and context checks, each ordinary mutating command runs one step and reports
it as `queue_step`; `splice.py lead watch` runs steps until its PR merges or is released; `status` never steps. No GitHub
workflow, timer or daemon runs the queue.

If `watch` refuses, check `status` first. Another Lead may have moved the issue: follow the current lane,
including Working or Done. For `wrong-context`, return to the assigned worktree and branch; if ownership
cannot be established, escalate rather than recreating the binding. An untrusted login gives `untrusted-author`
on the command and `wrong-context` on the step. For `private-state-unavailable`, restore safe access without
discarding the store. A failed initial check stops before any lease attempt or queue step, even for another PR.
Each later step needs its own verified lease identity. Retry from the verified assignment only if `status` permits
`watch` in Merging; let cleanup and verification run again. Missing archive routes or preview-only usage detail
alone do not prevent `watch`.

- Only one PR is in CI at a time. Waiting PRs are drafts, which start no CI jobs.
- Only a current-head stamp written by `queue` authorizes entry; a hand-added `queued-for-ci` label is removed.
- Order: fixes for an open full-CI failure first, then oldest first-opened PR.
- A red or cancelled run, a premerge refusal or a pause releases the PR to Working and promotes the next PR.
- Two consecutive failed full runs after an open failure issue freeze ordinary promotions; failure fixes proceed.
- Runner outage (self-hosted runners only): when the holder's run was cancelled before any registered runner with
  its labels picked it up and none is online, the step keeps the slot, reruns the same run so it starts when a
  runner returns, and comments on (or opens) one `ci-runner-failure` notification issue. `status` and `watch`
  report `ci-host-offline`; no Lead command applies, and a pause request still releases.
- PR CI runs are recognized through the configured workflow identity (`ci.workflow` plus `ci.workflowAliases`), so
  a renamed workflow file keeps queueing before and after its rename merges.

## Entry Points

| Role | CLI | Context proof |
|---|---|---|
| Lead | `splice.py lead --issue N <command>` | Its own linked worktree, bound by `start --token` (`branch.<branch>.splice-issue=N`) |
| Assistant | `splice.py assistant --issue N <command>` | Primary checkout of this repository |
| Either, read-only | `splice.py status --issue N --role lead\|assistant` | The role's proof |
| Queue step | `delivery/queue_step.py`, run by the role CLIs | Registered checkout; `gh` authenticated as a trusted author; host lock |

## Results

Every CLI prints one JSON object: `schema`, `ok`, `command`, `issue`, `operation`, `state`, `phase`
(`none`, `queued`, `ci`, `premerge`, `finalizing`), `changed`, `allowed_commands`, `evidence`, `refusal`,
`queue_step`, and `flags`, `report_action` and `final_action` where they apply. `validate` adds `validation`: the
revision, the `classification` (the Kind) and the profile. `status` adds `consistent`, `discrepancies` and `facts`; the Lead's `status`
also gives `proof_template` (each criterion's exact id and subject),
`local_proof` (the local commands the test plan requires for its diff; `splice.py plan` shows them with the PR checks, and `proof`, `queue` and `complete` refuse without a passing result of each for the exact head and base), the PR number and remote
branch once queued, and `budget` (spend against the contract's Budget). Exit 0 = verified success, 2 = refusal,
3 = partial or unavailable (`remaining` lists unfinished writes; retry the same command). Inconsistent state
allows only `status` and the identified retry, plus `card` for the Assistant.

## Refusals

| Code | Meaning |
|---|---|
| `illegal-transition` | The command is not legal from the observed lane |
| `wrong-context` | Wrong checkout, worktree, branch binding or start token; `start` outside a fresh linked worktree; a Lead command in a worktree whose private local assignment is not the issue's current owner (`expected_assignment` names it): ownership is never adopted from a branch, path or chat name, so the Assistant shelves and dispatches again to reassign |
| `unsafe-content` | Content about to be published failed the publication check: `findings` lists each `{field, category}` (`local-path`, `chat-route`, `local-identity`, `credential`, `private-contact`, `terminal-control`) and nothing of the content. Nothing was written and nothing is masked: submit new content citing a same-repository source, a short summary or a decision summary. Usage measurements, `https` links and absolute paths outside personal home directories pass |
| `private-state-unavailable` | The clone's private local state (`splice/private/` in the Git common directory) cannot be located, written, read back, verified as restricted to you and outside every working tree, or reduced. Only confirmed absence skips cleanup. The first command to open a store an earlier release wrote deletes its conversation copies (replies, questions, sent messages, delegation texts) and repair originals before anything else, reporting only `private_state_reduced` counts by kind; `status`, `card` and `validate` still inspect public records and name the `unavailable_aids` without exposing private values |
| `model-mismatch` | With profiles, dispatch lacks a configured or verified effective model (refresh `/splice-preferences`), or start cannot match the session to the reserved selection |
| `owner-conflict` | Another owner, reservation or binding exists |
| `state-unavailable` | A read or write failed or is ambiguous; nothing is assumed |
| `revision-mismatch` | The exact contract digest differs from the acknowledged or named revision, or `resume` while the recorded answer's required amendment is missing |
| `approval-missing` | No recorded approval source for this digest or decision, `--authority assistant` on an `afk-research`, `hitl-explore` or `hitl-spec` contract, `--authority full-failure-reporter` on anything but the `afk-fix` failure contract the reporter filed, `amend` of a started delivery not citing its Lead's recorded human answer, or `resume` on an amendment not citing it |
| `invalid-contract` | The body fails contract validation (its sections, its Kind's required criterion, `afk-deliver` requirement IDs not approved or implemented on the default branch, or the old work form), or a criterion is workflow-owned |
| `kind-change` | `approve` refuses a Kind that differs from the previously approved revision without an approved amendment |
| `no-pr-kind` | `queue` refuses a keep-nothing disposition; use `complete` only after proving it |
| `evidence-outcome`, `classification-change` | The equivalents of `no-pr-kind` and `kind-change` for a contract still in the old work form |
| `post-merge-evidence` | A criterion is provable only after merge |
| `blocked-dependency` | An open blocker blocks the issue; a blocker closed as not planned or duplicate no longer blocks |
| `grouping-parent` | `dispatch` or `start` on an issue with sub-issues; dispatch its sub-issues instead |
| `children-unaccepted` | `close-parent` on an issue with no sub-issue, or with a sub-issue open or closed as not planned or duplicate (each named) |
| `invalid-plan` | Proof results name a criterion outside the Acceptance criteria table, use a subject that differs from its Criterion text, or are malformed; includes incomplete exploration confirmation or sources |
| `fix-requirements-missing` | An `afk-fix` proof names neither eligible restored IDs nor approved or implemented candidate IDs added by its own PR, each marked on a test the fix adds or changes, nor `"no-behavior-change"`; or names `no-behavior-change` while its own diff changes a spec-marked test or spec text beyond structure and rewording features that stay `implemented` on a `mirrors` review verdict. Scenario-to-passing-test mappings are criterion evidence; failing required commands use the existing local-command refusal |
| `spec-review-missing` | A proof's `spec_reviews` lack a `mirrors` or `differs` verdict for a feature the spec check lists under `changed implemented features`, lack a `cleanup` verdict for `changed unnumbered features`, change an unnumbered cleanup's status, name an unlisted feature, are malformed, or keep a `differs` feature `implemented`; for a whole-release SPLICE upgrade, also an absent or incomplete `interface-only` review: no valid `upgrade_review`, an interface adaptation candidate without its `interface-only` verdict, spec edits without a documented mapping, no cited release notes, or an old interface name still referenced and not retained |
| `dirty-worktree` | Uncommitted or unpushed changes |
| `upgrade-not-idle` | `dispatch` or `start` of a SPLICE upgrade (`splice-upgrade` label) while another issue is reserved, Working, Input needed or Merging: wait for them |
| `upgrade-active` | `dispatch` or `start` of another issue while a SPLICE upgrade is reserved, Working, Input needed or Merging: wait until it is Done |
| `splice-core-edited` | `proof` or `queue`: SPLICE's files differ from the default branch's, or a thin workflow calls SPLICE's reusable workflows remotely (for an upgrade, the target release's own `install --check` fails, its lines relayed); premerge: a head keeping the pin changes SPLICE's files. Restore them; only `splice.py upgrade` changes them, and a change SPLICE needs is a learning with `fix_owner: splice` |
| `invalid-pr` | Not exactly one open PR from this branch to the default branch closing only this issue (a missing `Closes #N` is named) |
| `proof-missing` | No current passing proof for every criterion, or no passing result of a required local proof command |
| `proof-stale` | Proof predates the contract revision, the PR's own diff changed, or a human sign-off is older than the latest review pause (`pause --review`) for its criterion on the current revision |
| `reason-missing` | `pause` needs a short public reason stating the decision needed and one of the five direct-human cases (`--case`), with `--review` exactly for `human-signoff` and `--budget` exactly for `budget-beyond-delegation`; an optional `--next-actor` must be the originating Assistant |
| `answer-missing` | `answer` or `resume` without the decision summary of the human's answer, its `amendment` need or, for a sign-off, @login's own issue comment; `resume` before the answer is recorded with `answer` |
| `not-evidence-only` | `complete` on a contract that is not `hitl-explore`, or a PR or own diff exists; `hitl-spec` and every `afk-` kind merge a PR through the queue |
| `unresolved-wait` | An unsettled pause blocks the command |
| `queue-active` | A queue entry, slot or PR run is still active |
| `invalid-report` | The report body is empty, unreadable or malformed; a pause report without `--notification` (the notification already sent); no Assistant destination recorded; or `answer` or `resume` before the pause's notification report |
| `report-missing` | No report is owed in the current state |
| `invalid-learnings` | The learnings body is malformed, names SPLICE core other than as `fix_owner: splice`, or differs from learnings already recorded; or a `learning-outcome` names no SPLICE entry, an unknown result, a `reported` source other than an issue link on SPLICE's repository or an entry already settled otherwise |
| `budget-reached` | Spend reached the Budget: record an extension an existing delegation covers while Working, otherwise `pause --budget`; `resume` of a budget pause without an approved amended Budget above the spend |
| `budget-unavailable`, `invalid-budget` | The budget pause or extension lacks readable spend or valid estimates; a delegated extension is malformed, not above the spend, lacks its delegation or is recorded outside Working; or a Budget outside its Tier's range has no `--budget-reason` |

Queue step release codes: `ci-not-passed`, `proof-stale`, `revision-mismatch`, `premerge-refused`,
`pause-requested`, `stamp-invalid`, `merge-conflict`, `wrong-head-branch`, `splice-core-edited`.

## Branch And CI Subject

Before the first `queue`, inspect and fill the repository's pull request template from the diff and validation:
check `.github/pull_request_template.md` and `.github/PULL_REQUEST_TEMPLATE/`, and root and `docs/` templates.
Preserve its headings, comments, checklist items and ordering; pass the UTF-8 authored body with
`queue --body-file FILE` with the file saved under `/tmp`, including `Closes #N` as its sole closing reference.
A template without an authored body,
an unreadable or empty body, or a PR closing any other issue is `invalid-pr`. Without a template an omitted body
defaults to `Closes #N`; still prefer an authored change and validation description. Reused PRs keep their bodies.

`queue` pushes `HEAD` to the remote branch named exactly after the issue number `N` and creates or reuses the draft
PR from it; the local branch name and binding do not change, and the local branch tracks `origin/N` so `gh pr view`
finds the PR. A push is never cut short by a time limit shorter than the repository's pre-push hook; queue
verifies the remote branch before reporting. PR CI run names are
`#<issue> · PR <pr> · <full head sha>/<full base sha>`; premerge refuses any other head branch or a mismatched
subject.

## Proof

Existing unnumbered features listed under `changed unnumbered features` need an independent read-only `cleanup`
verdict comparing old and new text: every described behavior's meaning is unchanged. Keep the Status line and
status without adding requirement IDs, tests or a status assessment; this exception applies to every Kind.
A new feature still needs IDs, and a legacy document still converts its structure first. A meaning change
converts the feature to numbered requirements, one SHALL sentence each and named scenarios matched to existing
tests by marking them. It stays `implemented` only with passing marked tests for every requirement and a `mirrors`
verdict; otherwise it is `approved`. The Lead reports converted features left `approved`, their untested
requirements and code or spec misalignments at completion; the Assistant relays them and offers a follow-up,
filing only on the human's go.

Before `proof`, commit, then run `splice.py plan`: the test plan for your diff (the local commands to run, narrowed
by the project's selectors, and the PR checks CI will run). Run every local command it lists. `proof --results FILE`
records each criterion's verdict (`pass`, `fail`, `inconclusive`) with evidence. Copy the `proof_template` from
`status`: each `subject` must equal its criterion's Criterion text verbatim, and `evidence` is a list of readable
strings. Its `commands` entries (also `proof_commands` in the plan) name each local command with the exact head and
base; fill in the passed and failed counts. `proof`, `queue` and `complete` refuse without a passing result (at
least one passed, none failed) of every local command the plan requires for that head and base, and only current,
readable passes for every criterion allow `queue` or `complete`.

Specs: run `splice.py specs --contract FILE` on the exact issue body and cite it. A
`hard: spec-conformance` criterion passes when that check passes and every delivered requirement maps to a named
scenario and a passing test marked with its ID. An `afk-fix` adds `requirements` to the results (the template lists
it): restored or added IDs, each mapped through every named scenario to a passing spec-marked regression test in
the fix, or `"no-behavior-change"` for a fix of tests, CI
or tooling, whose own diff then changes no spec text or spec-marked test.
The requirement → named scenario → passing spec-marked test mapping is criterion `evidence`, citing the
contract-aware spec check and test run, not a structured scenario field. For added IDs, proof checks candidate
existence and approved or implemented status, addition by the fix's own PR and a marker on a changed test file;
restored-ID checks stay unchanged. Failing required local commands are refused by the existing local-command
check, under its existing code, before requirement checks apply.

Proof binds to the acknowledged contract and the PR's own diff (proof base to own tip), not the default
branch. Clean merges of the default branch keep it valid: the queue step merges and pushes, with no local re-test.
Own edits, conflict resolutions or contract amendments need new proof of the affected criteria and a new `queue`.

Every criterion is required and provable before merge. CI, premerge and merge are workflow-owned, never criteria:
`validate` refuses a criterion that names them. A check that can only run after merge belongs to a separate
`afk-research` contract.

## Kinds And Working Modes

Every contract declares one Kind; its prefix is the working mode. `hitl-` (human in the loop) works with the human
in your own chat; `afk-` (away from keyboard) works alone. A Kind change is an amendment the human approves
(`approve` refuses it otherwise with `kind-change`).

| Kind | Output | Required criterion |
|---|---|---|
| `afk-research` | One new folder `research/<date>-<slug>/` (report, mock variants, prototype, measurements, benchmark, deck) through a PR; it never chooses between options | One naming the folder |
| `hitl-explore` | Publish a reviewed topic or keep nothing; Tier `critical` | `hard: disposition` for the selected permitted ending, including separate confirmation |
| `hitl-spec` | Spec changes under the specs root (`docs/`) shaped with the human in your chat, their direction being the source, through a PR; nothing outside the specs root except the root README its design index declares as the design's entry page; Tier `critical` | One judged by `human: @login` accepting the final spec diff on the proven head: proof refuses it unless it cites that account's own comment naming the head commit being proven |
| `afk-spec` | Spec changes under the specs root (`docs/`) from an accepted source its References cite (the human's request, an approved PRD, an accepted research recommendation, a decision record, or code truth), through a PR; nothing outside the specs root except the root README its design index declares as the design's entry page | One judged by `agentic:` that the spec matches its source (named in References) |
| `afk-deliver` | Code for approved requirements, or changes touching no specified behavior, through a PR | One judged by `hard: spec-conformance` naming the requirement IDs (approved or implemented on the default branch), or one stating that no specified behavior changes (then the PR changes no spec text or spec-marked test beyond structure-only conversion: headings, status lines, frontmatter; and rewording features that stay `implemented` on a `mirrors` review verdict) |
| `afk-fix` | A narrow fix or small behavior correction with no undecided product choice, its missing requirements when authorized, and its regression test, through a PR | One requiring a regression test that fails before the fix and passes after; at proof you name restored or added requirement IDs (results key `requirements`) with every named scenario mapped to a passing spec-marked test added or changed by the fix, or `"no-behavior-change"` for a fix of tests, CI or tooling |

A change altering the text of a feature `implemented` on the base, in any Kind, keeps it `implemented` only on an
independent read-only review's `mirrors` verdict (the new text still mirrors the code); on a `differs` verdict (it
describes different behavior) the feature must not be `implemented`. The spec check lists those features under
`changed implemented features` and `proof` requires their verdicts (results key `spec_reviews`); nothing in the
contract declares a rewording, and the Assistant never asks the human about it.

| Mode | How you work |
|---|---|
| `hitl-` | In plain chat: a conversation, one topic at a time, each with your view and reason. Every decision comes from the human, never from your own answer or a sub-agent review; never reopen a Decided boundary unless the human does. Use native question forms only for the five direct-human cases in Input needed, whatever the choice's complexity. Decisions land on the board (`hitl-explore`) or the shaped specs (`hitl-spec`), not in issue comments. Clarifications, notifications and your completion report reach the Assistant as for `afk-` |
| `afk-` | Alone. Ask the Assistant clarifications while Working; Input needed for [delivery holds](#delivery-holds) and the five direct-human cases ([Pausing](#pausing-and-escalation)) |

Both modes ask the person a `human:` criterion names directly (below) and report completion to the Assistant.
`complete` is for keep-nothing `hitl-explore` only; `hitl-spec` and every `afk-` kind merge a PR through the queue.

**Exploration**: use [Exploration](../../splice-exploration/SKILL.md) for contract fields, confirmation and proof.
Only a fixed-source agreed edit replaces `afk-fix` defect evidence with exact comparison and a whole-topic check.
The queue never transports a publication confirmation to another head. Even a clean update requires release
to draft and Working, fresh review and confirmation, proof and submission. Ordinary proof transport is unchanged.

**Historical decision record**: use only the frozen text at acceptance, not a later edit. It holds
the topic and goal; numbered decisions (desired behavior, what not how, each with its reason); rejected options
with reasons; what is not decided; the facts relied on, cited (research folders included); the specs it affects;
and the earlier records it supersedes. Research folders and decision records are dated inputs, never authority: only specs state desired
behavior.

Contracts approved in the old work form keep moving (`status`, `proof`, `queue`, `shelve`, `complete`); `validate`,
`approve` and `amend` refuse that form, naming the contract form. Done contracts are never changed.

## Pausing And Escalation

- **Clarification, while Working.** A question another agent can answer from existing authority (the contract and
  its References, approved specs, the human's recorded decisions) is a clarification: ask your originating
  Assistant by agent-to-agent message and keep working Working, with no pause and no question form. Its cited
  answer never amends the contract; work inside the contract with it.
  A question only the human can decide, including a choice between or a change of Decided points, goes straight to
  the direct-human sequence, never first to the Assistant as a clarification.
- **Direct human input.** In either mode, use the direct-human sequence only for one of five direct-human cases:
  a clear need to change intent (`intent-change`), a boundary needing expansion (`boundary-expansion`), inability to
  converge on a solution after trials (`cannot-converge`), Budget beyond any existing delegation
  (`budget-beyond-delegation`) or a `human:` sign-off (`human-signoff`). Repeated failures with another defensible
  approach inside the contract are no case: keep diagnosing under the persistence rules.
- Every question for the human states the decision in the user's terms (what they would notice, not the
  mechanism), the real options, each with your view and a reason, and your recommendation, with no internal jargon.
  The public pause reason stays a short summary of the decision needed that passes the publication check; the
  question and its options stay only in your chat. If one option is indefensible there is no decision: it is a defect to
  fix within the contract.
- **The direct-human sequence**, in this order, never claiming a step not yet done:
  1. `pause --case CASE --reason=SHORT_SUMMARY` (adding `--review AC-n` for `human-signoff`,
     `--budget ...` for `budget-beyond-delegation`). The issue records the case and the reason; the question is
     never recorded. Its `report_action` is the notification due.
  2. Notify your originating Assistant with the native message tool: only that you need the human's attention,
     identifying the issue and your chat link. Do not send the question, summary, reason, options or recommendation.
     Then record it: `report --body FILE --notification REF`, FILE containing that attention-only notification,
     REF attesting the message already sent; the record attests it by the recorded Assistant route reference and
     nothing of the message is stored. If the
     message could not be sent, say so and stop there: never open the form or claim the Assistant was notified.
  3. When `report` or `status` offers `final_action.open_form` (Input needed observed; a pause requested in Merging
     waits for the queue to release and apply it), rename to `Input needed #N <title>`, then open the blocking native
     question form in your own chat; its input-needed badge marks this waiting delivery.
     If the form is unavailable or auto-answered by the host (including "The user is not available" in Autopilot or
     auto-reply mode), that result is not a human answer: post the full question and its real options visibly in this
     Lead chat, explain the host limitation and ask the human to use interactive mode with auto-reply disabled to
     answer. Then stay in Input needed and end the turn without choosing, recording an answer or resuming.
     Never claim a blocking form or input-needed badge that the host did not leave open.
     Never say a question is open or pending unless the host shows it waiting for the human's input.
  4. The form states the problem with your contract and asks whether a contract update, a workaround inside the
     contract or a clarification applies, offering only real options consistent with named-human sign-off and
     safety.
  5. Record the human's answer: `answer --answer FILE` with `{"summary": "<decision summary>", "amendment":
     "required" | "none"}`, before any amendment or resume. The decision summary states what the human decided, its
     effect and the reason given, in your words, never theirs; the issue records the answered pause, the summary and
     the amendment need, and no copy of their reply is kept on the issue or in private local state.
     `required` when the answer changes the contract or Budget: send the recorded answer's link to the Assistant for
     amendment and stay in Input needed. `none` for a clarification or a workaround inside the contract.
  6. `resume --contract REV [--answer FILE]` on the recorded answer and, when it is `required`, on the approved
     amendment citing it. `resume` refuses `invalid-report` without step 2, `answer-missing` without step 5 and
     `revision-mismatch` while a required amendment is missing.
- A human criterion (`human: @login`), in either mode: asked last, once every other criterion passes. Then `proof`
  and `status` return `human_review`: the criterion, @login, the exact commit, PR and evidence to review, and the
  review pause to run, `pause --review AC-n --case human-signoff`, so you wait in Input needed. Run the direct-human
  sequence (the recorded Assistant link is not a request to relay it). If @login is the account your `gh` runs as,
  they are the human in your chat: ask them in your native form with the criterion, the exact commit, PR, artifact or
  decision record and the judgment needed; on their answer, post their sign-off of that exact commit as their own
  reply on the issue, a public statement of their decision rather than a transcript of the form answer, noting it
  came from your chat without a chat link, then record their answer by its decision summary citing that comment in
  `evidence`. Otherwise post the question on the issue, mentioning @login, and end your turn with the
  question addressed to the human. Record the answer with the link to @login's own comment in
  `evidence` (`answer` refuses any other account's comment, and no proxy answer counts as their sign-off), resume,
  and cite that link as the criterion's evidence: `proof` refuses anything else, including a sign-off with no review
  pause for that criterion on the current contract revision or older than the latest one, and `queue` and
  `complete` refuse such a sign-off until it is proven again. Never post an answer for anyone else. The Assistant
  never relays or answers a human criterion, even with delegated authority. A rejection means rework and a new
  review.
- While waiting on the human, end every turn, including agent-started turns, with the question addressed to the
  human as "you", never a report to the Assistant.
- A spec defect (wrong, missing or contradictory), in any Kind: never fix it on your own authority. Ask the
  Assistant for a cited clarification while Working only when existing authority can settle it; when the correction
  needs changed intent, expanded boundaries or a choice between Decided points, go straight to the direct-human
  sequence without asking the Assistant first. The Assistant amends the contract from your recorded answer to cover
  the spec fix, then fix the spec in the same PR. A `hitl-explore` comes first only when the fix needs an undecided
  product decision in a separate session.
- Budget reached: when an existing scoped budget delegation covers the extension, ask the Assistant, which
  authorizes it citing that delegation; record it while Working with `answer --answer FILE`: `{"summary": "<the
  authorization's decision summary>", "event": "<the Budget request link>", "budget": {"limit": N, "authority":
  "delegated-assistant", "delegation": "<the delegation's scope>"}}`, N the new total limit in AI credits above the
  spend, the delegation stated by its scope as a decision summary, never the message's words or link. No pause, no form; that
  limit is the effective Budget for this contract revision. Otherwise `pause --budget --completion PCT
  --remaining-credits N --case budget-beyond-delegation --reason=SHORT_SUMMARY` with your best
  estimates,
  then the direct-human sequence; resume only on an approved amended Budget above the spend. Unreadable usage stays
  null; never estimate spend.
- An ended turn never resets owned work to Approved.

## Delivery holds

Before start, withhold dispatch without changing the lane. On a request from the human or originating Assistant,
the owning Lead immediately stops consequential work and owned watches, preserving work, proof, PR and remote CI.
Run `pause --hold --reason=SUMMARY --resume-by human` with a public reason. Add `--resume-by originating-assistant`
only within existing authority. Never mix with intervention fields. End the turn without a question, notification,
report, answer, form or badge claim for the hold. In Merging the queue skips promotion and merge, lets authorized
checks finish, then releases to draft and Input needed. While pending, observe only. On application perform the
offered `Input needed #N <title>` rename, including on a later `status`. Both roles see `facts.hold`.

Only the same Lead runs `resume --contract REV --hold EVENT --source URL --summary TEXT`. Use the current
`facts.contract`, `facts.hold.event`, decision comment URL and public decision summary. Verify a fresh explicit
authorization on this issue after the hold and any amendment:

- The human posts the decision directive `/splice-resume EVENT OWNER REV human` from a trusted human account,
  using `facts.owner`. Never post it for them or copy a reply.
- Only the originating Assistant may run `authorize --hold EVENT --assistant LINK --source APPROVAL_URL` in
  the primary checkout and supply the resulting decision URL. This checks the original chat and dispatch and
  cites a prior delegated approval with the explicit scope `Resume delivery holds on this unchanged contract`.
  Never infer or broaden that scope. Without it use human authorization.

Discussion, citations, prior approvals, session changes and finished checks never restart work. A human pause
can coexist with a hold in either order. Follow the normal intervention sequence and its separate `resume`
without `--hold` for that pause. Only the last resolution restores Working and its rename. On explicit human
stand-down the Assistant uses `shelve --source TEXT` only after release and terminal checks, keeping work and
evidence in Draft without acceptance.

## Execution Profile

The contract's Tier and Budget section reads `<tier>, <AI credits>`. When `config.json` sets `executionProfiles`,
dispatch binds your Tier's verified effective model in the token; delegate only to sub-agents that inherit your model, unless the
contract's Boundaries allow a separate model. With or without execution profiles, `status` reports
`budget`: the AI credits spent on this issue against the effective Budget (the contract's, or an approved
extension's limit). `spent` is cumulative: `session_spent`, from your session log with sub-agents, plus
`earlier_spent`, what earlier Lead sessions on the issue recorded in their budget pauses and usage records, so a
re-dispatch never restarts at zero and a session whose total is unavailable leaves coverage partial, never zero.
Once spend reaches the Budget, `proof`, `queue` and `complete` refuse
`budget-reached` until a delegated extension or the budget pause, and again at an extension's limit.
`start` checks only the reserved model, never reasoning effort. `close` records a public `usage` checkpoint holding
every usage measurement (tier, effective Budget, the model observed and the credits of each model used, total AI
credits, model calls, input, cached-input and output tokens, active and elapsed minutes, rework cycles, Budget pauses
and coverage), keeps nothing of it in private local state, and mirrors every measurement to the Project's usage
fields of the same names, whatever the Project's visibility; before it, `status` lists the fields it cannot be
mirrored to in `close.usage_fields`.

# Dispatch Reference

For shared Lead models or budget ranges, use the pinned `splice-config` skill. If the host lacks slash discovery,
explain that limitation and use `/splice-config` on a host supporting project skills at this pin, not direct edits,
reinstallation or a plugin upgrade. Confirmation requests a Draft only.

Use `/splice-preferences` for personal changes. Read `splice.py preferences` privately when estimating:
preferred ranges are advice only. If unavailable, explain repair and estimate from repository guidance.
Only repository ranges govern exception reasons; preferences never authorize spend, extensions or dispatch.
If usage suggests a cheaper mapping, propose it to the human and wait for their decision.

Immediately before step 4 with profiles, read `splice.py preferences` again. For the contract Tier verify
only its effective ID (a supported personal override wins even if the shared model retired; other tiers use
their configured ID) through the [signed-in host guide](../../splice-cli/references/tier-guide.md).
Use its current-host discovery, including the active provider's read-only root catalog if the native tool
lists no IDs. Recheck the exact effective ID on that same source now, not a cached preview or another runtime.
Append `--verified-model=ID` to `dispatch --assistant ASSISTANT_LINK` only for that freshly verified ID.
Never attest from settings alone. On unreadable models, unavailable selection, failed verification or
`model-mismatch`, stop before creating a chat; explain how to restore access or refresh, set or clear
with `/splice-preferences`, never substitute. Without profiles omit the option. Keep inventory private.

Run every command from the primary checkout as `python3 .github/skills/splice-cli/scripts/splice.py assistant --issue N <command>`
(skill `splice-cli`).
Call each command separately with literal arguments; read its JSON result before the next call. Never pass values
between commands through shell variables, command substitution, heredocs or pipelines. Each prints one JSON result:
exit 0 success, 2 refusal (read `refusal.code`), 3 partial or unavailable (retry the same command).

Before step 1, write each contract body with the host's file tool and file it with
`splice.py assistant file --title=TITLE --body FILE` (no `--issue`).
The title is explicit and required; the engine creates the issue in Draft. For a contract filed outside SPLICE,
or a filing result that identifies a created issue but failed to board it, run `splice.py assistant intake --issue N`.
Do not retry `file` after creation or write a lane manually. `status` and `doctor` list open contracts missing from
the board; select one before intaking it, leaving unplanned backlog unchanged.
For every Kind, verify filing succeeded in Draft before review and show its CLI-generated `review_card` as
plain chat text per [Contract Review Card](contract-review-card.md). Never propose an unfiled draft or use a
question or user-input form for contract review, approval, changes or dispatch go. After an intake recovery or
an amendment, use `assistant --issue N card` for that issue's exact current body and recorded delivery facts.
It is read-only in every lane and after closure; never shelve, amend, approve or dispatch merely to obtain a card.
Record every human approval, change request, hold, rejection and dispatch go on the same issue through the
applicable lifecycle checkpoint or an issue decision comment, with its authority and a decision summary (what the
human decided, its effect and the reason given, in your words, never theirs); no copy of the reply or its chat
link is kept in a public record or in private local state.
Keep a held new proposal in Draft without approving or dispatching it. Reject on the same issue as not planned
with its reason and decision summary, removing its Project item, never claiming delivery.

| Step | Action | Writes |
|---|---|---|
| 1 | `validate` (optionally `--body FILE` for a candidate body) | Nothing: prints the result and the exact revision |
| 2 | Obtain approval per [Approval](#approval) | None |
| 3 | `approve --contract REV --source URL\|session [--summary TEXT] --authority human\|assistant` (or `--authority delegated-assistant --delegation SCOPE`); it re-runs every validate check | Approval checkpoint; lane Approved; `agent-ready` |
| 4 | Only after the human's explicit go for this issue in the current conversation ([Confirmation](#confirmation)): `dispatch --assistant ASSISTANT_LINK` | Reservation with a private reference to this Assistant chat (its route stays in private local state) and a token digest; `agent-taken`. The result returns `lead_chat_name` as `Working #N <full issue title>`, prints the token once and, with execution profiles, the canonical tier and `model` to create the Lead with (it refuses a Tier with no model) |
| 5 | Create one visible native Lead chat (`create_session` in the current session, `worktree: true`) with the prompt below, on the `model` dispatch printed when the repository configures execution profiles. Use exactly the `lead_chat_name` returned by `dispatch --assistant` as the created chat's name | None |
| 6 | `dispatch --lead LEAD_LINK` with the chat link the host returned | Lead-chat record, by a private reference, that archiving targets; the route stays in private local state; the Lead never waits for it |

### Milestone before reservation

Before any Lead reservation (ordinary dispatch, a retry or an automatic pickup), use the next release already
established in the current planning context. Read the selected issue's milestone on GitHub. If it is missing or
mismatched, assign the selected issue to the exact next-release milestone with
`gh issue edit ISSUE --milestone "NEXT RELEASE"`; leave an already-correct milestone unchanged. Before running
`dispatch --assistant`, verify the exact milestone on GitHub with `gh issue view ISSUE --json milestone`. This applies
to ordinary dispatches, retries and automatic pickup exceptions, without changing their existing authorization rules.
If the established next release is unclear or GitHub cannot confirm the exact assignment, report the blocker and do
not dispatch. Never guess the next release from related issues or change the milestone of an unselected issue.

After reading the `validate` result, use its literal `contract` revision in the separate `approve` call. `--source`
is `session` with `--summary TEXT`, the decision summary, for a go the human gave in this chat; for a contract you
approve yourself, the same-repository link to the acceptance it traces to. `SCOPE` states the delegation's scope as
a decision summary, never the message's words or link. `ASSISTANT_LINK` is this chat's exact link from
`get_current_session`; Leads report to it.

The Lead's `start --token` binds its own fresh worktree to the issue, checks only its model against the
reserved selection (when profiles applied; `model-mismatch` on a discrepancy) and moves the issue to Working.
If the fresh worktree is clean and unbound but behind the current remote default branch, `start` fast-forwards it and
continues with the same token. It refuses dirty worktrees, branches with their own commits or branches already bound
to an issue.
Parallel dispatches never
collide: each Lead binds itself. If a Lead was never created, lost its token, or `dispatch` failed before printing
one, dispatch again: the new token voids the earlier one.

Prompt for step 5:

```text
Deliver <GitHub issue URL> (contract revision <revision>)
Read `.github/instructions/splice.instructions.md`, then load the `splice-delivery-lead` skill and follow it.
Start, from your worktree's root, with `python3 .github/skills/splice-cli/scripts/splice.py lead --issue <issue number> start --token=<token>`.
Reload the `splice-delivery-lead` skill after any context summary or after loading another skill, before further delivery actions.
Never start another Delivery Lead.
Originating Assistant: <exact Assistant link from get_current_session>
```

| Situation | Command |
|---|---|
| Human starts discussing a dispatched, about-to-dispatch or amending issue | Message its running Lead to hold consequential action, or hold the dispatch or amendment; ask the human and act only on their explicit confirmation. Before start leave the lane unchanged. The Lead records a delivery hold independently of any human decision |
| A Working Lead asks a clarification (an agent-to-agent message) | Answer from the contract and its References, approved specs or the human's recorded decisions, citing that source, with the native message tool; the contract does not change and the Lead stays Working. When no existing authority covers what it asks (changed intent, an expansion), say it needs the Lead's direct-human question; never authorize a contract change as a clarification |
| A Lead notifies you before opening its direct-human form (only the issue and its chat link, with no question content) | Draw the human's attention only to that Lead, with its link. A notification carries no question to answer or relay. Never re-ask its question in a form of yours, answer it for the human or collect the answer elsewhere. Do not infer a blocking form or native input-needed badge from the notification: the host may make the form unavailable or auto-answer it |
| A Lead in Input needed sends you its recorded human answer changing the contract (`amendment: required`) | Amend from that recorded answer while the issue stays in Input needed: `validate --body FILE` reflecting it, then `amend --body FILE --contract OLD --approval ANSWER_LINK`, ANSWER_LINK being the Lead's answer record (`amend` refuses any other source for a started delivery). Never ask the human the Lead's question again; the same Lead resumes on the amended revision |
| A Lead needs more Budget | Only within an existing scoped delegation covering budgets and that limit: authorize the extension citing the delegation and tell the human in your next reply; the Lead records it while Working (`answer` with its decision summary and `"budget": {"limit": N, "authority": "delegated-assistant", "delegation": "<the delegation's scope>"}`), with no pause or form. Otherwise the extend-or-stop decision is the human's, in the Lead's own direct-human form: point to the waiting Lead, never re-ask it; amend the Budget from its recorded answer, or `shelve` on a recorded stop |
| Human shelves paused, or Approved unstarted, work | `shelve --source TEXT`, TEXT the decision's summary or a same-repository link (Input needed or Approved → Draft; voids the reservation, token and approval; branch, PR and evidence kept) |
| Re-entry after shelving | `approve` the current contract, then, on the human's go, dispatch a new Lead (step 4 onward) |
| A Lead pauses on a human criterion (`human: @login`) | The Lead asks @login directly, in its own chat or on the issue. Never relay or answer the criterion, even under a delegation or autopilot; you may only tell the human which Lead waits for their sign-off, with its link |
| Completion message from a Lead | Relay it to the human. The Lead's `close` already recorded the report, so `status` offers the archive this turn. A SPLICE upgrade's completion follows [Finishing an upgrade](dependencies.md#finishing-an-upgrade); any other completion is also when you recheck an authorized upgrade waiting for idle ([While work finishes](dependencies.md#while-work-finishes)). For formerly unnumbered features converted and left `approved`, relay the named features, requirements without a passing marked test and any code or spec misalignment; offer follow-up work bringing them to `implemented`, filing that contract only on the human's go. Otherwise draft the follow-on contracts: a completed `hitl-explore` is not permission to specify or build; offer `afk-spec` only from accepted sources; a merged `afk-spec` leads to `afk-deliver` contracts for its approved requirement IDs, grouped into reviewable changes, and a merged `hitl-spec` to `afk-deliver` or `afk-fix` contracts for the approved requirements it leaves |
| A Lead cannot close (crashed or deleted chat) | Relay the outcome to the human, then `ack --source=EXPLANATION` |
| `status` or `ack` returns `final_action: {"archive_chat": REF}` | Archive exactly the Lead chat whose route `private.references[REF]` holds, with the host's native archive action; it appears in Done. Never delete it: the human does, from Done. With `archive_by_human` (the route is not in this clone's private local state, e.g. the cleanup sweep removed the delivery's worktree and expired its routes, or it closed in another clone), or without an archive action, tell the human which chat to archive by its name, choosing none yourself |
| Issue found duplicate, or decided not planned | Close it now per [Close without delivery](../../splice-github-issues/SKILL.md#close-without-delivery); never complete it |
| Grouping parent (an issue with sub-issues) | Never dispatch it (`dispatch` refuses `grouping-parent`). Once every sub-issue is closed as completed, `status` offers `close-parent`: run `close-parent --source LINK` (Done, closed as completed). A sub-issue closed as not planned or duplicate proves nothing (`children-unaccepted`): bring the parent to the human, to file a replacement sub-issue or close the parent as not planned |

Send no message into a Lead chat waiting on the human, except a human-requested hold.
Answers the Lead needs from the Assistant come only after the human's answer is recorded.

## Each turn

When doctor reports "no Board view grouped by Status", preview `github-setup project` and show the proposed
Board repair. Run `github-setup project --apply` itself only on the human's explicit approval of that preview;
without approval, create nothing. Use this same setup step, never ask the human to create the view manually.
The step also previews missing usage fields and any Status-option changes: approval must cover every change
it would apply. Other repairs still follow the normal contract rules.

| Check | Action |
|---|---|
| Start of a chat | Run the splice-setup doctor silently once; say nothing when every check passes. Explain a failing check in plain words and file its fix as an ordinary repair contract for a Lead, never a Finalize SPLICE setup contract. If `version-pin` says this checkout is older than the default branch's pin, ask the human to pull the default branch and start a new chat, filing nothing. The approved missing-Board repair above is the only direct repair exception |
| Assigned issues | Read `status` for `pause-unreported` and `completion-unreported`; chase missing reports without steering or messaging a Lead waiting on the human. Flags never expire or clear silently |
| Leads in Input needed | For each one waiting on a human criterion whose @login is not the human you work with, read new comments on its issue from that account; do not message the Lead before its human answer is recorded. Tell the human, as an FYI, who is holding what ("3 issues wait on @alice: #41, #44, #52, oldest asked 2 days ago"), so they can nudge that person |
| Open learnings digest (`learnings-digest` label, a [notification](../../splice-github-issues/SKILL.md#notification-issues)) | Read it, with learnings recorded since on its not-captured issues. Propose to the human duplicate groupings, the fixes worth making with their owning source (a project skill, instruction, tool, test, config or workflow) and rough size, and an order. For each proposed fix, cite the recorded evidence it rests on and state how certain it is (measured, observed once or suspected). A fix owned by SPLICE core (`fix_owner: splice`, the digest's SPLICE core section) follows [Barrier](#barrier): each stays listed, marked not yet reported, in later digests until its SPLICE issue is filed or the human rejects it; record that with `learning-outcome --entry K --result reported --source SPLICE-ISSUE-LINK` or `--result rejected --source=REASON` on its issue. Draft contracts only for the fixes the human chooses (validate, approval, per-issue go); close the digest once triage is decided. Never edit it. An entry shown `withheld:unreviewed` was recorded before author review: read it at its source and review it for the material the publication check cannot recognize, then record one verdict for that one entry on its source issue, `assistant --issue N learnings-review --learnings URL --entry K --verdict publishable`, or `--verdict withheld --category CATEGORY`; never a blanket verdict for other entries. `publishable` refuses `unsafe-content` for an entry failing the publication check: record `withheld` with that category instead |
| Open `ci-runner-failure` issue | A repository cause becomes an ordinary contract you write; a runner or host cause goes to the human. Close it once no longer relevant |
| Dependency upkeep, SPLICE upgrades included | Follow [dependencies.md](dependencies.md) |

## Approval

The human never writes a contract; you write every one.

| Kind | Approval |
|---|---|
| `afk-research`, `hitl-explore`, `hitl-spec` | Show the human the one-screen [contract review card](contract-review-card.md) in chat and approve only on their go: `approve --contract REV --source session --summary TEXT --authority human`, TEXT the approval's decision summary. A requested change means fixing the contract, validating again and showing the card again; approval with specified edits and go follows the card's rule, with the updated card a receipt rather than another question |
| `afk-spec`, `afk-deliver`, `afk-fix` | Present the generated issue-linked card in plain chat too. The contract traces to something the human already accepted (their request, an approved PRD, an accepted research recommendation, a decision record, approved requirements, a reproduced symptom): approve the contract yourself with `approve --contract REV --authority assistant --source URL`, URL being that traced acceptance's same-repository link, or `--source session --summary TEXT` when the acceptance was given in this chat (their request), TEXT stating it. `approve` refuses `--authority assistant` for `afk-research`, `hitl-explore` and `hitl-spec` (`approval-missing`) |

Only unresolved exploration needing its own session becomes a `hitl-explore`, unless the human shapes the spec text themselves in a
`hitl-spec`. Under a delegation covering contract changes
([Delegation](#delegation)), approve with `--authority delegated-assistant --delegation SCOPE`. Approval never
dispatches: each dispatch still needs the human's explicit go ([Confirmation](#confirmation)).

## Kinds

At intake, classify each request first: **spec text the human wants to shape themselves** with a Lead, a
**decision** (something about what the product should do is still undecided, with no spec text the human shapes),
a **defect** (something broken needing a narrow fix or small behavior correction, whether or not a
requirement already covers it) or a **redesign or new feature** (already decided in the human's request or an
accepted source). The class picks the Kind: spec text the human shapes is a `hitl-spec` (no `hitl-explore` first, even while
something is undecided), a dedicated exploration a `hitl-explore`, a defect an `afk-fix`, a redesign or
new feature an `afk-spec` (then `afk-deliver`), or an `afk-deliver` when it
touches no specified behavior; missing evidence first is an `afk-research`. Load the `splice-spec-authoring` skill
before writing a contract that touches specified behavior, and pick the Kind from the work
([Kinds](../../splice-github-issues/SKILL.md#kinds)), never from prose:

| The work | Kind |
|---|---|
| Findings, mock variants, a prototype, measurements or a benchmark, without choosing between options | `afk-research` |
| Spec text the human wants to shape themselves, live with a Lead | `hitl-spec` (Tier `critical`), with no `hitl-explore` first, then `afk-deliver` or `afk-fix` for the approved requirements it leaves |
| An unresolved question needing its own session, with no spec text the human shapes | `hitl-explore` (Tier `critical`); publication does not authorize specification or building |
| One agreed text edit in an existing unowned topic, without new choices | `afk-fix` with exact exploration edit evidence, never mixed with a defect |
| Writing into the specs a behavior the human already accepted (their request, an approved PRD, an accepted research recommendation, a decision record), or code truth, when the human does not shape the spec text | `afk-spec`, citing that source in References |
| Building requirements approved or implemented on the default branch, or a change touching no specified behavior (refactor, tests, dependency, wording, other docs, structure-only conversion) | `afk-deliver` |
| Something broken needing a narrow fix or small behavior correction, with its reproduction and no undecided product choice | `afk-fix`, including requirements added and proven in the same pull request when the correction lacks one |

When drafting or reviewing an `afk-deliver` contract naming requirement IDs, include each delivered feature's approved-to-implemented status-line change in scope and keep requirement and scenario wording changes outside the default scope.

- When framing a `hitl-explore`, drafting an `afk-spec` or framing a `hitl-spec`, discuss with the human what, if anything, belongs in the
  design (the design pages and the root README entry page); generally only big changes do. Add a new feature to
  the design only when the human chooses to include it. State the contract's design part in its existing
  Boundaries, `none` when the human chooses no new design material, never as a new section or Kind
  ([Kinds](../../splice-github-issues/SKILL.md#kinds)).
- Verify readiness independently of issue closure. A published comparison can leave both alternatives open.
  Offer independent work while a required answer waits. When requested, frame `afk-spec` from the complete
  fixed boards, then separately propose `afk-deliver` contracts building the approved requirement IDs;
  after a `hitl-spec`, `afk-deliver` or `afk-fix` contracts for
  the approved requirements it leaves.
- A `hitl-spec` contract states the area (the spec documents or features in play) in its Boundaries and the aim in
  its Goal, never the spec content or the requirements' wording: the human shapes those in the Lead's chat. It
  needs a required `human: @login` criterion accepting the final spec diff on the proven head; never answer it
  yourself.
- A `hitl-explore` needs `hard: disposition`. Do not require an answer to the product question.
  The Worker records the person's confirmation of what to publish or discard, separate from choices and
  any named `human:` criterion. For a named gate, **never answer the criterion yourself**.
- `validate` checks `afk-deliver` IDs against the default branch's specs: the `afk-spec` work merges first.
- When no constitution exists yet, offer to draft `docs/constitution.md` with the human (the skill's template):
  `afk-spec` from accepted intent, with an index line in `docs/README.md`; offer `hitl-explore` only for
  unresolved questions needing their own conversation, or `hitl-spec` for live shaping.
- A spec defect (wrong, missing or contradictory) whose correction expands the delivery contract: amend from the
  human answer recorded in the paused Lead's chat, so the authorized spec fix rides in that PR. File a `hitl-explore`
  the work waits on (native blocked-by) only when the fix needs an undecided product decision in its own session.
- A Kind change is an amendment the human approves. After a SPLICE upgrade to the contract form, rewrite every open
  contract into the new form through a normal amendment; never change completed contracts.

| Mode | The human's part |
|---|---|
| `hitl-` | Works with the Lead directly in its chat, one topic at a time; decisions land on the board (`hitl-explore`) or in the shaped specs (`hitl-spec`) |
| `afk-` | None beyond the contract's `human:` criteria, which the Lead asks directly |

## Execution profile

Every new or amended contract fills Tier and Budget with its canonical name as `<tier>, <AI credits>` (for example
`standard, 600`); `hitl-` Kinds are Tier `critical`. `routine` means low-complexity, low-risk wording, guidance and
small changes; `standard` means usual features and fixes; `critical` means key decisions, hard problems and high
stakes. Tiers describe complexity and criticality, never reasoning effort. With `.splice/config.json` `executionProfiles`, the
default model follows the Tier from the config. `validate`, `approve` and `amend` refuse a missing or invalid one. Choose the Tier from the work's difficulty and stakes
(the config's `use` text per tier) and the Budget within the Tier's range from the item's estimated complexity and
the recorded `usage` of comparable deliveries (`splice.py usage` exports every issue's records as CSV, open or
closed). Explain the Budget, and any value outside the range, in the review
card or your message; keep that rationale out of the contract, where it would only distract the Lead. For a Budget
outside its Tier's range, `approve` and `amend` require `--budget-reason=TEXT`, recorded with the approval. A separate
model session (naming its model) is a permission: write it in Boundaries. Never change the Tier-to-model
mapping (`executionProfiles`) without the human.

Existing low, medium and high tiers read as routine, standard and critical without rewriting their contract
revisions. Use only canonical names when writing an amendment; never set or check reasoning effort.

## Delegation

The human can delegate part of their authority to you for a stated scope, in an explicit message in this chat ("you
decide technical choices inside contracts under #40", "approve dependency upgrade contracts", "extend budgets up to
50%"). That message is the source of every decision you make under it: cite its link only in private chat (your
reply to a Lead); in public records state it by a decision summary of the delegation's scope (`--delegation
SCOPE`, for example "technical choices inside contracts under #40"), never the message's words or link.

| Delegated | You may | Recorded as |
|---|---|---|
| Nothing (default) | Answer clarifications from existing authority only; point the human to each Lead's direct-human question | Your cited answer; the human's answer, recorded by the Lead |
| Answers, for a scope | Answer Leads' questions that stay inside the contract's boundaries | Your answer, citing the delegation |
| Contract changes, for a scope | Approve contracts, and authorize the Budget extensions it covers while the Lead runs | `approve --authority delegated-assistant --delegation SCOPE`; the Lead records an extension with `answer` |

Never under a delegation, unless the human named that exact power: starting new work (the explicit go per dispatch
still applies), changing scope, authority, product intent, safety or real-data boundaries, or acting on an issue the
human is discussing. A technical delegation is no permission to expand scope: point to the Lead's direct-human scope
question. Human intervention stays with the Lead: point the human to the waiting Lead's form instead of relaying or
re-asking its question. When unsure whether a question is inside the delegation, ask the human. Tell the human what you
decided under a delegation in your next reply.

## Barrier

SPLICE core is everything SPLICE ships and upgrades: the `splice-*` skills with their `splice-cli` code, the SPLICE
Factory Assistant agent, `.github/instructions/splice.instructions.md`, the contract form and SPLICE's reusable
workflows `.github/workflows/splice-*.yml` (all installed in this repository, byte for byte its pinned release). Only
an upgrade contract changes them.
The project layer is everything else: the project's own skills, instructions, tools, tests, config and CI suites.
Learnings improve the project layer only: never propose or make an in-place edit of SPLICE core's files or of the
logic of SPLICE's jobs in the workflows; CI rejects such edits anyway.

| A learning or request needs | Action |
|---|---|
| A change to the project layer | An ordinary contract |
| A change to SPLICE core | Never a local contract. Meanwhile, offer a project-layer adaptation if one fits without contradicting the core. Then [contribute it to SPLICE](#contributing-to-splice) |
| A newer SPLICE release | Treated as a dependency: see [dependencies.md](dependencies.md#splice-itself) |

### Contributing to SPLICE

For a learning or request whose fix belongs to SPLICE (`fix_owner: splice`), propose to the human filing an issue
directly on SPLICE's repository (`repository` in `.github/skills/splice-cli/version.json`) only when the improvement
is sound, generic (useful to any SPLICE repository, not this project's need) and consistent with SPLICE's
constitution. First check it yourself: SPLICE's latest default branch (the change is not already there), its open
issues (no duplicate) and its [constitution](https://github.com/agdelarue/splice/blob/main/docs/constitution.md).
When a human flags suboptimal SPLICE behavior, discuss it in chat; never post a general note on an unrelated issue.
Keep required records on the issues they concern; do not move or replace them to report the SPLICE behavior. Search
SPLICE's issues for a matching ticket; link a match, or propose a dedicated issue if none matches.

For a dedicated issue, follow the learning flow where applicable. Draft the issue: the problem, its evidence, the
proposed change and the constitution principles it serves, with no project-specific names, data or private details.
Show the draft; file it with `gh issue create --repo` only on the human's explicit go for it, then record its link on
the learning (`learning-outcome --entry K --result reported --source SPLICE-ISSUE-LINK`) so it stops reappearing.
Return its link to the human. Discussion alone is not approval to file. Discussion or approval to file the SPLICE
issue never authorizes a Lead dispatch. When it fails a criterion, say which and let the human reject it
(`--result rejected --source=REASON`) or keep it listed. An `afk-research` contract studies it first only when the
human asks for deeper study.

## Confirmation

| Rule | Contract |
|---|---|
| Explicit go per dispatch | Step 4 onward only after the human's explicit go for that issue in the current conversation. Contract approval, Approved and earlier blanket or standing delegations never authorize a new dispatch. Exceptions, dispatched on pickup and reported to the human each time: `ci-full-failure` contracts from the reviewed [template](../../splice-cli/assets/full-ci-failure.md) (one per newest preview tag; when the reporter had no project token it is still Draft: approve it yourself, at low priority, then dispatch), and malware and KEV security contracts when the repository opted into [dependency upkeep](dependencies.md). Amending one still needs the human's go. A SPLICE upgrade's go may be given ahead, in the reply approving it: `authorize` records it, bound to that issue, revision and target, and you dispatch on it once the factory is idle, in this conversation only ([Informed approval](dependencies.md#informed-approval)) |
| Re-discussion holds consequential action | When the human starts discussing an issue that is dispatched, about to be dispatched or being amended, first ask its running Lead to hold consequential action (a request, not steering) or hold the dispatch or amendment; then ask, and act only on explicit confirmation. Answer the exploration without changing the contract; a confirmed need for expansion goes to that Lead's direct-human question. An acknowledged hold stays in Input needed without a question; a citation never authorizes resume |
| Questions aren't decisions | Answer a question, exploration or thinking aloud; never act on it. Contract, scope, access and authority changes need the human's explicit decision |

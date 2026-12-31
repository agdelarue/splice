# When someone had to stop

AFK means a Lead assigned to work autonomously. It doesn't delegate product choices. For each row
below use [pauses.csv](pauses.csv) in order **within issue** (except #67, where the unmatched
second pause is emitted when the next begins). `pause` and `answer` are public citation anchors:
`https://github.com/agdelarue/splice/issues/N#issuecomment-ID`. Read the approval, exact revision,
intervening amendments, answer/resume and eventual release/acceptance in [records.csv](records.csv)
by issue and UTC. A revision change after the question is never prior permission. A recorded answer
can be an Assistant resolution, particularly under older rules; a pause is not proof a person replied.

Of 142 AFK issues with acknowledgment, 32 had 51 recorded pauses (22.5% of issues; not 51 people
or necessarily 51 decisions). Exclude 16 human-in-the-loop pauses. Count to the first answer record,
not a report, notification, amendment or second answer for resume. One unmatched #67 interval is
unknown. Older combined answers may include amendment time; later splits leave that time outside.
Eight explicit budget cases alone account for 438,769 of 502,499 observed seconds; #48 also had a
legacy budget pause. Neither unused future authority nor later willingness to extend is a delegation.
No affirmative evidence of adequate unused delegation for those extensions. Never infer blame from a
long gap.

**Key:** H = real human authority needed (including safety, stop, budget and named acceptance);
B = contract forced a stop that narrower advance permission could avoid, **not** free to proceed then;
A = ask Assistant for an existing fact or coordinate separately, not a new human choice; L = continue
within current authority; U = insufficient evidence. Multiple entries follow the successive pauses.
Counterexamples below apply even to the recommended wording. For legacy contracts these are routing
assessments, not claims that today's commands existed then.

| Issue | Route | Controlling fact at the time; safe action or better boundary; stop if… |
|---|---|---|
| #18 | H, B | Exact install preview needed consent. Doctor then compared the upgraded tree with the old pin. Specify target verification and list that exact expected skew upfront; stop on a different file, pin or failed requirement. |
| #23 | H | Decided body file supplied no title source. Requiring a new option changes the public contract. |
| #30 | B | Board repair conflicted with ASSIST-DOCTOR-2. Authorize just the approved missing-Board exception in its owning rule; other doctor repairs still need a contract. |
| #38 | A, H | Queue recovery excluded: report lease blockage for coordination and preserve proof, no takeover. A conflicting new approval/form rule needs reconciliation by authority, not inference. |
| #45 | H | AC2 timing lacked production measurements. Reproduction doesn't authorize changing expiry, lowering evidence or experimenting live. |
| #47 | H | Current CONTRACT-APPROVE-7 includes an amendment safeguard outside selected scope. An older approval cannot discard it. |
| #48 | H, H | Proposed hold and tier change require direction; second pause exceeded budget. No silent reassignment or extension. |
| #52 | A, U, B, H | Missing earlier PR ref: coordinate queue incident, never force-push. Second state-unavailable after new commit does not prove recoverability. Require the approved release summary in the first PR body, preserve sole closing reference; stop for new release claims or unauthorized edits. Honor subsequent explicit sequencing hold. |
| #53 | A | Same missing #54 ref while waiting on #55. Link the incident; wait for verified queue recovery, not a second human decision or manual lane change. |
| #66 | H | QUEUE-FULL-1 explicitly specifies the older quick-merge behavior; changing when validation occurs is a decision. |
| #67 | H, U, B, B | Shared Tier migration needed typed consent. Failed handoff has no matched answer; don't assume permission. Require target-specific setup preview and allow exact stale fixture adaptation for the approved upgrade, not an obsolete release path or unrelated test change. Stop on a real missing target file, marked behavior change or shared write. |
| #73 | H, H, H | Idle-only migration vs active upgrade, compatibility with the old default engine, then explicit stop on tracked cleanup after Done. These affect sequencing and repository authority. |
| #84 | H | Leave unrelated workflows untouched vs selector migration tests requiring edits. Can't silently pick the test or expand scope. |
| #93 | B | Thirteen delivered IDs required implemented status while text edits were excluded. Permit only approved → implemented status for fully proved features. Stop on changed wording or an unproved sibling. |
| #115 | H, H | Conflicting fetch prohibition and pin equality guarantee require intent; then budget limit. |
| #124 | H | Extension beyond effective budget, even after implementation. |
| #125 | B | Proof rejected missing base requirement AGENT-COMMAND-1. Validate IDs before dispatch; authorize the narrow missing correction plus marked regression if already agreed. Stop if it would invent behavior or the running proof engine cannot accept it. |
| #133 | H | CONTRACT-CHANGE-7 and evidence-only proof schema disagree about rejecting failed marked tests. New evidence format needs authority. |
| #91 | H, H | Old revisions required web-only deletion; then signed-in state wasn't available in the agent context. No session transfer or permission workaround. |
| #88 | H, H | Mandatory pre-action approval cannot be replaced by hard evidence; unresolved setup identities need human selection. |
| #159, #180 | B each | Upgrade tests encode old layout/version; a marked assertion is not automatically editable. Pre-identify exact fixture-only edits with compatible proof Kind, or sequence a separate contract before upgrade. Stop on weakened oracle, changed scenario or enforced prohibition. |
| #163 | H | Budget extension. Preserve independent review. |
| #189 | B, H | Newly shared feature contained unbuilt requirements: preflight all siblings and split approved scopes before assigning, never label all implemented. Installed checker then rejected new frontmatter despite canary success: changing pin or release sequence needs authority. |
| #206 | H, H | Budget then explicit AC-4 named acceptance, despite AFK Kind. Don't remove sign-off retroactively. If intent really requires collaboration, classify that before filing. |
| #244 | B, B | AC-2 preservation reviews found missing principle 12 then 9/2 against restricted destinations. Preauthorize relocating each listed principle to its owning page with unchanged meaning and a coverage matrix; stop for changed safety, ownership or broader constitution edits. |
| #264, #287, #288 | H each | Budget beyond delegation. For #287 even a reviewed change still needs funded proof and delivery. |
| #277 | H | PRIV-REPAIR-5 excludes a Working Lead; assigning a new repair role changes write authority. Repeated discussion is one decision. |
| #319 | H | Exact shared Project preview required explicit approval; target release approval is not blanket write consent. |
| #354 | H, H, H | AC-4 required actual launch, not just discovery or fallback. Host rejection after trials, then extension beyond budget (revision changed), then loss of trust on revised head. Preserve trust decision and exact-head proof; never treat a previous launch or a chat fallback as a pass. |

## Outside the formal lane

[Candidates](candidates.csv) screens retained Lead streams for form invocations, final assistant
messages with question/confirmation markers and outbound messages containing `?` (including link
punctuation). This is deliberately overinclusive. No question or answer text is retained. No search
of unrelated chats. Excludes intermediate prose with tool calls and misses implicit requests, external
conversations and unavailable sessions. It cannot prove an absence of interruptions.

* 11 AFK form starts: #125, #133, #244 twice, #264, #319 and #354 three times align with formal
  episodes. #67 had an additional 33.165 s preview form after its first amendment; that permission
  was explicitly conditional on preview and go. #332 had 64.940 s between preview and apply with no
  formal pause. #67 is **H** under its first amendment. #332 is **U**: its contract covers
  worktree apply; the outgoing `d042fc2` upgrade guide covers lane migration, not today's explicit
  usage-field rule. The retained preview markers don't establish shared changes. For a verified
  worktree-only preview proceed under explicit contract authority; stop for shared writes, changed
  digest or any exact-preview gate. Do not add form occupancy
  to pause windows. #354's unfinished form is not a third measured form duration.
* #277's nine chat hits cluster around the repair decision; #354's chat hit is inside its first
  episode. #272, #275 and the earlier #244 hit are **U**: publication/contract discussion or
  nested work can mention questions without requesting a person's decision. No attributable wait.
  Agent messages are not themselves human requests. For example #249's correction of the premise
  was answerable from [existing evidence](https://github.com/agdelarue/splice/issues/249#issuecomment-7817660271)
  (**A**); no human pause needed. Do not count routing links as decisions.
* **L** control: #352 rejected learnings, then successful corrected close, same revision; #345
  missing test runner then project runner. Fix local input using the existing schema/tooling, no
  product or budget change. Stop if the correction would conceal a finding, expand access or change
  the oracle. No confirmed formal pause has enough evidence to label it an unqualified L.
* For a future AFK contract, explicitly let the Lead choose among equivalent in-scope implementations
  meeting unchanged evidence and cost limits. Require a cited clarification for an already settled
  fact. Keep any unresolved Decided conflict, authority expansion, actual nonconvergence, new spend
  or sign-off with the human. A typed shared change stays gated even when operationally trivial.

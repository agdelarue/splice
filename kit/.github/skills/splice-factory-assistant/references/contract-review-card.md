# Contract Review Card

For every Kind, show the CLI-generated issue-linked review card: the contract in summarized form, on one screen.
Present the `review_card` returned by successful `assistant file` or `assistant --issue N card` as plain chat text,
not an Assistant-authored proposal. Filing is neither approval nor dispatch; approval authority still follows
[Approval](dispatch.md#approval).

## Rules

- Write contract bodies with the host's file tool, not shell heredocs or expansions. Call each `splice.py` command
  separately with literal arguments, reading its JSON result before the next call.
- Write the contract first and validate it; the card summarizes that exact revision. File before review and
  verify the exact body and Draft lane. Never present an unfiled contract as a proposal or review card.
  If filing refuses or is partial, report that failure rather than show a draft; recover a known created issue
  with `assistant intake --issue N`, then `assistant --issue N card` for its generated card.
- To show an existing filed contract, use `assistant --issue N card` in any lane or after closure, including
  Closed, not delivered or inconsistent state. Never shelve, amend, approve or dispatch merely to obtain a card.
  The command reads the current filed body, not a candidate. Report a failed read instead of inventing a card.
- One row per contract section, in contract order, in plain words; add nothing the contract does not say beyond the
  tier's model, the Budget's basis and recorded delivery rows.
- Keep each recorded delivery checkpoint's sourced row after the contract summary, including closure, learnings,
  usage and learning outcomes when recorded. Repeated kinds retain separate rows in recorded order and revision
  context; old approval or reservation rows are history, not current authority. Absent facts stay absent.
- Chat output only, never an issue comment.
- Never use question or user-input forms for contract review, approval, requested changes or dispatch go.
  Discuss the human's replies in their own words. Forms are permitted only for quick, small decisions outside
  contract review suited to multiple-choice options; prefer plain chat otherwise. A permitted form concerning
  an issue must name and link that issue.
- Record every approval, requested change, hold, rejection and dispatch go on the same issue, through the
  applicable lifecycle checkpoint or an issue decision comment stating the decision with its authority and a
  decision summary (what the human decided, its effect and the reason given, in your words, never theirs): the issue
  never quotes the reply or names the chat, and no copy of the reply is kept in private local state either.
- For `afk-research`, `hitl-explore` and `hitl-spec`, require the human's approving chat reply for the exact validated revision.
  On a go, `approve --contract REV --source session --summary TEXT --authority human`, `session` because the human
  decided in this chat and TEXT the approval's decision summary.
  Approval alone never authorizes dispatch; require an explicit go for that issue in the current conversation.
- A requested change means fixing the contract, validating again and showing the card again: record the request
  and its decision summary, use `amend` on the same issue under the existing amendment safeguards, then validate the revised
  exact body and present its updated generated card with `assistant --issue N card`. Keep its issue number and link;
  an earlier reply does not approve a revised contract unless it explicitly approves those specified edits as below.
- **Approval with specified edits and go:** after reviewing a filed contract, the human may give an explicit
  amend-and-dispatch instruction, or approval with edits to an approve-and-start offer. For an unstarted issue,
  amend the same issue under the existing safeguards, verify all and only the specified edits against the reviewed
  body, validate the result, then record approval and dispatch go against that exact validated revision with the
  human's authority and decision summaries. Show its generated updated card as a receipt, not another approval
  question. Dispatch as soon as eligible without another human turn; for the same disclosed upgrade target,
  record `authorize` on the amended revision and start when idle. For example, after an upgrade card offering
  approve-and-start, "Approved, use standard and 250 credits" approves those tier and budget edits and start.
  Edits alone or approval alone grant no dispatch. Stop if the requested result or consent is ambiguous, missing,
  extra, stale or invalid; a Budget outside the repository range still needs its sourced exception reason.
  A separate hold still applies, as do re-discussion holds and started-delivery amendment rules.
  A different upgrade target requires fresh informed review.
  Contract approval never authorizes applying an installation preview or passing a human sign-off.
- A hold keeps a newly filed proposal in Draft, without approval or dispatch; record the hold and its decision
  summary.
- A rejection closes that same issue as not planned with the reason and its decision summary and
  removes its delivery Project item ([Close without delivery](../../splice-github-issues/SKILL.md#close-without-delivery)).
  It is Closed, not delivered, never Done.
- `afk-spec`, `afk-deliver` and `afk-fix` still get the generated card; approve the contract yourself, citing the
  acceptance it traces to ([Approval](dispatch.md#approval)).

## Rows

| Row | What goes in it |
|---|---|
| Issue | Number, link, title, assigned milestone if any |
| Goal | What will be true, and why it matters |
| Kind | The Kind, and what its prefix means for the human: `hitl-` works with them in the Lead's chat; `afk-` works alone |
| Decided | The human's decisions the Lead builds on, with their source |
| In scope | What the Lead may do |
| Out of scope | The exclusions that matter most |
| Acceptance criteria | Each criterion in plain words, with who judges it |
| References | The inputs that matter |
| Tier and Budget | The tier, its model, the budget and its basis |
| Recorded delivery fact (one row per checkpoint) | Its kind, source comment, revision and recorded content; no inferred outcomes |

## Example

**Contract review: [#57](https://github.com/example/reports/issues/57)**

| Row | Contract |
|---|---|
| Issue | [#57](https://github.com/example/reports/issues/57) Decide how CSV exports handle large reports · milestone 2.4 |
| Goal | Agree what a user gets when a report is too large to export at once, so large customers stop hitting timeouts |
| Kind | `hitl-explore`: the Lead compares alternatives with you in its own chat; every decision is yours. Publish the comparison in a PR or keep nothing |
| Decided | CSV stays the only export format (#41 decision record). No export may drop rows silently (constitution) |
| In scope | The export behavior users see for large reports: limits, waiting, delivery, messages |
| Out of scope | Implementation and storage choices; other formats; spec or code changes (follow-on contracts) |
| Acceptance criteria | AC-1: verify the exact ending you confirmed, what stays and what is excluded (hard: disposition) |
| References | `research/2026-11-20-export-benchmarks/` (export times by report size); `docs/product-specs/reports/export.md#csv-export` |
| Tier and Budget | critical (<strong model>), 400 credits: one focused discussion; comparable decisions used 250–380 |

Approve, change, hold or reject? Approval is separate from the explicit go to dispatch.

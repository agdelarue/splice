# Contract Review Card

Before approving an `afk-research` or `hitl-decide` contract, show the human its review card: the contract in
summarized form, on one screen. Approve only on their go.

## Rules

- Write the contract first and validate it; the card summarizes that exact revision.
- One row per contract section, in contract order, in plain words; add nothing the contract does not say beyond the
  tier's model and the Budget's basis.
- Chat output only, never an issue comment.
- End with "Go, or what should change?". On a go, `approve --contract REV --source LINK --authority human`, LINK
  being the human's message. A requested change means fixing the contract, validating again and showing the card
  again.
- `afk-spec`, `afk-deliver` and `afk-fix` contracts get no card: approve the contract yourself, citing the acceptance
  it traces to ([Approval](dispatch.md#approval)).

## Rows

| Row | What goes in it |
|---|---|
| Issue | Number, title, milestone |
| Goal | What will be true, and why it matters |
| Kind | The Kind, and what its prefix means for the human: `hitl-` works with them in the Lead's chat; `afk-` works alone |
| Decided | The human's decisions the Lead builds on, with their source |
| In scope | What the Lead may do |
| Out of scope | The exclusions that matter most |
| Acceptance criteria | Each criterion in plain words, with who judges it |
| References | The inputs that matter |
| Tier and Budget | The tier, its model, the budget and its basis |

## Example

**Contract review: #57**

| Row | Contract |
|---|---|
| Issue | #57 Decide how CSV exports handle large reports · milestone 2.4 |
| Goal | Agree what a user gets when a report is too large to export at once, so large customers stop hitting timeouts |
| Kind | `hitl-decide`: the Lead decides this with you in its own chat, one topic at a time; every decision is yours. No PR: the output is a decision record on the issue |
| Decided | CSV stays the only export format (#41 decision record). No export may drop rows silently (constitution) |
| In scope | The export behavior users see for large reports: limits, waiting, delivery, messages |
| Out of scope | Implementation and storage choices; other formats; spec or code changes (follow-on contracts) |
| Acceptance criteria | AC-1: you accept the decision record (human: @alice) |
| References | `research/2026-11-20-export-benchmarks/` (export times by report size); `docs/product-specs/reports/export.md#csv-export` |
| Tier and Budget | high (<strong model>), 400 credits: one focused discussion; comparable decisions used 250–380 |

Go, or what should change?

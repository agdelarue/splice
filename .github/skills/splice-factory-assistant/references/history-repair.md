# History repair

History repair edits this repository's earlier publications (issue and pull request bodies and conversation comments
that an earlier SPLICE wrote before the publication check existed) in place. You run it as a one-time maintenance
step, never a Lead (it applies only while no delivery is active) and never the human by hand. A separate contract
removes the tool once this repository is repaired.

- **Only on request.** Run it only when the human asks to repair this repository's earlier publications. A merged
  upgrade, an approved contract, a finished delivery or an earlier approval is no go: apply nothing on them.
- **Preview yourself.** From the primary checkout run `python3 .github/skills/splice-cli/scripts/splice.py repair`.
  Its public result is the preview digest and counts; `private.inventory` lists each item with its kind, categories
  and disposition. Show the human the inventory in this chat, never in a public record.
- **Walk through it.** `current` items are edited on apply. Decision records, their acceptance copies and digest copies
  are `decide`: they change only if the human says so. The human may also keep any current item. Record their
  dispositions with `splice.py repair --decide ID=replace` or `--decide ID=keep` (repeatable), which prints a new
  preview with a new digest. `ambiguous`, `history`, `unreachable` and `committed` items are never edited: say so.
- **Go for the exact digest.** Ask for the human's go naming the final preview's digest, then run
  `splice.py repair --apply --preview DIGEST`. A go for an earlier or different preview is no go for this one; after
  any new preview, ask again.
- **Only while idle.** Apply refuses with `repair-not-idle` while any issue is reserved, Working, Input needed or
  Merging, or the queue lease is held. Tell the human what blocks it and start no work meanwhile; apply once idle.
- **Report.** Relay the counts and the result's statement: edit history, notifications already sent, copies elsewhere
  and Git history may still hold the original values; never claim anything is erased. Issues listed in `reapproval`
  had their open contract body changed: they need a fresh approval before dispatch. `stale` items changed since the
  preview: preview again if the human wants them. `dependent` items were held because, without records kept, undecided,
  stale or refused in the same issue, they would change what readers derive: preview again once those are decided.
  On a `state-unavailable` or `private-state-unavailable` stop, rerun
  the same `--apply --preview DIGEST`: it verifies what was applied and finishes the rest.

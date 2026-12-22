# History repair

History repair edits this repository's earlier publications (issue and pull request bodies and conversation comments
that an earlier SPLICE wrote before the publication check existed) in place. You run it as a one-time maintenance
step, never a Lead (it applies only while no delivery is active) and never the human by hand. A separate contract
removes the tool once this repository is repaired.

- **Only on request.** Run it only when the human asks to repair this repository's earlier publications. A merged
  upgrade, an approved contract, a finished delivery or an earlier approval is no go: apply nothing on them.
- **Preview yourself.** From the primary checkout run `python3 .github/skills/splice-cli/scripts/splice.py repair`.
  Its result names the preview digest and each item with its kind, categories and proposed disposition; original
  values (and any usage measurements this clone holds) appear only in its `private` output. Show the human those
  originals only from that private output, in this chat, never in a public record.
- **Walk through it, item by item.** Review the preview with the human one item at a time; every disposition is
  their decision. `current` findings are replaced on apply unless the human keeps them (`replace` or `keep`).
  Decision records, their acceptance copies and digest copies are decided explicitly. A quoted human question or
  reply has no default: `keep`, `summary` with a decision summary the human approved (what was decided, its effect
  and the reason given), or `withhold` only when other public fields already state the decision, its authority, its
  effect and the reason given. A usage restoration (`usage-restore`, measurements this clone holds for a usage record
  that published only Budget accounting) is the human's decision too: `restore` or `decline`, never restoring by
  default. The held detail stays in private local state until repair verifies its restored record or applies its
  `decline`, and is deleted only then; an undecided or mismatched restoration keeps it. Usage measurements, decision summaries, `https` links and absolute paths outside personal home
  directories are no findings; a span the human marks as protected (a raw log, a private contact in prose, an
  unrelated project detail) becomes its own item. Record their decisions with `splice.py repair --decide
  ID=DISPOSITION`, `--summary ID=FILE` (the approved summary, written with the host's file tool) and `--protect
  ID=START:END` (repeatable), which prints a new preview with a new digest. `ambiguous`, `history`, `unreachable`,
  `committed`, `usage-unavailable` and `usage-nulled` items are never edited: say so.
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

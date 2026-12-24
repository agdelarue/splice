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
  reply has no default. Keep it or get a human-approved summary of the decision, authority, effect and reason given
  (`keep` or `summary`). If the quote is the only account, only a summary can replace it.
- **Confirm surviving evidence.** No duplicate is needed. Show the human which public fields will remain and get
  their confirmation for this item that they preserve all four facts. Use `--decide ID=withhold:D,A,E,R`, replacing
  each letter with `COMMENT/dotted.field` on this issue, in order: decision, authority, effect, reason given.
  Repeat a citation only if the field covers those facts. Plain `withhold` relies on a separately approved summary
  of the same quote for the same event. Never infer completeness from a field name, a matching quote or a link.
  If support is missing or stale, keep the quote or obtain an approved summary and preview again.
- **Review other findings.** A usage restoration (`usage-restore`, measurements this clone holds for a usage record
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
  the same `--apply --preview DIGEST` while idle: linked records can be inconsistent until it verifies prior
  writes and finishes the rest. Check the final decisions, approvals, proof, outcomes and measurements against
  the originals before reporting completion. The local recovery fingerprints are digests, not copies of the text.

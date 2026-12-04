---
name: splice-roadmap
description: "Maintain docs/roadmap.md as the product and release framing view: each release's user outcome, capability deltas and governing product and technical specs, visible candidates, and links to the native GitHub milestones that own execution. Never epic files or status copies. Use when creating or updating a roadmap, adding or selecting candidates, reconciling roadmap rows with specs, or retiring legacy planning files into native issues."
---

# Roadmap

`docs/roadmap.md` frames what each release changes for users and which specs govern it. It is a view, never an
execution ledger: issues and milestones own execution. No epic files, task lists, progress figures or copied
issue states.

Read the constitution when one exists, the roadmap, and only the specs in question. Spec conventions belong to the
spec-authoring skill (`splice-spec-authoring`): product specs under `docs/product-specs/`, technical specs under
`docs/technical-specs/`, each feature with a Status of `proposed`, `approved` or `implemented`.

## Shape

```markdown
# Roadmap

## R1: <release name>

<One paragraph: what users can do after this release that they cannot do now.>

Milestone: <link to the native GitHub milestone>

| Area | Capability delta | Product spec | Feature status | Technical specs |
|---|---|---|---|---|

## Candidates

| Candidate | Problem | Product spec | Feature status | Technical specs |
|---|---|---|---|---|
| Candidate: <name> | <user problem> | — | — | — |
```

## Rules

- Every row links real artifacts. Use a truthful `—` where none exists; never invent a spec or a link.
- Copy each feature's Status exactly as its spec states it, and update the row when the spec changes.
- Each capability delta appears in one release only. List a technical spec beside a feature only when the spec
  text establishes the link; never guess lineage.
- Candidates stay visible with the `Candidate:` prefix until a human selects or drops them. An `approved` Status
  is not release selection or readiness; never infer either from a document lifecycle.
- Release progress comes from the milestone, not from the roadmap. Do not copy issue lanes, counts, percentages or
  dates into it.
- Roadmap and spec edits are repository changes: deliver them through an issue like any other document change.

## Native Delivery

- When a human selects a candidate for a release, move its row into that release; the Factory Assistant writes
  the issue contracts with explicit milestone membership (`splice-github-issues` skill).
- A milestone is release membership, not readiness. Each issue still needs approval, and each dispatch the
  human's explicit go.
- Leave unselected backlog without a milestone. Lanes change only through lifecycle commands
  (`splice-delivery-workflow` skill), never through the roadmap or manual board edits.
- After delivery, the feature's Status becomes `implemented` in its spec; the roadmap row follows the spec.

## Retiring Legacy Planning Files

When a repository moves from epic files, trackers or task lists to native issues:

1. Trace each valid unfinished commitment into an existing or new bounded issue, with milestone, parent and
   blocker direction verified. Do not backfill completed or obsolete work.
2. Move durable product and technical knowledge into the owning specs.
3. Record the reconciliation on the owning issue with commit-pinned links, then delete the legacy files. History
   stays in Git, not in an archive folder.

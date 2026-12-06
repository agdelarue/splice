# Specs In Delivery

Load the `splice-spec-authoring` skill whenever your contract's Spec relation is not `none`, or your work touches
`docs/` or a spec-marked test. Specs state the desired behavior; code is evidence. Read the contract's Outcome and
Spec relation and its payload (the `splice-github-issues` skill, Spec conformance), and stay inside them.

| Spec relation | Your change | Your proof |
|---|---|---|
| `specifies` | Only `docs/**`; authored or changed features `proposed` or `approved`; every changed feature is in Spec references | The spec check with `--contract`, then the human gate (below) |
| `delivers` | Code for the named Requirement IDs; their features flip to `implemented` | The `hard: spec-conformance` gate: every requirement → named scenario → passing test marked with its ID |
| `changes` | The contract's Spec delta landed verbatim (only status lines flipped to `implemented`) and its code | As `delivers`, for every requirement ID in the delta's features |
| `fixes` | The fix and a regression test marked with each restored requirement ID | `requirements` in the proof results: the restored IDs, approved or implemented on the default branch, each marked on a test this fix adds or changes; otherwise `proof` refuses with `fix-requirements-missing` |
| `no-spec` | No spec file or spec-marked test changes (`structure-only`: headings and status lines, plus frontmatter on a legacy document) | The spec check with `--contract` |
| `none` | No repository change | Criterion-level evidence answering the Questions; `complete`, no PR |

- Run `python3 .github/splice/scripts/splice_specs.py --contract FILE` (FILE: the exact issue body) before proof
  and cite its output: it checks the spec schema, links, conformance and your change against the Spec relation.
- Mark real tests that exercise each named scenario: `@pytest.mark.spec("ID")`, or `[spec:ID]` in a JavaScript or
  TypeScript test title. Record the passing runs; a marker alone proves nothing. A changed implemented feature
  needs updated tests in the PR, or returns to `approved`.
- Before changing an implemented feature with unproven requirements, verify it against code and tests. If they
  disagree, pause and ask the Assistant which side is desired.
- A spec defect (wrong, missing or contradictory) always pauses delivery toward the Assistant. Only an approved
  amendment authorizes correcting a spec in your PR; a `fixes` contract that needs a spec change is amended to
  `changes`.
- Resolve or explicitly record drift in the area you touch; unaddressed drift blocks completion.
- `specifies` work is `HITL`: write the spec with the human in your chat, in rounds, every decision theirs. Its human
  gate comes once every other required gate passes: ask the named person directly
  ([Pausing](../../splice-delivery-workflow/references/lifecycle.md#pausing-and-escalation)). A pass cites the link
  to their own comment on the issue; a rejection means rework and a new review.

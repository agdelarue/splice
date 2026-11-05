# Work Contract

Every delivered issue is a work contract created from `.github/ISSUE_TEMPLATE/work.yml`. Programmatic issues
follow the same structure and are validated with:

```bash
gh issue view 42 --json body --jq .body > /tmp/body.md
python3 .github/agentic-sdlc/scripts/sdlc_contract.py /tmp/body.md
```

The checker proves structure only. It grants no approval, readiness or acceptance.

## Sections

All eight sections are required, under consistent `##` or `###` headings.

| Section | Meaning |
|---|---|
| Work | Outcome, motivation, requested deliverable and its location. Research, documents, planning, review and code are all valid work. |
| Boundaries | Included and excluded work, permitted paths, operations and environments, inherited constraints. Issue text cannot grant authority. |
| Verifiable outcome | Acceptance criteria mapped to observable evidence and the revision or artifact being accepted. |
| Gates | One row per criterion/evaluator: six pipe-separated cells (below). |
| References and dependencies | Governing documents and requirement IDs, parent criteria, blockers with the reason for each, or explicit "none". Native relationships carry hierarchy and membership. |
| PR target | Exactly the default branch for repository changes. Evidence-only work needs no PR. |
| Native execution policy | Approved defaults and any native limits with units and scope, or an explicit "no additional limit". Never claim caps the harness cannot enforce. |
| Escalation | Decision owner and stop conditions. |

## Gates

```text
Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence
AC-1 | required | tests/test_export.py | candidate head vs default base | new tests fail before, pass after | CI run link
AC-2 | required | read-only independent review | PR diff at head | no unresolved correctness finding | verdict comment
AC-3 | advisory | manual check | staging build | export under 5 s | screenshot
```

- `Consequence` is `required` or `advisory`; at least one gate is required.
- Each criterion/evaluator pair is unique. Use separate rows for multiple evaluators.
- Escape literal pipes as `\|`. Rows inside code fences are ignored.
- Repository-mandatory gates (such as the CI gate) apply even when omitted.

See the `sdlc-delivery-gates` skill for evaluation rules.

## Revision

The checker reports `contract_revision` as the SHA-256 of the body. Evidence and premerge records cite it.
Changing the contract after work starts invalidates the evidence that depended on the old revision.

## Ready

Ready means defined, approved and selected: the `agent-ready` label plus Project **Ready**. Dependency-blocked
issues and passive grouping parents can be Ready. Blocked issues do not dispatch until their blockers are
accepted, and grouping parents never dispatch. A predecessor is accepted only when its contracted result has
current gate evidence and, for repository changes, a PR merged to the default branch. An issue closed as
duplicate or not planned does not satisfy a dependency.

## Supporting assignments

Task Agent assignments are not issues. Their declared scope can be checked with
`sdlc_contract.py --supporting-task assignment.json` (see the `sdlc-supporting-tasks` skill).

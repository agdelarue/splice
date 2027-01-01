---
type: index
domain: splice
summary: "SPLICE's current desired state: its constitution, design specs, product specs and technical specs."
implements: []
depends_on: []
---

# Documentation

SPLICE's current desired state. The specs are authoritative; the design pages explain how to use SPLICE and link
to the specs for the rules. Issues and pull requests own execution; these documents never track status, history or
delivery.

The design level lives in `design-specs/`, beside the product and technical trees: freeform explanations,
diagrams and presentation pages, entered through the repository's root README. Product and technical specs take
precedence where descriptions disagree.

- [SPLICE constitution](constitution.md): What SPLICE is, who it serves and the principles that guide its decisions.
- [Overview specs](design-specs/README.md): SPLICE explained for people in freeform pages, diagrams and slides, entered through the repository's root README.
- [Product specs](product-specs/README.md): Observable behavior of the SPLICE factory and its installer, one directory per domain.
- [Technical specs](technical-specs/README.md): Contracts, data and invariants that realize the product specs, one directory per domain.

## Reading the converted pages

The eleven pages preserve the original examples. References there to an installed 0.39.0 factory,
including the decision-only flow in the deck, process and contract examples, describe the earlier
release. Apply the Exploration rules in the product and technical specs to those examples:

- Use `hitl-explore` for new discussions. Confirm the exact outcome: queue the reviewed board and
  designs for publication, or use `complete` only after verifying there is nothing to keep.
  Earlier accepted decision records remain valid. Publication does not authorize a build.
- Read the former overview pages as design specs (`type: design-spec`), with the same coverage.
  Check `design alignment` for affected pages. Committed features are `approved` or `implemented`;
  unresolved proposals stay outside the specs.
- The installed release includes the shared exploration skill and the optional canvas interface.
  For the test plan referenced by setup, use `docs/design-specs/ci.md`, section `Test plan`.

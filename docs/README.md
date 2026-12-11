---
type: index
domain: splice
summary: "SPLICE's current desired state: its constitution, overview specs, product specs and technical specs."
implements: []
depends_on: []
---

# Documentation

SPLICE's current desired state. The specs are authoritative; the guides explain how to use SPLICE and link to the
specs for the rules. Issues and pull requests own execution; these documents never track status, history or
delivery.

The overview level lives in `overview-specs/`, beside the product and technical trees: freeform explanations,
diagrams and presentation pages, entered through the repository's root README. Product and technical specs take
precedence where descriptions disagree. This repository's guides, deck and root README have not yet been migrated to
that level.

- [SPLICE constitution](constitution.md): What SPLICE is, who it serves and the principles that guide its decisions.
- [Overview specs](overview-specs/README.md): SPLICE explained for people in freeform pages, diagrams and slides, entered through the repository's root README.
- [Product specs](product-specs/README.md): Observable behavior of the SPLICE factory and its installer, one directory per domain.
- [Technical specs](technical-specs/README.md): Contracts, data and invariants that realize the product specs, one directory per domain.

Guides (not specs): [Installation](installation.md), [Process](process.md), [CI](ci.md),
[Work Contract](work-contract.md), [Dependency Upkeep](dependencies.md), [Specs](specs.md),
[Principles](principles.md),
[Publishing SPLICE](publishing.md).

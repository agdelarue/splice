---
type: index
domain: splice
summary: "SPLICE explained for people in freeform pages, diagrams and slides, entered through the repository's root README."
implements: []
depends_on: []
---

# Overview specs

How SPLICE works today and what is planned, explained in prose, diagrams, examples and slides. Each page lists in `covers`
the product and technical specs it describes; those specs are authoritative and take precedence where a page
disagrees with them. The repository's root README is the overview's entry page, registered here with its covers.

- [SPLICE](../../README.md): the overview's entry page. Covers: `docs/constitution.md`, `docs/product-specs/factory/installation.md`, `docs/product-specs/factory/lifecycle.md`, `docs/product-specs/factory/factory-assistant.md`, `docs/product-specs/factory/delivery-lead.md`, `docs/product-specs/factory/contracts.md`, `docs/product-specs/factory/human-gates.md`, `docs/product-specs/factory/specs-and-research.md`, `docs/product-specs/factory/ci-and-releases.md`, `docs/product-specs/factory/dependency-upkeep.md`, `docs/product-specs/factory/learnings.md`, `docs/product-specs/factory/exploration.md`, `docs/technical-specs/factory/exploration.md`, `docs/technical-specs/factory/pinned-execution.md`.
- [From idea to design: product thinking](idea-to-design-thinking.md): The reasoning, evidence and open questions behind the exploration phase and its relationship to product design.
- [Guiding an exploration](guiding-an-exploration.md): How a Worker applies a decision to two designs, spots a conflict and works through it with you.
- [From idea to design](idea-to-design.md): How the Factory Assistant and Workers use contracts and skills to carry choices from exploration into specifications and delivery.
- [Installation](installation.md): How to install SPLICE into a repository, add teammates, upgrade, roll back and uninstall it.
- [Process](process.md): How work flows from a conversation to an accepted outcome: lanes, commands, intake, dispatch, delivery, the queue step, cleanup and rework.
- [Work Contract](work-contract.md): The issue contract: its six sections, the Kinds, acceptance criteria and their judges, tier and budget.
- [CI](ci.md): How SPLICE runs CI on GitHub Actions: the PR fast gate, full runs with previews, promoted releases and failure contracts.
- [Dependency Upkeep](dependencies.md): How dependency upkeep keeps every dependency supported and free of known high and critical vulnerabilities, SPLICE itself included.
- [Specs](specs.md): How a repository states its desired behavior in a constitution, product, technical and overview specs, proven by spec-marked tests.
- [Publishing SPLICE](publishing.md): How SPLICE itself is published: its repository, versions, previews and blessed releases.
- [Presentation deck](deck.md): The whole SPLICE solution as Marp presentation slides.

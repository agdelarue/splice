---
type: index
domain: splice
summary: "SPLICE explained for people: its guides, its presentation deck and the repository's root README as entry page."
implements: []
depends_on: []
---

# Overview specs

How SPLICE works today, explained for people in prose, diagrams, examples and slides. Each page lists in `covers`
the product and technical specs it describes; those specs are authoritative and take precedence where a page
disagrees with them.

The repository's root README is the overview's entry page; its covers are declared on its line below.

- [SPLICE](../../README.md): The repository's entry page. Covers: `docs/constitution.md`, `docs/product-specs/factory/lifecycle.md`, `docs/product-specs/factory/factory-assistant.md`, `docs/product-specs/factory/delivery-lead.md`, `docs/product-specs/factory/contracts.md`, `docs/product-specs/factory/human-gates.md`, `docs/product-specs/factory/ci-and-releases.md`, `docs/product-specs/factory/specs-and-research.md`, `docs/product-specs/factory/installation.md`, `docs/product-specs/factory/learnings.md`, `docs/product-specs/factory/dependency-upkeep.md`.
- [Installation](installation.md): How to install SPLICE into a repository, finish its setup, add teammates, upgrade and uninstall.
- [Principles](principles.md): The principles that govern every SPLICE role, skill and script, with the six SPLICE properties they add up to.
- [Process](process.md): How work flows from a conversation to an accepted outcome: lanes, lifecycle commands, intake, dispatch, delivery, the queue step, cleanup and rework.
- [Work Contract](work-contract.md): What a SPLICE work contract looks like and how to read one: its six sections, the five Kinds, acceptance criteria and the optional execution profile.
- [Specs](specs.md): How to write and adopt specs: the constitution, product and technical specs, requirement IDs, spec-marked tests and research folders.
- [CI](ci.md): How to work with SPLICE's CI: the PR fast gate, the test plan, full runs with previews, promoted releases and failure contracts.
- [Dependency Upkeep](dependencies.md): How SPLICE keeps dependencies supported and free of known vulnerabilities through security and upgrade contracts, SPLICE itself included.
- [Publishing SPLICE](publishing.md): SPLICE's repository layout, release process and release protections.
- [Presentation deck](deck.md): The whole SPLICE solution as Marp presentation slides.

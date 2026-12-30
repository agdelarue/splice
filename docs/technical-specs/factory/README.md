---
type: index
domain: factory
summary: "The configuration, command line, workflows, records and checks that realize the factory's behavior."
implements: []
depends_on: []
---

# Factory technical specs

Technical specs of the factory: the contracts and invariants behind the product specs.

- [Exploration interfaces](exploration.md): Topic files, contract checks, evidence, isolation and release boundaries for Exploration.
- [CI queue](ci-queue.md): The single CI lane run by the local queue step, and the full runs, preview tags and promotion on the default branch.
- [Cleanup sweep](cleanup-sweep.md): The guarded sweep that removes done deliveries' worktrees and branches, and the project cleanup command it runs.
- [Command line](command-line.md): The splice.py command line: its commands, JSON results, exit codes, refusal codes, retries and previews.
- [Configuration](configuration.md): The schema of .splice/config.json: its keys, their defaults and the values SPLICE refuses.
- [Delivery records](delivery-records.md): The delivery records SPLICE writes as issue comments, the commit statuses it sets, and how state derives from them.
- [Lead preference formats](lead-preferences.md): Runtime locations, strict independent preference formats, safe local changes and reservation consistency.
- [One SPLICE per repository](pinned-execution.md): How a repository runs one SPLICE, the release its default branch pins: the SPLICE files in each checkout, the version check, install and upgrade, CI identity, doctor's pin checks, the per-clone hook and SPLICE installed in itself.
- [Private state and publication checks](private-state.md): The host-only private local state a clone keeps off GitHub, the random identifiers and route references that stand for host bindings in public records, the publication check every publisher runs and the repair tool's preview, apply and journal.
- [Reusable workflows](reusable-workflows.md): The contracts of SPLICE's installed reusable workflows and the thin caller workflows setup seeds into a repository to call them locally.
- [Spec check](spec-check.md): The spec check: document schema, requirement grammar, test markers, conformance, links, index coverage, research and Kind checks.

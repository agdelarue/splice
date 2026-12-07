---
type: index
domain: factory
summary: "The configuration, command line, workflows, records and checks that realize the factory's behavior."
implements: []
depends_on: []
---

# Factory technical specs

Technical specs of the factory: the contracts and invariants behind the product specs.

- [CI queue](ci-queue.md): The single CI lane run by the local queue step, and the full runs, preview tags and blessing on the default branch.
- [Cleanup sweep](cleanup-sweep.md): The guarded sweep that removes done deliveries' worktrees and branches, and the project cleanup command it runs.
- [Command line](command-line.md): The splice.py command line: its commands, JSON results, exit codes, refusal codes, retries and previews.
- [Configuration](configuration.md): The schema of .github/splice/config.json: its keys, their defaults and the values SPLICE refuses.
- [Delivery records](delivery-records.md): The delivery records SPLICE writes as issue comments, the commit statuses it sets, and how state derives from them.
- [Pinned execution](pinned-execution.md): How every checkout runs exactly the SPLICE release it pins, how install moves the pin, and what a repository keeps.
- [Reusable workflows](reusable-workflows.md): The contracts of SPLICE's reusable workflows and the thin caller workflows setup seeds into a repository.
- [Spec check](spec-check.md): The spec check: document schema, requirement grammar, test markers, conformance, links, index coverage, research and Kind checks.

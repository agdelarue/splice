---
name: splice-product-authority
description: "Conventions for a repository's product authority documents: constitution (why the product exists and its principles), PRDs (durable product intent) and specs (current desired state). Use when authoring or reviewing these documents, or when code and documents disagree."
---

# Product Authority

Delivery works best when intent has a home. Adopt whichever of these layers a repository needs; none is a
prerequisite for an issue. Issues and PRs own execution state; documents never become execution ledgers.

| Layer | Owns | Typical location |
|---|---|---|
| Constitution | What the product is, who it serves, guiding principles, non-goals. | `docs/constitution.md` |
| PRD | Durable product intent and requirements for a capability. | `docs/prds/` |
| Spec | Current desired architecture and exact contracts. | `docs/specs/` |
| Agent instructions / skills | How agents and engineers work in this repository. | `.github/` |
| Tests and fixtures | Executable contracts where a spec delegates details. | repository tests |

## Rules

- Before preserving, copying or extending a behavior, check the applicable authority. If a requirement conflicts
  with the constitution, question the requirement and flag the conflict before proceeding.
- Code is implementation evidence, not desired behavior. When code and spec disagree, do not paper over the gap
  with retries, compatibility branches, aliases or heuristics the spec does not authorize.
  - Minor, already-specified mismatch: fix it in the current task with tests proving the spec.
  - Major mismatch, product change, or a spec that looks wrong: stop, frame it (`splice-problem-framing`) and get the
    owner's decision; update the authority before implementing.
- Reviewers treat unaddressed code/spec drift as a finding.
- Do not create standalone decision logs. Record decisions directly in the authority they change.

## Writing

- One H1 per document: `# Constitution: <Product>`, `# PRD: <Capability>`, `# Spec: <Area>`, followed by a single
  status line (`Draft`, `Approved`, `Superseded`).
- Specs state the current desired state only, in present tense and compact normative form (tables, bullets).
  No delivery history, release labels, issue references or migration narratives; those live in issues and PRs.
- PRDs state purpose, requirements with stable IDs, boundaries and success measures. They link specs that realize
  them; they do not copy issue status.
- Link referenced documents the first time they are named. Keep each document short enough for agents to load.

## Constitution template

```markdown
# Constitution: <Product>

> Status: Draft

## What <Product> is
## Who it serves
## Core beliefs
## Guiding principles
| Principle | Means | Does not mean |
## Non-goals
## Living document
How and by whom this document changes.
```

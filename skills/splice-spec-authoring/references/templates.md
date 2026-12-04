# Templates

## Product spec

```markdown
---
type: product-spec
domain: example-domain
summary: "One sentence describing the observable behavior."
implements: []
depends_on: []
---

# Feature area

## Purpose

The user need and the area's boundaries.

## Feature name
Status: proposed

### DOMAIN-1: Observable outcome

WHEN the user requests the action, the system SHALL present the observable outcome.

#### Scenario: successful action

Given the stated preconditions,
When the user requests the action,
Then the observable outcome is presented.

#### Scenario: rejected action

Given a precondition that does not hold,
When the user requests the action,
Then the system explains why and changes nothing.
```

## Technical spec

The same structure with `type: technical-spec`, a contract-oriented summary, the product requirement IDs it
realizes in `implements`, the product specs it depends on in `depends_on`, and technical invariants as
requirements:

```markdown
---
type: technical-spec
domain: example-domain
summary: "One sentence describing the contract or invariant."
implements: ["DOMAIN-1"]
depends_on: ["docs/product-specs/example-domain/feature-area.md"]
---
```

## Index

Indexes use `type: index`, empty `implements`, and one line per direct child document or domain index, the label
being the target's exact H1 and the text its exact summary:

```markdown
- [{Exact target H1}]({relative path}.md): {Exact target summary}
```

Domain indexes may also cover deeper directories of the same domain.

## Constitution

`docs/constitution.md` has `type: product-spec`, the root domain and no requirements; the Factory Assistant
drafts it with the human, who owns its content. Add it to `docs/README.md` once written.

```markdown
---
type: product-spec
domain: root-domain
summary: "What the product is, who it serves and the principles that guide its decisions."
implements: []
depends_on: []
---

# <Product> constitution

## What <Product> is
## Who it serves
## Core beliefs
## Guiding principles

| Principle | Means | Does not mean |
|---|---|---|

## Non-goals
## Living document

How and by whom this document changes.
```

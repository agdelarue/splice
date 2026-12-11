---
type: index
domain: {{SPEC_DOMAIN}}
summary: "The software explained for people: freeform pages, diagrams and slides, entered through the root README."
implements: []
depends_on: []
---

# Overview specs

How the software works today, explained for people in prose, diagrams, examples, tables or presentation slides.
Each page starts with exactly three frontmatter keys: `type: overview-spec`, a one-line `summary` and `covers`, the
repository-relative paths of the product and technical spec documents it describes. The product and technical
specs take precedence where a page disagrees with them; anything not yet built is labeled as planned.

The repository's root `README.md` is the overview's brief entry page, without spec frontmatter. Register it here on
one line: a link to the root README (its H1 as label), then `Covers:` and the repository-relative paths of the
product and technical specs it describes, each in backticks.

List each overview page on its own line, copying the page's summary after the link.

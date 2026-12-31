---
type: index
domain: {{SPEC_DOMAIN}}
summary: "The software explained for people: freeform pages, diagrams and slides, entered through the root README."
implements: []
depends_on: []
---

# Design specs

How the software works today, explained for people in prose, diagrams, examples, tables or presentation slides.
Name each page for a stable journey or capability, not an assignment. Use one title and three required
frontmatter keys: `type: design-spec`, a one-sentence `summary` and `covers`, the
repository-relative paths of the product and technical spec documents it describes. The product and technical
specs take precedence where a page disagrees with them; anything not yet built is labeled as planned.
A design page may also carry `marp: true` to enable Marp preview for a slide deck. No other extra key or `marp`
value is allowed; product specs, technical specs and indexes do not allow `marp`.

The repository's root `README.md` is the brief entry page, without spec frontmatter. Register it here on
one line: a link to the root README (its H1 as label), then `Covers:` and the repository-relative paths of the
product and technical specs it describes, each in backticks.

List each design page on its own line, copying the page's title and summary. Only detailed features have
statuses (`approved` or `implemented`), requirements and scenarios. Keep open alternatives in exploration.

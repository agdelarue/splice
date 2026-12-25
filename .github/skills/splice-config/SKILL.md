---
name: splice-config
description: "Compare and propose shared Delivery Lead model and budget range defaults in this repository through the SPLICE Factory Assistant."
user-invocable: true
---
# Repository Lead defaults

Read the installed `.splice/config.json` and verify its pin against the current default branch. Use only this
repository's pinned [tier guide](../splice-cli/references/tier-guide.md), not a development kit, installer or
global release. Stop on skew. If not in the SPLICE Factory Assistant, direct the person there for a fresh
preview and confirmation; never file or open a PR yourself. Invocation makes no checkout or preference edits.
Use the guide's current-host discovery before model selection and recheck every exact selected ID at confirmation.
A missing tool list does not rule out the active provider's read-only root catalog.

Use `splice.py preferences` privately for current overrides, including at confirmation. Never treat an
unavailable group as inherited. Follow the guide through confirmation. Only offer supported Routine, Standard and Critical settings, mapping
low/medium/high respectively without renaming. If profiles are off, activation requires explicit selection of
all three models and all three ranges together. Inspection enables nothing.

In the Assistant follow `splice-factory-assistant` and `splice-github-issues`. Search all open contracts for
overlapping work, including manually written proposals. Surface equivalent or conflicting issues by number
and explain differences; never edit, start or duplicate them. On confirmation of a new change only:

- Prepare one `afk-deliver` contract with the six standard sections. Goal: change only the selected shared
  defaults in `.splice/config.json`. In Boundaries state the maintainer decision, selected fields and exact
  old and new values. Include the guide's public confirmation line on its own, no bullet or code fence:
  `Shared Lead defaults: {"pin":["VERSION","COMMIT"],"changes":{"standard":{"budget":[{"minimum":150,"maximum":800},{"minimum":175,"maximum":800}]}}}`
  Replace the example with the actual pin and changes. Use canonical tier keys and only changed fields,
  `model: [old,new]` and/or `budget: [old,new]` with both bounds, including an unchanged bound. Use null for
  absent values. For activation include all models (null to ID) and ranges (default to selected, even if equal).
- Exclude pin, uses, stored effort, aliases, unrelated settings, installed files and existing records. Require
  a hard configuration diff criterion: no specified behavior changes; only those edits against the reviewed
  old values, stopping on stale base for renewed review. Cite the repository configuration and size the
  delivery's own Tier and Budget by ordinary rules under current settings, not the proposed ones.
- Use `splice.py assistant file` with the exact title and body under `/tmp` per the Assistant skill.
  Present its generated `review_card` verbatim. On partial filing recover by intake, never refile.
  Stop in Draft: no approval, go, dispatch, extension or queue authority. Only an independently approved,
  explicitly started Lead delivers the reviewed configuration through normal proof and queue.

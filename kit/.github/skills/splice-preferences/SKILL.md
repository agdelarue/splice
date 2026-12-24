---
name: splice-preferences
description: "Inspect, set or clear your private Delivery Lead models and AI credit guidance in this runtime without changing a repository."
user-invocable: true
---
# Personal Lead preferences

Use only this project's installed pin, not the installer or a newer checkout. Follow the pinned
[tier guide](../splice-cli/references/tier-guide.md). Refresh signed-in availability privately without
starting a Lead. Offer any verified ID, including new ones. Flag a retired choice and offer replacement
or clearing, never automatic fallback. No inventory, local paths or personal settings in public records.
Use the guide's current-host discovery before model selection, including its read-only root catalog fallback
when the native tool lists no IDs; recheck exact changed IDs at confirmation using the same source.

1. From the repository root run `python3 .github/skills/splice-cli/scripts/splice.py preferences`.
   Keep results private. Explain the pin, destinations, shared defaults, explicit overrides, effective
   values and sources. Without profiles models are inactive; ranges still guide estimates only. Neither
   group changes approval, exceptions, spend limits, existing reservations, consent or Copilot's own model.
   Edits affect every project using this runtime user's same group format. Incompatible formats stay
   separate indefinitely. Never enumerate repositories, upgrade, sync, delete or convert files in place.
2. Preview one group at a time by appending `models --set '{"standard":"exact-id"}'` or
   `budgets --set '{"routine":{"minimum":25,"maximum":150}}'`, substituting the selected values.
   Use `--clear standard` (repeat for more tiers) to inherit, including clearing a retired ID.
   Only if `import_format` is offered, optionally preview that group's `--import` alone, a one-way copy
   needing its own confirmation. Format 1 has no earlier source. No offer means inherit on absence.
   An unavailable group is not absent: explain private ownership, directories 0700, file 0600, no links
   or Git locations, and valid JSON per the displayed group. Have the person repair and refresh; never
   overwrite or change permissions. The other group remains independent.
3. Show the exact comparison for every supported tier including destination, edits and AI credits.
   No preview digest, cancellation or no explicit confirmation: stop without saving. On confirmation
   refresh access for changed model IDs; stop on lost access. Repeat that group's exact command with
   `--confirm DIGEST` and `--verified-model=ID` for each newly selected, freshly verified ID only.
   On conflict or failure reread and require a fresh preview and confirmation. Never edit by hand,
   change accounts, write to Git or GitHub, or create a contract or PR for a personal change.

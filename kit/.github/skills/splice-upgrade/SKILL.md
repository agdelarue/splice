---
name: splice-upgrade
description: "Review a SPLICE release or rollback with this repository's Factory Assistant. Use /splice-upgrade [version]."
user-invocable: true
---
# Guided repository upgrade

Use only the installed project skill. Outside the SPLICE Factory Assistant, direct the person to that
Assistant with their request; do not file, edit or start anything. No installer plugin is needed. On a
release without this skill, ask its Assistant for the ordinary upgrade; pull after merge and start a
fresh chat to discover the new skills. Never copy skills from another pin.

Configured 0.39.0 projects cannot move directly to Exploration. Explain the separate 0.39.1
compatibility preview first, even without overview pages. Wait for its exact tag, explicit choice,
exclusive upgrade, handoff and fresh chat before proposing a corrected 0.40.0 preview. Keep the
decision workflow until that second upgrade merges. Check dependencies and finish outstanding
decisions or obtain authority to shelve and reframe them with fresh validation, approval and go.
Resolve proposed features separately. Reconcile changed work and review a fresh preview before
retrying. Never roll back over unreadable records, retained experiments or incompatible formats.

## Resolve the request

Read `.splice/config.json` and show `spliceVersion` and `spliceCommit`. Stop on a missing pin or a
mismatch with the default branch. Compare versions numerically: previews in increasing number before
the stable release of the same version.

- No argument: show only newer eligible stable releases reported by this repository's Dependency
  Dashboard. Distinguish an unavailable listing from no newer eligible release. In either case stop.
  Even with one option, wait for an exact choice. Never infer a preview or rollback.
- Explicit version: consider only that supported `X.Y.Z` or `X.Y.Z-preview.N` (optional leading `v`).
  Identify the exact target and direction, including an explicit rollback or preview. Explain and stop
  for an invalid or unsupported target or the current pin. Never substitute another version.
- On any stop, uncertainty, refusal or cancellation, leave the pin and backlog alone and grant no start.
  A version is not approval. Before filing, search all open proposals, including unlabelled contracts.
  Show an existing upgrade's number and card instead of duplicating it; surface conflicts for review.
  If the search fails, stop. Re-discussion holds any earlier go.

## Review the move

Follow [SPLICE itself](../splice-factory-assistant/references/dependencies.md#splice-itself).
Show breaking changes and required adaptations for every intervening release, in order from the pin
to the target (reverse order and mapping direction on rollback). Trace each documented mapping through
the whole project: configuration, workflow callers and custom jobs, code, tests and specs, even outside
the expected diff. Show affected references and ask only about required migration choices. Preserve job
behavior, shared models and budget ranges unless a required change is explicitly reviewed. Absent
profiles stay off without a tuning question. Optional tuning is separate via `/splice-config`.
Only when a required migration needs a model choice, follow the pinned
[tier guide's current-host discovery](../splice-cli/references/tier-guide.md#current-host-discovery),
including the active provider's read-only root catalog when a native list is unavailable.
Recheck exact selected IDs at confirmation and the effective ID before dispatch; inaccessible discovery
blocks that choice without substitution or disclosure. Never discover by starting a session.
Disclose unavailable notes in References and with the card; they block neither filing nor review but
never waive proof against documented mappings.

Only on the human's request to file the chosen move, follow `splice-github-issues` and file one
[whole-release contract](../splice-setup/references/upgrade.md) through `assistant file`. Validate it
and present the generated card with the disclosures, including early adoption when applicable. Follow
the existing exact revision and target approval and explicit go, idle-only dispatch and successor
handoff. Approval with specified edits and go follows the
[card's rule](../splice-factory-assistant/references/contract-review-card.md#rules): for the same disclosed target,
validate only those amendments, record both decisions on that revision and show the updated card as a receipt,
then start when idle without another reply. Other revision changes or a different target require fresh informed
review and authorization. Contract approval never approves the installation preview or a human sign-off.

Only the upgrade Lead applies the verified target's matching approved preview in its worktree, proves
the result including a clean repeat preview, and queues one PR. Stop on a stale preview; never hand
off an unverified checkout. Never migrate personal settings, change plugins or touch another repository.

The upgrade preview includes missing usage fields on the configured delivery Project, using the
verified target's requirements rather than the running release's list. Show every proposed field,
type and single-select option for human approval of the exact digest before applying shared changes.
The approved upgrade adds fields only: existing fields, options, values and unrelated settings stay
intact, including on rollback. Incompatible or unreadable fields stop application; changed Project
fields require a fresh preview. A partial failure reports recovery, retaining completed additions
without duplicating them. Require the successful field readback and clean repeat preview before proof.

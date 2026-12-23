---
type: technical-spec
domain: factory
summary: "Runtime locations, strict independent preference formats, safe local changes and reservation consistency."
implements: ["PERSONAL-1", "PERSONAL-2", "PERSONAL-3", "BUDGET-PROFILE-2", "BUDGET-PROFILE-3", "GUIDE-6"]
depends_on: ["docs/product-specs/factory/lead-settings.md", "docs/product-specs/factory/budget-and-usage.md", "docs/technical-specs/factory/private-state.md", "docs/technical-specs/factory/delivery-records.md"]
---

# Lead preference formats

[Lead settings](../../product-specs/factory/lead-settings.md) are user configuration, not the clone's operational
store described in [Private state and publication checks](private-state.md). They hold no credentials, inventory,
repository registry, ownership or approvals. A group is one independently versioned set of overrides.

## Per-user storage
Status: implemented

### PREF-1: Runtime location

The reader and writer SHALL resolve the following paths relative to the running user's configuration home outside Git, not the editor client's platform or checkout.

| Runtime | Base |
|---|---|
| Linux or WSL2 | Absolute `XDG_CONFIG_HOME`, otherwise `$HOME/.config`; local to the distribution on WSL2 |
| macOS | User Application Support (`~/Library/Application Support`) |

| Group | Initial relative path |
|---|---|
| Models | `splice/preferences/models/1/settings.json` |
| Budgets | `splice/preferences/budgets/1/settings.json` |

#### Scenario: Linux configuration home

Given an absolute XDG config home or an unset, empty or relative one,
When resolving both paths on Linux,
Then both use the absolute home in the first case and the standard fallback otherwise.

#### Scenario: remote runtime

Given a Windows client connected to WSL2,
When the command runs in that distribution,
Then it uses the distribution's Linux configuration home, not Windows settings or another distribution.

#### Scenario: Mac

Given a macOS runtime with XDG variables set,
When the command resolves a group,
Then it uses user Application Support regardless of those variables.

#### Scenario: unsupported runtime

Given native Windows outside WSL2,
When the command is requested,
Then platform refusal precedes preference access.

### PREF-2: Strict group schema

The reader and writer SHALL accept format 1 only as a JSON object with a unique subset of `routine`, `standard`, `critical` keys and values of the group's exact type.

Models map to nonblank model ID strings; budgets map to objects containing exactly `minimum` and `maximum`,
positive whole AI credits in ascending or equal order. Missing keys inherit, not nulls. Access is checked
separately from syntax so a retired model remains visible and removable.

#### Scenario: malformed data

Given invalid JSON, duplicate keys, unknown fields, a blank ID or invalid bounds,
When reading the group,
Then the entire group is reported invalid, never partially interpreted or rewritten as empty.

### PREF-3: Pin-selected compatibility

The pinned release SHALL select its own format per group, sharing edits only at the same format and retaining incompatible files indefinitely without in-place conversion, synchronization, expiry or deletion.

#### Scenario: alternating writers and rollback

Given independent pins P and Q using models 1 and respectively budgets 1 and an incompatible budgets 2,
When P saves model A and range X, Q explicitly imports X then saves B and Y, and P reads B and saves C and Z,
Then Q sees C and Y, rolling Q back to P sees C and Z, and returning to Q still sees Y; neither writer touched the other's budget file.

#### Scenario: higher number present

Given a newer product release still selecting format 1 and a format 2 file beside it,
When the release reads or saves,
Then only format 1 participates regardless of product version or directory order.

### PREF-4: Optional first use

WHEN the selected format has no file, the skill SHALL offer import only from an explicitly supported local source with a separate exact preview and confirmation for that group, otherwise inheriting without writing.

#### Scenario: import declined

Given only an older budget file,
When the person declines importing it,
Then no target is created and the old file remains untouched.

#### Scenario: one-way copy

Given an understood source and a missing destination,
When the person confirms the displayed translated overrides,
Then only the target group is created and later source changes are not propagated.

#### Scenario: cleared last override

Given a previously imported group,
When its final override is cleared,
Then the empty object inherits without another first-use import.

### PREF-5: Safe access

The system SHALL restrict preference access to verified user-owned private locations outside worktrees and Git storage, refusing unsafe redirects, permissions or ownership.

#### Scenario: unsafe destination

Given a path redirected into Git, a foreign owner or a group readable by others,
When accessing settings,
Then access stops with private repair guidance rather than following the redirect or widening permissions.

#### Scenario: first save

Given no existing store,
When a change is confirmed,
Then new private directories use owner-only mode 0700 and files including temporary copies use 0600.

### PREF-6: Conditional atomic save

WHEN saving one confirmed group, the writer SHALL atomically replace it only if the previewed inputs including destination presence and any import source still match under concurrency.

#### Scenario: simultaneous edits

Given two previews of the same original file or absent destination,
When both attempt different saves,
Then only the first succeeds and the other reports a conflict requiring a fresh preview and confirmation.

#### Scenario: source changed

Given a first-use import preview,
When another writer edits the source before confirmation,
Then no stale copy is installed.

#### Scenario: interrupted replacement

Given a save interrupted before or after replacement,
When the next reader opens the group,
Then it sees the complete old state (possibly absent) or complete new state, never a partial file, and can preview a fresh edit without losing the other group.

### PREF-7: Explicit recovery

IF a selected group is malformed or unavailable rather than absent, THEN SPLICE SHALL explain the affected settings and safe recovery locally without treating the group as unset or overwriting it.

#### Scenario: unreadable models

Given configured profiles and an unreadable models file,
When dispatch needs the effective model,
Then it stops before reservation and directs the person to restore safe access or correct the file and refresh preferences.

#### Scenario: broken budgets

Given malformed budgets but valid models,
When the person opens preferences,
Then preferred estimates are visibly unavailable until repair, model edits remain independent and repository budget rules still apply.

### PREF-8: Automation isolation

The automated GitHub jobs SHALL operate without consulting user preferences.

#### Scenario: runner with stray settings

Given malformed preferences in a runner home,
When automated checks or queue processing run,
Then their results depend on repository and delivery facts alone.

## Reserved selection
Status: implemented

### PREF-BIND-1: One selection per reservation

WHERE profiles apply, the system SHALL bind the effective model to the current single-use reservation in [Delivery records](delivery-records.md), without publishing preference data or creating a second authority in the clone.

The existing token digest is the public commitment: bind the selection in the one-time start token, not a
new public field or a stored copy of the user's settings. Verify the token against the current reservation
before relying on its selection.

#### Scenario: changed during start

Given a valid reservation for A,
When the preference changes to B before start or a retry of that start,
Then the same reservation still requires A and a missing or unverifiable binding cannot be reconstructed from B.

#### Scenario: replacement

Given an unused reservation for A,
When an authorized new dispatch reserves B,
Then only the new token with B can start, the first token is void and a started assignment cannot be reassigned this way.

---
type: product-spec
domain: factory
summary: "Choosing shared Lead defaults and personal model and budget preferences without changing the repository pin."
implements: []
depends_on: ["docs/product-specs/factory/budget-and-usage.md", "docs/product-specs/factory/contracts.md", "docs/product-specs/factory/factory-assistant.md", "docs/product-specs/factory/public-records.md", "docs/technical-specs/factory/configuration.md"]
---

# Lead settings

A shared default belongs to the repository. A personal preference belongs to the person running Copilot.
The effective value is the applicable personal choice, otherwise the shared value. A preferred range guides
estimates; only the repository range governs exceptions under [Contracts and kinds](contracts.md).
Copilot controls the Factory Assistant model. None of these choices sets reasoning effort or changes access.
Slash commands invoke skills, not human-run `splice.py` commands or new wrappers. The installer or Assistant
runs any necessary CLI work within its existing permissions; a skill invocation grants no authority.

## Choosing Lead settings
Status: implemented

### GUIDE-1: Available models

WHEN guiding a model choice, SPLICE SHALL privately refresh the signed-in profile's available Lead model IDs from the current host, distinguishing inaccessible discovery from an empty inventory.

#### Scenario: different collaborators

Given the maintainer can use A and B but a teammate can use only B,
When the teammate opens the guide,
Then only B is available to choose, with no inference from the maintainer's access or the repository's A.

#### Scenario: unavailable discovery

Given the host cannot list models or returns no models,
When the guide opens,
Then it explains which happened and how to check access or refresh, without assuming a configured model is available.

### GUIDE-2: Explain the recommendation

WHEN suggesting Routine, Standard and Critical models, the guide SHALL select the closest available match for fast, balanced and high-capability work respectively from the guiding release's documented model preferences, explaining any missing basis instead of guessing.

#### Scenario: restricted choice

Given documented first and second choices for each role,
When only the second choices are available,
Then the guide explains those matches and may suggest the same model for several tiers.

#### Scenario: full access

Given all documented first choices available,
When the guide opens,
Then it proposes the preferred fast, balanced and high-capability IDs for Routine, Standard and Critical without applying them.

#### Scenario: no defensible ranking

Given only unfamiliar IDs and display labels,
When the list is reordered or a name suggests a larger version or higher effort,
Then no ranking follows from those signals and the guide invites explicit selection.

### GUIDE-3: Explicit choice

WHEN a person selects a model, the guide SHALL accept an exact ID verified available to that profile even if unknown to the release or selected for another tier, without silently replacing an unverified choice.

#### Scenario: newly offered model

Given a new ID not in the release's recommendations,
When the person selects it for all three tiers from a refreshed inventory,
Then all three selections stand without upgrading.

#### Scenario: manual verification

Given bulk discovery failed,
When the person names an ID,
Then a host-confirmed individual choice can proceed; without confirmation the guide explains the block and offers a refresh, not a substitute.

### GUIDE-4: Exact preview

WHEN requesting confirmation, the guide SHALL first show the destination, current and proposed models and budget ranges in AI credits, and resulting effective values and sources for each supported Lead tier.

#### Scenario: shared change masked locally

Given Standard uses shared A and a supported personal B,
When a change of the shared model to C is previewed,
Then the private view shows A to C and effective B from personal settings, distinguishing the change for teammates who inherit.

#### Scenario: invalid range

Given a proposed zero, fractional or reversed range,
When preparing the preview under [Configuration](../../technical-specs/factory/configuration.md),
Then the invalid bounds are identified for correction and cannot be confirmed.

### GUIDE-5: Current consent

IF a proposal is cancelled, unchanged or stale, THEN the guide SHALL make no change under that confirmation, explaining any conflict before a fresh choice.

#### Scenario: access changes

Given a preview selecting A,
When availability is rechecked at confirmation and access to A has been withdrawn,
Then no proposal is submitted or saved and the person can refresh and choose again.

#### Scenario: stale defaults

Given another change to the pin or a previewed field,
When the person confirms the old view,
Then no Draft is filed and the updated comparison needs new confirmation.

#### Scenario: decline or no difference

Given a preview,
When the person cancels or the destination already holds the proposed values,
Then nothing is filed or written.

### GUIDE-6: Private selection

The guide SHALL keep inventory, credentials, local paths and personal documents out of public output under [Public records and private data](public-records.md).

#### Scenario: shared proposal after discovery

Given private discovery and a local override,
When the guide reports a failure or prepares a public change,
Then diagnostics reveal no private inputs and only the relevant shared values enter the change, never a saved catalog or access details.

### GUIDE-7: Current-provider fallback

WHEN native model discovery is inaccessible, SPLICE SHALL use an accessible fresh catalog from the active host's current agent provider to verify exact selectable model IDs.

#### Scenario: tool accepts IDs but lists none

Given the native session tool lists no IDs and the current provider has a ready read-only catalog,
When a guide or profiled dispatch verifies a selected ID,
Then the matching selectable ID is verified without creating a session or changing settings or access.

#### Scenario: invalid source or selection

Given a wrong host, wrong provider, stale or inaccessible catalog, or an empty selectable inventory,
When verification is requested,
Then no ID is attested from that result and an inaccessible source is distinguished from an empty inventory.

#### Scenario: exact selection loses access

Given an exact ID verified for a preview,
When confirmation or dispatch refreshes the current provider and the ID is absent or disabled,
Then the action stops without substitution, disclosure or a trial session.

## Repository defaults
Status: implemented

### SHARED-1: Project skill

The pinned release SHALL expose `/splice-config` as a user-invocable project skill for shared Lead models and budget ranges, independent of the installer.

#### Scenario: plugin absent

Given the project skills are enabled in a checkout with no installer,
When the person opens the slash menu and invokes `/splice-config`,
Then the guide reads the current pin's supported settings, not a global release, another checkout or a development kit.

#### Scenario: host lacks slash discovery

Given a host that cannot surface project skills in a menu,
When the Assistant explains configuration,
Then it explains the host limitation and how to use the pinned skill on a supporting host, never suggesting direct edits or a plugin upgrade.

#### Scenario: profiles off

Given no execution profiles,
When the person opens configuration,
Then the guide shows the default ranges and no binding and offers explicit configuration of the three tiers without enabling anything on inspection.

### SHARED-2: Confirmation requests a contract

WHEN a person confirms a new shared change, the [Factory Assistant](factory-assistant.md) SHALL file and present the review card for one validated configuration-only Draft stating the exact selected fields and old and new values.

#### Scenario: one range change

Given a confirmed Standard range change,
When the Assistant files it,
Then the Draft names both bounds before and after, leaving approval, go, dispatch, Budget and the checkout untouched.

#### Scenario: wrong role

Given the skill was invoked outside the Assistant,
When the person wants to proceed,
Then it directs the person to the Assistant for the reviewed proposal, with no issue or direct PR from that chat.

### SHARED-3: Reconcile outstanding work

WHEN reconciling a proposal against current defaults and outstanding contracts, the Assistant SHALL surface an existing equivalent or conflicting proposal instead of duplicating or overwriting it.

#### Scenario: repeat before merge

Given an open proposal for Routine A to B,
When the request repeats or proposes C instead for the same field,
Then the Assistant points to the existing work and explains any conflict without starting or editing it.

### SHARED-4: Configuration-only delivery

WHEN delivering the approved change through the ordinary Lead and queue, the system SHALL admit only the agreed old-to-new edits in `.splice/config.json`.

#### Scenario: exact scope

Given a reviewed model change and explicit go,
When the Lead proves the PR,
Then only that tier's model changes; the pin, ranges, uses, unrelated settings, installed files and existing contracts remain intact.

#### Scenario: stale base

Given the selected old value changed after review,
When delivery compares it with the current base,
Then it stops for renewed review rather than applying stale approval.

## Personal choices
Status: implemented

### PERSONAL-1: Local view

The pinned release SHALL expose `/splice-preferences` as a user-invocable project skill showing only this repository's supported defaults, overrides, effective values and sources, explaining sharing by format without tracking repositories.

#### Scenario: retired model

Given project skills enabled without the installer and a retired Critical model,
When the person invokes `/splice-preferences` without starting a Lead,
Then the private guide refreshes availability and offers replacement or clearing even though the old model cannot run.

#### Scenario: no model binding

Given no execution profiles and preferences saved elsewhere,
When viewing this repository,
Then personal ranges can guide estimates but model choices are inactive, no model is required and no other repository is consulted.

### PERSONAL-2: Independent changes

WHEN the person separately confirms an exact local preview for one group, the skill SHALL set or clear only the selected tier overrides in that group, with absent overrides inheriting their repository values and no repository, GitHub or account writes.

#### Scenario: clear model only

Given an explicit Standard model and preferred range,
When the person confirms clearing that model and cancels the budget preview,
Then Standard inherits the shared model, the range remains and no repository, PR, GitHub or account change occurs.

#### Scenario: clear range only

Given an explicit Routine model and preferred range,
When the person clears the range,
Then only that range returns to repository guidance and the model remains explicit.

### PERSONAL-3: Advice is not authority

The Assistant SHALL use preferred ranges only to inform estimates, never as approval, exception authority or a change to an accepted Budget.

#### Scenario: wider preference

Given a Standard preference extending to 1200 and a repository maximum of 800,
When approving or amending a contract for 1000 without a reason,
Then the repository still requires the exception reason and the preference grants no spending authority.

#### Scenario: narrower preference

Given an active delivery approved for 600,
When the preferred maximum falls to 400 or becomes unreadable,
Then the delivery continues under 600 with unchanged extension and pause rules from [Budget and usage](budget-and-usage.md).

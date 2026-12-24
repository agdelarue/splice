---
type: product-spec
domain: factory
summary: "How a delivery's AI-credit spend is read, accumulated and held to its Budget, how budget pauses are extended, and how usage is recorded, mirrored, exported and tied to execution profiles."
implements: []
depends_on: ["docs/product-specs/factory/contracts.md", "docs/product-specs/factory/human-gates.md", "docs/product-specs/factory/lifecycle.md"]
---

# Budget and usage

Every contract declares a Tier and a Budget in AI credits ([Contracts and kinds](contracts.md#tier-and-budget)).
SPLICE tracks a delivery's spend from the Lead's own Copilot session log, holds it to the Budget, and records what
each delivery used so costs can be compared. Execution profiles add one thing: the model each Tier runs on.

## Spend tracking
Status: implemented

### BUDGET-SPEND-1: Tracked with or without execution profiles

The Lead CLI SHALL track and enforce a contract's Budget whether or not the repository configures execution profiles.

#### Scenario: no execution profiles

Given a repository without execution profiles and a contract declaring `routine, 120`,
When the Lead's spend reaches 120 AI credits,
Then its next `proof` refuses with `budget-reached`.

### BUDGET-SPEND-2: Spend comes from the session log

The Lead CLI SHALL read a Lead's spend from that Lead's own Copilot session log and, when the log or a credit record is unreadable, report the spend as null rather than estimate it.

#### Scenario: unreadable log

Given a Lead whose session log cannot be located,
When the Lead runs `status`,
Then the budget shows `spent` as null and `coverage` as partial, and no figure is inferred from tokens or time.

### BUDGET-SPEND-3: Spend is cumulative per issue

The Lead CLI SHALL count as an issue's spend the current session's credits plus, for each earlier Lead session on the issue, the most its recorded budget pauses and usage records show.

#### Scenario: re-dispatched Lead

Given an earlier Lead on issue 41 recorded a budget pause at 600 AI credits and was shelved,
When a new Lead on issue 41 has spent 50 credits in its own session,
Then its spend is 650 AI credits.

### BUDGET-SPEND-4: Spend is visible in status

WHEN a Lead runs `status` on a contract with a Budget, the Lead CLI SHALL show `spent`, `session_spent`, `earlier_spent`, the effective `budget` and the `coverage` of its session reading.

#### Scenario: mid-delivery status

Given a Lead that has spent 200 credits this session on an issue with 100 credits recorded earlier and a Budget of 600,
When it runs `status`,
Then the budget shows spent 300, session_spent 200, earlier_spent 100 and budget 600.

### BUDGET-SPEND-5: The Budget stops progress

IF an issue's spend reaches its effective Budget, THEN `proof`, `queue` and `complete` SHALL refuse with `budget-reached`, directing a covered extension to the existing budget delegation and an uncovered extension to the direct-human budget pause.

#### Scenario: budget reached

Given a Lead whose spend reaches its Budget before it is done and no existing delegation covers an extension,
When it runs `proof`,
Then proof refuses with `budget-reached` and names `pause --budget --completion PCT --remaining-credits N`.

#### Scenario: delegation already covers the extension

Given a Lead at its effective Budget with an existing scoped delegation covering the needed extension,
When its next proof is refused,
Then the guidance directs it to obtain and record the delegated extension while Working rather than creating a human wait.

### BUDGET-SPEND-6: The Budget is the only resource limit

The Lead CLI SHALL NOT refuse a delivery for elapsed time, token counts, model calls or any limit other than the effective Budget.

#### Scenario: long delivery under Budget

Given a Lead whose AI credits stay under its Budget after many hours and many tokens,
When it records its next checkpoint,
Then no time, token or call limit refuses it.

## Earlier sessions count once
Status: implemented

### BUDGET-COUNT-1: Each earlier session counts once

WHEN the Lead CLI adds an earlier Lead session's spend to an issue's spend, it SHALL count that session once, at the most any of its budget pauses or its usage record shows, never the sum of its records.

#### Scenario: two budget pauses of one session

Given an earlier Lead on issue 41 that recorded budget pauses at 300 and then 450 AI credits and was shelved,
When a new Lead on issue 41 has spent 50 credits in its own session,
Then its spend is 500 AI credits, not 800.

#### Scenario: budget pause and usage record of one session

Given an earlier Lead whose budget pause recorded 300 AI credits and whose usage record at closure recorded 420,
When the issue's earlier spend is counted,
Then it is 420 AI credits, not 720.

## Budget pauses and extensions
Status: implemented

### BUDGET-PAUSE-1: The budget pause report

WHEN a Lead needs Budget beyond any existing delegation and runs `pause --budget --completion PCT --remaining-credits N`, the Lead CLI SHALL record the cumulative spend, this session's spend, effective Budget, estimated completion percentage and remaining credits in a direct-human budget pause into Input needed.

#### Scenario: budget pause

Given a Lead at 610 of 600 AI credits that estimates 80% done and 150 credits remaining with no delegation covering the extension,
When it runs `pause --budget --completion 80 --remaining-credits 150` with a reason and the Assistant as next actor,
Then the pause record carries spent 610, budget 600, completion 80 and remaining 150, and the Lead notifies its Assistant before opening its own native form in Input needed.

### BUDGET-PAUSE-2: No budget pause on unknown spend

IF the contract declares no Budget or the session spend is unreadable, THEN `pause --budget` SHALL refuse with `budget-unavailable`.

#### Scenario: unreadable spend

Given a Lead whose session log is unreadable,
When it runs `pause --budget`,
Then the command refuses with `budget-unavailable`, and no spend is estimated.

### BUDGET-PAUSE-3: Someone with authority decides

WHEN a Lead needs more Budget, the Factory Assistant skill SHALL instruct the Assistant to apply only an already-existing scoped budget delegation, otherwise leaving the extend-or-stop question to the Lead's direct-human form.

#### Scenario: shipped instructions

Given the shipped Factory Assistant skill,
When its rule for a Lead paused for budget is read,
Then it says to decide only within an existing delegation and otherwise point to the waiting Lead, never re-asking its question.

#### Scenario: supervised pause

Given a budget pause and no delegation covering budgets,
When the Assistant receives the report,
Then it points to the Lead's form containing spend, estimated completion and remaining credits rather than asking whether to extend or stop in its own form.

#### Scenario: delegated extension

Given the human wrote "extend budgets up to 50%" and a Working Lead needs 30% more,
When the Assistant receives the report,
Then it extends the effective Budget citing that existing delegation, tells the human in its next reply and leaves the Lead Working without a human question form.

#### Scenario: delegation does not cover the extension

Given a scoped delegation permits 50% more but the Lead needs 70% more,
When the Lead asks about Budget,
Then the existing delegation grants no such extension and the Lead uses Input needed and its own native form for the human's decision.

### BUDGET-PAUSE-4: Resume needs an extension

IF a Lead resumes a direct-human budget pause without the recorded human answer and an approved amended Budget above recorded spend, THEN `resume` SHALL refuse with `budget-reached`.

#### Scenario: plain answer

Given a budget pause answered with "keep going" and no budget extension,
When the Lead runs `resume --answer FILE`,
Then resume refuses with `budget-reached`.

### BUDGET-PAUSE-5: A valid delegated extension

IF a delegated budget extension lacks a positive whole limit above recorded spend, `delegated-assistant` authority or a statement of the scope of an existing human delegation covering that limit, THEN the lifecycle SHALL refuse it with `invalid-budget`.

#### Scenario: limit below spend

Given recorded spend of 610 credits,
When a delegated extension with limit 600 is recorded,
Then the lifecycle refuses with `invalid-budget`, stating that the limit must exceed 610.

#### Scenario: delegated without a stated scope

Given an extension with authority `delegated-assistant` and no delegation scope,
When it is recorded,
Then the lifecycle refuses with `invalid-budget`.

### BUDGET-PAUSE-6: The extension sets the effective Budget

WHEN a valid delegated extension is recorded while Working or a direct-human budget pause resumes on an approved amended Budget, the Lead CLI SHALL use that limit as the effective Budget for that revision.

#### Scenario: extended then reached again

Given a Working Lead at 610 credits with a recorded delegated extension to 900,
When the Lead's spend reaches 900,
Then its next `proof` refuses with `budget-reached` at 900.

#### Scenario: amended contract

Given an extension to 900 followed by an approved amendment declaring `standard, 1000`,
When the Lead resumes on the amended revision,
Then the effective Budget is 1000.

#### Scenario: a tier rename does not reset a budget extension

Given a Working Lead on an existing medium contract with a recorded delegated extension to 900,
When that contract is read as Tier standard,
Then its effective Budget remains 900 and its next proof refuses once cumulative spend reaches 900.

### BUDGET-PAUSE-7: No human wait within an existing delegation

WHEN an existing budget delegation covers the needed extension, the lifecycle SHALL record the authorized extension without moving the Lead to Input needed or granting a new delegation.

#### Scenario: delegated request while Working

Given a Working Lead whose needed extension fits an existing scoped delegation,
When the Assistant authorizes it with that delegation as source,
Then an extension record preserves Working and the contract revision, with no pause or human form and no change to default Budget caps.

## Usage records
Status: implemented

At closure each Lead records one usage record on its issue holding every usage measurement: schema, issue, contract
revision, tier, effective budget, the model observed and the credits of each model used, total credits, model
calls, input, cached-input and output tokens, active minutes, elapsed minutes, rework cycles, budget pauses and
coverage ([Public records and private data](public-records.md#public-usage-measurements)). The usage record is
public; nothing of it is kept in private local state.

### BUDGET-USAGE-1: Every closure records usage

WHEN a Lead runs `close`, the Lead CLI SHALL record one usage record for its acceptance, after the learnings and before the completion report.

#### Scenario: completion usage

Given a delivery merged to the default branch,
When its Lead runs `close --learnings FILE --report FILE`,
Then the issue carries learnings, then a usage record with every usage measurement, then the completion report.

### BUDGET-USAGE-2: Observed model, not declared model

The usage record SHALL name the model observed in the Lead's session log, not the model the contract's Tier declares.

#### Scenario: model changed during the session

Given a Lead whose session log shows a model change away from the Tier's model,
When its usage is computed,
Then the usage record names the model from the session log and the credits of each model used.

### BUDGET-USAGE-3: Separate token counters

The usage record SHALL keep input, cached-input and output tokens as separate counts.

#### Scenario: cached input

Given a session whose calls report cached-input tokens,
When its usage is computed,
Then cached-input tokens appear only in their own count.

### BUDGET-USAGE-4: Missing usage stays missing

IF any usage source is unreadable, including a call without a complete AI-credit record or a sub-agent without usage records, THEN the usage record SHALL leave the affected fields null and set `coverage` to `partial`, never deriving credits from tokens.

#### Scenario: unreadable sub-agent usage

Given sub-agent calls absent from the Lead's session log,
When the usage record is computed,
Then `coverage` is `partial` and the total credits are null rather than estimated.

#### Scenario: call without a credit record

Given a call with token counts but no complete AI-credit record,
When the usage record is computed,
Then no credit value is derived from its tokens.

### BUDGET-USAGE-5: One record across rework

WHEN a Lead closes a delivery that was released back to Working for rework, the usage record SHALL cover the first cut and every rework round of that Lead, counting the releases as `rework_cycles` and the budget pauses as `budget_pauses`.

#### Scenario: completion after one rework round

Given a delivery released back to Working once before it merged,
When its Lead closes,
Then the issue carries one usage record with `rework_cycles` 1 and the credits of both rounds.

### BUDGET-USAGE-6: Usage on the Project

WHEN a usage record is recorded, the Lead CLI SHALL mirror every usage measurement it holds to that issue's own Project fields of the same names (Tier, Budget, Budget extensions, AI credits used, Models used, Model, Model calls, Input tokens, Cached-input tokens, Output tokens, Agent-min, Elapsed min, Rework cycles, Budget pauses and Resource coverage), whatever the Project's visibility.

#### Scenario: board mirror

Given a recorded usage record on a public Project,
When the issue's Project item is read,
Then its usage fields equal the record's values.

#### Scenario: parent of completed children

Given a parent issue with no usage record and two children with usage records,
When the parent's Project item is read,
Then its usage fields are blank.

### BUDGET-USAGE-11: No effort in new usage

WHEN recording usage, the Lead CLI SHALL omit reasoning effort from the usage record.

#### Scenario: session log contains effort

Given a completed Lead whose session log contains a reasoning-effort value,
When the Lead closes,
Then the usage record contains no effort field.

### BUDGET-USAGE-12: The Project's Effort field is unused

The system SHALL NOT create, require or write a delivery Project Effort field.

#### Scenario: existing Effort field

Given a Project with an Effort field holding an earlier value,
When setup, doctor, status or closure runs,
Then the field is left unchanged and is not required for readiness or closure.

#### Scenario: no Effort field

Given a Project without an Effort field,
When Project setup runs,
Then no Effort field is created and its absence is not a usage-field problem.

### BUDGET-USAGE-7: A missing field never blocks closure

IF the Project lacks a usage field or has one of another type or without the needed options, THEN `close` SHALL skip that field, report it in `skipped_project_fields`, and still record the closure.

#### Scenario: field deleted

Given a Project whose Agent-min field was deleted,
When a Lead runs `close`,
Then the closure is recorded, the other fields are mirrored and the result lists Agent-min as skipped.

### BUDGET-USAGE-8: Unmirrorable fields shown before closure

WHEN a Lead runs `status` before `close` and a usage field cannot be mirrored, `status` SHALL list the problem fields under `close.usage_fields` with the setup command that creates missing ones.

#### Scenario: mistyped field

Given a Project whose Budget field is text instead of a number,
When the Lead runs `status` before closing,
Then `close.usage_fields` names Budget and its type.

### BUDGET-USAGE-9: A closure includes its usage

IF a Lead's completion report marks its closure as recording usage but no usage record exists for that acceptance, THEN the Lead's `status` SHALL keep offering `close` instead of the `Done` rename.

#### Scenario: usage record missing

Given a completion report carrying the usage marker and no usage record for that acceptance,
When the Lead runs `status`,
Then it offers `close` again, which records the missing usage record and reuses what is recorded.

#### Scenario: closure from before usage records

Given a completion report recorded before closures recorded usage, without the usage marker,
When the Lead runs `status`,
Then the closure counts as complete without a usage record and the `Done` rename is offered.

### BUDGET-USAGE-10: The Project gets its usage fields

WHEN `github-setup project --apply` runs, the system SHALL create each missing usage field with its type and options (Tier offering canonical configured tier names, else routine, standard and critical, Resource coverage offering Complete and Partial, Models used and Budget extensions as text listing each model with its credits and each extension's limit, and the counts and minutes as numbers), and only report an existing field of another type or lacking options except for the Tier alias migration.

#### Scenario: existing project

Given a Project with a text field named Budget,
When `github-setup project --apply` runs,
Then it creates the other missing usage fields and reports Budget as mistyped without changing it.

### BUDGET-USAGE-13: Project Tier migration previews first

WHEN `github-setup project` runs without `--apply`, the system SHALL preview the replacement of legacy Tier options low, medium and high with routine, standard and critical and their corresponding item selections, writing nothing.

#### Scenario: preview existing Tier options

Given a delivery Project with low, medium and high Tier options and issues selecting them,
When Project setup previews,
Then it lists the corresponding routine, standard and critical options and selections without modifying the Project.

### BUDGET-USAGE-14: Project Tier aliases migrate on apply

WHEN `github-setup project --apply` runs on a Project with legacy Tier options, the system SHALL migrate those options and their item selections to the corresponding canonical names while preserving unrelated fields and options.

#### Scenario: apply Tier migration

Given a preview showing low to routine, medium to standard and high to critical,
When Project setup applies,
Then those options and issue selections use the new names, unrelated Project data is unchanged, and another preview reports no remaining tier alias migration.

## Usage export
Status: implemented

### BUDGET-EXPORT-1: Every usage record as CSV

WHEN the Factory Assistant runs `splice.py usage`, the system SHALL print one CSV header and one row per usage record on every issue of the repository, open or closed, with one column per usage measurement and the effective Budget's recorded extensions, taking every value from the public records in one paginated read of the repository's issue comments, reading no private local state and writing nothing to GitHub.

#### Scenario: export

Given three issues with usage records,
When the Assistant runs `splice.py usage`,
Then the output has a header and three rows with identical columns.

#### Scenario: extended Budget

Given a delivery whose Budget of 600 was extended to 900 by a delegated extension before its acceptance,
When the Assistant exports usage,
Then its row shows budget 900 and the extension to 900.

#### Scenario: since a date

Given usage records from October and November,
When the Assistant runs `splice.py usage --since 2026-11-01`,
Then only the November records are rows.

#### Scenario: legacy usage exported without effort

Given trusted usage records with tiers low, medium and high and stored effort fields,
When the Assistant exports usage,
Then the rows use routine, standard and critical, preserve their other usage values, and the CSV has no effort column.

### BUDGET-EXPORT-2: Only trusted records count

The usage export SHALL include only usage records written by the repository's trusted authors.

#### Scenario: forged record

Given a usage-shaped comment posted by an account outside `delivery.trustedAuthors`,
When the Assistant exports usage,
Then that comment is not a row.

## Execution profiles
Status: implemented

Execution profiles map each Tier to a default model, a budget range and its use, with no reasoning-effort setting.
For Routine, Standard and Critical, a personal model overrides that default at dispatch. A review card's
configured model remains the repository value, not an assignment. No preference changes Tier or Budget.

### BUDGET-PROFILE-1: Installing execution profiles

WHEN install runs with `--execution-profiles routine=MODEL,standard=MODEL,critical=MODEL`, install SHALL write an `executionProfiles` block mapping each of the three tiers to its model, default budget range and use without effort, refusing a value that does not name a model for exactly those three tiers.

#### Scenario: three models

Given the human chose a model for each tier,
When `/splice-init` runs the release's install with `--execution-profiles` naming those models,
Then the configuration maps routine, standard and critical to those models, their default budget ranges and uses, with no effort field.

#### Scenario: a tier missing

Given `--execution-profiles routine=A,standard=B`,
When install runs,
Then it refuses, stating that it needs a model for critical.

### BUDGET-PROFILE-2: Dispatch names the model

WHERE execution profiles are configured, `dispatch` SHALL reserve and state the canonical tier's effective model for the Assistant to create the Lead with, refusing with `model-mismatch` before reservation if the tier lacks a configured model or effective availability cannot be verified.

#### Scenario: dispatch model

Given an approved contract declaring Tier critical mapped to claude-opus-5.5 and the human's explicit go for that issue,
When the Assistant dispatches it,
Then the result says "Tier critical → claude-opus-5.5" without an effort setting, and the Assistant creates the Lead's chat on that model.

#### Scenario: approval is not dispatch authority

Given an approved Approved contract without the human's explicit go for that issue,
When the Assistant considers dispatch,
Then the tier-to-model mapping supplies no authority to dispatch it.

#### Scenario: tier has no model

Given an execution profile whose contract tier has no model,
When dispatch runs,
Then it refuses with model-mismatch before reserving the issue.

#### Scenario: changed access

Given the effective model (the override if set, otherwise the configured model) is unavailable or the host cannot verify access to it,
When considering dispatch,
Then no reservation is made and the Assistant explains how to refresh, set or clear an override with `/splice-preferences` before retrying, without silently falling back.

#### Scenario: personal model

Given a configured but unavailable shared model A and an available personal choice B,
When the Assistant dispatches with authority,
Then the Lead is requested on B, with no preference document in the reservation.

### BUDGET-PROFILE-3: The Lead runs on its Tier's model

WHERE execution profiles applied at reservation, `start` SHALL check the session model against that reservation's exact selection, refusing with `model-mismatch` for a different or unreadable model.

#### Scenario: preference race

Given dispatch reserved B and a concurrent change now prefers C,
When starting on the current token,
Then B passes the model check and C does not; later preference edits never stop the running Lead or replace observed usage.

#### Scenario: wrong model

Given a contract declaring Tier critical,
When a Lead whose session runs the standard model runs `start`,
Then start refuses with `model-mismatch`, naming both models.

#### Scenario: unreadable model

Given a contract with execution profiles and a Lead whose session model cannot be read,
When the Lead runs `start`,
Then start refuses with `model-mismatch` rather than guessing a model.

#### Scenario: effort never refuses

Given a critical contract and a Lead on its configured model,
When the Lead runs `start` with a different or unreadable session effort and any ignored stored effort,
Then no effort check refuses it.

#### Scenario: no profiles

Given a repository without execution profiles,
When a Lead on any model runs `start`,
Then no model check refuses it.

### BUDGET-PROFILE-4: Profiles recommended

WHERE execution profiles are not configured, doctor SHALL print a recommendation to enable them, stating that Tier and Budget still apply.

#### Scenario: profiles off

Given a repository without `executionProfiles`,
When doctor runs,
Then its output includes the execution-profiles recommendation with `enabled` false.

### BUDGET-PROFILE-5: The human owns the model mapping

The Factory Assistant skill SHALL instruct the Assistant never to change the Tier-to-model mapping without the human's decision.

#### Scenario: shipped instructions

Given the shipped Factory Assistant skill,
When its Tier and Budget rules are read,
Then they say never to change the Tier-to-model mapping (`executionProfiles`) without the human.

#### Scenario: cheaper model suggested

Given usage records showing standard deliveries overrun,
When the Assistant thinks another model would suit the standard tier,
Then it proposes the change to the human and edits nothing until they decide.

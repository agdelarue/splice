# Choosing Lead settings

Installer protocol: `--execution-profiles` accepts tier-guide JSON.
During fresh setup use this guide before writing the setup branch. Only the confirmed shared selection
goes to the installer: one object keyed by `routine`, `standard`, `critical`, each with `model` and
`budget` (`minimum`, `maximum`). There is no settings contract. Explicit setup without profiles is
distinct from cancelling the selection.

Use the guide from the release doing the guiding. Its in-memory protocol is
[tier_guide.py](../scripts/delivery/tier_guide.py). In chat perform these steps directly with native host tools;
never serialize inventory into a shell command, temporary catalog, contract, report or log. Pass only the
specific selected IDs to the pinned preference and dispatch commands, never discovery output.

1. Refresh exact selectable Lead model IDs privately from the current signed-in host's model picker or session
   creation tool's supported model IDs, without creating a session. Follow [current-host discovery](#current-host-discovery).
   Never infer access from a repository, another user, a display name or a cached list. If discovery is unavailable
   say so; distinguish an empty list ("no available models"). Check sign-in and organization access, then refresh.
   If bulk lookup is inaccessible, accept an individual exact ID only when the current host positively verifies it.
   An authoritative empty list or disabled ID cannot be overridden by individual verification. Never ask for credentials.
2. Offer, never apply, the first available documented preference in each row. These are release preferences
   by work type, not benchmarks. Explain the match or missing basis. No match means explicit selection, not
   a guess from catalog order, version, label, cost or reasoning effort.

   | Tier | Work | First | Second |
   |---|---|---|---|
   | Routine | fast, small changes | `gpt-6-luna` | `claude-haiku-4.5` |
   | Standard | balanced, usual features | `gpt-6.1-sol` | `claude-sonnet-5` |
   | Critical | high-capability, high stakes | `gpt-6.3-astra` | `claude-opus-5.5` |

3. Let the person select any verified ID, including one new to the release or reused across tiers. Flag
   inaccessible existing choices privately, never substitute or force replacement for a range-only edit.
   A model available here may not be available to teammates. Copilot controls the Assistant model.
   Validate both range bounds as positive whole AI credits, minimum <= maximum. Identify the offending
   tier and bounds before asking for correction. Never change a contract Budget or authorize an extension.
4. Before confirmation show a private comparison for **every supported tier**: destination and pin, current
   and proposed model and range, exact edits, resulting effective model and range with each source. Apply
   supplied supported personal overrides independently, otherwise inherit. Without profiles show no model
   binding and default ranges (Routine 25-200, Standard 150-800, Critical 250-3500). Distinguish a masked
   shared change from what inheriting teammates will see. Preferred ranges guide estimates only.
5. On decline or no difference stop without writes. At explicit confirmation refresh the same host's access
   for every selected model and reconstruct the comparison from fresh inputs. On changed pin, previewed
   values or lost verification explain the conflict privately, refresh and require fresh selection and consent.
   Never publish access details, personal documents, overrides, local paths or discovery errors.

## Current-host discovery

Use the same procedure for `/splice-config`, `/splice-preferences`, `/splice-upgrade` only when a required
migration needs a model choice, and dispatch with execution profiles. Inspection never tunes models.

- Prefer a native read-only model discovery tool bound to this chat's host and agent provider. In VS Code,
  `getComparisonModels` exposes selectable `sessionTypeId` / `modelId` pairs without creating a comparison.
  Keep only the current provider's choices; follow the tool's exact ID contract, not another harness's list.
  Comparison-only qualified IDs are not automatically Lead IDs: without a verified creation-tool mapping,
  treat native Lead lookup as inaccessible and read the provider's root IDs, never strip a prefix.
  A session creation tool accepting a string but listing no IDs is **unavailable discovery**, not an empty inventory.
- When native discovery is unavailable, use the active VS Code provider's existing Agent Host Protocol connection
  to read a fresh `ahp-root://` snapshot (`subscribe`, or `initialize` with `initialSubscriptions` on an already
  authorized read-only connection). The [root catalog](https://microsoft.github.io/agent-host-protocol/draft/reference/root.html#agentinfo)
  contains `agents`; select the exact `AgentInfo.provider` belonging to this chat and its `models`.
  Accept only exact `SessionModelInfo.id` values whose `provider` matches and whose `policyState` is not `disabled`.
  No name-based ranking, prefix guessing or stripping provider-qualified IDs.
- First establish the active host and provider from native session metadata and the connection's verified owner.
  An unrelated CLI's catalog, another VS Code window/remote host, guessed endpoint, stale snapshot or missing
  provider is not confirmation. A disconnected or inaccessible read is unavailable; a fresh matching provider
  with zero selectable models is empty. Malformed or duplicate IDs are an error, not a successful partial inventory.
  If the current connection cannot be identified or read through existing access, explain the private block
  and offer refresh; never change authentication, permissions, endpoints or account, or launch a trial session.
- On a local VS Code host that publishes endpoint metadata, inspect only the active editor's user-data
  `agent-host/local-endpoint/entries` registry. Verify its owner-only directories and regular metadata files
  without links, schema 2, editor type and a live PID in this tool process's ancestor chain.
  Require exactly one matching entry and a user-owned socket, not the first entry or the newest timestamp.
  Use the published endpoint and existing connection token only in memory on that read-only connection,
  never in command arguments or output. Do not create, prune or repair registry entries.
  Initialize without extra client capabilities and subscribe only to `ahp-root://`; identify this existing
  session's provider from read-only `listSessions` metadata before selecting its agent's models.
  Each verification reads a new snapshot; never use a saved catalog. On a remote or non-publishing host,
  use its native verified connection instead; local metadata is not remote-host evidence.
- `tier_guide.host_models` is the in-memory fallback protocol: the native reader is already scoped to this host
  and provider and returns `None` when inaccessible (not `set()`). The root reader returns `RootCatalog` with the
  verified host, raw `agents` and `current=True` only for a successful fresh read on that connection.
  It returns `None` for inaccessible discovery; never mark a cached result current. Do not serialize either catalog.
- Refresh this same source at confirmation for each exact selected ID and immediately before dispatch for the
  one effective ID. Loss of access, policy disablement or a missing ID stops the action without substitution.
  Pass only a freshly verified selected ID to `--verified-model`; do not attest from a previous preview or settings.
  Keep catalogs, connection details and diagnostics private; public evidence states only redacted outcomes.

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
   creation tool's supported model IDs, without creating a session. Never infer access from a repository,
   another user, a display name or a cached list. If discovery is unavailable say so; distinguish an empty
   list ("no available models"). Check sign-in and organization access, then refresh. If bulk lookup fails,
   accept an individual exact ID only when the current host positively verifies it. Never ask for credentials.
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

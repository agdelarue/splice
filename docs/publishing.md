# Publishing SPLICE

SPLICE is public, open-source software under the [MIT License](../LICENSE). This guide describes its repository
layout, release process and release protections.

## Repository layout

| Path | What it is |
|---|---|
| `kit/.github/` | The product: exactly the SPLICE-owned files a release installs into a repository's `.github/` (the `splice-*` skills, all SPLICE code in `skills/splice-cli/scripts/`, the agent, the instructions file, the contract form) |
| `kit/templates/` | The project-owned files `splice.py setup` seeds: `.splice/config.json`, the thin workflows, spec and research indexes, `renovate.json`, the PR template |
| `installer/` | The plugin people install: `plugin.json` and the `splice-init` skill, nothing else |
| `.github/plugin/marketplace.json` | The marketplace, pointing to `./installer` |
| `.github/workflows/splice-*.yml` | The reusable workflows repositories call at a release tag; they run `kit/.github/skills/splice-cli/scripts/splice.py` from a checkout of SPLICE at the workflow's commit |
| `.github/skills/splice-*`, `.github/agents/`, `.github/instructions/`, `.splice/` | SPLICE installed in itself at its pinned release: the factory that delivers SPLICE's changes |

## Releases

A release is a promoted preview. Its version is declared before it is released, in the version files `ci.versionFiles`
lists: `kit/.github/skills/splice-cli/version.json` (`version`), `installer/plugin.json` (`version`) and
`.github/plugin/marketplace.json` (`metadata.version` and `plugins.0.version`). A PR bumps all four; the full run on
the merged commit tags a qualifying preview; SPLICE opens or updates the release-ready notification issue for that
version. The issue names and links the preview, commit and full run. A human trusted by `delivery.trustedAuthors`
comments exactly `/promote`, with no surrounding text or whitespace, to release the named preview as `v<version>`. Success records the author, request, preview, tag
and GitHub Release on the issue and closes it as completed; a refusal comments its reason and leaves it open.
Untrusted comments release nothing. A newer qualifying preview of the same version updates the same notification;
a request superseded during processing releases nothing and needs a new comment.

Preview Release Comment Promote (`preview-release-promote.yml`, calling `splice-promote.yml`) handles the comment.
Preview Release Manual Promote (`preview-release-manual-promote.yml`, calling `splice-release-promote.yml`) remains
available with its existing `preview` and `bump` inputs. Both paths use the
same promote checks: the preview must qualify, every configured version file must already hold its version, and
tags never move ([CI and releases](product-specs/factory/ci-and-releases.md)). The notification is not a contract:
it has no delivery lane or agent labels. This release-ready path applies to every SPLICE repository that promotes
previews. Moving SPLICE's own factory to the new release is then an ordinary upgrade contract, as in any repository.

`upgrade` previews and migrates earlier thin release workflow names and calls with the pin and workflow tags,
preserving project jobs and settings without retaining aliases; new setup files use only
canonical promotion names ([Installation and doctor](product-specs/factory/installation.md#release-workflow-naming-migration)).

## Protections

SPLICE's repository has both rulesets and immutable releases enabled:

- `splice default branch` requires pull requests and the `gate / CI gate` check, and blocks force pushes and deletion.
- `splice release tags` refuses updating and deleting `v*` tags; creation stays allowed for previews and promotion.
- GitHub immutable releases protect published releases.

Repositories pin a release by version and commit and call its reusable workflows at its tag, so `v*` tags never
move. A tag moved despite these protections is detected because the pin records the commit.

For forks publishing SPLICE, `splice.py github-setup ruleset --apply` configures both rulesets and enables immutable
releases. Doctor's `release-tags` check verifies tag protection and immutable releases
([Protected release tags](product-specs/factory/ci-and-releases.md#protected-release-tags)).

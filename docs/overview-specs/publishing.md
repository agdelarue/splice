---
type: overview-spec
summary: "How SPLICE itself is published: its repository, versions, previews and blessed releases."
covers: ["docs/product-specs/factory/ci-and-releases.md", "docs/technical-specs/factory/reusable-workflows.md", "docs/product-specs/factory/installation.md", "docs/technical-specs/factory/pinned-execution.md", "docs/product-specs/factory/exploration.md", "docs/technical-specs/factory/exploration.md"]
---

# Publishing SPLICE

SPLICE is public, open-source software under the MIT License (`LICENSE` at the repository root). This page describes its repository
layout, release process and release protections.

## Repository layout

The table describes the installed 0.39.0 layout. The 0.40.0 Exploration kit adds the shared skill and
`extensions/splice-exploration/` under `kit/.github/`. Only the canvas provider and renderer
may contain SPLICE code outside the CLI skill. As with other releases, the factory in this
repository uses the installed copies only when its pin includes them.

| Path | What it is |
|---|---|
| `kit/.github/` | The product: exactly the SPLICE-owned files a release installs into a repository's `.github/` (the `splice-*` skills, all SPLICE code in `skills/splice-cli/scripts/`, the seed templates in `skills/splice-cli/templates/`, the reusable workflows `workflows/splice-*.yml`, the agent, the instructions file, the contract form) |
| `kit/.github/skills/splice-cli/templates/` | The project-owned files `splice.py setup` seeds: `.splice/config.json`, the thin workflows calling the installed reusable workflows locally, spec and research indexes, `renovate.json`, the PR template |
| `installer/` | The plugin people install: `plugin.json` and the `splice-init` skill, nothing else |
| `.github/plugin/marketplace.json` | The marketplace, pointing to `./installer` |
| `.github/skills/splice-*`, `.github/workflows/splice-*.yml`, `.github/agents/`, `.github/instructions/`, `.splice/` | SPLICE installed in itself at its pinned release: the factory that delivers SPLICE's changes. Its thin workflows call the installed reusable workflows locally, like any repository's; their source is `kit/.github/workflows/`, and the canary jobs run the PR's own `kit/` `splice.py` |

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
tags never move ([CI and releases](../product-specs/factory/ci-and-releases.md)). The notification is not a contract:
it has no delivery lane or agent labels. This release-ready path applies to every SPLICE repository that promotes
previews. Moving SPLICE's own factory to the new release is then an ordinary upgrade contract, as in any repository.

`upgrade` previews and migrates earlier thin release workflow names and calls with the pin and the installed reusable workflows,
preserving project jobs and settings without retaining aliases; new setup files use only
canonical promotion names ([Installation and doctor](../product-specs/factory/installation.md#release-workflow-naming-migration)).

**Interface notes:** deliveries record project-facing interface changes and their
old-to-new mappings when delivered. Generated release notes carry every included mapping without reconstructing
them during promotion; see
[Dependency upkeep](../product-specs/factory/dependency-upkeep.md#splice-upgrade-integration-points).

## Verify a release

A release is verified by installing it from another project and running that project's workflows with the installed
release. This checks that the published release is accessible and usable outside SPLICE's own repository.

## Protections

SPLICE's repository has both rulesets and immutable releases enabled:

- `splice default branch` requires pull requests and the `gate / CI gate` check, and blocks force pushes and deletion.
- `splice release tags` refuses updating and deleting `v*` tags; creation stays allowed for previews and promotion.
- GitHub immutable releases protect published releases.

Repositories install a release by its tag and pin its version and commit, so `v*` tags never move. A tag moved
despite these protections is detected when `/splice-init` or `upgrade` fetches it, because the pin records the
commit.

For forks publishing SPLICE, `splice.py github-setup ruleset --apply` configures both rulesets and enables immutable
releases. Doctor's `release-tags` check verifies tag protection and immutable releases
([CI and releases](../product-specs/factory/ci-and-releases.md#protected-release-tags)).

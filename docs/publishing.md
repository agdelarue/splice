# Publishing SPLICE

How SPLICE's repository is laid out, how a release is made, and the one-time checklist before the repository goes
public.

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

Existing `bless` commands and `splice-bless.yml` calls remain accepted aliases. `upgrade` previews and migrates
legacy thin release workflow names and calls while preserving project jobs and settings; new setup files use only
canonical promotion names ([Installation and doctor](product-specs/factory/installation.md#release-workflow-naming-migration)).

Repositories pin a release by version and commit and call its reusable workflows at its tag, so `v*` tags never move:
the `splice release tags` ruleset refuses updating and deleting them, and immutable releases are turned on at publish
time (step 9 below). A tag moved anyway is detected, since the pin records the commit.

## Before going public

A one-time checklist, run with the human just before SPLICE's repository goes public, after the remaining adoption
fixes. Its single purpose: no trace of the source project anywhere in what becomes public, with every version
unchanged. Tracked files are already clean (the trace guard in `tests/test_plugin.py` checks every tracked file);
three early commit messages and one pull-request description still name the source project.

Every step that changes GitHub settings or rewrites history needs the human's explicit go for that step.

### Until then

- Immutable releases stay **off**: a release published while they are on can never be re-created on a rewritten
  commit. Doctor's `release-tags` check reports this, expectedly, until step 9.
- The tag ruleset stays on: promotion and preview tagging only create tags, so they keep working.

### Checklist

1. **Find what names the source project.** Commit messages across every ref (`git log --all`), issue and pull-request
   titles and bodies, issue and review comments, release names and notes, and tag messages, using the trace guard's
   terms. Expect the three commits whose messages port two source-project contract changes and two source-project
   dispatch changes, and pull request #3's description.
2. **Record every tag.** For each `v*` tag: its name, message, and the commit it points at; for each GitHub Release:
   its tag, title and notes. Keep this list outside the repository until step 11.
3. **Rewrite the commit messages** in a fresh mirror clone with `git filter-repo --message-callback`, replacing each
   source-project mention with "the source project" wording and nothing else. Keep a map of old to new commit IDs
   (filter-repo writes `commit-map`).
4. **Lift the rulesets**, on the human's go: disable `splice default branch` (it blocks force pushes) and
   `splice release tags` (it blocks moving and deleting `v*` tags).
5. **Force-push `main`** from the rewritten clone. Delete every other branch the rewrite left pointing at old commits.
6. **Re-create every tag** on its rewritten commit (through the commit map): same name, same annotated message,
   versions unchanged. Delete the old tag first.
7. **Re-create every GitHub Release** on its re-created tag, with its recorded title and notes. Bump nothing.
   The rewrite changes every commit ID, so `spliceCommit` in `.splice/config.json` no longer names the pinned tag's
   commit: the first PR after the force push sets it to that tag's rewritten commit (through the commit map), so
   `version-pin`, `splice-files` and the CI kit check pass again.
8. **Edit the issue and pull-request text** found in step 1, replacing the mentions with source-project wording.
9. **Re-enable the protections**: both rulesets, then immutable releases (`github-setup ruleset --apply` does both).
10. **Verify**:
    - `git log --all` (fresh clone), every issue, pull request, comment, release and tag message: no source-project
      name;
    - the trace guard passes (`make check`);
    - `.splice/config.json`'s `spliceVersion` still resolves to its `v<version>` tag at `spliceCommit`, and every
      SPLICE workflow call's `@v<version>` tag exists;
    - doctor reports every check green, `release-tags` included.
11. **Make the repository public**, then discard the recorded list and the old mirror.

Clones made before the rewrite still hold the old commits: re-clone them, never push from them.

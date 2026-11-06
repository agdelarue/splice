---
name: sdlc-pull-request-delivery
description: "Open the closing PR, supervise CI on GitHub Actions with gh run watch, repair failures on the same branch, run the premerge check against the current default branch, squash-merge with an authored message, and validate or publish an exact release commit. Use when a Delivery Lead has repository changes to integrate."
---

# Pull Request Delivery

Settings come from `.github/agentic-sdlc/config.json` (`defaultBranch`, `ci.workflow`, `ci.gateJob`). Derive
`owner/repo` from `git remote get-url origin`.

## Open the PR

- Commit on your issue branch. Commit messages: conventional type and a short imperative subject; no pasted
  terminal output, secrets or personal identifiers.
- Create the PR yourself, non-interactively. Never use a form to ask the human to create or update it:

  ```bash
  gh pr create --repo owner/repo --base <defaultBranch> --head <branch> \
    --title "<concise outcome>" --body-file /tmp/pr-body.md
  ```

  The body has **Summary** and **Changes** authored from the actual diff (not concatenated commit messages) and
  `Closes #<N>` for exactly your assigned issue. For a merge that intentionally must not close it yet, use
  `Refs #<N>` on its own line.
- Immediately set **Merging**:
  `python3 .github/agentic-sdlc/scripts/sdlc_status.py set --issue <N> --status Merging`.
- A draft PR is fine early. Mark it ready only after the required delivery gates pass.

## Supervise CI

CI on GitHub Actions classifies the full base-to-head diff into suites, and the stable `CI gate` job fails if any selected
job is missing, failed, canceled or skipped. No label can waive it.

```bash
gh run list --repo owner/repo --workflow ci.yml --branch <branch> --limit 1 --json databaseId,headSha,status
gh run watch <run-id> --repo owner/repo --exit-status
```

- Watch the run for the current head only, within your owning session. Completion returns to you; there is no
  separate repair persona or observer.
- On failure, read the failed job logs (`gh run view <run-id> --repo owner/repo --log-failed`), fix on the same
  branch and PR, push, and watch the new run. Ignore results for obsolete heads.
- A watch window expiring is not permission to cancel a healthy run. Diagnose suspected hangs from evidence, not
  elapsed time.

## Premerge

Immediately before merging, prove the successful run tested the current head against the current default branch:

```bash
python3 .github/agentic-sdlc/scripts/sdlc_ci.py premerge --issue <N> --pr <PR> --run <run-id>
```

It checks that the PR is open, not a draft and same-repository; that the run is this PR's CI for the current head
and its recorded base equals the current default branch head; that the `CI gate` succeeded; that the PR closes only
the assigned issue (or carries `Refs #N`); and that the issue contract validates. It then records a keyed
`ci-premerge` comment on the issue. If the default branch moved, update the branch (merge or rebase per
repository policy), wait for fresh CI and rerun premerge.

## Merge

Squash-merge with one authored title and body that describe the whole change from the diff
(`git diff <default>...HEAD`), never the branch's commit log or the default squash text:

```bash
gh pr merge <PR> --repo owner/repo --squash --subject "<type>: <summary> (#<PR>)" --body-file /tmp/merge.md
```

Do not delete the branch unless repository policy says so; the cleanup sweep removes done branches. Never push to
the default branch directly, bypass required reviews or checks, or answer native permission prompts. A mandatory
human review remains a visible Needs input wait.

After the merge, verify the issue closed through the PR and the merge commit is on the default branch, then
complete per the `sdlc-delivery-lead` skill.

## Release validation (optional)

Releases pin an exact default-branch commit; later merges never retarget it. Run the release workflow with the
40-character SHA and, to publish, a tag. It forces full CI on that commit, then tags and publishes only after
success:

```bash
gh workflow run release.yml --repo owner/repo -f commit=<sha> -f tag=<v1.2.3>
```

An empty tag validates without publishing.

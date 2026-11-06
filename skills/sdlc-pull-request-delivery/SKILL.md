---
name: sdlc-pull-request-delivery
description: "Open the closing PR as a queued draft, wait for its turn in the PR CI queue, mark it ready, supervise CI with gh run watch, repair failures on the same branch, run the premerge check, squash-merge with an authored message, and validate or publish an exact release commit. Use when a Delivery Lead has repository changes to integrate."
---

# Pull Request Delivery

Settings come from `.github/agentic-sdlc/config.json` (`defaultBranch`, `labels.queued`, `ci.workflow`, `ci.gateJob`). Derive
`owner/repo` from `git remote get-url origin`.

## Open the PR as a queued draft

- Commit on your issue branch. Commit messages: conventional type and a short imperative subject; no pasted
  terminal output, secrets or personal identifiers.
- Create the PR yourself, non-interactively, **as a draft labeled `queued-for-ci`** (label from
  `labels.queued` in the config). Never use a form to ask the human to create or update it:

  ```bash
  gh pr create --repo owner/repo --base <defaultBranch> --head <branch> --draft \
    --label queued-for-ci --title "<concise outcome>" --body-file /tmp/pr-body.md
  ```

  The body has **Summary** and **Changes** authored from the actual diff (not concatenated commit messages) and
  `Closes #<N>` for exactly your assigned issue. For a merge that intentionally must not close it yet, use
  `Refs #<N>` on its own line.
- Immediately set **Merging**; draft waiting and rework never return the issue to Running:
  `python3 .github/agentic-sdlc/scripts/sdlc_status.py set --issue <N> --status Merging`.

## PR CI queue

Only one open PR to the default branch is non-draft at a time, so CI runs never overlap. Ready-to-validate PRs
wait as labeled drafts, oldest first by first-opened time. Unlabeled drafts are outside the queue; any non-draft
PR holds the turn regardless of age or label. Draft events allocate no CI jobs. Nightly and release validation
are separate and never queue.

1. **Wait for your turn** (read-only):

   ```bash
   python3 .github/agentic-sdlc/scripts/sdlc_ci.py wait-turn --pr <PR>
   ```

   It prints `waiting for PR #X` whenever the PR ahead changes, and returns when two reads a few seconds apart
   both show no non-draft PR and yours as the oldest labeled draft. Post a status line (below) for each change.
2. **On your turn**, merge the current default branch into your branch, finish any resulting corrections while
   still draft, push, then mark ready **only** through:

   ```bash
   python3 .github/agentic-sdlc/scripts/sdlc_ci.py mark-ready --pr <PR> --ref "$(git rev-parse HEAD)"
   ```

   Never run `gh pr ready` directly. It waits, bounded, until GitHub shows the pushed head and its finished draft
   run, re-checks the turn, marks ready, then checks twice that no older PR went non-draft meanwhile.

   | Exit | Meaning | Next |
   |---|---|---|
   | 0 `ready` | Your CI is starting | Find the current-head run and watch it |
   | 3 `waiting` | Turn lost before marking ready; still draft | Back to step 1 |
   | 3 `yielded` | An older PR went non-draft; back to draft, label kept, your ready run cancelled | Back to step 1 |
   | 2 | Clear failure, such as the head never registering; left or returned to draft | Read the message; retry or ask |

3. **Watch the run** for the current head only, in your own session:

   ```bash
   gh run list --repo owner/repo --workflow ci.yml --branch <branch> --limit 1 --json databaseId,headSha,status
   gh run watch <run-id> --repo owner/repo --exit-status
   ```

   CI classifies the full base-to-head diff into suites; the stable `CI gate` fails if any selected job is
   missing, failed, canceled or skipped. No label can waive it. A watch window expiring is not permission to
   cancel a healthy run.
4. **CI red**: remove `queued-for-ci` **first**, then return the PR to draft (`gh pr ready <PR> --undo`). That
   frees the turn at once. Read the failed logs (`gh run view <run-id> --log-failed`), repair on the same branch
   and PR, then add the label back and return to step 1. Your first-opened age is kept.
5. **Stale or cancelled run** (not a CI failure): cancel any of your runs still in progress, return to draft with
   the label kept, and rerun `mark-ready` for the current head.
6. **CI green**: run premerge (below), merge, then remove `queued-for-ci`. A PR that closes unmerged also loses
   the label; no closed PR keeps it.

Never change another PR. A stopped holder is resolved by the human resuming its Lead or returning that PR to
draft; offline runners pause the line. There are no stuck-PR timers, priority overrides or docs-only bypasses.

### Status lines in your chat

Post one line on every queue state change, in your chat only, never on the issue:

| State change | Chat line |
|---|---|
| Opened or rework ready, PR ahead | `PR #N: draft, waiting for CI turn behind PR #X.` |
| Opened or rework ready, nobody ahead | `PR #N: draft, waiting for CI turn; no PR ahead.` |
| Turn starts | `PR #N: ready, in CI (run R).` |
| CI red | `PR #N: CI failed, back to draft, rework starting.` |
| CI green | `PR #N: CI passed, merging.` |
| Merged | `PR #N: merged.` |

Acceptance evidence cites the passing current-head CI run and the premerge result, never queue order or waits.

## Premerge

Immediately before merging, prove the successful run tested the current head against the current default branch:

```bash
python3 .github/agentic-sdlc/scripts/sdlc_ci.py premerge --issue <N> --pr <PR> --run <run-id>
```

It checks that the PR is open, not a draft and same-repository; that the run is this PR's CI for the current head
and its recorded base equals the current default branch head; that the `CI gate` succeeded; that the PR closes only
the assigned issue (or carries `Refs #N`); and that the issue contract validates. It then records a keyed
`ci-premerge` comment on the issue. If the default branch moved, update the branch (merge or rebase per
repository policy), push, and take the queue again from step 2 (`mark-ready`) for fresh CI, then rerun premerge.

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

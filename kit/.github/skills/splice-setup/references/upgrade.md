# SPLICE upgrade: the contract template

An upgrade moves the repository to another SPLICE release `X.Y.Z` or preview release `X.Y.Z-preview.N` (tagged
`vX.Y.Z-preview.N`, the exact commit a full run validated), as one whole-release contract delivered by a Lead. The
Dependency Dashboard lists a newer SPLICE release (its pin in `.splice/config.json`); when it does, or when the human
asks to upgrade or roll back SPLICE, the Factory Assistant shows the release notes between the pinned and the target
release (every breaking change to the project layer included) when it can read them; when it cannot (SPLICE's
repository unreachable), it says the notes are unavailable and goes on. On the human's go, it files this contract with the
label `splice-upgrade`, adapting only the bracketed parts, and asks for approval with the validated contract's card
and those notes ([Dependencies](../../splice-factory-assistant/references/dependencies.md#splice-itself)). Unavailable
notes never block filing, but the References then say so and no project adaptation passes proof until the documented
mappings are available. The upgrade runs alone: `dispatch` refuses it while any
other issue is reserved, Working, Input needed or Merging (`upgrade-not-idle`), and refuses every other dispatch while it is
active (`upgrade-active`). Nothing else installs: no branch, commit or other tag (`upgrade` refuses them).

For the Draft-to-Done lane migration, preview and obtain the human's go for the upgrade's additive configuration
keys: current and earlier names retain identical Status option IDs so the old engine can prove, queue and merge.
Do not rename the board or edit records before that merge. Afterwards run the new release's `lead close`:
it previews the deferred in-place Status renames and all historical record edits, including the upgrade's own.
Show that preview to the human and apply only on their go, passing `--confirm <preview digest>` with the same
closure files. Any other reserved or active issue blocks migration. Closure changes no tracked file.
Earlier configuration keys remain ignored; doctor reports them for an ordinary cleanup contract through proof
and queue. They are never aliases or a reason for a direct default-branch edit.

For rollback, confirm before filing that the default branch's engine can remain in use until merge
([Lead runtime](../../splice-delivery-lead/references/runtime.md#rollback)). Do not offer an unsupported
move. Review the intervening releases from newest to oldest and document the reverse adaptations.

The upgrade is judged by its own release: `lead proof` and `lead queue` fetch the target at its tag, verified against
`spliceCommit`, and run its own `install --check` on the worktree, refusing `splice-core-edited` with its failing
lines; the queue merges only the head that proof covers. Doctor's `upgrade-release` reports that same check once
proof has kept the release, and `version-pin` fails until the upgrade merges.

`upgrade` also previews the configured Project's missing usage fields from the verified target's own requirements,
including their types and options. Show these shared additions with the file preview and obtain the human's approval
of its exact digest before `--apply --preview DIGEST`. Existing fields, options, values and unrelated settings are
preserved; a rollback requiring fewer fields deletes nothing. Unreadable or incompatible fields refuse application,
and stale Project fields require a new preview. Partial failures report recovery without duplicating completed
additions. The successful readback and clean repeat preview are part of the upgrade's proof, not a post-merge repair.

```markdown
## Goal

This repository runs SPLICE [target] instead of [pinned]: its SPLICE files, reusable workflows included, and pin are
that release's, and its thin workflows call the installed reusable workflows locally, so every Lead and CI run uses it. [Why now: the release notes' relevant changes.]

## Kind

afk-deliver

## Boundaries

**Decided**

- Target release [target] (a release `X.Y.Z` or a preview release `X.Y.Z-preview.N`), approved by the human [link].
  A rollback is this same contract with an older target.
- `splice.py upgrade [target] --apply` in the Lead's worktree writes SPLICE's files, its reusable workflows included,
  the pin and its commit, and rewrites remote SPLICE workflow calls to local ones; nothing else edits SPLICE's files.

**In scope**

- Working the upgrade and the migrations it previews, and adapting the project layer to the breaking changes the
  release notes list.
- Adding the missing target-required usage fields on the configured Project, only from the exact human-approved
  preview; preserving existing Project fields, options, values and unrelated settings.
- Adapting every affected project configuration, workflow, code, test and spec reference, including references this
  diff would not otherwise touch, to the documented old-to-new interface changes of every release after [pinned] up to
  [target], while preserving the project's intended behavior.
- Adapting project tests that read the installed SPLICE files while preserving the requirements they prove.
- Before merge, commands other than `upgrade` keep running the default branch's engine; target-release setup and
  doctor run only after merge and are not pre-merge criteria.
- For rollback, all premerge CLI paths below (including repeat preview, doctor and plan) are relative to
  the verified primary checkout on the default branch. Invoke those scripts from the Lead's worktree root
  with the normal pin checks, not the downgraded executable. Keep local project tests in the worktree.

**Out of scope**

- Any other change, and editing SPLICE's own files by hand.

## Acceptance criteria

| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC1 | `splice.py upgrade [target]` previews nothing left to change after `--apply` | hard: `python3 .github/skills/splice-cli/scripts/splice.py upgrade [target]` | the preview output |
| AC2 | Before merge, `splice.py doctor` runs the default branch's engine on the upgraded worktree: allowed failures are `release-tags` while immutable releases are off by decision, `version-pin` for the worktree's target release against the default branch's pin, `upgrade-release`, whose target-release checks `lead proof` and `lead queue` themselves run and enforce, and diagnostics caused by the upgrade's authorized configuration migrations that the old engine cannot recognize; each such diagnostic is explained with its migration and target-release evidence. Every other check passes | hard: `python3 .github/skills/splice-cli/scripts/splice.py doctor` | the doctor output, the decision keeping immutable releases off if applicable, and each migration diagnostic mapped to its authorized configuration change and target-release notes or source |
| AC3 | The project's tests pass on the upgraded worktree: every local command of its test plan | hard: `python3 .github/skills/splice-cli/scripts/splice.py plan` and every local command it lists | each listed local command passing |
| AC4 | No specified behavior changes: every project adaptation, spec text included, follows a documented old-to-new interface mapping of the releases after [pinned] up to [target]; every affected configuration, workflow, code, test and spec reference, outside the diff included, is adapted; and intended product behavior is preserved | agentic: independent read-only review of the candidate project against those releases' documented mappings | the `interface-only` upgrade review that proof checks (`upgrade_review` and each spec candidate's `interface-only` verdict), with a `mirrors` verdict for each changed implemented feature, cited in this criterion's evidence |

## References

- Release notes [pinned]..[target]: [link]; the Dependency Dashboard [link].

## Tier and Budget

standard, [credits]
```

When its Lead reports completion, the outgoing Factory Assistant finishes the upgrade with
`splice.py assistant --issue N complete-upgrade` in the primary checkout, which works even though that checkout's
SPLICE is now older than the default branch's pin; every other command still refuses there until pulled. It
fast-forwards the primary checkout to the remote default branch only when the checkout is clean, on that branch and
strictly behind it, and otherwise leaves it untouched; it reports `advanced`, `current` or `untouched` with the manual
recovery, and offers the finished Lead chat's `archive_chat` action and the handoff versions
([Dependencies](../../splice-factory-assistant/references/dependencies.md#finishing-an-upgrade)). Every other checkout
refuses until pulled: tell everyone working here to pull the default branch and start a new chat. When the release
changes the contract form, rewrite every open contract into it through a normal amendment.

A delivery stuck in Merging, phase `finalizing`, after its PR merged, with `lead watch` reporting `state-unavailable`
for its deleted head branch (SPLICE 0.35.0 and earlier with GitHub's "Automatically delete head branches" on), blocks
the upgrade that fixes it (`upgrade-not-idle`). Tell the human the recovery, editing no record by hand: recreate the
branch at the PR's recorded head, `git push origin <head SHA>:refs/heads/<head branch>` (`gh pr view <PR> --json
headRefOid,headRefName`), run `splice.py lead --issue N watch` until the issue is Done, then dispatch the upgrade.

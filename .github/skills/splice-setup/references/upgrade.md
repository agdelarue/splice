# SPLICE upgrade: the contract template

An upgrade moves the repository to another SPLICE release, as one whole-release contract delivered by a Lead. The
Dependency Dashboard lists a newer SPLICE release (its pin in `.splice/config.json`); when it does, or when the human
asks to upgrade or roll back SPLICE, the Factory Assistant shows the release notes between the pinned and the target
release (every breaking change to the project layer included) and, on the human's go, files this contract with the
label `splice-upgrade`, adapting only the bracketed parts. The upgrade runs alone: `dispatch` refuses it while any
other issue is reserved, Running, Needs input or Merging (`upgrade-not-idle`), and refuses every other dispatch while it is
active (`upgrade-active`).

```markdown
## Goal

This repository runs SPLICE [target] instead of [pinned]: its SPLICE files, pin and workflow tags are that release's,
so every Lead and CI run uses it. [Why now: the release notes' relevant changes.]

## Kind

afk-deliver

## Boundaries

**Decided**

- Target release [target], approved by the human [link]. A rollback is this same contract with an older target.
- `splice.py upgrade [target] --apply` in the Lead's worktree writes SPLICE's files, the pin, its commit and the
  workflow tags; nothing else edits SPLICE's files.

**In scope**

- Running the upgrade and the migrations it previews, and adapting the project layer to the breaking changes the
  release notes list.

**Out of scope**

- Any other change, and editing SPLICE's own files by hand.

## Acceptance criteria

| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC1 | `splice.py upgrade [target]` previews nothing left to change after `--apply` | command: `python3 .github/skills/splice-cli/scripts/splice.py upgrade [target]` | the preview output |
| AC2 | `splice.py doctor` reports every check ok on the upgraded worktree | command: `python3 .github/skills/splice-cli/scripts/splice.py doctor` | the doctor output |
| AC3 | The project's tests pass on the upgraded worktree: every local command of its test plan | command: `python3 .github/skills/splice-cli/scripts/splice.py plan` | each listed local command passing |

## References

- Release notes [pinned]..[target]: [link]; the Dependency Dashboard [link].

## Tier and Budget

medium, [credits]
```

After the upgrade merges, every other checkout refuses until pulled: tell everyone working here to pull the default
branch and start a new chat. When the release changes the contract form, rewrite every open contract into it through
a normal amendment.

# Finalize SPLICE setup: the contract template

The setup PR installs only what the factory needs to run: SPLICE's files and `.splice/config.json`. The first SPLICE
Factory Assistant chat after it merges runs `doctor`; when its last line `{"finalize-setup": [...]}` lists checks and
no open contract finalizes setup, the Assistant files this contract (adapting only the bracketed parts), validates
it and, on the human's go, dispatches a Lead. The Lead follows the [splice-setup](../SKILL.md) skill's Finalize setup
steps.

```markdown
## Goal

SPLICE is fully set up in this repository: every `splice.py doctor` check passes, so contracts can be delivered
through the CI lane. Today doctor lists [the failing checks from the finalize-setup line].

## Kind

afk-deliver

## Boundaries

**Decided**

- SPLICE [version] is installed and pinned by the merged setup PR [link]; this contract never changes SPLICE's own
  files or its pin.
- The agent labels and the delivery Project already exist: `/splice-init` set them up and the setup PR recorded the
  Project in `.splice/config.json`, so this issue can be read, approved and dispatched.
- Every GitHub setting change (ruleset, alerts, usage fields) is applied only after the human approves its preview
  in this issue; the ruleset requires the gate only after the workflow wiring has merged.
- If GitHub's explicit plan-limit 403 prevents rulesets on this private repository, setup may complete with the
  visible warning: upgrade the plan or make the repository public for GitHub enforcement; until then only
  SPLICE's queue enforces the gate. No configuration opt-out is needed.

**In scope**

- `splice.py setup`: the thin workflows, spec and research indexes, PR template and dependency upkeep, keeping the
  repository's existing files and wiring its existing CI jobs into `pr-merge.yml` beside SPLICE's jobs.
- The test plan (`ci.suites`, `areas`, `areaRules`), `delivery.trustedAuthors`, `executionProfiles` and the other
  settings in `.splice/config.json`.
- Adopting an existing process: converting its issue forms, labels and workflows to SPLICE's.
- `splice.py github-setup ruleset` and `alerts`, and `project` to add missing usage fields or a previewed
  Status-grouped Board, without duplicating an existing suitable board.

**Out of scope**

- Product changes, and any change to SPLICE's own files (`.github/skills/splice-*`, the SPLICE agent, the SPLICE
  instructions file, the contract form).

## Acceptance criteria

| AC | Criterion | Judged by | Evidence |
|---|---|---|---|
| AC1 | `splice.py doctor` reports every check ok on the default branch after the merge | command: `python3 .github/skills/splice-cli/scripts/splice.py doctor` | the doctor output |
| AC2 | The wiring PR passed through `gate / CI gate`, and the default branch ruleset requires exactly that check, or GitHub's explicit plan-limit 403 is reported as a warning naming the lack of GitHub enforcement | command: `python3 .github/skills/splice-cli/scripts/splice.py github-setup ruleset` | the unchanged ruleset preview or the plan-limit warning |
| AC3 | The human approved each GitHub setting change | human: @[login] | the approval comments on this issue |

## References

- The merged setup PR [link]; doctor's output [paste the failing checks].

## Tier and Budget

standard, [credits]
```

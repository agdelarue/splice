---
name: sdlc-delivery-gates
description: "Define and evaluate criterion-level acceptance gates for an issue: evaluators, pass rules, exact-subject evidence, independent judgment, rework and evidence reuse. Use when writing the Gates section of a work contract or deciding whether a candidate is delivery-ready."
---

# Delivery Gates

A gate combines a criterion, an evaluator, evidence for an exact subject and a consequence. The owning Delivery
Lead selects tools, runs checks, arranges independent judgment and assembles results for every required criterion
before declaring delivery ready. This is orchestration, not another service.

## Gate rows

The contract's Gates section has one row per criterion/evaluator pair, six pipe-separated cells:

```text
Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence
AC-1 | required | hard: tests/test_export.py | candidate head, default branch base | new tests fail before and pass after; suite green | CI run link + test names
AC-2 | required | agentic: read-only Task Agent review | PR diff at head SHA | no unaddressed correctness finding | review verdict comment
AC-3 | required | human: product owner | sample export | explicit approval | answer in Lead chat
AC-4 | advisory | hard: benchmark on staging | release candidate | export completes under 5 s for the sample file | benchmark output
```

| Element | Meaning |
|---|---|
| Criterion | Observable outcome or preservation rule, and when it applies. Repository-mandatory gates apply even if omitted. |
| Consequence | `required` or `advisory`. Failed, missing, inconclusive, canceled, timed-out or skipped required evidence blocks. |
| Evaluator | Kind first: `hard:` (deterministic test or tool), `agentic:` (independent read-only judge with a fixed rubric) or `human:` (named decision owner). Prefer hard gates. |
| Subject/inputs | Contract revision, candidate head, base, environment, fixtures and rubric needed to reproduce the check. |
| Pass rule | Threshold, expected shape, invariant or rubric fixed before assessment. |
| Evidence | Inspectable run result, artifact, verdict or recorded decision tied to the subject. |

## Evaluating

- Reuse existing tests, linters and review skills. A new gate needs a known failing and passing example.
- Green generic CI does not prove every outcome. Check behavior and boundary/architecture alignment where they
  apply. Tests that only restate generated code are not an independent oracle.
- Required agentic judgment runs in a separate read-only context against the criterion and cited evidence. Its
  verdict states criterion, candidate, pass/fail/inconclusive, evidence, findings and uncertainty. A confidence
  score or the builder's own narrative cannot replace it, and it cannot override a failed deterministic check or a
  missing required human decision.
- You may refine how a check runs within your authority, but never weaken an oracle, requiredness or pass rule and
  benefit from that in the same acceptance attempt.
- Reuse evidence only while all its inputs stay valid. A changed contract, candidate, environment or oracle
  invalidates the affected results, not unrelated ones.
- Accepted children do not prove a parent's combined outcome; its integration gates run on the combined subject.

Optionally evaluate declared results with `evaluate_gates` / `evaluate_completion` in
`.github/agentic-sdlc/scripts/sdlc_contract.py`; they check declared facts only and grant nothing.

## Validation ownership

- The issue-owning Lead chooses local validation from the issue, diff and risk, and records rationale and results.
  Full local CI is optional. PR CI on GitHub Actions is the merge gate.
- Supporting helpers run only scoped unit checks.
- Rework reruns failed or invalidated checks and reuses unaffected exact-input evidence.
- Documentation-only changes use document checks, not full application CI.

## Gate examples by work kind

| Work kind | Typical gates |
|---|---|
| Requirements / spec | Structure and link checks, independent completeness rubric, human intent review where required. |
| Research | Source and claim coverage, uncertainty disclosed, independent assessment against the question. |
| Code / behavior | Discriminating behavior tests, preservation assertions, boundary checks, risk-based independent review. |
| Planning | Outcomes mapped to bounded issues, valid dependencies, no unauthorized scope. |

## Review rework

A completion claim is a submission. If a higher-level review finds original criteria unmet, record the verdict on
the same issue (reopen it if needed), resume the original owner, reuse the open PR when possible, invalidate
affected claims and rerun the current gates. Preserve earlier findings. A genuinely new outcome is a
new issue, not disguised rework.

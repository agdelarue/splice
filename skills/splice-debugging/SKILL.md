---
name: splice-debugging
description: "Systematic debugging in any stack: reproduce with a failing test, isolate the root cause from evidence with discriminating checks, fix the cause rather than the symptom, and verify with no regressions. Use when diagnosing a failure, crash, wrong output, hang, flaky test or performance regression."
---

# Debugging

Reproduce, isolate, fix, verify. Each step produces evidence; a plausible story is not a diagnosis.

## 1. Reproduce

- Write a failing test first, at the smallest level that shows the bug. It proves the bug and becomes the
  regression test.
- When a test cannot reproduce it yet, reproduce through the public interface (CLI, HTTP request, UI test) and
  record the exact command and input.
- Capture the exact error, full stack trace, inputs, configuration, environment and revision.
- Read logs and persisted state through the repository's entrypoints. Real data and shared environments are
  read-only (`splice-local-command` skill).
- For a flaky failure, find the nondeterminism (time, ordering, randomness, shared state, concurrency, network)
  instead of rerunning until it fails. Use the runner's own seed or repeat options when it has them.

## 2. Isolate

Work backward from the error, one hypothesis at a time.

- Read the whole trace. The cause is usually the deepest frame in your code or the original exception in a chain.
  When the failure is inside a library, check what you passed it.
- Compare last good against first bad: revision (`git bisect` with a test command, in your own worktree),
  inputs, configuration and dependency versions.
- List competing hypotheses, each with a check that tells them apart. Change one variable per check. Never fix by
  guessing.

| Class | Typical causes |
|---|---|
| Concurrency and async | A promise, future or coroutine never awaited; blocking work on an event loop or UI thread; races and deadlocks; pool exhaustion; resources used after shutdown. |
| Data and storage | Constraint violations; slow queries (read the query plan); connections or handles never released; schema or migration state out of step with the code. |
| Integrations | Service down or wrong host, port or environment; timeouts; expired credentials; retries hiding the first failure; upstream maintenance windows. |
| Streaming and real time | Dropped connections (heartbeats, idle timeouts); missed messages (wrong topic or subscription); stale data (cache lifetime, invalidation). |
| Environment | Configuration drift between environments; missing variables; time zone, locale or clock; dependency version drift; OS path or case differences. |
| Tests | Shared mutable state; order dependence; fixtures that leak; real I/O in unit tests. |

## 3. Fix

- Fix the root cause, not the symptom. Retries, sleeps, broad exception handlers and special cases that hide the
  failure are not fixes.
- A deliberate workaround gets a code comment explaining why, and a follow-up proposal for the real fix.
- When the fix needs a design change, conflicts with a spec or falls outside the contract's boundaries, stop
  and frame the decision (`splice-problem-framing` skill); the Lead pauses for it rather than deciding alone.

## 4. Verify

- The failing test from step 1 passes, and fails again without the fix.
- Lint, types and every relevant suite pass through the repository entrypoints.
- Record what was proven as gate evidence; state what remains unexplained.

Count failed attempts per unresolved cause and reframe after three (`splice-local-command` skill).

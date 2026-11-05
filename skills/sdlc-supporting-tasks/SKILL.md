---
name: sdlc-supporting-tasks
description: "How a Project Assistant or Delivery Lead delegates a bounded supporting assignment to a Task Agent (native subagent or related chat), including independent parallel work, and how results are received."
---

# Supporting Tasks

Both the Project Assistant and a Delivery Lead can dispatch the **Task Agent**. Only the Project Assistant starts
Delivery Leads. Task Agents never delegate. This is assignment guidance, not a runtime or ownership ledger.

## Assign

Give only the task and its inputs, never your conversation or orchestration persona.

| Field | Content |
|---|---|
| Goal | One self-contained contribution, not whole-issue delivery. |
| Inputs / source revision | Named inputs and the exact revision; a parent issue only for traceability. |
| Allowed actions / paths | Read-only by default; explicit edit paths with single-writer handover or isolated source. |
| Expected result | Artifacts or findings, revision, actual checks and outcomes, limitations, blockers. |
| Validation | None, or scoped unit checks only. Service-backed or shared checks stay with the issue owner. |

Optionally check the declaration deterministically:
`python3 .github/agentic-sdlc/scripts/sdlc_contract.py --supporting-task assignment.json` with keys
`dispatcher` (`Project Assistant` or `Delivery Lead`), `role` (`Task Agent`), `goal`, `inputs`, `source_revision`,
`allowed_paths`, `expected_result`, `validation` (`none` or `scoped-unit`), optional `actions`
(`read`, `edit`, `unit-test`) and booleans `single_writer`, `parallel`, `isolated_source`. It checks the
declaration, not behavior or effective permissions.

Prefer a native subagent call with the Task Agent. Where a related chat is needed, start it with the bounded
assignment and "You are a Task Agent: return results; never own delivery, create issues, open PRs or delegate."
Keep its exact returned link or ID; never bind a Task Agent as an issue owner.

## Boundaries

- Independent read-only tasks can run in parallel against pinned inputs. Parallel edits need separate source; a
  branch name alone isolates nothing.
- Never delegate authority you lack. No task may create, assign or close issues, write lanes or labels, open or
  merge PRs, delegate again or answer the human's questions or permissions.
- Missing scope and material decisions come back as blockers. Independent durable scope returns to the Assistant.

## Receive

Use native completion results, not polling. Record artifacts, actual validation, revision, limitations and
blockers. A finished helper turn is not acceptance; the Lead alone integrates and accepts issue outcomes.

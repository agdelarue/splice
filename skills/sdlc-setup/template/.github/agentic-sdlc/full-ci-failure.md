### Work

Restore a green full CI run on `{default_branch}`. Full CI run [{run_id}]({run_url}) (attempt {attempt}) failed on `{default_branch}` commit `{head}`. {baseline} Identify the cause, then revert or fix it so the failing tests pass again.

**Failed jobs:**
{failures}

**Candidate commits** (first-parent commits in the range and the suites their diffs select):
{candidates}

### Outcome

pull-request

### Boundaries

**In scope:**
- Diagnose the failed jobs from the linked run's logs and artifacts; rerun its failed jobs or dispatch a targeted full run to separate infrastructure faults, flaky tests and regressions.
- Reproduce the failure locally with the failing tests only and bisect over the candidate commits.
- Deliver a revert of the culprit commit or a fix-forward through a normal pull request and the required CI gate.

**Out of scope:** unrelated changes; editing, reopening or closing the culprit's issue (report it to the Project Assistant); changing the full CI workflows, preview tags or releases.

**Rules:**
- Revert the culprit once it is identified unless a local, obvious fix-forward is ready.
- Never weaken, skip or quarantine a failing test without a recorded root cause.
- A flaky test is a repository defect: fix its root cause in the pull request. A pure infrastructure cause needs no repository change: pause with the evidence, so the Project Assistant can bring it to the human and, with their approval, amend this contract's Outcome to `evidence`.
- Follow-up, not a criterion of this issue: the Project Assistant checks the next automatic full run on `{default_branch}` after this issue closes. A green run tags a preview; another failure is reported on the open `{label}` issue as usual.

### Verifiable outcome

- AC-1: The cause is classified as regression, flaky test or infrastructure, naming the culprit commit and pull request for a regression.
- AC-2: Every test that failed in the linked run passes locally on a commit that contains the revert or fix.
- AC-3: The classification, culprit, fix head and local test results are recorded on the pull request.

### Gates

Criterion | Consequence | Evaluator | Subject/inputs | Pass rule | Evidence
--- | --- | --- | --- | --- | ---
AC-1 | required | Lead diagnosis | Failed run logs and artifacts; candidate commits; local bisection | Cause classified; culprit commit and pull request named for a regression | Diagnosis with the reproducing command and its output
AC-2 | required | Local test run | Previously failing tests on the commit with the revert or fix | Each previously failing test passes locally | Test command and output
AC-3 | required | Review | Pull request body | Classification, culprit, fix head and local results recorded | Pull request body

### References and dependencies

- Failed full run: {run_url} (attempt {attempt}).
- Tested commit: `{head}`; range: {range}.
- One open `{label}` issue at a time: later full-run failures are comments on this issue.
- While the two most recent automatic full runs have both failed since this issue was filed, ordinary merges are frozen.
- No blocker.

### PR target

{default_branch}

{execution_profile}### Native execution policy

Use native tools and permissions, and the Model above when this contract declares one, otherwise the model defaults. Execution timing and CI status stay in the Lead chat. The Project Assistant approves and dispatches this contract; no automation sets its lane or wakes a Lead.

### Escalation

Ask the human when bisection cannot isolate the culprit, a revert would remove released or approved behavior, or a fix needs a product or architecture decision.

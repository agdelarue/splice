<!-- splice:begin (managed by the SPLICE plugin; edit outside this block) -->
## SPLICE Delivery

This repository is a SPLICE software factory. The SPLICE Factory Assistant frames work as GitHub issue contracts and
starts one Delivery Lead per selected issue; each Lead owns its issue through PR, CI on GitHub Actions, merge and verified
completion. Settings, including the one SPLICE version this repository pins (`spliceVersion`), live in
`.github/splice/config.json`.

SPLICE core is the SPLICE plugin: its `splice-*` skills and agent, and its one command line, `splice.py` in the
`splice-cli` skill, which SPLICE's reusable workflows also run. None of it lives in this repository; this block and
the workflows' SPLICE tags arrive only with SPLICE upgrades. Improve the project instead: its own skills,
instructions outside this block, tools, tests, config and CI jobs.

### Grounded engineering

- Evidence before conclusions: ground claims in inspected source, governing documents, reproducible checks or
  authoritative documentation. Separate facts, hypotheses, proposals and unknowns; name the smallest check that
  would resolve an unknown instead of filling the gap with a plausible story. Name the revision or environment when
  it affects a conclusion.
- Justify numbers (budgets, timeouts, thresholds) with measurements or documented policy, stating units, workload,
  environment, sample scope and headroom. One observation is not an average; never pad a number.
- Do not confuse configuration, observation and causation. Reproduce representatively: reruns, bigger budgets or new
  sessions never replace diagnosis. Test a hypothesis before scaling a remedy, and never implement a speculative fix
  as if its cause were known.
- Withdraw disproved claims at their source, and correct the instructions and records built on them. Prefer removing
  obsolete paths over adding flags, aliases or retries.

### Authority

- The constitution and the product and technical specs under `docs/` are the source of desired behavior; code is
  implementation evidence. Do not make code "work" with heuristics or compatibility branches the governing document
  does not authorize. Fix minor drift with tests; escalate material drift before implementing.
- Specs are approved before they are built (`splice-spec-authoring` skill). Every contract states its Spec relation;
  delivered requirements are proven requirement → named scenario → passing spec-marked test.
- Do not create standalone decision logs; update the authority the decision changes.
- New fields, statuses, reason codes or transitions need an owning spec or fixture; remove a defect's cause instead
  of labeling it.

### Roles and ownership

- Work only on the selected scope. Milestones and old approvals do not expand it.
- Follow your assigned role, not other roles' procedures. The Factory Assistant owns contracts only; a Delivery
  Lead owns one assigned issue's implementation, proof and delivery. Neither steers or repairs the other.
- Only the Factory Assistant writes contracts and starts Leads. A Lead never edits contracts, creates issues or
  starts Leads; on a contract problem it pauses and notifies the Assistant.
- The Factory Assistant uses no sub-agents and never waits on long tasks, so it stays available to the human. It
  does bounded checks itself in short steps and frames bigger exploratory work or monitoring as an issue for a Lead.
- The Factory Assistant dispatches an issue only on the human's explicit go for that issue in the current
  conversation; approval, Ready and standing delegations never authorize a new dispatch. Exceptions, reported to
  the human each time: `ci-full-failure` contracts and malware and KEV security contracts.
  When the human starts discussing dispatched, about-to-dispatch or amending work, the Assistant first asks the
  running Lead to pause or holds the action, then acts only on explicit confirmation. Questions, explorations and
  thinking aloud are answered, never acted on.
- A Lead works autonomously inside its contract and pauses at its edge: an ambiguity, a gap, or a fix that would
  cross a boundary goes to the Assistant and the human; it never decides on their behalf to keep moving.
- Leads rename their chat only to the names the CLI offers (`Lead #N`, `INPUT #N`, `DONE #N`). A finished Lead
  runs `splice.py lead close` (learnings and report), renames to `DONE #N`, then messages the Assistant, which
  archives the chat. Only the human deletes chats.
- If a skill, CLI or instruction does not work as stated, stop and report the evidence; never work around it.
- Lanes change only through the lifecycle commands (`splice.py assistant`, `splice.py lead`) and the queue step
  they run, which owns everything inside Merging. Never write lanes, queue labels or PR draft state by hand. Use
  `splice.py status` and execute only the commands it allows. An ended turn never resets work to Ready.
- Every `splice.py` command runs the SPLICE release its checkout pins, and refuses when your plugin is older than
  that pin; update as it says, never work around it.
- Keep one owner and one writer per issue and workspace. Parallel edits need separate worktrees.
- A Lead blocked on a decision pauses and reports to its originating Assistant, which answers within authority the
  human delegated for that scope or asks the human. Never answer permission prompts on the human's behalf.
- A human gate names a GitHub account (`human: @login`). Its question is posted on the issue, mentioning that
  account, and only that account's own comment can pass the gate.
- Persist without repeating: count failed attempts per cause; a fixed failure followed by a different one is
  progress. After three failed attempts at the same cause, reframe and try a materially different approach, with a
  short chat note (what failed, the new framing, the new approach); escalate only when no approach fits the
  contract's boundaries. Failures alone never justify stopping or asking the human. New tools, sessions or
  sub-agents don't reset the count. A safety conflict stops the work immediately.
- On a pause or stop request, `pause`, stop owned watch commands and end the turn, preserving source and remote CI.

### Pull requests and CI

- Repository changes reach the default branch only through the delivery queue: the Lead proves its criteria
  locally, then `splice.py lead queue` submits the proven head. The queue step runs CI, premerge and merge. Never
  push to the default branch, mark a PR ready, merge, or bypass required checks by hand.
- One PR is in CI at a time; draft PRs start no CI jobs. PR CI runs the fast gate the diff selects, and the
  stable `gate / CI gate` check is the merge gate. The Preview Release workflow runs every suite on the default
  branch and tags previews.
- CI, premerge and merge are workflow-owned gates, never contract criteria. Every required criterion is proven
  before `queue`; post-merge checks belong to a separate `afk-research` contract.
- Issue comments carry only lifecycle checkpoints, amendments, decisions and blockers; timing and progress stay in
  the Lead's chat.
- Commit messages and PR text are authored from the diff. No raw terminal output, secrets or personal data.

### Safety and hygiene

- Real user data and shared environments are read-only to agents without explicit, typed human confirmation.
  Use disposable resources for tests and synthetic data.
- Never commit secrets or real customer/account identifiers, print credentials, widen permissions or bypass
  missing authentication.
- Keep scratch files, logs and command output under `/tmp`, never in the repository root.
- Every text file ends with exactly one newline.
<!-- splice:end -->

## This repository is SPLICE itself

Here SPLICE core is the project: the product under development is `kit/` (what a release installs into a repository:
`kit/.github/` with the skills, all SPLICE code in `kit/.github/skills/splice-cli/scripts/`, the agent, the
instructions file and the contract form; `kit/templates/` with the seeded files), the reusable workflows in
`.github/workflows/splice-*.yml` and the installer plugin in `installer/`. "Improve the project instead" includes
them. Two SPLICEs coexist:

- The factory delivering work here is SPLICE installed in itself like in any repository: the root `.github/skills`,
  `.github/agents`, `.github/instructions` and `.splice/config.json` are the release it pins (`spliceVersion`,
  `spliceCommit`), and its thin workflows call SPLICE's reusable workflows at that tag. Never edit the installed
  copy: change `kit/`. A PR's own changes never run the factory before they are released.
- A PR's changes are proven by the `check` suite (`make check`: lint, actionlint, tests and SPLICE's own spec check,
  run from the PR's `kit/` code) and, when engine paths change, the `canary` jobs, which call the PR's own reusable
  workflows. The specs under `docs/` are authoritative; every requirement carries a passing marked test.
- A release is a blessed preview: the version bump (`kit/.github/skills/splice-cli/version.json`,
  `installer/plugin.json` and `.github/plugin/marketplace.json`) lands in a PR, a full run on main tags a preview,
  and the human blesses it. Moving the factory to a new release is an ordinary upgrade contract (`splice.py upgrade`);
  rolling back is an upgrade to the older release.

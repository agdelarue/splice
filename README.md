# SPLICE

**A software factory to build code you can trust**, on GitHub Copilot and GitHub. Review proofs, not code.

SPLICE is public, open-source software under the [MIT License](LICENSE).

SPLICE aims to help you and AI discover what is worth building, deliver it and learn how well it works in use.
You steer the product. Exploring an idea does not authorize work.

**Exploration in the 0.40.0 kit:** [From idea to design](docs/design-specs/idea-to-design.md) shows how to
explore with a Worker, save competing designs without choosing one and return later without the original chat.
The canvas is optional. Chat and Markdown work throughout. Publication is not approval to build.
This repository pins **0.40.0-preview.5**. Projects still on 0.39.0 need
[two separately approved upgrades](docs/design-specs/idea-to-design.md#trying-the-change-in-splice-itself):
first the 0.39.1 compatibility preview, then the corrected 0.40.0 preview.
The [design spec reading guide](docs/README.md) explains which examples describe the earlier factory.

For delivery, you talk to one **SPLICE Factory Assistant**. It writes each piece
of work as a GitHub issue contract and, on your go, starts one **Delivery Lead** per issue, each in its own visible chat,
Git worktree and branch. Leads work in parallel inside their contracts. For clarification, the Assistant cites
existing authority while the Lead stays Working. If only you can decide, the Lead pauses, notifies the Assistant
and asks you directly in the Lead chat. Work counts as done only
when every required criterion is proven, and proven changes are then spliced into `main` one at a time through a
single CI lane run by code. Every closure records learnings, and a daily digest turns them into fixes you choose.

**Agents do the work. Code runs the factory.** Agents forget instructions and wander; the factory's rules don't
depend on them remembering. Every step of a delivery is a command of a small engine that checks the facts and
refuses anything out of order. GitHub workflows run the rest of the machinery: the required `CI gate`, full runs and
failure contracts, the daily learnings digest, the dependency dashboard that also brings SPLICE's own upgrades, and
the cleanup of finished work. A GitHub ruleset keeps anyone, agent or human, from going around them. The Assistant
uses no sub-agents, so it is always available to you.

## Six properties

| | Property | Meaning |
|---|---|---|
| **S** | Supervised | Your bandwidth is the scarce resource: you decide what the product does, approve research and exploration contracts on one screen, then step in only where a decision is yours. Nothing starts without your go. |
| **P** | Parallel | One Lead per issue, as many at once as the work allows; each has its own chat, worktree and branch, so parallel work never collides. |
| **L** | Learning | Every closure records learnings and usage; a daily digest proposes fixes you pick; SPLICE upgrades arrive like any dependency. |
| **I** | Inspectable | Every contract, approval, decision, proof, closure and learning is recorded on the GitHub issue; the board shows where all work stands. |
| **C** | Contract-bound | Goal, boundaries, acceptance criteria, tier and budget are agreed up front; Leads act freely within them. |
| **E** | Evidence-gated | Done means proven per criterion; only proven changes enter the single CI lane to `main`. |

The name is the mechanism: many strands of work, each proven on its own, spliced into one line that stays green.

**Specs describe intent. Delivery proves what was built.** SPLICE brings an opinionated spec convention: a constitution,
product specs for observable behavior and technical specs for contracts and invariants, written as requirements
(one `SHALL` each, in EARS form) with Given/When/Then scenarios. Specs are the single source of
desired behavior, not a snapshot of the code. Approved features may still be unbuilt. A behavior change goes
`afk-spec` (the spec is written from what you accepted:
your request, an approved PRD, an accepted research recommendation) → `afk-deliver` (the approved requirement IDs are
built). If something is undecided, use `hitl-explore` to compare options, or `hitl-spec` to shape the spec directly.
For each requirement delivered, the Lead must show a passing test marked with its ID for every named scenario.
`splice.py specs` checks the markers, not whether tests pass. In an existing project, new specs
follow the templates and older documents are converted chunk by chunk, the first time a change touches them
("touch it, convert it"). See [Specs](docs/design-specs/specs.md).

Software is the factory's main product. The same line also delivers research (a dated `research/` folder, an input,
never authority) and explorations (a reviewed board and its designs, or nothing kept).

## What SPLICE is, and is not

**It is** a supervised software factory: a thin process layer over GitHub and GitHub Copilot that turns approved
contracts into proven changes, delivered in parallel and integrated one at a time. Installed in your repository, it
learns from its own deliveries by growing your project's skills, instructions and tools, and treats SPLICE itself as
a dependency: new releases are offered to you, never imposed, and your repository never edits SPLICE's core.

**It is not** an unattended agent runner, a hosted service, a sandbox, or a framework for a particular stack. It
never starts work, accepts a result or sends anything to the SPLICE project without your say.

The full definition, including what belongs in SPLICE and what does not: [Constitution](docs/constitution.md).

## Get started

1. **Install the installer plugin** once per machine, from any directory: run `copilot plugin marketplace add
   agdelarue/splice`, then `copilot plugin install splice@splice`; or in VS Code use [this marketplace install
   link](https://vscode.dev/redirect?url=vscode%3A%2F%2Fchat-plugin%2Finstall%3Fsource%3Dagdelarue%252Fsplice%26plugin%3Dsplice)
   and confirm the marketplace and plugin.
   ([details](docs/design-specs/installation.md#1-install-the-installer-plugin-once-per-machine)).
2. **Run `/splice-init`** in your repository. For fresh setup it verifies the installer, tools and repository,
   guides your optional shared Lead model and budget choices on supporting releases, installs the
   latest SPLICE release on a setup branch, sets up labels, the delivery Project and security settings, and on your
   approval opens and merges the setup PR, requires the gate and runs doctor, showing every numbered step.
3. **Chat with the SPLICE Factory Assistant** in a new chat and ask for your first change.

Step by step, with requirements and what gets installed: **[Installation](docs/design-specs/installation.md)**.

## What it solves

| Without it | With it |
|---|---|
| Requests live in chat history and get lost | Every piece of work is a recorded GitHub issue contract |
| Agents run ahead of you, or act on a passing thought | Nothing starts without your explicit go for that issue; re-discussing an issue pauses it first; questions are never taken as decisions |
| One agent juggles several changes in one checkout | One owner, one worktree and one branch per issue, in parallel |
| "Done" means the model stopped talking | Done means every required criterion was proven, recorded per criterion |
| Intent drifts: nobody knows what the product should do | Specs distinguish approved intent from implementation; delivery proves each implemented requirement with passing marked tests |
| Agents follow long procedures, sometimes loosely | Agents run commands; each checks context, revision and state, and refuses otherwise |
| The process itself rots: dependencies age, the tooling falls behind | A daily dashboard lists upgrades, SPLICE's own included; each becomes a contract you choose |
| CI is optional, runs overlap and merges race | A single CI lane run by code: one PR in CI at a time, a stable `CI gate`, premerge against the current default branch |
| Agents guess when the brief runs out, or stall waiting | A Lead stays Working for a cited Assistant clarification. For your decision it pauses, notifies the Assistant and asks you in its own chat |
| You chase agents for status, and reports get lost | Chat names mirror the board (`Working #N`, `Input needed #N`, `Merging #N`, `Done #N`, each with the title). Human questions and completions are flagged until reported. A delivery hold shows Input needed without a question or report |
| The same mistakes repeat across tasks | Every closure records learnings; a daily digest turns them into fixes you choose |
| An offline CI machine reads as a code failure | The queue keeps the PR's turn, reruns when runners return and files one notification issue |
| Stale branches, worktrees and chats pile up | A guarded sweep removes finished work; finished Lead chats are archived into Done for you to delete |

## How it works

```mermaid
flowchart LR
    H["You"] <--> A["SPLICE Factory<br/>Assistant agent"]
    A -->|"validate, approve"| I["GitHub issue<br/>contract"]
    A -->|"dispatch<br/>on your go"| L1["Agent skilled as<br/>Delivery Lead #1"]
    A -->|"dispatch<br/>on your go"| L2["Agent skilled as<br/>Delivery Lead #2"]
    L1 -->|"prove, queue"| Q["Single CI lane<br/>CI gate, premerge, merge"]
    L2 -->|"publish reviewed exploration"| Q
    L2 -->|"keep nothing, complete"| E2["verified clean outcome"]
    Q & E2 -->|"recorded report"| A
```

1. You describe an outcome to the **SPLICE Factory Assistant**. It frames it, writes the contract and validates it.
   You approve research, exploration and spec shaping contracts on a one-screen review card; the Assistant approves `afk-spec`,
   `afk-deliver` and `afk-fix` contracts itself, because they trace to something you already accepted. Every approval is recorded against
   the contract's exact revision.
2. On your explicit go for that issue, it dispatches an **agent skilled as Delivery Lead** in a new chat with its
   own worktree, bound to the issue, and gives you the link.
3. The Lead implements, then records proof of every required criterion. `queue` refuses until that proof is
   complete and current.
4. The queue step, run inside the CLIs, takes one PR at a time through the fast-gate CI and premerge against the
   current default branch, merges it and closes the issue. A red run releases it back to the same Lead.
   A `hitl-explore` ends without a PR only when you confirm there is nothing to keep and the Lead proves it.
5. Clarifications from existing authority stay **Working**: the Assistant cites the source. For your decision
   the Lead goes straight to **Input needed**, notifies the Assistant with just the issue and chat link, records
   that notification and asks you in its own chat. The Assistant points you there, never relays the question.
   The Lead records your answer before resuming; any contract change first needs an approved Assistant amendment.
   Only the named account's own issue comment passes a `human:` criterion.
   When done, the Lead records its learnings and report with `close`, renames its chat `Done #N <title>` and
   messages the Assistant, which archives it. Full runs
   on the default branch tag previews you can promote as releases. Finished worktrees and branches are swept away
   automatically.

Learn more:

- [Specs index](docs/README.md): SPLICE's own product and technical specs, the authoritative statement of its
  behavior. Delivery proves implemented behavior with marked tests; approved features may still be unbuilt.
- [From idea to design](docs/design-specs/idea-to-design.md): Exploration with a Markdown board,
  linked designs and an optional canvas, all installed with this preview.
- [Constitution](docs/constitution.md): what SPLICE is and is not, and what belongs in it.
- [Installation](docs/design-specs/installation.md): requirements, `/splice-init` step by step, teammates, upgrading, uninstalling.
- [Process](docs/design-specs/process.md): lanes and commands, intake, dispatch, delivery, the queue step, cleanup and rework.
- [Specs](docs/design-specs/specs.md): product and technical specs, requirement IDs and spec-marked tests.
- [Work Contract](docs/design-specs/work-contract.md): the six sections, the six Kinds, acceptance criteria and the optional execution profile.
- [CI](docs/design-specs/ci.md): the PR fast gate, full runs with previews, promote releases and failure contracts.
- [Dependency upkeep](docs/design-specs/dependencies.md): security and upgrade tracks as ordinary contracts, SPLICE itself included.
- [Presentation deck](docs/design-specs/deck.md): the whole solution as Marp slides (`make deck` exports HTML;
  diagram sources live in `docs/design-specs/deck/diagrams/`, re-rendered with `make deck-diagrams`).

## What you get

| Component | Contents |
|---|---|
| Installer | The SPLICE plugin: only `plugin.json` and the `splice-init` skill, which installs SPLICE into a repository through a setup PR |
| Agent | `SPLICE Factory Assistant` (`.github/agents/splice-factory-assistant.agent.md`); every new chat starts with a readiness check |
| Role | **Delivery Lead**: a standard agent session that loads the `splice-delivery-lead` skill |
| Skills | Roles: `splice-factory-assistant`, `splice-delivery-lead`, `splice-delivery-workflow` (shared lifecycle). Contracts and specs: `splice-github-issues`, `splice-spec-authoring`. Setup: `splice-setup`. Code: `splice-cli` (all under `.github/skills/`) |
| `splice.py` | All SPLICE command-line code, in the `splice-cli` skill, Python standard library only: the lifecycle commands (`lead`, `assistant`, `status`) and their `delivery/` engine, CI scope and gate, the spec check, the cleanup sweep, the learnings digest, the one-time history repair, `doctor`, `setup`, `upgrade`, `install` and `github-setup`; every lane change goes through it |
| Reusable workflows | `.github/workflows/splice-*.yml` in this repository: the CI scope and gate, spec check, full-run selection, preview tags, promote, failure reports, learnings digest and dependency dashboard, each running `splice.py` at a release tag |
| In your repository | SPLICE's own files, byte for byte the pinned release's: the skills with the lifecycle engine (`.github/skills/splice-*`), the reusable workflows (`.github/workflows/splice-*.yml`), the agent, `.github/instructions/splice.instructions.md` and the contract form `.github/ISSUE_TEMPLATE/splice-contract.yml`; `.splice/config.json` with the pin (`spliceVersion`, `spliceCommit`); thin workflows calling the installed reusable ones locally (PR Merge with its stable gate, Preview Release, Check, Promote, Learnings Digest, Dependency Dashboard) beside your own jobs; research folder rules and PR template. Your `.github/copilot-instructions.md` is never touched |
| GitHub setup | Agent labels, a Project with six delivery lanes, a default-branch ruleset and Dependabot alerts |

The pinned installation also includes the shared `splice-exploration` skill and
`.github/extensions/splice-exploration/`. The canvas provider and renderer are the only SPLICE code
outside the CLI skill.

## How it's built

Before publication, run `python3 tools/github_text.py --repo agdelarue/splice` with authenticated `gh`.
This read-only scan shares the codebase trace guard's digests and checks all issue and pull request titles,
bodies, issue comments, reviews, review comments, release names and bodies, available content-edit revisions
and title-renaming events. JSON output contains only item identifiers and per-field counts, never matched words.
Exit status is 0 for a complete clean scan, 1 for findings, and 2 for an incomplete scan or API failure.
Deleted revisions are skipped; GitHub exposes no release edit-history connection. Remove flagged historical
revisions through GitHub's web UI, then rerun the scan: editing current text alone does not clear its history.
Git history and tags are not scanned.

Running a software factory with agents, at a high degree of automation and in parallel, takes more than a capable
model. It needs human control points, memory that outlives a chat, isolated workspaces, gates that cannot be
talked past, and clean-up of everything left behind. Nearly all of it already exists natively in the GitHub
Copilot harness and in GitHub. SPLICE assembles those capabilities and adds only a thin process layer.

### Native capability map

| Category | Responsibility | GitHub Copilot harness | GitHub |
|---|---|---|---|
| **Human control** | Conversation and intent | Chat with the SPLICE Factory Assistant agent | — |
| | Decisions and permissions | `hitl-` collaboration in the Lead chat. Cited Assistant clarifications stay Working; for your decision the Lead pauses, notifies the Assistant and asks you directly there. Only you answer permission prompts | Named account's issue comment for `human:` sign-off |
| | Start control | Your go in the Assistant chat, per issue | — |
| | Attention and steering | Notifications; any Lead chat can be opened, read and answered | — |
| **Memory and context** | Working memory | Sessions with history, compaction and resume | — |
| | Durable work memory | — | Issues: contract and checkpoint comments; commit statuses on PR heads |
| | Project knowledge | Custom instructions; skills loaded on demand | Product and spec documents versioned in the repository |
| | Focused context per task | Each Lead starts a fresh session from its issue link | — |
| **Planning** | Work contract | — | Issue forms |
| | Decomposition and ordering | — | Sub-issues and blocked-by dependencies |
| | Release scope | — | Milestones |
| **Orchestration and parallelism** | Delegation to owners | `create_session`: one visible chat per Lead | — |
| | Coordination | `send_message`, `get_session_context`, `list_sessions` | — |
| | Status and ownership | — | Project Status field; labels |
| | Serialized PR CI | Terminal runs the queue step locally with your `gh` | Draft PRs (no CI jobs); `ready_for_review` starts checks; commit statuses record the slot |
| **Isolation** | Source isolation | Per-session Git worktree | One branch per issue |
| | Execution safety | Tool permissions, approval prompts, sandboxing where available | Least-privilege workflow tokens |
| **Execution** | Making changes | Edit, search and terminal tools; GitHub MCP tools | `gh` CLI, REST and GraphQL APIs |
| **Agentic gates** (judgment) | Criterion evaluation | The Lead evaluates each criterion on the exact candidate | Evidence recorded on the issue |
| | Independent review | An `agentic:` criterion judged in a separate read-only context | Verdict recorded on the issue |
| | Human decision | Your answer directly to the Lead in its chat after it notifies the Assistant | Named account's own comment for sign-off |
| **Hard gates** (enforced) | Task proof | Terminal runs local tests and tools | — |
| | Automated checks | — | GitHub Actions on your runners; required `CI gate` check |
| | Merge protection | — | Ruleset: PR required, up-to-date branch, squash only, no force push |
| **Integration and release** | Change proposal | — | Pull requests with closing keywords (`Closes #N`) |
| | Merge | — | Squash merge |
| | Full validation | — | Workflows on push and an hourly tick; each green run tags a preview |
| | Release | — | Manually started promote workflow: tag and GitHub Release on a qualifying preview |
| | Failure handling | — | `workflow_run` trigger files a failure contract issue; Actions runners API tells an outage from a failure |
| | Dependency upkeep | — | Dependabot alerts; a report-only Renovate dashboard issue that also tracks SPLICE |
| **Lifecycle hygiene** | Knowing what is done | — | Issue state and Project lane |
| | Removing finished work | `rename_chat`, `archive_chat`: finished Lead chats land in Done | Remote branch deletion (worktrees removed locally by a Git hook) |
| **Limits** | Model and usage | Model selection; harness-enforced limits | Workflow timeouts and concurrency groups |
| **Distribution** | Packaging and updates | Agent plugins and marketplaces (the installer); project skills, agents and instructions loaded from the repository | Files committed in the repository; release tags; Renovate tracks the pin |

### Process layer

| Category | What SPLICE adds |
|---|---|
| **Human control** | Role skills (Assistant, Lead) a few lines long; a one-screen contract review card; recorded approval of each exact contract revision; explicit go per dispatch, pause on re-discussion, `shelve` before start; an Assistant that never waits on long tasks; intake classifies each request (decision, defect or new outcome) to pick its Kind. The Lead notifies the Assistant with only the issue and chat link, then asks you directly in its chat with real options and a recommendation |
| **Memory and context** | The contract with its typed Kind; decision records; versioned checkpoint records (approval, start, proof, pause, report, acceptance, learnings, usage, ack); `pause-unreported`/`completion-unreported` flags; SPLICE's own instructions file, read first by every role; chats hold timing and progress |
| **Planning** | `splice.py assistant validate`: structure, each Kind's required criterion, no workflow-owned or post-merge criteria; dependency and readiness checks |
| **Orchestration and parallelism** | `splice.py assistant dispatch` (reservation and one-time start token; each Lead binds its own worktree, so parallel starts never collide); an AI-credit Budget per contract, with budget pauses and usage records, and optional execution profiles (tier → model); the local queue step: one PR in CI, oldest first, failure fixes first, freeze on a broken default branch, rerun through runner outages |
| **Isolation** | Context proofs: the Assistant only in the primary checkout, a Lead only in its bound worktree; one owner per issue |
| **Agentic gates** | Acceptance criteria judged `hard:`, `agentic:` or `human:`; `splice.py lead proof` records criterion verdicts, each citing its Criterion text as subject |
| **Hard gates** | `queue` and `complete` refuse without current proof; a test plan of suites with `local`, `pr` and `full` stages selected by changed files (`splice.py plan`), whose local commands must pass for the exact head and base before `proof` and `queue`; premerge and merge in code; `pr-merge.yml` scope → suites → `CI gate`; ruleset setup |
| **Integration and release** | `preview-release.yml` with preview tags; `preview-release-manual-promote.yml`; `preview-release-check.yml` with its contract template; workflow identity that survives renames; optional dependency tracks |
| **Lifecycle hygiene** | `splice.py clean` guarded sweep, triggered by a per-clone `post-checkout` hook that `doctor` writes and that runs the primary checkout's SPLICE; CLI-driven chat names; three-step closure (`close`, `DONE #N`, message) then `archive_chat`; closure learnings and a daily Learnings Digest workflow; duplicates closed as not delivered |
| **Distribution** | An installer plugin (`/splice-init`); SPLICE installed in each repository and pinned to one release with its commit; `splice.py setup`, `upgrade`, `github-setup` and `doctor`; byte-for-byte checks of SPLICE's files in doctor and CI; upgrades as contracts that run alone; reusable workflows installed and called locally |

### Design choices

- **You decide what starts.** Approval says the contract is right; your go says spend agent time on it now. Keeping
  them apart lets you approve a backlog without launching it, and makes parallel Leads a choice, not a side effect.
  One reply may approve specified edits and give explicit go for a reviewed, unstarted contract: the Assistant
  verifies only those edits, validates and records both decisions on the amended revision, then shows the updated
  card as a receipt and dispatches when eligible without asking again. Approval alone grants no go; holds still apply.
  Questions are answered, never acted on.
- **Visible sessions, not hidden sub-agents.** Leads stay Working for cited Assistant clarifications. When only
  you can decide, they pause, notify the Assistant and ask you directly in their own visible chats. The Assistant
  uses no sub-agents, so it never stops listening to you while background work runs. Bigger exploratory work
  becomes an issue for a Lead. Questions and permission prompts are never answered automatically.
- **Commands, not procedures.** Agents and skills are a few lines each; the lifecycle CLIs carry the rules.
  Every mutating command proves its context, re-reads the exact contract revision and observed state, writes an
  idempotent record before side effects and verifies the readback. An agent cannot skip a step it is not allowed
  to run.
- **The queue is code, run locally.** Everything inside Merging runs as one step inside every mutating CLI command,
  with your `gh`, one step at a time per repository under a lease held on GitHub, so Leads on several machines never
  interleave. No workflow, daemon or extra token runs it, and no Lead ever holds the line.
- **The Lead is a role, not an agent.** Native session creation cannot select a custom agent, so a Delivery
  Lead is a standard agent session whose launch prompt loads the `splice-delivery-lead` skill. There is deliberately
  no Delivery Lead agent: one definition, no picker entry that could drift from it.
- **Installed in the repository, one SPLICE per repository.** SPLICE's files are committed in each repository,
  byte for byte the release its configuration pins (version and commit), so every checkout, teammate and Copilot host
  gets the same agent, skills and code with no plugin to sync and no download at run time. Every local command runs
  the default branch's pin: an older checkout is told to pull, and an upgrade Lead's newer worktree runs the default
  branch's copy. SPLICE's reusable workflows are installed too, and the repository's workflows call them locally, so
  GitHub Actions runs the SPLICE of each commit and nothing needs SPLICE's repository except installing and
  upgrading. An upgrade is an ordinary Lead delivery that runs alone: one PR moving the files, reusable workflows
  included, and the pin. For a release you name, one informed reply can approve and authorize starting the exact
  upgrade when idle. Completion safely fast-forwards a clean primary checkout, or preserves unsafe work with recovery
  guidance, and hands over to the actual new Factory Assistant. Held ordinary work needs your fresh go there; see
  [Installation](docs/design-specs/installation.md#upgrading-splice).
- **A core you take as a dependency, a project layer you grow.** The repository never edits SPLICE core (the
  `splice-*` skills and agent, `splice.py`, the reusable workflows, SPLICE's instructions file); doctor and CI refuse
  any edit to its files. Learnings
  improve the project layer instead: its own skills, instructions, tools and tests. So a SPLICE upgrade never has
  local changes to merge: it is one whole release, chosen from the dependency dashboard like any other.
- **Consistency, not a sandbox.** The CLIs enforce the process for agents that use them; one GitHub account and a
  full checkout still expose raw tools. Real enforcement of integration comes from GitHub (required checks,
  rulesets) and native permissions, not from tool-call hooks that only look like enforcement.

## Limits

- Unattended or scheduled launching of Leads, and automatic ownership recovery.
- Project-specific test environments. If your repository needs per-issue disposable services, give Leads a
  repository command for them; the process expects them to be isolated per issue.
- Model, token or credit accounting beyond what the harness exposes.
- A server-side queue. Queue progress depends on an authorized mutating command, including a Lead's `watch`; with no
  command running, queued work waits. GitHub's merge queue is server-side but only available for public
  organization repositories and private ones on GitHub Enterprise Cloud; handing the lane to it where available is
  tracked in [#1](https://github.com/agdelarue/splice/issues/1).

## Developing SPLICE

Report bugs, request features or discuss a contribution in
[GitHub issues](https://github.com/agdelarue/splice/issues). Contributions are welcome: use the layout and checks
below, and follow the [delivery process](docs/design-specs/process.md). Pull requests from outside contributors are adopted on
a Delivery Lead's branch and proven through the same queue.

SPLICE is delivered by SPLICE, installed in itself like any repository: the root `.github/skills/splice-*`, agent,
canvas extension, instructions and contract form are `kit/.github/` at the release `.splice/config.json` pins, and run its factory.
The product under development lives apart, and each PR's code is proven by the `check` suite and, for engine changes,
the `canary` jobs that run the PR's own `kit/` scope, spec check and gate
([SPLICE's own repository](docs/product-specs/factory/ci-and-releases.md#splices-own-repository)).

```text
kit/.github/                 # the product: exactly what a release installs into a repository's .github/
  extensions/splice-exploration/ # workspace canvas provider and renderer
  skills/splice-*/           #   the skills; splice-cli/scripts/ holds the engine, splice-cli/version.json the release,
                             #   splice-cli/templates/ the project-owned files setup seeds (thin workflows, indexes, ...)
  workflows/splice-*.yml     #   SPLICE's reusable workflows, installed and called locally by each repository
  agents/, instructions/, ISSUE_TEMPLATE/
installer/                   # the plugin: plugin.json and the splice-init skill, nothing else
.github/plugin/marketplace.json   # points to ./installer
.github/skills/, .github/agents/, .github/instructions/, .splice/   # SPLICE installed in itself, at its pin
docs/, research/, tests/
```

The canvas tests use Node.js, Chrome or Chromium and a matching ChromeDriver on `PATH`. They run
headlessly in disposable profiles. The test adapter supplies only the chat SDK callbacks; an actual
installed chat launch is a separate check.

```bash
make check     # ruff lint and format check, actionlint, pytest, and SPLICE's own spec check
```

A Copilot session at the repository root loads the root SPLICE (the factory), never `kit/`: hosts discover project
skills and agents only in the root `.github/`. A release is a promoted preview: bump the version files
(`kit/.github/skills/splice-cli/version.json`, `installer/plugin.json` and both versions in
`.github/plugin/marketplace.json`) in a PR, let a full run tag a preview of the merged commit, then promote it
(`preview-release-manual-promote.yml`); moving the factory to it is an upgrade contract
([Publishing SPLICE](docs/design-specs/publishing.md)). Tests also guard manifest validity, skill references, link integrity and
the absence of forbidden identifiers.

`/splice-init` and upgrades fetch SPLICE's releases by their `v*` tags, so those must never move. SPLICE's public repository
has immutable releases and both rulesets enabled: `splice default branch` protects integration, and
`splice release tags` prevents updates or deletion of `v*` tags while allowing creation for previews and promote.
In a fork you publish SPLICE from, `splice.py github-setup ruleset --apply` sets up these protections;
doctor's `release-tags` check verifies tag protection and immutable releases
([Protected release tags](docs/product-specs/factory/ci-and-releases.md#protected-release-tags)).

## License

[MIT](LICENSE)

# Operation and caller map

At `e55c76e`. Code paths below relative to `kit/.github/skills/splice-cli/scripts/delivery/`.
[sites.csv](sites.csv) indexes 649 potential calls by module, line, enclosing function, adapter
operation and first source operand. [guidance.csv](guidance.csv) indexes 534 source markers including
workflow jobs, `uses`, shell, installer, templates and skill instructions. These are navigation indexes,
not runtime counts: nested functions can appear twice, method names collide, dynamic shell and
third-party action internals are opaque. Use the source line for the complete argument list.
[patterns.csv](patterns.csv) reconciles observations by normalized operation; [timing.csv](timing.csv)
splits by era. Missing entries below have **no separately timed observation**, not zero duration.

## Shared execution

`../splice.py:COMMANDS` has 17 roots. Help/parser/platform errors can return before an action.
`release.dispatch` checks local `origin/<default>` config via `git show`, not a fresh server request;
install, CI and already handed-off paths differ. Older refuses except upgrade completion, ahead/moving
pin re-execs extracted default engine. No skipping pin validation for speed.

`assistant_cli.main`, `lead_cli.main`, `status_cli.main` build settings and context; Assistant needs
primary checkout, Lead registered linked worktree/branch/config, assignment and private binding.
`lifecycle.execute` reduces private state, allows degraded public inspection for reads, not writes.
`observe` joins issue (body, status field, blockers, children, milestone, labels), trusted comments,
open PRs and, where relevant, head statuses/runs and merged PR. `derive` computes phase, flags,
consistency and allowed commands. Never infer ownership or success from a label.

**Mutation prefix M** (`queue_step.run_command:853`): reduce, prove context, observe bound Lead
except start, run one queue step **before** the action, then execute and attach step result. Context
failure can avoid the step; later refusals still pay for it. Unavailable step doesn't veto independent
action. **Read R**: status, validate, card skip M; watch owns its loop. Complete-upgrade bypasses M.
**Write W** (`lifecycle._transition`, `run_steps`): validate current authority and subject, checkpoint,
ordered effects with skip/readback, reobserve. Exit 2 refusal is not a retry instruction; 3 means
partial/unavailable, inspect remaining effects and reconcile same operation. Filing after creation
uses intake. `reread` where selected polls every 2 s up to 60 s (not a hard wall-clock bound).
Public text checks precede publication. Private routes and model verification are not public evidence.

## Role paths (parser order grouped by purpose)

| Owner and command | Work beyond shared path; verification and recovery |
|---|---|
| Either `status --role`, `assistant status`, `lead status` R | Observe and derive; scan unboarded contracts; offline runner check during CI. Lead computes local plan, proof template, spend and queued branch/PR; closure may inspect Project field types. Check flags and current allowed actions. |
| Assistant `file`, `intake` M | Title/body, validation, open-body duplicate check, create issue if needed, add Project item, Draft readback/card. Recover by returned number; never duplicate or reset a lane. Intake unseen separately. |
| `card`, `validate` R | Filed revision and sourced facts vs current/candidate body, Kind, tier and requirement checks on base. Neither grants approval. |
| `approve`, `authorize` M/W | Draft → Approved with revision, authority, labels and lane; distinct sourced upgrade go for exact approved target when idle, no reservation. Reject stale digest, grouping parent or missing source. |
| `dispatch` M/W twice | Check go, blockers, idle window, profile and exact current model; reserve assignment/token and taken label. Native chat/worktree creation between calls. Record returned route; supersede only an unstarted reservation. Check acknowledgment, not just creation. |
| `amend`, `shelve` M/W | Draft or settled Input needed: replace approved body by digest, record affected evidence; preserve old proof history. Shelve eligible Approved or settled Input needed → Draft, revoke approval/labels/reservation; refuse active owner/slot. |
| `ack`, `close-parent` M/W | Missing completion report only, or verify all children completed before parent closure. Verify final state and archive route. Neither separately observed. |
| `learning-outcome`, `learnings-review` M/W | Link reported/rejected outcome or per-entry publication verdict to source record. No blanket permission. Neither separately observed. |
| `complete-upgrade` | Outgoing Assistant checks accepted target and handoff, advances primary checkout if safe, reports untouched recovery or successor prompt. No queue or new old-engine checkpoint. |
| Lead `start` M/W | Token, effective model, reservation, clean linked tree, remote/base/ancestry and owner checks; bind locally, acknowledge, Working and chat rename. |
| `proof` M/W | Verify exact revision, own base/tip/diff, plan results, requirements/reviews, public evidence, budget and kit equality. Upgrade also verifies fetched release install. Record proof; edits stale it. |
| `queue` M/W | Recheck proof including transported diff, gates and budget, body/template and sole closing issue, branch PR candidates. Draft reused PR if necessary, push with upstream and hook, confirm remote head, create/read draft, checkpoint, stamp, lane Merging, queue label and final observation. See `lifecycle:3157–3235`. |
| `watch` | Own loop below. Success may mean release, freeze, runner wait or Done. Inspect final action and step separately. |
| `pause`, `report`, `answer`, `resume` M/W | Working → Input needed or request slot release first; send route-only notification, attest it then open form. Record sourced summary and any amendment before exact-revision resume. Check named account's own comment for human gate. Repeats don't grant new authority. |
| `complete`, `close` M/W | Decision-only proof plus accepted record, no PR, Done. After completion by either path verify learnings, usage, Project mirror, report and closure flags, rename, send, Assistant archives. Partial mirror is not proof of all fields. |

## Queue internals and measurements

`queue_step.local_step` checks registration and viewer; private lease ID, `github_lease` reads ref and
commit if present. Absent/expired: main, tree, commit creation, node lookup if cold, atomic updateRefs
with expected old object, reread; uncertain swap gets confirmation by unique holder. Renew each third
of lease life, release by conditional delete and read. Contention polls 5 s with 120 s acquisition
deadline. A lost write response isn't proof of loss. Compare [#44](../2026-12-08-lifecycle-command-latency/README.md)
(0.29 stale self-read, not evidence of live cause) and [#249](../2026-12-17-queue-lease-creation-failures/README.md)
(0/10 completed creation cycles failed; historical cause unresolved). No live lease experiments here.

`QueueStep.step:611` fetches default, reads main, failure issues, open PRs and Merging items. Recover
missing PRs/incomplete releases. Revoke invalid stamps, unreserve extras, release requested pauses,
changed revisions or unauthorized heads. Preserve mid-submission. Reconcile holder and cancel foreign
runs; wait for cancellation. Freeze except eligible fixes; promote oldest eligible after verified
fetch/update, stamp/status and draft readback. Holder checks exact workflow/head/base, jobs and runners;
outage reports notification and retains slot, reruns on recovery. Premerge rechecks gate, proof, pin,
fresh main and identity, merges expected head, verifies merged tree/parents, acceptance, issue closure,
lane and slot cleanup. Failures release for rework; next step reconciles partial effects. `watch`
reobserves after steps, polls exact run every 30 s up to 300 s between steps (one sleep without run),
stops on nonretryable failure or three consecutive unavailable steps. A freeze or offline runner isn't
permission to bypass the gate.

`github.GhClient.api`: one `gh api --include` process per attempt, 30 s timeout, rate-limit waits
and retries, reject partial GraphQL even on HTTP success. REST paging plus GraphQL cursors (50 open
PRs/page, 100 lane items/page); truncated issue connections refuse. `active_runs` scans five statuses
per invocation. `branch_pulls` lists all states by owner/head then reads each PR. Project mirror reads
item and schema then mutates per field. `GitRepo` covers worktrees/config, status, refs, fetch/push,
merge-base/tree, parents, file reads and diff digest. `common.Gh` for CI/maintenance instead checks
publication and runs a 60 s API subprocess or 120 s download; don't project lifecycle retries onto it.

**Paired offline controls** ([fixture.csv](fixture.csv)): five new fake worlds per condition, real
engine, temporary private state, in-memory Git/GitHub, fixture lock not live lease. Profiled method
entries include nested fake calls, not HTTP counts or subprocesses. Real CPU wall time includes
instrumentation, not startup. No inference that the difference to production is entirely network.

| Action, no extra issues | GitHub / Git entries | median ms |
|---|---:|---:|
| start through role / action alone |31 / 26 vs 21 / 15|3.962 vs 3.404|
| idle step |8 / 1|0.148|
| proof |23 / 47|4.371|
| queue |38 / 42|4.184|
| promote / finalize with completed CI |22 / 4 vs 45 / 25|1.804 vs 4.762|
| close |31 / 27|8.007|

Idle trace has two `active_runs`, two `open_pulls`, main, failure list, lane and freeze.
That implies **at least 16 request launches** on the simple successful real path before lease,
context and fetch (ten status pages plus six other reads). Even at 62.5 ms per serial request that
alone consumes one second. Action-only isn't safe production behavior: it omits reconciliation.

Lead Working status with 0/10/100 extra valid contracts: 6/16/106 GitHub entries, 18 Git entries,
median 1.563/5.033/37.315 ms. With noncontracts: 1.508/1.567/2.094 ms. `unboarded_contracts:4488`
reads every valid candidate's full issue after listing open bodies. At 100 extras that's 100 incremental
serial lookups; even 10 ms each exhausts the target. Start stayed at 31 GitHub entries. These sizes
bracket a 100-item page, not a claim about normal backlog. No measured remote speedup.

## Other roots, workflow callers and host work

| Owner / surface | Reads, changes, check and failure boundary |
|---|---|
| Assistant and human `preferences` (inspect, models, budgets), config skill | Load effective private/shared values, discover exact active-host IDs, preview one group, confirm digest and reverify before private write. Shared defaults via contract only. No model inventory in report. |
| Installer, upgrade Lead `install`, `setup`, `upgrade` | Tag lookup/clone and commit verification; preview files, workflow rewrites, config, plan, docs, history identity and Project fields. Check/preview vs confirmed apply; verify target bytes, fields, repeat preview. Stop stale/incompatible; recover partial additions. Rollback same path. |
| Assistant `doctor`, `github-setup` labels/project/ruleset/alerts | Check config/pin, hook (doctor writes it), jobs, labels, board, usage, protection, dependency readiness, missing intake. Setup helpers use `gh`/GraphQL; preview, authorize, apply and check actual state. Only project helper seen locally; don't infer shared write from preview. |
| Lead `plan` including propose, `specs` | Git diff/base/selector and project commands vs workflow-derived proposal; schema, index, markers, base and contract checks. Run selected shell/test commands; no CI substitution. |
| Hook/operator `clean` | Worktrees, branch bindings, processes, protected patterns, issues, merged ancestry and closure; preview then eligible cleanup command, remove tree/branch and expire routes. Keep on failure. |
| Assistant `repair`, `usage` | Paginate public history; repair previews dispositions and protected spans, human-approved exact digest, idle lease, journal, current-text edits/readback only. Usage scans all comments even with since filter, emits CSV, no private reads. |
| Scheduled `dependencies`, `learnings` | Renovate lookup → dashboard, compare holds/current issues, file or update Draft, propose later changes; closure records → review/withhold, update digest then label collected. Verify issue and collection state. No isolated local samples. |
| PR/full `ci scope`, `kit-check`, `aggregate` | Event, branch, diff, pin, selected suites, jobs and results → outputs, annotations, gate. Checkout, setup-uv, project check, specs; canaries run kit on selected changes. Never infer gate from draft skip. |
| Preview `ci full-candidate`, `preview-tag`, `full-failure`, `failure-ready` | Select current full subject, inspect runs/jobs/artifacts and failures, cancel superseded work as applicable, tag validated SHA and read back; failure contract/comment and readiness, freeze/recovery. |
| Release `ci release-ready`, `promote-candidate`, `promote` | Successful workflow notification, authorized comment or manual selection, verify latest eligible tag/run and exact commit, generate notes and release, check publication. No isolated timings for any CI action; see workflow envelopes. |

The above accounts for 17 roots including `assistant`, `lead`, `status`, `github-setup` and `ci`;
15 Assistant, 11 Lead, four setup and ten CI actions. `preferences` groups are optional. Labels,
rulesets, alerts, cold lifecycle commands and CI paths without direct samples remain static, not fast.
See `assistant_cli:19`, `lead_cli:21`, `github_setup:951`, `ci:1551`, `preferences:278`.

Outside commands: `splice-init` handles install discovery and setup PR. Factory Assistant agent starts
with doctor; `splice-factory-assistant/references/dispatch.md` Each turn checks assigned flags, external
human comments, digest and uncollected learnings, runner incidents, dependency alerts and upgrade windows.
`dependencies.md` includes paginated alerts and KEV comparison; no branch from lookup. Observed command
strings mention alerts 182 times, digest 104 and runner failures 111, including combined probes; not
proof of turn compliance. `splice-github-issues` covers origin, issue search/view, hierarchy and blocker
APIs, duplicate/unplanned closure, milestone and board removal. Kit dispatch adds exact milestone check,
conditional edit and verification. Assistant records authority before native creation, relays and archives.
`splice-cli`, `splice-delivery-workflow`, `splice-delivery-lead` and `splice-spec-authoring` cover role
context, skill reloads, proof, direct-human forms and review. `splice-setup`, `splice-upgrade`,
`splice-config`, `splice-preferences` own setup, migrations and choice discovery. Native reads/search,
edits, review, messaging, rename and archive, `gh` outside the engine, Git inspection, commits,
dependency/bootstrap, lint and shell pipelines are separate tool spans, not free CLI internals.

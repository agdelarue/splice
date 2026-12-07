# Delivery spec migration map (final)

This version supersedes [Delivery spec migration map (revised)](../2026-12-07-delivery-spec-migration-revised/README.md),
which superseded [Delivery spec migration map](../2026-12-07-delivery-spec-migration/README.md): every disposition,
section rows included, names concrete SPLICE requirement IDs, and decided changes are recorded as such. The earlier
folders are kept unchanged, as research folders are never edited.

Every delivery requirement and normative section of the source project's delivery-engineering specs, mapped to
the SPLICE requirement IDs that now own it, or to its disposition: `dropped` (with the reason) or `stays in the
source project` (project-specific). Source documents: agentic-delivery.md, agentic-delivery-steering-loop.md,
delivery-lifecycle.md, ci-queue.md, ci-validation.md and dependency-upkeep.md. IDs that the source only cites as
examples or cross-references to other documents (`DE-X-1`, `DE-AGENT-14`, `DE-PAR-5`) are not requirements of these
documents and are not mapped.

The SPLICE specs are authoritative ([Documentation](../../docs/README.md)); this map is a dated record for
verifying that nothing was lost, never authority.

## Contracts, gates, budgets and specs

| Source ID or section | Source document | SPLICE ID(s) or disposition |
|---|---|---|
| Human Acceptance Gates (feature intro) | agentic-delivery.md | GATE-JUDGE-1, GATE-HUMAN-1, GATE-HUMAN-8, GATE-HUMAN-9 |
| DE-HUMAN-1 | agentic-delivery.md | CONTRACT-KIND-2 |
| DE-HUMAN-2 | agentic-delivery.md | GATE-HUMAN-1, GATE-HUMAN-2, GATE-HUMAN-3 (SPLICE returns `human_review` with the next `pause --review` command rather than refusing the proof) |
| DE-HUMAN-3 | agentic-delivery.md | GATE-HUMAN-4, GATE-HUMAN-5, GATE-HUMAN-6, GATE-HUMAN-7 (generalized: the evidence is @login's own issue comment newer than the review pause on the current revision, not an answer checkpoint) |
| 1. Operating Model | agentic-delivery.md | GATE-GO-1, GATE-HUMAN-9, CONTRACT-CHANGE-1, CONTRACT-CHANGE-2, GATE-JUDGE-3; ASSIST-ROLE-1, ASSIST-INTAKE-1, ASSIST-CONTRACT-1, ASSIST-DISPATCH-1 (Assistant authority, intake and dispatch); LEAD-ROLE-1, LEAD-ROLE-2 (Lead authority); LIFE-LANE-1, LIFE-LANE-2, CI-LANE-4, CI-LANE-8, LIFE-CLOSE-1 (queue step, lanes and evidence-only completion); dropped: dispatch-prompt wording, Agent Host/native-session plumbing and the source project's disposable per-Lead test stack (SPLICE leaves test environments to the project's cleanup command) |
| 1. Operating Model / Planning And Release Grouping | agentic-delivery.md | ASSIST-PLAN-1, ASSIST-PLAN-2, ASSIST-PLAN-3, LIFE-PARENT-1, LIFE-PARENT-2, LIFE-PARENT-3, LIFE-PARENT-4, LIFE-DISPATCH-2; decided change: only open blockers refuse dispatch; a prerequisite closed as not planned or duplicate no longer blocks (LIFE-DISPATCH-2); parent final-verification assignments: dropped: no Lead verifies a parent's own criteria; a parent closes on its sub-issues' completion alone (LIFE-PARENT-2); combined-gate reuse: dropped: every sub-issue passes its own CI gate and no gate result is reused for a sibling or the parent |
| 2. GitHub Work Contract | agentic-delivery.md | CONTRACT-FORM-1, CONTRACT-FORM-4, CONTRACT-FORM-5, CONTRACT-FORM-6, CONTRACT-FORM-9, CONTRACT-BOUND-1, CONTRACT-BOUND-3, CONTRACT-APPROVE-1; LIFE-LANE-1, LIFE-LANE-2 (Ready and Not ready); LIFE-DISPATCH-2; decided change: only open blockers refuse dispatch; a prerequisite closed as not planned or duplicate no longer blocks (LIFE-DISPATCH-2) |
| 2. GitHub Work Contract / Scheduling Selected Work | agentic-delivery.md | GATE-GO-1, GATE-GO-2, GATE-GO-3, GATE-GO-4, GATE-GO-5; LIFE-DISPATCH-2 (an open prerequisite blocks dispatch), LIFE-START-1, LIFE-START-2 (each Lead in its own fresh worktree, so independent issues run in parallel); dropped: "do everything Ready" capacity rules (SPLICE proposes eligible issues for the human's go per issue, GATE-GO-1) |
| Boundaries Carry Every Limit (feature intro) | agentic-delivery.md | CONTRACT-BOUND-1 |
| DE-BOUND-1 | agentic-delivery.md | CONTRACT-FORM-1, CONTRACT-BOUND-1 (SPLICE refuses an Escalation section instead of ignoring it; Boundaries carry the escalation rule) |
| Typed contract classification (feature intro) | agentic-delivery.md | CONTRACT-FORM-1, CONTRACT-KIND-1, CONTRACT-KIND-2 |
| DE-CONTRACT-1 | agentic-delivery.md | CONTRACT-KIND-1 |
| DE-CONTRACT-2 | agentic-delivery.md | CONTRACT-FORM-1, CONTRACT-FORM-3 |
| DE-CONTRACT-3 | agentic-delivery.md | CONTRACT-KIND-2 |
| DE-CONTRACT-4 | agentic-delivery.md | CONTRACT-CHANGE-1, CONTRACT-CHANGE-2 |
| DE-CONTRACT-5 | agentic-delivery.md | CONTRACT-CHANGE-3 |
| DE-CONTRACT-6 | agentic-delivery.md | CONTRACT-KIND-3 |
| DE-CONTRACT-7 | agentic-delivery.md | CONTRACT-CHANGE-7, CONTRACT-CHANGE-8 |
| DE-CONTRACT-8 | agentic-delivery.md | CONTRACT-DEFECT-1, CONTRACT-DEFECT-2 (decided change: the Assistant amends the contract to cover the spec fix in the same PR; a `hitl-decide` first only when the fix needs an undecided product decision) |
| DE-CONTRACT-9 | agentic-delivery.md | CONTRACT-CHANGE-6 |
| DE-CONTRACT-10 | agentic-delivery.md | CONTRACT-APPROVE-6 |
| DE-CONTRACT-11 | agentic-delivery.md | CONTRACT-CHANGE-6, SPEC-ADOPT-3 (decided change: SPLICE widens what a no-requirement `afk-deliver` may change in a spec from headings and `Status:` lines to also added frontmatter, so it can convert a legacy spec to the schema without new tests, and additionally fails it for any changed spec-marked test) |
| Research And Decision Records (feature intro) | agentic-delivery.md | GATE-DECIDE-3, SPEC-RES-4, SPEC-RES-5 |
| DE-RES-1 | agentic-delivery.md | CONTRACT-CHANGE-4 |
| DE-RES-2 | agentic-delivery.md | SPEC-RES-1, SPEC-RES-2 |
| DE-RES-3 | agentic-delivery.md | GATE-DECIDE-1, GATE-DECIDE-2 |
| DE-RES-4 | agentic-delivery.md | CONTRACT-APPROVE-2 |
| DE-RES-5 | agentic-delivery.md | SPEC-RES-3 |
| Spec Test Markers (feature intro) | agentic-delivery.md | SPEC-MARK-1 |
| DE-MARK-1 | agentic-delivery.md | SPEC-MARK-1, CHECK-MARK-2 (a `[spec:ID]` inside a regular-expression literal is never read; the titles after one are), CHECK-MARK-3 |
| DE-MARK-2 | agentic-delivery.md | SPEC-MARK-2 |
| DE-MARK-3 | agentic-delivery.md | SPEC-MARK-3 |
| 3. Delivery Evaluation Gates | agentic-delivery.md | GATE-JUDGE-1, GATE-JUDGE-3, GATE-JUDGE-4, CONTRACT-FORM-7, CONTRACT-FORM-8; LIFE-PROOF-1, LIFE-PROOF-2, REC-PROOF-2, CONTRACT-APPROVE-7 (proof bound to the exact candidate and contract revision, stale proof refused, rework re-proves affected criteria); LEAD-ORACLE-1 (no weakening a test, oracle or pass bar mid-attempt and benefiting from it in the same attempt); dropped: the per-work-kind gate example table (examples, not a rule) |
| 3. Delivery Evaluation Gates / Validation Ownership And Timing | agentic-delivery.md | PLAN-SELECT-1, PLAN-SELECT-4, PLAN-LOCAL-1, PLAN-LOCAL-2, LIFE-STATUS-3 (local proof commands selected by the diff and required before proof); CI-GATE-1, CI-GATE-2, CI-GATE-3, CI-LANE-4, CI-FULL-1, CI-FULL-2, CI-FULL-3, CI-BLESS-1, CI-BLESS-2 (fast-gate suite selection, aggregate gate, completion on merge, scheduled full runs, previews and bless); stays in the source project: its integration, image, browser and scale suite names |
| DE-EXEC-1 | agentic-delivery.md | CONTRACT-TIER-1 |
| DE-EXEC-2 | agentic-delivery.md | CONTRACT-TIER-2 |
| DE-EXEC-3 | agentic-delivery.md | BUDGET-PROFILE-2, BUDGET-PROFILE-3 |
| DE-EXEC-4 | agentic-delivery.md | CONTRACT-BOUND-3 |
| DE-EXEC-5 | agentic-delivery.md | BUDGET-SPEND-5, BUDGET-PAUSE-1 |
| DE-EXEC-6 | agentic-delivery.md | BUDGET-PAUSE-3 (generalized: the Assistant decides only under an explicit delegation covering budgets, not an autopilot mode) |
| DE-EXEC-7 | agentic-delivery.md | BUDGET-USAGE-1 |
| DE-EXEC-8 | agentic-delivery.md | BUDGET-PAUSE-3 |
| DE-EXEC-9 | agentic-delivery.md | BUDGET-USAGE-4, BUDGET-SPEND-2 |
| DE-EXEC-10 | agentic-delivery.md | BUDGET-USAGE-6, BUDGET-USAGE-7 |
| DE-EXEC-11 | agentic-delivery.md | BUDGET-EXPORT-1 (run by the Factory Assistant; SPLICE has no human entry point) |
| DE-EXEC-12 | agentic-delivery.md | dropped: SPLICE never had a Native execution policy section; the contract form refuses any section outside its six (CONTRACT-FORM-1) |
| DE-EXEC-13 | agentic-delivery.md | CONTRACT-FORM-2 |
| DE-EXEC-14 | agentic-delivery.md | LEAD-HITL-1, LEAD-HITL-2, LEAD-HITL-3, LEAD-HITL-4, LEAD-HITL-5, LEAD-HITL-6, LEAD-EDGE-1 (with CONTRACT-BOUND-2) |
| DE-EXEC-15 | agentic-delivery.md | LEAD-EDGE-1 (`afk-` Leads pause only for budget, tooling, a boundary conflict or a spec defect), GATE-HUMAN-8 for human criteria |
| Contract execution profile (feature intro) | agentic-delivery.md | CONTRACT-TIER-3, BUDGET-PROFILE-1, CONTRACT-FORM-2; stays in the source project: its concrete model names per tier |
| 6. Native Controls And Budgets | agentic-delivery.md | BUDGET-SPEND-2, BUDGET-SPEND-6, BUDGET-USAGE-4, BUDGET-PAUSE-3, CONTRACT-BOUND-3; dropped: sandbox, container, worktree-permission and native credit-cap controls (SPLICE is not a sandbox and adds no limit besides the Budget), autopilot rules, launch-time limit attestation and test-execution deadlines (project CI concerns) |
| 7. Human Attention And Rework | agentic-delivery.md | GATE-DELEG-1, GATE-DELEG-2, GATE-DELEG-3, BUDGET-SPEND-3, BUDGET-USAGE-5; LIFE-PAUSE-1, LIFE-PAUSE-5, CONTRACT-APPROVE-7, LIFE-PAUSE-2, CI-LANE-5 (pause, resume, amendment, release-then-pause and same-issue rework); ASSIST-INTAKE-2 (rework stays on its issue); LEAD-PERSIST-6 (failed-attempt counting excludes pending questions) |
| 7. Human Attention And Rework / Same-Issue Review Rework | agentic-delivery.md | BUDGET-SPEND-3 (reopening never resets spend), BUDGET-USAGE-5; CI-LANE-5, LIFE-PROOF-3 (rework on the same issue, branch and pull request) |
| 9. Knowledge And Change Authority | agentic-delivery.md | BUDGET-PROFILE-5; LEARN-ENTRY-1, LEARN-ENTRY-2, LEARN-DIGEST-1, LEARN-DIGEST-3 (closure learnings and the daily digest); ASSIST-TRIAGE-1, ASSIST-TRIAGE-2, LEARN-TRIAGE-1 (triage with the human and the SPLICE core barrier); dropped: retired persona-file housekeeping (source-project migration) |
| 10. Verification Obligations | agentic-delivery.md | dropped: a verification checklist for the source project's own adoption; SPLICE proves each requirement with spec-marked tests (SPEC-CONF-1) |
| Resource Accounting (feature intro) | agentic-delivery-steering-loop.md | BUDGET-USAGE-6 |
| ADS-7 | agentic-delivery-steering-loop.md | BUDGET-SPEND-6 |
| 5. Evidence And Resource Semantics (feature intro) | agentic-delivery-steering-loop.md | BUDGET-USAGE-2, BUDGET-USAGE-6; dropped: observed-versus-declared tool permission reporting (SPLICE has no work view) |
| ADS-15 | agentic-delivery-steering-loop.md | BUDGET-USAGE-2 |
| ADS-16 | agentic-delivery-steering-loop.md | BUDGET-USAGE-3 |
| ADS-17 | agentic-delivery-steering-loop.md | BUDGET-USAGE-4 |
| ADS-18 | agentic-delivery-steering-loop.md | BUDGET-COUNT-1 (BUDGET-SPEND-3 adds earlier Lead sessions' spend to the current session's, counting each earlier session once, at the most its budget pauses and usage record show, never their sum) |
| ADS-19 | agentic-delivery-steering-loop.md | GATE-JUDGE-3, LIFE-PROOF-2, REC-PROOF-2 (proof bound to the current revision and head, stale proof refused) |
| ADS-20 | agentic-delivery-steering-loop.md | LIFE-PROOF-2, REC-PROOF-2, REC-FORMAT-2 (each proof record keeps the contract revision and the head and own diff its verdicts proved; later edits make it stale rather than inherit it) |
| ADS-21 | agentic-delivery-steering-loop.md | dropped: SPLICE has no work view that could rank or score deliveries; usage export is descriptive (BUDGET-EXPORT-1) |
| ADS-22 | agentic-delivery-steering-loop.md | LEARN-TRIAGE-1 (proposed fixes cite their evidence and uncertainty), LEARN-ENTRY-2 (each learning carries its evidence), LEARN-DIGEST-3, ASSIST-TRIAGE-1 (fixes become contracts only when the human chooses them) |
| Completion And Rework Resource Reporting (feature intro) | agentic-delivery-steering-loop.md | BUDGET-USAGE-5, BUDGET-USAGE-6 |
| ADS-11 | agentic-delivery-steering-loop.md | BUDGET-USAGE-5 |
| ADS-12 | agentic-delivery-steering-loop.md | BUDGET-USAGE-6 |

## Lifecycle, CI, Assistant, Lead, dependencies and learnings

| Source ID or section | Source document | SPLICE ID(s) or disposition |
|---|---|---|
| DE-LC-1 | delivery-lifecycle.md | CONTRACT-CHANGE-1 |
| DE-LC-2 | delivery-lifecycle.md | CONTRACT-APPROVE-6 |
| DE-LC-3 | delivery-lifecycle.md | CONTRACT-CHANGE-7 |
| DE-FLOW-1 | delivery-lifecycle.md | CONTRACT-FORM-9, ASSIST-CONTRACT-1 |
| DE-FLOW-2 | delivery-lifecycle.md | CONTRACT-APPROVE-1 (approve re-runs every validation check) |
| DE-FLOW-3 | delivery-lifecycle.md | LIFE-DISPATCH-1, LIFE-DISPATCH-2 |
| DE-FLOW-4 | delivery-lifecycle.md | LIFE-START-1 |
| DE-FLOW-5 | delivery-lifecycle.md | LIFE-START-3, LIFE-DISPATCH-3 |
| DE-FLOW-6 | delivery-lifecycle.md | BUDGET-PROFILE-3 |
| DE-FLOW-7 | delivery-lifecycle.md | LIFE-PAUSE-4 |
| DE-FLOW-8 | delivery-lifecycle.md | LIFE-PAUSE-5 |
| DE-FLOW-9 | delivery-lifecycle.md | LIFE-PROOF-1 |
| DE-FLOW-10 | delivery-lifecycle.md | LIFE-SHELVE-1 |
| DE-FLOW-11 | delivery-lifecycle.md | LIFE-CLEAN-2 |
| DE-FLOW-12 | delivery-lifecycle.md | LIFE-PROOF-4 |
| DE-FLOW-13 | delivery-lifecycle.md | LIFE-START-2 |
| DE-FLOW-14 | delivery-lifecycle.md | LIFE-DISPATCH-4 |
| DE-FLOW-15 | delivery-lifecycle.md | PLAN-LOCAL-1 |
| DE-GUIDE-1 | delivery-lifecycle.md | LIFE-STATUS-3 |
| DE-GUIDE-2 | delivery-lifecycle.md | LIFE-STATUS-4 |
| DE-GUIDE-3 | delivery-lifecycle.md | LIFE-STATUS-5 |
| DE-GUIDE-4 | delivery-lifecycle.md | LIFE-STATUS-6 |
| DE-CLOSE-1 | delivery-lifecycle.md | LIFE-CLOSE-3 |
| DE-CLOSE-2 | delivery-lifecycle.md | LIFE-CLOSE-4 |
| DE-CLOSE-3 | delivery-lifecycle.md | LIFE-CLOSE-4, LEAD-CLOSE-1 |
| DE-CLOSE-4 | delivery-lifecycle.md | LIFE-CLOSE-5, ASSIST-SUPERVISE-2 |
| DE-NAME-1 | delivery-lifecycle.md | LIFE-PAUSE-6 |
| DE-NAME-2 | delivery-lifecycle.md | LIFE-PAUSE-4 |
| DE-NAME-3 | delivery-lifecycle.md | LIFE-PAUSE-5 |
| DE-APIC-1 | delivery-lifecycle.md | stays in the source project: API contract declaration is project-specific |
| DE-APIC-2 | delivery-lifecycle.md | stays in the source project: API contract declaration is project-specific |
| Spec Conformance | delivery-lifecycle.md | LEAD-EDGE-5 (verify an unproven implemented feature first), LEAD-EDGE-6 (drift), CONTRACT-DEFECT-1, CONTRACT-DEFECT-2 (spec defects); SPEC-CONF-1, SPEC-CONF-2, SPEC-RUN-3 (requirement to scenario to passing test, and changed implemented features) |
| 4. Owning Session And Protected Launch | agentic-delivery.md | LIFE-DISPATCH-1, LIFE-DISPATCH-4, ASSIST-DISPATCH-1, LIFE-START-1; optional Project execution metadata fields (work session, host, launch run, execution state): dropped: SPLICE records the Assistant and Lead chats in dispatch checkpoints, not Project fields; picker-label attestation and native-permission rules: dropped: host behavior SPLICE does not implement |
| Launch Rules / Supervised Entry | agentic-delivery.md | GATE-GO-1, GATE-GO-4, ASSIST-DISPATCH-1, LIFE-DISPATCH-1, LIFE-DISPATCH-2, LIFE-DISPATCH-3, LIFE-START-1, LIFE-START-2, LEAD-ROLE-1, LEAD-ROLE-2, LIFE-PAUSE-3, LIFE-PAUSE-4, LIFE-CLOSE-2, LIFE-CLOSE-3, LIFE-CLOSE-4, LIFE-CLOSE-5, LIFE-CLOSE-6, LEAD-CLOSE-1; host automation waking the Assistant and the issue-bound test stack variable: dropped: SPLICE ships no host automation, and test stacks are project-specific |
| Launch Rules / Unattended Entry | agentic-delivery.md | GATE-GO-2; scheduled host automation: dropped: SPLICE ships none, the Assistant dispatches pickup exceptions on its next turn |
| 5. Work, Children, And Isolation | agentic-delivery.md | ASSIST-DISPATCH-1, LEAD-RUNTIME-2, LIFE-START-2; issue-bound disposable database and cache containers: stays in the source project: its test environment is project-specific (SPLICE offers `cleanup.command`, LIFE-CLEAN-4) |
| Delivery Resource Lifecycle | agentic-delivery.md | LIFE-CLEAN-1, LIFE-CLEAN-2, LIFE-CLEAN-3, LIFE-CLEAN-4, LIFE-CLOSE-5, ASSIST-SUPERVISE-2; CLEAN-MAP-1, CLEAN-MAP-2, CLEAN-SAFE-1, CLEAN-SAFE-2, CLEAN-REMOVE-1, CLEAN-RUN-5, CLEAN-RETIRE-1 (targets, guards, removal order and output); test-stack targets: stays in the source project: project test stacks are torn down through `cleanup.command` |
| 8. Branch, Merge, And Release Policy | agentic-delivery.md | LIFE-PROOF-2, LIFE-PROOF-3, CI-LANE-4, CI-LANE-5, CI-BLESS-1, CI-BLESS-2, LIFE-CLOSE-1, CONTRACT-FORM-7; description of the completion-evaluation function: dropped: implementation detail, not desired behavior |
| PR CI Queue | agentic-delivery.md | CI-LANE-1, CI-LANE-2, CI-LANE-3, CI-LANE-4, CI-LANE-5, CI-LANE-6, CI-LANE-7, CI-LANE-8; QUEUE-STEP-1, QUEUE-SLOT-1, QUEUE-SLOT-2, QUEUE-ORDER-1, QUEUE-ORDER-2, QUEUE-FREEZE-1, QUEUE-PROMOTE-1, QUEUE-SETTLE-2, QUEUE-PREMERGE-1, QUEUE-MERGE-1 (the queue, stamps, priority, freeze, proof-preserving default-branch merges and ordinary permitted merges) |
| Purpose | agentic-delivery-steering-loop.md | LIFE-LANE-1, LIFE-STATUS-1; a separate human work view: dropped: SPLICE's view is the delivery Project's Status lanes and the native chats, with no steering view of its own |
| Terms | agentic-delivery-steering-loop.md | dropped: definitions only |
| Supervised Native Foundation | agentic-delivery-steering-loop.md | LIFE-START-1, LIFE-DISPATCH-4, LIFE-CLOSE-1, LIFE-PROOF-3, LEAD-ROLE-1, ASSIST-CONTRACT-1, ASSIST-INTAKE-2, CI-LANE-5; dropped: a separate visibility requirement and release-filtered or parent-grouped Project views (as ADS-2, ADS-3) |
| ADS-1 | agentic-delivery-steering-loop.md | LIFE-START-1, LIFE-DISPATCH-4, LIFE-CLOSE-1, LIFE-PROOF-3 |
| ADS-2 | agentic-delivery-steering-loop.md | dropped: SPLICE keeps its records as checkpoint comments and reads only the Lead's own session log for usage; no separate visibility requirement |
| ADS-3 | agentic-delivery-steering-loop.md | dropped: SPLICE creates the Project's Status lanes but configures no release-filtered or parent-grouped views |
| ADS-4 | agentic-delivery-steering-loop.md | LEAD-ROLE-1, ASSIST-CONTRACT-1, ASSIST-INTAKE-2, CI-LANE-5 |
| Freshness And Evidence | agentic-delivery-steering-loop.md | LIFE-STATUS-1, LIFE-STATUS-2, LIFE-STATUS-4; dropped: timing and flow signals (SPLICE reports usage records, not flow metrics) |
| ADS-5 | agentic-delivery-steering-loop.md | LIFE-STATUS-1, LIFE-STATUS-2, LIFE-STATUS-4; timing and flow signals: dropped: SPLICE reports usage records, not flow metrics |
| Source Placement And Effective Controls | agentic-delivery-steering-loop.md | LIFE-START-1, BUDGET-PROFILE-3; dropped: sandbox and permission attestation (SPLICE observes only the session model and effort) |
| ADS-6 | agentic-delivery-steering-loop.md | LIFE-START-1, BUDGET-PROFILE-3; sandbox and permission attestation: dropped: SPLICE observes only the session model and effort |
| Native Delivery Surfaces | agentic-delivery-steering-loop.md | LIFE-STATUS-2, LEAD-ISSUE-1, LEAD-ISSUE-3, LEARN-DIGEST-4, LIFE-LANE-1; dropped: the native-views-only rule (the lifecycle CLI is the one way to change lanes) and milestone, parent and session-reference views (no Project views are configured) |
| ADS-8 | agentic-delivery-steering-loop.md | LIFE-STATUS-2; native-views-only rule: dropped: SPLICE adds its lifecycle CLI as the one way to change lanes |
| ADS-9 | agentic-delivery-steering-loop.md | LEAD-ISSUE-1, LEAD-ISSUE-3, LEARN-DIGEST-4 |
| ADS-10 | agentic-delivery-steering-loop.md | LIFE-LANE-1; milestone, parent and session-reference views: dropped: no Project views are configured |
| Workflows And Success Outcomes | agentic-delivery-steering-loop.md | Improve row: LEARN-ENTRY-1, LEARN-DIGEST-1, ASSIST-TRIAGE-1; Respond row: LIFE-PAUSE-4, ASSIST-SUPERVISE-1; other rows: dropped: navigation of native views, not SPLICE behavior |
| Failure And Safety Behavior | agentic-delivery-steering-loop.md | ASSIST-INTAKE-3 (unplanned backlog), LIFE-STATUS-2 (explicit inconsistency), LIFE-LANE-1 (lane not a pull request); remaining bullets: dropped: native session semantics SPLICE does not observe |
| Non-Goals | agentic-delivery-steering-loop.md | dropped: non-goals of the source's view, not requirements |
| Dependencies | agentic-delivery-steering-loop.md | dropped: dependency table, not requirements |
| Open Questions | agentic-delivery-steering-loop.md | dropped: open questions are not desired state |
| 1. Contract And Boundary | agentic-delivery-steering-loop.md | dropped: scope statement of the source spec |
| 2. Sources And Identity | agentic-delivery-steering-loop.md | LIFE-DISPATCH-4, ASSIST-DISPATCH-1, LEAD-ROLE-1; identity inference rules: dropped: SPLICE binds by checkpoint and branch configuration, never by inference |
| 3. Human Work View | agentic-delivery-steering-loop.md | LIFE-LANE-1, LIFE-STATUS-1; per-view questions and release scoping: dropped: no Project views are configured |
| Native GitHub Project Views | agentic-delivery-steering-loop.md | LIFE-LANE-1, ASSIST-AVAIL-1, ASSIST-AVAIL-2, ASSIST-DISPATCH-1; board, table, filter and hook configuration: dropped: SPLICE configures no Project views or host hooks |
| Issue Status And Color | agentic-delivery-steering-loop.md | LIFE-LANE-1, LIFE-LANE-2, LIFE-PAUSE-1, LIFE-PAUSE-2, LIFE-PAUSE-5, LIFE-CLOSE-1, CI-LANE-5; lane colors: dropped: chosen by Project setup, not a product rule; grouping parents: LIFE-PARENT-1, LIFE-PARENT-2, LIFE-PARENT-3, LIFE-PARENT-4; parent final-verification rules: dropped: SPLICE has no parent final-verification workflow (a parent closes once every child is accepted, LIFE-PARENT-2) |
| 4. Native Human Attention | agentic-delivery-steering-loop.md | LIFE-PAUSE-3, LIFE-PAUSE-4, LEAD-EDGE-4, LEAD-ROLE-2, GATE-DELEG-2, GATE-HUMAN-8, GATE-HUMAN-9; notification settings: dropped: host settings outside SPLICE |
| 6. Privacy And Failure | agentic-delivery-steering-loop.md | LEAD-ISSUE-1, LEAD-ISSUE-3, LEARN-DIGEST-4, LIFE-STATUS-2; native sharing and retention: dropped: host policy outside SPLICE |
| 7. Verification | agentic-delivery-steering-loop.md | dropped: the source's verification obligations; SPLICE proves requirements with spec-marked tests |
| Contract | dependency-upkeep.md | DEP-CONTRACT-1, DEP-DETECT-1, DEP-DETECT-2, DEP-DASH-1 |
| Dependency Sets | dependency-upkeep.md | stays in the source project: its ecosystems, lock files and pin formats are project-specific |
| Tracks | dependency-upkeep.md | stays in the source project: per-set executors and proof are project-specific; SPLICE's generic units are DEP-CONTRACT-2, DEP-CONTRACT-3 |
| Holds | dependency-upkeep.md | stays in the source project: its support-end sources are project-specific; SPLICE's generic hold rule is DEP-CONTRACT-6 |
| Security Proof | dependency-upkeep.md | stays in the source project: its audit tool and lock files are project-specific; SPLICE's generic rule is DEP-CONTRACT-4 |
| Image Proof | dependency-upkeep.md | stays in the source project: image builds and test stacks are project-specific |
| Security Handling Times | dependency-upkeep.md | DEP-SEC-1, DEP-SEC-3; per-class basis column: dropped: rationale, not behavior |
| Detection | dependency-upkeep.md | DEP-DETECT-1, DEP-DETECT-2, DEP-DASH-1 |
| Alerts | dependency-upkeep.md | DEP-DETECT-1, DEP-DETECT-2; dismissing waived alerts: dropped: a human GitHub action SPLICE does not specify |
| Dependency Dashboard | dependency-upkeep.md | DEP-DASH-1, DEP-DASH-2, DEP-DASH-3, DEP-DASH-4, DEP-DASH-5; GitHub App credential and runner size: dropped: SPLICE runs Renovate on the job's own token (contents read, issues write, pull requests read) on `ci.runsOn` |
| Dependency Audit | dependency-upkeep.md | stays in the source project: its scanner, waiver file and audit job are project-specific |
| Upgrade Rules | dependency-upkeep.md | DEP-CONTRACT-3, DEP-CONTRACT-5, DEP-DASH-2 |
| Version Boundaries | dependency-upkeep.md | stays in the source project: its version classes and data-touching upgrades are project-specific |
| Lockfiles And Pins | dependency-upkeep.md | stays in the source project: its lock managers and pin formats are project-specific |
| Roles | dependency-upkeep.md | DEP-DETECT-2, DEP-CONTRACT-1, DEP-CONTRACT-2, DEP-CONTRACT-3, DEP-SEC-2, DEP-SEC-3, DEP-CONTRACT-6; dashboard App creation and real-database steps: stays in the source project: project-specific |
| Make Targets | dependency-upkeep.md | stays in the source project: SPLICE assumes no build tool and ships no make targets |

## Technical: records, queue and validation

| Source ID or section | Source document | SPLICE ID(s) or disposition |
|---|---|---|
| 1. States And Authority (lane flowchart, one owner, contracts change only in Not ready or Needs input) | delivery-lifecycle.md | LIFE-LANE-1, LIFE-LANE-2, CONTRACT-APPROVE-7, REC-STATE-5 |
| 1. States And Authority: actor and command table | delivery-lifecycle.md | LIFE-LANE-2, ASSIST-ROLE-1, LEAD-ROLE-1, CLI-CONTEXT-1, CLI-CONTEXT-3, QUEUE-STEP-2 |
| 1. Assistant confirmation | delivery-lifecycle.md | GATE-GO-1, GATE-GO-2, GATE-GO-3, GATE-GO-4, GATE-GO-5 |
| 1. Runner failure issues | delivery-lifecycle.md | QUEUE-OUTAGE-1, ASSIST-SUPERVISE-3; filing by the runner host's refresh service stays in the source project: it is that project's runner host, not SPLICE |
| 1. Learnings digest | delivery-lifecycle.md | LEARN-DIGEST-1, LEARN-DIGEST-2, LEARN-DIGEST-3, LEARN-DIGEST-4, LEARN-DIGEST-5, LEARN-LABEL-1, ASSIST-TRIAGE-1 |
| 1. Transition And Command Contract (re-read, idempotent operation record, ordered verified writes, partial writes retried, one queue step per mutating command) | delivery-lifecycle.md | CLI-RESULT-3, CLI-RESULT-4, CLI-RESULT-5, CLI-RETRY-1, CLI-RETRY-2, CLI-RETRY-3, REC-OPERATION-1, CI-LANE-8 |
| 1. Transition And Command Contract: per-command table (facts, writes, refusals) | delivery-lifecycle.md | LIFE-DISPATCH-1, LIFE-DISPATCH-2, LIFE-DISPATCH-3, LIFE-DISPATCH-4, LIFE-START-1, LIFE-START-2, LIFE-START-3, LIFE-START-4, LIFE-PROOF-1, LIFE-PROOF-2, LIFE-PROOF-3, LIFE-PROOF-4, LIFE-PAUSE-1, LIFE-PAUSE-2, LIFE-PAUSE-3, LIFE-PAUSE-4, LIFE-PAUSE-5, LIFE-SHELVE-1, LIFE-SHELVE-2, LIFE-CLOSE-1, LIFE-CLOSE-2, LIFE-CLOSE-3, LIFE-CLOSE-4, LIFE-CLOSE-5, LIFE-CLOSE-6, CONTRACT-APPROVE-1, CONTRACT-APPROVE-7, CLI-RESULT-2 (refusal table) |
| 1. `complete` refuses an open PR; unrelated closed PR on a reused branch | delivery-lifecycle.md | CONTRACT-CHANGE-2 |
| 1. Criteria provable before merge (`post-merge-evidence`) | delivery-lifecycle.md | CONTRACT-FORM-7 |
| 1. CI, premerge and merge are workflow-owned, never criteria | delivery-lifecycle.md | CONTRACT-FORM-8 |
| 2. State Derivation (D1): lane table, observations, unavailable reads, phase, allowed commands | delivery-lifecycle.md | REC-STATE-1, REC-STATE-2, REC-STATE-3, REC-STATE-4, REC-STATE-5, REC-STATE-6, LIFE-STATUS-1, LIFE-STATUS-2, CLI-REFUSE-1 |
| 2. Closed, not delivered | delivery-lifecycle.md | REC-STATE-7, REC-STATE-8, LIFE-LANE-3 |
| 2. Reporting Flags | delivery-lifecycle.md | REC-FLAG-1, LIFE-PAUSE-3, LIFE-PAUSE-4, LIFE-CLOSE-2, LIFE-CLOSE-6, ASSIST-SUPERVISE-1, CLEAN-DONE-2 |
| 2. Closure Learnings | delivery-lifecycle.md | LEARN-ENTRY-1, LEARN-ENTRY-2, LEARN-ENTRY-3, LEARN-ENTRY-4, LEARN-ENTRY-5, LIFE-CLOSE-3, REC-FORMAT-7; the `tool-misuse` example of a hand-rolled command instead of a build target is dropped: SPLICE assumes no build tool |
| 3. Exact Formats: record marker, common fields, per-kind extension table | delivery-lifecycle.md | REC-FORMAT-1, REC-FORMAT-2, REC-FORMAT-3, REC-FORMAT-4, REC-FORMAT-5, REC-FORMAT-6, REC-FORMAT-7, REC-REV-1 |
| 3. `approve` re-runs `validate`; `amend` checks both digests; approval source attested, absent source is `approval-missing` | delivery-lifecycle.md | CONTRACT-APPROVE-1, CONTRACT-APPROVE-7, CONTRACT-FORM-9, REC-STATE-3 |
| 3. Commit status contexts (queue, slot, premerge) | delivery-lifecycle.md | REC-STAMP-1, CONFIG-DELIVERY-2, QUEUE-SLOT-1, QUEUE-MERGE-1; a premerge `pending` state is dropped: SPLICE writes premerge `success` or `failure` only |
| 3. Queue stamps authenticate provenance; workflow actor; hand-written status grants nothing | delivery-lifecycle.md | REC-STAMP-1, QUEUE-SLOT-2, CI-LANE-2, CONFIG-DELIVERY-1 |
| 3. CLI result shape, refusal shape, exit codes, Merging pause request result | delivery-lifecycle.md | CLI-RESULT-1, CLI-RESULT-2, CLI-RESULT-3, CLI-RESULT-6 |
| 3. `final_action` and `archive_chat` | delivery-lifecycle.md | LIFE-PAUSE-4, LIFE-PAUSE-6, LIFE-CLOSE-4, LIFE-CLOSE-5, LEAD-CLOSE-1 |
| 3. Proof Identity And Main Movement | delivery-lifecycle.md | REC-PROOF-1, REC-PROOF-2, REC-PROOF-3, QUEUE-SETTLE-3, LIFE-PROOF-2 |
| 4. Isolation And Layout: role agents, skills and scripts tree | delivery-lifecycle.md | Generalized: Pinned execution (layout intro), PIN-LAYOUT-1, PIN-LAYOUT-4, INSTALL-FILES-1; the in-repository agent and skill tree is dropped: SPLICE ships roles and code in its plugin |
| 4. Entrypoint context proof table | delivery-lifecycle.md | CLI-CONTEXT-1, CLI-CONTEXT-2, CLI-CONTEXT-3, QUEUE-STEP-2, LIFE-START-4 |
| 4. Leaked token, second start, unreadable model; one account is not isolation | delivery-lifecycle.md | LIFE-START-3, BUDGET-PROFILE-3, LEAD-RUNTIME-2 |
| 4. GitHub-side guards (default-branch ruleset) | delivery-lifecycle.md | CI-GATE-2, INSTALL-ADOPT-5, INSTALL-ADOPT-8; the emergency-recovery procedure stays in the source project: an operator runbook |
| 4. Existing surface to owning destination table | delivery-lifecycle.md | dropped: a migration map of the source project's earlier scripts with no SPLICE counterpart |
| 4. Role bodies pinned in one test file; Agent Skills frontmatter | delivery-lifecycle.md | dropped: names a source-project test file; SPLICE's skill layout is described in Pinned execution |
| 5. Local CLI Queue (D4): in-process step with the human's gh, triggers, progress on the next command | delivery-lifecycle.md | CI queue (intro), CLI-RESULT-4, QUEUE-WATCH-1, CI-LANE-8 |
| 5. Host lock | delivery-lifecycle.md | QUEUE-STEP-1 |
| 5. Fast gate start, holder's authorized run, workflow identity across renames, draft events | delivery-lifecycle.md | QUEUE-PROMOTE-1, QUEUE-SETTLE-1, QUEUE-SLOT-3, CONFIG-CI-1, WF-CALLER-3 |
| 5. Branch and run subject | delivery-lifecycle.md | QUEUE-PUSH-1, QUEUE-PREMERGE-1, WF-CALLER-2, LIFE-PROOF-3, LIFE-STATUS-5 |
| 5. Legacy run title and non-numbered head branch cutover | delivery-lifecycle.md | dropped: a one-time migration of the source project's PR run titles; SPLICE accepts only the current subject |
| 5. One step settles, merges or releases, promotes; never waits on a Lead; cancellation confirmed terminal | delivery-lifecycle.md | QUEUE-SETTLE-1, QUEUE-SETTLE-2, QUEUE-SLOT-3, QUEUE-RELEASE-1, CI-LANE-8 |
| 5. Absent run is pending; no elapsed-time release | delivery-lifecycle.md | QUEUE-SETTLE-1, QUEUE-WATCH-1 |
| 5. Watch | delivery-lifecycle.md | QUEUE-WATCH-1 |
| 5. Q1 One at a time | delivery-lifecycle.md | QUEUE-SLOT-1, QUEUE-STEP-1, CI-LANE-1 |
| 5. Q2 Never waits on a Lead | delivery-lifecycle.md | CLI-RESULT-4, QUEUE-ORDER-3, CI-LANE-8 |
| 5. Q3 Progress | delivery-lifecycle.md | QUEUE-PROMOTE-1, QUEUE-SETTLE-2, QUEUE-RELEASE-1 |
| 5. Q4 Only proven work enters | delivery-lifecycle.md | REC-STAMP-1, QUEUE-SLOT-2, CI-LANE-2 |
| 5. Q5 Fair order | delivery-lifecycle.md | QUEUE-ORDER-1, QUEUE-ORDER-2, CI-LANE-3 |
| 5. Q6 Robust to events | delivery-lifecycle.md | CLI-RETRY-1, CLI-RETRY-2, REC-OPERATION-1, QUEUE-STEP-1 |
| 5. Invariant event-sequence proofs and live checks | delivery-lifecycle.md | dropped: a verification plan, owned by SPLICE's tests rather than its specs |
| 5. Special case: `ci-full-failure` | delivery-lifecycle.md | GATE-GO-2, GATE-GO-3, CI-FAIL-1, CI-FAIL-6, QUEUE-ORDER-1 |
| 5. Special case: merge freeze | delivery-lifecycle.md | QUEUE-FREEZE-1, QUEUE-FREEZE-2, CI-LANE-6 |
| 5. Special case: research-only PR | delivery-lifecycle.md | WF-SCOPE-1, CONTRACT-CHANGE-4 |
| 5. Special case: `hitl-decide` issue | delivery-lifecycle.md | CONTRACT-CHANGE-1, LIFE-CLOSE-1, GATE-DECIDE-2 |
| 5. Special case: runner host outage | delivery-lifecycle.md | QUEUE-OUTAGE-1, CI-LANE-7 |
| 5. Special case: pause in Running | delivery-lifecycle.md | LIFE-PAUSE-1 |
| 5. Special case: pause while queued or in CI | delivery-lifecycle.md | LIFE-PAUSE-2, QUEUE-RELEASE-1, CLI-RESULT-6 |
| 5. Special case: pause races with merge | delivery-lifecycle.md | QUEUE-MERGE-1 |
| 5. Special case: adoption of PRs stamped before the local queue | delivery-lifecycle.md | dropped: a one-time migration of the source project's in-flight PRs |
| 5. Special case: premerge or main moved | delivery-lifecycle.md | QUEUE-SETTLE-3, QUEUE-PREMERGE-1, REC-PROOF-3 |
| 6. Shelving | delivery-lifecycle.md | LIFE-SHELVE-1, LIFE-SHELVE-2, REC-STATE-2, REC-STATE-3 |
| 6. All live PRs obey authorization; unchanged-diff proof import | delivery-lifecycle.md | QUEUE-SLOT-2, QUEUE-SLOT-3; proof import dropped: a migration path of the source project |
| 6. Old agent queue commands refuse `obsolete-command` | delivery-lifecycle.md | dropped: SPLICE has no earlier agent queue commands to retire |
| 6. Ready approval repair | delivery-lifecycle.md | CLI-REFUSE-1, REC-STATE-5 |
| 7. Scenario Sequences: Happy Path | delivery-lifecycle.md | LIFE-DISPATCH-1, LIFE-START-1, LIFE-PROOF-1, LIFE-PROOF-3, QUEUE-PROMOTE-1, QUEUE-MERGE-1, LIFE-CLOSE-3, LIFE-CLOSE-4 |
| 7. Scenario Sequences: CI Failure | delivery-lifecycle.md | QUEUE-SETTLE-2, QUEUE-RELEASE-1, CI-LANE-5 |
| 7. Scenario Sequences: Escalation, Approved Amendment And Resume | delivery-lifecycle.md | CONTRACT-BOUND-1, CONTRACT-APPROVE-7, LIFE-PAUSE-5 |
| 7. Scenario Sequences: Human Pause | delivery-lifecycle.md | LIFE-PAUSE-1, LIFE-PAUSE-2, QUEUE-RELEASE-1 |
| 7. Scenario Sequences: Shelve And Later Re-enter | delivery-lifecycle.md | LIFE-SHELVE-1, LIFE-DISPATCH-1, LIFE-START-2 |
| 7. Scenario Sequences: No-PR Completion | delivery-lifecycle.md | LIFE-CLOSE-1, LIFE-CLOSE-3 |
| DE-QPUB-1 | delivery-lifecycle.md | QUEUE-PUSH-1 (decided change: SPLICE keeps a 30-minute limit on the push and its pre-push hook, where the source waited without limit, so a hung hook cannot block the Lead forever; a timed-out push whose remote branch nevertheless holds the head counts as pushed) |
| Purpose | ci-queue.md | CI queue (intro), CI-LANE-1, CI-LANE-8 |
| Workflow | ci-queue.md | QUEUE-PROMOTE-1, QUEUE-MERGE-1, QUEUE-RELEASE-1 |
| DE-CIQ-1 | ci-queue.md | QUEUE-SLOT-1, QUEUE-SLOT-2, REC-STAMP-1, WF-CALLER-3, CI-LANE-1, CI-LANE-2 |
| DE-CIQ-3 | ci-queue.md | QUEUE-PROMOTE-1, QUEUE-PREMERGE-1, QUEUE-MERGE-1, QUEUE-RELEASE-1, CI-LANE-4 |
| DE-CIQ-4 | ci-queue.md | QUEUE-SETTLE-2, QUEUE-RELEASE-1, CI-LANE-5 |
| DE-CIQ-5 | ci-queue.md | QUEUE-STEP-1, CLI-RETRY-2, REC-OPERATION-1 |
| DE-CIQ-6 | ci-queue.md | REC-PROOF-3, QUEUE-SETTLE-3, CLI-RESULT-5, LIFE-STATUS-1 |
| DE-CIQ-7 | ci-queue.md | QUEUE-RELEASE-1, QUEUE-OUTAGE-1, QUEUE-FREEZE-2, LIFE-PAUSE-2 |
| Verification | ci-queue.md | dropped: a verification plan, owned by SPLICE's tests rather than its specs |
| Non-goals | ci-queue.md | CI-LANE-8, QUEUE-FULL-1 (full runs take no queue turn); the docs-only fast path and stuck-Lead detection have no SPLICE counterpart |
| DE-CIQ-2 | ci-queue.md | QUEUE-ORDER-2, CI-LANE-3 |
| DE-CIQ-8 | ci-queue.md | QUEUE-ORDER-1, CI-LANE-3 |
| DE-CIQ-9 | ci-queue.md | QUEUE-FREEZE-2, CI-LANE-6 |
| DE-CIQ-10 | ci-queue.md | QUEUE-ORDER-2 |
| DE-CIQ-11 | ci-queue.md | QUEUE-ORDER-3, CI-LANE-8 |
| Purpose | ci-validation.md | QUEUE-FULL-1, QUEUE-PREVIEW-1, QUEUE-BLESS-1, CI-FULL-1, CI-FULL-2, CI-FULL-3, CI-RUN-1 |
| DE-CIV-1 | ci-validation.md | WF-SCOPE-1, WF-SCOPE-3, WF-GATE-2, CI-GATE-1, CI-GATE-3, PLAN-SELECT-3, CONFIG-SUITE-1; the fixed split of static and unit suites on light containers versus integration, image and browser suites stays in the source project, generalized as suite stages |
| DE-CIV-2 | ci-validation.md | stays in the source project: its UI end-to-end grouping is that project's test plan; SPLICE generalizes it as suites and area rules (CONFIG-AREA-1, CONFIG-AREA-2, PLAN-SELECT-1) |
| DE-CIV-3 | ci-validation.md | CONFIG-SUITE-5, CI-FULL-2 (full-only suites); production-scale specifics stay in the source project |
| DE-CIV-4 | ci-validation.md | QUEUE-FULL-1, QUEUE-FULL-2, QUEUE-PREVIEW-1, QUEUE-BLESS-1, WF-CALLER-5, WF-CALLER-6, CONFIG-CI-2; flagging a start more than an hour late is dropped: SPLICE does not flag late starts; the three-VM host stays in the source project |
| DE-CIV-5 | ci-validation.md | CONFIG-CI-3, WF-RUN-1, CI-RUN-1; runner sizing, the Playwright matrix limit and resource telemetry stay in the source project |
| DE-CIV-6 | ci-validation.md | stays in the source project: determinism practices of that project's test suites |
| DE-CIV-7 | ci-validation.md | CI-FAIL-1, CI-FAIL-4, CI-FAIL-6, WF-FAIL-1, WF-CALLER-7, QUEUE-REPORT-1 (a reporter that cannot file fails visibly); retrying failed jobs once for infrastructure-only failures is dropped: SPLICE does not rerun full runs |
| Workflows And Success Outcomes | ci-validation.md | CI-LANE-1, QUEUE-FULL-1, QUEUE-BLESS-1, WF-CALLER-3; the wall-time table and the `needs` design guidance stay in the source project |
| Failure And Safety Behavior | ci-validation.md | PLAN-SELECT-3, CI-GATE-3, WF-GATE-2, QUEUE-OUTAGE-1; the Playwright `max-parallel` safeguard stays in the source project |
| Non-Goals | ci-validation.md | stays in the source project: runner capacity choices of its host |
| Dependencies | ci-validation.md | ASSIST-SUPERVISE-3; the runner host and its image recipes stay in the source project |
| Open Questions | ci-validation.md | dropped: specs state the desired state only, with no open questions |
| Superseded Full Runs | ci-validation.md | QUEUE-FULL-2, QUEUE-FULL-3 |
| DE-CIV-SUPER-1 | ci-validation.md | QUEUE-FULL-2, WF-SELECT-1, CI-FULL-4 |
| DE-CIV-SUPER-2 | ci-validation.md | QUEUE-FULL-3 |

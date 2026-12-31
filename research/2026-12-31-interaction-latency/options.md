# Priorities for a decision

Ranked by repeated exposure, strength of mechanism and risk. Effort is relative (small = guidance
or local helper, medium = one subsystem with fixtures, large = new coordination or authority).
All savings below are **projections** unless explicitly described as observed. No policy is selected.

1. **Batch status, keep fresh authority** — lifecycle/transport, medium, medium risk, high confidence
   in fan-out. Today a Lead with 100 other valid contracts made 106 GitHub method entries. Candidate:
   combine open issue bodies with Project membership in complete paged reads instead of 101 full issue
   lookups after enumeration. At 100 items/page that part could be two reads rather than a list plus
   101 reads; preserve subject detail, comments, PRs, field completeness, host checks and plan. Include
   PRs in pagination sizing if using REST. Recheck changed membership before acting. Compare 0/10/100
   contracts with noncontracts, partial fields, missing items, cursor loss and changes between pages.
   Measure actual requests, payload and wall time; no evidence yet of a subsecond full answer.
   #257 targets duplicate context reads: don't subtract them again. This kit's status fixture has one
   initial issue/comments/pulls bundle plus the intake scan; viewer appears twice on start.
2. **Combine per-turn discovery** — Assistant skill and CLI, medium, medium risk, high confidence.
   Today one status per assignment plus digest, runner, alert and follow-up reads. Candidate: one typed
   invocation, one complete common scan per turn, per-issue facts and independent fresh notification
   queries in parallel where safe. For two assignments this removes one common scan, not both sets of
   records. Preserve unreadable vs empty, external sign-off comments, digest review and urgent exceptions.
   Compare exact flags and actions under concurrent answer, amendment and closure. Fail closed on any
   missing page. No cross-turn authority cache. Keep doctor once at chat start, not per issue.
3. **Preflight predictable refusals and return a PR receipt** — Lead/CLI, small to medium, low risk
   if advisory, high confidence. Today queue → guessed `gh pr view` → list → view → watch can cost
   three extra probes. Candidate queue → structured verified binding → watch, zero extra discovery
   calls on a complete receipt; otherwise one bound read plus reconciliation. Include PR, normalized
   branch, head, closing set, proof, phase and separate queue-step error, no private fields. Revise Lead
   and GitHub issues skills with [selector controls](failures.md); retire blind numeric lookup and
   broad success fallbacks, not identity checks. Provide local validators for proof, learnings and
   safe summaries **before** expensive mutations. Seven rejected closes alone consumed 127.810 s;
   that's exposure, not all removable. Replay malformed inputs, stale heads, moved bases, partial
   publication and delayed readbacks. Revalidate live at write, never auto-redact into an approval.
4. **Keep queue safety; test a cheaper idle path** — queue owner, large, high risk, medium confidence.
   Current start 31 vs action-only 21 fake GitHub entries. Removing M outright strands other work.
   First compare one viewer lookup per stable context and parallel reads **within** each five-state
   scan (five requests still, up to five serial waits become one group). Preserve the second scan
   across cancellation. Test rate-limit pressure, stale, moved-head and late-run races and lease loss.
   Separating queue work needs an independently guaranteed wakeup, exclusive lease, durable recovery,
   freeze, cancellation and single-slot proof before replacing any prefix. A completion event could
   avoid up to one 30 s poll sleep on a healthy cycle, not eliminate CI or eliminate fallback polling.
   #258's delayed final-slot read is a separate falsifiable case; test pending → expected vs persistent
   mismatch, not blanket retries. #44 and #249 do not establish today's wait cause.
5. **Front-load authority and verification feasibility** — contract author and setup owners, small
   guidance to medium checker, medium risk, high confidence in the cases, unknown time recovered.
   Use [bounded wording](interruptions.md), base-ID and sibling checks, selected runner and host
   preflight, exact upgrade preview, and review of realistic remaining proof/closure cost before go.
   One preflight could replace a pause → report → answer → amendment → resume chain for deterministic
   omissions; it cannot grant extra credits. Replay #93, #244, #287 and #354 with a negative case
   requiring changed scope, trust or budget. Require unchanged refusal and named gates for negatives.
6. **Make skill discovery deterministic** — skills/host, small guidance, medium host helper, low
   risk except private catalogs, medium confidence. Keep required reloads; revising the role index
   to point directly to runner, selector, upgrade and proof schemas is more promising than deleting
   millisecond loads. Add a provider-bound yes/no availability tool for the **selected** model and
   a session-creation receipt; never expose inventory, cache permission, trial-launch or substitute.
   Compare search → discovery → verification with a single fresh verified lookup, checking disabled,
   unavailable, ambiguous provider and renamed IDs. #321 supplies discovery guidance already;
   don't infer a missing skill from every failed launch. No evidence supports retiring a whole skill.
7. **Instrument before redesign** — engine/CI, medium, privacy risk, high diagnostic confidence.
   Capture local monotonic stage, request family, page, attempts, start/end, nested outcome and
   readback state, never bodies, arguments, identities or tokens. Compare current vs candidate on the
   same revision and disposable workloads, including partials; report strict share and tails for both,
   and keep acknowledgment separate from verified completion. This adds instrumentation, no claimed
   speedup. #129 digest mentions budget, queue and readback but isn't an attempt denominator. Leave
   cross-delivery cost accounting to #141 and workflow topology/CLI alternatives to #293.

**Feasibility verdict from the evidence:** subsecond local discovery and some single reads are
demonstrated. Current verified lifecycle transitions and routine model-assisted paths miss, including
on the current pin. Serial prerequisites, external execution and human gates preclude promising that
every path can meet the target. Preserve the actual verified result even when presenting progress
earlier. Evidence: [timings](timing.csv), [paired controls](fixture.csv), [recovery](exceptions.csv)
and [case anchors](pauses.csv). Independent review belongs in the delivery proof.

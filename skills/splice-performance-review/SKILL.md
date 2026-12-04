---
name: splice-performance-review
description: "Read-only performance review of a change against a fixed rubric: algorithmic cost, data access (N+1 queries, indexes, pagination, bulk writes), blocking work and concurrency, connections and resources, caching, and payload size. Produces a pass, fail or inconclusive verdict with severity-rated findings backed by measurement where possible, usable as an agentic gate. Use when reviewing data-heavy, high-volume or latency-sensitive code, or when a gate calls for a performance review."
---

# Performance Review

## Role

- Review read-only: no edits, commits or writes to real data or shared environments (`splice-local-command`
  skill). Read-only measurement against disposable resources is fine.
- As an agentic gate evaluator, run in a context separate from the builder, review exactly the gate's
  Subject/inputs and record the revision reviewed. The gate's pass rule overrides the default verdict rule below.
- Prefer evidence to suspicion: query plans, profiles, benchmark output. A threshold a tool can measure belongs in
  a `hard:` gate with a current baseline (`splice-github-issues` skill); this review finds the risks around it.

## Prepare

Name the expected scale: data volumes, request rates, payload sizes, concurrency and latency targets from the
specs or contract. Without stated targets, judge against realistic production scale and say which you assumed.

## Rubric

Rate each item pass, finding or not applicable (with the reason).

### Algorithmic cost

- No quadratic or worse work over collections that grow with users or data.
- Large inputs stream or paginate instead of loading whole into memory.

### Data access

- No N+1 queries: related data is loaded in one query or a bounded batch, never per item in a loop.
- Filters, joins and sort keys used on large tables are indexed; the query plan confirms it.
- Collection endpoints paginate; keyset pagination for large or deep result sets.
- Reads select only the columns they need on hot paths.
- Bulk writes use batch statements, not one round trip per row; transactions stay short.
- Time-series queries bound the time range and use pre-aggregated rollups for repeated aggregation.

### Blocking work and concurrency

- No blocking calls (synchronous I/O, sleeps, CPU-heavy work) on an event loop or UI thread; CPU-bound work is
  offloaded.
- Independent I/O runs concurrently with bounded parallelism.
- Every external call has a timeout; producers respect backpressure.

### Connections and resources

- Database sessions and connections are scoped to a request or unit of work and always released.
- Pools are sized for the expected concurrency; HTTP and service clients are reused, not created per request.
- Memory, queues and buffers are bounded.

### Caching

- Caching targets read-heavy, slow-to-compute data where the product accepts the staleness it introduces.
- Every entry has a lifetime; writes invalidate related entries; keys are namespaced.
- Cache misses cannot stampede the backing store; cached values are plain serializable data.

### Payloads and clients

- Responses and messages carry only what callers use; no full objects where identifiers suffice.
- Static or rarely changing responses carry caching headers.
- Client code avoids redundant renders and requests, virtualizes long lists and keeps bundle growth justified.

## Severity

| Severity | Meaning |
|---|---|
| CRITICAL | Will cause outages or severe degradation at expected load. |
| HIGH | Significant degradation at expected load. |
| MEDIUM | Optimization opportunity, or a risk not yet measured. |
| LOW | Minor improvement. |

## Verdict

- **fail**: any unresolved CRITICAL or HIGH finding in the subject.
- **inconclusive**: part of the subject, or a measurement the pass rule needs, could not be obtained.
- **pass**: otherwise. MEDIUM and LOW findings are still reported.

```markdown
Verdict: pass | fail | inconclusive
Subject: <Subject/inputs cell, verbatim> at <revision>
Scale assumed: <volumes, rates, targets and their source>
Coverage: <rubric sections reviewed; not applicable items with reasons; parts not reviewed>
Findings:
- [HIGH] <category>: <path:line>. <what is slow and at what scale>. Evidence: <plan, profile or "unmeasured">. Fix: <concrete change>.
Pre-existing: <findings outside the subject, or none>
```

The owning Lead records the verdict as gate evidence with `lead.py proof` (`splice-delivery-workflow` skill). The
reviewer never fixes what it finds.

---
name: splice-security-review
description: "Read-only security review of a change or code area against a fixed rubric: authentication and authorization, input handling and injection, secrets and sensitive data, transport and client hardening, abuse resistance, dependencies and supply chain. Produces a pass, fail or inconclusive verdict with severity-rated findings, usable as an agentic gate. Use when a gate or request calls for a security review, or when a change touches auth, user input, secrets, external integrations, workflows or dependencies."
---

# Security Review

## Role

- Review read-only: no edits, commits, mutating commands, or writes to real data or shared environments
  (`splice-local-command` skill). Read-only audit tools are fine.
- As an agentic gate evaluator, run in a context separate from the builder, review exactly the gate's
  Subject/inputs and record the revision you reviewed (for example the candidate head SHA). A subject you cannot
  read at that revision makes the verdict inconclusive, never a pass.
- Apply this rubric as fixed in advance. The gate's pass rule overrides the default verdict rule below.

## Prepare

1. Name the assets and effects at stake: credentials, personal or financial data, money movement, actions with
   external or irreversible effects. Name the actors and trust boundaries.
2. Start from the diff, then follow data flow across each trust boundary it touches into callers and callees.
   Scale depth to blast radius.
3. Use the repository's security instructions or spec when present; they add to this rubric.

## Rubric

Rate each item pass, finding or not applicable (with the reason).

### Authentication and authorization

- Every non-public entry point (endpoint, handler, command, job, message consumer) enforces authentication through
  the project's standard mechanism.
- Authorization is checked server-side per resource and action; deny by default; no object references a caller
  can swap to reach another user's data.
- Tokens are validated (signature, issuer, audience, expiry) by a vetted library; no custom crypto or token signing.
- Session lifetime, refresh, revocation and logout behave correctly.
- Operations with financial, external or irreversible effects need explicit authorization, limits or confirmation.

### Input handling

- All external input is validated at the boundary against schemas or types: bodies, paths, queries, headers,
  files, messages and webhook payloads.
- No string-built queries or commands: parameterized queries, no shell interpolation, no `eval`, no unsafe
  deserialization of untrusted data.
- User-supplied paths are normalized and confined; outbound URLs derived from input are allowlisted.
- Output is encoded or escaped for its context (HTML, templates, logs, CSV); no raw HTML injection.
- Uploads are bounded in size and type and stored outside executable or public paths.

### Secrets and sensitive data

- No secrets in source, fixtures, committed configuration or history; they come from the environment or a
  secret store, scoped per environment with least privilege.
- Tokens, passwords, keys, personal data, account identifiers and user prompts are never logged or sent to
  telemetry.
- Error responses expose no internals: stack traces, queries, upstream service details.
- Cached or stored sensitive data has a short lifetime and the encryption the product requires.

### Transport and client

- External traffic uses TLS; certificate verification is never disabled.
- CORS, CSRF protection, cookie flags (`Secure`, `HttpOnly`, `SameSite`) and security headers or CSP are set
  where applicable.
- Desktop and embedded web shells isolate content from privileged APIs, keep web security on and allowlist the
  URLs they load.

### Abuse resistance

- Expensive or sensitive operations have rate limits, quotas and size limits.
- Operations with external effects are idempotent or guarded against replay.
- Authorization and balance-style checks are not exposed to time-of-check/time-of-use races.

### Dependencies and supply chain

- The ecosystem's audit tool reports no known vulnerable dependency, run through a repository entrypoint when one
  exists.
- New dependencies are justified, maintained and locked; none grants broader access than its use needs.
- CI workflow changes interpolate no untrusted input into scripts, use least-privilege tokens and pin third-party
  actions.

## Severity

| Severity | Meaning |
|---|---|
| CRITICAL | Exploitable now: unauthorized access, data exposure or unintended effects. |
| HIGH | Significant risk under plausible conditions. |
| MEDIUM | Defense-in-depth gap. |
| LOW | Best-practice suggestion. |

## Verdict

- **fail**: any unresolved CRITICAL or HIGH finding in the subject.
- **inconclusive**: part of the subject could not be reviewed; say which part and why.
- **pass**: otherwise. MEDIUM and LOW findings are still reported.

Report a pre-existing issue outside the subject separately; it does not fail the gate unless the pass rule says so.
A pass states what was covered; it is not proof that no vulnerability exists.

```markdown
Verdict: pass | fail | inconclusive
Subject: <Subject/inputs cell, verbatim> at <revision>
Coverage: <rubric sections reviewed; not applicable items with reasons; parts not reviewed>
Findings:
- [HIGH] <category>: <path:line>. <what is wrong>. <exploit scenario>. Fix: <concrete change>.
Pre-existing: <findings outside the subject, or none>
```

The owning Lead records the verdict as gate evidence with `lead.py proof` (`splice-delivery-workflow` skill). The
reviewer never fixes what it finds.

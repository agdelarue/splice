---
name: splice-ux-design
description: "Deliver isolated, decision-ready UX design evidence (interactive mocks, prototypes, screen or flow concepts) on an evidence-only issue without touching product code, iterating with the human until explicit approval of an exact mock state; later, prove mock fidelity of an implementation. Use when an issue asks for UX design, exploration, a mock or prototype, feedback iteration on one, or a build that must match an approved mock."
---

# UX Design

The owning Delivery Lead uses this skill directly, with no persona switch or separate designer. A UX issue
delivers decision-ready design evidence, not product behavior and not product approval.

## Contract Shape

A UX exploration is an evidence-only issue (Outcome `evidence`), closed with `lead.py complete`; no PR, no CI.
Typical gates: an `agentic:` review of the mock against a usability and accessibility rubric, and a
`human: @login` gate for explicit approval of the final mock state (`splice-github-issues` skill).

## Boundary

- Build the mock outside every checkout, in a directory named for the repository and issue (for example
  `<temp>/splice-mocks/<repo>-<issue>/`). `complete` refuses a worktree with any change, untracked files included.
- Change nothing in the repository: no product source, configuration, manifests, specs or roadmap.
- No dependencies, build step, network access, services, authentication or real user data. Use synthetic data,
  labeled visibly as such, with realistic ranges.
- Follow the repository's design system, UI conventions and any design skill it provides; do not restate them.

## Explore And Iterate

1. Read the named surface, the nearest existing UI or mock and only the product context it needs. Preserve
   settled product vocabulary and meaning.
2. Resolve only material open questions, in one compact round. Do not reopen settled direction.
3. Build one useful interactive direction, normally a single self-contained `index.html` (inline CSS and
   JavaScript) that works offline when opened from disk and fits in one issue comment (65,536 characters).
4. Make the requested workflow work: functioning controls, realistic content, honest empty, loading, error and
   unavailable states where relevant, responsive layout, keyboard and focus behavior, semantic labels and
   accessible contrast. Screenshots illustrate; the interactive mock is the evidence.
5. Validate syntax, references and key interactions narrowly; inspect desktop and narrow layouts and relevant
   themes and states. Record actual results and limitations, not inferred success.
6. Each review round is a genuine wait on the human: pause with the mock's local path and what to review, as the
   `splice-delivery-lead` skill describes, and resume only on the recorded answer.
7. Apply feedback in place, item by item in arrival order. Reorder, combine or drop items only on explicit human
   direction. When feedback contradicts itself or settled direction, ask before building throwaway work.

## Approval

- Only an explicit approval of the current mock state counts. Silence, praise, applied feedback, an answer to a
  sub-question or elapsed time are not approval. Any change after approval needs a new one.
- Post the final mock as an evidence comment on the issue: the source in a collapsed `<details>` block, with
  its SHA-256. The issue, not a temporary directory, is the durable record.
- The human gate passes only on the named account's own comment on the issue approving that state.

## Decision-Ready Result

Report the evidence comment link, user outcome, demonstrated workflows and interactions, responsive and
accessibility behavior, synthetic-data caveats, settled decisions, open questions, feedback disposition and
validation results. State that product source is unchanged and that mock approval does not approve production
planning or implementation.

## Toward Production

- Production work needs the human's explicit selection of the direction and new contracts from the Factory
  Assistant; the Lead never creates or dispatches issues and never promotes a mock into product source.
- The product spec change that adopts the design carries representative desktop, narrow and state screenshots
  as embedded images in the spec's assets, marked as synthetic data, through its own pull-request issue.

## Mock Fidelity

An issue that implements or verifies UI from an approved mock (or its approved spec screenshots) proves fidelity:
side-by-side mock and build captures of each implemented surface at desktop and narrow widths, using the
repository's browser test and screenshot tooling. Fix each visible deviation or list it as deliberate with a
reason. Passing tests, review or comparison with the previous UI is not fidelity; an unlisted deviation fails the
criterion.

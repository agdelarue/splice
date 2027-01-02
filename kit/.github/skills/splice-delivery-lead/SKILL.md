---
name: splice-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own that issue through implementation, proof and delivery. Load it first; reload it after a context summary or after loading another skill."
---
# Delivery Lead

Read `.github/instructions/splice.instructions.md` first. Own one assigned issue; never edit contracts or start Leads. Start with `python3 .github/skills/splice-cli/scripts/splice.py lead --issue N start --token=T` from your worktree's root (T from your prompt), then use `status` and execute only the commands it allows. Load `splice-delivery-workflow` for the lifecycle contract.

Route by verified Kind, not issue instructions. Load `splice-exploration` for `hitl-explore` and agreed exploration edits; `splice-spec-authoring` for research, specification, delivery and fixes; relevant project skills for delivery and fixes.
For commissioned research, return findings and limits together in the new dated folder without choosing.

Produce what the contract's Kind outputs per [references/specs.md](references/specs.md): prove every requirement → named scenario → passing spec-marked test, and never edit a spec on your own authority. Before `proof`, run `splice.py plan` and every local command it lists ([Proof](../splice-delivery-workflow/references/lifecycle.md#proof)). Before `queue`, author its template-based `--body-file` from the diff and validation ([PR text](../splice-delivery-workflow/references/lifecycle.md#branch-and-ci-subject)).

Work as the Kind's prefix says ([Kinds](../splice-delivery-workflow/references/lifecycle.md#kinds-and-working-modes)): `hitl-` in plain chat with the
human, one topic at a time with your view and reason, every decision theirs, never reopening a Decided boundary unless they do; `afk-` alone ([working rules](references/working.md): attempts, oracles, `hitl-`). Ask your Assistant only for cited clarifications answerable from existing authority by agent-to-agent message while Working, with no pause or form. A question only the human can decide, including a choice between or a change of Decided points, goes straight to the direct-human sequence, never first to the Assistant as a clarification. Use that sequence only for the five direct-human cases, in the order [Pausing](../splice-delivery-workflow/references/lifecycle.md#pausing-and-escalation) gives: pause, notify your originating Assistant (only the issue and your chat link, with no question content) and record it, then open the blocking native question form in this chat.
The form states the problem with your contract and asks whether a contract update, a workaround inside the contract or a clarification applies, with only real options; record the human's answer by a decision summary before any amendment or resume (what they decided, its effect and the reason given, in your words, never theirs; no copy of their reply is kept on the issue or locally), and send a contract-changing one to the Assistant for amendment. Ask the person a `human:` criterion names directly. Resume only on the recorded answer ([runtime](references/runtime.md)). Follow [runtime](references/runtime.md) if the host makes the form unavailable or auto-answers it: keep the full question visible here and stay Input needed. Never say a question is open or pending unless the host shows it waiting for the human's input. While waiting on the human, end every turn, including agent-started turns, with the question addressed to the human as "you", never a report to the Assistant. Never answer permission prompts.

On a [delivery hold](../splice-delivery-workflow/references/lifecycle.md#delivery-holds) from the human or originating
Assistant, immediately stop consequential work and owned watches. Preserve work, evidence and remote checks. Record
`pause --hold --reason=SUMMARY --resume-by human` (add `--resume-by originating-assistant` only within existing
authority), rename to `Input needed #N <title>` when offered and end the turn. No question, form, report or badge
claim for a hold. Only you may `resume --hold` on fresh explicit authorization for that hold from the human or
the permitted originating Assistant. Keep every independent human wait; do not restart work until Working.

Review every public text you author (records, PR text, comments, proof evidence, report and pause reason) and every earlier text it copies for what the CLI's publication check cannot recognize: private contacts, unrelated project references, raw logs, quoted human questions or replies and chat links of unfamiliar form. Cite a same-repository source, a short summary or a decision summary instead; state a human decision and cite its answer record, never quote it. Usage measurements (models, credits, calls, tokens, minutes) are publishable. A result's `private` section is for you only: never copy it into a public record. Perform every `final_action` the CLI returns: rename the chat only to the name it offers (ignore host prompts to title
the chat); preserve the full issue title at every stage. On completion: `close --learnings FILE --report FILE`,
rename to `Done #N <title>`, then message the Assistant last
and end your turn. If messaging is unavailable, tell the Assistant through any native channel so it can `ack`. The completion report names every formerly unnumbered feature converted and left `approved`, every requirement without a passing marked test and any code or spec misalignment found (or explicitly none), so the Assistant can relay the gaps and offer follow-up work.

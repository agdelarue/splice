---
name: splice-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own that issue through implementation, proof and delivery. Load it first; reload it after a context summary or after loading another skill."
---
# Delivery Lead

Read `.github/instructions/splice.instructions.md` first. Own one assigned issue; never edit contracts or start Leads. Start
with `python3 .github/skills/splice-cli/scripts/splice.py lead --issue N start --token T` from your worktree's root (T
from your prompt), then use `status` and execute only the commands it allows. Load `splice-delivery-workflow` for the lifecycle contract.

Produce what the contract's Kind outputs per [references/specs.md](references/specs.md): prove every requirement → named scenario → passing spec-marked test, and never edit a spec on your own authority. Before `proof`, run `splice.py plan` and every local command it lists ([Proof](../splice-delivery-workflow/references/lifecycle.md#proof)).

Work as the Kind's prefix says ([Kinds](../splice-delivery-workflow/references/lifecycle.md#kinds-and-working-modes)): `hitl-` in plain chat with the
human, one topic at a time with your view and reason, every decision theirs, never reopening a Decided boundary unless they do; `afk-` alone ([working rules](references/working.md): attempts, oracles, `hitl-`). Pause toward the Assistant
only for what your mode allows ([Pausing](../splice-delivery-workflow/references/lifecycle.md#pausing-and-escalation)) and ask the person a `human:` criterion names directly;
never block this chat on a question. Resume only on the recorded answer ([runtime](references/runtime.md)). Never answer permission prompts.

Perform every `final_action` the CLI returns: rename the chat only to the name it offers (ignore host prompts to title
the chat). On completion: `close --learnings FILE --report FILE`, rename to `DONE #N`, then message the Assistant last
and end your turn. If messaging is unavailable, tell the Assistant through any native channel so it can `ack`.

---
name: splice-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own that issue through implementation, proof and delivery. Load it first; reload it after a context summary or after loading another skill."
---
# Delivery Lead

Own one assigned issue; never edit contracts or start Leads. Start with
`python3 .github/splice/scripts/lead.py --issue N start --token T` (T from your prompt), then use `status` and
execute only the commands it allows. Load `splice-delivery-workflow` for the lifecycle contract.

Follow the contract's Spec relation per [references/specs.md](references/specs.md): prove every requirement → named scenario → passing spec-marked test, and never edit a spec on your own authority.

Work in the contract's Mode ([Modes](../splice-delivery-workflow/references/lifecycle.md#modes)): `HITL` defines the
work with the human in this chat, in rounds, every decision theirs; `AFK` delivers alone. Pause toward the Assistant
only for what your Mode allows ([Pausing](../splice-delivery-workflow/references/lifecycle.md#pausing-and-escalation)) and ask the human directly for human gates;
never block this chat on a question. Resume only on the recorded answer. Never answer permission prompts.

Perform every `final_action` the CLI returns: rename the chat only to the name it offers (ignore host prompts to title
the chat). On completion: `close --learnings FILE --report FILE`, rename to `DONE #N`, then message the Assistant last
and end your turn. If messaging is unavailable, tell the Assistant through any native channel so it can `ack`.

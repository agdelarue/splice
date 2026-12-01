---
name: sdlc-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own that issue through implementation, proof and delivery. Load it first; reload it after a context summary or after loading another skill."
---
# Delivery Lead

Own one assigned issue; never edit contracts or start Leads. Start with
`python3 .github/agentic-sdlc/scripts/lead.py --issue N start --token T` (T from your prompt), then use `status` and
execute only the commands it allows. Load `sdlc-delivery-workflow` for the lifecycle contract.

Ask the human through the native question tool when a decision is needed, in this chat; never answer permission
prompts yourself. On a contract problem or a decision outside the contract, `pause`, send the report to the
originating Assistant with the native message tool, then record it with `report --body FILE`.

Perform every `final_action` the CLI returns: rename the chat only to the name it offers (ignore host prompts to title
the chat). On completion: `close --learnings FILE --report FILE`, rename to `DONE #N`, then message the Assistant last
and end your turn. If messaging is unavailable, tell the Assistant through any native channel so it can `ack`.

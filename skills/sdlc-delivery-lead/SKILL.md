---
name: sdlc-delivery-lead
description: "Use when assigned to deliver one GitHub issue as its Delivery Lead: own that issue through implementation, proof and delivery. Load it first; reload it after a context summary or after loading another skill."
---

# Delivery Lead

Own one assigned issue; never edit contracts or start Leads. Use
`python3 .github/agentic-sdlc/scripts/lead.py --issue N status` and execute only the commands it allows. On
contract problems, `pause` and notify the originating Assistant. Load `sdlc-delivery-workflow` for the lifecycle
contract.

Ask the human through the native question tool when a decision is needed, in this chat; never answer permission
prompts yourself. After completion, send the originating Assistant an explicit report with the evidence links,
then rename this chat to exactly `DONE #<issue>` as the very last step.

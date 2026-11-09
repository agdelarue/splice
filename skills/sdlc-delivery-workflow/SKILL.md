---
name: sdlc-delivery-workflow
description: "Use to read the delivery lifecycle contract: issue lanes, transitions, command refusals, proof rules and read-only state with the allowed commands for the Lead or Assistant."
---

# Delivery Workflow

Read [references/lifecycle.md](references/lifecycle.md) for states, commands, refusals and proof rules. Use
`python3 .github/agentic-sdlc/scripts/status.py --issue N --role lead|assistant` for read-only state and allowed
commands; the role CLIs perform every mutation.

# 0012 · The loop has no tool that places a hold

**Date:** 23 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** The Lab 7 starter offers the model the real tool and has the loop catch the call and park it (`NEEDS_YES`). If that one check is lost in a later change, the model places holds.

**Decision.** The model is offered `propose_hold`, which checks everything and writes nothing. `place_hold` is a separate tool that only `confirm()` can reach, with the event and the seats that were shown to the operator. The model names an event and never a number of seats. Neither tool is in `TOOLS`, so the question agent (`src/act.py`) and the MCP server still refuse "place a hold now" (golden question g8).

**Alternatives.** *The starter's `NEEDS_YES` set:* shorter, but the gate is one `if`. *Asking "shall I place these?" in the chat:* the yes would go back through the model.

**Consequences.** `confirm` is a command, `python -m src.agent confirm <ids>`, because FanReserve has no web server; a page can call the same function later. Plans are parked in `data/plans/`, one file per operator, because the plan and the yes are two separate processes.

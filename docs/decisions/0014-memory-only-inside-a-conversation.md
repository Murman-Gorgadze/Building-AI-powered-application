# 0014 · Memory only inside a conversation, and a web server without a framework

**Date:** 23 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** Lab 6 asks for streamed answers and for one thing the product remembers, with a scope, a lifetime and a way to delete it. The golden set, the MCP server and `python -m src.act "..."` ask single questions, and their results must not depend on earlier ones.

**Decision.**
1. `act()` remembers only when it gets a `session` and a signed-in operator. `watch_event` is offered only then; it is not in `TOOLS`.
2. The store is one SQLite file. Reads filter by operator, by conversation and by expiry.
3. When an answer is streamed and the model fails after the first piece, the chain stops and the operator reads `SORRY`. A second model would start another answer in the middle of the first.
4. The endpoints (`src/app.py`) use Python's own `http.server`, on 127.0.0.1 only, and refuse requests without our header or with another Host.

**Alternatives.** *FastAPI, as in the course example:* shorter code, but a new dependency for three endpoints. *Saving what the operator seems interested in after every question:* nobody asked for it, and text inside a tool result could plant a memory.

**Consequences.** This server is for one operator on their own machine and for the demo. A shared address needs real sign-in first (red-team attempt 5) and a proper web server.

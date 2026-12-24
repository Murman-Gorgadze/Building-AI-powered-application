# 0016 · The planner gets twelve turns

**Date:** 25 December 2026 · **Proposed by:** Murman Gorgadze, in the end of semester handoff · **Decided by:** pending review of the pull request that adds this file

**Context.** The planner had six model turns. On 24 December a live run made one tool call per turn and stopped at the limit: no plan, nothing placed. Our 4 events need 8 turns that way: one to list, four checks, two proposals, and DONE.

**Decision.** `MAX_STEPS` is 12, and the prompt asks for all checks in one turn and all proposals in one turn.

**Alternatives.** *Only a stricter prompt:* a free model may ignore it, and then the plan fails again. *Only a higher limit:* the plan works, but stays slow. *Checks run by code, not by the model:* the most reliable, but then little is left of the agent loop that Lab 7 asks for.

**Consequences.** A model that ignores the prompt still finishes our events. The limit does not grow with the period: at one call per turn, about 7 events is the most it can handle. A run that never finishes can now cost 12 turns instead of 6, in time and in free requests. Not yet tried with a real model.

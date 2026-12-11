# 0008 · An agent turn gets 4,000 tokens, not 400

**Date:** Week 10 (2026-12-11) · **Decided by:** Tornike111

**Context.** The first CI run of the golden gate on the `slice-golden-gate` PR (`evals/results/2026-12-11-1713.json`, from the run's `golden-results` artifact) went red: 5/10, pass rate 0.50. In g3, g4, g6 and g7 the agent returned `EMPTY_REPLY` (0007), "the model sent back nothing", and in g4 and g6 the tools had already run fine. In g8 the whole reply was "I can't", cut off after two words. The answer model, `nvidia/nemotron-3.5-lightning:free`, thinks before it answers (it returns `reasoning_details`), and `llm.complete_tools` gave each turn only 400 tokens, so the model ran out while still thinking. The judge had the same problem and was moved to 4,000 tokens (`evals/judge.py`).

**Decision.** `complete_tools` uses `TOOL_TURN_MAX_TOKENS = 4000` (top of `src/llm.py`) by default.

**Alternatives.** Retrying an empty reply: costs a free request each time and would hit the same limit again. Turning reasoning off: not every free model allows it, and the fallback models differ. Lowering the gate threshold: that hides the failure instead of fixing it.

**Consequences.** Same number of requests per run; replies may be longer and slower. With a paid model, max_tokens only caps cost, it does not add to it. `EMPTY_REPLY` stays as the safety net for a truly empty reply. Not yet checked against the live model when written: the next gate run on the PR is the check. Tested in `tests/test_llm.py::test_an_agent_turn_leaves_room_for_a_thinking_model`.

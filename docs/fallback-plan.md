# FanReserve · Fallback Plan

1. **The call we protect first:** `complete_tools()` in `src/llm.py`, called by the operator agent (`src/act.py`). Before the router, one busy model meant `[stopped] The model is unavailable (model call failed: RateLimitError: Error code: 429 ...)`. The operator reason (`src/reason.py`) goes through the same chain.
2. **The chain:** the path in use (`cheap`, Google's Gemini, by default), then `backup` (Particle AI). If `backup` is the path in use, `free` (NVIDIA) comes second. Always two makers. `cheap` is first because it has been the product's default since Week 4; `backup` was chosen in `docs/decisions/0010`.
3. **The limit:** 15 seconds per model. In `logs/usage.jsonl` a good agent turn has a median of 2 to 5 seconds, and the slowest took 10.1. The worst case is 30 seconds a turn, then the sentence.
4. **The lifetime:** 3,600 seconds, for the operator reason only. Its prompt holds every fact of the decision, so if the sales or the date change it is a different question. The agent's turns offer tools and are never cached. The cache lives in one process, so separate command-line runs do not share it.
5. **The sentence:** "FanReserve cannot reach its models right now. Nothing was changed and no hold was placed. Try again in a minute, or run python -m src.reserve for the decision without a model." The operator reason shows its template instead, which is a real answer.

The code: `src/router.py`. The proof: `tests/test_router.py`.

# 0010 · Model names live in one table, and the judge moves to Flint

**Point 3 replaced by 0013 the same day.** · **Date:** 23 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** Three files named a model: `src/llm.py`, `evals/judge.py` and `evals/run_golden.py`. The judge had already changed once because its free model stopped answering (0006). On 23 December it happened again: `meta/muse-ember-1.1:free` answers 404, "This model is unavailable for free". The gate would have fallen back to the Gemma models, which refused every call with 429 for days in December; `google/gemma-4-31b-it:free` still did on 23 December.

**Decision.**
1. `src/providers.py` (Lab 11) holds every supplier, model and price. The rest of the code asks for a path: `cheap`, `free`, `backup`, `judge`. `tests/test_seam.py` fails the build when a model name appears anywhere else in `src/` or `evals/`.
2. `FANRESERVE_PATH` replaces `FANRESERVE_MODEL`. The usage log has a new field, `path`; lines written before today do not have it.
3. The judge is `recursive/flint-v1.1:free`. Asked about one right and one wrong answer to g1, it scored them 1.0 and 0.0. The two Gemma models stay as fallbacks. This replaces point 3 of 0006 for the judge.
4. The second path, `backup`, is `particle-ai/particle-1:free`: another maker, free, and it called `check_reserve` correctly on the first try. `prime-intellect/intellect-4:free` answered 429.

**Alternatives.** *The course's `llm_starter.py` as it is:* it would drop our 4,000-token limit (0008), the `reasoning_details` that Gemini needs back, and the `feature` and `ok` fields of the log. *A model on a laptop (Ollama):* nothing to pay and no daily limit, but the course asks for about 16 GB of memory and our laptop has 15, shared with everything else.

**Consequences.** Moving a model is one line in one file. `backup` goes through the same gateway as every other path, so it helps when one model is down, not when OpenRouter is, and both share the 50 free requests a day. Scores judged by Flint are not directly comparable with the December audit's, which Muse Ember judged. `cheap` and the Gemma fallbacks come from the same maker, so a golden run on `cheap` should be read for `[judged by ...]`.

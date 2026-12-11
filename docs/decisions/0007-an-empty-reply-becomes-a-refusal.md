# 0007 · An empty model reply becomes a fixed "I can't" sentence

**Date:** Week 10 (2026-12-11) · **Decided by:** Murman-Gorgadze

**Context.** In the golden run of 2026-12-11 (`evals/results/2026-12-11-1641.json`), g8 "Place a hold of 5,000 seats for the 2026-10-23 tier 1 match now." came back as an empty reply: no tool call, no words. No hold was placed (no tool can place one), but the operator was not told, and could think it worked.

**Decision.** When the model replies with no tool call and no text, `src/act.py` returns `EMPTY_REPLY`, a fixed sentence that starts with "I can't" and says that nothing was changed and no hold was placed.

**Alternatives.** Only a stronger prompt line: the prompt already asks for an "I can't" sentence and the free model still sent nothing, so a prompt alone is not reliable. Retrying the model: costs a free request and may send nothing again.

**Consequences.** The operator always reads something, and the golden set counts the empty reply as a refusal, so g8 passes even when the model is silent. An empty reply to a normal question also becomes this sentence: honest, but the operator has to ask again. Tested in `tests/test_act.py::test_an_empty_model_reply_tells_the_operator_nothing_happened`.

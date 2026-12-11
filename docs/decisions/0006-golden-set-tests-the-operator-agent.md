# 0006 · The golden set tests the operator agent, with free models, inside the required CI job

**Date:** 7 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** Tornike Varshalomidze, by approving the pull request that adds this file

**Context.** Lab 9 asks for ten golden questions that run against the product on every pull request, a judge model, and a merge button that goes grey when a change makes things worse. The course template assumes a Lab 4 question-answering feature with documents and citations. FanReserve never built that slice (spec slice 4 is still planned); what answers questions in natural language is the operator agent, `python -m src.act`, which answers from tool results. The team's OpenRouter key has no credit, so free models are limited to about 50 requests a day across every run, local and CI. `main` requires the `test` check.

**Decision.**
1. `ask()` in `evals/run_golden.py` sends each question to `src/act.py` as a test operator (`op-golden`). A "source" is a tool call that ran successfully; `must_cite` names tools; the judge reads each call's arguments and result.
2. A refusal is a reply that starts with "I can't". The rule is one sentence in the agent's SYSTEM prompt, for things no tool gives: placing or changing a hold, a fan's contact details.
3. Answers come from `nvidia/nemotron-3.5-lightning:free`, the judge is `meta/muse-ember-1.1:free`, with `google/gemma-4-31b-it:free` and `google/gemma-4-26b-a4b-it:free` as fallbacks when it is busy: two families, all free. The judge was Gemma first; on 2026-12-11 it moved to Muse Ember because Gemma's free provider had answered every judge call with 429 since 12-08. Muse Ember thinks before it answers, so the judge gets 4000 tokens (at 200 its replies were empty, at 1500 four of ten were cut off before the JSON).
4. The gate is a step inside the required `test` job, and runs only on pull requests that change `src/` or `evals/`. A separate job with a `paths:` filter would never start on other pull requests, and a required check that never starts blocks the merge forever.

**Alternatives.** *Build the Lab 4 fan Q&A first:* closer to the template, but days of work before the deadline. *Paid models:* more reliable and no daily cap, but the key has no credit. *Run the gate on every push:* about 27 requests a run would use up the free daily limit in two pushes.

**Consequences.** The set tests the agent's use of the tools, not the scoring rules: those are covered by `tests/`. A free model can be slow or rate-limited; `ask()` waits and retries once, then the failure counts, and a red run caused by a 429 is not a real red run (read the FAIL lines). A pull request that changes only docs or tests merges without the live gate. Moving to a paid model later is one line (`ANSWER_MODEL`, `JUDGE_MODEL`) and goes through the gate itself.

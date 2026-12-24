# 0015 · Code writes the plan's summary, not the model

**Date:** 24 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** In the first live run of the planner on the page, the holds were right but the model's closing text was not: it gave Tuesday 2026-10-27 as "Wed", showed raw `**` marks, ran far past the two or three sentences it was asked for, and still said the operator "will now review the plan" after the hold was placed.

**Decision.** `summary()` in `src/agent.py` writes the text from the same rules as the events table. It names the period that was checked, and any RESERVE event the model did not propose. The model ends with the word DONE. Its own words are shown only when it found no events or the period is unclear.

**Alternatives.** *A stricter prompt:* the model already had the rule and the right dates. *Checking the model's text, as `is_grounded()` does for the operator reason:* a wrong weekday has no wrong number in it.

**Consequences.** The summary is always in English, like the lines the operator approves; before, it was in the operator's language. The model still chooses which events to list, so a misread period is possible, but the operator can now see it.

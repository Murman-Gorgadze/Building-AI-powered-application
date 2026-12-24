# Paths

Written by `python -m evals.benchmark`. Do not edit by hand.

| PATH | MODEL | USD PER 1,000 QUESTIONS | GOLDEN SET | MEDIAN WAIT | MEASURED |
| --- | --- | --- | --- | --- | --- |
| backup | particle-ai/particle-1:free | no bill | 8/10 (2 unreachable) | 5.5 s | 2026-12-23 |

- `backup`: 2946 tokens in and 193 out per question, judged by `nvidia/nemotron-3.5-super-vl:free`. At the price of `cheap` (`google/gemini-3.8-flash`) the same tokens cost $3.23 per 1,000 questions.

Prices read from the supplier's list on 2026-12-23. Tokens, golden set and wait were measured live on the date in the last column; the wait includes the pause and retry after a busy supplier. "Unreachable" means the model or the judge never replied: those questions count as failed.

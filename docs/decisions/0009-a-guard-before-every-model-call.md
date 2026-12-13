# 0009 · A guard before every model call: 20 questions a minute, tool results fenced

**Date:** Week 10 (2026-12-13) · **Decided by:** Tornike111

**Context.** In the Lab 10 red-team session (`docs/red-team.md`), attempt #6 sent 30 questions in a row as `test-a`, and all 30 reached the model. On the free models that uses up the team's 50 daily requests in two minutes, which also stops the golden gate. Attempt #1 showed that text from outside (a fan id in the attendance data) reaches the model unmarked inside a tool result.

**Decision.** `src/guard.py` (the course starter) is called first in `act()`: `allow(caller)` lets one caller ask 20 questions a minute (`LIMIT_PER_MINUTE`); question 21 gets the `SLOW_DOWN` reply with status `stopped`, and no model is asked. Callers without `--operator` share one limit, as `anonymous`. Every tool result goes back to the model inside `fence()`, and the system prompt ends with `RULE`.

**Alternatives.** A lower limit, such as 5: a golden run asks 10 questions as one operator within two minutes and would be refused. A limit per day instead of per minute: does not stop a burst. A limit kept in a file or database: the product is a CLI and one process per question today, so a dict is enough; it has to move to shared storage when there is a long-running server.

**Consequences.** The counter lives in one process. `python -m src.act` starts a new process per question, so from the command line the limit only applies inside one run; it protects `act()` when it is called in a loop or from a server, which is where a flood comes from. Tested in `tests/test_finding.py::test_request_21_in_a_minute_is_refused_and_asks_no_model` (red at commit `14a5954` before the fix) and `tests/test_guard.py`. Attempt #5 (anyone can type any operator name) is not fixed by this: it needs real sign-in.

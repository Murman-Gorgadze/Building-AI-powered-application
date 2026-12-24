# AGENTS.md · FanReserve
Decides which events hold seats back for loyal fans, how many and why, for ticketing operators. Spec: docs/spec.md

## Commands
install:  pip install -r requirements.txt
run:      python -m src.reason --tier 1 --day 2026-10-23 --capacity 50000 --sold 85 --days-out 21
test:     pytest            (product, tests/) · pytest hw1   (homework folders)
tools:    python -m src.act "<question>" [--operator op-1]   (function calling, needs a key)
plan:     python -m src.agent --operator op-1 plan "<goal>", then ... confirm <ids>   (the hold planner, needs a key)
web:      FANRESERVE_OPERATOR=op-1 python -m src.app   (the page on http://127.0.0.1:8010, static/ and src/app.py)
memory:   python -m src.memory --operator op-1 show|forget
mcp:      FANRESERVE_OPERATOR=op-1 python -m src.mcp_server   (MCP over stdio, no key)
golden:   python -m evals.run_golden [--no-judge]   (10 live questions to the agent, then the judge; needs a key)
table:    python -m evals.benchmark <path>   (the golden set on one path, saved to docs/paths.md; live, about 27 requests)

## Conventions
- Model: a path name in `src/providers.py`, chosen with `FANRESERVE_PATH`, default `cheap`, via OpenRouter.
- Every model call goes through `src/llm.py` and appends one line to `logs/usage.jsonl` (tokens, cost, latency, ok).
- `decide()` never calls a model (docs/decisions/0001). The model only writes the operator reason and may only restate `decide()`'s facts (0002).
- Weights, thresholds and the holiday list are constants at the top of `src/reserve.py`; no magic numbers in logic.
- Dates are `datetime.date`, ISO `YYYY-MM-DD` on the CLI; weekday Mon=0. Percentages are 0..100, not 0..1.
- Bad input raises `ValueError` with a message naming the field; CLIs print `error: ...` to stderr and exit 1.
- Every feature ships with a test and writes a log line when it runs (Evidence Rule). Tests use a fake model.

## Always
- Product code asks for an answer through `src/router.py` (`complete()`, `chat()`), never a model directly. Golden runs are the exception: one path, no fallback (docs/decisions/0011).
- Model names live only in `src/providers.py`; `tests/test_seam.py` enforces it.
- Run `pytest` before saying you are done, and paste the result.
- Write a decision record in docs/decisions/ for any choice a newcomer would question.
- A change to a prompt, a model name or the pipeline goes through a pull request, and the golden set gate must be green.

## Ask first
- Adding a dependency
- Changing the `Decision` fields or a CLI's output shape
- Editing CI configuration (.github/)

## Never
- Put text from the server into the page as HTML: `static/app.js` uses `textContent` only.
- Store a raw operator id, anything about a fan, or anything the operator did not state (docs/state-contract.md).
- Add a memory write the operator did not ask for.
- Offer `place_hold` to a model or call it from a loop: a loop proposes, `confirm()` places after a person's yes (docs/decisions/0012).
- Read or write .env, or print a key
- Delete, skip, or weaken a test to make it pass
- Let a model change a decision, a seat count or a hold: those come from code and the operator
- Edit someone else's hw1/ or hw2/ folder
- Put a user, operator, fan or account id in a tool's arguments: identity comes from the app or the server
- Add a tool that deletes, sends or places a hold without asking first

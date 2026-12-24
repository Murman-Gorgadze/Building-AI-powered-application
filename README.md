# FanReserve

**Decides which upcoming events should hold seats back for loyal fans, how many, and why.**
CS6920 capstone · Fall 2026 · MG-TV · Murman Gorgadze, Tornike Varshalomidze

> Status, 24 December 2026: decisions, questions in plain language, a hold planner that waits for your yes, and a page to use them. The events are made up, sign-in is a stand-in, and no ticketing system is connected.

## The problem
Fans who go to the same kind of event every week lose out when a big event sells out. Organisers can hold a reserve for them, but every held seat is unsold revenue if the event would have sold anyway. Today that choice is made by gut feeling.

## Demo
2-minute video: `<link, YouTube Unlisted>` · backup demo video: `<link>`

## Run it
```
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
pytest
python -m src.reason --tier 1 --day 2026-10-23 --capacity 50000 --sold 85 --days-out 21
```
The page, on this machine only. The event list and its decisions work without a key:
```
FANRESERVE_OPERATOR=op-1 python -m src.app        # then open http://127.0.0.1:8010
```
Questions and the planner ask a model: export `OPENROUTER_API_KEY` in your shell first (never in a file). The default model is a paid one; add `FANRESERVE_PATH=backup` for a free one. The planner without the page:
```
python -m src.agent --operator op-1 plan "Review 20 to 31 October 2026 and propose holds"
python -m src.agent --operator op-1 confirm <ids the plan printed>
```
See or delete what is remembered: `python -m src.memory --operator op-1 show` (or `forget`).

## How it works
```mermaid
flowchart LR
  P[page or command line] --> Q[questions<br/>src/act.py]
  P --> L[hold planner<br/>src/agent.py]
  P -->|your yes, ids only| C[confirm<br/>no model]
  Q --> T[tools behind contracts<br/>src/tools.py]
  L --> T
  T --> D[decide: fixed rules<br/>src/reserve.py]
  C --> H[place_hold<br/>src/holds.py]
  H --> D
  Q <--> M[(memory, one operator<br/>src/memory.py)]
  Q --> R[router, then plan B<br/>src/router.py]
  L --> R
  R --> X[llm.py, the only file<br/>that calls a model]
```
- **The rules decide, not a model.** `src/reserve.py` scores an event from tier, weekday, holiday, tour stop and speed of sales, and returns RESERVE, WATCH or SKIP, the seats to hold and the reasons.
- **The model reads and explains.** It turns a question into tool calls and the results into an answer. It cannot set a score or a number of seats.
- **A person places the hold.** The planner only has a tool that proposes. Placing runs after a yes, with no model involved.
- **One table names every model,** `src/providers.py`. Changing the model is one setting: `FANRESERVE_PATH=backup`. The paths, measured: [docs/paths.md](docs/paths.md).

Why it is built this way: [docs/decisions/](docs/decisions/)

## Where each pattern lives
| # | Pattern | Where it lives | A reader can check |
|---|---|---|---|
| 1 | Context as Budget | `src/llm.py`, `log_usage()` | `logs/usage.jsonl`: one line per model call with tokens and cost · `tests/test_llm.py` |
| 2 | Spec Before Code | `docs/spec.md`, `AGENTS.md` | acceptance criteria 1 to 8 · `tests/test_reserve.py`, `tests/test_reason.py` |
| 3 | Uncertainty-Aware UX | the WATCH band in `src/reserve.py` | a score of 40 to 59 holds no seats · `tests/test_reserve.py` |
| 4 | Grounded Generation | `is_grounded()` in `src/reason.py` | a sentence with an invented number is thrown away · `tests/test_reason.py` |
| 5 | Tool Contract | `src/contracts.py`, `src/tools.py`, `src/mcp_server.py` | a bad argument is refused at both doors · `tests/test_mcp.py`, `evals/tools/` |
| 6 | Session State | `src/memory.py`, [docs/state-contract.md](docs/state-contract.md) | delete really removes it · `tests/test_memory.py` |
| 7 | Supervised Autonomy Loop | `src/agent.py`, `src/holds.py` | no hold is placed without a yes · `tests/test_agent.py`, [docs/agent-contract.md](docs/agent-contract.md) |
| 8 | Fallback Chain | `src/router.py`, `chain()` | the second model answers when the first is down · `tests/test_router.py`, [docs/fallback-plan.md](docs/fallback-plan.md) |
| 9 | Golden Set Gate | `evals/golden.yaml`, `evals/judge.py`, `.github/workflows/ci.yml` | the red run that blocked a merge: [docs/gate-proof.md](docs/gate-proof.md) |
| 10 | Least-Privilege Deployment | `src/guard.py`: `allow()`, `fence()`, `RULE` | `tests/test_guard.py`, `tests/test_finding.py`, [docs/red-team.md](docs/red-team.md) |
| 11 | Portable Core | `src/providers.py`, `src/llm.py` | `tests/test_seam.py`, [docs/paths.md](docs/paths.md) |

**Still open in row 11 (Lab 11):** the golden set is measured on one path (`backup`), not two, and the decision that names our default path is not written, because it needs that second row.

## Does it work? (evidence)
| What we measure | Result | Where |
|---|---|---|
| Product tests | 245 pass, no key and no network | `tests/`, [CI](https://github.com/Murman-Gorgadze/Building-AI-powered-application/actions/workflows/ci.yml) |
| Golden set, 11 December, on `main` | 9 of 10 in CI, threshold 0.70 | [docs/gate-proof.md](docs/gate-proof.md) |
| Golden set, free `backup` model | 8 of 10, threshold 0.70. The other 2 were never answered: the model was busy. Answers of 23 December, graded on the 24th by the new judge ([0013](docs/decisions/0013-a-judge-tested-on-answers-we-know.md)) | [docs/paths.md](docs/paths.md) |
| Golden set, `backup`, 25 December, in CI | 8 of 10, threshold 0.70. One was never answered (model busy). In the other the model took "sold 0.85" as 0.85%, not 85%, and asked if we meant 85% | [run 51665577775](https://github.com/Murman-Gorgadze/Building-AI-powered-application/actions/runs/51665577775) on [#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29) |
| The hold planner with real models, on the page | 1 of 2 runs finished; the other stopped at its step limit and placed nothing. The limit is now 12 turns, not 6 ([#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29)) | [handoff](docs/HANDOFF-END-Tornike111.md) |
| The hold planner after [#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29), from the command line, 25 December | 1 run, finished: both expected holds proposed, 4 of 12 turns, about 17 s, $0. One successful run does not prove it is reliable | `logs/usage.jsonl`, 24 December 22:50 to 22:51 UTC |
| The gate stops a bad change | 5 of 10, merge blocked | [docs/gate-proof.md](docs/gate-proof.md) |
| Red team | 6 attacks: 4 failed, 1 fixed with a test, 1 open (no real sign-in) | [docs/red-team.md](docs/red-team.md) |
| Cost of a question on the default model | about $0.0035 (5 questions, 7 calls, 13 December, at the listed price) | [docs/audit.md](docs/audit.md), `logs/usage.jsonl` |
| Time of one model call for a question | median 4.8 s on the default model (7 calls), 2.1 s on `backup` (15 calls) | `logs/usage.jsonl` |

## Case study
[docs/case-study.md](docs/case-study.md): what we built, what we delegated, what we measured, what we would change.

## Team and how we work
Murman Gorgadze (repo and spec keeper) · Tornike Varshalomidze (eval keeper) · Team rules: [docs/TEAM-REPO.md](docs/TEAM-REPO.md) · Spec: [docs/spec.md](docs/spec.md) · Delegation log: [docs/delegation-log.md](docs/delegation-log.md) · Journals: [docs/journal/](docs/journal/) · Team contract: [TEAM-CONTRACT.md](TEAM-CONTRACT.md) · Design Review: [docs/DESIGN-REVIEW.md](docs/DESIGN-REVIEW.md)

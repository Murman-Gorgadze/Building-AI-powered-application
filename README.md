# FanReserve

**Decides which upcoming events should hold seats back for loyal fans, how many, and why.**
CS6920 capstone · Fall 2026 · MG-TV · Murman Gorgadze, Tornike Varshalomidze

> Status: Week 9 (midterm period) · `decide()` and the grounded operator reason work and are tested. The tool contract, fan Q&A, ticket-photo attendance and operator agent are planned (`docs/spec.md`, Slices).

## The problem
Fans who go to the same kind of event every week lose out when a big event sells out. Organisers can hold a reserve for them, but every held seat is unsold revenue if the event would have sold anyway. Today that choice is made by gut feeling.

## Run it
```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest
python -m src.reason --tier 1 --day 2026-10-23 --capacity 50000 --sold 85 --days-out 21
```
To plan holds and approve them (needs a key; events are made up):
```
python -m src.agent --operator op-1 plan "Review 20 to 31 October 2026 and propose holds"
python -m src.agent --operator op-1 confirm <ids the plan printed>
```
The page: events with their decisions, the planner with its approval step, and questions with streamed answers. On this machine only:
```
FANRESERVE_OPERATOR=op-1 python -m src.app        # then open http://127.0.0.1:8010
```
The event list and its decisions work without a key or a model. See or delete what is remembered: `python -m src.memory --operator op-1 show` (or `forget`).

For a model-written reason, export `OPENROUTER_API_KEY` in your shell first (never in a file). Without it, the template reason is printed.

## How it works
`src/reserve.py` scores an event from tier, weekday, holiday, tour stop and sell-through speed, then returns RESERVE / WATCH / SKIP, the seats to hold and the reasons. No model is involved. `src/reason.py` asks a model, through `src/llm.py`, to turn those reasons into one sentence, and throws the sentence away if it contains any number the decision did not produce. Key decisions: [docs/decisions/](docs/decisions/)

Every model name is in one table, `src/providers.py`, and the rest of the code asks for a path by name. Changing the model is one setting: `FANRESERVE_PATH=backup python -m src.act "..."`. The paths, measured: [docs/paths.md](docs/paths.md).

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

**Not yet:** none.

## Does it work? (evidence)
| What we measure | Result | Where |
|---|---|---|
| Unit tests | 29 passing, no key needed | `tests/`, CI |
| HW1 golden questions | 3 / 3 pass, plus 3 extra checks | `hw1/Murman-Gorgadze/golden.md` |
| Golden set (model features) | planned for HW2 week | `evals/` |
| Cost per request | see log | `logs/usage.jsonl` |

## Team and how we work
Murman Gorgadze (repo and spec keeper) · Tornike Varshalomidze (eval keeper) · Team rules: [docs/TEAM-REPO.md](docs/TEAM-REPO.md) · Spec: [docs/spec.md](docs/spec.md) · Delegation log: [docs/delegation-log.md](docs/delegation-log.md) · Journals: [docs/journal/](docs/journal/) · Team contract: [TEAM-CONTRACT.md](TEAM-CONTRACT.md) · Design Review: [docs/DESIGN-REVIEW.md](docs/DESIGN-REVIEW.md)

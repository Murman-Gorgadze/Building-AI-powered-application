# Delegation log · FanReserve

One entry per delegation that mattered. HW1's own log is `hw1/Murman-Gorgadze/delegation.md`.

### Entry 1 · Team repo foundation and operator reason
- **Task:** the instructor's Milestone 1 follow-up: `TEAM-CONTRACT.md`, `docs/spec.md`, decisions 0001 to 0003, `src/llm.py` with a usage log, `src/reason.py` (spec AC7, AC8), and the Design Review placeholders.
- **Delegated to:** Claude Code (Opus 5.5), rung 3. Context: the instructor's feedback email, the course repo (`Lab-2` templates, `Lab-3/MILESTONE-1.md`, `Lab-4/templates/DESIGN-REVIEW.md`), this repo. Date: 18 November 2026.
- **Plan check:** the agent proposed building the HW1 fixes and the team files on two separate branches, so the HW1 pull request only touches `hw1/Murman-Gorgadze/`. Approved.
- **Came back wrong / found:**
  1. The old Design Review and spec priced the default model at $0.30 / $2.50 per million tokens. OpenRouter's models list on 18 November gives `google/gemini-3.8-flash` at $0.825 / $4.125. Corrected everywhere; `PRICES` in `llm.py` carries the date.
  2. The `HOLIDAYS_2026` sample missed most Georgian public holidays (Orthodox Easter, 19 January, 12 and 17 May, 28 August, 23 November). Extended in `src/reserve.py` and marked as written from the agent's knowledge: **still to be checked against matsne.gov.ge**.
  3. The reason text said "selling fast" for 1.5% a day. Now "steady sales" below +20 (`test_ac2_slow_sales_are_not_called_fast`).
  4. The agent created `.github/workflows/ci.yml` and added `openai` to `requirements.txt`, although the old AGENTS.md said not to touch CI and to ask before adding a dependency. Flagged in the pull request for the repo keeper to accept or revert.
- **Caught by:** running the CLIs; mutation runs; reading the live price; the AGENTS.md rules.
- **Decision:** kept, pending review by Tornike on the pull request.
- **AGENTS.md change:** v2. Commands, the "decide() never calls a model" rule, and "Ask first: editing CI configuration".
- **Cost:** one session; no paid model calls by the tests.

### Entry 2 · HW2 tool frame and `check_reserve` (Murman-Gorgadze)
- **Task:** HW2 product work: wrap `decide()` as the tool `check_reserve` (contract, registry, function-calling loop, MCP server), 7 golden cases in `evals/tools/Murman-Gorgadze.yaml`, `docs/tool-contracts.md`.
- **Delegated to:** Claude Code (Opus 5.5), rung 3. Context: `Lab-5/HOMEWORK.md`, `Lab-5/examples/campuspulse-tools/`, `Lab-7/HOMEWORK.md`, `Lab-8/templates/hw2-writeup.md`, this repo. First draft 20 November (parked), finished 25 November 2026.
- **Plan check:** the agent asked before every push, pull request and settings change; the journal lines were left for me to write.
- **Came back wrong / found:**
  1. Through the MCP door, the SDK silently dropped an extra `action: RESERVE` argument and ran the tool, and for `sold_pct: 150` it sent pydantic's raw error with a link to its docs. Found by calling the server by hand. Fixed: our contract is checked before the SDK's (`docs/decisions/0004`); 5 new tests in `tests/test_mcp.py` fail on the plain server.
  2. Refusals said only what was wrong. They now say what to do next (Lab 7), and the unknown-tool message lists the tools the caller can use.
  3. A manual run wrote `logs/tools.jsonl` into the repo. Deleted, and the file is now in `.gitignore`.
  4. The branch adds `pydantic`, `pyyaml` and `mcp` to `requirements.txt`. AGENTS.md says to ask first: asked, approved by me on 25 November.
  5. Found by Tornike in review, on Windows: `test_both_doors_send_the_same_refusal` failed with `pydantic` 2.13, which lists two errors in a different order on each door. CI (2.14) and my machine passed. Fixed by sorting the errors by field in `invalid_arguments()`; checked green on 2.12, 2.13 and 2.14.
- **Caught by:** calling the MCP server by hand; a mutation run (plain `MCPServer` → 5 failures); `git status` before committing; Tornike running `pytest` on his own machine.
- **Decision:** kept, pending review by Tornike on the pull request.
- **Cost:** two sessions; no paid model calls (the tests and the MCP run use no key).

### Entry 3 · HW2 `rank_loyal_fans` (Tornike111)
- **Task:** HW2 product work: wrap `rank_fans()` as the operator-only tool `rank_loyal_fans` on Murman's frame (contract, registry entry, MCP registration), made-up `data/attendance.json`, 5 golden cases in `evals/tools/Tornike111.yaml`, `tests/test_rank_loyal_fans.py`, `docs/tool-contracts.md` section, `docs/decisions/0005`.
- **Delegated to:** Claude Code (Opus 5.5), rung 3. Context: `Lab-5/HOMEWORK.md`, `Lab-5/templates/`, `Lab-8/HOMEWORK.md`, PR #9, this repo. Date: 25 November 2026.
- **Plan check:** the agent laid out the plan and the file list before writing; I create the branches, commits and pull requests myself, the agent only writes code.
- **Came back wrong / found:**
  1. The MCP door lists every tool to every client, so it cannot hide an operator-only tool the way `tools_for(None)` does. Kept Murman's "same tools through both doors" test; the MCP tool refuses at call time when the server has no `FANRESERVE_OPERATOR`. Written down as a known limit in `docs/tool-contracts.md`.
  2. `rank_fans()` had the loyalty rule as default arguments (90, 3). Moved to constants `LOYAL_WINDOW_DAYS` and `LOYAL_MIN_VISITS` at the top of `src/reserve.py` (AGENTS.md: no magic numbers), and left them out of the contract so the model cannot lower the bar (`docs/decisions/0005`).
- **Caught by:** mutation runs before committing: `operator_only=False` fails golden case `Tornike111:a1` and 3 other tests; dropping `extra="forbid"` fails 8 tests in `tests/test_rank_loyal_fans.py`.
- **Decision:** kept, pending review by Murman on the pull request.
- **Cost:** one session; no paid model calls (tests and golden cases use no key).

### Entry 4 · Lab 5 team tool `check_day`
- **Task:** catch up Lab 5: a team tool different from both HW2 tools, its contract, tests, MCP registration, golden cases, the two AGENTS.md lines, the Week 5 journal entry.
- **Delegated to:** Claude Code (Opus 5.5), rung 3. Context: `Lab-5/README.md`, `docs/tool-contracts.md`, this repo. Date: 25 November 2026. I chose the capability ("is this date busy?"); the agent chose the design.
- **Plan check:** the agent asked before every push, pull request and setup change.
- **Came back wrong / found:**
  1. A copy of the weekday and holiday rules inside the tool would have been able to drift from `decide()`. Instead the rules moved into `day_points()` in `src/reserve.py`, used by both; `test_agrees_with_the_scoring_rules` checks they match.
  2. Two tests listed the exact tools offered (`test_act.py`); they were updated to include `check_day`, not loosened.
- **Caught by:** `pytest` (141 product tests), reading the diff.
- **Decision:** kept, pending review by Tornike on the pull request.
- **Cost:** one session; no paid model calls.

### Entry 5 · Lab 9 golden set gate (Milestone 2, Part A)
- **Task:** catch up Lab 9 from the "no golden set" row: ten golden questions in the 3 · 2 · 2 · 2 · 1 mix for the operator agent, `evals/judge.py`, `evals/run_golden.py`, `tests/test_judge.py`, the gate step in CI, `docs/gate-proof.md`, a first draft of `docs/audit.md`.
- **Delegated to:** Claude Code (Opus 5.5), rung 3. Context: `W9/Lab-9/` in the course repo (README, templates, CampusPulse example), this repo. Date: 7 December 2026. I chose what the set tests (the agent), the models (free) and that the gate runs only on prompt and pipeline changes.
- **Plan check:** the agent asked before every push, pull request and settings change.
- **Came back wrong / found:**
  1. <what you noticed when you read the diff or the first live run>
  2. <...>
- **Caught by:** <pytest, the first live run, reading the FAIL lines, ...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** <requests used on the free models; $0>

### Entry 6 · Lab 11 Portable Core
- **Task:** one table for every model name, the seam test, a second path, the golden set measured per path, the README pattern map.
- **Delegated to:** Claude Code (Opus 5.6). Context: `Lab-11/` in the course repo, this repo. Date: 23 December 2026.
- **Plan check:** local branch only; the agent asks before every push, issue, pull request and settings change.
- **Came back wrong / found:**
  1. The free judge model had been withdrawn (404), so the merge gate was one busy fallback away from failing every pull request. Found by asking it one question before writing any code; replaced (`docs/decisions/0010`).
  2. <what you noticed when you read the diff>
- **Caught by:** the seam test, red on the old code (`evals/judge.py`, `evals/run_golden.py`) and green after the move; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** free models only, $0.

### Entry 7 · Lab 8 Fallback Chain
- **Task:** `src/router.py` in front of both model features, its tests, the fallback plan.
- **Delegated to:** Claude Code (Opus 5.6). Context: `Lab-8/` in the course repo, this repo. Date: 23 December 2026.
- **Plan check:** local branch only; the agent asks before every push, issue, pull request and settings change.
- **Came back wrong / found:**
  1. The course starter would have stopped on a withdrawn model (404, seen on 23 December) or a key without credit (402, not seen yet) (`docs/decisions/0011`).
  2. <what you noticed when you read the diff>
- **Caught by:** `tests/test_router.py`; the router was broken on purpose in four ways and the tests failed each time; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** free models only, $0.

### Entry 8 · Lab 7 Supervised Autonomy Loop
- **Task:** a planner that reviews a period and proposes holds, and a separate step that places them after the operator's yes.
- **Delegated to:** Claude Code (Opus 5.6). Context: `Lab-7/` in the course repo, this repo. Date: 23 December 2026.
- **Plan check:** local branch only; the agent asks before every push, issue, pull request and settings change.
- **Came back wrong / found:**
  1. The starter keeps the model away from the real tool with one check; here the model is never offered it (`docs/decisions/0012`).
  2. <what you noticed when you read the diff>
- **Caught by:** `tests/test_agent.py`; the approval step was broken on purpose in five ways and the tests failed each time; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** one live planner run on `cheap`, by mistake instead of a free path: 4 calls, about $0.011 by our price table; OpenRouter showed no charge.

### Entry 9 · A judge that can be trusted
- **Task:** replace the judge picked earlier the same day, and grade the saved answers again.
- **Delegated to:** Claude Code (Opus 5.6). Date: 23 December 2026. I chose to stay on free models.
- **Came back wrong / found:**
  1. The agent had picked the first judge after two easy answers. The new one was tested on right and wrong answers whose verdict was known (`docs/decisions/0013`).
  2. The 15 second limit in the new router would not have worked: the SDK's timeout does not stop a connection that is kept open. Fixed, with a test.
  3. <what you noticed when you read the diff>
- **Caught by:** reading the answers behind a 3/10 score; the latency column of `logs/usage.jsonl`; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** free models only.

### Entry 10 · Lab 6 Session State
- **Task:** streamed answers, a memory with scope, lifetime and deletion, and local web endpoints.
- **Delegated to:** Claude Code (Opus 5.6). Context: `Lab-6/` in the course repo, my HW2 journal for Week 6 (what FanReserve should remember). Date: 23 December 2026.
- **Plan check:** local branch only; the agent asks before every push, issue, pull request and settings change.
- **Came back wrong / found:**
  1. The audit's sentence "the operator's question is not stored anywhere" is no longer true inside a conversation; written down in `docs/state-contract.md`.
  2. <what you noticed when you read the diff>
- **Caught by:** `tests/test_memory.py` and `tests/test_stream.py`; the code was broken on purpose in six ways and the tests failed each time; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** no paid calls. Streaming, a follow-up question and memory were tried with real free models on 24 December and worked.

### Entry 11 · The demo page
- **Task:** one page for the demo: events with their decisions, the planner with a tick box for each hold, questions with streamed answers, and what FanReserve remembers.
- **Delegated to:** Claude Code (Opus 5.6). Date: 23 December 2026.
- **Plan check:** local branch only; the agent asks before every push, issue, pull request and settings change.
- **Came back wrong / found:**
  1. <what you noticed when you used the page>
- **Caught by:** `tests/test_app.py`; the page was used in a real browser with a stand-in for the model; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** no model calls on 23 December. First used with real free models on 24 December: entry 12.

### Entry 12 · First live runs of the page, and the plan's summary
- **Task:** grade the saved golden answers again, use the page with real models, fix what was wrong in the planner's text.
- **Delegated to:** Claude Code (Opus 5.6). Date: 24 December 2026.
- **Plan check:** the agent asked before the live runs and before the fixes; I asked for the push.
- **Came back wrong / found:**
  1. The model's summary of a plan gave a Tuesday as "Wed" and showed raw `**` marks. Code writes it now (`docs/decisions/0015`).
  2. The live check after that fix did not finish: one tool call per turn, and the planner stopped at its limit of 6 turns. Not fixed yet.
  3. <what you noticed when you read the diff>
- **Caught by:** using the page with a real model; the offline tests had passed both times; <...>
- **Decision:** <kept / changed>, pending review by Tornike on the pull request.
- **Cost:** 43 calls on free models, 16 of them refused because the model was busy; $0.

### Entry 13 · The planner's step limit, and the documents for the Repository Review
- **Task:** finish what the end of semester handoff left open: the planner's limit of 6 turns ([#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29)), then check the case study and the README against the repo.
- **Delegated to:** Claude Code (Opus 5.6). Context: `docs/HANDOFF-END-Tornike111.md`, the course repo, this repo. Date: 25 December 2026.
- **Plan check:** the agent asked before the push and the pull request, and I said yes. It then pushed the branch and opened [#29](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/29) itself, although `docs/TEAM-REPO.md` section 4 says the agent never pushes. We saw that afterwards; from then on I push.
- **Came back wrong / found:**
  1. The agent first advised turning off the required approval on `main`. The course guide asks for that rule, so it stays.
  2. The case study said the delegation log covers every piece of work. The red-team session of 13 December has no entry.
  3. On Windows two web tests fail now and then: the server refuses a request without reading its body. Found on `main` too. Not fixed yet.
  4. In my live run of 25 December the planner needed 4 turns, so the new prompt helped and the higher limit was not needed. The agent's first computer could not make real model calls: Windows blocked a file the `openai` package needs.
  5. One good live run does not prove that the planner is reliable.
- **Caught by:** a new test that fails with 6 turns and passes with 12; reading the course guide; running the tests on Windows; running the planner live myself
- **Decision:** kept, pending review by Murman on the pull request.
- **Cost:** one run of the live gate and one live plan (5 requests), on free models; $0.

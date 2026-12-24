# End of semester handoff · for Tornike111

From Murman-Gorgadze, 24 December 2026. Written by Claude Code from the repo, the logs and today's live runs. The older handoffs in this folder are finished; this one replaces them.

Branch: **`slice-readme-case-study`**. It holds everything below, so you need no other branch. There is no pull request yet.

## The short version

- Labs 6, 7, 8 and 11, the demo page, a new README and a draft case study are built. **None of it is on `main`**, and none of it has been reviewed by a person yet.
- The labs were done late, on 23 December, not in their weeks.
- 245 product tests pass, but they all use a stand-in model. With real models the questions work. **The hold planner is not reliable yet: on the page it finished one live run out of two.**
- The free models are often busy. Today `backup` refused 16 of its 20 calls.

## What was done

| What | Where | Tried with a real model? |
|---|---|---|
| Lab 11: every model name in one table | `src/providers.py`, `docs/paths.md` | Yes, but only one path is measured (`backup`) |
| Lab 8: a second model answers when the first is down | `src/router.py`, `docs/fallback-plan.md` | Yes, today: `free` answered all 16 times `backup` was busy |
| Lab 7: a planner that proposes holds, a person approves | `src/agent.py`, `src/holds.py`, `docs/agent-contract.md` | Partly, see problem 1 |
| Lab 6: conversations, streamed answers, memory you can delete | `src/memory.py`, `src/app.py`, `docs/state-contract.md` | Yes, today |
| Demo page | `static/`, `src/app.py` | Yes, today, in Chrome |
| A new judge, because the old free one was withdrawn | `evals/judge.py`, decision 0013 | Yes |
| The plan's summary written by code (a model wrote a wrong weekday) | `summary()` in `src/agent.py`, decision 0015 | **No.** Tests and a stand-in model only |
| README and case study | `README.md`, `docs/case-study.md` | The case study is an AI draft. Both of us must check it |

**Golden set: 8 of 10** on `backup` (threshold 0.70), `evals/results/2026-12-24-1050.json`. Read it with care:
- The answers are from 23 December. Only the grading was done again on the 24th, because the first judge marked right answers wrong and gave 3 of 10.
- g5 and g8 failed because the model was busy and never answered. So we have **not** seen how `backup` handles g8, "place a hold now", which should be refused.
- It is not comparable with the 9 of 10 of 11 December: that was another model and another judge.

## Known problems

1. **The planner can run out of steps.** It has 6 model turns. When the model makes one tool call per turn, our 4 events need about 8. Today's second run stopped there: no plan, nothing placed, so it failed safely, but it would look bad on Demo Day. Proposed fix: allow 12 turns and ask the model to check all events in one turn. **Not done: it changes rule 4 of `docs/agent-contract.md`, and Murman has not decided yet.**
2. **Slow.** A finished plan took 51 seconds. Answers took 4 to 16 seconds, and then the text appears almost at once, so the streaming is hard to see.
3. **Thin answers.** Asked "how busy is 24 October, and why?", the model said only "Saturday, 22 points".
4. **The default path, `cheap`, is a paid model.** On 23 December one live run used it by mistake. For free runs always set `FANRESERVE_PATH=backup`.
5. **No real sign-in** (red-team attempt 5). The events are made up, and the scoring weights were never tested against real sales.

## What you need to do

1. **Review the branch.** It is large (Labs 6, 7, 8, 11 and the page together). Start with `src/agent.py`, `src/holds.py` and `src/router.py`, then try the page:
   ```
   git fetch && git switch slice-readme-case-study
   pip install -r requirements.txt && pytest
   export OPENROUTER_API_KEY=...        # your own key, in the shell only, never in a file
   FANRESERVE_PATH=backup FANRESERVE_OPERATOR=op-1 python -m src.app      # http://127.0.0.1:8010
   ```
2. **Approve and merge the pull request** once Murman opens it. `main` needs one approval and a green `test` check.
   - The pull request starts the live golden gate, about 27 of the 50 free requests a day of the key in the repo secret. Every new push to it starts the gate again, so push fixes together.
   - The gate can go red only because the free model is busy. Read the FAIL lines before you change any code.
3. **Your journal.** `docs/journal/` has no file from you. Write it yourself.
4. **The case study.** Check every sentence with Murman and rewrite the last section in your own words.

## What Murman needs to do

- Decide the planner's step limit (problem 1).
- Open the pull request, on a day with a fresh quota (it resets at 04:00 Tbilisi).
- Journal: `docs/journal/Murman-Gorgadze.md` stops at Week 5.
- Fill the `<...>` blanks in `docs/delegation-log.md`, entries 5 to 12.

## What we need to do together

- **After the merge, tags on `main`,** only with green CI: `lab6-streaming-state`, `lab7-agent-loop`, `lab8-optimization`, `lab11-portable`.
- **The 2-minute video and a backup demo video.** The README links are still blank. With free models this busy, the backup video matters.
- **Lab 12:** the pitch's first sentence (one person, one bad moment, no product name), and who talks, who drives the demo and who switches the path. The one who talks must not be the one who drives.
- **Decide on slices 4 (fan Q&A) and 5 (ticket photos)** in `docs/spec.md`: build them, or write that we dropped them.
- **Dates on Teams:** the quiz on Weeks 8 to 12, Demo Day, the Repository Review. We have not written them down here.

## Still to run, when there are free requests

| What | Requests | Note |
|---|---|---|
| One live plan on the page, after the step limit is decided | 8 to 12 | also the first real test of the new summary |
| Full golden run on `backup` | about 27 | would test g5 and g8. The pull request's gate does the same run |
| A second path (`free`) for `docs/paths.md` | about 27 | needs a judge not made by NVIDIA, and Gemma was busy all day on the 23rd. After it, choose the default path |
| Lab 8 before and after table | not estimated | `docs/measurements.md` and `evals/measure.py` do not exist yet. Not graded |

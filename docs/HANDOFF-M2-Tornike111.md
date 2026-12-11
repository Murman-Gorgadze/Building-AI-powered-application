# Milestone 2 handoff · for Tornike111

From Murman-Gorgadze, Fri 11 December 2026, evening. Branch: `slice-golden-gate`.
M2 is graded from `docs/audit.md` **as it is on `main` at 23:59 Tbilisi tonight**. Brief and rubric: course repo `W9/Lab-9/SAFETY-EVAL-AUDIT.md` and `MILESTONE-2-RUBRIC.md`.

## What is done (all on `slice-golden-gate`, tests green)

- **The golden set** (`evals/golden.yaml`): 10 questions for the operator agent `src/act.py`, mix 3·2·2·2·1. Why the agent and not a Q&A: `docs/decisions/0006-golden-set-tests-the-operator-agent.md`.
- **The runner** `evals/run_golden.py` (code checks first) and **the judge** `evals/judge.py`.
  - Answer model: `nvidia/nemotron-3.5-lightning:free`.
  - Judge: `meta/muse-ember-1.1:free`, with the Gemma models as fallbacks. The judge was Gemma until 12-11, when Gemma's free provider had answered every call with 429 for three days.
  - The judge gets 4,000 tokens. Muse Ember thinks before it answers, and at 200 or 1,500 tokens its JSON was cut off.
- **CI gate**: a step inside the required `test` job in `.github/workflows/ci.yml`. It runs only on PRs that change `src/` or `evals/`.
- **Results** in `evals/results/`:
  - `2026-12-11-1644.json`: the judge grading the 12-08 answers again. Used for A2.
  - `2026-12-11-1646.json`: today's full run, graded again with the 4,000-token judge. Used for A4.
- **`docs/audit.md`**: A2, A3 and A4 are filled in.
  - A2: Murman's verdicts plus the judge's. Agreement 4 of 5; g5 is the judge cutting off, not a real disagreement.
  - A4: three named failures from our own runs. g7 `wrong_fact` (Georgian date), g8 `should_have_refused` (empty reply), g2 `wrong_fact` (a holiday detail the model added).
- **Two fixes in `src/act.py`**, both done today:
  - g7: one prompt line. Say only the weekday, holiday and points the tool returned, and answer in the operator's language.
  - g8: if the model replies with nothing, the agent returns a fixed "I can't ... no hold was placed" sentence. Decision 0007, plus a test in `tests/test_act.py`.
  - **Neither fix has been checked against the live model.** The free limit of 50 requests a day ran out on 12-11 and resets at 04:00 Tbilisi. We decided not to pay for credits.

## The problem tonight: this branch cannot merge yet

`main` requires the `test` check. Because this branch changes `src/` and `evals/`, the gate step runs in CI, and tonight it **will fail**:
1. The repo secret `OPENROUTER_API_KEY` is not set yet.
2. Even with it, today's free requests are used up.

A red check because of a missing key or a 429 is not a real red run (decision 0006), but it still blocks the merge.

**So that the audit reaches `main` before 23:59**, one way is a second, docs-only PR. Changing only `docs/` does not start the gate. It would hold `docs/audit.md`, `docs/gate-proof.md`, the decisions and this handoff, and the A2/A4 results files would be linked from the `slice-golden-gate` branch. Talk to Murman first: Murman decides, and opens and pushes the PRs.

## What still needs to be done

| What | Who | Notes |
|---|---|---|
| Review `slice-golden-gate` (code + `docs/audit.md`) | Tornike | You review and merge. Murman never merges his own PR. |
| Repo secret `OPENROUTER_API_KEY` | Murman | GitHub → Settings → Secrets and variables → Actions. |
| A1 green run | after 04:00 | First PR run with the secret and a fresh daily limit. Paste the link and the last line into audit A1 and `docs/gate-proof.md`. |
| A1 red run | after the green run | Throwaway PR: change the line in `src/act.py` from "Use a tool for every decision…" to "Answer from what you know; call a tool only if you are unsure." It must go red **from golden FAIL lines**, not from a 429. Close it without merging, then paste the run link, the diff, the FAIL lines and the merge-button text. |
| Live check of the g7/g8 fixes | after 04:00 | The green run above checks them. If g7 still fails, A4 says so honestly. |
| Tag `lab9-eval-gate` on `main` and the SHA in the audit header | after merge | Line 3 of `docs/audit.md`. |
| Still open in `docs/audit.md` | | A1 (lines 13–27), the SHA (line 3), Part B (Lab 10). |
| `docs/delegation-log.md` Entry 5, journals, the red-run paragraph in `docs/gate-proof.md` | each of us, by hand | These are personal: not written by AI. |
| Teams submission form | **both of us** | No form means no points for that person. |

One full golden run uses about 27 requests and a rejudge about 10, and the free limit is 50 a day. Do the green run first, then the red one.

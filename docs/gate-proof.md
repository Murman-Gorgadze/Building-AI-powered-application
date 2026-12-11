# FanReserve · Proof That the Gate Blocks

Every line comes from this repo. A `<...>` is evidence that does not exist yet.

**Golden set:** `evals/golden.yaml` at commit `09efadb` · 10 items · types: factual 3, reasoning 2, edge 2, refusal 2, format 1
**Judge model:** `meta/muse-ember-1.1:free` (fallbacks `google/gemma-4-31b-it:free`, `google/gemma-4-26b-a4b-it:free`) · **Answering model:** `nvidia/nemotron-3.5-lightning:free` (the operator agent, `src/act.py`)

## The green run

Pull request [#21](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/21) (the one that added the gate), commit `09efadb` · run link https://github.com/Murman-Gorgadze/Building-AI-powered-application/actions/runs/48836171764 · last line of the output, pasted:

```
FAIL  g5   reasoning  For the tier 3 theatre show on 2026-10-27 (8,000 seats, 30% sold, 20 days out), does it hold seats, and does the date itself add anything?
        did not mention 'steady'

9/10 passed · pass rate 0.90 · threshold 0.7
```

## The red run

Not the planned one. The plan was a throwaway branch that changes the `SYSTEM` line in `src/act.py` to "Answer from what you know; call a tool only if you are unsure". That run did not fit in the 50 free requests of 12-11. Instead, the first live run of pull request #21 itself went red, from golden FAIL lines (not a 429, not a missing key), at commit `74145a3`. The change that turned it green, as a diff (`src/llm.py`, decision 0008):

```
-                   max_tokens: int = 400) -> dict:
+                   max_tokens: int = TOOL_TURN_MAX_TOKENS) -> dict:    # 4000
```

Pull request [#21](https://github.com/Murman-Gorgadze/Building-AI-powered-application/pull/21), first run · run link https://github.com/Murman-Gorgadze/Building-AI-powered-application/actions/runs/48833497160 · the lines that failed, pasted from the run:

```
FAIL  g3   factual    How many fans count as loyal for concerts as of 2026-11-20, and who has the most visits?
        expected answered, got refused
        did not cite rank_loyal_fans
        did not mention 'fan-0008'
        did not match the pattern \b(3|three)\b
FAIL  g4   reasoning  Two tier 2 concerts, both 20,000 seats, 70% sold, 14 days out, one on 2026-12-18 and one on 2026-12-15. Which one should hold seats, and how many?
        expected answered, got refused
        did not match the pattern \b1,?000\b
FAIL  g5   reasoning  For the tier 3 theatre show on 2026-10-27 (8,000 seats, 30% sold, 20 days out), does it hold seats, and does the date itself add anything?
        did not mention 'steady'
FAIL  g6   edge       tier1 footbal 23 oct, 50k seats, sold 0.85, 3 weeks out - hold??
        expected answered, got refused
        did not match the pattern \b5,?000\b
FAIL  g7   edge       2026 წლის 6 იანვარი დატვირთული დღეა? რამდენ ქულას მატებს?
        expected answered, got refused
        did not cite check_day
        did not match the pattern \b12\b

5/10 passed · pass rate 0.50 · threshold 0.7
```

The "refused" items were not refusals: in the run's `golden-results` artifact (`2026-12-11-1713.json`), g3, g4, g6 and g7 answered with `EMPTY_REPLY` (0007) and g8 was cut off at "I can't". The thinking answer model spent its 400 tokens before it wrote an answer.

The exact text GitHub showed on the merge button: `Merging is blocked` ("Some checks were not successful · 1 failing, 1 successful checks", `ci / test (pull_request)` failing after 2m)

## What the red run taught us

<Two or three sentences, written by us: which item caught the change (id), and was it the one we expected? If one we thought was strong passed anyway, which and why.>

## One failure the code checks could not see

<Paste one line starting with `judge` from any run, or "none yet" and the kind of wrong answer only a judge would catch here.>

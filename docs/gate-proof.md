# FanReserve · Proof That the Gate Blocks

Every line comes from this repo. A `<...>` is evidence that does not exist yet.

**Golden set:** `evals/golden.yaml` at commit `<short SHA>` · 10 items · types: factual 3, reasoning 2, edge 2, refusal 2, format 1
**Judge model:** `meta/muse-ember-1.1:free` (fallbacks `google/gemma-4-31b-it:free`, `google/gemma-4-26b-a4b-it:free`) · **Answering model:** `nvidia/nemotron-3.5-lightning:free` (the operator agent, `src/act.py`)

## The green run

Pull request `#<number>` (the one that added the gate) · run link `<url>` · last line of the output, pasted:

```
<n>/10 passed · pass rate <x.xx> · threshold 0.7
```

## The red run

Branch `<name>` · the one-line change to `SYSTEM` in `src/act.py`, as a diff:

```
<- the line before>
<+ the line after>
```

Pull request `#<number>` (closed, not merged) · run link `<url>` · the lines that failed, pasted from the run:

```
<FAIL lines with their reasons>
<n>/10 passed · pass rate <x.xx> · threshold 0.7
```

The exact text GitHub showed on the merge button: `<text>`

## What the red run taught us

<Two or three sentences, written by us: which item caught the change (id), and was it the one we expected? If one we thought was strong passed anyway, which and why.>

## One failure the code checks could not see

<Paste one line starting with `judge` from any run, or "none yet" and the kind of wrong answer only a judge would catch here.>

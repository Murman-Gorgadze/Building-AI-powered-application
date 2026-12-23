# 0013 · The judge is chosen on answers whose verdict we know, and never grades its own maker

**Date:** 23 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** Decision 0010 made `recursive/flint-v1.1:free` the judge after two short answers. In the first full run it used all 4,000 tokens on thinking in three of seven answers and gave no score, called a correct Georgian answer wrong, and marked another down for saying that no seats were held. The run said 3/10 about the judge, not about the model.

**How the new one was chosen.** Seven free models were asked about answers with a known verdict: the correct ones from the run of 23 December, a wrong Georgian answer saved on 11 December, and one correct answer with its seat count changed from 5,000 to 7,500. Five were busy (429). `nvidia/nemotron-3-ultra-550b-a55b:free` called the correct Georgian answer wrong. `nvidia/nemotron-3.5-super-vl:free` was right about every answer it scored, but one reply had broken JSON and the longest answer, g4, used all 4,000 tokens on thinking, as Flint had. With JSON required and thinking set to low, it gave the right verdict on g4, on the correct Georgian answer and on both wrong ones.

**Decision.**
1. The judge is `nvidia/nemotron-3.5-super-vl:free`, asked for a JSON reply and to think little (`EFFORT`). This replaces point 3 of 0010.
2. A judge never grades its own maker's answers (`judges()` in `evals/judge.py`). So the golden gate now asks the `backup` path, by Particle AI, instead of `free`, which is also NVIDIA's.
3. A judge gets 120 seconds and a product model 15, counted by our own clock (`_within()` in `src/llm.py`). The SDK's timeout did not stop a judge call that ran 202 seconds, because the connection stayed open.

**Alternatives.** *A paid judge:* probably steadier, but the team has no credit. *Keeping `free` in the gate with a Gemma judge:* Gemma was busy again on 23 December.

**Consequences.** Answers on `free` and on `cheap` are graded by a different judge than answers on `backup`, or by none when Gemma is busy, so compare scores only when the table names the same judge. Scores from before today were given by other judges. Free models come and go: before the next change of judge, repeat this test instead of trying two answers.

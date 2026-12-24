# 0011 · A withdrawn or unpaid model counts as down, and golden runs skip the chain

**Date:** 23 December 2026 · **Proposed by:** Murman Gorgadze · **Agreed by:** pending review of the pull request that adds this file

**Context.** The Lab 8 starter tries the next model after a timeout, a dropped connection, a 429 or a 5xx, and raises everything else as our own bug. Two failures are not on that list: 404, when a free model is withdrawn (it happened to our judge on 23 December), and 402, when a key has no credit for a paid model. We have not seen a 402 yet: on 23 December `cheap` answered four calls on a key that OpenRouter showed with no credit. We do not know why, so we do not rely on it.

**Decision.**
1. `temporary()` in `src/router.py` also moves on after 402 and 404. 400, 401 and 403 are still raised.
2. The golden set and the benchmark call one path directly (`one_path()` in `evals/run_golden.py`), never the chain.
3. An assistant turn remembers which path wrote it, and `src/llm.py` sends `reasoning_details` back only to that path, because plan B can take over in the middle of a tool conversation.

**Alternatives.** *The starter's list as it is:* a demo on a key without credit would stop at the first question. *Golden runs through the chain:* closer to what the operator gets, but a busy model would be scored with another model's answers.

**Consequences.** A typo in a model name is also a 404, so it would be hidden behind plan B. It is still visible: every failed attempt is a line in `logs/router.jsonl` with its status, and a golden run on that path fails. A missing key is not "down": every path uses the same one.

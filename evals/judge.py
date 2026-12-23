"""The judge (Week 9): a second model reads an answer against its sources and gives a score.

Code checks come first and are free (evals/run_golden.py, score()). The judge is only asked
about answers that already passed them, and only one narrow question: is every claim supported?
From Lab-9/templates/judge_starter.py. FanReserve has no Lab 8 one_call(), so the judge goes
through src/llm.chat() like every other model call and gets its own line in logs/usage.jsonl.
"""
from __future__ import annotations

import json
import re

from src import llm, providers

JUDGE_PATH = "judge"                           # path names from src/providers.py; the model names live there
# Asked only when the one before could not be reached. Why this judge: docs/decisions/0013.
FALLBACKS = ("judge-2", "judge-3")
MAX_TOKENS = 4000   # the judges think before they answer: at 200 a reply was empty, at 1500 4 of 10 were cut off
EFFORT = "low"      # without it a long answer (g4) used all 4000 tokens on thinking and got no score (0013)
TIMEOUT_S = 120     # good replies took 5 to 39 s; a judge that thinks for three minutes is not coming back with a score
THRESHOLD = 0.70                               # the course standard; raise it later, never lower it

SYSTEM = "You are a strict grader. Reply with JSON only."

RUBRIC = """You are grading an answer from FanReserve, an assistant that tells ticketing operators which events should hold seats back for loyal fans, using the results of its scoring tools.
Question: {question}
Sources the assistant was given:
{sources}
Answer: {answer}
Is every claim in the answer supported by the sources? Score from 0 to 1.
Reply with JSON only, like {{"score": 0.0, "reason": "one sentence"}}"""


def judges(answered_by: str | None = None) -> list[str]:
    """The judges that may grade this path's answers: never one from the same maker."""
    return [p for p in (JUDGE_PATH, *FALLBACKS) if providers.maker(p) != providers.maker(answered_by)]


def judge(question: str, sources: str, answer: str, chat=llm.chat) -> tuple[float, str]:
    prompt = RUBRIC.format(question=question, sources=sources or "(none)", answer=answer)
    for path in judges():
        try:
            reply, _ = chat(SYSTEM, prompt, feature="judge", max_tokens=MAX_TOKENS, path=path,
                            timeout=TIMEOUT_S, json_reply=True, effort=EFFORT)
            break
        except llm.LLMUnavailable as err:
            failed = err
    else:
        return 0.0, f"the judge could not be reached ({failed})"         # no evidence is not a pass
    by = "" if path == JUDGE_PATH else f" [judged by {path}]"
    found = re.search(r"\{.*\}", reply or "", re.S)                       # the JSON object in the reply
    try:
        data = json.loads(found.group(0))
        return max(0.0, min(1.0, float(data["score"]))), str(data["reason"]) + by
    except (AttributeError, KeyError, TypeError, ValueError):
        return 0.0, "the judge's reply could not be read" + by

"""The judge (Week 9): a second model reads an answer against its sources and gives a score.

Code checks come first and are free (evals/run_golden.py, score()). The judge is only asked
about answers that already passed them, and only one narrow question: is every claim supported?
From Lab-9/templates/judge_starter.py. FanReserve has no Lab 8 one_call(), so the judge goes
through src/llm.chat() like every other model call and gets its own line in logs/usage.jsonl.
"""
from __future__ import annotations

import json
import re

from src import llm

JUDGE_MODEL = "meta/muse-ember-1.1:free"       # Meta; the answers come from NVIDIA's Nemotron (run_golden.ANSWER_MODEL)
# Asked only when the one before could not be reached. Never the answering model's family.
# 2026-12-11: the Gemma models were the judge until their free provider answered every call with 429
# from 12-08 to 12-11; Muse Ember answered at once and scored both a right and a wrong answer correctly.
FALLBACKS = ("google/gemma-4-31b-it:free", "google/gemma-4-26b-a4b-it:free")
MAX_TOKENS = 4000   # Muse Ember thinks before it answers: at 200 its reply was empty, at 1500 4 of 10 were cut off
THRESHOLD = 0.70                               # the course standard; raise it later, never lower it

SYSTEM = "You are a strict grader. Reply with JSON only."

RUBRIC = """You are grading an answer from FanReserve, an assistant that tells ticketing operators which events should hold seats back for loyal fans, using the results of its scoring tools.
Question: {question}
Sources the assistant was given:
{sources}
Answer: {answer}
Is every claim in the answer supported by the sources? Score from 0 to 1.
Reply with JSON only, like {{"score": 0.0, "reason": "one sentence"}}"""


def judge(question: str, sources: str, answer: str, chat=llm.chat) -> tuple[float, str]:
    prompt = RUBRIC.format(question=question, sources=sources or "(none)", answer=answer)
    for model_id in (JUDGE_MODEL, *FALLBACKS):
        try:
            reply, _ = chat(SYSTEM, prompt, feature="judge", max_tokens=MAX_TOKENS, model_id=model_id)
            break
        except llm.LLMUnavailable as err:
            failed = err
    else:
        return 0.0, f"the judge could not be reached ({failed})"         # no evidence is not a pass
    by = "" if model_id == JUDGE_MODEL else f" [judged by {model_id}]"
    found = re.search(r"\{.*\}", reply or "", re.S)                       # the JSON object in the reply
    try:
        data = json.loads(found.group(0))
        return max(0.0, min(1.0, float(data["score"]))), str(data["reason"]) + by
    except (AttributeError, KeyError, TypeError, ValueError):
        return 0.0, "the judge's reply could not be read" + by

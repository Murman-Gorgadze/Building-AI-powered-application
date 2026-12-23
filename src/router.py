"""The fallback chain (Lab 8, from the course starter). Product code asks for an answer here, not a model.

  the chain   the path in use (FANRESERVE_PATH), then one plan B from another maker. The last link
              is SORRY, a sentence, not a model.
  the limit   one model gets TIMEOUT_S seconds. Slow counts as down.
  the cache   the same plain question inside CACHE_TTL_S seconds is answered from memory. A turn that
              offers tools is never cached: the answer has to come from the tools as they are now.

Every attempt writes one line to logs/router.jsonl: job, outcome, path. No question and no operator.
`python -m src.router` prints the summary. Golden runs do not come through here: they measure one
path, and a fallback would quietly grade another (evals/run_golden.py).
Why 402 and 404 move on to the next model, unlike in the starter: docs/decisions/0011.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from src import llm, providers

PLAN_B = ("backup", "free")   # the first one that is not already the path in use
JOBS = {"act": "act", "reason": "operator_reason", "plan": "plan_holds"}      # job -> its feature name in logs/usage.jsonl
TIMEOUT_S = 15                # the slowest good agent turn in logs/usage.jsonl by 2026-12-23 took 10.1 s
CACHE_TTL_S = 3600            # the key holds every fact of the decision, so new facts are a new question
SORRY = ("FanReserve cannot reach its models right now. Nothing was changed and no hold was placed. "
         "Try again in a minute, or run python -m src.reserve for the decision without a model.")

CACHE: dict[str, tuple[float, dict]] = {}       # key -> (when, answer), for this process only


def chain(job: str = "act") -> list[str]:
    """Path names in the order they are asked. Every job has the same chain today."""
    if job not in JOBS:
        raise KeyError(job)
    first = providers.current()
    return [first, next(p for p in PLAN_B if p != first)]


def temporary(error: Exception) -> bool:
    """Is the next model worth a try? Slow, dropped, busy (429) or broken (5xx): yes. Also 402 (this
    model needs credit) and 404 (this model was withdrawn): another one may be free or still there.
    A 400, 401 or 403 is our own bug: raised, never hidden behind the next model."""
    name = getattr(error, "kind", type(error).__name__)
    return ("Timeout" in name or "Connection" in name
            or getattr(error, "status_code", None) in (402, 404, 408, 429, 500, 502, 503, 504))


def one_call(messages: list[dict], tools: list[dict], timeout: float, model: str, job: str, on_text=None) -> dict:
    return llm.complete_tools(messages, tools, feature=JOBS[job], path=model, timeout=timeout, on_text=on_text)


def complete(messages: list[dict], tools: list[dict] | None = None, job: str = "act", call=one_call,
             on_text=None) -> dict:
    """`on_text` streams the answer. Once the reader has seen a piece, the chain stops if that model fails:
    a second model would start another answer in the middle of the first."""
    links = chain(job)
    key = hashlib.sha256(json.dumps([job, links[0], messages], sort_keys=True).encode()).hexdigest()
    saved = CACHE.get(key)
    if saved and not tools and time.time() - saved[0] < CACHE_TTL_S:
        return note(job, "cache", saved[1], saved_usd=cost(saved[1]))
    shown = False

    def show(piece):
        nonlocal shown
        shown = True
        on_text(piece)
    streaming = {"on_text": show} if on_text else {}
    for place, path in enumerate(links, start=1):
        started = time.perf_counter()
        try:
            answer = call(messages, tools or [], timeout=TIMEOUT_S, model=path, job=job, **streaming)
        except Exception as error:
            if not temporary(error):
                raise
            note(job, "failed", path=path, place=place, why=getattr(error, "kind", type(error).__name__),
                 status=getattr(error, "status_code", None))
            if shown:
                break
            continue
        if not tools and answer["content"]:                               # an empty reply is not worth keeping
            CACHE[key] = (time.time(), answer)
        return note(job, "ok", answer, path=path, place=place, cost_usd=cost(answer),
                    ms=int((time.perf_counter() - started) * 1000))
    return note(job, "exhausted", {"content": SORRY, "tool_calls": [], "degraded": True})


def chat(system: str, user: str, feature: str = "operator_reason") -> tuple[str, dict]:
    """The shape src/reason.py asks for. When every model is down it raises, because reason.py has
    something better than SORRY: its template, written from the decision itself."""
    job = next(j for j, f in JOBS.items() if f == feature)
    answer = complete([{"role": "system", "content": system}, {"role": "user", "content": user}], job=job)
    if answer.get("degraded"):
        raise llm.LLMUnavailable("every model in the chain is down")
    return (answer["content"] or "").strip(), answer.get("usage") or {}


def cost(answer: dict) -> float:
    return (answer.get("usage") or {}).get("cost_usd", 0.0)


def log_path() -> Path:
    return Path(os.environ.get("FANRESERVE_ROUTER_LOG", "logs/router.jsonl"))


def note(job: str, outcome: str, answer: dict | None = None, **fields) -> dict | None:
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": round(time.time(), 3), "job": job, "outcome": outcome, **fields}) + "\n")
    return answer


def summary() -> dict:
    path = log_path()
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def count(outcome):
        return sum(x["outcome"] == outcome for x in lines)
    ok = sorted(x["ms"] for x in lines if x["outcome"] == "ok")
    return {"requests": count("ok") + count("cache") + count("exhausted"),
            "answered_by_first_model": sum(x["outcome"] == "ok" and x["place"] == 1 for x in lines),
            "answered_by_a_fallback": sum(x["outcome"] == "ok" and x["place"] > 1 for x in lines),
            "answered_from_cache": count("cache"),
            "sorry_message": count("exhausted"),
            "failed_attempts": count("failed"),
            "median_ms": ok[len(ok) // 2] if ok else None,
            "spent_usd": round(sum(x.get("cost_usd", 0) for x in lines), 6),
            "saved_by_cache_usd": round(sum(x.get("saved_usd", 0) for x in lines), 6)}


if __name__ == "__main__":
    for name, value in summary().items():
        print(f"{name:<26} {value}")

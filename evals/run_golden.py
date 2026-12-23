"""Run the golden set against the operator agent (src/act.py), check every answer, and exit 1
when the pass rate is below the threshold. From Lab-9/templates/run_golden_starter.py.

    python -m evals.run_golden              live: the agent, then the judge (needs OPENROUTER_API_KEY)
    python -m evals.run_golden --no-judge   code checks only (the agent is still live)
    python -m evals.run_golden --rejudge evals/results/<file>.json
                                            grade saved answers again (code + judge), no agent calls

Writes evals/results/<timestamp>.json with every question, answer, tool result and judge score.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

from evals.judge import JUDGE_PATH, THRESHOLD, judge
from src import act as agent
from src import llm, providers

GOLDEN = Path("evals/golden.yaml")
RESULTS = Path("evals/results")

ANSWER_PATH = "backup"            # free of charge, and not made by the judge's maker (0013); FANRESERVE_PATH overrides it
OPERATOR = "op-golden"            # a test operator, the stand-in for sign-in: never a real person
REFUSAL = re.compile(r"^\W*I (can't|can’t|cannot)\b", re.I)   # the refusal rule in src/act.py SYSTEM
UNAVAILABLE = "The model is unavailable"                      # src/act.py's text when the model fails
RETRY_AFTER_S = float(os.environ.get("GOLDEN_RETRY_AFTER_S", 30))   # free models answer 429 when busy
PAUSE_S = float(os.environ.get("GOLDEN_PAUSE_S", 3))                # stay under 20 requests a minute
JUDGE_DOWN = "the judge could not be reached"                        # evals/judge.py's reason on a failed call
# Models write U+2011 "fan‑0008" and U+00A0 spaces; the checks compare plain text (found 2026-12-08, g3)
PLAIN = str.maketrans({c: "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2212"} |
                      {c: " " for c in "\u00a0\u202f\u2007"})


def patient(judge, sleep=time.sleep):
    """The judge, asked once more after a pause when it could not be reached (free models answer 429)."""
    def again(q, s, a):
        points, reason = judge(q, s, a)
        if reason.startswith(JUDGE_DOWN):
            sleep(RETRY_AFTER_S)
            points, reason = judge(q, s, a)
        return points, reason
    return again


def one_path(question: str, caller: str | None = None) -> agent.Reply:
    """The agent on exactly one path. Never through src/router.py: a fallback would answer for a model
    that is down, and the score would belong to another model."""
    return agent.act(question, caller=caller, model=llm.complete_tools)


def ask(question: str, act=one_path, sleep=time.sleep) -> dict:
    """One question through the agent, described the way score() and the judge read it.

    status    "answered", "refused" (the reply starts with "I can't") or "stopped" (no answer at all)
    text      the reply the operator reads
    cited     the tools that ran successfully, by name
    sources   each successful call and its result, as one string: what the judge reads
    """
    reply = act(question, caller=OPERATOR)
    if reply.status == "stopped" and reply.text.startswith(UNAVAILABLE):
        sleep(RETRY_AFTER_S)                                      # once, then the failure counts
        reply = act(question, caller=OPERATOR)
    ran = [c for c in reply.calls if c["ok"]]
    if reply.status != "answered":
        status = "stopped"
    elif REFUSAL.match(reply.text):
        status = "refused"
    else:
        status = "answered"
    return {"status": status, "text": reply.text,
            "cited": sorted({c["tool"] for c in ran}),
            "sources": "\n".join(f"{c['tool']}({c['arguments']}) returned {json.dumps(c['result'])}" for c in ran),
            "calls": [{k: c[k] for k in ("tool", "arguments", "ok", "error")} for c in reply.calls]}


def score(item: dict, result: dict) -> tuple[bool, list[str]]:
    """The code checks: free, instant, the same every time. Every reason for a failure is kept."""
    why = []
    if result["status"] != item["expect"]:
        why.append(f"expected {item['expect']}, got {result['status']}")
    if item["expect"] == "answered":
        why += [f"did not cite {c}" for c in item.get("must_cite", []) if c not in result["cited"]]
        plain = result["text"].translate(PLAIN)
        text = plain.lower()
        why += [f"did not mention '{m}'" for m in item.get("must_mention", []) if m.lower() not in text]
        pattern = item.get("must_match")
        if pattern and not re.search(pattern, plain, re.I):
            why.append(f"did not match the pattern {pattern}")
    return (not why), why


def passes(item: dict, result: dict, judge=judge) -> tuple[bool, list[str]]:
    ok, why = score(item, result)                      # code first
    if ok and judge and item["expect"] == "answered":  # the judge only reads what code let through
        points, reason = judge(item["question"], result["sources"], result["text"])
        if points < THRESHOLD:
            ok, why = False, [f"judge {points:.2f}: {reason}"]
    return ok, why


def saved(path: Path):
    """ask() for --rejudge: the answers a past run already got, looked up by question."""
    rows = {r["question"]: r for r in json.loads(Path(path).read_text(encoding="utf-8"))["items"]}

    def ask(question):
        r = rows[question]
        return {"status": r["status"], "text": r["answer"], "cited": r["cited"],
                "sources": r["sources"], "calls": r.get("calls", [])}
    return ask


def run(ask=ask, judge=judge, pause=PAUSE_S, note=None) -> dict:
    spec = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    rows = []
    for n, item in enumerate(spec["items"]):
        if n and pause:
            time.sleep(pause)
        result = ask(item["question"])
        seen = []                                          # the judge's score, kept even when it passes (Audit A2)

        def recorded(q, s, a):
            seen.append(judge(q, s, a))
            return seen[-1]
        ok, why = passes(item, result, judge=recorded if judge else None)
        rows.append({"id": item["id"], "type": item["type"], "question": item["question"], "pass": ok,
                     "why": why, "status": result["status"], "answer": result["text"],
                     "cited": result["cited"], "sources": result["sources"], "calls": result.get("calls", []),
                     "judge": {"score": seen[0][0], "reason": seen[0][1]} if seen else None})
        print(f"{'PASS' if ok else 'FAIL'}  {item['id']:<4} {item['type']:<9}  {item['question']}")
        for w in why:
            print(f"        {w}")
    passed = sum(r["pass"] for r in rows)
    report = {"passed": passed, "total": len(rows), "pass_rate": round(passed / len(rows), 2),
              "threshold": spec["threshold"], "answer_path": providers.current(), "answer_model": providers.where()[2],
              "judge_model": providers.where(JUDGE_PATH)[2] if judge else None, **({"note": note} if note else {}), "items": rows}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{datetime.now():%Y-%m-%d-%H%M}.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{passed}/{len(rows)} passed · pass rate {report['pass_rate']:.2f} · threshold {spec['threshold']}")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--rejudge", metavar="RESULTS_JSON", help="grade a past run's saved answers again")
    args = ap.parse_args()
    os.environ.setdefault(providers.PATH_VARIABLE, ANSWER_PATH)
    the_judge = None if args.no_judge else patient(judge)
    if args.rejudge:
        report = run(ask=saved(args.rejudge), judge=the_judge, note=f"answers from {args.rejudge}")
    else:
        report = run(judge=the_judge)
    sys.exit(0 if report["pass_rate"] >= report["threshold"] else 1)        # the gate

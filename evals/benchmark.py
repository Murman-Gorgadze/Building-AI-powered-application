"""The table (Lab 11): the golden set on each path, side by side, with dates.

    python -m evals.benchmark backup          run the golden set on one path, live, then rebuild the table
    python -m evals.benchmark free backup     several paths, one after the other
    python -m evals.benchmark --regrade backup evals/results/<file>.json
                                              new grades from run_golden --rejudge; wait and tokens stay
    python -m evals.benchmark                 only rebuild docs/paths.md from the saved runs: no model calls

From Lab-11/templates/benchmark_starter.py, with two changes. One golden run takes about 27 of the
50 free requests a day, so two paths do not fit in one day: each path's result is saved in
evals/results/paths.json with its own date, and the table has a MEASURED column. And the tokens
per question are counted from the run itself (the "act" lines in the usage log), not typed in.

Each path runs in a fresh process with FANRESERVE_PATH set, exactly as the product would start on it.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from src.providers import DEFAULT, PATH_VARIABLE, PATHS, PRICES, PRICES_CHECKED, where

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "evals" / "results" / "paths.json"
TABLE = ROOT / "docs" / "paths.md"
HEADER = ["PATH", "MODEL", "USD PER 1,000 QUESTIONS", "GOLDEN SET", "MEDIAN WAIT", "MEASURED"]


def usage_lines() -> list[dict]:
    from src.llm import log_path
    return [json.loads(x) for x in log_path().read_text(encoding="utf-8").splitlines()] if log_path().exists() else []


def unreachable(items: list[dict], judge_down: str, unavailable: str) -> int:
    return sum(r["answer"].startswith(unavailable) or bool(r["judge"] and r["judge"]["reason"].startswith(judge_down))
               for r in items)


def regrade(row: dict, report: dict, judge_down: str, unavailable: str) -> dict:
    """The same answers, graded again by another judge: only the grades change."""
    if report["total"] != row["total"]:
        raise SystemExit("that file has another number of questions; it is not this run graded again")
    return {**row, "passed": report["passed"], "judge_model": report["judge_model"],
            "unreachable": unreachable(report["items"], judge_down, unavailable)}


def summary(report: dict, waits: list[float], lines: list[dict], judge_down: str, unavailable: str) -> dict:
    """What one run says about a path. A question nobody could answer or grade is counted apart:
    it says the supplier was busy, not that the model was wrong."""
    act = [x for x in lines if x["feature"] == "act" and x["ok"]]
    n = report["total"]
    return {"model": report["answer_model"], "judge_model": report["judge_model"], "passed": report["passed"],
            "total": n, "unreachable": unreachable(report["items"], judge_down, unavailable), "median_s": round(statistics.median(waits), 1),
            "tokens_in": round(sum(x["tokens_in"] for x in act) / n),
            "tokens_out": round(sum(x["tokens_out"] for x in act) / n), "measured": date.today().isoformat()}


def one_path(out: str) -> None:
    """Runs inside the child process: the golden set, with a stopwatch around every question."""
    from evals import run_golden as runner
    waits: list[float] = []

    def timed(question):
        started = time.perf_counter()
        try:
            return runner.ask(question)
        finally:
            waits.append(time.perf_counter() - started)
    before = len(usage_lines())
    report = runner.run(ask=timed, judge=runner.patient(runner.judge))
    Path(out).write_text(json.dumps(summary(report, waits, usage_lines()[before:], runner.JUDGE_DOWN,
                                            runner.UNAVAILABLE)), encoding="utf-8")


def measure(path: str) -> dict | None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "result.json"
        subprocess.run([sys.executable, "-m", "evals.benchmark", "--one", str(out)], cwd=ROOT,
                       env={**os.environ, PATH_VARIABLE: path}, timeout=1800)
        return json.loads(out.read_text(encoding="utf-8")) if out.exists() else None


def usd_per_1000(model: str, tokens_in: int, tokens_out: int) -> str:
    if model not in PRICES:
        return "not in PRICES"
    price_in, price_out = PRICES[model]
    return f"${(tokens_in * price_in + tokens_out * price_out) / 1000:.2f}" if price_in or price_out else "no bill"


def row(path: str, r: dict) -> list[str]:
    golden = f"{r['passed']}/{r['total']}" + (f" ({r['unreachable']} unreachable)" if r["unreachable"] else "")
    return [path, r["model"], usd_per_1000(r["model"], r["tokens_in"], r["tokens_out"]), golden,
            f"{r['median_s']} s", r["measured"]]


def table(results: dict[str, dict]) -> str:
    rows = [HEADER, ["---"] * len(HEADER)] + [row(p, r) for p, r in results.items()]
    default_model = where(DEFAULT)[2]
    tokens = "\n".join(f"- `{p}`: {r['tokens_in']} tokens in and {r['tokens_out']} out per question, judged by "
                       f"`{r['judge_model']}`. At the price of `{DEFAULT}` (`{default_model}`) the same tokens cost "
                       f"{usd_per_1000(default_model, r['tokens_in'], r['tokens_out'])} per 1,000 questions."
                       for p, r in results.items())
    return ("# Paths\n\nWritten by `python -m evals.benchmark`. Do not edit by hand.\n\n"
            + "\n".join("| " + " | ".join(r) + " |" for r in rows)
            + f"\n\n{tokens}\n\nPrices read from the supplier's list on {PRICES_CHECKED}. Tokens, golden set and wait were "
              "measured live on the date in the last column; the wait includes the pause and retry after a busy "
              "supplier. \"Unreachable\" means the model or the judge never replied: those questions count as failed.\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="The golden set on each path, as one dated table.")
    ap.add_argument("paths", nargs="*", help=f"path names from src/providers.py: {', '.join(PATHS)}")
    ap.add_argument("--one", help=argparse.SUPPRESS)          # used by measure(), in the child process
    ap.add_argument("--regrade", nargs=2, metavar=("PATH", "RESULTS_JSON"))
    args = ap.parse_args(argv)
    if args.one:
        one_path(args.one)
        return 0
    if [p for p in args.paths if p not in PATHS]:
        print(f"Name paths from src/providers.py: {', '.join(PATHS)}", file=sys.stderr)
        return 2
    results = json.loads(SAVED.read_text(encoding="utf-8")) if SAVED.exists() else {}
    if args.regrade:
        from evals.run_golden import JUDGE_DOWN, UNAVAILABLE
        path, file = args.regrade
        results[path] = regrade(results[path], json.loads(Path(file).read_text(encoding="utf-8")), JUDGE_DOWN, UNAVAILABLE)
        SAVED.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    failed = []
    for path in args.paths:
        print(f"running the golden set on {path} ...", file=sys.stderr)
        result = measure(path)
        if result is None:
            failed.append(path)                                # the last good run of this path stays in the table
            continue
        results[path] = result
        SAVED.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    if results:
        TABLE.write_text(table(results), encoding="utf-8")
        print(TABLE.read_text(encoding="utf-8"))
    if failed or not results:
        print(f"no result for: {', '.join(failed) or 'any path yet'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

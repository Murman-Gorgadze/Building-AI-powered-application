"""The hold planner: a supervised loop (Lab 7, from the course starter; docs/agent-contract.md).

  the loop    the model lists events, checks them and proposes holds, at most MAX_STEPS turns
  the stop    a loop that runs out of steps, or loses its models, leaves no plan behind
  the yes     the loop has no tool that places a hold. A proposal is parked in a file; confirm()
              runs it when a person says yes. No model is involved in that, and it takes ids only.

Run:  python -m src.agent --operator op-1 plan "Review 20 to 31 October 2026 and propose holds"
      python -m src.agent --operator op-1 confirm a-1b2c3d4e        (the ids the plan printed)
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import holds, llm, router
from .act import SLOW_DOWN, as_assistant, call_tool
from .guard import LIMIT_PER_MINUTE, RULE, allow, fence
from .tools import ToolFailure, caller_key

GOAL_PROMPT = """You are FanReserve's hold planner, working for a ticketing operator.
Work in steps: list the events in the period. Then, in one turn, call check_reserve for all of them,
one call per event, with exactly the facts listed. Then, again in one turn, call propose_hold for each
event that scored RESERVE and no other. You have few turns, so do not spend one on a single event.
Never compute a score or a seat count yourself. A proposed hold is NOT placed: the operator decides
afterwards, so never say a hold is placed. When every event is dealt with, reply with the one word
DONE: the operator reads a summary written by our code, not by you. Only if you found no events, or
the period is not clear, say that instead, in one plain sentence in the operator's language.
""" + RULE

NO_EVENTS = "I found no events to review. Name a period, such as 20 to 31 October 2026."
MAX_STEPS = 12                 # our 4 events need 8 when the model makes one call per turn (0016)
PLAN_LIFETIME_S = 15 * 60      # a yes to an old plan is a yes to old sales figures


@dataclass
class Plan:
    status: str                                          # needs_confirmation, answered or stopped
    text: str
    proposed: list[dict] = field(default_factory=list)   # id, event_id, seats, summary
    trace: list[dict] = field(default_factory=list)


# ---------------------------------------------------------------- the parked plan: one per operator, used once

def plan_path(operator: str) -> Path:
    return Path(os.environ.get("FANRESERVE_PLANS", "data/plans")) / f"{caller_key(operator)}.json"


def park(operator: str, proposed: list[dict]) -> None:
    path = plan_path(operator)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"expires_at": time.time() + PLAN_LIFETIME_S, "actions": proposed}), encoding="utf-8")


def take_plan(operator: str) -> list[dict] | None:
    """Read and delete. The rename comes first, so of two confirms at the same moment only one gets it."""
    path = plan_path(operator)
    mine = path.with_suffix(f".{os.getpid()}.{time.time_ns()}")
    try:
        path.rename(mine)
    except FileNotFoundError:
        return None
    plan = json.loads(mine.read_text(encoding="utf-8"))
    mine.unlink()
    return plan["actions"] if time.time() < plan["expires_at"] else None


# ---------------------------------------------------------------- the summary: code, not the model (0015)

def summary(proposed: dict[str, dict], listed: dict[str, None], periods: list[str]) -> str:
    """What the operator reads under the plan. Every fact comes from the rules. A RESERVE event the model
    did not propose is named, so a forgotten event is seen."""
    seats = sum(a["seats"] for a in proposed.values())
    count = f"{len(proposed)} hold{'' if len(proposed) == 1 else 's'}, {seats:,} seats in total" if proposed else "no holds"
    looked = f"Checked {' and '.join(periods)}: {len(listed)} event{'' if len(listed) == 1 else 's'}. " if listed else ""
    lines = [f"{looked}Proposed {count}."]
    left_out = [e for e in holds.overview()["events"] if e["event_id"] in listed and e["event_id"] not in proposed]
    if left_out:
        lines += ["", "Left out:"]
    for e in left_out:
        if e["held"]:
            why = f"already has a hold of {e['held']:,} seats"
        elif e["action"] == "RESERVE":
            why = f"RESERVE, score {e['score']}: the planner missed this one. Make a new plan to include it"
        else:
            why = f"{e['action']}, score {e['score']}"
        lines.append(f"{e['event_id']} · {e['category']}, tier {e['tier']} · {e['day']} · {why}")
    return "\n".join(lines)


# ---------------------------------------------------------------- the loop

def run(goal: str, operator: str, model=None, max_steps: int = MAX_STEPS) -> Plan:
    if not operator:
        return Plan("stopped", "Sign in as an operator to plan holds.")
    if not allow(operator):
        return Plan("stopped", SLOW_DOWN.format(limit=LIMIT_PER_MINUTE))
    plan_path(operator).unlink(missing_ok=True)          # a new plan replaces the old one
    model = model or functools.partial(router.complete, job="plan")
    schemas = [t.schema() for t in holds.LOOP_TOOLS.values()]
    messages = [{"role": "system", "content": GOAL_PROMPT}, {"role": "user", "content": goal}]
    proposed: dict[str, dict] = {}                       # event_id -> action
    listed: dict[str, None] = {}                         # every event the loop was shown, in order
    periods: list[str] = []
    trace: list[dict] = []
    for step in range(1, max_steps + 1):
        try:
            msg = model(messages, schemas)
        except llm.LLMUnavailable as err:
            return Plan("stopped", f"The model is unavailable ({err}). There is no plan and nothing was placed.", trace=trace)
        if msg.get("degraded"):
            return Plan("stopped", msg["content"], trace=trace)
        if not msg["tool_calls"]:
            if not proposed and not listed:              # nothing to summarise: no events, or an unclear period
                return Plan("answered", (msg["content"] or "").strip() or NO_EVENTS, trace=trace)
            try:
                text = summary(proposed, listed, periods)
            except ToolFailure:
                return Plan("stopped", "The event list cannot be read. There is no plan and nothing was placed.", trace=trace)
            if proposed:
                park(operator, list(proposed.values()))
            return Plan("needs_confirmation" if proposed else "answered", text, list(proposed.values()), trace)
        messages.append(as_assistant(msg))
        for call in msg["tool_calls"]:
            outcome = call_tool(call, holds.LOOP_TOOLS, operator)
            if outcome["ok"] and call["name"] == "propose_hold":
                r = outcome["result"]
                key = hashlib.sha256(json.dumps([r["event_id"], r["seats"]]).encode()).hexdigest()[:8]
                proposed[r["event_id"]] = {"id": f"a-{key}", "event_id": r["event_id"], "seats": r["seats"],
                                           "summary": r["summary"]}      # the same event twice is one action
            if outcome["ok"] and call["name"] == "list_events":
                listed.update(dict.fromkeys(e["event_id"] for e in outcome["result"]["events"]))
                asked = json.loads(call["arguments"])
                period = f"{asked['from_day']} to {asked['to_day']}"
                periods += [period] if period not in periods else []
            trace.append({"step": step, "tool": call["name"], "ok": outcome["ok"], "error": outcome["error"]})
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": fence(json.dumps(outcome["result"] if outcome["ok"] else {"error": outcome["error"]}))})
    return Plan("stopped", f"I stopped after {max_steps} steps. There is no plan and nothing was placed.", trace=trace)


def confirm(operator: str, approved_ids: list[str]) -> list[dict] | None:
    """The person said yes. Place exactly the approved, parked holds, once. No model here.
    None: there is no plan to confirm (never made, already used, or older than PLAN_LIFETIME_S)."""
    actions = take_plan(operator) if operator else None
    if actions is None:
        return None
    return [call_tool({"id": a["id"], "name": "place_hold",
                       "arguments": json.dumps({"event_id": a["event_id"], "seats": a["seats"]})},
                      holds.AFTER_A_YES, operator)
            for a in actions if a["id"] in approved_ids]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Plan holds with a model; place them only after your yes")
    p.add_argument("--operator", default=os.environ.get("FANRESERVE_OPERATOR"),
                   help="signed-in operator id (stand-in for real sign-in)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("plan").add_argument("goal")
    sub.add_parser("confirm").add_argument("ids", nargs="+", help="the ids printed by plan")
    a = p.parse_args(argv)
    if a.command == "plan":
        plan = run(a.goal, a.operator)
        for t in plan.trace:
            print(f"step {t['step']} {t['tool']} ok={t['ok']}" + (f" error={t['error']}" if t["error"] else ""))
        print(f"[{plan.status}] {plan.text}")
        if plan.proposed:
            print("\nNothing has been placed yet. Waiting for your yes:")
            for x in plan.proposed:
                print(f"  {x['id']}  {x['summary']}")
            print(f"\nTo place holds, within {PLAN_LIFETIME_S // 60} minutes: "
                  f"python -m src.agent --operator {a.operator} confirm <ids>")
        return 1 if plan.status == "stopped" else 0
    done = confirm(a.operator, a.ids)
    if done is None:
        print("There is no plan waiting: it was used, replaced, or is too old. Nothing was placed; make a new plan.")
        return 1
    if not done:
        print("None of those ids are in the plan. Nothing was placed, and the plan is used up; make a new plan.")
        return 1
    for d in done:
        print(f"placed: {d['result']['seats']:,} seats for {d['result']['event_id']}" if d["ok"] else f"not placed: {d['error']}")
    return 0 if all(d["ok"] for d in done) else 1


if __name__ == "__main__":
    sys.exit(main())

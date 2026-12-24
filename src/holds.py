"""The hold planner's tools (Lab 7). The only file with code that places a hold.

  list_events    reads data/events.json                             offered to the loop
  propose_hold   checks everything place_hold will, writes nothing  offered to the loop
  place_hold     writes one line to data/holds.jsonl                never offered to any model

They are kept out of TOOLS in src/tools.py on purpose: the question agent (src/act.py) and the MCP
server still have no tool that proposes or places a hold.

A hold is a record in our own file. No ticketing system is connected yet: nothing leaves this machine.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

from pydantic import BaseModel

from .contracts import ListEvents, PlaceHold, ProposeHold
from .reserve import Decision, Event, decide
from .tools import TOOLS, Tool, ToolFailure, caller_key

EVENTS_PATH = Path(__file__).resolve().parents[1] / "data" / "events.json"


def holds_path() -> Path:
    return Path(os.environ.get("FANRESERVE_HOLDS", "data/holds.jsonl"))


def load_events() -> tuple[date, dict[str, Event]]:
    try:
        raw = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
        as_of = date.fromisoformat(raw["as_of"])
        events = {}
        for e in raw["events"]:
            day = date.fromisoformat(e["day"])
            events[e["event_id"]] = Event(e["event_id"], e["category"], e["tier"], day, e["capacity"],
                                          e["sold_pct"], (day - as_of).days, e["is_tour"])
        return as_of, events
    except (OSError, KeyError, TypeError, ValueError) as err:
        raise ToolFailure("The event list is not available right now. Tell the operator; do not guess events.") from err


def holds() -> list[dict]:
    path = holds_path()
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


# ---------------------------------------------------------------- list_events

class EventFacts(BaseModel):
    event_id: str
    category: str
    tier: int
    day: date
    capacity: int
    sold_pct: float
    days_out: int
    is_tour: bool


class EventsResult(BaseModel):
    as_of: date                # the day the sales figures are from
    events: list[EventFacts]


def list_events(args: ListEvents) -> EventsResult:
    as_of, events = load_events()
    found = sorted((e for e in events.values() if args.from_day <= e.day <= args.to_day), key=lambda e: e.day)
    if not found:
        raise ToolFailure(f"no events between {args.from_day} and {args.to_day}. Tell the operator, or check the dates.")
    return EventsResult(as_of=as_of, events=[
        EventFacts(event_id=e.id, category=e.category, tier=e.tier, day=e.day, capacity=e.capacity,
                   sold_pct=e.sold_pct, days_out=e.days_out, is_tour=e.is_tour) for e in found])


# ---------------------------------------------------------------- propose_hold and place_hold share check()

class Proposal(BaseModel):
    status: str
    event_id: str
    seats: int
    summary: str               # the line the operator reads before saying yes


class HoldPlaced(BaseModel):
    event_id: str
    seats: int
    placed_at: str


def check(event_id: str) -> tuple[Event, Decision]:
    """Everything that must be true before a hold: checked when it is proposed and again when it is placed."""
    _, events = load_events()
    if event_id not in events:
        raise ToolFailure(f"no event {event_id!r}. Use an event_id that list_events returned.")
    if any(h["event_id"] == event_id for h in holds()):
        raise ToolFailure(f"{event_id} already has a hold. Leave it out.")
    event = events[event_id]
    d = decide(event)
    if d.action != "RESERVE":
        raise ToolFailure(f"{event_id} scores {d.action} ({d.score}), so no seats are held. Leave it out and say why.")
    return event, d


def propose_hold(args: ProposeHold) -> Proposal:
    e, d = check(args.event_id)
    return Proposal(status="added to the plan; NOT placed. A person will decide.", event_id=e.id, seats=d.reserve_seats,
                    summary=(f"HOLD {d.reserve_seats:,} seats · {e.id} · {e.category}, tier {e.tier} · {e.day:%a %Y-%m-%d} · "
                             f"{e.capacity:,} capacity, {e.sold_pct:g}% sold, {e.days_out} days out · score {d.score}"))


def place_hold(args: PlaceHold, caller: str | None = None) -> HoldPlaced:
    if not caller:
        raise ToolFailure("placing a hold needs a signed-in operator.")
    e, d = check(args.event_id)
    if d.reserve_seats != args.seats:          # what was shown must be what runs
        raise ToolFailure(f"{e.id} changed since you saw the plan: {args.seats:,} seats then, {d.reserve_seats:,} now. "
                          "Nothing was held; make a new plan.")
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path = holds_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"event_id": e.id, "day": e.day.isoformat(), "seats": args.seats,
                            "placed_at": at, "operator": caller_key(caller)}) + "\n")
    return HoldPlaced(event_id=e.id, seats=args.seats, placed_at=at)


def overview() -> dict:
    """Every event with its decision and its hold, for the page. Rules only, no model."""
    as_of, events = load_events()
    held = {h["event_id"]: h["seats"] for h in holds()}
    rows = []
    for e in sorted(events.values(), key=lambda e: e.day):
        d = decide(e)
        rows.append({"event_id": e.id, "category": e.category, "tier": e.tier, "day": f"{e.day:%a %Y-%m-%d}",
                     "sold_pct": e.sold_pct, "action": d.action, "score": d.score, "seats": d.reserve_seats,
                     "reasons": d.reasons, "held": held.get(e.id, 0)})
    return {"as_of": as_of.isoformat(), "events": rows}


LOOP_TOOLS = {t.name: t for t in [
    Tool("list_events", ListEvents, list_events, operator_only=True),
    TOOLS["check_reserve"],
    Tool("propose_hold", ProposeHold, propose_hold, operator_only=True),
]}
AFTER_A_YES = {"place_hold": Tool("place_hold", PlaceHold, place_hold, operator_only=True, needs_caller=True)}

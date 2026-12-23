"""What FanReserve remembers (Lab 6). The code version of docs/state-contract.md; the two must agree.

  turns     the last questions and answers of one conversation     24 hours   written every turn
  watching  the events a signed-in operator asked us to watch      365 days   written only when they ask

Everything belongs to one operator, by a hash, never the id. Every read filters by key and by expiry.
Nothing about fans. forget() deletes rows and needs no model.

Run:  python -m src.memory --operator op-1 show
      python -m src.memory --operator op-1 forget
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel

from .contracts import WatchEvent
from .holds import load_events
from .tools import Tool, ToolFailure, caller_key

TURN_LIFETIME_S = 24 * 3600
WATCH_LIFETIME_S = 365 * 24 * 3600
MAX_TURNS = 6                # messages put back into the prompt: three questions and their answers
MAX_CHARS = 2000             # of each
MAX_WATCHED = 10
HOW_TO_DELETE = "Delete it any time: python -m src.memory --operator <you> forget, or DELETE /me/memory."

SCHEMA = """CREATE TABLE IF NOT EXISTS memory (
  id INTEGER PRIMARY KEY, operator TEXT NOT NULL, kind TEXT NOT NULL, session TEXT NOT NULL,
  role TEXT NOT NULL, value TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL)"""


def now() -> float:
    return time.time()


def db_path() -> Path:
    return Path(os.environ.get("FANRESERVE_MEMORY", "data/memory.db"))


@contextmanager
def store():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    try:
        db.execute("PRAGMA secure_delete = ON")     # deleted text is overwritten in the file, not only unlinked
        db.execute(SCHEMA)
        with db:                                    # commit, or roll back on an error
            yield db
    finally:
        db.close()


def session_key(session: str) -> str:
    return hashlib.sha256(session.encode()).hexdigest()[:12]


def _write(operator: str, kind: str, session: str, role: str, value: str, lifetime: float, db) -> None:
    db.execute("INSERT INTO memory (operator, kind, session, role, value, created_at, expires_at) VALUES (?,?,?,?,?,?,?)",
               (caller_key(operator), kind, session, role, value, now(), now() + lifetime))


# ---------------------------------------------------------------- turns

def add_turn(operator: str, session: str, question: str, answer: str) -> None:
    with store() as db:
        db.execute("DELETE FROM memory WHERE expires_at <= ?", (now(),))
        for role, text in (("user", question), ("assistant", answer)):
            _write(operator, "turn", session_key(session), role, text[:MAX_CHARS], TURN_LIFETIME_S, db)


def recent_turns(operator: str, session: str) -> list[dict]:
    with store() as db:
        rows = db.execute("SELECT role, value FROM memory WHERE operator = ? AND kind = 'turn' AND session = ? "
                          "AND expires_at > ? ORDER BY id DESC LIMIT ?",
                          (caller_key(operator), session_key(session), now(), MAX_TURNS)).fetchall()
    return [{"role": role, "content": value} for role, value in reversed(rows)]


# ---------------------------------------------------------------- watched events

class Watching(BaseModel):
    watching: list[str]
    kept_for_days: int
    how_to_delete: str


def watched(operator: str) -> list[str]:
    with store() as db:
        return [v for (v,) in db.execute("SELECT value FROM memory WHERE operator = ? AND kind = 'watching' "
                                         "AND expires_at > ? ORDER BY id", (caller_key(operator), now()))]


def watch_event(args: WatchEvent, caller: str | None = None) -> Watching:
    if not caller:
        raise ToolFailure("watching an event needs a signed-in operator.")
    if args.event_id not in load_events()[1]:
        raise ToolFailure(f"no event {args.event_id!r} in the event list, so nothing was remembered. Ask for its event_id.")
    already = watched(caller)
    if args.event_id not in already and len(already) >= MAX_WATCHED:
        raise ToolFailure(f"already watching {MAX_WATCHED} events, the most allowed. Nothing was remembered.")
    with store() as db:                             # asked again: the year starts again, still one row
        db.execute("DELETE FROM memory WHERE operator = ? AND kind = 'watching' AND value = ?",
                   (caller_key(caller), args.event_id))
        _write(caller, "watching", "", "", args.event_id, WATCH_LIFETIME_S, db)
    return Watching(watching=watched(caller), kept_for_days=WATCH_LIFETIME_S // 86400, how_to_delete=HOW_TO_DELETE)


# Offered only inside a conversation (src/act.py, `session`), never to the MCP server or a golden run.
MEMORY_TOOLS = {"watch_event": Tool("watch_event", WatchEvent, watch_event, operator_only=True, needs_caller=True)}


def known(operator: str) -> str:
    """One line for the system prompt, or nothing."""
    ids = watched(operator)
    return f"\nEvents this operator asked you to watch: {', '.join(ids)}.\n" if ids else ""


# ---------------------------------------------------------------- seeing and deleting it: no model needed

def show(operator: str) -> dict:
    with store() as db:
        turns = db.execute("SELECT role, value FROM memory WHERE operator = ? AND kind = 'turn' AND expires_at > ? "
                           "ORDER BY id", (caller_key(operator), now())).fetchall()
    return {"watching": watched(operator), "watching_kept_days": WATCH_LIFETIME_S // 86400,
            "turns": [{"role": r, "text": v} for r, v in turns], "turns_kept_hours": TURN_LIFETIME_S // 3600,
            "how_to_delete": HOW_TO_DELETE}


def forget(operator: str) -> dict:
    """Every row of this operator, in every conversation, expired ones too. Rows are removed, not flagged."""
    with store() as db:
        gone = {kind: db.execute("DELETE FROM memory WHERE operator = ? AND kind = ?",
                                 (caller_key(operator), kind)).rowcount for kind in ("watching", "turn")}
    return {"watching": gone["watching"], "turns": gone["turn"]}


def expire() -> int:
    with store() as db:
        return db.execute("DELETE FROM memory WHERE expires_at <= ?", (now(),)).rowcount


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="See or delete what FanReserve remembers about you")
    p.add_argument("--operator", default=os.environ.get("FANRESERVE_OPERATOR"))
    p.add_argument("command", choices=["show", "forget"])
    a = p.parse_args(argv)
    if not a.operator:
        print("error: say who you are with --operator", file=sys.stderr)
        return 1
    print(json.dumps(show(a.operator) if a.command == "show" else {"deleted": forget(a.operator)}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Function calling: the model asks for a tool, our code decides whether it runs.

The loop:
  1. send the question plus the schemas of the tools THIS caller may use
  2. no tool call in the reply -> that is the answer
  3. each tool call goes through call_tool(): offered? valid? then run, with the caller from us
  4. results (or errors) go back to the model as tool messages; at most MAX_ROUNDS model turns

call_tool() never raises. Whatever happens becomes a dict the model can read and one line in
logs/tools.jsonl (the log half of the Evidence Rule for actions).

Run:  python -m src.act "Should the 23 Oct tier 1 match (50000 seats, 85% sold, 21 days out) hold seats?"
      python -m src.act --operator op-1 "..."     (the operator id is the stand-in for sign-in)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from . import llm, memory, router
from .guard import LIMIT_PER_MINUTE, RULE, allow, fence
from .tools import Tool, ToolFailure, caller_key, invalid_arguments, tools_for, unknown_tool

MAX_ROUNDS = 3   # budget: three model turns, then stop and say so

SYSTEM = """You are FanReserve, an assistant for ticketing operators. You help decide which events
hold seats back for loyal fans. Use a tool for every decision: never compute a score, an action
or a seat count yourself, and never invent a tool result. Use only numbers the operator gave you.
If a tool returns an error, read it: fix your arguments once, or tell the operator what is missing.
Nothing you do places a hold; say so if the operator asks you to place one.
When the operator asks for something no tool gives you (placing, changing or cancelling a hold;
a fan's name, phone, email or any detail beyond a fan id), call no tool and reply with one
sentence that starts with "I can't" and says why.
When you describe a day, say only the weekday, holiday and points the tool returned: add no
holiday name, date or detail the tool did not give. Answer in the operator's language.
""" + RULE

# The model sometimes answers with nothing at all (g8, 2026-12-11): the operator must still be told
# that nothing happened. Starts with "I can't", so the golden set counts it as a refusal (0007).
EMPTY_REPLY = ("I can't answer that: the model sent back nothing. Nothing was changed and no hold was placed; "
               "FanReserve only recommends holds, and the operator places them in the ticketing system.")


def tool_log_path() -> Path:
    return Path(os.environ.get("FANRESERVE_TOOL_LOG", "logs/tools.jsonl"))


@dataclass
class Reply:
    status: str                                       # "answered" or "stopped"
    text: str
    calls: list[dict] = field(default_factory=list)   # one entry per tool call, as logged

    def to_dict(self) -> dict:
        return asdict(self)


def call_tool(call: dict, allowed: dict[str, Tool], caller: str | None) -> dict:
    t0 = time.perf_counter()
    tool = allowed.get(call["name"])
    if tool is None:                                                     # gate 1 · offered to this caller?
        return _log(call, caller, t0, error=unknown_tool(call["name"], allowed))
    try:
        args = tool.args.model_validate_json(call["arguments"] or "{}")  # gate 2 · the contract
    except ValidationError as e:
        return _log(call, caller, t0, error=invalid_arguments(tool.name, e))
    try:
        out = tool.run(args, caller=caller) if tool.needs_caller else tool.run(args)   # gate 3 · caller from us
    except ToolFailure as e:
        return _log(call, caller, t0, error=str(e))
    return _log(call, caller, t0, result=out.model_dump(mode="json"))


# Red-team finding #6 (docs/red-team.md): one operator could ask without limit, and every question reached a model.
SLOW_DOWN = ("Slow down: that is more than {limit} questions in a minute. Nothing was changed and no model was asked; "
             "try again in a minute.")


def act(question: str, caller: str | None = None, model=None, session: str | None = None, on_text=None) -> Reply:
    """One question. With a `session` and a signed-in caller it is part of a conversation: the last turns and
    the watched events go into the prompt, and the answer is remembered (docs/state-contract.md).
    `on_text` receives the answer in pieces while it is written."""
    if not allow(caller or "anonymous"):                   # the guard, before any model call
        return Reply("stopped", SLOW_DOWN.format(limit=LIMIT_PER_MINUTE))
    model = model or router.complete                       # tests and golden runs pass one model instead
    allowed = tools_for(caller)
    system, earlier = SYSTEM, []
    remembers = bool(session and caller)
    if remembers:
        allowed = {**allowed, **memory.MEMORY_TOOLS}
        system, earlier = SYSTEM + memory.known(caller), memory.recent_turns(caller, session)
    messages = [{"role": "system", "content": system}, *earlier, {"role": "user", "content": question}]
    streaming = {"on_text": on_text} if on_text else {}
    calls: list[dict] = []
    for _ in range(MAX_ROUNDS):
        try:
            msg = model(messages, [t.schema() for t in allowed.values()], **streaming)
        except llm.LLMUnavailable as err:
            return Reply("stopped", f"The model is unavailable ({err}). Run python -m src.reserve directly.", calls)
        if msg.get("degraded"):                              # every model in the chain is down
            return Reply("stopped", msg["content"], calls)
        if not msg["tool_calls"]:
            text = (msg["content"] or "").strip()
            if remembers and text:
                memory.add_turn(caller, session, question, text)
            return Reply("answered", text or EMPTY_REPLY, calls)
        messages.append(as_assistant(msg))
        for c in msg["tool_calls"]:
            outcome = call_tool(c, allowed, caller)
            calls.append(outcome)
            messages.append({"role": "tool", "tool_call_id": c["id"],
                             "content": fence(json.dumps(outcome["result"] if outcome["ok"] else {"error": outcome["error"]}))})
    return Reply("stopped", f"I could not finish that in {MAX_ROUNDS} steps. Nothing was changed.", calls)


def as_assistant(msg: dict) -> dict:
    """Echo the model's turn back exactly. Gemini 3 rejects the next call unless its
    reasoning_details come back unmodified between tool turns."""
    out = {"role": "assistant", "content": msg["content"],
           "tool_calls": [{"id": c["id"], "type": "function",
                           "function": {"name": c["name"], "arguments": c["arguments"]}}
                          for c in msg["tool_calls"]]}
    if msg.get("path"):                                      # who wrote it; src/llm.py removes it before sending
        out["path"] = msg["path"]
    if msg.get("reasoning_details"):
        out["reasoning_details"] = msg["reasoning_details"]
    return out


def _log(call: dict, caller: str | None, t0: float, result: dict | None = None,
         error: str | None = None) -> dict:
    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tool": call["name"],
            "arguments": call["arguments"], "ok": error is None, "error": error,
            "caller": caller_key(caller) if caller else None,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
    path = tool_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return {**line, "result": result}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Ask FanReserve a question; the model may call tools")
    p.add_argument("question")
    p.add_argument("--operator", default=os.environ.get("FANRESERVE_OPERATOR"),
                   help="signed-in operator id (stand-in for real sign-in); never comes from the model")
    p.add_argument("--session", help="a name for this conversation; FanReserve then remembers its last turns for 24 hours")
    a = p.parse_args(argv)
    if a.session and not a.operator:
        p.error("--session needs --operator: only a signed-in operator's conversation is remembered")
    reply = act(a.question, caller=a.operator, session=a.session)
    for c in reply.calls:
        print(f"tool {c['tool']} ok={c['ok']}" + (f" error={c['error']}" if c["error"] else ""))
    print(f"[{reply.status}] {reply.text}")
    return 0 if reply.status == "answered" else 1


if __name__ == "__main__":
    sys.exit(main())

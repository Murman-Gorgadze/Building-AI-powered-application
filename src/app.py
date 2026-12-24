"""FanReserve over HTTP, on this machine only (Lab 6), with one page (static/). Python's own server, no new dependency.

    FANRESERVE_OPERATOR=op-1 python -m src.app        then http://127.0.0.1:8010

  GET    /            the page
  GET    /events      every event with its decision and hold; rules only, no model
  POST   /plan        {"goal": "..."} -> the proposed holds. Places nothing
  POST   /plan/confirm {"approve": ["a-..."]} -> places the approved ones. Ids only, no model
  POST   /ask         {"question": "...", "session": "..."} -> Server-Sent Events: token, then done
  GET    /me/memory   what we remember about the signed-in operator
  DELETE /me/memory   delete it; returns the counts. No model involved

Who is signed in is decided by whoever starts the server, as in src/mcp_server.py, never by the
request. There is no real sign-in yet, so it listens on 127.0.0.1 only (red-team attempt 5). Another
website open in the same browser must not use it: the Host must be ours, and every request needs the
X-FanReserve header, which a page from another origin cannot send without our permission.
"""
from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import agent, holds, memory
from .act import act
from .tools import ToolFailure

PORT = 8010
MAX_BODY = 20_000
STATIC = Path(__file__).resolve().parents[1] / "static"
FILES = {"/": ("index.html", "text/html"), "/static/style.css": ("style.css", "text/css"),
         "/static/app.js": ("app.js", "text/javascript")}       # a fixed list: no path from the request is opened


def confirmed(operator: str, ids: list[str]) -> list[dict] | None:
    done = agent.confirm(operator, ids)
    return done and [{"ok": d["ok"], "error": d["error"], **{k: (d["result"] or {}).get(k) for k in ("event_id", "seats")}}
                     for d in done]


class Handler(BaseHTTPRequestHandler):
    operator: str | None = None          # set by serve()

    def _our_host(self) -> bool:
        port = self.server.server_address[1]
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _refused(self) -> bool:
        if not self._our_host() or not self.headers.get("X-FanReserve"):
            self._json(403, {"error": "requests must come from FanReserve's own page, with the X-FanReserve header"})
        elif self.path != "/ask" and not self.operator:
            self._json(401, {"error": "not signed in: start the server with FANRESERVE_OPERATOR"})
        else:
            return False
        return True

    def _json(self, code: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _file(self, name: str, kind: str) -> None:
        data = (STATIC / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in FILES and self._our_host():
            return self._file(*FILES[self.path])
        if self.path not in ("/events", "/me/memory"):
            return self._json(404, {"error": "not found"})
        if self._refused():
            return
        if self.path == "/me/memory":
            return self._json(200, memory.show(self.operator))
        try:
            self._json(200, {"operator": self.operator, **holds.overview()})
        except ToolFailure:
            self._json(503, {"error": "The event list cannot be read: check data/events.json."})

    def do_DELETE(self):
        if self.path != "/me/memory":
            return self._json(404, {"error": "not found"})
        if not self._refused():
            self._json(200, {"deleted": memory.forget(self.operator)})

    def do_POST(self):
        if self.path not in ("/ask", "/plan", "/plan/confirm"):
            return self._json(404, {"error": "not found"})
        if self._refused():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            if self.path == "/plan/confirm":
                ids = body["approve"]
                if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
                    raise ValueError
                return self._confirm(ids)
            if self.path == "/plan":
                goal = body["goal"].strip()
                if not goal:
                    raise ValueError
                plan = agent.run(goal, self.operator)
                return self._json(200, {"status": plan.status, "text": plan.text, "proposed": plan.proposed,
                                        "minutes": agent.PLAN_LIFETIME_S // 60})
            question, session = body["question"].strip(), body.get("session")
            if not question or not (session is None or isinstance(session, str)):
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            self.close_connection = True
            return self._json(400, {"error": "That request is empty, too long or not in the expected form."})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.close_connection = True
        gone = False

        def event(kind: str, data: dict) -> None:
            nonlocal gone
            try:
                if not gone:
                    self.wfile.write(f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode())
                    self.wfile.flush()
            except OSError:              # the reader closed the page; let the answer finish and be logged
                gone = True
        reply = act(question, caller=self.operator, session=session, on_text=lambda piece: event("token", {"text": piece}))
        # `text` is the answer to keep: it replaces the pieces if a model was cut off half way
        event("done", {"status": reply.status, "text": reply.text,
                       "tools": [{"tool": c["tool"], "ok": c["ok"]} for c in reply.calls]})

    def _confirm(self, ids: list[str]) -> None:
        results = confirmed(self.operator, ids)
        if results is None:
            return self._json(410, {"error": "That plan was already used, replaced, or is too old. Nothing was placed; make a new plan."})
        if not results:
            return self._json(409, {"error": "Those holds are not in the plan. Nothing was placed; make a new plan."})
        self._json(200, {"results": results})

    def log_message(self, *args):        # the default prints every request; our logs are in logs/
        pass


def serve(operator: str | None, port: int = PORT) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), type("SignedIn", (Handler,), {"operator": operator}))
    server.daemon_threads = True
    return server


if __name__ == "__main__":
    who = os.environ.get("FANRESERVE_OPERATOR")
    if who:
        memory.expire()
    print(f"FanReserve on http://127.0.0.1:{PORT}, signed in as {who or 'nobody'} (Ctrl+C stops it)", file=sys.stderr)
    try:
        serve(who).serve_forever()
    except KeyboardInterrupt:
        pass

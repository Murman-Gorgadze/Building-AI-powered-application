"""Streaming, through the adapter, the chain and the web endpoint. Offline: the SDK client is a stand-in."""
import http.client
import json
import threading
import time
from types import SimpleNamespace as NS

import pytest

from src import app, llm, memory, router
from src.act import act
from src.contracts import WatchEvent


def text(piece):
    return NS(usage=None, choices=[NS(delta=NS(content=piece, tool_calls=None, model_extra={}))])


def tool(index, arguments, id=None, name=None, extra=None):
    f = NS(name=name, arguments=arguments)
    return NS(usage=None, choices=[NS(delta=NS(content=None, model_extra=extra or {},
                                               tool_calls=[NS(index=index, id=id, function=f)]))])


END = NS(usage=NS(prompt_tokens=50, completion_tokens=9), choices=[])


class Down(Exception):
    status_code = 503


@pytest.fixture
def provider(monkeypatch):
    """provider(cheap=[[chunks of turn 1], ...], backup=...); an exception in a turn is raised there."""
    asked = []

    def install(**turns):
        def client(path=None):
            def create(**kw):
                assert kw["stream"] and kw["stream_options"] == {"include_usage": True}
                asked.append((path, kw))
                for c in turns[path].pop(0):
                    if isinstance(c, Exception):
                        raise c
                    if callable(c):
                        c()
                        continue
                    yield c
            api = NS(chat=NS(completions=NS(create=create)))
            api.with_options = lambda **kw: api
            return api
        monkeypatch.setattr(llm, "client", client)
        return asked
    return install


def test_pieces_join_into_the_answer_and_one_line_is_logged_after_the_last(provider, usage_log):
    provider(cheap=[[text("Hold "), text("5,000 "), text("seats."), END]])
    pieces = []
    reply = act("q", on_text=pieces.append)
    assert pieces == ["Hold ", "5,000 ", "seats."] and reply.text == "Hold 5,000 seats."
    (line,) = [json.loads(x) for x in usage_log.read_text().splitlines()]
    assert (line["tokens_in"], line["tokens_out"]) == (50, 9) and 0 <= line["ttft_ms"] <= line["latency_ms"]


def test_tool_calls_in_fragments_are_put_together_and_go_through_the_gates(provider):
    thought = {"reasoning_details": [{"type": "reasoning.text", "index": 0, "text": "th"}]}
    more = {"reasoning_details": [{"type": "reasoning.text", "index": 0, "text": "ink"}]}
    asked = provider(cheap=[[tool(0, '{"day": "2026-', id="a", name="check_day", extra=thought), tool(1, '{"day": "never"}', id="b", name="check_day"),
                             tool(0, '11-22"}', extra=more), END], [text("27."), END]])
    reply = act("q", on_text=lambda p: None)
    assert [c["ok"] for c in reply.calls] == [True, False] and reply.calls[0]["result"]["day_points"] == 27
    turn = next(m for m in asked[1][1]["messages"] if m["role"] == "assistant")
    assert turn["reasoning_details"] == [{"type": "reasoning.text", "index": 0, "text": "think"}]


def test_plan_b_answers_only_if_the_reader_has_seen_nothing_yet(provider):
    provider(cheap=[[Down("503")]], backup=[[text("From plan B."), END]])
    assert act("q", on_text=lambda p: None).text == "From plan B."
    asked = provider(cheap=[[text("Hold 5"), Down("503")]], backup=[[text("Other"), END]])
    asked.clear()
    pieces = []
    reply = act("q", on_text=pieces.append)
    assert pieces == ["Hold 5"] and (reply.status, reply.text) == ("stopped", router.SORRY)
    assert [p for p, _ in asked] == ["cheap"]


def test_a_stream_that_goes_quiet_counts_as_down(provider, monkeypatch):
    monkeypatch.setattr(router, "TIMEOUT_S", 0.05)
    provider(cheap=[[lambda: time.sleep(0.5), text("late")]], backup=[[text("In time."), END]])
    assert act("q", on_text=lambda p: None).text == "In time."


# ---------------------------------------------------------------- the endpoints

@pytest.fixture
def site():
    servers = []

    def start(operator="op-1"):
        s = app.serve(operator, port=0)
        servers.append(s)
        threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        port = s.server_address[1]

        def call(method, path, body=None, **headers):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request(method, path, body and json.dumps(body), {"X-FanReserve": "1", **{k.replace("_", "-"): v for k, v in headers.items() if v}}
                      if headers.get("X_FanReserve", 1) else {k: v for k, v in headers.items() if v})
            r = c.getresponse()
            out = r.status, r.read().decode()
            c.close()
            return out
        return call
    yield start
    for s in servers:
        s.shutdown(), s.server_close()


def test_ask_streams_events_and_remembers_the_turn(provider, site):
    provider(cheap=[[text("Busy "), text("day."), END]])
    status, body = site()("POST", "/ask", {"question": "Is it busy?", "session": "s1"})
    events = [e.split("\n") for e in body.strip().split("\n\n")]
    assert status == 200 and [e[0] for e in events] == ["event: token", "event: token", "event: done"]
    assert json.loads(events[-1][1][6:]) == {"status": "answered", "text": "Busy day.", "tools": []}
    assert memory.recent_turns("op-1", "s1")[0]["content"] == "Is it busy?"


def test_see_and_delete_my_memory_without_a_model(site):
    call = site()
    memory.watch_event(WatchEvent(event_id="ucl-1"), caller="op-1")
    assert json.loads(call("GET", "/me/memory")[1])["watching"] == ["ucl-1"]
    assert json.loads(call("DELETE", "/me/memory")[1]) == {"deleted": {"watching": 1, "turns": 0}}
    assert json.loads(call("GET", "/me/memory")[1])["watching"] == []


def test_another_website_or_nobody_signed_in_is_refused(site):
    call = site()
    memory.watch_event(WatchEvent(event_id="ucl-1"), caller="op-1")
    assert call("DELETE", "/me/memory", X_FanReserve=None)[0] == 403
    assert call("GET", "/me/memory", Host="evil.example")[0] == 403
    assert memory.watched("op-1") == ["ucl-1"]
    assert site(operator=None)("GET", "/me/memory")[0] == 401


@pytest.mark.parametrize("body", [None, {}, {"question": "  "}, {"question": 5}, {"question": "x", "session": 5}, {"question": "x" * 30_000}])
def test_a_bad_request_is_a_400_and_asks_no_model(site, body, monkeypatch):
    monkeypatch.setattr(app, "act", lambda *a, **k: pytest.fail("asked a model"))
    assert site()("POST", "/ask", body)[0] == 400

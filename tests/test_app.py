"""The page's endpoints: the plan, the yes, and the files. Offline."""
import json

import pytest

from src import agent, app, holds
from tests.test_agent import CON, UCL, scripted
from tests.test_stream import site  # noqa: F401  (a fixture)


@pytest.fixture
def planner(monkeypatch):
    """The page's planner answers from a script."""
    real = agent.run
    monkeypatch.setattr(agent, "run", lambda goal, operator: real(goal, operator, model=scripted([UCL, CON], "Two holds.")))


def test_the_page_places_only_what_was_ticked_and_only_once(site, planner):  # noqa: F811
    call = site()
    plan = json.loads(call("POST", "/plan", {"goal": "review"})[1])
    assert plan["status"] == "needs_confirmation" and len(plan["proposed"]) == 2 and holds.holds() == []
    ucl = plan["proposed"][0]["id"]
    status, body = call("POST", "/plan/confirm", {"approve": [ucl]})
    assert status == 200 and json.loads(body)["results"] == [{"ok": True, "error": None, "event_id": "ucl-1", "seats": 5000}]
    assert [h["event_id"] for h in holds.holds()] == ["ucl-1"]
    assert call("POST", "/plan/confirm", {"approve": [ucl]})[0] == 410 and len(holds.holds()) == 1
    rows = {e["event_id"]: e for e in json.loads(call("GET", "/events")[1])["events"]}
    assert rows["ucl-1"]["held"] == 5000 and rows["con-1"]["held"] == 0


def test_the_yes_carries_ids_only(site, planner):  # noqa: F811
    call = site()
    call("POST", "/plan", {"goal": "review"})
    assert call("POST", "/plan/confirm", {"approve": [{"event_id": "ucl-1", "seats": 50000}]})[0] == 400
    assert call("POST", "/plan/confirm", {"approve": []})[0] == 400
    assert call("POST", "/plan/confirm", {"approve": ["a-made-up"]})[0] == 409 and holds.holds() == []


def test_the_events_need_no_model_and_show_every_decision(site):  # noqa: F811
    rows = {e["event_id"]: e for e in json.loads(site()("GET", "/events")[1])["events"]}
    assert {k: (v["action"], v["seats"]) for k, v in rows.items()} == {
        "bb-1": ("WATCH", 0), "ucl-1": ("RESERVE", 5000), "con-1": ("RESERVE", 1000), "rug-1": ("WATCH", 0), "thr-1": ("SKIP", 0)}


def test_the_page_is_served_from_a_fixed_list_and_only_to_our_host(site):  # noqa: F811
    call = site()
    assert "<title>FanReserve</title>" in call("GET", "/")[1]
    for path in ("/static/../src/app.py", "/static/%2e%2e/.env", "/data/events.json", "/static/"):
        assert call("GET", path)[0] == 404
    assert call("GET", "/", Host="evil.example")[0] == 404
    assert "innerHTML" not in (app.STATIC / "app.js").read_text()


def test_another_website_cannot_plan_or_confirm(site, planner):  # noqa: F811
    call = site()
    for path in ("/plan", "/plan/confirm"):
        assert call("POST", path, {"goal": "x", "approve": ["a"]}, X_FanReserve=None)[0] == 403
    assert site(operator=None)("POST", "/plan", {"goal": "x"})[0] == 401

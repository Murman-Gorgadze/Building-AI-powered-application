"""The hold planner, offline: the "model" is a script, so each test decides exactly what it asks for.
The first two tests are the course's (Lab-7/templates/test_agent.py)."""
import json

import pytest

from src import agent, holds, tools
from src.agent import confirm, main, run

OP = "op-1"
UCL = ("propose_hold", {"event_id": "ucl-1"})       # RESERVE 78, 5,000 seats
CON = ("propose_hold", {"event_id": "con-1"})       # RESERVE 65, 1,000 seats


def scripted(*turns):
    """Each turn is a list of (tool, arguments) calls, or the final text."""
    left = list(turns)

    def model(messages, schemas):
        model.seen, model.schemas = messages, schemas
        turn = left.pop(0)
        if isinstance(turn, str):
            return {"content": turn, "tool_calls": []}
        return {"content": None, "tool_calls": [{"id": f"c{len(messages)}-{i}", "name": n, "arguments": json.dumps(a)}
                                                for i, (n, a) in enumerate(turn)]}
    return model


def planned(*proposals):
    return run("plan", OP, model=scripted(list(proposals), "Proposed."))


def ids(plan):
    return [a["id"] for a in plan.proposed]


def test_the_gate_blocks_until_a_person_says_yes():
    plan = planned(UCL)
    assert plan.status == "needs_confirmation" and "HOLD 5,000 seats · ucl-1" in plan.proposed[0]["summary"]
    assert holds.holds() == []                                   # proposed is not placed
    assert confirm(OP, ids(plan))[0]["ok"]
    assert [(h["event_id"], h["seats"]) for h in holds.holds()] == [("ucl-1", 5000)]
    assert confirm(OP, ids(plan)) is None                        # a plan works once
    assert len(holds.holds()) == 1


def test_the_loop_stops_after_max_steps_and_leaves_no_plan():
    plan = run("plan", OP, model=scripted(*[[UCL]] * 10), max_steps=4)
    assert plan.status == "stopped" and "4 steps" in plan.text
    assert confirm(OP, ["a-anything"]) is None and holds.holds() == []


def test_a_model_that_makes_one_call_per_turn_still_finishes():
    """The live run of 2026-12-24 that stopped at 6 turns: list, 4 checks, 2 proposals, DONE."""
    listed = holds.list_events(holds.ListEvents(from_day="2026-10-20", to_day="2026-10-31")).events
    checks = [[("check_reserve", e.model_dump(mode="json"))] for e in listed]
    assert len(checks) == 4
    plan = run("plan", OP, model=scripted([OCTOBER], *checks, [UCL], [CON], "DONE"))
    assert plan.status == "needs_confirmation" and [a["event_id"] for a in plan.proposed] == ["ucl-1", "con-1"]
    assert all(t["ok"] for t in plan.trace) and plan.trace[-1]["step"] == 7
    assert holds.holds() == []


def test_no_model_is_ever_offered_a_tool_that_places_a_hold():
    model = scripted("Nothing to do.")
    run("plan", OP, model=model)
    assert {s["function"]["name"] for s in model.schemas} == {"list_events", "check_reserve", "propose_hold"}
    assert not {"place_hold", "propose_hold"} & set(tools.TOOLS)          # the question agent and the MCP server
    plan = run("plan", OP, model=scripted([("place_hold", {"event_id": "ucl-1", "seats": 5000})], "Done!"))
    assert plan.trace[0]["ok"] is False and plan.proposed == [] and holds.holds() == []


def test_only_the_approved_holds_are_placed():
    plan = planned(UCL, CON)
    confirm(OP, [plan.proposed[1]["id"], "a-made-up"])
    assert [h["event_id"] for h in holds.holds()] == ["con-1"]


def test_another_operator_cannot_confirm_the_plan():
    plan = planned(UCL)
    assert confirm("op-2", ids(plan)) is None and confirm("", ids(plan)) is None
    assert holds.holds() == [] and confirm(OP, ids(plan))[0]["ok"]


def test_a_yes_to_an_old_plan_places_nothing(monkeypatch):
    plan = planned(UCL)
    now = agent.time.time()
    monkeypatch.setattr(agent.time, "time", lambda: now + agent.PLAN_LIFETIME_S + 1)
    assert confirm(OP, ids(plan)) is None and holds.holds() == []


def test_a_new_plan_replaces_the_old_one():
    old = planned(UCL)
    planned(CON)
    assert confirm(OP, ids(old)) == [] and holds.holds() == []


def test_what_was_shown_must_be_what_runs(monkeypatch, tmp_path):
    plan = planned(UCL)
    changed = json.loads(holds.EVENTS_PATH.read_text(encoding="utf-8"))
    next(e for e in changed["events"] if e["event_id"] == "ucl-1")["capacity"] = 60000
    path = tmp_path / "events.json"
    path.write_text(json.dumps(changed), encoding="utf-8")
    monkeypatch.setattr(holds, "EVENTS_PATH", path)
    done = confirm(OP, ids(plan))
    assert not done[0]["ok"] and "5,000 seats then, 6,000 now" in done[0]["error"] and holds.holds() == []


@pytest.mark.parametrize("args, says", [
    ({"event_id": "thr-1"}, "scores SKIP"), ({"event_id": "rug-1"}, "scores WATCH"),
    ({"event_id": "nope"}, "no event"), ({"event_id": "ucl-1", "seats": 20000}, "seats: Extra inputs"),
])
def test_a_proposal_that_cannot_work_is_refused_with_advice(args, says):
    plan = planned(("propose_hold", args))
    assert plan.status == "answered" and plan.proposed == [] and says in plan.trace[0]["error"]


def test_an_event_is_held_once():
    confirm(OP, ids(planned(UCL, UCL)))
    assert len(holds.holds()) == 1
    assert "already has a hold" in planned(UCL).trace[0]["error"]


def test_the_model_reads_the_events_inside_the_fence():
    model = scripted([("list_events", {"from_day": "2026-10-20", "to_day": "2026-10-31"})], "Done.")
    run("plan", OP, model=model)
    text = model.seen[-1]["content"]
    assert text.startswith("<<<untrusted>>>") and all(e in text for e in ("ucl-1", "con-1", "rug-1", "thr-1"))
    assert "bb-1" not in text and '"days_out": 21' in text


def test_command_line_needs_two_commands_to_place_a_hold(monkeypatch, capsys):
    monkeypatch.setattr(agent.router, "complete", lambda m, s, job, turns=[[UCL], "One hold."]: (
        scripted(turns.pop(0))(m, s)))
    assert main(["--operator", OP, "plan", "review"]) == 0
    out = capsys.readouterr().out
    assert "Nothing has been placed yet" in out and holds.holds() == []
    the_id = next(w for w in out.split() if w.startswith("a-"))
    assert main(["--operator", OP, "confirm", the_id]) == 0
    assert "placed: 5,000 seats for ucl-1" in capsys.readouterr().out
    assert main(["--operator", OP, "confirm", the_id]) == 1


def test_no_operator_no_plan_and_the_holds_file_never_names_the_operator():
    assert run("plan", "", model=scripted([UCL], "x")).status == "stopped"
    confirm(OP, ids(planned(UCL)))
    assert OP not in holds.holds_path().read_text()


OCTOBER = ("list_events", {"from_day": "2026-10-20", "to_day": "2026-10-31"})
WRONG = "**Proposed**: thr-1 (Wed 2026-10-27) is placed."          # what a real model wrote on 2026-12-24: it is a Tuesday


def test_the_summary_is_written_by_code_not_by_the_model():
    plan = run("plan", OP, model=scripted([OCTOBER], [UCL, CON], WRONG))
    assert plan.text.splitlines() == [
        "Checked 2026-10-20 to 2026-10-31: 4 events. Proposed 2 holds, 6,000 seats in total.", "", "Left out:",
        "rug-1 · rugby, tier 2 · Sun 2026-10-25 · WATCH, score 42",
        "thr-1 · theatre, tier 3 · Tue 2026-10-27 · SKIP, score 12"]


def test_a_reserve_event_the_model_forgot_is_named():
    plan = run("plan", OP, model=scripted([OCTOBER], [UCL], "DONE"))
    assert "con-1 · concert, tier 2 · Sat 2026-10-24 · RESERVE, score 65: the planner missed this one" in plan.text
    assert "Proposed 1 hold, 5,000 seats" in plan.text and [a["event_id"] for a in plan.proposed] == ["ucl-1"]


def test_an_event_already_held_is_left_out_with_that_reason():
    confirm(OP, ids(planned(UCL)))
    plan = run("plan", OP, model=scripted([OCTOBER], [CON], "DONE"))
    assert "ucl-1 · football, tier 1 · Fri 2026-10-23 · already has a hold of 5,000 seats" in plan.text


def test_nothing_to_propose_is_said_by_code_and_no_events_by_the_model():
    late = ("list_events", {"from_day": "2026-10-25", "to_day": "2026-10-31"})
    assert "2 events. Proposed no holds." in run("plan", OP, model=scripted([late], WRONG)).text
    assert run("plan", OP, model=scripted("Which dates?")).text == "Which dates?"
    assert run("plan", OP, model=scripted("")).text == agent.NO_EVENTS


def test_an_event_list_that_breaks_leaves_no_plan(monkeypatch, tmp_path):
    turns = scripted([OCTOBER], [UCL], "DONE")

    def model(messages, schemas):
        if len(messages) > 4:
            monkeypatch.setattr(holds, "EVENTS_PATH", tmp_path / "gone.json")
        return turns(messages, schemas)
    plan = run("plan", OP, model=model)
    assert plan.status == "stopped" and confirm(OP, ["a-anything"]) is None

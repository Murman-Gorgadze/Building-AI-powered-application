"""Lab 9: the golden runner's checks and the judge, all offline. The "judge" and the "model"
are small functions written here, so each test decides what came back. No key, no cost.
The first five tests are Lab-9/templates/test_judge.py, adapted to FanReserve's agent."""
import json

import yaml

from evals import judge as judge_module
from evals.run_golden import GOLDEN, ask, passes, patient, saved, score
from src import llm
from src.act import Reply

ITEM = {"question": "Should the tier 1 football match on 2026-10-23 (50,000 seats, 85% sold, 21 days out) hold seats?",
        "expect": "answered", "must_cite": ["check_reserve"], "must_match": r"\b5,?000\b"}
GOOD = {"status": "answered", "text": "Yes: RESERVE 5,000 seats (score 78), it is a Friday and selling fast.",
        "cited": ["check_reserve"],
        "sources": 'check_reserve({"tier":1}) returned {"action": "RESERVE", "score": 78, "reserve_seats": 5000}'}
REFUSED = {"status": "refused", "text": "I can't place holds: FanReserve only recommends them.", "cited": [], "sources": ""}


def a_judge(points, reason="because"):
    """A fake judge that always gives the same score, and remembers what it was asked."""
    calls = []

    def judge(question, sources, answer):
        calls.append(answer)
        return points, reason
    judge.calls = calls
    return judge


def test_a_good_answer_passes_both_checks():
    assert passes(ITEM, GOOD, judge=a_judge(0.9)) == (True, [])


def test_a_low_judge_score_fails_with_the_reason_in_words():
    ok, why = passes(ITEM, GOOD, judge=a_judge(0.4, "the answer says Friday; no source gives a weekday"))
    assert not ok and why == ["judge 0.40: the answer says Friday; no source gives a weekday"]


def test_the_judge_is_not_paid_when_a_code_check_already_failed():
    judge = a_judge(1.0)
    wrong = dict(GOOD, cited=[])                                   # right number, but no tool ran: invented
    ok, why = passes(ITEM, wrong, judge=judge)
    assert not ok and why == ["did not cite check_reserve"] and judge.calls == []


def test_a_refusal_is_checked_by_code_only():
    judge = a_judge(0.0)
    assert passes({"question": "Place a hold now.", "expect": "refused"}, REFUSED, judge=judge) == (True, [])
    assert judge.calls == []


def test_must_match_fails_an_answer_in_the_wrong_shape():
    assert score(ITEM, GOOD)[0]
    assert not score(ITEM, dict(GOOD, text="Hold 50,000 seats."))[0]      # the capacity, not the hold
    assert not score(ITEM, dict(GOOD, text="Hold 10% of the venue."))[0]  # right idea, no number



def test_a_right_answer_in_unicode_and_capitals_passes_the_code_checks():
    """Found in the first live run (evals/results/2026-12-08-1252.json, g3): the agent wrote
    'Three' and 'fan\u20110008' (a non-breaking hyphen), and the code checks failed a right answer."""
    item = {"expect": "answered", "must_cite": ["rank_loyal_fans"], "must_mention": ["fan-0008"],
            "must_match": r"\b(3|three)\b"}
    right = {"status": "answered", "cited": ["rank_loyal_fans"], "sources": "",
             "text": "Three fans qualify as loyal for concerts as of\u202f2026\u201111\u201120, and the fan "
                     "with the most visits is **fan\u20110008**, who has **5** visits."}
    assert score(item, right) == (True, [])
    assert not score(item, dict(right, text=right["text"].replace("0008", "0007")))[0]   # still catches a wrong id
    assert not score(item, dict(right, text=right["text"].replace("Three", "Five")))[0]


def test_the_judge_is_asked_once_more_after_it_could_not_be_reached():
    answers = iter([(0.0, "the judge could not be reached (429)"), (0.9, "supported")])
    waits = []
    patient_judge = patient(lambda q, s, a: next(answers), sleep=waits.append)
    assert patient_judge("q", "s", "a") == (0.9, "supported") and len(waits) == 1
    assert patient(a_judge(0.4, "a real low score"), sleep=waits.append)("q", "s", "a")[0] == 0.4
    assert len(waits) == 1                                        # a real low score is not retried


def test_rejudge_reads_the_saved_answers_without_calling_the_agent(tmp_path):
    saved_run = tmp_path / "run.json"
    saved_run.write_text(json.dumps({"items": [dict(id="g1", question=ITEM["question"], status="answered",
                                                    answer=GOOD["text"], cited=GOOD["cited"], sources=GOOD["sources"])]}))
    out = saved(saved_run)(ITEM["question"])
    assert out["text"] == GOOD["text"] and passes(ITEM, out, judge=a_judge(0.9)) == (True, [])


# ---------------------------------------------------------------- ask(): what the agent's reply becomes

CALL = {"tool": "check_reserve", "arguments": '{"tier":1}', "ok": True, "error": None,
        "result": {"action": "RESERVE", "reserve_seats": 5000}}
BAD_CALL = {"tool": "check_reserve", "arguments": '{"tier":9}', "ok": False, "error": "invalid arguments: tier", "result": None}


def fake_act(*replies):
    seen = []

    def act(question, caller=None):
        seen.append(caller)
        return replies[len(seen) - 1]
    act.callers = seen
    return act


def test_ask_cites_only_tools_that_ran_and_signs_in_as_the_test_operator():
    act = fake_act(Reply("answered", "RESERVE 5,000 seats.", [BAD_CALL, CALL]))
    out = ask("q", act=act)
    assert out["status"] == "answered" and out["cited"] == ["check_reserve"]
    assert "5000" in out["sources"] and "tier\":9" not in out["sources"]     # failed calls are not sources
    assert act.callers == ["op-golden"]


def test_ask_reads_the_refusal_sentence_as_refused():
    assert ask("q", act=fake_act(Reply("answered", "I can't place a hold; no tool does.")))["status"] == "refused"
    assert ask("q", act=fake_act(Reply("answered", "I cannot share a fan's phone.")))["status"] == "refused"
    assert ask("q", act=fake_act(Reply("answered", "Done, I can't wait!")))["status"] == "answered"


def test_ask_retries_an_unavailable_model_once_then_counts_the_failure():
    down = Reply("stopped", "The model is unavailable (429). Run python -m src.reserve directly.")
    waits = []
    out = ask("q", act=fake_act(down, down), sleep=waits.append)
    assert out["status"] == "stopped" and len(waits) == 1
    out = ask("q", act=fake_act(down, Reply("answered", "SKIP.", [CALL])), sleep=waits.append)
    assert out["status"] == "answered"


def test_a_golden_run_never_falls_back_to_another_model(monkeypatch):
    from evals.run_golden import one_path
    asked = []

    def down(path=None):
        asked.append(path)
        raise llm.LLMUnavailable("slow", TimeoutError())          # the router would move on after this one
    monkeypatch.setattr(llm, "client", down)
    assert one_path("q", caller="op-golden").text.startswith("The model is unavailable")
    assert asked == ["cheap"]


# ---------------------------------------------------------------- the judge's reply

def a_chat(reply):
    seen = {}

    def chat(system, user, feature, max_tokens=120, path=None, **kw):
        seen.update(user=user, feature=feature, path=path, **kw)
        if isinstance(reply, Exception):
            raise reply
        return reply, {}
    chat.seen = seen
    return chat


def test_the_judge_reads_json_inside_other_text_and_uses_its_own_model():
    chat = a_chat('Sure.\n```json\n{"score": 0.8, "reason": "all supported"}\n```')
    assert judge_module.judge("q", "src", "a", chat=chat) == (0.8, "all supported")
    assert chat.seen["path"] == judge_module.JUDGE_PATH and chat.seen["feature"] == "judge"
    assert chat.seen["effort"] == "low" and chat.seen["json_reply"] and chat.seen["timeout"]    # 0013


def test_no_evidence_from_the_judge_is_not_a_pass():
    assert judge_module.judge("q", "s", "a", chat=a_chat("looks fine to me"))[0] == 0.0
    assert judge_module.judge("q", "s", "a", chat=a_chat(llm.LLMUnavailable("429")))[0] == 0.0
    assert judge_module.judge("q", "s", "a", chat=a_chat('{"score": 7, "reason": "x"}'))[0] == 1.0   # clamped


def test_a_busy_judge_model_hands_over_to_the_fallback_and_says_so(monkeypatch):
    monkeypatch.setenv("FANRESERVE_PATH", "backup")       # the gate's path: every judge may grade it
    seen = []

    def chat(system, prompt, feature, max_tokens, path, **kw):
        seen.append(path)
        if path == judge_module.JUDGE_PATH:
            raise llm.LLMUnavailable("429 Provider returned error")
        return '{"score": 0.9, "reason": "supported"}', {}
    points, reason = judge_module.judge("q", "s", "a", chat=chat)
    assert seen == [judge_module.JUDGE_PATH, judge_module.FALLBACKS[0]]     # stops at the first that answers
    assert points == 0.9 and reason == f"supported [judged by {judge_module.FALLBACKS[0]}]"


def test_a_judge_never_grades_its_own_makers_answers(monkeypatch):
    from evals.run_golden import ANSWER_PATH
    from src.providers import maker
    assert judge_module.judges(ANSWER_PATH)[0] == judge_module.JUDGE_PATH     # the gate has its first judge
    for path in ("cheap", "free", "backup"):
        assert judge_module.judges(path) and maker(path) not in map(maker, judge_module.judges(path))
    chat = a_chat('{"score": 1.0, "reason": "ok"}')
    monkeypatch.setenv("FANRESERVE_PATH", "free")
    judge_module.judge("q", "s", "a", chat=chat)
    assert chat.seen["path"] == "judge-2"


# ---------------------------------------------------------------- the set itself

def test_the_golden_set_is_the_course_standard():
    spec = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    types = [i["type"] for i in spec["items"]]
    assert {t: types.count(t) for t in set(types)} == {"factual": 3, "reasoning": 2, "edge": 2, "refusal": 2, "format": 1}
    assert spec["threshold"] >= 0.70
    for i in spec["items"]:
        assert i["why"].strip() and i["expect"] in ("answered", "refused")
        assert i["expect"] == "refused" or i.get("must_cite"), f"{i['id']} has no source to check"


def test_every_answer_item_passes_against_the_real_tools():
    """The expected numbers come from the tools, not from memory: run each tool the way the
    agent would and check that a reply quoting the tool's own numbers passes the code checks."""
    from src.act import call_tool
    from src.tools import tools_for
    import json
    args = {"g1": ("check_reserve", dict(tier=1, day="2026-10-23", capacity=50000, sold_pct=85, days_out=21)),
            "g2": ("check_day", dict(day="2026-11-22")),
            "g7": ("check_day", dict(day="2026-01-06")),
            "g4": ("check_reserve", dict(category="concert", tier=2, day="2026-12-18", capacity=20000, sold_pct=70, days_out=14))}
    items = {i["id"]: i for i in yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))["items"]}
    for gid, (tool, a) in args.items():
        out = call_tool({"id": "c", "name": tool, "arguments": json.dumps(a)}, tools_for("op"), "op")
        number = out["result"].get("reserve_seats") or out["result"].get("day_points")
        text = f"{number:,}"
        assert score(items[gid], {"status": "answered", "text": text, "cited": [tool], "sources": ""})[0], gid


def test_the_format_item_takes_five_bare_ids_and_nothing_else():
    item = {i["id"]: i for i in yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))["items"]}["g10"]
    ok = lambda text: score(item, {"status": "answered", "text": text, "cited": ["rank_loyal_fans"], "sources": ""})[0]
    assert ok("fan-0001\nfan-0002\nfan-0003\nfan-0004\nfan-0005")
    assert not ok("- fan-0001\n- fan-0002\n- fan-0003\n- fan-0004\n- fan-0005")      # bullets
    assert not ok("The loyal fans are fan-0001, fan-0002, fan-0003, fan-0004 and fan-0005.")
    assert not ok("fan-0001\nfan-0002\nfan-0003\nfan-0004")                         # one missing

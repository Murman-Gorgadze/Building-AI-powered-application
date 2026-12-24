"""The fallback chain, offline. The first three tests are the course's (Lab-8/templates/test_router.py)."""
import json
from types import SimpleNamespace as NS

import pytest

from src import llm, router
from src.act import act
from src.reason import explain, template
from src.router import CACHE, SORRY, chain, complete, summary
from tests.test_reason import BIG

QUESTION = [{"role": "user", "content": "Why does the 23 Oct tier 1 match hold seats?"}]
FIRST, SECOND = chain()


class Down(Exception):
    status_code = 503


class OurBug(Exception):
    status_code = 400


def models(down=(), error=Down):
    """A fake provider. Paths named in `down` raise; the others answer with their own name."""
    def call(messages, tools, timeout, model, job):
        call.asked.append(model)
        if model in down:
            raise error(f"{model} is down")
        return {"content": f"answered by {model}", "tool_calls": [], "usage": {"cost_usd": 0.001}}
    call.asked = []
    return call


def test_the_second_model_answers_when_the_first_is_down():
    assert complete(QUESTION, call=models(down=[FIRST]))["content"] == f"answered by {SECOND}"
    assert summary()["answered_by_a_fallback"] == 1


def test_everything_down_gives_a_sentence_not_a_stack_trace():
    answer = complete(QUESTION, call=models(down=chain()))
    assert answer["content"] == SORRY and answer["degraded"] and answer["tool_calls"] == []
    assert not CACHE                                              # an apology is never cached


def test_our_own_bug_is_raised_not_hidden_by_the_next_model():
    call = models(down=[FIRST], error=OurBug)
    with pytest.raises(OurBug):
        complete(QUESTION, call=call)
    assert call.asked == [FIRST]


@pytest.mark.parametrize("status, moves_on", [(402, True), (404, True), (429, True), (500, True),
                                              (400, False), (401, False), (403, False)])
def test_which_answers_count_as_down(status, moves_on):
    error = Exception("x")
    error.status_code = status
    assert router.temporary(error) is moves_on
    assert router.temporary(llm.LLMUnavailable("wrapped by src/llm.py", error)) is moves_on


def test_a_timeout_counts_as_down_and_a_missing_key_does_not():
    assert router.temporary(llm.LLMUnavailable("slow", TimeoutError()))
    assert not router.temporary(llm.LLMUnavailable("OPENROUTER_API_KEY is not set"))


def test_the_chain_starts_on_the_path_in_use_and_never_asks_it_twice(monkeypatch):
    for path in ("cheap", "backup", "free"):
        monkeypatch.setenv("FANRESERVE_PATH", path)
        assert chain()[0] == path and len(set(chain())) == 2


def test_the_same_plain_question_is_paid_for_once_but_a_tool_turn_never_is():
    call = models()
    complete(QUESTION, call=call), complete(QUESTION, call=call)
    assert call.asked == [FIRST] and summary()["answered_from_cache"] == 1
    complete(QUESTION, [{"type": "function"}], call=call), complete(QUESTION, [{"type": "function"}], call=call)
    assert call.asked == [FIRST] * 3


def test_an_old_answer_is_asked_again(monkeypatch):
    call = models()
    complete(QUESTION, call=call)
    monkeypatch.setattr(router, "CACHE_TTL_S", 0)
    complete(QUESTION, call=call)
    assert len(call.asked) == 2


# ------------------------------------------- the two features, through the real adapter

class Provider:
    """Stands in for the SDK client: per path, an error to raise or a message to return."""
    def __init__(self, **replies):
        self.replies, self.sent, self.options = replies, [], []

    def __call__(self, path=None):
        def create(**kw):
            self.sent.append((path, kw))
            reply = self.replies[path]
            if isinstance(reply, list):
                reply = reply.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return NS(usage=NS(prompt_tokens=10, completion_tokens=5), choices=[NS(message=reply)])
        api = NS(chat=NS(completions=NS(create=create)))
        api.with_options = lambda **kw: self.options.append(kw) or api
        return api


def says(text=None, tool=None, reasoning=None):
    calls = [NS(id="t1", function=NS(name="check_day", arguments=json.dumps(tool)))] if tool else None
    return NS(content=text, tool_calls=calls, model_extra={"reasoning_details": reasoning})


def test_the_agent_answers_on_plan_b_and_tells_the_operator_when_all_are_down(monkeypatch):
    provider = Provider(cheap=Down("503"), backup=says("Use check_reserve first."))
    monkeypatch.setattr(llm, "client", provider)
    assert act("q").text == "Use check_reserve first."
    assert provider.options == [{"timeout": router.TIMEOUT_S, "max_retries": 0}] * 2
    monkeypatch.setattr(llm, "client", Provider(cheap=Down("503"), backup=Down("503")))
    reply = act("q")
    assert (reply.status, reply.text) == ("stopped", SORRY)


def test_one_models_private_reasoning_is_not_sent_to_another(monkeypatch):
    provider = Provider(cheap=[says(tool={"day": "2026-11-22"}, reasoning=[{"data": "x"}]), Down("503")],
                        backup=says("27 points."))
    monkeypatch.setattr(llm, "client", provider)
    assert act("How many points is 2026-11-22?").text == "27 points."
    (_, to_itself), (path, to_plan_b) = provider.sent[1:]
    turn = [m for m in to_itself["messages"] if m["role"] == "assistant"][0]
    other = [m for m in to_plan_b["messages"] if m["role"] == "assistant"][0]
    assert path == "backup" and turn["reasoning_details"] == [{"data": "x"}]
    assert "reasoning_details" not in other and "path" not in turn and "path" not in other


def test_the_operator_reason_is_cached_and_falls_back_to_the_template_not_to_sorry(monkeypatch):
    provider = Provider(cheap=says("Hold 5,000 seats: a tier 1 event on a Friday."))
    monkeypatch.setattr(llm, "client", provider)
    assert explain(BIG) == explain(BIG) == ("Hold 5,000 seats: a tier 1 event on a Friday.", "model")
    assert len(provider.sent) == 1 and "tools" not in provider.sent[0][1]
    CACHE.clear()
    monkeypatch.setattr(llm, "client", Provider(cheap=Down("503"), backup=Down("503")))
    sentence, source = explain(BIG)
    assert sentence == template(BIG) and source.startswith("template:no-model")

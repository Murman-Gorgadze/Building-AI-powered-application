import json
from types import SimpleNamespace

import pytest

from src import llm, providers


def fake_client(content="ok", prompt_tokens=600, completion_tokens=40, error=None):
    def create(**kw):
        if error:
            raise error
        fake_client.last_call = kw
        return SimpleNamespace(usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
                               choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_every_call_writes_one_usage_line(monkeypatch, usage_log):
    monkeypatch.setattr(llm, "client", lambda path=None: fake_client("  Hold 5,000 seats.  "))
    text, usage = llm.chat("sys", "user", feature="operator_reason")
    assert text == "Hold 5,000 seats."
    lines = usage_log.read_text().splitlines()
    assert len(lines) == 1
    logged = json.loads(lines[0])
    assert set(logged) == {"ts", "feature", "path", "model", "tokens_in", "tokens_out", "cost_usd", "latency_ms", "ok"}
    assert logged == usage
    assert (logged["feature"], logged["tokens_in"], logged["tokens_out"], logged["ok"]) == ("operator_reason", 600, 40, True)
    assert logged["cost_usd"] == pytest.approx((600 * 0.825 + 40 * 4.125) / 1e6)


def test_the_path_comes_from_the_environment(monkeypatch):
    monkeypatch.setitem(providers.PATHS, "other", ("openrouter", "someone/other-model"))
    monkeypatch.setitem(providers.PRICES, "someone/other-model", (0.30, 2.50))
    monkeypatch.setenv("FANRESERVE_PATH", "other")
    fc = fake_client()
    monkeypatch.setattr(llm, "client", lambda path=None: fc)
    _, usage = llm.chat("s", "u", feature="t")
    assert fake_client.last_call["model"] == "someone/other-model"
    assert fake_client.last_call["temperature"] == 0
    assert usage["path"] == "other"
    assert usage["cost_usd"] == pytest.approx((600 * 0.30 + 40 * 2.50) / 1e6)


def test_no_key_raises_without_network(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_clients", {})
    with pytest.raises(llm.LLMUnavailable, match="OPENROUTER_API_KEY"):
        llm.chat("s", "u", feature="t")


def test_provider_error_is_logged_and_wrapped(monkeypatch, usage_log):
    monkeypatch.setattr(llm, "client", lambda path=None: fake_client(error=TimeoutError("slow")))
    with pytest.raises(llm.LLMUnavailable, match="TimeoutError"):
        llm.chat("s", "u", feature="t")
    logged = json.loads(usage_log.read_text())
    assert logged["ok"] is False and logged["tokens_in"] == 0


def test_an_agent_turn_leaves_room_for_a_thinking_model(monkeypatch, usage_log):
    # 0008: at 400 tokens the free thinking model spent them all on reasoning and replied with nothing
    seen = {}

    def create(**kw):
        seen.update(kw)
        msg = SimpleNamespace(content="Hold 5,000 seats.", tool_calls=None, model_extra={})
        return SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
                               choices=[SimpleNamespace(message=msg)])
    monkeypatch.setattr(llm, "client", lambda path=None: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    out = llm.complete_tools([{"role": "user", "content": "q"}], tools=[])
    assert seen["max_tokens"] == llm.TOOL_TURN_MAX_TOKENS >= 4000
    assert out["content"] == "Hold 5,000 seats."
    assert json.loads(usage_log.read_text())["feature"] == "act"


def test_unknown_model_costs_zero_not_crash():
    assert llm.cost_usd("someone/new-model", 1000, 1000) == 0.0


def test_a_path_that_is_not_in_the_table_is_named_with_the_choices(monkeypatch):
    monkeypatch.setenv("FANRESERVE_PATH", "chaep")
    with pytest.raises(llm.LLMUnavailable, match="no path named 'chaep'.*cheap"):
        llm.chat("s", "u", feature="t")


def test_a_connection_that_stays_open_is_still_too_slow(monkeypatch, usage_log):
    # 2026-12-23: a judge call ran 202 s under the SDK's 20 s timeout
    import threading
    release = threading.Event()
    slow = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: release.wait(5))))
    slow.with_options = lambda **kw: slow
    monkeypatch.setattr(llm, "client", lambda path=None: slow)
    for call in (lambda: llm.chat("s", "u", feature="t", timeout=0.05), lambda: llm.complete_tools([], [], timeout=0.05)):
        with pytest.raises(llm.LLMUnavailable, match="no answer in 0.05 s") as failed:
            call()
        assert failed.value.kind == "TimeoutError"          # so src/router.py asks the next model
    release.set()
    assert [json.loads(x)["ok"] for x in usage_log.read_text().splitlines()] == [False, False]


def test_the_judges_settings_reach_the_request_and_others_do_not_get_them(monkeypatch):
    monkeypatch.setattr(llm, "client", lambda path=None: fake_client())
    llm.chat("s", "u", feature="judge", json_reply=True, effort="low")
    assert fake_client.last_call["response_format"] == {"type": "json_object"}
    assert fake_client.last_call["extra_body"] == {"reasoning": {"effort": "low"}}
    llm.chat("s", "u", feature="t")
    assert not {"response_format", "extra_body"} & set(fake_client.last_call)

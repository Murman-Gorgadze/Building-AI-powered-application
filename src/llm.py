"""The only file that talks to a model (docs/decisions/0003): chat() and, from Week 5, complete_tools().

Which model answers is a path name from src/providers.py (Lab 11), never a model name here.
Every call writes one line to logs/usage.jsonl: time, feature, path, model, tokens,
cost and latency. The key comes from the environment, never from a file in the repo. The client is built lazily, so importing this
module needs no key, and tests replace `client` with a fake.
"""
from __future__ import annotations

import json
import os
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from src import providers

# Room for one agent turn (complete_tools). Thinking models spend these tokens on reasoning before
# they answer: at 400 the 2026-12-11 CI run got empty or cut-off replies on 5 of 10 (decision 0008).
TOOL_TURN_MAX_TOKENS = 4000


class LLMUnavailable(RuntimeError):
    """No key, or the provider failed. Callers fall back to a non-model path.
    `kind` and `status_code` are the provider's own error, for src/router.py to decide what to do next."""

    def __init__(self, message: str, error: Exception | None = None):
        super().__init__(message)
        self.kind = type(error).__name__ if error else "LLMUnavailable"
        self.status_code = getattr(error, "status_code", None)


def log_path() -> Path:
    return Path(os.environ.get("FANRESERVE_USAGE_LOG", "logs/usage.jsonl"))


_clients: dict[str, object] = {}     # one client per supplier address, built on first use


def client(path: str | None = None):
    url, key, _model = providers.where(path)
    if not key:
        raise LLMUnavailable(f"{providers.key_name(path)} is not set; export it in your shell")
    if url not in _clients:
        from openai import OpenAI  # imported here so tests and CI never need the package to reach the network

        _clients[url] = OpenAI(base_url=url, api_key=key, timeout=20)
    return _clients[url]


def _resolve(path: str | None) -> tuple[str, str]:
    """(path name, model name). A typo in FANRESERVE_PATH is told to the caller, not a traceback."""
    path = providers.current(path)
    if path not in providers.PATHS:
        raise LLMUnavailable(f"no path named '{path}'; choose one of: {', '.join(providers.PATHS)}")
    return path, providers.where(path)[2]


def cost_usd(model_id: str, tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = providers.PRICES.get(model_id, (0.0, 0.0))
    return round((tokens_in * price_in + tokens_out * price_out) / 1_000_000, 8)


def log_usage(feature: str, path_name: str, model_id: str, tokens_in: int, tokens_out: int,
              latency_ms: int, ok: bool = True, ttft_ms: int | None = None) -> dict:
    line = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "feature": feature,
        "path": path_name,
        "model": model_id,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": cost_usd(model_id, tokens_in, tokens_out),
        "latency_ms": latency_ms,
        "ok": ok,
        **({"ttft_ms": ttft_ms} if ttft_ms is not None else {}),     # streamed: time to the first text
    }
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    return line


def _within(seconds: float | None, call):
    """call(), or TimeoutError after `seconds` of waiting. The SDK's own timeout is not enough: the
    gateway keeps a slow connection alive, and on 2026-12-23 a call ran 202 s under a 20 s timeout.
    The abandoned call finishes in a daemon thread; nobody reads its answer."""
    if not seconds:
        return call()
    box: dict = {}

    def work():
        try:
            box["value"] = call()
        except Exception as err:
            box["error"] = err
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise TimeoutError(f"no answer in {seconds} s")
    if "error" in box:
        raise box["error"]
    return box["value"]


def chat(system: str, user: str, feature: str, max_tokens: int = 120,
         path: str | None = None, timeout: float | None = None, json_reply: bool = False,
         effort: str | None = None) -> tuple[str, dict]:
    """One chat completion. Returns (text, usage line). Raises LLMUnavailable.
    `path` is a name from src/providers.py, for this call only (the judge uses it)."""
    path, model_id = _resolve(path)
    started = time.perf_counter()
    try:
        api = client(path)
        resp = _within(timeout, lambda: api.chat.completions.create(
            model=model_id,
            temperature=0,
            max_tokens=max_tokens,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            **({"response_format": {"type": "json_object"}} if json_reply else {}),
            **({"extra_body": {"reasoning": {"effort": effort}}} if effort else {}),     # how long it may think
        ))
    except LLMUnavailable:
        raise
    except Exception as err:  # network, 401, 429, 5xx: log the failed call, then let the caller fall back
        log_usage(feature, path, model_id, 0, 0, round((time.perf_counter() - started) * 1000), ok=False)
        raise LLMUnavailable(f"model call failed: {type(err).__name__}: {err}", err) from err
    u = resp.usage
    usage = log_usage(feature, path, model_id, u.prompt_tokens or 0, u.completion_tokens or 0,
                      round((time.perf_counter() - started) * 1000))
    return (resp.choices[0].message.content or "").strip(), usage


def _for_path(messages: list[dict], path: str) -> list[dict]:
    """The messages as this path may see them. `path` on an assistant turn is our own note of who wrote
    it. reasoning_details go back only to the model that wrote them: another one may refuse them."""
    out = []
    for m in messages:
        wrote = m.get("path", path)
        out.append({k: v for k, v in m.items()
                    if k != "path" and (k != "reasoning_details" or wrote == path)})
    return out


def complete_tools(messages: list[dict], tools: list[dict], feature: str = "act",
                   max_tokens: int = TOOL_TURN_MAX_TOKENS, path: str | None = None,
                   timeout: float | None = None, on_text=None) -> dict:
    """One model turn that may ask for tools (Week 5). Same client, same usage log.

    Returns {"content", "tool_calls": [{"id", "name", "arguments"}], "reasoning_details", "path", "usage"}.
    With `on_text` the answer is streamed: on_text(piece) for each piece of text, the same dict at the end.
    With a `timeout` the SDK's own silent retries are off: the router owns what happens next.
    The model only ASKS for a tool; src/act.py decides whether anything runs. Raises LLMUnavailable.
    """
    path, model_id = _resolve(path)
    started = time.perf_counter()
    try:
        api = client(path)
        if timeout:
            api = api.with_options(timeout=timeout, max_retries=0)
        request = dict(model=model_id, temperature=0, max_tokens=max_tokens, messages=_for_path(messages, path),
                       **({"tools": tools, "tool_choice": "auto"} if tools else {}))
        if on_text:
            reply, u, ttft_ms = _streamed(api, request, on_text, timeout, started)
        else:
            resp = _within(timeout, lambda: api.chat.completions.create(**request))
            reply, u, ttft_ms = _whole(resp.choices[0].message), resp.usage, None
    except LLMUnavailable:
        raise
    except Exception as err:
        log_usage(feature, path, model_id, 0, 0, round((time.perf_counter() - started) * 1000), ok=False)
        raise LLMUnavailable(f"model call failed: {type(err).__name__}: {err}", err) from err
    usage = log_usage(feature, path, model_id, getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0,
                      round((time.perf_counter() - started) * 1000), ttft_ms=ttft_ms)
    return {**reply, "path": path, "usage": usage}


def _whole(m) -> dict:
    calls = [{"id": c.id, "name": c.function.name, "arguments": c.function.arguments or "{}"}
             for c in (m.tool_calls or [])]
    extra = getattr(m, "model_extra", None) or {}
    return {"content": m.content, "tool_calls": calls, "reasoning_details": extra.get("reasoning_details")}


def _chunks(api, request: dict, timeout: float | None):
    """The stream's chunks. No chunk for `timeout` seconds is a TimeoutError, by our own clock (see _within)."""
    box: queue.Queue = queue.Queue()

    def work():
        try:
            for chunk in api.chat.completions.create(**request, stream=True, stream_options={"include_usage": True}):
                box.put(("chunk", chunk))
            box.put(("end", None))
        except Exception as err:
            box.put(("error", err))
    threading.Thread(target=work, daemon=True).start()
    while True:
        try:
            kind, value = box.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError(f"no answer in {timeout} s") from None
        if kind == "error":
            raise value
        if kind == "end":
            return
        yield value


def _streamed(api, request: dict, on_text, timeout: float | None, started: float) -> tuple[dict, object, int | None]:
    """Text goes out piece by piece. Tool calls arrive in fragments and are put together by index; usage
    comes in the last chunk, so the caller logs after this returns."""
    text, calls, reasoning, usage, ttft_ms = [], {}, [], None, None
    for chunk in _chunks(api, request, timeout):
        usage = getattr(chunk, "usage", None) or usage
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        for part in (getattr(delta, "model_extra", None) or {}).get("reasoning_details") or []:
            _join(reasoning, part)
        for c in delta.tool_calls or []:
            call = calls.setdefault(c.index, {"id": None, "name": "", "arguments": ""})
            call["id"] = c.id or call["id"]
            call["name"] += c.function.name or ""
            call["arguments"] += c.function.arguments or ""
        if delta.content:
            if ttft_ms is None:
                ttft_ms = round((time.perf_counter() - started) * 1000)
            text.append(delta.content)
            on_text(delta.content)
    return ({"content": "".join(text) or None, "tool_calls": [{**c, "arguments": c["arguments"] or "{}"} for _, c in sorted(calls.items())],
             "reasoning_details": reasoning or None}, usage, ttft_ms)


def _join(parts: list[dict], part: dict) -> None:
    """Reasoning text comes in fragments of one entry; the next request needs the entry whole."""
    last = parts[-1] if parts else None
    if last and last.get("type") == part.get("type") and last.get("index") == part.get("index"):
        for name in ("text", "summary"):
            if isinstance(part.get(name), str) and isinstance(last.get(name), str):
                parts[-1] = {**last, **{k: v for k, v in part.items() if v is not None}, name: last[name] + part[name]}
                return
    parts.append(part)

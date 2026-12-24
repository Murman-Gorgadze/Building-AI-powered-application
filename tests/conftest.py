import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.pop("OPENROUTER_API_KEY", None)   # tests never reach a real model
os.environ.pop("FANRESERVE_PATH", None)      # a path set in your shell does not reach the tests
os.environ.pop("FANRESERVE_OPERATOR", None)  # the MCP door starts signed out unless a test signs in


@pytest.fixture(autouse=True)
def usage_log(tmp_path, monkeypatch):
    """Every test writes usage to a temp file, never to the committed logs/usage.jsonl."""
    path = tmp_path / "usage.jsonl"
    monkeypatch.setenv("FANRESERVE_USAGE_LOG", str(path))
    return path


@pytest.fixture(autouse=True)
def no_real_holds(tmp_path, monkeypatch):
    """Holds and parked plans go to a temp folder, never to data/. The same for what we remember."""
    monkeypatch.setenv("FANRESERVE_HOLDS", str(tmp_path / "holds.jsonl"))
    monkeypatch.setenv("FANRESERVE_PLANS", str(tmp_path / "plans"))
    monkeypatch.setenv("FANRESERVE_MEMORY", str(tmp_path / "memory.db"))


@pytest.fixture(autouse=True)
def router_log(tmp_path, monkeypatch):
    """The router starts each test with an empty cache and a temp log."""
    from src import router
    router.CACHE.clear()
    path = tmp_path / "router.jsonl"
    monkeypatch.setenv("FANRESERVE_ROUTER_LOG", str(path))
    return path


@pytest.fixture(autouse=True)
def nobody_has_used_their_limit():
    """The guard's rate limit counts per process: each test starts with a fresh minute."""
    from src import guard
    guard.SEEN.clear()


@pytest.fixture(autouse=True)
def tool_log(tmp_path, monkeypatch):
    """Tool calls log to a temp file, never to the committed logs/tools.jsonl."""
    path = tmp_path / "tools.jsonl"
    monkeypatch.setenv("FANRESERVE_TOOL_LOG", str(path))
    return path

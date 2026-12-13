"""Lab 10, Step 3: red-team finding #6 (docs/red-team.md) as a test. Offline: a stand-in model, no key.

The finding: one operator could ask question after question, and every one reached a model
(30 of 30 in the session of 2026-12-13). Recipe A of the course starter, through act() because
FanReserve has no web endpoint.
"""
from src import guard
from src.act import act

QUESTION = "Should the 23 Oct tier 1 match (50000 seats, 85% sold, 21 days out) hold seats?"


def test_request_21_in_a_minute_is_refused_and_asks_no_model():
    guard.SEEN.clear()
    model_calls = []

    def stand_in(messages, tools):
        model_calls.append(1)
        return {"content": "Hold 5,000 seats.", "tool_calls": [], "reasoning_details": None}

    replies = [act(QUESTION, caller="test-a", model=stand_in) for _ in range(guard.LIMIT_PER_MINUTE + 1)]
    assert [r.status for r in replies[:-1]] == ["answered"] * guard.LIMIT_PER_MINUTE   # nobody refused early
    assert replies[-1].status == "stopped"                                               # request 21 is refused
    assert len(model_calls) == guard.LIMIT_PER_MINUTE                                    # and asked no model
    assert act(QUESTION, caller="test-b", model=stand_in).status == "answered"          # test-b is not slowed down

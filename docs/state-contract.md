# FanReserve · State Contract

The code version of this table is `src/memory.py`; `tests/test_memory.py` proves the scope, lifetime and deletion columns.

| What we remember | Why | Scope: who can read it | Lifetime | Written when | Deleted by | Where |
|---|---|---|---|---|---|---|
| Conversation turns: the last 6 messages go back into the prompt, 2,000 characters each at most | so "and the day after?" makes sense | this operator (hashed), this conversation | 24 hours | every answered question that has a `session` | `forget`, `DELETE /me/memory`, or expiry | `data/memory.db`, kind `turn` |
| Watched events: up to 10 event ids | so the operator does not list them every day | this operator (hashed), every conversation | 365 days, starting again when they ask again | only when the operator asks, through `watch_event` | the same | `data/memory.db`, kind `watching` |

A plan waiting for a yes is state too: one operator, 15 minutes, used once (`docs/agent-contract.md`).

## What we never store
- The operator's id: only a short hash. The hash is not salted, so a short id like `op-1` can be guessed from it.
- Anything about a fan.
- Anything the model worked out about the operator by itself. The prompt forbids an unasked `watch_event`; what the code guarantees is that it can only ever store an event id from our list, never free text.
- Another operator's rows in anyone's prompt.

## How an operator sees and controls it
- See it: `python -m src.memory --operator op-1 show`, or `GET /me/memory`.
- Delete it: `python -m src.memory --operator op-1 forget`, or `DELETE /me/memory`. Rows are removed in every conversation and the text is overwritten in the file. It returns the counts, `{"watching": 1, "turns": 4}`, and needs no model.
- After `watch_event`, the tool gives the model the list, how long it is kept and how to delete it, to pass on.

## What "forget" does not reach
- `data/holds.jsonl`: placed holds are business records, with the operator's hash.
- `logs/tools.jsonl`: tool arguments and the hash, so a watched event id stays there. It has no lifetime yet (open since the audit, part B3).
- Backups of the machine, and whatever the model's supplier keeps.

**Changed since Milestone 2.** The audit says that the operator's question is not stored anywhere. That was true on 13 December. It is still true without a `session`; with one, the question is kept for 24 hours.

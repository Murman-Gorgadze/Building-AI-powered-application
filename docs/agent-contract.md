# FanReserve · Agent Contract

1. **The goal:** given a period, such as "Review 20 to 31 October 2026", check every event in it and propose the holds that FanReserve's rules recommend.
2. **The tools the loop may use:** `list_events`, `check_reserve`, `propose_hold` (`LOOP_TOOLS` in `src/holds.py`). Not `rank_loyal_fans`: the goal needs no fan data.
3. **What must wait for a yes:** `place_hold`. A wrong hold takes seats off sale that would have sold. The loop does not have this tool; only `confirm()` in `src/agent.py` can run it.
4. **The most steps:** twelve model turns (`MAX_STEPS`, `docs/decisions/0016`). The prompt asks for all checks in one turn, but a model that makes one call per turn still finishes our 4 events, in 8. A loop that runs out leaves no plan, so there is nothing half-finished to approve.
5. **What the operator sees first,** one line per hold: `a-1b2c3d4e  HOLD 5,000 seats · ucl-1 · football, tier 1 · Fri 2026-10-23 · 50,000 capacity, 85% sold, 21 days out · score 78`
6. **The summary under the plan** is written by `summary()` in `src/agent.py`, not by the model: the period checked, the total, and each event left out with its score. A RESERVE event the model did not propose is named as missed (`docs/decisions/0015`).

| A parked plan | In code | Test in `tests/test_agent.py` |
|---|---|---|
| Blocked until yes | `propose_hold` writes nothing | `test_the_gate_blocks_until_a_person_says_yes` |
| One operator only | the file name is a hash of the operator | `test_another_operator_cannot_confirm_the_plan` |
| 15 minutes | `PLAN_LIFETIME_S` | `test_a_yes_to_an_old_plan_places_nothing` |
| Used once | `take_plan()` reads and deletes | `test_the_gate_blocks_until_a_person_says_yes` |
| Shown is what runs | the seats shown are checked again in `place_hold` | `test_what_was_shown_must_be_what_runs` |

**Limits.** A hold is a line in `data/holds.jsonl`; no ticketing system is connected. The events in `data/events.json` are made up, with sales as of 2 October 2026. The operator is still a typed name, not a sign-in (red-team attempt 5). There is no command to undo a hold.

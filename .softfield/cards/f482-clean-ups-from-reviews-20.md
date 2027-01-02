# Milestone F482: Clean-ups from reviews: blocked ticket tests, planner prompt tests

> **State:** ready · **Origin:** review · **From:** F457 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: in `tests/factory_dashboard/test_blocked.py` and `tests/factory_dashboard/test_tickets.py`, about ten older tests write a blocked ticket's rows by hand; let them use `_blocked_with_a_fix` and `_changed_nothing`, which do it already, about 120 lines less. From F457's review.
- Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` writes the "lead tickets wait until about …" plate out twice, word for word, for a week at its limit; test `wp.limit` once instead, about 2 lines less and one place to change. From F476's review.
- Simpler: in `tests/runner/test_prompts.py`, about ten tests each spell out the same pair of planner prompts and the same `format` call with dummy values; share one list of the two prompts and one small helper that fills them in, about 20 lines less. From F25's review.

## Expected outcome
Nothing changes on any page. The tests of a blocked ticket write its rows through shared helpers, and the tests of the planner's prompts name the two prompts once and fill them in one way.

## Done when
- the tests of a blocked ticket, on the desk and on its page, write its thread's messages through one helper and its rows through `_blocked_with_a_fix` and `_changed_nothing` (f482-01)
- `tests/runner/test_prompts.py` names the pair of planner prompts once and fills them in through one helper (f482-02)
- no test is removed and no assertion changes (f482-01, f482-02)
- all gates pass

The second note is built by F451 (Clean-ups from reviews: lead tickets' numbers, Claude's week, the wait plate), not here: see D4.

## What I found (2027-01-02)
- **The blocked tickets' tests:** in `tests/factory_dashboard/test_tickets.py`, five tests about `f21-03-trim-owner` write the card, the ticket and the blocked item by hand, and three of them the thread's messages too. In `tests/factory_dashboard/test_blocked.py` the blocked item mostly has its helper already; what is repeated is a message on a thread, written by hand in eight tests.
- **`_changed_nothing` writes the same rows** as those five tests, but for the card's title and dates and the ticket's state ("blocked", where they say "ripe"). Nothing they check reads these.
- **One bug ticket's test doesn't fit:** it checks the reason "waiting on f12-03", and `_changed_nothing` writes another.
- **The second note repeats F451's third:** `pace_plate` still has the plate twice on main, and f451-03-wait-plate-written-once is ready. It makes the change this note asks for (one test of `wp.limit`) and adds a test for a week with no reserve.
- **The planner prompts' tests:** the pair is the whole parameter list of 12 tests, 9 of them with the same `ids`; five loops and `LEAD_PROMPTS` name it too, and three lists hold it beside other prompts. Ten `format` calls fill a planner prompt in with dummy values, two of them with other values that nothing checks.
- **Near it in the queue, any order works:** f468-02 (F468, one test client) changes other lines of `tests/factory_dashboard/test_tickets.py`; f478-03 (F478, planning tests write one way) keeps the names and arguments of the helpers `tests/factory_dashboard/test_blocked.py` imports; f211-01, f458-01, f473-03, f441-01, f147-01 and f86-03 change or add other tests in `tests/runner/test_prompts.py`.
- **Sizes:** both tickets make their files shorter, so no split is needed.

## Decisions
- **D1.** One new helper, `_says`, in `tests/factory_dashboard/test_blocked.py` puts a message on a card's thread. `tests/factory_dashboard/test_tickets.py` imports it and `_ask` from there, as `tests/factory_dashboard/test_blocked.py` already imports from the planning tests.
- **D2.** The bug ticket's test stays by hand, rather than giving `_changed_nothing` a reason argument for one caller.
- **D3.** `PLANNERS`, the `both_planners` mark and `_filled` are the one place for the pair, its `ids` and the dummy values. Lists with other prompts take `*PLANNERS`.
- **D4.** No ticket here for the wait plate: f451-03 builds it. F451 isn't merged with this card, as only one line of each is the same.
- **Builds on** `_write`, `_block`, `_ask`, `_blocked_with_a_fix` and `_changed_nothing`, all there today. The rows written by hand go in the same tickets.

## Tickets
- f482-01-blocked-tests-share-their-rows (developer, difficulty 3, tests only): D1, D2
- f482-02-planner-prompts-filled-one-way (developer, difficulty 2, tests only): D3

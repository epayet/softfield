# Milestone F468: Clean-ups from reviews: page words, one test client, dates written once

> **State:** ready · **Origin:** review · **From:** F446 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_words` in `test_card.py` and `test_reports.py` and `_text` in `test_planning.py` (all in `tests/factory_dashboard/`) are `row_text` of `test_overview.py` under other names; keep one in `tests/factory_dashboard/conftest.py`, about 10 lines less. From F446's review.
- Simpler: in `tests/factory_dashboard/`, 68 places build the same test client by hand with the same three lines and two imports, so moving one function meant editing dozens of them; let them all call `_client` in `tests/factory_dashboard/conftest.py`, which does exactly that, about 200 lines less. From F447's review.
- Simpler: `runner/dispatch.py`, `runner/bench.py` and `factory_dashboard/overview.py` each write a date like "Mon 5 Oct 17:00" with their own copy of `when` in `runner/allowance.py`; make all three call it, about 8 lines less. From F454's review.

## Expected outcome
The same behaviour from less code: the dashboard's tests read a page's words one way and open the dashboard one way, and a date like "Mon 5 Oct 17:00" is written by one function. Nothing changes on a page.

## Done when
- one function, `_text` in `tests/factory_dashboard/conftest.py`, stands for the four the note names, and `row_text` is gone (f468-01)
- the dashboard's tests get their client from `_client` in the same file; six places that set no clock stay as they are (f468-02, f468-03)
- `when` in `runner/allowance.py` writes the date for the runner's picks, the bench and the allowance meters, and its three copies are gone (f468-04)
- all gates pass

## What I found (2026-12-27)
- **Words:** the four functions are the same line. `_text` has the most callers: eight test files import it from `test_planning.py`. A fifth copy, `_words` in `test_meters.py`, goes with f463-01, which writes `row_text` in its place; f468-01 waits for it.
- **Same line, not named by the note:** `text` in `test_queue.py` and `test_history.py`, `words` in `test_projects.py`, and several lines written inside a test. They are left alone. `_words` in `test_thread.py` and in `test_board.py` do something else.
- **Clients:** 86 places build one by hand and set a clock, 6 of them in the conftest. Most use the fixture's project and `NOW`; a few pass another project or another clock, so `_client` gets both as arguments. `test_overview.py` has its own `_client`, the same function.
- **Six stay by hand:** two in `test_app.py`, one in `test_runs.py` and three in `test_reports.py` set no clock; one of them also adds a route, one a database that records its queries.
- **Dates:** the dashboard's copy is `_day_time` in `factory_dashboard/meters.py` now, not in `overview.py`. The runner's, `_when` in `runner/dispatch.py`, takes a `now` it never reads, and `runner/factory_plan.py` calls it too.
- **The bench's test** checks only the hour of the reset, so f468-04 adds the whole date.
- **Near it in the queue, any order works:** f467-02 and f467-03 change the conftest and some of the same tests, not these functions.

## Decisions
- **D1.** The one kept is `_text`, moved to the conftest unchanged. Every file imports it from there.
- **D2.** `_client(db, project=PROJECT, now=NOW)`. Two tickets, each about half the places, as one ticket would touch 20 files.
- **D3.** Every caller uses `allowance.when`; no wrapper stays. It is the lead's: `runner/` is protected.
- **Builds on** the conftest and `allowance.when`; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f468-01-page-words-from-the-conftest (developer, tests only): D1, after f463-01
- f468-02-one-test-client-first-half (developer, tests only): D2
- f468-03-one-test-client-second-half (developer, tests only): D2, after f468-02
- f468-04-a-day-and-time-written-once (lead, refactor): D3

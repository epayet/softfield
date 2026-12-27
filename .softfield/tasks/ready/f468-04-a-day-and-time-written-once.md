---
id: f468-04-a-day-and-time-written-once
milestone: f468-clean-ups-from-reviews-17
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/dispatch.py
  - runner/factory_plan.py
  - runner/bench.py
  - factory_dashboard/meters.py
  - tests/runner/test_factory_plan.py
  - tests/runner/test_bench.py
  - tests/factory_dashboard/test_meters.py
tests:
  - tests/runner/test_dispatch.py
  - tests/runner/test_factory_plan.py
  - tests/runner/test_bench.py
  - tests/factory_dashboard/test_meters.py
---

### Goal
A date like "Mon 5 Oct 17:00" is written by one function, `when` in `runner/allowance.py`.

### Context
D3 in `.softfield/cards/f468-clean-ups-from-reviews-17.md`. `def when` in `runner/allowance.py` takes a time and writes it in local time. Three copies go:
- `def _when` in `runner/dispatch.py`, which also takes a `now` it never reads: its three callers there, and the four in `runner/factory_plan.py` that call it through `dispatch`, call `allowance.when`. Both modules import `allowance` already.
- the last two lines of `def _resets` in `runner/bench.py`: it still answers "its reset is unknown" with no time, and "it resets …" with one. Import `allowance` at the top.
- `def _day_time` in `factory_dashboard/meters.py`, which the review found in the Overview's module before it moved. That module imports `allowance` already.
- Two tests of `tests/factory_dashboard/test_meters.py` and one of `tests/runner/test_factory_plan.py` call the copies by name: they call `allowance.when`.
- **Not copies:** `when` in `factory_dashboard/web.py` and the other short times on the pages have another form.

### Done when
- `_when` is gone from `runner/dispatch.py` and `_day_time` from `factory_dashboard/meters.py`, and `runner/bench.py` formats no date like it itself
- `test_a_refusal_stops_the_bench_and_says_who_and_when_it_resets` in `tests/runner/test_bench.py` also checks the whole "it resets …" text, not only the hour (it passes on main's code too)
- existing tests keep their assertions, except for the function's name
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

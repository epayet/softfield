# Milestone F399: Tests that fail on a busy machine: keep subprocess off the fake clock

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-22. Base: git tag `f399-two-review-parking-tests-in-test-start`. Report: [`.softfield/reviews/f399-two-review-parking-tests-in-test.md`](../reviews/f399-two-review-parking-tests-in-test.md).
> Planted by the owner on 2026-12-17.

## Notes
Two review-parking tests in test_milestone.py fail when the machine is busy (12:01 instead of 12:00); make their clock fully fake so check-all never fails for load. -- also how to make that not happen agian?

## Plan

One developer ticket, `f399-01-subprocess-keeps-the-real-sleep` (tests only, difficulty 2).

### What was found (2026-12-17, from the code)
- The two tests: `test_a_review_parked_between_rounds_resumes_at_its_round_on_its_own_fixes` and `test_a_review_refused_mid_round_parks_and_the_line_goes_on` (`tests/runner/test_milestone.py`). Both assert `"<ticket> at 12:00"`, read from `session.now()` inside the faked `run_task`.
- Their clock is already fake: `clock` in `test_milestone.py` patches `session.now` and `time.sleep` (a sleep moves the clock). What moves it under load is Python's `subprocess`: waiting with a timeout for a child that hasn't ended, it loops on `time.sleep(delay)` (1 ms doubling to 50 ms). The fake sleep returns at once and adds the delay, so the loop spins and a few real milliseconds of a slow child add a whole minute. `runner/procs.py` waits with timeouts (`communicate(timeout=…)`, `wait(timeout=…)`), and `runner/memory.py` runs one with `timeout=10`; plain git calls (`runner/gitops.py`) have no timeout and don't spin.
- The same bug was fixed once, F38 (f38-03, 2026-11-05): `fake_clock` in `tests/runner/conftest.py` gives `subprocess` the real sleep. `test_milestone.py`'s `clock` is a copy of `fake_clock` made without that line, so the fix never reached it.
- Other tests that patch `time.sleep` by themselves are exposed the same way: `_sleeps` in `tests/runner/test_session.py` (asserts exact sleep lists). The ones in `test_loop.py` layer on `fake_clock` and are safe.
- bug-49 (F231, There are many bugs in the…): its third test, `slept == [5.0, 5.0, 0.001]`, was this cause (0.001 is subprocess's first delay), seen 2026-11-03, before f38-03. That test uses `fake_clock`, so it is already fixed; bug-49's heartbeat test (real time, 0.5 s window) is a different cause and stays with bug-49.

### Decisions
- D1. Fix the cause, not the assertions: no test loosens to "less than a minute". A test that checks the time stays exact.
- D2. One place: an autouse fixture in `tests/conftest.py` gives `subprocess` the real sleep for every test, so any fake sleep, present or future, copied or not, is out of its reach. It builds on f38-03's line, which it makes removable: that line goes from `fake_clock` in the same ticket.
- D3. One fake clock: `test_milestone.py`'s `clock` becomes a thin fixture over `fake_clock` (keeping its `waits.fresh_reading` patch).
- Ruled out: a `session.sleep` seam in the runner that tests patch instead of `time.sleep` (cleaner in theory, but touches every sleeping call in `runner/` for a risk the autouse fixture already removes).

---
id: f399-01-subprocess-keeps-the-real-sleep
milestone: f399-two-review-parking-tests-in-test
difficulty: 2
depends_on: []
area: factory
tests_only: true
files:
  - tests/conftest.py
  - tests/runner/conftest.py
  - tests/runner/test_milestone.py
  - tests/runner/test_loop.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_milestone.py
---

### Goal
No test's fake `time.sleep` is ever reached by Python's own `subprocess` module, so a fake clock moves only when the runner itself sleeps and no test fails because the machine is busy. `test_milestone.py`'s own copy of the fake clock goes, and its tests use the shared one.

### Context
Read `def fake_clock` in `tests/runner/conftest.py`, `def clock` in `tests/runner/test_milestone.py`, `test_fake_clock_stands_during_subprocess` in `tests/runner/test_loop.py`, and `tests/conftest.py`. The card doc, `.softfield/cards/f399-two-review-parking-tests-in-test.md`, has the cause in full.
- The cause: `subprocess`, waiting with a timeout for a program that hasn't ended (`Popen.wait(timeout=…)`, `communicate(timeout=…)`, as `runner/procs.py` does), loops on `time.sleep(delay)` with delays from 1 ms up to 50 ms. A fake sleep returns at once and adds `delay` to the fake clock, so the loop spins and a few real milliseconds of a slow child add a minute: `f9-02-fix at 12:01` instead of `12:00` in `test_a_review_parked_between_rounds_resumes_at_its_round_on_its_own_fixes`, and the same in `test_a_review_refused_mid_round_parks_and_the_line_goes_on`.
- F38 fixed this once (f38-03), inside `fake_clock` only: its line `monkeypatch.setattr("subprocess.time", types.SimpleNamespace(sleep=real_sleep))`. `test_milestone.py`'s `clock` fixture is a copy of `fake_clock` without that line, and a test that patches `time.sleep` by itself (as `_sleeps` in `tests/runner/test_session.py` does) has no such line either.
- The fix, in one place: an autouse fixture in `tests/conftest.py` gives `subprocess` the real sleep for every test (`monkeypatch.setattr(subprocess, "time", types.SimpleNamespace(sleep=<time.sleep saved when the module is imported>))`; `subprocess` uses nothing else from `time`). Then remove the now-redundant `subprocess.time` line and its `real_sleep` from `fake_clock`.
- In `tests/runner/test_milestone.py`, `clock` becomes a thin fixture over `fake_clock` (it keeps its one extra line, `waits.fresh_reading` patched to return None, and returns `fake_clock`'s list), so there is one fake clock.
- Change no assertion of any existing test.

### Done when
- a new test in `tests/runner/test_loop.py`, beside `test_fake_clock_stands_during_subprocess`, patches `time.sleep` with a plain counter, no `fake_clock`, runs `subprocess.run(["sleep", "0.05"], timeout=5)` and finds the counter untouched; it fails without the autouse fixture
- `tests/runner/conftest.py` no longer names `subprocess`, and `tests/runner/test_milestone.py` no longer patches `session.now` or `time.sleep` in its `clock` fixture
- every test in `tests/runner/test_milestone.py` and `tests/runner/test_loop.py` passes with its assertions unchanged
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1375
gate_failures: []
tokens: 1440197
```

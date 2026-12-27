---
id: f441-02-remove-the-clog-numbers
milestone: f441-clean-ups-from-reviews-10
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/line.py
  - factory_dashboard/away.py
  - factory_dashboard/queries.py
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_queries.py
tests:
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_queries.py
---

### Goal
The floor's document loses its `clog` part, which no page draws, and the code that only it used is deleted.

### Context
D2 in `.softfield/cards/f441-clean-ups-from-reviews-10.md`. This ticket only deletes; go to each place by name, the files are long.
- `factory_dashboard/line.py`: the `"clog"` entry in the dict `def live_line` returns, and `def _clog`.
- `factory_dashboard/queries.py`: `def clog`, `class Clog`, `class Idle`, the type `Span`, the constant `LIVE`, `def _until`, `def _union`, `def _overlap`, `def _without` and `def _minutes`. Then the imports ruff says are unused.
- **Keep in `factory_dashboard/queries.py`:** `def _time` (other code uses it; its section's heading becomes "times"), `def paused_since`. In `factory_dashboard/away.py`, the comment in `def away` "as the clog counts them" loses those words.
- `tests/factory_dashboard/test_line.py`: delete `test_the_document_says_what_clogged_the_line_today` and `test_the_clog_at_a_past_moment_counts_up_to_it`.
- `tests/factory_dashboard/test_queries.py`: delete the fixture `clog_db`, the helper `_write`, and the seven tests that call `clog`, from `test_clog_counts_the_park_the_failed_attempts_and_the_idle_machines` to `test_a_day_with_no_runs_gives_zeros`. Keep `ZONE`, `MIDNIGHT`, `NOON` and `_clock`.
- `test_a_job_the_owner_stopped_is_no_failed_attempt_anywhere` stays: only its two lines about `clog` go, and its docstring stops naming the clog.

**The word "clog" also names the floor's wait, which stays:** the `"kind": "clog"` status in `def glance` and its test, the `--clog` colour, the `clogged` classes, and `CLOG` in `tests/factory_dashboard/test_line.py`.

### Done when
- `live_line`'s document has no `clog` key, and its other keys are unchanged
- none of the names listed for deletion is left in `factory_dashboard/queries.py` or `factory_dashboard/line.py`
- the strip on the Overview still says why the runner waits, in the same colour (`test_glance_with_a_wait_says_the_waits_words_as_a_clog` is unchanged)
- every test not named above keeps its assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

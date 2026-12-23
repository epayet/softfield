---
id: f408-01-fake-clock-drops-slept
milestone: f408-simpler-in-tests-runner-conftest-py
difficulty: 1
depends_on: []
tests_only: true
area: factory
files:
  - tests/runner/conftest.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_backup.py
---

### Goal
The `fake_clock` fixture in `tests/runner/conftest.py` no longer keeps a `slept` list that nothing reads.

### Context
- In `def fake_clock` in `tests/runner/conftest.py`, the line `slept: list[float] = []` and the line `slept.append(seconds)` inside its inner `sleep` are dead: the fixture returns `clock`, never `slept`, and no test reaches the list.
- Tests in `tests/runner/test_loop.py` that keep their own `slept` list (`_holds_then_resumes` and others) wrap `time.sleep`, which is the fixture's inner `sleep` function; they don't need its list. Leave them as they are.
- Change nothing else in the fixture: its inner `sleep` still moves `clock[0]` on, and it still patches `session.now` and `time.sleep`.

### Done when
- `tests/runner/conftest.py` no longer contains the word `slept`
- every test in the listed `tests:` passes, unchanged
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 352
gate_failures: []
tokens: 121672
```

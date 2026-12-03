---
id: f338-01-plain-stop-at-20
milestone: f338-a-quarter-of-developer-attempts-still
depends_on: []
agent: lead
difficulty: 1
area: factory
files:
  - runner/local_model.py
tests:
  - tests/runner/test_local_model.py
---

### Goal
A developer attempt with no edit at minute 20 is stopped then, as before F208: the wait to finish the step in hand, up to minute 35, goes.

### Context
- Read "What we know" and D1 in `.softfield/cards/f338-a-quarter-of-developer-attempts-still.md`: the 7 attempts given the extra time since 18 November made no edit, which is the case F208 D3 (`.softfield/cards/f208-there-s-been-a-few-no.md`) said sends it back to a plain stop.
- In `runner/local_model.py`: `NO_EDIT_AFTER`, `NO_EDIT_LIMIT`, `stuck` and its `steps_at_limit`, `run_opencode` and its `tick`. In `tests/runner/test_local_model.py`: `test_a_stream_with_no_edit_for_20_minutes_is_stopped` and the F208 tests beside it.
- What stays: F208 D2 (a stopped attempt keeps its thinking file beside its log), the stop's words `STOP_NO_EDIT`, the repeat stop.

### Done when
- an attempt with no edit is stopped at the first tick at or after minute 20, whether or not a step is in hand, with `STOP_NO_EDIT`
- an attempt that edited before minute 20 is never stopped by this rule
- `NO_EDIT_LIMIT` and `steps_at_limit` are gone from `runner/local_model.py`, and so are the tests that pinned the finish up to minute 35
- a stopped attempt still leaves its thinking file beside its log, as the F208 test asserts
- the comment above `NO_EDIT_AFTER` says why the finish went: F338, none of the 7 attempts given until minute 35 since 18 November made an edit
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

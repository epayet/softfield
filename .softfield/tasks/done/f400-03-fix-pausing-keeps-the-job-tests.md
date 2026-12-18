---
id: f400-03-fix-pausing-keeps-the-job-tests
milestone: f400-pausingthe-runner-on-desktop-stops-showing
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_app.py
tests:
- tests/factory_dashboard/test_app.py
finding: f400-pausingthe-runner-on-desktop-stops-showing-P4120-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f400-01-pausing-keeps-the-job-plate's tests: The pause-with-live-job test does not fully verify plate parity

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f400-01-pausing-keeps-the-job-plate.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f400-pausingthe-runner-on-desktop-stops-showing-P4120-1, should-fix: in `tests/factory_dashboard/test_app.py`, line 3977.

### Finding
f400-pausingthe-runner-on-desktop-stops-showing-P4120-1: The pause-with-live-job test does not fully verify plate parity
> Ticket f400-01: “the status’s words are still …, and its job_for and attempt are the same as without the pause,” but test_pause_asked_with_dev_job_shows_the_job_plate only checks a numeric plate and `"Pausing after"` presence. It does not compare against the unpaused status, check the exact full sentence, or cover /planning for the paused-live-job case.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1308
gate_failures: []
tokens: 1037291
```

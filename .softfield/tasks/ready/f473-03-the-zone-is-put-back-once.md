---
id: f473-03-the-zone-is-put-back-once
milestone: f473-clean-ups-from-reviews-18
agent: developer
difficulty: 1
depends_on: []
tests_only: true
files:
  - tests/runner/test_prompts.py
  - tests/runner/test_review_job.py
tests:
  - tests/runner/test_prompts.py
  - tests/runner/test_review_job.py
---

### Goal
Three tests that set a time zone leave it to the shared fixture to put the machine's back.

### Context
D3 in `.softfield/cards/f473-clean-ups-from-reviews-18.md`.
- `def utc_zone` in `tests/runner/conftest.py` runs around every test there: after the test it undoes `monkeypatch` and calls `time.tzset()`.
- The three: `def test_the_report_prompt_judges_the_room_line_by_claudes_own_week` in `tests/runner/test_prompts.py`; `def test_the_turn_downs_week_is_the_local_one` and `def test_a_cards_week_is_the_local_one` in `tests/runner/test_review_job.py`.
- Each loses its `try:`, its `finally:` and the two lines under it, and its body moves one level left. Setting the zone (`monkeypatch.setenv` and `time.tzset()`) stays.

### Done when
- neither file has a `finally:` that calls `time.tzset()`
- the three tests keep every assertion, word for word
- the listed `tests:` pass, before and after the change, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)

---
id: f204-09-plant-tests-wait-for-the-answer
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_sheet.py
tests_only: true
---

### Goal
Four browser tests of the idea plate's buttons wait for the request's answer before they read the database, so they stop failing now and then on unrelated work.

### Context
Read "Replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`. One of these tests failed f204-07's `check-all` on work that touches no page.
- **The cause:** `ideaOnItsWay` in `factory_dashboard/static/idea.js` marks the plate at the press, before the answer comes. A test that sees the mark and reads the stored plants at once can read them before the server has stored one.
- **In `tests/factory_dashboard/test_thread.py`:** `test_pressing_build_fast_lane_sends_lane_true`, `test_pressing_ask_fast_lane_sends_lane_true` and `test_edit_first_with_lane_sends_edited_words`.
- **In `tests/factory_dashboard/test_sheet.py`:** `test_pressing_plant_turns_the_plate_on_its_way_at_once_and_posts_it`.
- **The worked example:** `test_after_edit_first_a_plant_button_sends_the_edited_words` in `tests/factory_dashboard/test_sheet.py`, which presses inside `page.expect_response("**/requests")`.
- f380-06 (ready) makes the lane tests' assertions stricter: leave that to it, and change only the waiting.

### Done when
- each of the four tests presses its button inside `page.expect_response("**/requests")` and reads the database only after that block
- no other test in the two files presses a button that posts, then reads the database without waiting for the answer or for something the answer draws
- every assertion these tests make today is still there, and no fixed sleep is added
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

# Milestone F411: Drop the repeated change-tag test from the queue page's tests

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-22.

## Notes
Simpler: in `tests/factory_dashboard/test_queue.py`, remove `test_change_tag_marks_target_and_disappears`, which `test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own` already covers with real requests; about 25 lines. From F355's review.

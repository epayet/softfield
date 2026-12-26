# Milestone F411: Drop the repeated change-tag test from the queue page's tests

> **State:** done · **Area:** factory · **Origin:** review · **From:** F355 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f411-simpler-in-tests-factory-dashboard-test-2-start`. Report: [`.softfield/reviews/f411-simpler-in-tests-factory-dashboard-test-2.md`](../reviews/f411-simpler-in-tests-factory-dashboard-test-2.md).
> Planted by the owner on 2026-12-22.

## Notes
Simpler: in `tests/factory_dashboard/test_queue.py`, remove `test_change_tag_marks_target_and_disappears`, which `test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own` already covers with real requests; about 25 lines. From F355's review.

## Plan

One developer ticket, `f411-01-drop-the-repeated-change-tag-test`: remove the test, nothing else.

What the code says (2026-12-23), both tests in `tests/factory_dashboard/test_queue.py`:
- The removed test plants one idea, cancels it, and expects one pending row, a plant marked `cancelling`.
- The kept test sends an edit, a cancel and an untouched message, and compares the whole pending list: `changed`, `cancelling`, no mark, and no row for the changes themselves. It covers every assertion of the removed one.
- The only difference: the removed test dates its change a minute after the plant. Neither test asserts anything about that time.
- `timedelta`, `metrics` and `pending` are used elsewhere in the file, so no import goes.

Nothing on screen changes, so no mock-up.

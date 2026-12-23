# F411: Drop the repeated change-tag test from the queue page's tests

The planning thread behind F411's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-22 21:07

> Simpler: in `tests/factory_dashboard/test_queue.py`, remove `test_change_tag_marks_target_and_disappears`, which `test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own` already covers with real requests; about 25 lines. From F355's review.

## The lead, 2026-12-23 01:51

> The repeat is real, so the plan is one small developer ticket; it passes the ticket check.
>
> 1. **The test is a true repeat, so it goes**: I compared the two tests. The one to remove cancels a planted idea and expects one row marked "cancelling". The one that stays checks that too, plus an edit marked "changed", an untouched row with no mark, and no row for the changes themselves. The only difference is that the removed test dates its change a minute later, and neither test checks anything about that time.
>    Action: One developer ticket, f411-01: remove the test and leave the rest of the file as it is, about 25 lines less.
>
> Proposals:
> - Remove the repeated change-tag test (plan)

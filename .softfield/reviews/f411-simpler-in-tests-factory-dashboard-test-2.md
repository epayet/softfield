# Review: F411, Drop the repeated change-tag test from the queue page's tests

- **Status:** round 1 done, no findings; waits for your sign-off.

## Sign-off sheet

### 1. What changed
- Nothing you will notice: no page and no part of the runner changed.
- One repeated test is gone from the queue page's tests, 27 lines less. The test that stays checks the same thing and more: an edit reads "changed", a cancel reads "cancelling", and neither gets a row of its own.

### 2. How to test it yourself
1. There is nothing to try on a device. The review ran the runner's and the dashboard's tests: all 5,203 pass.

### 3. Done when, as of now
- **Met:** `test_change_tag_marks_target_and_disappears` is gone from `tests/factory_dashboard/test_queue.py`.
- **Met:** every other test in the file is unchanged and passes, and every import is still used.

### 6. What next
- **Factory:**
    > Simpler: in `tests/factory_dashboard/test_queue.py`, make `test_done_and_dismissed_requests_never_show` and `test_cross_project_requests_show_their_own_project_names` send their requests with the file's own `_asked` helper instead of opening the database by hand, and drop the page and plan set-up neither uses; about 20 lines.

### 8. How the work went
- The plan compared the two tests line by line before the ticket was written, so the local model only had to delete one; it passed at the first attempt, in about 6 minutes.

<!-- runner report -->
<!-- /runner report -->

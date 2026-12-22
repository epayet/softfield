# F355 review: The queue shows what works now first, and puts jobs that can't go with Waits

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** round 1: ready for sign-off. The review found 6 should-fix problems and 1 nit, and fixed them all itself.

### 1. What changed
- While something is being worked on, the Queue page opens with a "Working now" plate right under its title: the lit row, and "Row N in the queue ↓" to go to it. With nothing at work, there is no plate.
- That link opens the fold the row is in and brings the row to the middle of the screen.
- A job that can't go now is in Waits, under what it waits for, with its number. "Jobs go before any ticket" lists only jobs that can go, and is gone when none can. The Overview's Next in line leaves waiting jobs out too.
- The pictures don't show the plate: they were taken between two jobs. The live page's text shows it, with this review on it. The plate uses the mock-up's styles, but nobody has compared a picture of it with the mock-up.

### 2. How to test it yourself
1. While a ticket or a job runs, open Queue on your phone: "Working now" is the first thing under the title.
2. Tap "Row N in the queue ↓": you land on the lit row, its fold open. Try it on a computer too, where the top bar used to cover the row.
3. Tap the row on the plate to open it and wait 30 s: it stays open.
4. Next time Claude is at its limit, open Queue: there is no "Jobs" heading, and the jobs are in Waits under "waits until" or "waits for Claude's reset".
5. When nothing runs, there is no plate.

### 3. Done when, as of now
- **Met:** the plate sits under the title and above "What drives the order now", with a link that opens the row's fold and scrolls to it; no plate with nothing at work (tested).
- **Met:** a queued job with any wait is in Waits with its number, and the Jobs heading goes when no job can go (tested). No job is waiting today, so the live page can't show it yet.
- **Met:** the Overview's Next in line leaves out jobs that wait, as it reads the same groups.
- **Your check:** the look of the plate on your phone and on a computer (steps 1 and 2).

### 5. Decisions made along the way
- **The link brings the row to the middle of the screen, not the top.** At the top, the bar covers it on a computer. *The review.*
- **Copilot's pre-review follows the same rule.** The card named only queued jobs, but a waiting pre-review kept the Jobs heading up just when Claude is out. *The review.*
- **The terminal's dry run still lists waiting jobs under "Jobs:".** It prints the runner's order, where they keep their place, with each one's wait beside it. *The lead, on f355-01.*
- **A refresh puts the scroll back where it was.** An older fault: with a row open near the end of the page, the 30 s refresh moved it a little. *The review.*

### 6. What next
- **Factory:**
  - The pictures missed what the card built, because nothing was at work when they were taken.
    > When a card's page changes only while a job runs, take its after pictures while one is running (the review itself counts), so the sign-off shows the new part and not the page without it.
  - Older repetition in the files this touched.
    > Simpler: in `tests/factory_dashboard/test_queue.py`, remove `test_change_tag_marks_target_and_disappears`, which `test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own` already covers with real requests; about 25 lines.
  - One idea that builds on this.
    > On the Queue page's Working now plate, add a link to the running job's own page, so I can go from what works now to what it is doing.

### 8. How the work went
- All four tickets merged with green gates, yet the link hid its row on a computer and an opened plate row closed after 30 s. The one browser test used a phone's width and a page too short to scroll.
  > Remember (engineering): Test a link that scrolls to something on a page long enough to scroll, at a phone's and a computer's width, and check that the thing can be seen, because a bar that stays on screen can cover it.
- The second fix ticket on the same test (f355-04) checked that the row isn't off to the side, which can't happen on this page. The real gap, the top bar, went unseen by both checkpoints.

### 9. What clogged the factory line
- f355-02 took the local model 1 h 43 min over two failed attempts (a timeout, then a failure); Sonnet then finished it in under 4 minutes for $0.15.

<!-- runner report -->
<!-- /runner report -->

# Milestone F355: The queue shows what works now first, and puts jobs that can't go with Waits

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-22. Base: git tag `f355-the-queue-page-put-jobs-go-start`. Report: [`.softfield/reviews/f355-the-queue-page-put-jobs-go.md`](../reviews/f355-the-queue-page-put-jobs-go.md).
> Planted by the owner on 2026-12-05.

## Notes
the queue page put 'Jobs
go before any ticket' before the 'can go tickets' but this is a bit confusing when none of the jobs can run right now due to claude being out, and a ticket is being worked on i have to scroll down to see it. i wonder if what's being worked on should be at the top a bit like the board page and/or if the tickets should be before the 'jobs go before anything' whenever there are no jobs that can actually run but there are tickets that can?

## Today (read in the code and the data, 2026-12-07)
- At 15:07 on 5 Dec, when this was planted, Claude's week was at 100% until Mon 7 Dec 16:00 and all 15 queued jobs in `work_queue` (13 planners, the f339-01 escalation, F340's review) had `not_before` 2026-12-07T16:00. A developer had been on f350-01 since 15:01 (job 3334).
- `dispatch._queued_line` gives such a job "waits until Mon 7 Dec 16:00", but `dispatch.group` sends a queued job to Waits only when its wait starts with `RESET` ("waits for Claude's reset", F279 D10). Every other wait keeps it under "Jobs go before any ticket", so all 15 sat above the ticket at work, row 16. F279 D10 meant the opposite: "so 'Jobs go before any ticket' stays true".
- F343 lights the row at work in its place, but nothing on the page says what works without scrolling to it.

## Expected outcome
On the queue page, what is being worked on is the first thing under the title, with a link down to its row; and a job that can't go now sits with the waiting rows, so "Jobs go before any ticket" lists only jobs that can go, and is gone when none can.

## Done when
- While a job works, a "Working now" plate sits right under the page's title, above "What drives the order now", showing that row as it is lit below, with "Row N in the queue ↓" that scrolls to the row and opens the fold it is in. With nothing at work, no plate.
- A queued job with any wait (parked until a time, paused by you, Claude limited, its reserve) is in Waits, folded under that wait, with its number; "Jobs" shows only jobs that can go, and no "Jobs" heading when none can.
- The Overview's Next in line no longer lists jobs that wait (it reads the same groups).

## How to test
1. With a ticket running, open `/queue` on your phone: the plate with that ticket is the first thing under the title; tap "Row N in the queue ↓" and you land on the lit row.
2. While Claude is at its limit and jobs are parked until its reset: no "Jobs" heading; the jobs are in Waits under "waits until <when>", and Can go comes right after the plate and the order plate.
3. When nothing runs, no plate.

## Before and after
- `/queue`
- `/`

## Decisions
Mock-up: [`f355-mockup/working-now-on-top.html`](f355-mockup/working-now-on-top.html).

Builds on F279's groups (`dispatch.group`) and F343's row at work (`Row.at_work`, `.at-work`, `.now-tag`). It adds no table, setting, job kind or page; the plate reuses the row's look, so nothing becomes removable.

- **D1 A job that waits is in Waits.** `dispatch.group`: a line that is not a ticket (and not in the lane) is `WAITS` when `line.waits` is set, whatever the wait, else `JOBS`. `RESET` stays as the wording of a job held at Claude's real limit; it no longer decides the group. The order of `plan`'s lines and their numbers don't change: the runner already skips a waiting job, so this only moves rows between groups on the page and the Overview's belt.
- **D2 The Working now plate.** `queue.Queue` gains `working: list[Row]`: the rows whose `at_work` is set, in plan order. `queue.html` draws them in a `section#q-now` right under the `.q-head` title, above `.mode`, full width on a wide screen (the title leaves `.q-top` if it must), with the `row` macro's look (the same `li` classes and now-tag) and, under each, `<a href="#row-N">Row N in the queue ↓</a>`. No plate when `working` is empty. The plate's ids must not repeat the rows' (`row-N`, `q-…`), so the 30 s refresh and the open-folds script keep working.
- **D3 The link opens the row's fold.** A click on the plate's link opens every `details` that holds `#row-N` (the "more that can go" fold, a Waits fold) before the browser scrolls to it; a small named function in the page's script, as the fold-keeping one is.
- **D4 The owner's other idea, swapping Can go above Jobs when no job can go,** is not built: with D1 the Jobs heading is gone exactly then, and the page keeps the runner's order instead of flipping sections with Claude's state.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | waiting-jobs-wait | L | 2 | – | D1 in `runner/dispatch.py` |
| 02 | working-now-plate | D | 3 | – | D2, D3 on `/queue` |

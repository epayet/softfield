# Milestone F416: Skip a milestone's review from Working now, and go on from the same round

> **State:** done · **Area:** factory · **Origin:** review · **From:** F381 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f416-let-me-skip-a-milestone-s-start`. Report: [`.softfield/reviews/f416-let-me-skip-a-milestone-s.md`](../reviews/f416-let-me-skip-a-milestone-s.md).
> Planted by the owner on 2026-12-23.

## Notes
Let me skip a milestone's review from Working now too: it stops, keeps its session, and goes on from the same round when its turn comes back. From F381's review.

## Expected outcome
A running milestone review has the same Skip button on the Queue page's Working now as any other job. Pressed, the review stops within about a minute, the next job goes, then the review goes on from the same round with its Claude session.

**Done when.** With a review running and a plant just made, the owner presses Skip on a phone: the row shows "Skipping…" at once, the plant's reply runs next, and after it the review goes on with the same round number and the same session.

## What happens today (2026-12-23)
- `Row.skippable` (`factory_dashboard/queue.py`) hides the button on a review. A skip sent anyway is answered "this job can't be skipped: it goes on" (`SKIP_NOT_HERE`, `runner/session.py`).
- Why: the queue's jobs run inside `skippable` (`runner/loop.py`), which puts a skipped job away. A review doesn't: `run_projects` closes the project's session, and `review_milestone` (`runner/milestone.py`) opens its own.
- That session already has what a skip needs: a heartbeat that looks for skips, the job in `state.in_flight` with its row's key (`review · <full key>`), and an ending for a round stopped half-way by a limit (PARKED: no stop recorded, the row stays open, the round's session resumes).
- `state.skipped` is saved in state.json, so the session opened after the review passes the review over once, as `dispatch.is_skipped` does for any queued job.
- The last 25 reviews took 2 to 25 minutes, about 11 in the middle, and cost $0.38 to $3.72.

## Decisions
- **D1. A round's Claude job is skippable.** Under `softfield run` (`park=True`), `review_milestone` runs its `call_claude` through `skippable`. Skipped, it ends as a round stopped by a limit does: row open, no stop, no round counted, PARKED. No new state.
- **D2. It comes back as a skipped job does** (F381 D4): passed over once, then at its own place. A review is a queued job, so it goes before ordinary tickets: a skip buys one job, not a long delay.
- **D3. What the review had edited** goes on an `interrupted/…` branch, as after a Ctrl-C, and the resumed session is told where. The round's end-to-end tests and pictures run again before it resumes.
- **D4. The button** is the one F381 drew, on the review's row too. None while the review waits for Claude, nor during the round's end-to-end tests and pictures: no job is at work then.
- **Not covered:** `softfield milestone` in a terminal, which has no queue to go back to: its review still can't be skipped.
- **Builds on and makes removable (ADR 52 item 5):** builds on F381's `skippable` and the review's parking (F53 D1, F191 D4). Adds no mechanism; it removes the rule that hides the button on a review.

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f416-01-skip-a-review | lead | D1–D4 | |

F415 (Run this now: a row of the queue goes next, once, ahead of the job in hand) skips the job in hand too: with this built, it works while a review runs.

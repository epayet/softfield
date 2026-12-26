# Milestone F415: Run this now: a row of the queue goes next, once, ahead of the job in hand

> **State:** done · **Area:** factory · **Origin:** review · **From:** F381 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f415-on-any-row-of-the-queue-start`. Report: [`.softfield/reviews/f415-on-any-row-of-the-queue.md`](../reviews/f415-on-any-row-of-the-queue.md).
> Planted by the owner on 2026-12-23.

## Notes
On any row of the Queue page that can go, give me a "Run this now" button that skips the job in hand and starts that row next, once, without changing the board's order. From F381's review.

## Expected outcome
On the Queue page the owner opens any row that can go and presses Run this now. Within about a minute the job in hand stops with its work kept, that row starts, whichever project it is in, and afterwards the line goes on in the board's order, with the stopped job back at its own place.

**Done when.** With a developer attempt running, the owner opens a row further down on a phone, of the other project too, and presses Run this now: the row turns dashed and says "Runs next…" at once; within about a minute the attempt stops and that row's job is the next to start; when it ends, the stopped ticket goes on at its own place with the same attempt number, and the Board shows the order it had.

## Mock-up
- `.softfield/cards/f415-mockup/run-now.html` (Today / Proposed; the Queue page's real rows of 23 Dec 08:05).

## Before and after
- `/queue`

## Decisions
- **D1. The `run_now` request.** A new owner request of the row's project: subject the row's key as the Queue page names it (`Row.key`: a ticket's id, or `kind · subject` for a job), no value. It stays open until the pick that starts its row, so the open request is what the page shows and what the runner remembers; nothing new is stored in state.json. The newest open one wins, across projects; an older one still open is answered "another row was asked for since".
- **D2. The job in hand stops as a skip stops it (F381 D2, D3).** The heartbeat of the session with the job in hand looks for an open `run_now` of any project, as it looks for a `skip`, and stops the job the same way: work kept, no attempt lost, a merge never cut. It first checks that the stored plan (`metrics.latest_queue_plan`) still says the row can go; if not, nothing is stopped and the request is answered with what the row waits for. If the row is the job in hand, it is answered "it runs already".
- **D3. A job that can't be stopped is waited for.** While a milestone's review runs, or a result is going to main, the request stays open and its row goes first at the next pick. F416, "Let me skip a milestone's review from Working now too", would lift the first.
- **D4. The row goes first at the next pick, once,** before every project's fast lane, replies and queued jobs: `project_round` asks for it before its lane pass. Nothing else starts between the stop and it. The stopped job isn't also passed over (`state.skipped` stays unset): it would lose a second turn when the row is another project's. `.softfield/order.txt` isn't touched.
- **D5. What can hold it is what can hold the fast lane** (ADR 35 item 5): something it waits for, Claude's real limit, the owner's pause. Claude's pace and marks don't: a lead ticket "goes when nothing else can" has the button. If it can't go by the time of the pick, the request is answered with why and the line goes on in its order.
- **D6. The button sits inside the opened row,** as in the mock-up, not on the closed one: about 120 rows can go, and one stray tap while scrolling a phone would stop a job. Its line names the job it stops. No button on the row at work (it has Skip), on a row that waits, or on Copilot's pre-review (it runs by itself when nothing else can).
- **D7. Asked, it shows in three places:** the row (dashed, "Runs next…"), the Working now plate (the job in hand says "Skipping…, then <row> goes") and On its way ("Run now · <row>"). Unlike a skip it is listed there, because it may wait for a review to end and its row may be in a closed fold.
- **D8. The History says why:** the job it starts keeps "you pressed Run this now" as its reason (`dispatch.picked_why`, F298 D4).
- **Builds on and makes removable (ADR 52 item 5):** builds on F381's skip (`session.take_skips`, `procs.cut`, `put_away_skipped`), the stored plan and `project_round`. Removes nothing: Skip stays, for "stop this, I don't mind what goes next".

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f415-01-run-now-goes-next | lead | D1–D5, D8 | |
| f415-02-run-this-now-on-a-row | lead | D6, D7 | 01 |

## Found while planning (2026-12-23)
- `take_skips` (`runner/session.py`) reads only its own project's requests, on every heartbeat (30 s). The page lists two projects, so a row's project and the job in hand's often differ: hence D2's look across projects.
- `project_round` (`runner/loop.py`) goes lane, then queued jobs, then tickets, project by project; a request is applied only as its project's turn comes. A mark on one project's state alone would let another project's job start first: hence D4's pass of its own.
- `work_queue` goes on to its next pick by itself after a skipped queued job (`continue`), so it must return to the round when another project's row was asked for.
- `state.skipped` is cleared by the next pick in its own project only: hence D4's "not also passed over".
- While a job runs, the repo is on its branch, so the heartbeat can't read `.softfield/tasks/` to know what can go: hence the stored plan in D2.
- `_queue_due_review` queues one due review at a time, so a review the page lists may have no queued row yet.
- F381's review found its main fault only under `softfield run`'s round, and its page ticket (f381-02, difficulty 3) took the local model 107 minutes in two failed attempts before Sonnet finished it in 7 for $0.83: ticket 02 is the lead's.
- No ADR: this is one press for one pick, as F381's skip was. ADR 35's standing order (the fast lane first) and ADR 45's list stay as they are.

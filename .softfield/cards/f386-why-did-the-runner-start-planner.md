# Milestone F386: Why did the runner start planner jobs (F180 at 12:20, then…

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f386-why-did-the-runner-start-planner-start`. Report: [`.softfield/reviews/f386-why-did-the-runner-start-planner.md`](../reviews/f386-why-did-the-runner-start-planner.md).
> Planted by the owner on 2026-12-10.

## Notes
Why did the runner start planner jobs (F180 at 12:20, then F382 and F380) on 2026-12-10 while fast-lane tickets were waiting? The fast lane should go before everything. If the factory was paused, the pause held the lane but not the planner (bug-66 fixes that); if it wasn't paused, find out what held the lane, and show the reason in the queue's row for that pick.

## Today (read in the data and the code, 2026-12-14; times UTC)
- **Claude was out from 10:18 to 12:20.** The probes at 10:17 and 11:13 read Claude's five-hour window at 100%, resetting at 12:20 (`usage_events`). Every job queued then (the replies on F180, F382, F380, F383, M23 and M21, M11's last attempt and its escalation) got `not_before` 12:20 (`work_queue` 1392–1399). Copilot's pre-review of F351 filled the gap at 11:14. After that nothing could start: no developer ticket was ready.
- **At 12:20 the factory was not paused.** The pause was pressed at 12:22 and took hold at 12:24, when F180's reply ended (`owner_requests` 2405). F180's reply went first because the owner's replies go before every ticket (`dispatch.plan`: lane, then `PLANNING`, then the other jobs, then tickets; bug-69 made it so after replies waited behind tickets).
- **The fast lane was empty that day.** No card carried `**Fast lane:** yes` on main: F344 lost the mark at its sign-off on 5 Dec, and F380 got it at its approval at 23:27 on 10 Dec (`git log -G`). Bug tickets never join the lane (`loop.reserve_cards` leaves out `bugs`). The board's first cards (F376 done, then F180) are its order, not the lane.
- **Under the pause,** the replies on F382 (12:24), F380 (12:28), M23 (12:30) and M21 (12:31) still ran: planning passes the pause today (`dispatch.PLANNING`). This is what bug-66 (ADR 54) fixes.
- **The queue's row didn't say why.** For a queued job, `_project_plan`'s `plan_line` (`runner/loop.py`) gives its row's reason as both What and Why here, so a planner row reads "What: your message on F180 · Why here: your message on F180", and nothing on the page says that replies go before tickets.

## Expected outcome
Each queued job's row on the queue page says, under Why here, the rule that puts it there (the fast lane, the owner's replies before every ticket, a ticket's own work before the tickets), not its What a second time.

## Done when
- A planner or setup row's Why here reads "your conversations go before every ticket; only the fast lane goes first".
- An escalation or a last attempt reads "a ticket's own work goes before the tickets"; a checkpoint, report or review reads "queued jobs go before the tickets".
- A queued job in the fast lane starts with "fast lane, " as a lane ticket's reason already does.
- What (the row's title) is unchanged: "your message on F180".

## How to test
1. Open `/queue` while a reply is queued: open its row; Why here says replies go before every ticket, What says "your message on …".
2. Open an escalation's row: Why here says it is a ticket's own work.

## Decisions
No mock-up: the change is the wording of one line in a row that already exists.

Builds on `dispatch.plan`'s order and F279's plan lines. It adds no table, setting, job kind or page, so nothing becomes removable. The pick's reason isn't stored per job for later: the queue page shows the current pick, and the facts for a past one are in `work_queue`, `usage_events` and `owner_requests`, as this card's Today shows.

- **D1 One place for the words.** `runner/dispatch.py` gains `WHY_HERE`: a dict from a queued job's kind to its sentence (the Done when's words), beside `KINDS`. `plan_line` in `_project_plan` gives a queued job `reason = WHY_HERE[kind]` (prefixed "fast lane, " when `dispatch.group` puts it in `LANE`), and keeps `title` as the row's own reason. A kind missing from the dict keeps the row's reason. The pre-review line keeps `PRE_REVIEW_REASON`.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | a-job-says-why-it-goes-here | L | 2 | – | D1 |

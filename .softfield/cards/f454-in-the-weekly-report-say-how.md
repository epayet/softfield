# Milestone F454: In the weekly report, say how many developer tickets…

> **State:** done · **Origin:** review · **From:** F437 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f454-in-the-weekly-report-say-how-start`. Report: [`.softfield/reviews/f454-in-the-weekly-report-say-how.md`](../reviews/f454-in-the-weekly-report-say-how.md).
> Planted by the owner on 2026-12-26.

## Notes
In the weekly report, say how many developer tickets Claude took because it had room, what they cost, and how much of Claude's week was still unused at the reset, so I can see whether 15 points is the right line.

## Expected outcome
Each weekly report has one bullet on the developer tickets Claude took because its week had room: how many, what they cost, and how much of Claude's week was unused at its reset, or how early it ran out. It ends by saying whether 15 points looks right, too far from the pace or too close to it.

## Done when
- the weekly report's brief gives, for the whole factory, the tickets Claude took because it had room, how many merged, their dollars, and what was unused at the reset, beside the week before's (f454-01)
- the brief asks the lead for one bullet under What changed with those numbers and a verdict on the 15 points (f454-01)
- a week with no reading of Claude's allowance says nothing about it (f454-01)
- all gates pass

## What I found (2026-12-26)
- **The tickets are recorded already:** a job picked by the rule says "as Claude has room (…)" in its `routing_reason` (`route` in `runner/router.py`). Since the first, on 25 Dec 10:31 UTC: 15 tickets, 14 merged by that job, $7.24. The 15th stopped at the 5-hour limit with no cost recorded.
- **What was unused comes from the readings:** `usage_events`, kind `reading`, window `seven_day`, any `claude-…` agent (the window is the account's). They are written when a Claude job runs, so the last one can be hours or days old: the unused share is "at most", and its time is shown.
- **The last reading, not the highest:** the meter fell from 72% to 0% on 25 Dec with the same reset (F437, Claude takes developer tickets while its week has room to spare).
- **Before the rule nothing was left:** the twelve weeks that reset from 5 Oct to 21 Dec all had 99% or 100% as their last reading, most of them two to four days before the reset. So "0% unused" alone can't judge the line: when the week ran out matters as much.
- **Claude's week isn't the report's:** it resets on Mondays at 16:00 UTC; the report's week is Monday to Sunday, local time. The report is written just after the reset, so the Claude week that has just ended is complete.
- **How the report is made:** `run_report` in `runner/planner_job.py` runs once a week, with the numbers of `report_scopes`, written as text by `week_numbers` in `runner/prompts.py`. Last attempts and lead tickets by model each have their own lines and a short ask there (`LAST_ATTEMPTS`, `LEAD_SPLIT`).

## Decisions
- **D1. Counted over Claude's own week:** the seven days up to the reset that falls in the week after the report's Monday to Sunday. Tickets, dollars and the unused share then cover the same days. The line says so, since the report's other numbers are Monday to Sunday.
- **D2. One function gives the numbers:** `claude_week(conn, monday)` in `factory_dashboard/reports.py`, over every project: tickets (a ticket with two such attempts is one), merged, dollars (failed attempts too), the last reading and its time, the reset. None with no reading for that reset. `Week` carries it as a field only `report_scopes` fills, on the whole factory's week and its week before: the allowance is shared, so no project's section has it.
- **D3. The words that mark such a job are written once:** a constant beside `ROOM` in `runner/allowance.py`, used by the router to write the reason and by D2 to find it. The words stay as they are, so the jobs since 25 Dec count. No new column.
- **D4. The verdict's rule goes in the brief:** much unused means Claude could start sooner (a line closer than 15); a week that ran out well before its reset with such tickets in it means it started too soon (a line further than 15); one week alone is a hint, not a reason to change it. The brief takes the 15 from `ROOM`.
- **D5. Text only:** no tile, no graph, no change to the Reports page's layout, so no mock-up.
- **Builds on** the weekly report (F59, Periodic review of the factory) and ADR 66. **Makes removable:** nothing yet; once the line is settled, the bullet and `claude_week` can go.

Not counted: the checkpoints of Sonnet's code, which Opus does ($0.95 on average against $0.24, ADR 66). They read several tickets at once, so no ticket owns their cost.

## Tickets
- f454-01-room-in-the-weekly-report (lead, 3): D1 to D4

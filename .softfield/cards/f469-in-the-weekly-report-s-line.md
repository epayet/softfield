# Milestone F469: The weekly report says when Claude's meter fell back within its week

> **State:** done · **Origin:** review · **From:** F454 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-28. Base: git tag `f469-in-the-weekly-report-s-line-start`. Report: [`.softfield/reviews/f469-in-the-weekly-report-s-line.md`](../reviews/f469-in-the-weekly-report-s-line.md).
> Planted by the owner on 2026-12-27.

## Notes
In the weekly report's line on the tickets Claude took because it had room, say when Claude's meter fell back within its week, as on 25 December (72% to 0%), because what is left at the reset then says little about the 15 points (`claude_week` in `factory_dashboard/reports.py`).

## Expected outcome
When Claude's weekly meter falls back before its reset, the weekly report's bullet on the tickets Claude took because it had room says when it fell and from what to what, and says that this week can't judge the 15 points. Other weeks read as before.

## Done when
- the weekly report's brief gives each fall of Claude's meter within its own week: the day and time, and the share used before and after, for the report's week and the week before (f469-01)
- the brief asks the lead to say so in the bullet, and to give no verdict on the 15 points from a week with a fall (f469-01)
- a week without a fall has the same line and the same ask as today (f469-01)
- all gates pass

## What I found (2026-12-27)
- **The fall is in the readings already:** `usage_events`, kind `reading`, window `seven_day`: 72% on 25 Dec 00:32 UTC, 0% at 00:37, with the same reset (28 Dec 16:00 UTC). The cause isn't in our data. By 27 Dec 22:27 the meter was back at 89%.
- **It is rare, and never small:** in the 13 weeks recorded, readings of one reset, put in time order, go down twice only: 93% to 9% on 2 Oct (between 1 Oct 22:52 and 2 Oct 00:47 UTC), and 72% to 0% on 25 Dec. There is no one-point wobble to filter today.
- **Why the bullet misleads without it:** `claude_week` gives what the last reading leaves. At 89% that is "at most 11% unused", which looks like an ordinary week, while the week really had 72% and then 89% of an allowance to spend.
- **Both weeks need it:** the brief sets the week before's numbers beside the week's (`report_scopes` in `runner/planner_job.py` calls `claude_week` for both), so the report of the week of 28 Dec will show this one again.
- **When the next report is written:** `report_due` in `runner/planner_job.py` makes it due at Claude's first reading after the reset, 28 Dec 16:00 UTC, once only. The last two started 4 to 6 hours after the reset.
- **Files are far from their size limits:** `factory_dashboard/reports.py` 684 lines, `runner/prompts.py` 1,229 (limit 2,000); their tests 3,073 and 1,509 (limit 4,000).

## Decisions
- **D1. What counts as a fall:** in time order, among the readings `claude_week` keeps for its reset, one that is at least `allowance.ROOM` (15 points) lower than the one before it. A smaller one can't change a verdict on 15 points. Its time is the first lower reading's. `ClaudeWeek` carries every fall of the week, none by default.
- **D2. In the line:** each fall is written in `_claude_numbers` (`runner/prompts.py`), so the week before's has it too: the meter fell from 72% to 0%, and when, in local time.
- **D3. In the ask:** only when the week or the week before has a fall, a sentence is added to the bullet's ask: say when the meter fell and from what to what, and draw no verdict on the points from that week, since it had more than one allowance to spend. This changes F454's D4 (In the weekly report, say how many developer tickets Claude took because it had room), whose bullet always ended with a verdict.
- **D4. Text only:** nothing on the Reports page's layout changes, so no mock-up.
- **Builds on** `claude_week` and the ask from F454. **Makes removable:** nothing; it goes with them once the 15 points are settled.

## Tickets
- f469-01-say-when-the-meter-fell (lead, 2): D1 to D3

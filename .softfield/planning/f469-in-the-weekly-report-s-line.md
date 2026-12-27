# F469: The weekly report says when Claude's meter fell back within its week

The planning thread behind F469's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 22:21

> In the weekly report's line on the tickets Claude took because it had room, say when Claude's meter fell back within its week, as on 25 December (72% to 0%), because what is left at the reset then says little about the 15 points (`claude_week` in `factory_dashboard/reports.py`).

## The lead, 2026-12-27 22:30

> The plan is one small ticket. It passes the pre-flight check.
>
> 1. **The report will say when the meter fell, and from what to what**: Claude's readings already hold it: 72% on 25 December at 00:32 UTC, then 0% at 00:37, with the same reset. Without it, tomorrow's report would misread the week: the meter is back at 89%, so it would say at most 11% was unused, like an ordinary week. In fact Claude had spent 72% before the fall, and 89% since.
>    Action: One lead ticket adds the fall to the report's numbers and to what the report is asked to say.
> 2. **Such a week gives no verdict on the 15 points**: I go one step further than your note. If the report only mentioned the fall, it would still have to end with a verdict drawn from a week with more than one allowance to spend. So it will say that this week can't judge the 15 points. The same holds a week later, when this week is the one it compares with.
>    Action: Part of the same ticket.
> 3. **To help the report on this week, it must be merged before Monday 28 December, 16:00 UTC**: That report becomes due at Claude's first reading after the reset, and is written once only; the last two started 4 to 6 hours after it. The queue has 166 tickets, so at the bottom of the board this one would miss it. The meter has fallen only twice in 13 weeks (2 October and 25 December), so this week's report is where it helps most. If it misses, the following report still shows the fall beside its own week. A ticket takes about 8 minutes of work lately.
>    Action: Put this card first on the board.
>
> Proposals:
> - The weekly report says when Claude's meter fell back within its week (plan)

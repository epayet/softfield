# F386: Why did the runner start planner jobs (F180 at 12:20, then…

The planning thread behind F386's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 12:43

> Why did the runner start planner jobs (F180 at 12:20, then F382 and F380) on 2026-12-10 while fast-lane tickets were waiting? The fast lane should go before everything. If the factory was paused, the pause held the lane but not the planner (bug-66 fixes that); if it wasn't paused, find out what held the lane, and show the reason in the queue's row for that pick.

## The lead, 2026-12-14 19:55

> The fast lane was empty at 12:20 and the factory wasn't paused. F180's reply went first because Claude's five-hour limit had just reset, and your replies go before every ticket. I've drafted one small ticket so the queue's row says that rule instead of repeating its title.
>
> 1. **What held the work at 12:20: Claude's limit, not the lane**: Claude's five-hour window was at 100% from 10:18 until its reset at 12:20 (read by the probes at 10:17 and 11:13). Every job queued at 10:18 was parked until 12:20: the replies on F180, F382, F380, M23 and M21, and M11's escalation. Copilot's pre-review of F351 filled the gap at 11:14, then nothing could start. At 12:20 the factory was not paused: you pressed pause at 12:22. F180's reply went first because your replies go before every ticket. That is the order bug-69 set, after replies had waited behind tickets.
>    Action: Nothing: it ran as designed.
> 2. **The fast lane was empty that day**: No card had the fast-lane mark on 10 Dec. F344 lost it when you signed it off on 5 Dec, and F380 only got it at its approval at 23:27 that night. Bug tickets never join the lane, so bug-66 wasn't in it either. The tickets at the top of the board (F180's, after F376) are the board's order. They go after queued jobs, and only a fast-lane card goes before your replies.
>    Action: Nothing to fix. To put a card ahead of everything, use the lane: F380, Plant and build in the fast lane, makes that one press from the Plant box.
> 3. **Did you mean the top of the board?**: If by fast-lane tickets you meant the board's first cards, wanting them before your replies would undo bug-69: replies would again wait behind tickets, sometimes for hours. I recommend keeping replies first and using the fast-lane mark for 'before everything'. Alternatives: (a) keep it as it is (recommended); (b) let the board's first card go before replies; (c) when Claude comes back from its limit, let one ticket from the top of the board go before the waiting replies.
>    Action: Your choice; with (a) nothing changes.
> 4. **Under your pause, four replies still ran**: The pause took hold at 12:24, when F180's reply ended. The replies on F382 (12:24), F380 (12:28), M23 (12:30) and M21 (12:31) still ran, because planning passes a pause today. That's exactly bug-66 (ADR 54), and it is first in the queue.
>    Action: Nothing new: bug-66 fixes it.
> 5. **The queue's row now says why a job is there**: Today a reply's row says 'What: your message on F180' and 'Why here: your message on F180', so the page never says that replies go before tickets. With the ticket, Why here gives the rule: a reply says 'your conversations go before every ticket; only the fast lane goes first'. An escalation or last attempt says 'a ticket's own work goes before the tickets'. A job in the lane starts with 'fast lane, '. It's one lead ticket in the runner (protected), difficulty 2, with the words kept in one place in dispatch.py.
>    Action: Ticket f386-01-a-job-says-why-it-goes-here.
> 6. **No mock-up, and no history of past picks**: No mock-up because only the wording of an existing line changes. I'm also not storing each pick's reason for later: the queue shows the current pick, and a past pick can be rebuilt from the database, as this answer did. A stored 'why' per job would be a new field for a question that has come up once.
>    Action: Nothing. If you'd like the Jobs page to keep why each job was picked, say so and I'll add a ticket.
>
> Proposals:
> - F386: a queued job's row says why it goes there (plan)

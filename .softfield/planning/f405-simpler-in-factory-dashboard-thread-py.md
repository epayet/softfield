# F405: The thread page reuses the desk's open-star lookup

The planning thread behind F405's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-19 08:53

> Simpler: in factory_dashboard/thread.py, thread_page's own query for the open star request repeats planning._open_star_requests; call that instead and drop about 7 lines. From F382's review.

## The lead, 2026-12-21 21:14

> I wrote one small developer ticket. Reading the code showed the duplicated query also behaves differently from the desk's, so this is a small fix as well as a cleanup.
>
> 1. **One ticket: the thread calls the desk's function**: In factory_dashboard/thread.py, thread_page has its own 7-line query for the open star request. It goes, and one line takes its place, calling _open_star_requests from factory_dashboard/planning.py, the function the desk already uses. Nothing new is built: one copy of the rule is removed.
>    Action: f405-01-thread-star-uses-the-desk-helper, developer, difficulty 1.
> 2. **The two queries don't agree today, so this fixes a small bug**: When two star requests are still open, the thread page picks the one added to the table last, while the desk picks the one you asked last by its time. Usually those are the same request. When they aren't, the thread and the desk show different stars. After this change, both follow the time you asked.
>    Action: The ticket adds a thread test where the two orders disagree. It fails on today's code.
> 3. **F333, Star or pin a card: its ready test ticket will fail until this lands**: f333-07-fix-star-on-the-desk-tests is third in the queue and changes tests only. It asks for a thread test where the newest request by time wins. On today's thread code that test fails, so f333-07 would be blocked. F405 is at the end of the board.
>    Action: Drag F405 above F333 on the board so f405-01 runs first. If f333-07 is blocked anyway, its replan should point at f405-01, not rework the code.
> 4. **The archive query beside it stays**: The archive query just below follows the same pattern, but its other copies in board.py and proposal.py ask different questions. There is no shared function to call yet, so it stays out of this card.
>    Action: Nothing.
>
> Proposals:
> - F405, The thread page reuses the desk's open-star lookup (plan)

# F324: The Planning page loads in about a second on softfield, however much it grows

The planning thread behind F324's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 09:15

> the planning page for softfield is really slow to load, are we reaching the limits of using sqlite or is the problem different

## The owner, 2026-12-01 11:09

> it's not just planning that is slow, i think board too

## The lead, 2026-12-01 13:48

> I've drafted the card's plan; the tickets pass pre-flight.
>
> 1. **No, SQLite isn't the limit**: The whole metrics database is 15 MB. Softfield's planning data is 284 threads, 1,473 messages and 1,627 of your requests. SQLite reads that many rows in milliseconds. Its real limits are one writer at a time and sizes in the terabytes, both far away. Moving to another database would cost a migration and a server to run, and wouldn't make this page faster.
>    Action: None: keep SQLite.
> 2. **The cause: the page repeats its own work**: From the code (factory_dashboard/planning.py, app.py, templates/planning.html): (a) each load builds your desk twice, once for the page and once for the top bar's count, and each desk rebuilds the whole factory floor from every job's history. (b) An open Planning page fetches the whole page twice every 5 seconds to refresh two parts of it, on top of the top bar's own 5-second poll. The dashboard is one Python process, so a fresh load waits behind those builds, worse with the phone and the laptop both open. (c) All 1,627 of your requests are read again and their times parsed again, once per thread, several times per page. That grows with every request ever made, which is why softfield is slow and coucou (6 requests) isn't. (d) There's no index to find a thread's latest message.
>    Action: The three tickets in the plan, one per cause group.
> 3. **Measure first: no real figure yet**: softfield look page gives no time. Timing it from outside includes the command's start-up and my own delays, so I'm not quoting a number I can't trust. Ticket 01 makes the command say how long the page took (useful for any later speed card), then records the times before anything changes. Ticket 03 records them again after.
>    Action: f324-01 first, before the fixes.
> 4. **It follows F228, The Overview and Milestones pages draw in about a second**: It isn't a repeat. F228 covers the Overview and Milestones and is nearly done: only f228-03 (indexes and its measures) is left. This card is the same remedy for the Planning page. Its index waits for F228's migration so the two don't clash. The top bar's 5-second poll, which every page runs, stays F228's.
>    Action: f324-03 depends on f228-03.
> 5. **No mock-up**: Nothing on screen changes: the same desk, counts and lists, updating every 5 s as today. Only the work behind them changes.
>    Action: None.
>
> Proposals:
> - The Planning page loads in about a second on softfield (plan)

## The lead, 2026-12-01 13:50

> I've widened the plan to cover the Board and the 5-second refresh that every page runs, and drafted ticket 04. All four tickets pass pre-flight.
>
> 1. **You're right: the Board pays the same hidden costs**: Every page builds your whole desk on first load, only to show the number on the Planning tab, and that desk rebuilds the factory floor. On /board the floor builds the board a second time (factory_dashboard/line.py), so one Board load builds the board twice, plus the floor and the desk. The fixes for Planning's requests and the missing index make that desk cheaper on every page. The Board will also hand over the board it already built, so nothing is built twice.
>    Action: Ticket 02 now covers the Board as well (D6).
> 2. **The bigger cause, shared by every page: the 5-second refresh**: Every page refreshes the top bar every 5 seconds, even when nothing is happening. It does that by asking for the Overview's whole live part (base.html's poll of /live). Each time, that builds all 12 projects' boards, the floor, a desk per project, Now and the queue, just to update the Planning count, the status and the phone notices. An open Board or Planning tab, and more so a phone and a laptop together, keeps the one dashboard process busy, and the page you open waits behind that work. Ticket 04 gives the top bar its own light refresh that builds only what it shows, with the notifications unchanged. The Overview keeps its full refresh.
>    Action: New ticket 04 (D7), a lead ticket because the phone notices depend on it, written test-first.
> 3. **This takes over part of F228, The Overview and Milestones pages draw in about a second**: The plan had left the every-page refresh to F228. F228 has only its indexes ticket left, and this refresh is now the main suspect for Planning and Board, so this card takes it. F228 stays as written.
>    Action: D7 replaces the earlier "left to F228".
> 4. **Measured before and after, Board included**: Ticket 01 now times eight pages: Planning and Board for softfield and coucou, a card's thread, Tickets (a light page, so its time is mostly the top bar's cost), /live and the Overview. Ticket 04 measures them all again, plus the new refresh. If Planning or Board still takes over a second, the card says what takes the time and proposes the next fix.
>    Action: Tickets 01 and 04.
> 5. **The card's title still says Planning only**: The heading was set on my first reply and I can't rename it from here. The card's Outcome now covers Planning, Board and every open tab.
>    Action: None.
>
> Proposals:
> - The Planning and Board pages load in about a second on softfield (plan)

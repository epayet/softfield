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

## The lead, 2026-12-01 16:35

> Approved by the owner on 2026-12-01: approved plan/f324: queued f324-01-look-page-says-how-long, f324-02-one-desk-one-poll, f324-03-requests-read-once, f324-04-light-bar-poll; F324 goes last on the board

## The lead, 2026-12-24 08:58

> Merged F418 here: On 2026-12-24 the owner wrote that the planning pages are slow to load again.
> Answered: F324's plan was approved on 2026-12-01 but none of its four tickets has run, so nothing was fixed yet. The double desk and the two 5-second polls are still in the code, and planning messages grew from about 1,470 to 2,145.
> The lead recommended moving F324 to the top of the board; its first ticket was at place 23 in the queue.
> Still open: whether the owner moves it up. The owner wrote "the planning pages", plural: f324-01 already measures a card's thread page as well as /planning, so check that figure too.

## The owner, 2026-12-24 08:58

> From F418, merged here:
> The planning pages are slow to load again

## The lead, 2026-12-24 09:01

> I timed the pages and checked the plan against today's code. It missed the card pages, so I've drafted a change to it.
>
> 1. **Still slow because nothing has been fixed yet**: You approved this plan on 1 December, but none of its tickets has run. Every cause it names is still in the code, and the pages slow down as your messages and requests grow (1,627 of your requests on 1 December, over 2,800 across all projects today).
>    Action: Points 3 to 5 get the fix moving.
> 2. **Measured: one open Planning tab keeps the dashboard fully busy**: Rough times without the command's start-up: softfield's Planning takes about 2.0 s, a card's thread 1.9 s, the refresh every page runs 1.2 s, and the Board 0.9 s. Coucou's Planning takes 0.3 s. A Planning tab on your screen asks for its page twice and the refresh once every 5 seconds. By my arithmetic that is about 5.2 s of work in every 5 s, so the next page you open waits on top of its own 2 s. Until this is fixed, hiding or closing Planning tabs you aren't using, on the phone too, should help.
>    Action: The figures are in the card, under Measured before.
> 3. **The plan missed the card pages**: You wrote "the planning pages", and you're right. A card's thread and a proposal's page each build your whole desk twice: once for Previous and Next, and once for the number on the Planning tab. The old plan only measured the thread page and didn't fix it. The desk also reads all your requests again for each blocked ticket and each card waiting for sign-off.
>    Action: New developer ticket f324-05 for the card pages. Ticket 03 now covers the extra reads.
> 4. **The developers can start without waiting for the lead**: Every fix waited for ticket 01, a lead ticket that only adds exact timing. Claude's week is over its pace, so lead tickets go only when nothing else can run. Today's figures are enough to compare against, so tickets 02 and 05 no longer wait for it. They remove the double desk and one of Planning's two refreshes, which should roughly halve what an open Planning tab costs. The rest needs the lead's tickets 03 and 04. The cost is a rougher "before" figure, good to about 0.2 s.
>    Action: Tickets 02 and 05 go first. 01, 03 and 04 follow when the lead can run.
> 5. **Will you move this card to the top of the board?**: It is #17 in Planted. I recommend the top, because you pay for this on every page you open. The cards above it would each wait for up to five more tickets, plus one small one from F228, The Overview and Milestones pages draw in about a second, softfield's too. If you move it before approving this change, the old ticket 01 may start first. That does no harm, because its work is still wanted.
>    Action: Drag F324 to the top of Planted and send the new order, or tell me what should stay ahead of it.
>
> Proposals:
> - The card pages join the fix, and the developers start first (replan)

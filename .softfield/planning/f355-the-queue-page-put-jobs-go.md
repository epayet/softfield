# F355: The queue shows what works now first, and puts jobs that can't go with Waits

The planning thread behind F355's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 15:43

> the queue page put 'Jobs
> go before any ticket' before the 'can go tickets' but this is a bit confusing when none of the jobs can run right now due to claude being out, and a ticket is being worked on i have to scroll down to see it. i wonder if what's being worked on should be at the top a bit like the board page and/or if the tickets should be before the 'jobs go before anything' whenever there are no jobs that can actually run but there are tickets that can?

## The lead, 2026-12-07 20:31

> I've drafted a plan for F355: two tickets, a mock-up of the queue page as it was when you planted this (Today and Proposed), and the card's Decisions.
>
> 1. **Why jobs that couldn't run sat on top**: This is a bug, not a design choice. At 15:07 on 5 Dec, when you planted this, Claude's week was full until Mon 7 Dec 16:00, so all 15 queued jobs (13 replies to you, the f339-01 escalation and F340's review) were held until then. Each one said "waits until Mon 7 Dec 16:00". But the page only moves a job to Waits when its wait is worded "waits for Claude's reset", so all 15 stayed under "Jobs go before any ticket". The developer's ticket f350-01, which was actually running, ended up as row 16 below them. F279, The queue page, meant a held job to go to Waits so that heading stays true.
>    Action: Lead ticket f355-01: any job that can't go now goes to Waits, under what it waits for, and keeps its number. When no job can go, the "Jobs" heading is gone. Small and in the runner, so it's for the lead.
> 2. **What's being worked on goes at the top**: Yes. A "Working now" panel sits right under the page title, above "What drives the order now". It shows the row at work, lit as it is lower down, with "Row 16 in the queue ↓". That link opens the fold the row is in and scrolls to it. When nothing is being worked on, the panel isn't there. The row also stays lit in its own place.
>    Action: Developer ticket f355-02, built from the mock-up working-now-on-top.html, which shows the queue at 15:07 on 5 Dec.
> 3. **Swapping tickets above jobs: I'd rather not**: Once ticket 1 is in, the "Jobs" heading disappears exactly when no job can go, so Can go comes straight after the order panel and you get what you asked for. Swapping the sections whenever Claude's state changes would make the page jump about. It would also show something other than the runner's real order, where jobs do go first as soon as Claude is back.
>    Action: Nothing to build; this is Decision D4 in the card.
> 4. **The Overview changes too**: The Overview's Next in line uses the same groups, so jobs that are waiting drop off it as well. While Claude is out it shows the developer tickets that can actually go.
>    Action: Nothing extra: it comes with ticket 1. `/` is in the card's Before and after list.
>
> Proposals:
> - F355: what works now at the top of the queue, and jobs that can't go wait with Waits (plan)
> - F355 mock-up: what works now, at the top of the queue (mockup)

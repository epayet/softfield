# F333: Star the planning threads you care about, and their replies go first

The planning thread behind F333's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 17:53

> I would like to 'star' or something nicely in the theme planning threads, so that i recognise quickly which ones i care about the most. ideally they'd go first when there's a lot of planning queued too. a bit like how you can star emails on gmail, and you have the option to put the starred ones first in line

## The lead, 2026-12-02 00:31

> I've drafted a plan, two tickets and a mock-up for starring planning threads. A starred thread goes to the top of your desk, and its reply goes ahead of the other replies waiting for the lead. Both tickets pass the ticket check.
>
> 1. **What a star will and won't speed up**: Replies do queue up. On 1 Dec, 21 replies waited 90 minutes on average and 270 minutes at most behind other replies. A star moves a reply ahead of those. It can't beat a Claude limit, though: on 20, 21, 27 and 28 Nov replies waited one to three days for Claude to come back, and a star wouldn't have changed that.
>    Action: Nothing: this is what to expect from it.
> 2. **A star orders replies, not work**: You decided that the board's order is the only order (ADR 45, the priority field removed). A star adds a second order, but only for the lead's replies to you. Tickets, reviews and the fast lane keep their places. If you want a card's work done sooner, drag it up the board as today. I recommend this limit: if a star could also move tickets, the old priority field would be back under another name.
>    Action: Plan D2. Approving the plan settles it. Tell me if you'd rather have it written into ADR 45 first.
> 3. **Starred first, always: no switch like Gmail's**: Gmail lets you choose whether starred mail goes first. Here starred threads always go first. A switch would add a setting to show and keep, and taking a thread's star off already puts it back in its old place. A risk: if most threads end up starred, the star stops meaning anything. The '★ Starred' rule on the desk makes that easy to see, so I'd add nothing for it now.
>    Action: Plan D5.
> 4. **The look: a rose star, its own colour**: Yellow already means 'on its way' and 'Your answers wanted', so a yellow star would read as a status. The star gets a new colour token instead, rose, which no agent or status uses. A starred row has a rose left edge, a faint rose wash and a '★ Starred' stamp. The star button is 44 px and notched, sitting beside the row, and pressing it shows the star dashed at once until the runner picks the request up. You can try the stars in the mock-up: pressing one moves the row.
>    Action: Mock-up .softfield/cards/f333-mockup/starred-threads.html; plan D4.
> 5. **Where the star shows**: There's a star beside every row in To sign off and Your answers wanted, and one at the top of each thread page. The Queue page and the Factory now tile show a starred reply first in line. Seeds and Set aside get no star, because no reply waits on them.
>    Action: Plan D3–D4.
> 6. **Two tickets: the lead's, then a developer's**: f333-01 (lead, because runner/ is protected) stores the star on the thread, adds a `star` request that works like Archive's, and puts starred replies first in the runner's line and the dashboard's. f333-02 (developer) adds the buttons, the order on the desk and the look, from the mock-up. The star lives in the metrics database, so the daily Dropbox backup keeps it. This builds on parts that already exist and makes nothing removable.
>    Action: Queue both when you approve.
> 7. **Later: across projects**: A star moves a reply only within its own project's line. Putting a starred reply from one project ahead of other projects' replies would change how the runner goes from project to project, and almost all your planning is on Softfield. It's listed under the card's Later.
>    Action: On the card's Later list.
>
> Proposals:
> - Starred planning threads: first on the desk and first in the lead's line (plan)
> - Starred threads on the desk and the thread page (mockup)

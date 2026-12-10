# F384: Hidden dashboard tabs stop polling, keeping one slow look for notifications

The planning thread behind F384's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 12:41

> lead suggestion:  Background dashboard tabs keep polling /live every 5 s, so five open tabs cost the dashboard 60–160% CPU while the factory idles (2026-12-10). When a tab is hidden, poll every 60 s instead, but keep notify.js's comparisons working so notifications still arrive, and poll at once when the tab comes back. -- i'm thinking maybe just stop polling if tab is inactive at all

## The lead, 2026-12-10 12:43

> I've drafted the plan for F384: a hidden dashboard tab stops polling, as you suggested, with one exception so notifications keep arriving. It's one lead ticket, and it runs after F265's catch-up tickets. The ticket passes the pre-flight check.
>
> 1. **Stop everything when hidden, except notifications**: I agree that a hidden tab should stop polling. Today it polls as much as a visible one: /live every 5 s, and on Planning the whole page twice more every 5 s. But stopping everything has a hidden cost: notifications are made from those same polls, and they only matter when you aren't looking at the tab. So with a full stop, a hidden tab never notifies you. My recommendation: every live part stops, and if you've allowed notifications, only one /live check runs every 30 s. With notifications off, a hidden tab makes no /live requests at all, which is your idea as is.
>    Action: D1–D4 in the card doc, ticket f384-01.
> 2. **Your choice: how much a hidden tab may still do**: I recommend (a): one /live check every 30 s per hidden tab, only with notifications on. Each answer costs the server up to 0.7 s, so five hidden tabs come to about a tenth of one core, against much more today. (b) Stop completely: no notifications from a hidden tab, even when you've allowed them. (c) Same as (a), but only one tab across all open ones does the check, about 2 requests a minute instead of 10. That takes a few more lines and works only where notifications already work.
>    Action: Answer only if you want (b) or (c); otherwise (a) stands.
> 3. **Slow polling alone would have stopped notifications**: notify.js treats a check more than 60 s after the last one as a fresh start and doesn't notify. So the original 60 s suggestion would never have notified. Chrome also slows timers in a tab hidden for 5 minutes to about once a minute, so this may already swallow some notifications today. Fix: raise that limit to 5 minutes. A dashboard closed for longer still won't notify you about old items.
>    Action: D5, inside f384-01.
> 4. **Coming back shows the truth at once**: F265, Planning's top tiles refresh by themselves, already adds a catch-up when a page comes back into view. This plan uses that catch-up instead of building a second one, so f384-01 waits for F265's catch-up tickets (f265-02 and f265-08). The top bar's poll joins the catch-up too.
>    Action: D2; depends_on in f384-01.
> 5. **Measure first**: The 60–160% CPU figure hasn't been traced to each page. The ticket first counts the requests a hidden tab makes in 60 s on Overview, Planning, a thread and Board, then counts again after the change, and writes both into the card doc.
>    Action: First step of f384-01.
> 6. **No mock-up**: Nothing on screen changes: nobody sees a hidden tab, and a visible one behaves as it does today.
>    Action: None.
>
> Proposals:
> - F384: hidden tabs stop polling, one slow look for notifications (plan)

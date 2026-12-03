# F347: Projects page: its script in projects.js, one afterSwap listener

The planning thread behind F347's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:15

> Simpler: in factory_dashboard/templates/projects.html, merge the two htmx:afterSwap listeners (pause redraw and archive redraw) into one that picks plate or section from the done line's id, and move the page's inline script into factory_dashboard/static/projects.js, about 10 lines fewer. From F123's review.

## The lead, 2026-12-03 12:27

> I've planned F347 as one developer ticket that moves the Projects page's script into `projects.js` and merges the two redraw listeners. The ticket passes `softfield check-tickets`.
>
> 1. **One listener, picked by the sent box's id**: The two htmx:afterSwap listeners already share their first check (a done line inside a .pause-sent box), so they become one. A `pause-sent-…` id redraws only that project's plate. An `archive-sent-…` or `unarchive-sent-…` id redraws the whole projects section, except while moves you haven't sent are showing. Any other id (Forget, Start it) does nothing, as today. That makes the second listener removable, and this ticket removes it.
>    Action: Ticket f347-01 (developer), D1.
> 2. **The inline script moves into projects.js**: The start form's code and the redraw go into factory_dashboard/static/projects.js as their own blocks, above the drag-to-reorder code, with the comments that explain the bug-68 guards kept. projects.js is already loaded last on this page, so no new file is needed.
>    Action: Same ticket, D2.
> 3. **The per-button hx-on handlers stay in the template**: I'm pushing back on moving these. They are one line each on their buttons. Moving them out would need an id and a shared listener for every button, which means more lines, not fewer, and your note only names the page's inline script. The saving comes from the script block alone, about 10 lines, as you estimated.
>    Action: Recorded as D3; nothing to build.
> 4. **Two earlier cards touch this page first**: F178, Backups on the dashboard (f178-02) may add a few lines of script to this template, and F265, Planning's top tiles refresh by themselves (f265-07) points its test at the guards in projects.html. Both run before F347. The ticket moves whatever inline script the page holds when it starts, and f265-07's test still checks the same behaviour once the guards are in projects.js.
>    Action: Recorded as D4; no change to the other cards.
> 5. **No mock-up**: Nothing on screen changes. The existing browser tests for the pause redraw, the archive redraw and the start form must pass unchanged, and that is the check.
>    Action: Recorded as D5.
> 6. **A developer builds it**: The ticket is small, the dashboard folder isn't protected, and it moves existing code inside one page, so the local developer can do it.
>    Action: f347-01 is assigned to the developer.
>
> Proposals:
> - F347: the Projects page's script in projects.js, one afterSwap listener (plan)

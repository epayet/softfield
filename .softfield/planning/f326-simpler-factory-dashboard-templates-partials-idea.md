# F326: Idea plate: test "still plantable" once, not twice

The planning thread behind F326's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 16:21

> Simpler: factory_dashboard/templates/_partials/idea.html repeats its "still plantable" condition as `plantable` and as the if/elif/else below it; draw the tag's "your words" from inside one branch and drop the extra set (about 2 lines, and one condition to keep in step). From F302's review...

## The lead, 2026-12-01 17:44

> I'm proposing one small developer ticket, and a slightly different fix from the one in your note, so "your words" stays where it shows today.
>
> 1. **Keep `plantable` and drop the second copy instead**: In Jinja, a branch lower down can't put text into the tag above it. To draw "your words" from inside a branch, it would have to leave the tag line and sit lower on the plate. That changes the look F302, On factory suggestions I can plant, was built and approved with, and it would need a mock-up. A better fix: keep the `set`, and make the if/elif/else read it: `if plantable` (the box and the buttons), `elif` on its way, `else` the planted link. The condition is still written once and the plate looks the same. It saves no lines, but the condition you'd have to keep in step is gone.
>    Action: Ticket f326-01-one-plantable-condition, D1 in the card doc.
> 2. **No mock-up and no new test**: Nothing on screen changes. The existing tests already cover every state of the plate (planted, on its way, refused, still plantable). They must pass unchanged. Since no test file changes, the gate that wants new tests to fail on main has nothing to check, so a developer can finish the ticket.
>    Action: D2 in the card doc.
> 3. **A developer does it, wherever you put it on the board**: One file, about a minute of work, an easy first ticket for the local model. Two other ready tickets change the same partial: F321's "Plant and build" button and F59's (Periodic review of the factory) report ideas. The runner does one ticket at a time, so they don't clash, and the board order can stay as you like it.
>    Action: Nothing.
>
> Proposals:
> - F326: one plantable condition in the idea plate (plan)

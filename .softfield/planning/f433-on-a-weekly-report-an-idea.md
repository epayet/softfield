# F433: A weekly report's plates show the same edges as a review's

The planning thread behind F433's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:03

> On a weekly report, an idea's plate doesn't show its dashed "on its way" edge or its fast lane edge, because .report-read .idea in factory_dashboard/static/dashboard.css draws its own borders over them: drop those border lines so a report's plates look like a review's. From F380's review.

## The lead, 2026-12-25 09:08

> The cause is what the note says, and the fix is one small developer ticket.
>
> 1. **The report's own borders hide the edges**: Confirmed in the stylesheet: the report's rule for plates comes after the shared "on its way" and fast lane rules and weighs the same, so its borders win. A test covers the on-its-way plate on a report, but it only checks the plate's class, not what the browser draws. The new tests read the drawn edge.
>    Action: One developer ticket, difficulty 1: f433-01.
> 2. **Left edges on a report change colour too**: The same rule paints every report plate's left edge yellow, whatever its area. With it gone, an idea shows its area's colour and a memory line shows the memory colour, as on a review. Yellow on a plate then only means it is on its way or in the fast lane. The In short bullets keep their yellow edge, since they aren't idea plates.
>    Action: In the same ticket.
> 3. **Slightly more than the border lines goes**: The rule also repeats the plate's background and sets a padding a few pixels tighter than a review's, and the rule under it for the quoted words changes nothing. I'd drop those too, so the report only sets the plate's width and the gap below it.
>    Action: In the same ticket.
> 4. **No mock-up**: This brings back a look the plates were already meant to have, and you can see it on any review's ideas today. Say so if you want a picture anyway.
>    Action: Nothing.
>
> Proposals:
> - A weekly report's plates show the same edges as a review's (plan)

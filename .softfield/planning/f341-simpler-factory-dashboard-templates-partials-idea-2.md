# F341: Idea plate: draw the lead's line under your words once, not in two branches

The planning thread behind F341's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-02 08:19

> Simpler: factory_dashboard/templates/_partials/idea.html draws the lead's line under "your words" the same way in its on-its-way and planted branches; move that `{% if idea.sent %}` block above the branch for both, saving about 3 lines. From F326's review.

## The lead, 2026-12-03 07:42

> I drafted one small developer ticket that removes the repeated line without changing anything on the page.
>
> 1. **Yes, but it can't go fully above the branches**: The on-its-way and planted branches open with the same three lines, so one copy will do. But it can't sit above the whole if/elif/else as it stands: the plantable branch draws its own lead line, with the hidden-while-not-editing mark and the "Put them back" button, after the box. So the shared copy goes right before `{% if plantable %}` with the guard `idea.sent and not plantable`. On a sent plate that's on its way or planted, it still lands right after your words and before "On its way" or the planted link. The page looks the same, and 6 lines become 3.
>    Action: Ticket f341-01-one-lead-line-for-sent-plates (developer, difficulty 1), written in the plan.
> 2. **No mock-up, no new test**: Nothing on screen changes. The test F327 added ("a plate planted with changed words shows them and the lead's") already covers planted, on-its-way and refused plates sent with your words. It must pass unchanged, the same way F326, Idea plate: test "still plantable" once, not twice, was checked.
>    Action: Nothing.
> 3. **Worth it, but only just**: This saves three lines in one template: about one 8-minute developer ticket, which takes its place at the end of the board. If you'd rather not spend a run on it, I'd fold it into the next ticket that touches this plate instead. The plate is next touched by F59, Periodic review of the factory (f59-04 uses it as it is).
>    Action: Approve the plan as it is; to fold it in instead, say so and I'll set the ticket aside.
>
> Proposals:
> - F341: one lead line for sent plates (plan)

# F466: Clean-ups from reviews: a merge's last steps, one merge search, table tests

The planning thread behind F466's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 22:21

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-27 22:24

> The plan has three tickets, one per clean-up, and none of them changes what a page shows. My three tickets pass pre-flight.
>
> 1. **A merged ticket is finished in one place**: Recording the ticket, rating it and deleting its branch move into the function that merges it. A developer's merge, a lead ticket's and an escalation that finished a developer's branch all go through it. An escalation that did the work directly on main keeps its own steps, because it has no branch to merge. One existing test replaces the rating step at its old place, so it is pointed at the new one; what it checks stays the same.
>    Action: Ticket f466-01, for the lead because the runner's code is protected.
> 2. **One search finds a card's merges**: The three places build the same search and differ only in whether they want the commits or their dates. One function takes that as an argument. Two other searches in the runner look similar but look for something else, so they stay. A new test checks that a ticket whose name only starts the same isn't picked up.
>    Action: Ticket f466-02, for the lead because the runner's code is protected.
> 3. **The Milestones tests read the table one way**: It is ten tests, not about eight: four read the order of the keys and six read one row. One helper cuts the table, and all ten use it. Every test stays and checks at least what it did before.
>    Action: Ticket f466-03, for a developer, tests only.
>
> Proposals:
> - Three clean-ups: a merge's last steps, one merge search, table tests (plan)

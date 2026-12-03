# F339: The dashboard shows the runner's stored plan and orders no ticket itself

The planning thread behind F339's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-02 08:19

> Simpler: once every factory has a stored plan, drop the pre-plan branch of `factory_dashboard/templates/_partials/queue.html` and the queue, queued_jobs, lane and next context `factory_dashboard/overview.py` builds for it, so the dashboard never orders tickets itself (about 80 lines). From F279's review.

## The lead, 2026-12-03 07:33

> I've drafted the plan as two tickets, and I'm challenging one part of the scope.
>
> 1. **You don't need to wait: every factory already has a stored plan**: The runner stores a plan at each pick and on a round where nothing runs (F279, The queue). This factory's latest is from 07:30 today. A factory only lacks one before its runner's first round. In that case the panel will show the same words the queue page already shows: "The runner hasn't worked out a plan yet: it does at its next pick." So the old branch can go now.
>    Action: Ticket f339-01 (a developer): delete the panel's old branch and everything the Overview builds only for it.
> 2. **Removing the panel's branch alone doesn't stop the dashboard ordering tickets**: The floor's crates (line.py) and a card page's ticket list (milestones.py) still call queries.run_order, the dashboard's own copy of the runner's order. Your aim, "the dashboard never orders tickets itself" (F279's first decision), becomes true only once those two read the stored plan too. The cost: after you approve a plan, its new tickets show at the end of the list until the runner's next round. Today those tickets also wait for that round before the runner queues them.
>    Action: Ticket f339-02 (the lead): the floor and the card page take their order and their "waits for" words from the plan, and queries.run_order is deleted. If you'd rather keep this card to the panel only, say so and I'll set f339-02 aside.
> 3. **Two things still used the old code, so they move to the plan**: The top bar's "Idle: nothing to do" and the check for whether everything is done both call queued_jobs. After this card they check whether the stored plan has a line for the project. That is reliable: the runner stores a fresh plan at the very moment it picks. All told, about 250 lines go, not 80, because the whole queued_jobs function goes too.
>    Action: Part of f339-01.
> 4. **Four set-aside bug tickets fix code this card deletes**: bug-23 (paused by you on queued jobs), bug-24 (a queued look shows its message), bug-42 (the count and Next in line agree) and bug-47 (tests of the planning row) all fix the old branch or queued_jobs. F279 already said bug-42 had nothing left to fix.
>    Action: f339-02 removes them. It is a lead ticket because those files sit in the factory's protected folder.
> 5. **No mock-up for this card**: While a plan is stored, and this factory always has one, every page looks the same as today: same rows, same crates, same order. The only new words are the queue page's own, and only for a factory with no plan yet. That is wording only.
>    Action: Nothing. Ask if you want a picture of the no-plan panel.
>
> Proposals:
> - F339: the dashboard shows the runner's stored plan and orders no ticket itself (plan)

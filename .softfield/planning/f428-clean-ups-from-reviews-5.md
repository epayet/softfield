# F428: Clean-ups: archived threads, the Milestones list and a repeated logo test

The planning thread behind F428's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 08:48

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-25 08:50

> All three clean-ups check out against the code, and each has its own small ticket. The three tickets pass pre-flight, and nothing changes on any page.
>
> 1. **Planning's archived threads are built once**: The note is right: each refresh of the Planning page builds the whole archived list twice, once for Archived and once for Set aside. One function will build it once and return both lists. Their items, order and words stay the same.
>    Action: Ticket f428-01-archived-lists-built-once, for a developer.
> 2. **The Milestones list reads its milestones once**: The note is right: the second read only adds the title, and its sort order has no effect because the list is sorted again afterwards. One read will replace both reads and the two copies made from the first.
>    Action: Ticket f428-02-milestones-read-once, for a developer.
> 3. **The repeated logo test goes**: The test that stays compares three logo colours to each theme's exact values. The one that goes only asks that at least one of them differs between the themes. The one thing no longer caught is someone giving both themes the same colours on purpose, which would be a choice of palette and not a logo bug.
>    Action: Ticket f428-03-drop-the-logo-themes-test, for a developer.
>
> Proposals:
> - Three clean-ups from reviews (plan)

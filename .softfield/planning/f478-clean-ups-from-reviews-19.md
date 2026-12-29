# F478: Clean-ups from reviews

The planning thread behind F478's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-29 10:29

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-29 13:00

> The three clean-ups are planned as three tickets, one per note. No page changes.
>
> 1. **The lead's reply is kept by one function**: The job that answers your messages and the job that sets a new project up each hold the same 17 lines, which report what a reply couldn't use, keep its session and store its message. One function replaces both. F459's review already fixed the line the setup job lacked, so this only removes the copy.
>    Action: A lead ticket, because the runner's code is protected. It adds a test for a planner reply with a part that couldn't be used, which nothing checks today.
> 2. **It waits for one ticket of F480**: F480, Planning: no guessed times, and the lead's replies are always read, has a ticket that changes the same lines: it asks the lead again when a reply is broken. Doing this clean-up first would mean writing those lines twice.
>    Action: The first ticket depends on that one, which is already near the front of the queue. The other two wait for nothing.
> 3. **The proposal page stops listing the kinds**: The six copies of "plan, mockup, replan" become one value the page is given, from the list the runner already has. A seventh list, on Reject, has the ADR too. The runner has that list as well, so it goes the same way.
>    Action: A developer ticket, with a test of all five kinds of proposal so that no button appears or disappears by mistake.
> 4. **The planning tests write one way**: I counted 37 places that open the database by hand: 24 write and 13 only read. The note names only the writes. Nine of the reads are in the star tests, which can use the connection every other test gets, so they are included. Four helpers that return what they read stay as they are.
>    Action: A developer ticket that changes only this test file, with every assertion kept word for word.
>
> Proposals:
> - F478 plan: three clean-ups, 3 tickets (plan)

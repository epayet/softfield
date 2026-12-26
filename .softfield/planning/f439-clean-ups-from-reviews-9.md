# F439: Clean-ups from reviews: Sign off button, the lead's messages, Agents filter

The planning thread behind F439's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:17

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-26 12:04

> The three clean-ups are planned as three tickets, and nothing you see changes. My three drafts pass pre-flight; `softfield check-tickets` still reports two older set-aside tickets of F9's, which this plan doesn't touch.
>
> 1. **The Sign off button is drawn once**: A card's planning page and its milestone page each draw the same button, its dashed "Signing off" shape and its status line. One shared piece will draw them, and each page keeps its own look. "Drop this round" looks alike in the code but sends another request, so it stays apart.
>    Action: A developer ticket, f439-01.
> 2. **The lead's jobs read their message in one place**: A planning job and a new project's setup job each look up the message they answer, yours or the runner's, with their own copy of the same lines. One function will do it for both. Two cases have no test today: a setup that answers the runner's message, and a message that is gone. The ticket adds tests for both.
>    Action: A lead ticket, f439-02, because the runner's code is protected.
> 3. **The Agents page builds its filter once**: Four functions on that page build the same project and milestone filter by hand. One helper will build it. The roles table and the ratings have no test with a milestone chosen, so the ticket adds one.
>    Action: A developer ticket, f439-03.
> 4. **Another card changes the same button**: F211, A plan must not get lost, has two waiting tickets that change the Sign off sections on both pages. The two cards don't conflict, and either can run first: the shared piece lets each page choose how the button looks, which F211 needs.
>    Action: Nothing to change in F211.
>
> Proposals:
> - Three clean-ups: Sign off button, the lead's messages, Agents filter (plan)

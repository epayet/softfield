# F473: Clean-ups from reviews: Memory buttons, look tests, time zone in tests

The planning thread behind F473's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-28 10:15

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-28 10:19

> Three small tickets, one per clean-up. All three pass the ticket check, and none waits for another.
>
> 1. **The Memory page's buttons will look slightly different**: The review called these rules a second button set, but they aren't an exact copy. With the shared set, Edit's outline goes from yellow to grey, Save gets the cut corner, Cancel's words are a little brighter, and a switched-off button is dashed and muted instead of faded. I recommend it: you asked for one button set in F81, Assess the current UI state, and no decision asked for a yellow Edit.
>    Action: A ticket removes the five rules and measures the three buttons on the page.
> 2. **No mock-up for the buttons**: The new look is the one every other page's buttons already have, so there is nothing new to draw. If you want to see it side by side first, ask here and I'll draw it.
>    Action: Nothing
> 3. **The look tests will check what is drawn**: 17 tests, not a dozen, only search the stylesheet's text for the plates, tags, meters and buttons. They go, and a few tests that open the page and measure it replace them, in both themes for the panels. Tests about the whole stylesheet stay, such as contrast and no raw colours.
>    Action: A ticket that changes only tests. It has each new test seen to fail once with its style overridden.
> 4. **The time zone is put back in one place**: The shared set-up already puts the machine's time zone back after every runner test, so the three tests can drop their own lines. What they check stays word for word.
>    Action: A ticket that changes only tests.
>
> Proposals:
> - F473 plan: 3 tickets (plan)

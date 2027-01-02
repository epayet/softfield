# F484: Clean-ups from reviews: text escaping, the ticket guide, runner-listed proposals

The planning thread behind F484's plan, oldest first, as it was when the owner approved it.

## The owner, 2027-01-02 09:35

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2027-01-02 09:46

> All three clean-ups are still needed, so I planned one small ticket for each. Nothing changes on any page, and I need nothing from you.
>
> 1. **Python's own escape, with one catch**: Python's function does one thing the hand-written one doesn't: it turns an apostrophe into six letters. The page compares the first 12 letters of a card's title to tell whether I already wrote its name after the number. A plain swap would make it leave out some names with an apostrophe near the start.
>    Action: A developer ticket makes the swap, compares the title's real letters, and adds a test with an apostrophe.
> 2. **The guide to writing tickets**: Both outdated parts go. What the M2 question had learned is already in the guide's lessons from M2, and the current numbers are in its rule of at most four things per ticket.
>    Action: A lead ticket that only removes lines, because the guide is a protected file.
> 3. **Proposals the runner lists for me**: A mock-up or a first ADR I forgot to list gets the same proposal, written out in two places. One function will build it for both. No test checks the sentence you read on it today, so the ticket adds that check.
>    Action: A lead ticket, because the runner's code is protected.
>
> Proposals:
> - Three clean-ups: text escaping, the ticket guide, runner-listed proposals (plan)

# F463: Clean-ups from reviews: page words, messages to the lead, a card's commit

The planning thread behind F463's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 10:13

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-27 11:49

> This plans the three clean-ups as two tickets, one for a developer and one for the lead. `softfield check-tickets` reports nothing on either; the two it does flag are older set-aside ones, f9-06 and f9-12.
>
> 1. **One way to read a page's words in the tests**: The lines this note is about have moved since that review. The duplicate function and 15 of the hand-written lines are now in the allowance meters' tests, and four are left in the Overview's. The ticket covers both files. Two lines in the meters' tests look alike but do something else, so they stay. Other test files have their own copy too; the note doesn't ask for them, so I left them out.
>    Action: A developer ticket that changes only tests.
> 2. **One function queues a message for the lead**: The note names three copies. I found a fourth: the message that asks the lead for a plan once an ADR is accepted. All four will go through one function, and each message keeps its words.
>    Action: A lead ticket, because the runner's code is protected.
> 3. **A planted card is committed like any other file**: The shared function does the same steps, including the undo when git refuses. No test checks a plant whose commit fails, so the ticket adds one: no file, no card on the board and no message may be left behind.
>    Action: In the same lead ticket as the messages, since both change the planting code.
>
> Proposals:
> - Clean-ups from reviews: page words, messages to the lead, a card's commit (plan)

# F444: Clean-ups from reviews: card page copies, review page buttons, taking a pause

The planning thread behind F444's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:40

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-26 12:31

> The three clean-ups are planned as three tickets, two for a developer and one for the lead, and all three pass the ticket check.
>
> 1. **The card's page: two pieces written once**: The list of stages and the three savings figures are the same in both places, so each becomes one shared piece. What is around them differs (a section on a card without a review, a fold on one with) and stays as it is. The project page has savings figures too, but with other words, so it isn't a copy.
>    Action: A developer ticket.
> 2. **The review page: one listener for the nine buttons**: One listener marks the box as on its way for all nine buttons. Refresh against main and Set aside also switch themselves off when pressed, so those two keep a short line for that. No test presses Accept ADR, Plant it or Reject today, so the ticket adds one that does.
>    Action: A developer ticket.
> 3. **Pause and Resume: taken in one place**: Your note is right: by the time the old code looks for a pause, the newer code has already taken it. The old code also runs during one kind of wait, when your share of Claude's 5-hour window holds the work, but nothing starts that wait any more. So Pause and Resume answer as they do today. One test checks the old behaviour and is rewritten.
>    Action: A lead ticket, since it changes the runner.
> 4. **Found on the way: code for a wait that no longer happens**: The runner still has code to hold work for your share of the 5-hour window and to end that wait when you pull the switch. No job is held that way since the rule changed (ADR 50, on Claude's reserves). It is more than this card asked for, so I left it out.
>    Action: To plant if you want it: "Simpler: nothing in the runner holds work for the owner's share of the 5-hour window any more (`claude_hold` in `runner/waits.py` never says so); remove the `five_hour` flag on held and parked jobs, and `_five_hour_switched`. From F444's plan."
>
> Proposals:
> - Clean-ups from reviews: card page copies, review page buttons, taking a pause (plan)

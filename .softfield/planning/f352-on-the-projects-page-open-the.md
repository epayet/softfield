# F352: Pressing Run on the Projects page opens the app's Logs box by itself

The planning thread behind F352's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 14:33

> On the Projects page, open the Logs box by itself when I press Run, so I see the build start without another tap. From F284's review.

## The lead, 2026-12-07 20:21

> I planned F352 as one developer ticket. Run opens the same Logs box a Logs press opens, so I didn't draw a mock-up.
>
> 1. **Run opens the Logs box at once**: Pressing Run on an app's row opens the Logs box under that row right away, as if you had pressed Logs too. The button reads "Logs ▾", the box loads its lines straight away and then every 5 s, and the build's lines show up as the app starts. Logs still closes the box. Run never closes a box that is already open, and Stop and Open don't open it.
>    Action: One developer ticket, f352-01-run-opens-the-logs. The Run button names its box, and the page's Logs script opens that box when Run is pressed (the card's D1 and D2).
> 2. **The build may take a few seconds to show**: When you press Run, the dashboard hasn't answered yet, so the box can first show the app's old lines. The build's lines come with the box's next refresh, about 5 to 10 seconds later. That is still without another tap. If the test shows the build arriving later than that, the ticket asks the box to load once more as soon as the row says it is starting (the card's D3).
>    Action: Nothing for you: it is built into the ticket's Done when.
> 3. **No mock-up for this card**: After a Run press the page looks exactly like it does today after a Logs press, which is the open box already drawn in F284's mock-up (.softfield/cards/f284-mockup/app-row.html). Nothing new appears on screen. Only the moment the box opens changes, so I drew no mock-up and wrote no Before and after list.
>    Action: Nothing, unless you want a picture: then I'll draw one.
>
> Proposals:
> - F352, Pressing Run opens the Logs box by itself (plan)

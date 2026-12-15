# F394: Needs you back at the top of the Overview, gone when nothing waits

The planning thread behind F394's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-14 23:22

> needs you should probably be at the top of overview again. i put it down when it had lots of useless stuff but now i assume only the important stuff shows up, so it should be at the top and hidden when there's nothing important for me to look at

## The lead, 2026-12-15 01:33

> I agree with moving Needs you back to the top, and the "hidden when empty" part already works. I've drafted it as one small developer ticket with a mock-up.
>
> 1. **Yes, back to the top: it only holds your work now**: F97 (Needs you steps aside) moved it to the bottom. Since then the reserve questions are gone and what stops the line has moved into Now. What's left is one count per project desk and anything that is on no desk (an ADR, a review that stopped). That is all yours to act on, so it belongs first. It stays a strip of plates, two rows on a phone, so Now still starts on the first screen. It also gets back its full yellow frame in place of F97's calm grey one, which was meant for a box at the bottom.
>    Action: Ticket f394-01, built by a developer: move the panel and its poller to the top, drop the calm style, update the panel-order test.
> 2. **"Hidden when nothing waits" is already true**: The panel is only drawn when a desk or an item has something in it. The one gap: at the top, the empty poller could leave a blank space above Now. The ticket removes it.
>    Action: Part of f394-01.
> 3. **Today it would never hide: travel-companion's 5 old sign-offs**: Right now the box holds 8 items: softfield 2, video-game-guide 1, and travel-companion 5. Those 5 are all sign-offs reviewed 5 to 12 days ago. They count as important by the rule, so the box will sit at the top on every visit until you sign them off or put them aside. I'd keep it that way: a reminder that's always there is what this card asks for. Hiding old sign-offs would only bring back the question of what counts as important.
>    Action: Nothing to build. Clear travel-companion's desk once and the box starts behaving the way you want.
> 4. **The mock-up**: Today next to Proposed, with tonight's real numbers. It also shows the page with nothing waiting: Now comes first, with no gap above it. A dashed line marks where a phone's first screen ends.
>    Action: Open .softfield/cards/f394-mockup/overview.html.
>
> Proposals:
> - Needs you back at the top of the Overview (plan)
> - Overview: Needs you on top (mockup)

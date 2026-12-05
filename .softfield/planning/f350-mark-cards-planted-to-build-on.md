# F350: Cards planted to build carry the hazard stripe on the board

The planning thread behind F350's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:45

> Mark cards planted to build on the board with the hazard stripe, so I can tell which tickets ran without me reading their plan. From F321's review.

## The lead, 2026-12-03 12:36

> I've drafted a mock-up, the card's decisions and one developer ticket for F350. The ticket passes the ticket check. I couldn't open the mock-up in a browser from here.
>
> 1. **The board already gives stripes two meanings**: On the board a bug's left edge is striped (red), and a fast-lane card has a small yellow-and-black striped square beside "fast lane". A third stripe in the same place would be read as one of those. So I put yours across the card's top, as a 6 px yellow band, and it always comes with the words "planted to build" beside the key. That matches the "Planted to build" plate on the card's thread. The legend under the field gets a third entry saying what it means.
>    Action: Built as drawn. A calmer version, the words alone with no band, is at the bottom of the mock-up if the band is too much.
> 2. **Which cards get it, and for how long**: A card is marked when its thread has the runner's line "Approved on its own: you planted it to build". Today that is F346, look sql --app finds the app's database from the app's own code, and F347, Projects page: its script in projects.js, one afterSwap listener (#99 and #100 in Planted). The mark stays while the card works, when it's ripe and after harvest, so you can still tell at sign-off. If you later approve a second plan on the same card by hand, the mark stays too: the first plan still ran without you. Bugs never get it.
>    Action: D1 in the card doc; one query in the board's code, which also finds threads already closed after their approval.
> 3. **One small ticket, for a developer**: It is a new field on the board's card, a tag and a few lines of style. It copies the "growing" tag, which already works this way in the same three files, and touches no protected file. That makes it a developer ticket: about 8 minutes of work.
>    Action: f350-01-planted-to-build-on-the-board, queued at the end of the board when you approve.
>
> Proposals:
> - Cards planted to build, on the board (mockup)
> - F350: planted to build, marked on the board (plan)

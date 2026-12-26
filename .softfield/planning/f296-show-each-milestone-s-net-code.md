# F296: Show each milestone's net code lines on its card in the…

The planning thread behind F296's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-25 07:18

> Show each milestone's net code lines on its card in the board and on the milestone page beside its cost, so I can see which milestones grew the code without opening the review. From F286's review.

## The lead, 2026-11-25 08:24

> I've drafted the plan for F296: a mock-up, the card's Decisions and four tickets. All four pass the ticket check. I suggest one change to how the numbers are kept (point 1).
>
> 1. **Keep two numbers per ticket instead of asking git each time**: The dashboard can't run git, and the board redraws every 10 seconds. Counting from git each time would mean one git call per merged ticket on every refresh, more than a thousand calls today. F286's review already noted the same cost in the report. So the runner keeps two numbers on each ticket when it merges it: code lines added and code lines removed. Older tickets get theirs once, at the next run's start. The report then reads those numbers too, and its git calls go. This changes F286's rule that nothing is stored (ADR 52 item 4 says "computed from git each time"). The lead's ticket adds one line to the ADR saying so.
>    Action: Ticket f296-01 (lead): the two columns, filling them, the report reading them, the ADR line.
> 2. **On the board: a small "Code" plate**: A harvested card shows "Code +79 lines" (F286, Reviews look for complexity and leave the code simpler). A planted card that already has merged tickets shows its net "so far": F290, Split runner/loop.py into one module per job kind, reads +447 so far. A card with nothing merged, and a bug card, show nothing. A calmer version, just words on the count line, is beside it in the mock-up in case the plate is too much.
>    Action: Ticket f296-04 (developer).
> 3. **On the milestone page: right after the cost, readable while folded**: The closed "What it cost" fold now reads "$5.12, of which the review $1.35 · code +79 lines". Inside the fold, a "Code lines" row gives "+92 −13, net +79" with a small to-scale bar of added against removed.
>    Action: Ticket f296-02 (developer), which also adds the one shared reader the other pages use.
> 4. **Also a column on the Milestones page**: You didn't ask for this one. I'm adding it because the board shows only the latest four harvested cards, and the Milestones table is where you can compare every milestone side by side, beside "Claude $". It's a one-point ticket that reads the same numbers. Say no and I'll drop it.
>    Action: Ticket f296-03 (developer).
> 5. **No colour for good or bad, and net only on the board**: Growing isn't a fault, and shrinking isn't always good: F290's split adds 447 lines just to move code into new files. So the numbers stay in plain ink, with a − sign when the code shrank. The board shows only the net. Added and removed appear only inside the milestone page's fold, because a big rewrite with a small net looks quiet on the net alone (F290: +6,170 −5,723).
>    Action: Nothing: it's in Decision D4.
>
> Proposals:
> - F296: net code lines on board cards, milestone pages and the Milestones table (plan)
> - F296 mock-up: each milestone's code lines, on the board, its page and the Milestones table (mockup)

## The lead, 2026-11-25 08:31

> Approved by the owner on 2026-11-25: approved plan/f296: queued f296-01-code-lines-kept-per-ticket, f296-02-code-lines-on-the-milestone-page, f296-03-code-lines-in-the-milestones-table, f296-04-code-plate-on-board-cards; F296 goes last on the board

## The owner, 2026-12-26 11:23

> The number of lines of code so far on the board is just noise really. More interesting in harvested but I only see a few and if I click more I get to a different page where I don't see any of that. Not sure that page is getting redesigned

## The lead, 2026-12-26 12:12

> You're right on both counts. I've drafted three small tickets and a new mock-up of the board and the Milestones page. I couldn't open the mock-up in a browser from here.
>
> 1. **Code lines leave the board, except on harvested cards**: Agreed: while a card is still growing, the number tells you nothing you can act on. I'd take it off ripe cards too, because the card's own page already shows it when you sign off. Harvested cards keep it.
>    Action: A one-point developer ticket removes the plate from planted and ripe cards, and "so far" with it.
> 2. **The numbers are on that page, but buried**: "258 more harvested" opens the Milestones page, which does have a Code lines column. But 206 milestones that aren't harvested come first, most with nothing merged. Code lines is also the ninth of ten columns, so on a phone you'd have to scroll sideways to reach it. The review checked that the column was there, not that you could find it from the board.
>    Action: Two developer tickets: harvested milestones come first, and Code lines sits right after the title.
> 3. **Is that page being redesigned? Only its look**: F440, Say it once on every page, and give the plain table pages the factory look, is approved but not started. On this page it adds the bold heading, short names like F261 and whole percents. It doesn't change the order or move Code lines, so it wouldn't have fixed this.
>    Action: The two page tickets here run after F440's ticket on the same page and build on it. F440 stays as you approved it.
>
> Proposals:
> - Code lines on harvested cards only, and a Milestones page that opens on them (mockup)
> - Code lines where they're useful: harvested cards, and a Milestones page that opens on them (plan)

# F464: A review says the lines added and removed, and links its commits on GitHub

The planning thread behind F464's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 10:14

> I want to be able to see lines added and removed when a milestone is done in the review and review summary form conversation, a bit like a pr would say. I also want a GitHub diff link if origin is there to see all the commits added by the milestone

## The lead, 2026-12-27 11:54

> I've planned both parts: a mock-up and three tickets, which pass the ticket check. I changed one thing you asked for, the single GitHub diff link (point 2), and I haven't seen the mock-up in a browser.
>
> 1. **Lines added and removed, in both places**: The review in the conversation gets a "Code" fold that reads "+257 −81 · 5 commits" while closed. Open, it lists each commit with its own lines. The card's page gets the same as a plate just above Sign off. The numbers are already kept for each merged ticket. Today they only show inside "What it cost", at the bottom of the card's page.
>    Action: Two developer tickets, drawn in the mock-up with F450, Approve a plan with a note, and F437, Claude takes developer tickets while its week has room to spare.
> 2. **One GitHub diff link would show other cards' work**: Cards are built side by side, so a milestone's commits aren't next to each other on main. From the first to the last commit of F437, Claude takes developer tickets while its week has room to spare, there are 21 commits and only 3 are its own. GitHub compares everything between two points, so the diff would mix them. I suggest a link on each commit instead: together they show all the milestone's work and nothing else.
>    Action: The plan has one link per commit. The choice is in the plan's points if you want the comparison too.
> 3. **The links usually come after you sign off, not before**: Your sign-off is what pushes a milestone to GitHub. While you read a review, its commits usually aren't there yet, and a link would open an error page. Until then each commit shows without a link, and a line says when the links come. They work sooner if another card's sign-off has already pushed main past them.
>    Action: I'd keep the push at sign-off, so GitHub only gets work you accepted. If you want to read the diff before signing off, plant this: "Show a commit's diff on the dashboard, so I can read a milestone's code before I sign it off."
> 4. **Related: the code lines on the board**: F296, Show each milestone's net code lines on its card in the board, made these counts, and two of its tickets still wait. They change the Milestones page only, so the two cards don't overlap. This one takes the code lines out of "What it cost" on a reviewed card, so they are said once.
>    Action: Nothing to do.
>
> Proposals:
> - The Code fold and the Code plate (mockup)
> - Lines and commits in the review: three tickets (plan)

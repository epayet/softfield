# F368: "Planted to build" on the card's page, the Milestones list and its thread

The planning thread behind F368's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-08 07:10

> Show "planted to build" on the card's own page header and in the Milestones list as well, so a planted-to-build card reads the same everywhere it appears. From F350's review.

## The lead, 2026-12-08 12:26

> I drew the mock-up and wrote two developer tickets. The card's own page, the Milestones list and its planning thread will all say "planted to build", from the same check the board uses.
>
> 1. **The card's own page gets the board's mark**: A card approved on its own gets the board's hazard stripe across the top of its page header, and the "planted to build" tag after its keys. F364, Plant buttons stay switched off until the box has words, is the example: it was approved on its own on 8 Dec. F360, Start it answers where it was pressed, was approved by hand and stays as it is. The page already knows whether a card was planted to build, so this is a change to the template and the CSS.
>    Action: Ticket f368-01, built from the mock-up.
> 2. **The Milestones list: the tag, but no stripe**: In the Milestones list, the same tag comes before the title on F364's row, and on F346's, F347's, F352's, F353's and F354's. A stripe across a table row would look like a divider between rows. A stripe down the left edge could be read as the bug's red striped edge, which F350 (Cards planted to build carry the hazard stripe on the board) was careful to avoid. So the list shows the words only.
>    Action: Ticket f368-02.
> 3. **The planning thread too, so the mark doesn't fade**: You asked for two places, and I'm adding a third. A card's thread shows the "Planted to build" plate only while the runner's approval is the last thing it said there. After any later line from the runner, the thread looks like any card you approved by hand. The tag beside the thread's stamp stays for good. The plate stays too: it says when the plan was approved and how many tickets were queued.
>    Action: Part of f368-02.
> 4. **One check decides it everywhere**: The board's check, the one that looks for the runner's line "Approved on its own: you planted it to build" on the card's thread, moves into one shared function. The board, the card's page, the list and the thread all use it. The pages can't disagree, and the check isn't copied.
>    Action: Part of f368-01; f368-02 builds on it.
> 5. **Mock-up and the pages the review photographs**: Today and Proposed of F364's page header, the top of the Milestones list and F364's thread header, with real titles and numbers. The review photographs F364's page, the Milestones list and F364's planning thread.
>    Action: Mock-up .softfield/cards/f368-mockup/planted-to-build-everywhere.html.
>
> Proposals:
> - "Planted to build" on the card's page, the Milestones list and the thread (mockup)
> - F368: "planted to build" wherever the card shows (plan)

# F455: Clean-ups from reviews: a card's doc read once, open comment boxes

The planning thread behind F455's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 10:12

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-27 11:46

> Two of the three clean-ups become a ticket each. The third is already a ready ticket on another card, so I left it out here.
>
> 1. **A card's file is read once**: A card's page reads the card's file three times today, and its thread reads it twice. One function will read it, and the note and "who suggested it" will both work from that text. The review's note only named the card's page; the thread repeats the same reading, so it is in the same ticket.
>    Action: A developer ticket that keeps the behaviour, with a new test on the card's outcome, note and suggester.
> 2. **One style rule shows an open comment box**: On a proposal's review page, the script sets the box's layout by hand in five places. The stylesheet will do it with one rule. A closed box stays closed, because the dashboard already has a rule that hides anything marked hidden.
>    Action: A developer ticket that keeps the behaviour, with a browser test that opens and closes the three kinds of box: comment, choice and note.
> 3. **The Ask the lead box is already planned on F432**: F432, Clean-ups from reviews: checkpoint shadow, Ask the lead box, Plant box tests, has the same clean-up from another review. Its ticket is ready and also adds two missing tests. A second ticket here would do the same work twice. The two cards share only this one line, so they stay separate.
>    Action: No ticket here: F432 builds it, and this card's doc says so.
>
> Proposals:
> - Clean-ups from reviews: a card's doc read once, open comment boxes (plan)

# F419: Clean-ups from reviews

The planning thread behind F419's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 09:07

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-24 12:07

> The three clean-ups are planned as three developer tickets. My tickets pass pre-flight; I changed no code and ran no tests.
>
> 1. **Three small tickets, one per note**: All three notes still match the code: five copies in the away panel's tests, four copies of the factory check, nine copies in the sheet tests. Together they save about 55 lines by the reviews' estimates. No page changes. The three tickets don't wait for each other.
>    Action: Tickets f419-01, f419-02 and f419-03, all for the developer.
> 2. **The check stays where the runner has it**: The runner already has this check as a function of its own (factorys_own), so the card page, the review sheet and the reports will call that one. The cost is that the reports page must import it inside a function, because the runner's file already imports the reports. That page already does this once. Moving the check somewhere neutral would avoid it, but changes protected files and needs a lead ticket for no other gain.
>    Action: Ticket f419-02 keeps the function in place and removes the three copies.
> 3. **F421's first note repeats this card's second**: F421, Clean-ups from reviews, also asks for one check for the factory's code. Its other two notes, the list of gates in the docs and the reader of project.toml, are not on this card, so I keep the two cards apart.
>    Action: Nothing to merge: f419-02 covers that note, and F421's plan should only take its other two. The repeat is written in this card's doc.
>
> Proposals:
> - Three clean-ups from reviews (plan)

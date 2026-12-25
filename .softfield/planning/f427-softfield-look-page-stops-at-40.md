# F427: softfield look page starts a long page from a heading or a position

The planning thread behind F427's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 10:58

> `softfield look page` stops at 40,000 characters, so a review can't read the lower half of the Memory page: let it start from a heading or a position. From F121's review.

## The lead, 2026-12-24 12:28

> The plan is one small lead ticket, drafted and passing its check.
>
> 1. **Reviews miss more than the lower half**: The Memory page is 246,232 characters as text today, and a look prints the first 40,000: about a sixth. It stops inside the third file, so no review has been able to read Softfield's own files or the project's on that page.
>    Action: Ticket f427-01, look page from.
> 2. **Both of your ways, in one option**: `softfield look page /memory --from "Known range"` starts at that heading, and `--from 40000` starts at that position. Words match the start of any line, not only true headings, because the file names on the Memory page aren't headings. When a page is cut, its last line gives the exact `--from` to go on with, so a job learns the option when it needs it and no prompt changes.
>    Action: Part of the same ticket.
> 3. **The 40,000 limit stays**: I'd keep the limit rather than raise it. Printing the whole Memory page would put roughly 60,000 tokens into a review that usually needs one section. The cost is that reading all of it takes seven looks.
>    Action: Nothing to change.
>
> Proposals:
> - softfield look page starts a long page from a heading or a position (plan)

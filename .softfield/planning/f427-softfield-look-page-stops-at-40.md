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

## The lead, 2026-12-25 09:35

> Approved by the owner on 2026-12-25: approved plan/f427: queued f427-01-look-page-from; F427 goes last on the board

## The lead, 2026-12-26 12:33

> Merged F452 here: Asked: let a review read one part of a long page, by naming a section in the address, such as /memory#part-project. F424's review never reached the README at the bottom of the Memory page, because a look stops at 40,000 characters.
> Answered: it is the same need as F427, whose option starts a look at given words or at a position.
> Still open: whether the look should also take a section named in the address (the part after #), which F427's plan doesn't cover.

## The owner, 2026-12-26 12:33

> From F452, merged here:
> Let a review read one part of a long page: `softfield look page` stops at 40,000 characters, so F424's review never reached the README at the bottom of the Memory page; let the address name a section, such as `/memory#part-project` (`runner/look.py`).

## The lead, 2026-12-26 16:06

> I've added the section in the address to F427's one waiting ticket, and it passes its check; the points are below.
>
> 1. **Yes, the address can name a section**: I'd add it to the ticket that is already queued. Today `softfield look page /memory#part-project` ignores the part after # without a word and prints the page from its top, so a review can believe it read a section it never saw. With the change it starts at that section. A section that isn't on the page is refused in one line.
>    Action: Change the waiting ticket to take a section too.
> 2. **For the README, words are the shorter way**: A section starts at its top and goes on until the 40,000-character cut; it doesn't jump to the last file in it. The README is the last file of the project's part, so `softfield look page /memory --from "For people"` lands right on it. That was already in the approved plan. The two also work together: with a section in the address, the words are looked for from that section on.
>    Action: Nothing more: both are in the same ticket.
> 3. **The ticket is waiting in the queue and could start first**: It is 23rd in the queue, so it may start while you read this. If it does, it builds the plan without the section, and the section would need a second ticket. To hold it, move F427, softfield look page starts a long page from a heading or a position, down the board or set its ticket aside.
>    Action: Hold the ticket only if you want time to think.
>
> Proposals:
> - A look can also start at a section named in the address (replan)

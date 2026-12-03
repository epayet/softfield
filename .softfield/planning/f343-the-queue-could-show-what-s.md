# F343: The queue lights the row being worked on right now

The planning thread behind F343's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 00:04

> the queue could show what's being worked on right now. atm if something is being worked on, it shows that ticket first in queue. its place is fine, a small indicator to say that it's being worked on right now would help

## The lead, 2026-12-03 07:51

> I've drafted a plan for F343: a mock-up, the card's decisions and two developer tickets, which pass pre-flight. Nothing is queued until you approve.
>
> 1. **Why the running ticket sits first with nothing saying so**: The queue draws the list the runner saved when it last picked a ticket. It saves that list just before the job starts, so the job it chose stays row 1 for as long as it runs. The queue never checks what is actually running, though the top bar and the board both do. At 07:47 today row 1 was this very job, the lead answering you on F343, and it read "a job · your message on F343".
>    Action: The fix reads the running jobs each time the page draws, as the board does, and lights the matching row where it already is.
> 2. **What the mark looks like**: The row keeps its place and number. It gets a small filled tag before its name, "Working now · 4 min", with a lamp that pulses gently. Its edge gets thicker and it gets a faint wash, both in the colour of who works on it: orange for the lead, blue for a developer, like the top bar's dot and the lit card on the board. A developer's ticket also says its attempt ("attempt 1 of 3"). When the runner is waiting for Claude's limit, the tag is hollow and unlit and says "Waits for Claude until 14:00". The mock-up also shows a calmer version with the tag alone, if the edge and wash are too much.
>    Action: Mock-up: .softfield/cards/f343-mockup/working-now-row.html. It shows today's page beside the proposed one, using today's real rows.
> 3. **The Overview's Next in line too**: You asked about the queue page. The Overview's Next in line panel is built from the same list and has the same problem: the running job sits there as row 1, unmarked. Marking it there too is a few lines on top of the queue page's work, and it means the two views never disagree about what runs.
>    Action: Ticket 02, a small developer ticket after 01. If you only want the queue page, set it aside.
> 4. **The mark goes when the job ends, a minute before the row does**: The mark comes from the running jobs, not from the saved list. So the queue's 30-second refresh turns it off once the job ends. The row itself stays in place until the runner's next pick saves a new list, usually about a minute later, after the merge. For that minute, row 1 is a finished ticket with no tag. A tag that only disappeared with the next list would claim work that isn't happening, so I kept it honest.
>    Action: Nothing to do, unless you want that minute to say something like "just finished".
> 5. **Who builds it**: Both tickets go to developers. They are small, not protected, and follow an existing example: the board's lit card from F209 (the board lights the card at work). They reuse its colours and data type, so no new colour or type is added.
>    Action: 01: the queue page (difficulty 4). 02: Next in line (difficulty 2).
>
> Proposals:
> - F343: the queue lights the row being worked on right now (plan)
> - F343 mock-up: the row at work in the queue (mockup)

# F415: Run this now: a row of the queue goes next, once, ahead of the job in hand

The planning thread behind F415's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-23 08:04

> On any row of the Queue page that can go, give me a "Run this now" button that skips the job in hand and starts that row next, once, without changing the board's order. From F381's review.

## The lead, 2026-12-23 08:08

> Here's a plan for Run this now: two tickets and a mock-up. My two tickets pass pre-flight. I couldn't open the mock-up in a browser.
>
> 1. **What the button does**: You open a row that can go and press Run this now. Within about a minute the job in hand stops as Skip stops it: its work is kept and no attempt is lost. Your row is the next job to start, even if it belongs to the other project. When it ends, the line goes on in the board's order and the stopped job is back at its own place.
>    Action: Tickets f415-01 (the runner) and f415-02 (the page).
> 2. **The button is inside the opened row, not on the closed one**: You asked for it on any row, and every row that can go has it, but one tap away. About 120 rows can go today, and one stray tap while scrolling on a phone would stop a job. Opened, the row names the job it would stop, next to the button.
>    Action: Look at the mock-up and press the button there. If you want it on closed rows too, say so and I'll redraw it.
> 3. **It goes before the fast lane and your planning replies**: ADR 35 puts the fast lane before everything. Your press goes ahead of it for one pick, because otherwise "now" could mean hours. The standing order doesn't change, so I wrote no ADR, as with Skip.
>    Action: Built in f415-01.
> 4. **What can still hold it**: The same three things that hold the fast lane: something the row waits for, Claude's real limit, and your pause. Claude's pace doesn't hold it, so a lead ticket that "goes when nothing else can" runs when you press. If the last stored plan says the row can't go, nothing is stopped.
>    Action: Built in f415-01.
> 5. **A milestone's review isn't stopped yet**: Skip can't stop a review today, so neither can this. While one runs, the button says your row goes when the review ends, and it does. F416, "Let me skip a milestone's review from Working now too", is the card that would lift this.
>    Action: Nothing here; F416 has its own thread.
> 6. **The cost of pressing it on a developer**: A stopped developer attempt keeps its changes and its number, but the local model starts a fresh conversation from them. Late in a long attempt, you lose the thinking it had done so far. A Claude job resumes its session.
>    Action: Nothing: this is how Skip works already, and the row names the job it would stop.
> 7. **Both tickets are the lead's**: The first changes how the runner picks its next job. The second is a page ticket like Skip's, where the local model spent 107 minutes on two failed attempts before Sonnet finished it in 7 minutes for $0.83.
>    Action: f415-01 at difficulty 6 (Opus, about $3.60 on recent averages) and f415-02 at 4 (Sonnet, about $0.60).
>
> Proposals:
> - Run this now on a Queue row (mockup)
> - Run this now: a row goes next, once (plan)

# Review: F231, Triage the set-aside bugs, and a Remove button for the ones not worth a run

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
The Seed column holds your 24 ideas and one bug, and every set-aside ticket's page has Remove beside Queue it.
It matches the plan, and the mock-up too once the review had repaired how Remove opens.

### 1. What changed
- The set-aside bugs you agreed to drop are gone from the board. Only bug-60 (stop a local attempt that repeats the same failing call) is left in Seed, because F195 (why the local model fails) decides it.
- A set-aside ticket's page has Remove. It asks once more, then says "Removing · on its way". At its next pick the runner deletes the ticket in a commit of its own, so git keeps it.
- On the board, a set-aside bug with a Remove or a Queue it waiting gets the dashed edge and says "removing" or "queuing · on its way".
- Matches the mock-up. The picture with Remove open is taken after this review: the card's list didn't ask for it.

### 2. How to test it yourself
The review's own fixes show once this version is live.
1. On your phone, open Tickets, then the "Set aside" fold at the bottom, and tap a ticket you no longer want. Ten old ones of finished cards are there, and the board never shows them.
2. Press Remove: neither button moves, and the question opens under them.
3. Press the second Remove: the page says "Removing · on its way" at once. After the runner's next pick, the ticket's page says "removed" and it has left the "Set aside" list.
4. Open the board: bug-60 is the only bug in Seed. If you queue or remove it one day, its card gets the dashed edge at once.

### 3. Done when, as of now
- **Met:** none of the tickets the plan listed for removal is in the Seed column. Four of the 48 (bug-23, bug-24, bug-42 and bug-47) had already gone with F339 in December.
- **Met:** the runner removes a set-aside ticket in one commit and marks it removed. It refuses a ready, blocked or done ticket, or an empty name, and changes nothing (tests).
- **Met:** the page asks "Remove bug-60? It leaves the board and won't run." before it sends anything, and with a Remove waiting it shows neither button (tests).
- **Met:** a ready, blocked or done ticket's page has no Remove (tests).
- **Met:** a set-aside bug's card on the board shows a waiting Remove or Queue it (tests; nobody has pressed either since this merged, so it hasn't happened on your own data yet).
- **Your check:** remove one set-aside ticket from your phone, and see that it says so at once and is gone after the runner's next pick.

### 5. Decisions made along the way
- **A Remove or a Queue it the dashboard never answers gives the buttons back.** The page said "on its way" for good, with nothing left to press. It now says "Didn't hear back from the factory: press again." *The review.*
- **A removal never discards an edit you haven't committed.** Remove seed and a rejected card put the file back as it was in git, over your edit. They now refuse and keep it, as the ticket's Remove does; all three share one function. *The review.*

### 6. What next
- **Factory:**
  - The same fault on the page's other panel, which this card didn't touch:
    > On a blocked ticket's page, a press the dashboard never answers still says "On its way" and hides Try again and Set aside: give them back with "press again", as a set-aside ticket's page does now (`factory_dashboard/templates/ticket.html`).
  - Older code in a file this card touched:
    > Simpler: `_cards` in `factory_dashboard/board.py` asks the database five times for my waiting requests, once per kind; read them all once and sort them by kind, about 20 lines less.
  - An idea that follows from this card:
    > In the Tickets page's "Set aside" fold, let me tick several tickets and remove or queue them in one press, so I can clear the old ones of finished cards without opening each page.

### 8. How the work went
- Four tickets, each right at its first attempt by the checks. Both faults of the Remove button got through because its browser test only asked whether the question was visible, not where it was drawn, and never let a press fail.

<!-- runner report -->
<!-- /runner report -->

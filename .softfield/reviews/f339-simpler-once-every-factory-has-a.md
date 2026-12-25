# Review: F339, The dashboard shows the runner's stored plan and orders no ticket itself

- **Status:** reviewed in one round on 2026-12-25; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
The Overview's Queue, the floor's crates and a card's ticket list now all show the order the runner stored.
It does what the plan says, after two fixes by this review; the card has no mock-up.

### 1. What changed
- The Overview, the floor, a card's page and the Queue page now give one order, because they all read the runner's stored plan.
- A crate or a card's ticket also says when it waits for something other than a ticket: your pause, Claude's reset, a sign-off.
- Before the runner's first plan, the Overview's Queue says "The runner hasn't worked out a plan yet: it does at its next pick."
- About 350 lines of dashboard code are gone, and about 1,200 lines of tests with them.

### 2. How to test it yourself
1. On the Overview, compare "Next in line" with the top of the Queue page ("The whole queue ›"): same rows, same numbers.
2. On the floor, tap the queue's first crates: they come in the Queue page's order. A faded one says what it waits for, but with 97 tickets able to go, none may be among those drawn.
3. Open F303's page from the board: its ready tickets come in the Queue page's order, and the waiting ones say "waits for …".

### 3. Done when, as of now
- **Met:** the Queue panel only shows the stored plan, or the Queue page's own words when there is none (read on the live Overview; the "none" case by tests).
- **Met:** the floor's crates and a card's ready tickets follow the plan, with its waits (F303's live page checked against the stored plan).
- **Met:** the dashboard's own copy of the order and what only it fed are deleted, with their tests; this review removed the last leftovers.
- **Met:** bug-23, bug-24, bug-42 and bug-47 are removed.
- **Your check:** the floor while Claude is over its pace. The week is at 1% now, so only tests show that lead crates stay solid then.

### 5. Decisions made along the way
- **A lead ticket past Claude's pace keeps a solid crate.** The plan says it "goes when nothing else can", so it isn't stuck. Its card's page still shows those words. *The review.*
- **The floor's legend now says "waits for a ticket, for Claude or for you".** It named only tickets, which is no longer the whole story. *The review.*
- **A replay orders its crates by ticket number.** The stored plan only knows the present. *The lead, on f339-02.*
- **An idea you just planted no longer shows in the Overview's Queue.** The runner's plan holds none; it still shows on your desk and on the Queue page. *The lead, on f339-01.*

### 6. What next
- **Factory:**
  > In the runner's plan, list waiting tickets in the order they will go (`_dispatch_tickets` in `runner/loop.py`): today F303's page shows a ticket above the one it waits for.
  > When a ticket waits behind an escalated or blocked one, the runner's plan names that ticket instead of only saying "paused" (`_dispatch_tickets` in `runner/loop.py`), so the floor and the Queue page say what is stuck.
  > When an escalation leaves something over, the runner turns it into a ticket or a suggestion on my desk, instead of a line in the session report that nobody reads.
  > Simpler: replace `queue` and `Queued` in `factory_dashboard/overview.py` with a count of ready tickets: since F339 only "N tickets waiting and the runner is idle" reads them, so the dashboard still sorts a list nobody sees; about 80 lines less, plus their tests.

### 8. How the work went
- The first ticket failed three times on the local model. It had to delete about 1,500 lines of tests, over the size limit for one ticket, so the last try kept tests of deleted code. The developers' notes now say to finish the deletion and report the size.
- The escalation that finished it noted the leftover styles in its session report, but no ticket came of it. They waited 17 days for this review.
- Both tickets' tests used short, tidy waits. None used the runner's words for a lead ticket past the pace, which is how the faded crates got through; a test now does.

### 9. What clogged the factory line
- About 3 h 45 min of local model time went on f339-01's three failed attempts. A planner that sizes deletions before handing them over would have avoided them.

<!-- runner report -->
<!-- /runner report -->

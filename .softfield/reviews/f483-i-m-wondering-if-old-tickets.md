# Review: F483, An old ticket is checked against today's code by the job that builds it

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
A lead ticket that waited 14 days or more now starts with a note telling its job to check it against today's code first.
It matches the plan; there was no mock-up, and no page changes.

### 1. What changed
- The note gives the day the ticket was queued, its age, and a command that lists what changed in its files since.
- It tells the job to correct a detail that moved and build, adding a line to the card's doc. The job stops only when the goal is met or gone, or a later decision of yours goes against it.
- Younger tickets, and every developer ticket, start exactly as before.

### 2. How to test it yourself
1. Wait for an old lead ticket to run. A likely early one is bug-57, A developer ticket keeps to one page: queued on 10 November, it was row 14 of the queue at the review.
2. Open its job from Jobs. The page's Log line names a file on the computer: open it and search for "This ticket was queued on". The day and the number of days should be right.
3. If the job corrected something in a card's ticket, open that card: its doc has one line saying what. If it stopped, its reason on Needs you should be one of the three: already done, gone, or a later decision of yours.

### 3. Done when, as of now
- **Met:** a lead ticket queued 14 days ago or more starts with a note giving the day it was queued and how to see what changed in its files since (tests; the day lookup and the command also tried on F10's first ticket, queued on 6 October).
- **Met:** the note says when to correct and build, and when to stop.
- **Met:** a younger ticket, or one whose day git can't tell, starts as it did before (tests).
- **Your check:** a real old ticket's job does what the note asks. None has run since the change.

### 5. Decisions made along the way
- **The list of changes is one line per change.** The first version printed each change in full: 200 KB for F10's first ticket, of which a job sees only the start. The job can still open any change it needs. *The review.*
- **Moving the whole tasks folder doesn't count as queueing.** By the plan's wording, the 12 lead tickets still waiting since before the move of 2 November would have looked up to 27 days younger, and the changes in between would have been missed. *The review.*

### 6. What next
- **Factory:**
  - An idea that follows from this card:
    > On the Queue, mark a lead ticket that has waited 14 days or more with its age, in words, so I can see which ones will be checked against today's code before they are built.
  - Older code in a file this card touched:
    > Simpler: in `tests/runner/test_lead_job.py`, five tests find a job's logs folder with a copy of the line that `_logs_of`, at the top of the same file, already holds; call it, no fewer lines but one place to change.

### 7. Left for later
- Whether the note prevents stops isn't known yet. The plan counted 6 blocked out of 99 old lead tickets; the same count after a few dozen more will tell.

### 8. How the work went
- One lead ticket by Sonnet, right the first time for what it was asked. Both real faults showed only when the note's lookup and command were run on a ticket that is really waiting; the tests' small repo has neither a long history nor a moved folder.

<!-- runner report -->
<!-- /runner report -->

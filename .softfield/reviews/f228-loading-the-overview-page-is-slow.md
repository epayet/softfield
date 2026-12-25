# Review: F228 The Overview and Milestones pages draw in about a second, softfield's too

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- Softfield's Overview now answers in about 0.45 s. It took 6.6 s in November, of which about 0.8 s was the measuring command starting up.
- Softfield's Milestones page answers in about 0.9 s. It took 24 s, measured the same way as the Overview.
- The refresh an open Overview runs every 5 s answers in about 0.45 s, against 1.9 s with start-up, so an open tab keeps the dashboard less busy.
- Nothing should look different: the same cards, counts, charts and dollars.

### 2. How to test it yourself
1. Open the Overview with softfield picked, on the laptop and on the phone: it appears in about a second.
2. Open the Board, then "All milestones and their trends" at the bottom: the Milestones page appears in about a second, with its table and four charts.
3. Pick another project on the Overview: it is about as fast as softfield's.
4. Leave the Overview open while a job runs: Now and Needs you keep refreshing.

### 3. Done when, as of now
- **Met:** f228-01, f228-02 and f228-03 are merged, and f228-04, the checkpoint's fix, which this review reversed (see 5).
- **Met:** the card's "Measured after" has all seven pages again, on the live database. The review added four newer readings, taken with the new indexes live.
- **Met:** the numbers are the same as before, once this review's fix is live. Every merged lead ticket counted today has a lead job recorded, so f228-04's change makes no difference to today's figures.
- **Your check:** both pages feel quick on your own devices. The times above are the dashboard's answer only, without the network or the drawing.

### 5. Decisions made along the way
- **A lead ticket with no recorded lead job is left out of the lead's cost per line, as before F228.** f228-04 had counted its lines as if they were free, which makes the lead look cheaper and your savings smaller. The other option was to keep f228-04's rule. *The review.*
- **Milestones reads the list of milestones once.** The card wanted this only if the page stayed over a second, and it is just under. The work grew with the square of the number of milestones, and the fix was a few lines, so it is done now. Its own gain isn't timed. *The review.*

### 6. What next
- **Factory:**
  > When a checkpoint says a merge changed a number or a behaviour, make it quote the old lines that did it the other way and the ticket's line about it before a fix ticket is written: F228's checkpoint got this backwards, and the needless fix took 87 minutes of the local model and put a wrong rule in the savings.
  > Let the lead's direction close a checkpoint's fix ticket as "not a real problem", with its reason, instead of only helping the developer finish it: on F228 the direction was the last chance to stop a wrong fix.
  > Simpler: in factory_dashboard/milestones.py, milestone_rows reads the project's milestones twice (milestone_meta, then no_data) and copies the first into two dictionaries; read them once and use the rows, about 20 lines less.

### 8. How the work went
- The checkpoint's one should-fix finding was wrong, and three later steps trusted it: the lead's direction, the developer and the next checkpoint. The code from before was in the same diff and said the opposite. The first two lines under "What next" are the fix.
- The wrong rule came with two new tests that agreed with it, so every check was green. The review replaced them with one test of the right rule, and one that each milestone's trend equals its own results and savings.

### 9. What clogged the factory line
- Seven failed attempts by the local model on three tickets, about 4.5 hours; two of them, about an hour, were on the needless f228-04.
- f228-01 and f228-02 waited from 6 to 9 November for the lead's direction, held by Claude's limit.
- f228-03, a 5-minute ticket, waited from 10 November to 24 December for its turn, and Milestones stayed slow without its indexes. A card that slows you every day can go in the fast lane.

<!-- runner report -->
<!-- /runner report -->

# F341: Idea plate: draw the lead's line under your words once, not in two branches

- **Status:** done, signed off by the owner on 2026-12-05.

> **Status:** review round 1 done, one nit fixed by the review; ready for sign-off.

### 1. What changed
- Nothing you'll see: idea plates sent with your own words still show "The lead wrote: …" under them, on its way, planted or refused.
- The plate's template draws that line in one place instead of two; 3 lines shorter.

### 2. How to test it yourself
1. On your phone, open Planning → F302's thread: both planted plates read as before, with "Planted · open its thread".
2. Plant a review idea after "Edit first" with your own words: while it's on its way, and once planted, the plate shows your words, then the lead's line once, then the status.

### 3. Done when, as of now
- **Met:** one `lead-words` line for sent plates, before the if/elif/else, none in the on-its-way or planted branches (D1).
- **Met:** nothing on screen changes (D2): F327's plate tests pass unchanged, and now also check the lead's line shows exactly once. The live database has no sent plate on a page the dashboard still serves, so the tests carry this.

### 5. Decisions made along the way
- **One assertion added to F327's test after all.** D2 planned no test change, but nothing checked the line appears only once, which is what this card was about. *The review.*

### 6. What next
- **Factory:**
  > Simpler: factory_dashboard/templates/_partials/idea.html carries three long inline scripts (the Plant buttons' config-request, Edit first and Put them back); move them into one small static idea.js with named functions, so the template drops about 6 dense lines and the behaviour gets one place to read.

### 8. How the work went
- Third one-template "Simpler:" card on this plate in a row: one local attempt, 6.6 minutes, no checkpoint needed. The card's D1 spelled out the guard, which is why it went through first time.

<!-- runner report -->
<!-- /runner report -->

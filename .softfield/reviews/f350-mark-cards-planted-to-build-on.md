# F350: Cards planted to build carry the hazard stripe on the board

- **Status:** done, signed off by the owner on 2026-12-08.

> **Status:** review round 1 done, no findings to fix; ready for sign-off.

### 1. What changed
- On the board, a card whose plan was approved without you (planted to build) has a yellow hazard stripe across its top and says "planted to build" next to its key. The mark stays in every stage: planted, at work, ripe and harvested.
- The legend under the field has a third swatch: "planted to build (striped top: its plan was approved without you)". Cards you approved yourself look as they did before.
- Matches the mock-up.

### 2. How to test it yourself
1. On your phone, open the Board on softfield. In Planted, F346, F352, F353, F354 and F364 say "planted to build" under a striped top. F339 and F298 don't.
2. In Ripe, F347 carries the same mark next to F340, which has none.
3. Wait until one of the marked cards is at work: its "Working now" line sits just under the stripe, and the stripe is not drawn over it.
4. Scroll to the legend under the field and read the third swatch.

### 3. Done when, as of now
- **Met:** F346 and F347 show the stripe and "planted to build" on the live board; F339 and F298 don't.
- **Met:** the mark stays at work, ripe and harvested, and when a later plan on the same card is approved by hand. The tests cover at work, harvested and an archived thread followed by later lines; the live board shows ripe (F347).
- **Met:** the legend has "planted to build (striped top: its plan was approved without you)".

### 6. What next
- **Factory:**
  > When a local attempt writes under about 1 token a second (f350-01 wrote 503 tokens in 20 minutes on 5 Dec, against about 15 a second today), stop it early, record "model slow" with the speed, and hold the developer tickets until the speed is back, instead of spending three attempts and an escalation on a ticket that was fine.
  > Show "planted to build" on the card's own page header and in the Milestones list as well, so a planted-to-build card reads the same everywhere it appears.

### 8. How the work went
- None of the three local attempts made an edit, but the cause was the model's speed that afternoon (about 0.4 tokens a second), not the ticket. The escalation's note said "slow model" without reading the speed. In line with the owner's "find out why" rule, a factory suggestion above proposes measuring it and stopping early.

### 9. What clogged the factory line
- f350-01's three local attempts took 20 minutes each on 5 Dec and wrote almost nothing: one hour lost to a slow model. The fix is the early stop proposed under 6.
- Claude's limit then held the escalation from 5 Dec 16:05 until 8 Dec 01:52, about 58 hours.

<!-- runner report -->
<!-- /runner report -->

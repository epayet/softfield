# Review: F296, Show each milestone's net code lines on its card in the board

- **Status:** review round 1 done on 2026-12-26; three findings, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
Every milestone with merged tickets now says how much code it added or removed: on its board card, on its page and in the Milestones table.
It matches the plan and the mock-up.

### 1. What changed
- On the board, a card with merged tickets has a small "Code" plate, like "+79 lines". Until the card is ripe it adds "so far".
- On a reviewed card's page, the closed "What it cost" line ends with "code +79 lines". Opened, it shows lines added, lines removed, the net, and a bar to scale.
- The Milestones table has a "Code lines" column. Older milestones are filled in too, and "–" means nothing was counted.
- Tests, docs and Markdown are left out, and no colour says good or bad. Matches the mock-up.

### 2. How to test it yourself
1. Open the board on your phone. F215, in Planted, says "Code −3 lines so far"; F204, in Ripe, says "Code +1,254 lines".
2. Open F286's page. Under "Behind it", "What it cost" ends with "code +79 lines".
3. Tap "What it cost": the "Code lines" row reads "+91 −12, net +79", with its bar.
4. Open F86, which has no review yet: "Code lines" is under Results.
5. From the bottom of the board, open "All milestones and their trends" and find the "Code lines" column.

### 3. Done when, as of now
- **Met:** ripe and harvested cards show the plate, and a planted card with merged tickets shows its net "so far". F286 itself is no longer among the four harvested cards the board shows, so its plate was checked on others.
- **Met:** F286's "What it cost" line ends with "code +79 lines". Two figures differ from the plan's example: the cost reads $4.12, not $5.12, and the lines read +91 −12, not +92 −13. Git gives +91 −12 for its two commits, so the plan's count was one off on each side; this milestone didn't touch how the cost is added up.
- **Met:** the Milestones table has the "Code lines" column.
- **Met:** `softfield report` reads the stored counts and runs no git. The numbers are counted the same way; only the thousands comma is new.

### 5. Decisions made along the way
- **A card with no review yet shows its code lines too, under Results on its page.** The plan put them only in "What it cost", which exists only after a review, so 17 cards had a plate on the board and nothing on their page. *The review.*
- **The review's numbers write thousands with a comma ("+1,254"), as the pages do.** Both now use the same code for the sum and the sign. *The review.*
- **A ripe card's plate doesn't say "so far".** The mock-up's note kept it until harvest, but a ripe card's tickets are all merged. *The lead, in the plan of f296-04.*

### 6. What next
- **Factory:**
  - A feature idea:
    > On the Milestones page, add a chart of net code lines per milestone with the running total, next to the other trends, so I can see whether Softfield keeps growing or is getting simpler over time.
  - A clean-up:
    > Simpler: factory_dashboard/templates/milestone.html draws the savings figures, the tickets table and the runs list twice, once for a card with a review and once without; draw each from one shared macro, as its Code lines row now is, which saves about 20 lines.

### 7. Left for later
- The test that keeps the "Code lines" bold off other pages reads the stylesheet's text, not the drawn page. It is enough for a font weight, so nothing is planned.
- 40 finished Softfield tickets have no commit on record, so their lines aren't counted.

### 8. How the work went
- All four tickets passed at the first attempt, in about 21 minutes of work.
- The checkpoint caught the bold text leaking onto other pages while the last ticket was still waiting, and added the fix to that ticket. No extra ticket was needed.
- The plan named the page's line but not the cards that don't have that line yet, and neither the ticket nor the checkpoint noticed.

### 9. What clogged the factory line
- Over 10 minutes of this review went on the test suite: its instructions give a command that runs one test at a time, and it hit the time limit. On the project's 16 workers the same suite took 2 minutes. bug-06, #24 in Planted, is the card for this: the fix is to put the workers in that command.

<!-- runner report -->
<!-- /runner report -->

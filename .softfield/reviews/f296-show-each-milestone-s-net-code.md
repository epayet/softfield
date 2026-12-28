# Review: F296, Show each milestone's net code lines on its card in the board

- **Status:** second sign-off round, reviewed on 2026-12-28; six findings, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
Only harvested cards show their code lines on the board, and "more harvested" now opens a page that starts with the harvested cards and their code lines.
It matches the plan and the mock-up.

### This round
You said the code lines on the board are noise, that they matter more in Harvested, and that clicking for more led to a page without them.

- **The board:** the "Code" plate is gone from Planted and Ripe, and "so far" with it. To test: open the board; only the cards in Harvested have the plate. Tickets: f296-05, and f296-08 for its tests.
- **Where "more harvested" leads:** the Milestones page now opens on the 30 latest harvested cards, with a link to all of them. Every other card is in a closed fold under them, and the charts follow. To test: tap "276 more harvested" at the end of Harvested. Ticket: f296-06.
- **On a phone:** code lines and Claude's cost come right after the title, with no scrolling sideways. The other numbers are hidden there, and each card's own page has them. To test: open that page on your phone. Ticket: f296-07.
- **The redesign you weren't sure about:** yes, that page is part of it. F440 (Say it once on every page, and give the plain table pages the factory look) gave it its title plate, short card names and whole percents, and this round built on that.

### 1. What changed
- On the board, a harvested card has a small "Code" plate, like "+190 lines". No other card has one.
- The Milestones page opens on Harvested, the 30 latest first, with code lines beside the title. The cards not harvested are folded under it.
- A card's own page says its code lines: in its "Code" panel once it is reviewed, under Results before that. Older cards are filled in too, and "–" means nothing was counted.
- Tests, docs and Markdown are left out, and no colour says good or bad. Matches the mock-up; the after pictures were taken before this review gave the "Harvested" heading its striped plate, so they show it as plain text.

### 2. How to test it yourself
1. On your phone, open the board: no card in Planted or Ripe has a "Code" plate, and the four in Harvested do.
2. Tap "276 more harvested" under them. The first rows are the latest harvested cards, and you can read their code lines without scrolling sideways.
3. Tap "Show all 274 harvested" under the table, then open "Not harvested" below it.
4. Open the same page on a computer: every column is there.
5. Open F286's page: its "Code" panel reads "+91 −12, net +79 lines".

### 3. Done when, as of now
- **Met:** harvested cards on the board show the "Code" plate, and no planted or ripe card does. F286 is no longer among the four harvested cards the board shows, so the plate was checked on those four.
- **Met:** the board's "more harvested" link opens a page whose first rows are the latest harvested cards. A test measures it at a phone's width: code lines show and nothing scrolls sideways.
- **Your check:** the Milestones page reads well on your own phone.
- **Met, in another place:** F286's page says its code lines, "+91 −12, net +79", in its "Code" panel. They left the "What it cost" line when F464 (A review says the lines added and removed, and links its commits on GitHub) gave them that panel, as its plan says.
- **Met:** the Milestones table has a "Code lines" column.
- **Met:** the review's numbers have the same code lines and trends as before, read from the database without running git.

### 5. Decisions made along the way
- **The folded table has every column on a computer, not five.** The mock-up drew five and its note asked for all; the ticket followed the note. *The lead, in the plan of f296-07.*
- **On a phone, the folded table hides Claude's cost and keeps the status.** There isn't room for both, and most of those cards have cost nothing yet. *The lead, in the mock-up.*
- **With every harvested card on the page, the heading gives the total only.** It read "274 latest of 274". *The review.*
- **A card with no review yet shows its code lines under Results on its page.** The plan had put them only in a part that exists after a review. *The review, first round.*
- **The review's numbers write thousands with a comma ("+1,254"), as the pages do.** Both use the same code for the sum and the sign. *The review, first round.*

### 6. What next
- **Factory:**
  - A feature idea:
    > On the Milestones page, add a chart of net code lines per milestone with the running total, next to the other trends, so I can see whether Softfield keeps growing or is getting simpler over time.
  - For the checkpoints:
    > When Copilot or another stand-in does a checkpoint and calls a test weak, make it name the wrong code that test would let through, and drop the finding when it can't (`CHECKPOINT_STAND_IN` in `runner/prompts.py`): on F296 it called a strict test weak, and the fix ticket made another check unable to fail.
  - A clean-up:
    > Simpler: in `tests/factory_dashboard/test_milestones.py`, `test_milestones_groups_and_sorts_correctly`, `test_done_milestones_newest_first` and `test_not_started_ordered_by_priority` check an order that `test_harvested_then_a_closed_fold_then_the_charts` now checks whole; remove the three, about 65 lines less.

### 7. Left for later
- The board counts 280 harvested and the Milestones page 274, because the board also counts fixed bugs, which have no row on that page.
- The test that keeps the "Code lines" bold off other pages reads the stylesheet's text, not the drawn page. It is enough for a font weight, so nothing is planned.

### 8. How the work went
- A checkpoint by Copilot called a good test weak. The ticket it caused, f296-08, added nothing and left another check unable to fail; the next checkpoint caught that, and this review fixed it.
- The local model built the new page in one attempt, but its tests passed even with the fold open or the wrong number of rows. This review replaced eight of them with five that check exactly what is listed.
- The phone layout took three attempts: the local model stopped twice without finishing, then Sonnet did it in 5 minutes.

<!-- runner report -->
<!-- /runner report -->

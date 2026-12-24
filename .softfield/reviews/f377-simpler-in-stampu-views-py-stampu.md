# Review: F377, A review's Simpler: line plants on the board whose code it names

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 1 done, ready for your sign-off: the review fixed its three findings itself.

### 1. What changed
- A "Simpler:" idea on a review now always goes to that review's own project, whichever heading the lead wrote it under. A Stampu clean-up can no longer land on Softfield's board.
- It has already worked once: M49's review also put its line under Factory, and your press on 16 December planted it on travel-companion, as M51.
- The lead's instructions for a review now name the heading: Product for a project, Factory for Softfield itself.

### 2. How to test it yourself
1. Open M30's page on travel-companion and scroll to "What next". Idea 3 (the four "refused while Claude is out" branches) should say "product · for travel-companion".
2. If you still want that clean-up, press **Add to clean-ups**. After the runner's next pick, the line should be on travel-companion's "Clean-ups from reviews" card (M64), not on Softfield's board.
3. On the next travel-companion review with a "Simpler:" line, check that it sits under Product.

### 3. Done when, as of now
- **Met:** M30's review page offers its "Simpler: in `stampu/views.py`…" line for travel-companion again (read on the live page). The button now reads "Add to clean-ups" instead of "Plant", since F398.
- **Your check:** pressing it puts the line on travel-companion's board (step 2). M49's line took the same route and landed there.
- **Met:** the brief tells a project's review to write its "Simpler:" lines under Product, and Softfield's own to write them under Factory (test). No project review has run since the brief changed today.
- **Met:** the runner and dashboard tests, lint and types pass with the review's fixes.

### 5. Decisions made along the way
- **The lead's standing instructions and the workflow doc name the heading too.** The plan listed only the review's brief, but every review also reads the lead's instructions, which still left the heading open. *The review.*

### 6. What next
- **Factory:**
  > Simpler: in `tests/factory_dashboard/test_sheet.py`, nine tests write the same five lines to make a folder that holds the factory's code; move them into one `_factory_repo(tmp_path)` helper and save about 30 lines.
  > Simpler: `factory_dashboard/sheet.py`, `card.py` and `reports.py` each check by hand that a folder holds `runner/loop.py` and `factory_dashboard/app.py`, as `factorys_own` in `runner/planner_job.py` already does; call that one function and save about 12 lines.
  > When a card landed on the wrong project's board, let me move it to another project from its page, with my note and its thread, so I don't have to plant it again there.

### 8. How the work went
- Both tickets passed on their first attempt. The gap was the one F366's review found too: a rule changed in one instruction file and stayed as it was in two others. That rule is already in your memory, so nothing new to remember.

<!-- runner report -->
<!-- /runner report -->

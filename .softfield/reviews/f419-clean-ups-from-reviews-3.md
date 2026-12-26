# Review: F419, Clean-ups from reviews

- **Status:** reviewed in one round on 2026-12-26, waiting for the owner's sign-off.

## Sign-off sheet

### In short
Three repeats are gone and every page works as before: one check for the factory's code, and two long test files that say their set-up once.
It matches the plan, but saves 33 lines, not the 55 or so expected. There was no mock-up.

### 1. What changed
- Nothing you will notice: the card page, the review's ideas and the reports show the same things.
- Those three now ask the runner's own check (`factorys_own` in `runner/config.py`) whether a folder holds the factory's code, instead of three copies of it.
- In the tests, five away-panel tests share one reader of the card lines, and nine review-sheet tests share one maker of the factory's folder. They check the same words as before.
- 33 lines fewer in all: 11 from the dashboard's code, 22 from the tests.

### 2. How to test it yourself
1. Nothing needs a check on a device: the runner's and the dashboard's tests all pass, and the review read the pages live.
2. If you want to see it: open F437's card page. Its pictures still link to the Overview and Planning, and its ideas still say "for softfield". The Reports page still shows the lead's report for the week of 14 Dec.

### 3. Done when, as of now
- **Met:** the five away-panel tests read the card lines through one helper, as text, and check the same words.
- **Met:** only `factorys_own` checks for the factory's code; the card page, the review sheet and the reports call it.
- **Met:** the nine review-sheet tests make the factory's folder with `_factory_repo(tmp_path)`.
- **Met:** the lint, format and type checks pass, and so do all the runner's and dashboard's tests.

### 5. Decisions made along the way
- **The test that re-reads every waiting ticket now skips the one being built on its own branch.** F419's second ticket asked for a function to be deleted, and doing so made that test fail because the ticket still named it. Rewording the ticket would have fixed this one only. *The lead, on f419-02.*

### 6. What next
- **Factory:**
  - Older code in a file it touched:
    > Simpler: in `tests/factory_dashboard/test_overview.py`, `row_text` and `_words` are the same function, and about ten tests strip a page's tags by hand with the same line; keep `row_text` and call it everywhere, about 4 lines less and one way to read a page's words.

### 8. How the work went
- The one escalation came from the factory, not the developer: Qwen's code for f419-02 was right at the first attempt, but the ticket could not pass its own checks. The test now allows for it, so the next ticket that deletes a function won't stop there.
- The first ticket's helper returned HTML, so the five tests still copied a line. The checkpoint caught it, and f419-04 fixed it at the first attempt.

### 9. What clogged the factory line
- About 24 minutes and $1.20 of Claude on f419-02's failed attempts and its escalation, all from that ticket check. Fixed in the same ticket.

<!-- runner report -->
<!-- /runner report -->

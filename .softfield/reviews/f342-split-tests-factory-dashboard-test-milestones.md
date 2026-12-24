# Review: F342 Split the card page, thread and conftest tests by page, as F143 did

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- Nothing on screen: the card's page, the milestones list and the threads should look and work as before.
- The code behind them is now eight smaller files instead of two, each with its own test file, so a job reads only the part it changes.
- `test_milestones.py` went from 3,341 lines at planning to 674, `test_thread.py` from 3,342 at its largest to 1,173, and the shared `conftest.py` from 2,437 to 1,157.
- No test was lost or loosened: git shows the 250 test moves as moves, and all 5,437 runner and dashboard tests pass.

### 2. How to test it yourself
1. Open Milestones from the board or the menu: the list and its numbers show as before.
2. Open a finished card's page: the review, its ideas and its Behind it folds are there.
3. Open that card's thread, on the phone too: the steps, the messages and the review show as before.

### 3. Done when, as of now
- **Met:** the eight modules of the plan (D1) exist, each with its test file, and the code and tests were moved, not rewritten (D2).
- **Met:** the shared `conftest.py` keeps only what two or more test files use (D4).
- **Met:** the waiting tickets and the developer's examples point at the new files (D5), and the routing rule lists them (D6). No ticket could go back to the developer: the four left with the lead each have another reason, listed in the card's doc.
- **Not yet:** three files are over their target size, which is a target and not a condition (D7): `card.py` by about 10 lines, `test_card.py` (1,980 against 1,700) and `test_sheet.py` (1,748 against 1,700).
- **Not yet:** imports run one way (D3) except in `markup.py`, which still reaches up to the card's and the sheet's files (the first idea under 6).

### 5. Decisions made along the way
- **Four unused test helpers were deleted, not moved.** Nothing called them any more (`write_other`, `write_f1_run` and two for scores). *The lead, on f342-05.*
- **Reading a stored review sheet became one small function.** The card's page and the ideas each needed it, and the ideas no longer load the whole card to get it. *The lead, on f342-02.*
- **The review removed one unused function and two hidden imports.** Both came along with the move and had no reason left. *The review.*

### 6. What next
- **Factory:**
  > In factory_dashboard/markup.py, let _to_html take the idea and memory plates already drawn, so it stops importing card.py and sheet.py inside itself, and move the memory plate out of card.py to a module and test file of its own, which brings both card files under their target size.
  > When a lead ticket is blocked because it changed nothing, show the job's last message as the reason, on the desk, the ticket's page and the card's thread, instead of only "the lead ticket changed nothing".
  > Simpler: the check that a folder holds the factory's own code is written four times (factory_dashboard/card.py, sheet.py and reports.py, and runner/planner_job.py); keep one function and call it from the others, about 12 lines less.

### 7. Left for later
- `test_sheet.py` is 48 lines over its target. The card's doc says what would cut it (the ideas in a file of their own); it isn't worth a run yet, and F303, A size limit for every Python file, will watch the sizes.

### 8. How the work went
- A file size written as a condition went out of date before the ticket ran: `test_thread.py` had grown by about 800 lines in 19 days, so f342-04 could not be finished as written. Sizes are now a target, measured at the end.
  > Remember (engineering): In a plan, a file's size is a target measured at the end, never a condition for a ticket to be done, because files keep growing between the plan and the build.
- Moving code with copy and delete, and never retyping it, made eight large moves checkable: git itself showed which lines were not moves, and almost all of those were imports.

### 9. What clogged the factory line
- f342-04 stopped on 22 Dec at 18:38 and needed a second plan ($1.70), approved about two and a half hours later. Fix, already in place: sizes no longer block a ticket.

<!-- runner report -->
<!-- /runner report -->

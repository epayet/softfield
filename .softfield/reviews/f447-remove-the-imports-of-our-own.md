# Review: F447, Remove the import cycles between our own modules

- **Status:** reviewed on 2026-12-27, round 1; three small findings, all fixed in the review. Ready for your sign-off.

## Sign-off sheet

### In short
The runner's and the dashboard's files now import each other one way only, and everything behaves as before.
It matches the plan; there was no mock-up, as nothing on screen changes.

### 1. What changed
- Nothing you should notice on the pages: the code was moved, not rewritten.
- Imports hidden inside functions went from 78 to 2 (2 of them in F445). The last two are on purpose: they load the dashboard only for the commands that need it.
- Fifteen new files each hold one job: five in the runner, ten in the dashboard, where reading the data and drawing the page are now apart. The largest has 663 lines.
- Every `softfield` command starts about 0.2 seconds sooner (0.12 s to load, from 0.31 s), because it no longer loads the web server's code.

### 2. How to test it yourself
1. On your phone, open Overview, Planning, Board, the floor map, Reports and Projects: each looks and reads as it did before.
2. Leave the Overview open for a minute while a job runs: Now and the top bar keep refreshing.
3. Press ⏸ in the top bar (it stops the job in hand), then resume: the bar shows each at once, and the runner follows within seconds.
4. Plant an idea from Planning: its card appears after the runner's next pick.

### 3. Done when, as of now
The card has no Done when of its own; these are its plan's promises.
- **Met:** only `runner/cli.py` and `runner/look.py` may import our own code inside a function, once each, and no import cycle is left. The review drew the whole map of imports to check.
- **Met:** move only. The review compared every function, class and constant before and after each ticket: what differs is imports, the file a name is reached through, and comments.
- **Met:** no test was lost, and tests changed only in their imports, in the file a stand-in is set on, or in the file they live in. No stand-in was left on a file its function had moved out of.
- **Met:** no module that only reads the data imports one that draws a page.
- **Met:** waiting tickets and guides that say which file holds a moved function name the new file, after one correction in the review.
- **Your check:** the pages, their live refresh, pausing and planting work as before in real use. The tests cover them, and the review read six of the pages on the live data.

### 5. Decisions made along the way
- **The kinds of request keep their names in `runner/requests.py` too.** They are now defined in `runner/switches.py`, and the plan said an old file keeps no second name; the dashboard reads them in the old place. *The lead, on f447-05.*
- **A test now fails if an ordinary command loads the web server's code again.** Nothing held that gain, and one careless import would have undone it unseen. *The review.*
- **The new rule in `AGENTS.md` says a page is a file that holds routes.** It said "its name ends in `_page`", but 14 of the 20 files with routes keep their old names. *The review.*

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: in `tests/factory_dashboard/`, 68 places build the same test client by hand with the same three lines and two imports, so moving one function meant editing dozens of them; let them all call `_client` in `tests/factory_dashboard/conftest.py`, which does exactly that, about 200 lines less.

### 8. How the work went
- All fourteen tickets passed at the first attempt, in about an hour and a half of jobs, for $22.92; the plan expected $20 to $40 and three hours. Sonnet did ten, Opus the four hardest.
- The two replanning tickets ($3.22) paid off: they corrected the later tickets' lists before each half began, including one function that would have made a new cycle if left where the plan had it.

<!-- runner report -->
<!-- /runner report -->

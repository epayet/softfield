# Review: F454, In the weekly report, say how many developer tickets Claude took because it had room

- **Status:** reviewed on 2026-12-27, waits for the owner's sign-off.

## Sign-off sheet

### In short
The next weekly report will have one bullet on the tickets Claude took because it had room, ending with a verdict on the 15 points.
It matches the plan (text only, no mock-up). No report has been written with it yet.

### 1. What changed
- The lead who writes the weekly report now gets, for the whole factory: the tickets Claude took because it had room, how many merged, their cost, and what was left of Claude's week at its reset, beside the week before's.
- When a week ran out, it also gets the day and time it did.
- It is asked for one bullet under What changed, saying whether 15 points looks right, too far from the pace or too close to it. One week alone counts as a hint only.

### 2. How to test it yourself
1. After Claude's week resets on Monday 28 December (16:00 UTC), wait for "A weekly report is in", and open the week of 21 December on the Reports page.
2. Under What changed, for the whole factory, find the bullet. On 27 December the count stood at 15 tickets, 14 merged, $7.24, with 67% of the week used.
3. Check that it ends with a verdict you can use. Don't move the line on this one: Claude's meter fell from 72% to 0% on 25 December, so the week had far more room than usual.

### 3. Done when, as of now
- **Met:** the brief gives the whole factory's tickets taken because Claude had room, how many merged, their dollars and what was unused at the reset, beside the week before's (tests).
- **Met:** the brief asks for one bullet under What changed with those numbers and a verdict on the 15 points (tests).
- **Met:** a week with no reading of Claude's allowance says nothing about it (tests).
- **Met:** all the runner's and the dashboard's tests pass, with the lint and type checks.
- **Your check:** the bullet in the first real report, and whether its verdict helps you.

### 5. Decisions made along the way
- **The brief says when a week ran out, apart from its last reading.** The plan took the last reading for that moment, but small Haiku jobs go on reading a spent week: the last one ran out on 17 December and was still read on the 19th. *The review.*
- **A week counts as run out from 99%, not 100%.** The card found that some of the last twelve weeks stopped at 99%. *The review.*

### 6. What next
- **Factory:**
  - A gap the first report will meet:
    > In the weekly report's line on the tickets Claude took because it had room, say when Claude's meter fell back within its week, as on 25 December (72% to 0%), because what is left at the reset then says little about the 15 points (`claude_week` in `factory_dashboard/reports.py`).
  - Older code in the files it touched:
    > Simpler: `runner/dispatch.py`, `runner/bench.py` and `factory_dashboard/overview.py` each write a date like "Mon 5 Oct 17:00" with their own copy of `when` in `runner/allowance.py`; make all three call it, about 8 lines less.

### 8. How the work went
- One lead ticket, by Sonnet at the first attempt, in 10 minutes for $0.81.
- The one real fault came from the plan, not the build: it said the last reading shows when the week ran out, and the readings of the past weeks show it doesn't. The test's spent week was tidier than a real one, so it couldn't tell; it now has the real times.

<!-- runner report -->
<!-- /runner report -->

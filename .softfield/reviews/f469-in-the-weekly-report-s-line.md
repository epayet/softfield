# Review: F469, The weekly report says when Claude's meter fell back within its week

- **Status:** reviewed in one round on 2026-12-28, waiting for the owner's sign-off.

## Sign-off sheet

### In short
The lead who writes the weekly report is now told when Claude's meter fell back within its week, and to give no verdict on the 15 points from that week.
It matches the plan (text only, no mock-up). No report has been written with it yet.

### 1. What changed
- In the numbers for the bullet on the tickets Claude took because it had room, each fall of the meter is given with its day, its time and the share used before and after. The week before's falls are there too.
- When either week has a fall, the lead is asked to say so in the bullet, and to draw no verdict on the 15 points from that week.
- A week without a fall has the same numbers and the same request as before.

### 2. How to test it yourself
1. After Claude's week resets today, Monday 28 December (16:00 UTC), wait for "A weekly report is in", and open the week of 21 December on the Reports page.
2. Under What changed, for the whole factory, find the bullet on the tickets Claude took because it had room. It should say the meter fell from 72% to 0% on 25 December (00:37 UTC, shown in your local time).
3. Check that it gives no verdict on the 15 points from that week, and that it reads clearly to you.

### 3. Done when, as of now
- **Met:** the brief gives each fall of Claude's meter within its own week, with the day, the time and the share before and after, for the report's week and the week before (tests). The recorded readings hold two falls in 13 weeks, 93% to 9% on 2 October and 72% to 0% on 25 December, and both are large enough to be reported.
- **Met:** the brief asks the lead to say so in the bullet, and to give no verdict on the 15 points from a week with a fall (tests).
- **Met:** a week without a fall has the same line and the same request as before (tests).
- **Met:** all the runner's and the dashboard's tests pass, with the lint and type checks.
- **Your check:** the bullet in the first real report, on the week of 21 December.

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: three tests in `tests/runner/test_prompts.py` and `tests/runner/test_review_job.py` put the time zone back by hand in a `try`/`finally`, which `utc_zone` in `tests/runner/conftest.py` already does after every test; drop those lines, about 12 lines less.

### 8. How the work went
- One lead ticket, by Sonnet at the first attempt, in 5 minutes for $0.29; the planning before it cost $1.00.
- The plan had checked the real readings before deciding what counts as a fall, and the review found nothing wrong in the code. It only made the new test shorter.

<!-- runner report -->
<!-- /runner report -->

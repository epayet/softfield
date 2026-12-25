# Review: F435, Drop a memory suggestion with a reason, which the next suggestions read

- **Status:** review round 1 done on 2026-12-25; four findings, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
Dropping a memory suggestion can take a reason, and every job that writes suggestions reads your latest drops first.
It matches the plan and the mock-up. The new bar is on too: principles only, and usually no suggestion at all.

### 1. What changed
- "Drop…" on a memory suggestion opens a "Why not? (optional)" box with Drop it, on the review, the thread, the Memory page and the weekly report.
- Once dropped, the suggestion is grey and struck through and says "Dropped", with your reason. On the Memory page it leaves the list, as before.
- Reviews and planner replies read your last 15 drops, and the weekly report your last 40. The ones you dropped before today count, as "no reason given".
- Suggestions must be principles, not what one incident taught. Matches the mock-up; the pictures show the box closed, so its open state was checked against the code and the browser tests.

### 2. How to test it yourself
1. On your phone, open Memory. On a suggestion you don't want, press "Drop…", type a reason, then Drop it.
2. The suggestion turns "On its way · dropped at the runner's next pick", with your reason.
3. After the runner's next pick, reload: the suggestion has left the list.
4. Open the review it came from, then Lessons: it is grey, with "Dropped" and your reason.
5. Read the next weekly report's Memory section: fewer lines, and none like the ones you dropped.

### 3. Done when, as of now
- **Met:** "Drop…" replaces Drop on a waiting or refused suggestion, on all four pages.
- **Met:** Drop it shows the suggestion on its way at once, with your reason if you gave one (browser tests, at the press and after a reload).
- **Met:** a dropped suggestion is grey with your reason on the review, the thread and the report. Your real drops already show "Dropped"; no real one has a reason yet, so that part rests on the tests.
- **Met:** the three kinds of job list your latest drops. This review's own instructions held 15 of them.
- **Met:** the weekly report is told to turn a repeated reason into at most one suggestion (its instructions are tested).
- **Met:** all three are told to suggest principles only, and that no suggestion is the normal result.
- **Your check:** whether the suggestions do get better. Only the next reviews and weekly reports can show it.

### 5. Decisions made along the way
- **The list says whether each dropped line was a Remember, a Forget or a Change.** The plan's format left it out, so your dropped "Forget the 'at once' line" read as if you disliked that rule, when you kept it. *The review.*
- **A line or a reason cut for length ends with "…".** Otherwise a job can't tell that it is reading only part of your words. *The review.*
- **F433's ticket now also removes the report page's own rule for grey suggestions.** F433 makes that rule unnecessary. *The review.*

### 6. What next
- **Factory:**
  - A feature idea:
    > On the Memory page, list the suggestions I dropped lately with my reasons, and let me add a reason to an old drop or take a drop back, since the jobs now read that list and most of my drops have no reason.

### 7. Left for later
- On a weekly report, a suggestion on its way doesn't get the dashed yellow edge yet, only the words. F433, already ready, fixes it.

### 8. How the work went
- Sonnet built all three tickets at the first attempt, in 18 minutes for $2.25 together.
- The one real fault came from the plan's own example, which showed only a Remember. The tests had a dropped Forget and passed; reading the real list in this review's instructions showed the problem.

<!-- runner report -->
<!-- /runner report -->

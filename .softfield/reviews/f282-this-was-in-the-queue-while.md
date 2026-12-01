# Review: F282, Copilot's checkpoint is final: no more "Claude re-checks … after a stand-in"

- **Status:** ready for sign-off (review round 1, clean after the review's own fixes).

## Sign-off sheet

### 1. What changed
- When Claude is out and Copilot does a checkpoint, that checkpoint now counts: its row is finished, and no "Claude re-checks …, after a stand-in" row waits in the queue for Claude's reset (ADR 53).
- One Claude run fewer after every stand-in. What Copilot misses is caught by Claude's next checkpoint or the milestone's review.
- A re-check already queued (today: row 1102, on f314-01 and f314-03) finishes on its own at the runner's next pick, with no job.
- The live "Now" card for any checkpoint now reads "A checkpoint reads F…'s latest merged tickets" instead of "Claude re-checks …", which was wrong when Copilot ran it.

### 2. How to test it yourself
1. On the dashboard's queue, after the runner's next pick, check that the "Claude re-checks f314-01… after a stand-in" row is gone (done), and that no Claude checkpoint job ran for it.
2. Next time Claude is at its limit and two developer tickets merge, watch Copilot's checkpoint run: afterwards, check the queue has no checkpoint row left waiting for Claude.
3. While any checkpoint runs, look at the "Now" section on your phone: it says "A checkpoint reads F…'s latest merged tickets", with no "re-check".

### 3. Done when, as of now
- **Met:** D1: Copilot's passed checkpoint closes its merges; the runner's `recheck` state, note and reason are gone, and older state files load without them (tested).
- **Met:** the old Copilot bench line is gone from `known-range.md`.
- **Your check:** the live re-check row 1102 is finished at the next pick.

### 5. Decisions made along the way
- **The checkpoint's "Now" line no longer names Claude.** It said "Claude re-checks" for every checkpoint, Copilot's included, the same wording the owner flagged. *The review.*
- **Instructions and docstrings that still pointed to the re-check now point to the next checkpoint or the review** (`task-format.md`, `gates.py`). *The review.*

### 6. What next
- **Factory:**
  > On the dashboard's "Now" card, a checkpoint should name the agent doing it (Claude or Copilot), the way a ticket's job does, so I can tell a stand-in from the real one at a glance.

### 8. How the work went
- The lead ticket (Sonnet) passed first time in about 8 minutes and removed more code than it added; its tests cover the old state file and an old queued row. It missed the same wording on the dashboard and in two instructions: a grep for the removed concept ("re-check") belongs in a removal ticket's Done when.

<!-- runner report -->
<!-- /runner report -->

# Review: F472, The "Last hours" plate says Claude may use its whole reserve, in one line

- **Status:** reviewed in one round on 2026-12-29; waits for the owner's sign-off.

## Sign-off sheet

### In short
In the last hours of Claude's week, the plate under its meter says "Claude may use its whole reserve, until …", and nothing about what is lost.
It matches the plan; the card has no mock-up.

### 1. What changed
- On the Overview and Planning, the "Last hours" plate names Claude, not lead tickets alone, because developer tickets use the reserve too.
- "what's left at the reset is lost" is gone from both pages.
- "Claude takes developer tickets too" still shows under it, only while Claude has 15 points or more left.

The pictures were taken after this review. They can't show the plate: Claude's week is at 11% and resets on Mon 4 Jan at 16:00, so it isn't in its last hours.

### 2. How to test it yourself
1. From about 23:15 on Sun 3 Jan until 16:00 on Mon 4 Jan, open the Overview on your phone and find Claude's week under Agent allowance: the plate says "Claude may use its whole reserve, until Mon 4 Jan 16:00".
2. Open Planning in the same hours: the same plate is under the week in the lead's window.
3. If the week is all used by then, both say "everything waits for the reset" instead. That hasn't changed.

You can sign off before then if you like: the tests check the plate word for word on both pages.

### 3. Done when, as of now
- **Met:** on the Overview and Planning, the "Last hours" plate says Claude may use its whole reserve and until when, and no longer names lead tickets (tests; the live week isn't in its last hours).
- **Met:** "what's left at the reset is lost" is gone from both pages (tests).
- **Met:** "Claude takes developer tickets too" shows under the plate at 72% used and not at 96% (tests, on both pages).

### 6. What next
- **Factory:**
  - From how this ticket went:
    > When a developer's ticket removes a check from an existing test, list the removed lines in the review's brief: on F472 a check that still passed was deleted, every gate stayed green, and the session report only said the test file had been edited (`runner/report.py`).

### 8. How the work went
- The local model got the plate right at the first attempt, in 9 minutes, but deleted a check from the Overview's test: that no pace post is drawn in the last hours. The review put it back.
- The ticket asked for no small line when there is no room to spare, and no test checked it. One test now reads the whole plate on both pages, with room and without, in place of two looser ones.

<!-- runner report -->
<!-- /runner report -->

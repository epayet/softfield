# Review: F471, A blocked ticket shows on its card's conversation, with a red side

- **Status:** reviewed in one round on 2026-12-28; waits for the owner's sign-off.

## Sign-off sheet

### In short
The Blocked tickets section is gone from Planning: a blocked ticket now shows once, on its card's conversation, with a red side.
It matches the plan and, after one fix in this review, the mock-up. No ticket is blocked right now, so only the tests show the red side.

### 1. What changed
- A conversation about a blocked ticket has a red side and a "Blocked ticket" line with the ticket's name and why it stopped. Tapping the line opens the ticket's page.
- While the lead is still looking, that conversation is dashed and not counted. A blocked ticket with no conversation on the desk has a red row of its own.
- Try again and Set aside are only on the ticket's page now. You approve the fix from its replan, or on the ticket's page.
- The section's buttons, script and styles are gone: 113 lines of code removed and 60 added, so 53 fewer.

Matches the mock-up, by its styles and the tests: the after pictures show a desk with nothing blocked, so they have no red side.

### 2. How to test it yourself
1. Open Planning now, with nothing blocked: there is no Blocked tickets section, and the rest of your desk is as before.
2. The next time your phone says "The lead looked at a blocked ticket", open Planning. The card's conversation is under Your answers wanted, once, with a red side and the reason it stopped.
3. Tap the red line: the ticket's page opens, with Try again and Set aside.
4. Go back and tap "replan" in the same box: you can approve the fix there.

### 3. Done when, as of now
- **Met:** the desk has no "Blocked tickets" group, and a blocked ticket is listed and counted once (tests).
- **Met:** while the lead is still looking, the conversation is dashed and not counted (tests).
- **Met:** a blocked bug, or a blocked ticket whose conversation is archived, has a red row of its own that opens its page (tests).
- **Met:** Try again, Set aside and Approve the lead's fix still work on the ticket's page; that page and its tests didn't change.
- **Your check:** the red side and the "Blocked ticket" line on a real blocked ticket, on your phone. The tests cover both, on made-up data.

### 5. Decisions made along the way
- **A starred row's pink edge is drawn once, on every starred box.** The pink edge was also drawn inside the box, so a starred blocked conversation showed pink beside its red. Fixing the shared rule also makes the edge thinner on other starred boxes with proposals; the other option was to fix blocked ones only. *The review.*

### 6. What next
- **Factory:**
  - The lead offered this one in F471's conversation, and it still holds:
    > When a ticket blocks and the lead is going to look at it, send my phone only the notification that comes once the lead has looked: the first one, "A ticket needs your decision", arrives before there is anything to decide. Keep it for a blocked ticket the lead won't look at, such as a bug.
  - Older code in the files it touched:
    > Simpler: in `tests/factory_dashboard/test_planning.py`, about 30 places open and close the database by hand around one or two writes, which `_write` in the same file already does; use it where it fits, about 60 lines less.

### 8. How the work went
- The local model spent 96 minutes on the first ticket in two attempts, and neither passed: one made no edit in 20 minutes, the other ran out of time. Sonnet then did it in 12 minutes for $0.96.
- The second ticket, mostly deleting, took Sonnet 6 minutes and $1.03 at the first attempt.
- The first ticket's test measured the red side of the box but not what was drawn inside it, so the pink stripe got through. The test now checks both.

<!-- runner report -->
<!-- /runner report -->

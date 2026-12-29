# Review: F475, Needs you on the Overview leaves archived projects out

- **Status:** reviewed in one round on 2026-12-29; waits for the owner's sign-off.

## Sign-off sheet

### In short
Needs you on the Overview shows nothing from an archived project any more, and what waited there comes back if you unarchive it.
It matches the plan and the mock-up.

### 1. What changed
- squash-coach, archived with one answer waiting, is gone from the Overview's Needs you. epayet.github.io and softfield are still there.
- When only archived projects have something waiting, the Overview has no Needs you at all.
- The Projects page still lists squash-coach's item, and its own Planning page still has it.
- With every project archived, the Overview used to fail to open. It now opens with an empty floor.

Matches the mock-up. The pictures also show the weekly report's line, which the mock-up leaves out.

### 2. How to test it yourself
1. Open the Overview on your phone: squash-coach isn't in Needs you.
2. Open Projects: Needs you there still lists squash-coach with 1 item. Tap it: its Planning page opens, with the answer waiting.
3. If you like, press Unarchive on squash-coach and open the Overview once the request has gone through: its plate is back. Archive it again and the plate goes.

### 3. Done when, as of now
- **Met:** an archived project has no desk plate and no other line in the Overview's Needs you, whichever project is picked (the live page with softfield and with squash-coach picked, and tests).
- **Met:** when only archived projects have something waiting, the Overview has no Needs you (tests).
- **Met:** unarchived, a project's items are back in Needs you exactly as before (tests).
- **Met:** the Projects page's Needs you and squash-coach's own Planning page still show its item (the live pages), and an archived project's notifications are still sent to the browser (tests). The phone's notifications weren't touched.

### 5. Decisions made along the way
- **With every project archived, the floor is empty.** The ticket had drawn the picked project's floor instead, to get round the page failing; an archived project has no floor since F262. *The review.*

### 6. What next
- **Factory:**
  - From how this ticket went:
    > When a developer changes a file its ticket doesn't list, have it say why in one line, and show that line to the review in its brief: on F475 a change in `factory_dashboard/line.py` hid an older crash, and only the session report said the file had been touched.

### 8. How the work went
- The local model got the filter right at the first attempt, in 29 minutes, but wrote the archived rule twice though the ticket asked for once. The review made it one function.
- One new check looked for a plate's name in text that never contains it, so it could not fail. The review rewrote the new tests to see Needs you there first, then gone.

<!-- runner report -->
<!-- /runner report -->

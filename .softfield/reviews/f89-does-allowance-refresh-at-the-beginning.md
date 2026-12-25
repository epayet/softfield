# Review: F89, Claude's meters: a fresh reading before each job, and the time of the reading

- **Status:** reviewed in one round on 2026-12-25; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
The runner reads Claude's windows before any Claude job when the last reading is over 10 minutes old, and each meter says when it was read.
It does what the plan says and looks like the mock-up, after this review's fixes.

### 1. What changed
- Your planning replies, reviews and weekly reports now get a fresh reading first, as lead tickets did. It takes about 2 seconds and $0.002.
- The runner does this whenever the reading is old, not once per run. If a reading fails, it waits 10 minutes before trying again.
- The planning room's "The lead's window" says "read at 01:39" on its header, or "read on Oct 26 22:10" for another day.
- Each row of the Overview's allowance says the same, Copilot's too, even when its window has reset since.

### 2. How to test it yourself
1. Open Planning on your phone: "The lead's window" has the time of the reading in small text at the right of its header.
2. Open the Overview: each row under "Agent allowance" says "read at …" or "read on …".
3. When the last reading is over 10 minutes old and no job is running, send the lead a message. Before the reply starts, the time on the meter moves to now.

### 3. Done when, as of now
- **Met:** a planner reply with an old reading gets a fresh one first, and so does a second job an hour later in the same run (tests).
- **Met:** there is no check when the reading is under 10 minutes old, or when no Claude work waits (tests).
- **Met:** the lead's window and the Overview's rows say when they were read; seen on the live pages. The live data has no reading past its reset, so that case rests on the tests.
- **Your check:** step 3 above. No reply has started on an old reading since the merge.

### 5. Decisions made along the way
- **A paused or archived project asks for a reading only for its planning.** Its tickets and reviews can't start, but a waiting lead ticket would have asked every 10 minutes for as long as it was held. *The review.*
- **A window that has reset since still says when it was read.** The first version hid the time there, where it helps most. *A Copilot checkpoint, on f89-03.*
- **The time on the lead's window uses the small header text the other panels have.** It is slightly greyer than in the mock-up, and needs no style of its own. *The review.*

### 6. What next
- **Factory:**
  > When a ticket uses a CSS class on a page, a check fails if no rule in `factory_dashboard/static/dashboard.css` reaches it there: F89's read time used a class styled only on the thread and proposal pages, and the text tests passed.
  > Simpler: in `factory_dashboard/overview.py`, `_agent_allowances` counts Copilot's runs with two near-identical queries and `RAN_SINCE` is never used; keep one query and one wording, about 10 lines less.

### 8. How the work went
- Taking away "once per run" broke something that relied on it: a second reading in the same run would have replaced the first one's record and cost. The review gave each its own.
  > Remember (engineering): When you remove a limit such as "once per run", look for what relied on it (a record's key, a file's name), because those break without an error.
- The ticket asked for the mock-up's look but didn't list the stylesheet, and its tests read only the text. The time came out in the title's large orange capitals until this review; a test now checks how it is drawn.

### 9. What clogged the factory line
- **Claude's limits: about 4 days.** f89-03, a one-line fix, waited from 6 to 10 November for the lead's direction. Since ADR 58, a last attempt no longer waits for Claude when nothing else can run.
- **Failed attempts: 45 minutes.** Two on f89-03: a flaky test that wasn't its own, then 20 minutes with no edit.

<!-- runner report -->
<!-- /runner report -->

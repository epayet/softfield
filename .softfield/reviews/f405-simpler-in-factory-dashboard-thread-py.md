# Review: F405, The thread page reuses the desk's open-star lookup

- **Status:** review stopped after round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- Nothing you should notice: a card's thread and the desk now ask the same function which star you pressed last, so the two can't drift apart.
- The thread page's own copy of that query is gone: four lines less in `factory_dashboard/thread.py`.
- A thread's address with a project name the factory doesn't know now opens an empty thread. It answered with a server error before (found and fixed by the review).

### 2. How to test it yourself
1. Open any card's thread on Planning and press ☆ Star: it turns to ★ Starred with a dashed edge at once.
2. Go back to Planning. If the card has a row under To sign off or Your answers wanted, its star is the same.
3. Press the star again on the thread: both pages go back to ☆.

### 3. Done when, as of now
- **Met:** the thread page has no star query of its own; it calls the desk's function.
- **Met:** the page shows what it did before. The existing star tests pass unchanged, among them the one where the newest request by time isn't the last one added. A starred thread (F412) reads right on the live page.
- **Your check:** a star on its way, on the real dashboard. The live database held no star request during the review, so only the tests cover the dashed star.

### 5. Decisions made along the way
- **The ticket became a pure refactor, and its new test was dropped.** F333's last fix had already made the thread pick the newest request by time, with a test, so a second test could prove nothing. *The lead, on f405-01.*

### 6. What next
- **Factory:** the gate that refused this ticket three times never says that main may already do the work; and one small leftover in the same file.
  > When the tests-fail-on-main check refuses a ticket because its tests pass without the change, have its message (`gate_tests_fail_on_main` in `runner/gates.py`) add "or main already does it: look for an older test of the same rule, then write BLOCKED.md", so the developer stops instead of trying again.
  > Simpler: in `factory_dashboard/thread.py`, `since_review` returns early with the "Nothing since the review" sentence that `_since_stands` already gives for no lines; drop the early return and let it fall through, about 7 lines less.

### 8. How the work went
- The local model's code was right at the first attempt. The ticket was out of date: F333's fix landed on main the day before and took away the fault the new test was meant to show. The lead requeued it as a refactor and it passed at once; the developers' notes now say to test against main, not against the ticket's quote.
- The plan had seen that F333's ticket touched the same rule, but only advised you to reorder the board. The ticket itself said it depended on nothing.

### 9. What clogged the factory line
- 36 minutes (16:36 to 17:12) and $1.68 of Claude on three refused attempts and the escalation, for a test that could not fail. Fix: the first Factory line under 6.

<!-- runner report -->
<!-- /runner report -->

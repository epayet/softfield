# Review: F445, Split the runner's three oversized modules by what each part does

- **Status:** reviewed on 2026-12-26, round 1; one finding and two nits, all fixed in the review. Ready for your sign-off.

## Sign-off sheet

### In short
The runner's three oversized files are split into eight new ones, each with one job, and the runner behaves as before.
It matches the plan; there was no mock-up, as no page changes.

### 1. What changed
- Nothing you should notice: the same jobs, the same order, the same pages. The code was moved, not rewritten.
- `runner/loop.py`, `runner/requests.py` and `runner/session.py` went from 7,868 lines together to 3,747. The largest is now 1,481, so the 2,000-line limit is well away.
- Each new file is named for its job: approving, planting, the board, threads, picking a ticket, the queue's plan, a run's life, and running a Claude job.
- The size check now holds all three files, and `tests/runner/test_requests.py` too: they are off its list of exceptions.

### 2. How to test it yourself
1. Plant an idea from the Planning page: its card appears after the runner's next pick.
2. Drag a card on the board and press Send new order: the order holds after the next pick.
3. Approve the next plan that waits for you: its tickets join the queue.
4. While a job runs, press Skip on the Queue page: it stops within a minute and the next row starts.

### 3. Done when, as of now
- **Met:** move only. The review compared every function, class and constant before and after: none is lost, and no logic changed. What differs is the file a name is reached through, imports and comments.
- **Met:** no test was lost, and tests changed only in their imports, in the file a stand-in is set on, or in the file they live in.
- **Met:** no new file is over 1,100 lines (`runner/approvals.py` is the largest, at 1,019), and none of the three old ones is over 1,600.
- **Met:** the three files and `tests/runner/test_requests.py` are off the size check's exceptions, and no new file is on it.
- **Met:** imports inside functions went from 16 to 14 across the files touched.
- **Met:** waiting tickets that name moved code point to its new file, after one correction in the review.
- **Your check:** planting, reordering, approving and skipping work as before in real use. The tests cover all four.

### 5. Decisions made along the way
- **A duplicate went instead of moving.** `runner/requests.py` had its own copy of the "does this branch exist" function; its callers now use the one in `runner/session.py`. *The lead, on f445-06.*

### 6. What next
- **Factory:**
  - A check for what this review found by hand:
    > Make `softfield check-tickets` refuse a waiting ticket that says a function is in a file when it isn't there any more, and run it on every waiting ticket when a merge moves code: F445 left f268-02 pointing at `runner/requests.py` for two functions that had moved, and it passed.
  - Older code in the files it touched:
    > Simpler: `_tell_the_lead` and `_send_back` in `runner/threads.py`, and `_send_planted` in `runner/planting.py`, each write a message request, read it back and finish it with the same lines; make it one function in `runner/threads.py`, about 10 lines less.
    > Simpler: `_plant_card` in `runner/planting.py` writes, commits and undoes its card's file by hand; let it use `_commit_file` from `runner/board.py`, which does the same, about 8 lines less.

### 8. How the work went
- All ten tickets passed at the first attempt in under 90 minutes, for $17.57; the plan expected about $27. Sonnet did seven of them.
- The one real fault was in a waiting ticket, not in the code: f268-02 was corrected for one move but not for the two around it. The check suggested under "What next" would have caught it.

<!-- runner report -->
<!-- /runner report -->

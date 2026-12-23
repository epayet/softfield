# Review: F381, Skip the job in hand: it stops, keeps its work, and the next job goes

- **Status:** reviewed in round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- The Queue page's Working now has a Skip button on the running job, with a line saying what it does and which row goes next.
- Pressed, the row turns dashed and says "Skipping…" at once. Within about a minute the job stops, its work is kept, and the next job starts.
- The skipped job comes back at its own place and loses no attempt: a developer goes on with the same attempt number, told it was paused, and a Claude job goes on with its session.
- The button's code and styles follow the mock-up, but the after pictures don't show it: nothing was running when they were taken. Look at it in step 1 below.

### 2. How to test it yourself
1. On your phone, open the Queue page while a developer works on a ticket. Working now shows Skip, and names the row that goes next.
2. Press Skip. The row turns dashed and says "Skipping…" without a reload.
3. Wait about a minute. Working now shows the next job, the one the line named unless something you sent since goes first.
4. When that job ends, check that the skipped ticket runs again with the same attempt number.
5. Plant something, then press Skip: the lead's reply to your plant goes next.

### 3. Done when, as of now
- **Your check:** the whole path on a phone, with a real developer attempt and a plant. No skip has been pressed on the live factory yet.
- **Met:** the row shows "Skipping…" dashed at once, on a phone's width and a wide screen (browser tests).
- **Met:** the job in hand stops at the run's next heartbeat, whether an agent or a check is running (in the tests).
- **Met:** the next job runs, then the skipped ticket goes on from its branch with the same attempt number, told it was paused. Under `softfield run` this failed until the review fixed it.
- **Met:** the runner and dashboard tests pass after the review's fixes.

### 5. Decisions made along the way
- **A milestone's review can't be skipped, and shows no Skip button.** The plan said any job could be, but a review runs outside the queue's turn. The first version still showed the button, and pressing it did nothing. *Lead, f381-01, for the runner; the review, for the button.*
- **A skipped last attempt goes back in line as the last attempt.** It keeps its agent (Sonnet) and the failure it has to mend, instead of going on as an ordinary attempt. *The review.*
- **No Skip while a job waits for Claude.** The row then says until when it waits. *Planner, on ticket f381-02.*

### 6. What next
- **Factory:** skip works on what runs now; the next step is choosing what takes its place.
  > On any row of the Queue page that can go, give me a "Run this now" button that skips the job in hand and starts that row next, once, without changing the board's order.
  > Let me skip a milestone's review from Working now too: it stops, keeps its session, and goes on from the same round when its turn comes back.
  > On the Queue page, keep "Skipping…" on the row until the job has really stopped: `open_skips` in `factory_dashboard/queue.py` forgets a skip as soon as the runner answers it, so for a few seconds the Skip button comes back.

### 7. Left for later
- A skipped attempt 2 isn't told again what failed in attempt 1; it finds out when it runs the checks. An interruption loses the same thing today.

### 8. How the work went
- The main fault passed its end-to-end test because the test ran one project alone, and you run `softfield run`, which ends each turn after one ticket. There is now a test through that round.
- Reading the live page found the second fault: this review's own row offered a Skip that would have done nothing. The page's tests had only ticket rows; they now have a checkpoint's and a review's.
  > Remember (softfield): A change to which job runs next is tested through the round `softfield run` uses, not only one project's run, because the two end their turns differently. (`project_round`)

### 9. What clogged the factory line
- f381-01 parked at Claude's limit on 17, 18 and 19 December, then ran on 22 December in 16 minutes.
- About 1 h 45 on f381-02: the local model timed out after 75 minutes, then failed its tests after 32. Sonnet finished it in 7 minutes for $0.83. A page ticket like this one could start on Sonnet.

<!-- runner report -->
<!-- /runner report -->

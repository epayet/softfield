# Review: F416, Skip a milestone's review from Working now, and go on from the same round

- **Status:** round 1 done; one fix is in the line (f416-02), and the next round reads it before your sign-off.

## Sign-off sheet

### 1. What changed
- A running milestone review now has the same Skip button on the Queue page's Working now as any other job. It stops, keeps its session, and later goes on from the same round.
- You have used it already: you skipped this very review at 18:34. It stopped 22 seconds after your press, and came back as round 1 with the same session.
- Not there yet: Run this now still waits for a review to end, though the plan said this card would lift that. f416-02 fixes it.

### 2. How to test it yourself
1. While a review is on Working now, open Queue on your phone and plant an idea that asks the lead.
2. Press Skip on the review's row: it says "Skipping…" at once and stops within about a minute.
3. The reply to your plant runs next. The review then comes back to Working now.
4. Open the review's job in Jobs: its name ends in the same round number (`r1`, `r2`…) as before the skip.
5. Once f416-02 is merged: during a review, open another row and press Run this now. The review stops and that row starts.

### 3. Done when, as of now
- **Met:** the review stops within about a minute, another job goes next, and the review goes on with the same round number and the same session. Your own skip did this on the real factory.
- **Met:** the stopped round isn't counted, and its half-made edits are kept on a side branch (tests; your skip had no edits to keep).
- **Your check:** the row says "Skipping…" at once on your phone. The page's code is the one Skip already used on other jobs, and I couldn't see your press.
- **Your check:** a plant's reply goes next. No plant was waiting when you skipped, so F406's ticket went instead.

### 5. Decisions made along the way
- **Run this now was left waiting for a review.** The first ticket kept F415's rule and added a second one to the page for it, but the card says it would work. The review sends it back as f416-02, which also removes that extra rule. *The lead, on f416-01; the review.*
- **A skipped review finds its session in its own log.** A Claude job stopped part-way never reports its session, so before this it would have started again from nothing. Every skipped Claude job gains from it, not only reviews. *The lead, on f416-01.*

### 6. What next
- **Factory:** a skipped job's cost is lost, and a skip can last longer than its words suggest.
  > When I skip a Claude job, keep what it had already used: its row in Jobs has no cost (job 4346, this review's first part, has none), so a milestone's dollars come out too low. Work it out from the tokens in the job's log when it is put away (`put_away_skipped` in `runner/session.py`).
  > When I skip a review or any other job, show on its row in the queue that I skipped it and what goes before it comes back, so I can see it isn't lost while other work runs.

### 7. Left for later
- By plan, there is no Skip while a review waits for Claude, nor while its end-to-end tests and pictures run.

### 8. How the work went
- The ticket passed at the first attempt, and the real skip worked the first time. Its tests go through the same round `softfield run` uses, which is F381's lesson.
- The plan said a skip "buys one job". Yours bought 64 minutes: F406's ticket needed three attempts, then two replies and a checkpoint went before the review came back.
- The card's last line promised something about Run this now that neither its Done when nor its ticket mentioned, so it wasn't built.
  > When the lead writes a plan's tickets, check that every sentence of the card saying what will work once it is built is in the card's Done when and in a ticket's; F416's last line wasn't, and was missed (`runner/instructions/task-writing.md`).

<!-- runner report -->
<!-- /runner report -->

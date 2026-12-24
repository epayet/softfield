# Review: F416, Skip a milestone's review from Working now, and go on from the same round

- **Status:** round 2 done, nothing left to fix: ready for your sign-off.

## Sign-off sheet

### 1. What changed
- A running milestone review now has the same Skip button on the Queue page's Working now as any other job. It stops, keeps its session, and later goes on from the same round.
- Run this now stops a running review too: the row you pressed goes next, then the review goes on from the same round. Until now it waited for the review to end.
- You have used Skip on a review already, this one, at 18:34 UTC on 23 December. It stopped 22 seconds after your press, and came back as round 1 with the same session.

### 2. How to test it yourself
1. While a review is on Working now, open Queue on your phone and plant an idea that asks the lead.
2. Press Skip on the review's row: it says "Skipping…" at once and stops within about a minute.
3. The reply to your plant runs next. The review then comes back to Working now.
4. Open the review's job in Jobs: its name ends in the same round number (`r1`, `r2`…) as before the skip.
5. During another review, open a row that can go and press Run this now. The review says "Skipping…", stops, and that row starts.

### 3. Done when, as of now
- **Met:** the review stops within about a minute, another job goes next, and the review goes on with the same round number and the same session. Your own skip did this on the real factory.
- **Met:** the stopped round isn't counted, and its half-made edits are kept on a side branch (tests; your skip had no edits to keep).
- **Met:** Run this now works while a review runs, for a row of any project the run serves (tests). The live page already says "Stops review · f416…, keeps its work" beside the button; nobody has pressed it during a real review yet.
- **Your check:** the row says "Skipping…" at once on your phone. The page's code is the one Skip already used on other jobs, and I couldn't see your press.
- **Your check:** a plant's reply goes next. No plant was waiting when you skipped, so F406's ticket went instead.

### 5. Decisions made along the way
- **A review stopped by Run this now isn't passed over as well.** It is back at its own place after your row, as any other job Run this now stops; a skipped review is passed over once. *The review, in f416-02.*
- **A single project's run stops its review only for its own rows.** It can't start another project's row, so stopping for one would only waste the round. *The review, in f416-02.*
- **A skipped review finds its session in its own log.** A Claude job stopped part-way never reports its session, so before this it would have started again from nothing. Every skipped Claude job gains from it, not only reviews. *The lead, on f416-01.*

### 6. What next
- **Factory:** a skipped job's cost is lost, and a skip can last longer than its words suggest.
  > When I skip a Claude job or stop it with Run this now, keep what it had already used: its row in Jobs has no cost (job 4346, this review's first part, has none), so a milestone's dollars come out too low. Work it out from the tokens in the job's log when it is put away (`put_away_skipped` in `runner/session.py`).
  > When I skip a review or any other job, show on its row in the queue that I skipped it and what goes before it comes back, so I can see it isn't lost while other work runs.

### 7. Left for later
- By plan, there is no Skip while a review waits for Claude, nor while its end-to-end tests and pictures run. A Run this now pressed during those tests waits for them, then stops the review.
- Not worth a run: `run_projects` in `runner/loop.py` allows for a session without its Run this now projects, which only some tests' stand-ins need.

### 8. How the work went
- Both tickets passed at the first attempt, and the real skip worked the first time. Their tests go through the same round `softfield run` uses, which is F381's lesson.
- The plan said a skip "buys one job". Yours bought 64 minutes: F406's ticket needed three attempts, then two replies and a checkpoint went before the review came back.
- The card's last line promised something about Run this now that neither its Done when nor its ticket mentioned, so it took a second ticket and a second round.
  > When the lead writes a plan's tickets, check that every sentence of the card saying what will work once it is built is in the card's Done when and in a ticket's; F416's last line wasn't, and was missed (`runner/instructions/task-writing.md`).

<!-- runner report -->
<!-- /runner report -->

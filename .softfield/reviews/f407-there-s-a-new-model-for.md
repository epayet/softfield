# Review: F407, Move the factory's Claude jobs to Opus 5.6 and Sonnet 5.6

- **Status:** reviewed in round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- Your Opus and Sonnet jobs run on 5.6, since your own update of Claude Code on 22 December. Haiku jobs are still on 5.5.
- The runner now updates Claude Code itself, once a day for the whole machine. It says so in one console line, and nowhere else.
- If three days' updates in a row fail, one item on your desk says so. The next one that works clears it.
- The first time a Claude agent runs on a new model, your phone and the run's report name the agent, the new model and the old one.

### 2. How to test it yourself
1. Tomorrow, look at the runner's console: one line starting "Claude Code update:", once that day.
2. When the next Claude model comes out, do nothing. Once a job has used it, your phone says for example "claude-sonnet now runs on claude-sonnet-5-7 (was claude-sonnet-5-6)".

### 3. Done when, as of now
- **Met:** the update runs once a day for the whole machine, and stays off the desk and the phone. The first real one worked on 23 December at 13:36 UTC, and no desk item was opened.
- **Met:** a failed update never stops a run; three days' failures open one item, and the next that works clears it (tests only: no real update has failed).
- **Met:** `update = false` under `[claude]` in the machine's settings turns it off (tests).
- **Your check:** the message about a new model. Opus and Sonnet moved to 5.6 before this was built, so it has never been sent for real; the tests cover lead tickets, developer attempts, reviews and the small jobs that read Claude's limits.

### 5. Decisions made along the way
- **Only days when an update was tried count towards the three.** As built, one failure after a weekend with the runner off would have reached your desk. The other option was plain calendar days. *The review.*
- **Turning the update off also clears its desk item.** Nothing else would ever have cleared it. *The review.*
- **The update runs from your home folder.** That way no project's own Claude settings can choose which versions you get. *The lead, on f407-01.*

### 6. What next
- **Factory:** the new model is announced; whether it does better is still yours to work out from the Agents page.
  > Simpler: a finished Claude job is written to the database by three near-identical blocks (`call_claude` in `runner/session.py`, `_read_only_review` in `runner/review_job.py`, `fresh_reading` in `runner/waits.py`), each followed by the new-model check; make them one function, about 25 lines less.
  > Two weeks after a Claude agent moves to a new model, have the weekly report compare it with the old one on the same kinds of ticket: first-try rate, minutes and dollars per merge.

### 8. How the work went
- Sonnet finished both tickets at the first attempt, in 4 and 5 minutes, for $1.95 together.
- The early alert came from the ticket's own words, "no worked update in the last three days", built as written. The review now has a test with the runner off for ten days.
  > Remember (engineering): A rule that counts days is tested with days when nothing ran, because a machine that was off looks the same as one that kept failing.

<!-- runner report -->
<!-- /runner report -->

# Review: F177, Planner replies: record their real cost, start cold threads fresh

- **Status:** done, signed off by the owner on 2026-12-15.

**Status:** round 1 done, ready for your sign-off: both should-fix findings were fixed by the review.

### 1. What changed
- The cost of each Claude job is now that job's own. Before, a job that resumed a session stored the session's running total, so planner threads looked as if each reply cost more than the last. Old rows were corrected once: the 19 Oct week's planner spend reads about $71, not $150.
- Every planner reply now starts a fresh Claude session holding the thread's history. Before, an answer hours later resumed the old session and first paid to load it all back (about $1.65 a cold resume). A session cut off by a usage limit still resumes.
- The planner is told to keep what it found and what it ruled out in the card's doc under the plan, and to check the code again before relying on it, since the next reply won't remember the investigation.
- The threads of cards merged into a card now go into every reply on it, not only the first one after the merge (the review's fix).

### 2. How to test it yourself
1. Open a planning thread you haven't touched for a few hours and send a question.
2. When the reply arrives, open its job (Jobs page, or the job link on the thread): its cost should be roughly $1–1.50, not $3 or more.
3. On a thread with several older replies, open their jobs: the costs no longer only go up from reply to reply.
4. Read the reply: it should still know what was said earlier on the thread, and the card's doc may gain a "What was found" part.

### 3. Done when, as of now
- **Met:** a resumed job's cost is its own, past rows included (live database: thread 0178c38b's replies now read $0.92, $0.18, $0.09, $0.08, $0.54 instead of a rising total).
- **Met:** every planner reply starts a fresh session with the thread's history (and, since the review, the histories of the cards merged into it).
- **Your check:** the expected outcome, a cold reply costing about half: no planner reply has run since the merge. Compare a week of replies from today with the $1.32 a reply of 19 Oct.

### 5. Decisions made along the way
- **Merged cards' threads go into every reply, not only the next one.** "Read once" assumed the session would remember them; with fresh replies, the merged thread's own answers were gone after one reply. The other option was to rely on the card's doc alone, which holds the merged plant notes but not the lead's answers. *The review.*
- **The backfill counts a resumed retry's cost once.** The retry logs of one job each held the session's running total, and the backfill added them up; it now takes each session's last total. *The review.*
- **Setup jobs still resume their session.** D2 covers planner replies only; a project's setup is one short exchange, so it was left as it is. *Lead, f177-02.*

### 6. What next
- **Factory:**
  > Show each planner reply's own cost on its thread, beside the reply, so I can see whether fresh sessions really halved it.
  > Two weeks after F177, compare the planner's dollars per reply before and after on the Usage page, and say whether always starting fresh paid off.
  > In `runner/session.py`, the end-of-job console line still shows a resumed job's session total instead of its own cost; show the cost `finish_job` stored.

### 8. How the work went
- Taking a session's memory away broke a "read once" that relied on it (merged threads). Both tickets passed first time on Sonnet for $0.30 each; the gap was in a path the card didn't mention.
  > Remember (engineering): when a change removes what a session or cache remembered, check every "read once" or "already sent" on that path, since it assumed the memory.

<!-- runner report -->
<!-- /runner report -->

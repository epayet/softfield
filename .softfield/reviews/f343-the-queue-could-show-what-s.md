# Review: F343, the queue lights the row being worked on right now

- **Status:** done, signed off by the owner on 2026-12-05.

**Status:** round 2 done; every finding fixed or reported. Ready for your sign-off.

### 1. What changed
- On the queue page, the row being worked on keeps its place and number, and gets a filled "Working now · 4 min" tag with a breathing lamp, a thick edge and a wash: orange for the lead, blue for a developer. A developer's ticket also says its attempt ("attempt 1 of 3").
- A job waiting for Claude's limit keeps the edge, with a hollow, unlit "Waits for Claude until 14:00" tag. A job row at work says who works ("the lead") instead of "a job".
- The Overview's Next in line lights the same row the same way; its job rows now say "a job" too, as on the queue page.
- The after pictures were taken with nothing running, so no row is lit in them; on the live pages during this review, row 1 (this review job) shows "Working now · 0 min … the lead" on both. Matches the mock-up otherwise.

### 2. How to test it yourself
1. While a ticket runs, open `/queue` on your phone: its row (usually 1) has the tag in the top bar dot's colour, and nothing else moved.
2. Open the Overview: Next in line lights the same row.
3. Leave `/queue` open past the job's end: the tag goes within 30 s.
4. While the runner waits for Claude's limit, the row shows the hollow tag with the time.

### 3. Done when, as of now
- **Met:** with a job running, its row has the filled "Working now · N min" tag with a lamp, the thick edge and the wash, orange or blue (tests, in a browser too; seen live during this review).
- **Met:** a developer's ticket says its attempt; a job waiting for Claude shows the hollow, unlit "Waits for Claude until HH:MM" tag (tests).
- **Met:** no row is lit when nothing runs, and the mark comes from the jobs at each 30 s refresh, not from the plan (tests: a run whose heartbeat is 3 min old lights nothing).
- **Met:** the Overview's Next in line lights the same row the same way, for a ticket row and a job row (tests; the review added the job row's).
- **Your check:** the tag goes within 30 s of a job's end on your phone.

### 5. Decisions made along the way
- **The Overview's job rows always name who works ("a job", or "the lead" when lit), as the queue page's do.** It keeps the two lists alike; the mock-up's belt had no such words on job rows. *The developer, on f343-02.*
- **A job matches a card by its short key or its whole key.** The real stored plan names a review row by the card's whole key (`f343-the-queue-could-show-what-s`) and a planner row by `f343#2050`, so both had to light. *The developer, on f343-01.*

### 6. What next
- **Factory:**
  > On the queue and the Overview, the lit row's "Working now" tag could open that job's page, so I go from the queue straight to what it's doing.
  > The runner's gates could refuse a ticket's branch that changes none of the test files its `tests:` lists, since f343-03 merged a new helper with no test of its own.

### 8. How the work went
- The local model spent 2 h 15 min on f343-01 (a 75-minute timeout, then an hour that failed, with 16 edits in a row before running anything) and Sonnet's last attempt finished it in 8 minutes; f343-02, smaller and with the checkpoint's added facts, passed first try locally in 20 minutes.
- f343-02 copied the queue route's code instead of sharing it, and its test checked the whole page instead of the panel; the review tightened the test and filed f343-03 for the shared helper.
- f343-03 (local, first try, 13 min) shared the helper well but wrote no test, though its ticket asked for one; the round 2 review added it. The tests gate passed because the existing page tests already covered the code, so "fail without the change" isn't checked anywhere.

### 9. What clogged the factory line
- f343-01's two local attempts took 2 h 15 min before the last attempt (03:00–05:16); a difficulty-4 UI ticket with a new matching rule was at the edge of what the local model finishes.

<!-- runner report -->
<!-- /runner report -->

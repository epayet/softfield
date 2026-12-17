# Review: F382, Say at the top of a card waiting for sign-off what happened since its review

- **Status:** review round 2: the three fixes are in, and the review fixed what they left. Nothing is open: ready for your sign-off.

## Sign-off sheet

### 1. What changed
- A card waiting for your sign-off now opens with a "Since the review" plate under its title: your messages and the lead's replies since the review, each with its time, and the drafts each reply brought, each linked with its state.
- One "Sign-off" line says whether the review still stands: nothing since it, your message waiting, a replan approved or still open, new drafts to approve, or an answer only. "Read the reply ↓" jumps to the lead's latest message.
- Each lead line shows only the reply's first sentence, and a long line ends in "…" at a whole word. A message still waiting shows the lead's place in line, and the header says "reviewed today 07:52", or the day when it was earlier, in your time.
- Matches the mock-up as far as the tests show. Today's after pictures show F180 after you signed it off, so it has no plate. No other card waiting for sign-off has a message since its review, so no live page shows a plate to compare.

### 2. How to test it yourself
1. On your phone, open Planning and a card waiting for sign-off (F380, say). Under its title, the plate reads "Nothing since the review: it waits for your sign-off." and the header gives the day of its review (16 Dec), not "today".
2. Send it a short question. The plate adds a dashed "You wrote" line with the lead's place in line under it, and the Sign-off line says your message waits for the lead.
3. Once the lead answers, its line shows its first sentence only. With no drafts, the plate says "The review stands: an answer only, nothing new to approve.", and "Read the reply ↓" scrolls to the answer.
4. If the answer brings a replan, tap Replan on its line: it opens the replan's page. Approve it, and the plate says the replan's tickets are built before you can sign off.

### 3. Done when, as of now
- **Your check:** on a phone, a card the lead answered after its review shows that reply, its drafts and their state without scrolling. F180 showed this before you signed it off; no card waiting today has a reply since its review.
- **Met:** a ripe card with no message since its review says "Nothing since the review" (tests).
- **Met:** a reply with no drafts says the review stands (tests).

### 5. Decisions made along the way
- **An earlier reply's drafts stay on its line, marked "replaced by a newer reply".** The plan only listed each reply's drafts. Without this, an older line would show drafts that no longer count as open. *Lead, f382-05.*
- **Approved drafts stay on their reply's line.** The developer had dropped approved and rejected drafts. D2 asks for every draft with its state, and the approved replan is what says the review no longer stands. *The review.*
- **"Today" is your local day.** The fix compared the server's UTC days, so a review just after your midnight read as yesterday's date. *The review.*

### 6. What next
- **Factory:**
  > Simpler: in factory_dashboard/thread.py, thread_page's own query for the open star request repeats planning._open_star_requests; call that instead and drop about 7 lines.
  > The desk's To sign off row could say "the lead replied since the review" when it did, from the same since-the-review data, so I know before opening the card.
  > A checkpoint on a ticket that builds a case from the card's Done when should open that card's live page and compare it with the Done when, not only read the diff.
  > A ticket that asks for a test in another time zone should fail its gate when no test in its diff uses the paris or london fixture, as f382-09's didn't.

### 7. Left for later
- "Read the reply ↓" lands on the runner's "Approved by the owner" note when that is the lead's latest message, and the plate counts the note as a reply. That follows D4, and the note is still news. Not worth a run.

### 8. How the work went
- Both local fixes merged on the first try, but each left a test that would pass without its change. f382-08 tested only a first sentence too long to fit. f382-09 skipped the other-time-zone test its ticket asked for, and that hid a date bug. The review added both tests and watched the zone one fail on the merged code. The quoted plant above turns the time-zone part into a check.
- f382-10 went to the local model three times, about 2.3 hours in all (one timeout, two failures). Sonnet then finished it in 4 minutes.

### 9. What clogged the factory line
- f382-10: about 2.3 hours of local attempts, then about 4.3 hours waiting for the last try (09:42 to 14:00). Fix: send a ticket that changes a function's signature and its template together to Sonnet from the start.

<!-- runner report -->
<!-- /runner report -->

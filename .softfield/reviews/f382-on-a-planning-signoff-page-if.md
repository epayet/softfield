# Review: F382, Say at the top of a card waiting for sign-off what happened since its review

- **Status:** review round 1: the review fixed the blocking finding; three small fixes are queued (f382-08 to f382-10).

## Sign-off sheet

### 1. What changed
- A card waiting for your sign-off now opens with a "Since the review" plate under its title: your messages and the lead's replies since the review, with their times and the drafts each reply brought, each a link with its state.
- One "Sign-off" line says whether the review still stands: nothing since it, your message waiting, a replan approved or still open, new drafts to approve, or an answer only. "Read the reply ↓" jumps to the lead's latest message.
- The review fixed the main case: an approved replan dropped off its line and the plate said "an answer only". F180 now says "The replan was approved: its tickets are built before you can sign off."
- Matches the mock-up, except three things being fixed: lines are cut mid-word instead of at the first sentence, the header always says "today", and a waiting message doesn't show the lead's place in line yet. The pictures were taken before the review's fix, so they still show the wrong "answer only" line.

### 2. How to test it yourself
1. On your phone, open Planning → F180, The factory's memory. Without scrolling, the plate shows your 10:18 message, the lead's 12:24 reply with Mock-up and Replan marked approved, and "The replan was approved: its tickets are built before you can sign off."
2. Tap Mock-up on the 12:24 line: it opens the mock-up's page.
3. On a card waiting for sign-off, send a short question. The plate adds a dashed "You wrote" line, and the Sign-off line says your message waits for the lead.
4. Once the lead answers without drafts, the plate says "The review stands: an answer only, nothing new to approve.", and "Read the reply ↓" scrolls to the answer.

### 3. Done when, as of now
- **Your check:** on a phone, F180 shows without scrolling that the lead replied at 12:24 with a new mock-up and replan. The live page shows both, approved, since the review's fix.
- **Met:** a ripe card with no message since its review says "Nothing since the review". The tests cover it; no live card shows this case today.
- **Met:** a reply with no drafts says the review stands (tests).

### 5. Decisions made along the way
- **An earlier reply's drafts stay on its line, marked "replaced by a newer reply".** The plan only listed each reply's drafts. Without this, an older line would show drafts that no longer count as open. *Lead, f382-05.*
- **Approved drafts stay on their reply's line.** The developer had dropped approved and rejected drafts. D2 asks for every draft with its state, and the approved replan is what says the review no longer stands. *The review.*

### 6. What next
- **Factory:**
  > Simpler: in factory_dashboard/thread.py, thread_page's own query for the open star request repeats planning._open_star_requests; call that instead and drop about 7 lines.
  > The desk's To sign off row could say "the lead replied since the review" when it did, from the same since-the-review data, so I know before opening the card.
  > A checkpoint on a ticket that builds a case from the card's Done when should open that card's live page and compare it with the Done when, not only read the diff.

### 7. Left for later
- On F180, "Read the reply ↓" lands on the runner's 23:27 approval note, which the plate also calls a lead reply. That follows D4 (the lead's latest message), and the note is still news. Not worth a run.

### 8. How the work went
- Three checkpoints read the since-the-review code and none saw that approved drafts were dropped. Two tests even asserted that wrong rule. One look at F180's live page showed the problem at once, because its replan was approved. The quoted plant above turns this into a check.
- The plate ticket took two local attempts and a last try, about 3.5 hours, before going to the lead. The lead then finished it in 8 minutes.

### 9. What clogged the factory line
- f382-02, the plate: about 3.5 hours of local attempts on 11 December (one timed out, one failed, then a final try timed out). The escalation then waited about 3.4 days for the lead. Fix: send a ticket that is mostly new page layout and CSS checked on a phone to the lead from the start.

<!-- runner report -->
<!-- /runner report -->

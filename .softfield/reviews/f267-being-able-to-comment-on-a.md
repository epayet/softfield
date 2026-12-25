# Review: F267, Add notes to a thread while the lead is still writing its reply

- **Status:** reviewed on 2026-12-25 (round 1); waits for the owner's sign-off.

## Sign-off sheet

### In short
You can write on a thread at any time, and every note waiting when the lead starts on it is answered in one reply.
It matches its plan and mock-up, after one fix in this review.

### 1. What changed
- While the lead owes you a reply, the thread keeps its message box, as a striped "Add a note" plate with an "Add note" button.
- A note sent while the lead writes shows at once, dashed: "Sent · the lead reads it after this reply". Edit and Cancel it work until the runner takes it.
- Several notes waiting on one thread get one job and one reply. The lead reads them in the order you sent them, each with its comments on the points.
- If a Claude limit stops that reply, or you skip it, its notes wait with it. A note sent after it started gets the next reply.

The pictures were taken with no reply owed, so they show the ordinary box and not the new plate. The plate's words, stripe and corner marks match the mock-up in the code and the browser tests.

### 2. How to test it yourself
1. On your phone, open a card on Planning and send the lead a message.
2. When the page says "the lead is writing this reply", check that the "Add a note" box is there, and add two notes.
3. Both show dashed. Edit one of them.
4. Wait for the first reply, then the next one: a single reply should answer both notes, with the edited words.
5. Once nothing waits, check that the box says "Send" again and the points have their "Comment…" boxes back.

### 3. Done when, as of now
- **Met:** the box stays while the lead writes, with the planned label and button (page and phone-size browser tests).
- **Met:** the note shows at once, dashed, with its words, and can be edited or cancelled (tests).
- **Met:** three waiting notes get one job and one reply, and the lead is given all three (test with a stand-in for Claude; no real thread has had several notes since the merge).
- **Met:** the points have no comment boxes while a reply is owed (tests).
- **Your check:** the whole round on a real thread, on a phone too (steps 1 to 5).

### 5. Decisions made along the way
- **A reply that resumes after a limit or a skip answers only the notes it started with.** Its session never saw a later note, so closing that note would have lost it. *The lead, on f267-01.*
- **Notes joined to a stopped reply wait for it.** They no longer run as jobs of their own; "Run this now" on one of them answers that another job of its card goes first. *The review.*
- **"Plant and build" and the fast lane apply to the whole reply.** If the plant's first message asked for them, notes answered with it don't cancel them. *The lead, on f267-01.*

### 6. What next
- **Factory:** the notes now travel together; what is left is what the page says around them.
  > When my message is still in line and the lead hasn't started, the "Add a note" box should say the note goes in the same reply; "after this reply" is only true while the lead is writing (`factory_dashboard/templates/thread.html`).
  > When a second reply follows quickly because I added a note while the lead was writing, keep the reply before it unfolded too, so I read both without opening "Earlier in this thread".
  > On a reply that answers several of my notes, say so at its top ("answers your 3 notes"), so I can see that none was missed.
  > When a card has a page ticket that promises something its runner ticket does, make the ticket check ask for `depends_on` between them, so the page never says it before the runner does it.
  > Simpler: in runner/planner_job.py, `_setup_said` and `run_planner` each look up the runner's message or the owner's request with the same lines; make both use one function, about 12 lines less.

### 7. Left for later
- Changing a reply while it is being written is not planned (D3): your note is read right after.

### 8. How the work went
- The page was merged on 18 November and the runner's half on 25 December, so for five weeks the box promised one reply for all notes while each note still got its own. F275 went the same way; the check suggested above would stop it.
- The tests covered a limit stopping a reply but not your skip, which leaves the notes open in the same way. The review added that test.

### 9. What clogged the factory line
- The page ticket cost the local model 70 minutes in three failed attempts, before an escalation finished it in 24. The lead added a note on this kind of ticket to the developer's notes.
- The runner's ticket took 6 minutes to do, after five weeks in the queue.

<!-- runner report -->
<!-- /runner report -->

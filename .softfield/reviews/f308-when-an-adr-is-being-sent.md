# Review: F308, A sent-back proposal keeps its comments in sight and takes more notes

- **Status:** review round 1 done on 2026-12-26; six findings, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
After Send back, the review page keeps your comments and notes in sight and takes more notes until the lead replies.
It does what the plan says, with two small differences from the mock-ups (under 1).

### 1. What changed
- What you sent stays: each comment under its point, your notes in the review box, dashed until the runner takes them, solid after. It shows as soon as you press Send back.
- A note on the whole proposal goes with Send back. It folds behind "Note…", so Approve follows the count again; a folded note with words shows a yellow mark.
- "Add a note" is there until the lead replies, and says whether the note joins this reply or is read after it.
- Two differences from the mock-ups: on a wide screen the opened note sits above the buttons, not under Note…, and once taken the page says "Sent back" under the note box, not above it. The card's after pictures show an already replaced proposal, so none of this is on them; I checked the waiting and taken pages in phone pictures from the test data.

### 2. How to test it yourself
1. On your phone, open a proposal waiting for you in Planning. Comment on two points, tap Note…, type a note, and tap Note… again: it shows its mark.
2. Press "Send 2 changes and a note back": your words are there at once, dashed.
3. Type in "Add a note" and press Add note: it appears under the first.
4. Reload once the runner has taken it: the same words are solid, and Add a note is still there.
5. When the lead has replied, check that its reply answers the comments and both notes.

### 3. Done when, as of now
- **Met:** after a reload, both comments show under their points and the note in the review box, dashed (tests).
- **Met:** a note added while it waits shows at once under the first (browser test).
- **Met:** once taken, the same words are solid and Add a note stays until the lead replies (tests).
- **Your check:** one reply that answers the comments and both notes. F267 built that part; no send-back has been made since Add a note was merged.
- **Your check:** the whole round on your phone.

### 5. Decisions made along the way
- **The page reloads itself after Send back.** Before, your words vanished from it until you reloaded. Drawing them in place would have been a second copy of what the server draws. *The review.*
- **"After this reply" shows only while the lead is writing.** The ticket showed it once the runner had taken the send-back, but notes still join the reply then, often for hours. *The review.*
- **On a phone, the review box stops sticking to the bottom after Send back.** With your notes in it, it would cover the points. *The developer, on f308-03.*

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: in `factory_dashboard/templates/proposal.html`, nine buttons each carry the same line that marks the review box as on its way; let one listener on the page do it for every button that sends a request, about 8 lines less.
  - A feature idea:
    > When the lead replies while I have a sent-back proposal open, let the review page tell me and link to the new proposal, so I don't have to reload to find out.

### 8. How the work went
- The "after this reply" words were wrong twice. The checkpoint took "the runner has it" to mean "the lead is writing", and its fix ticket spread that to the label. In 12 of the last 20 send-backs, more than 10 minutes passed between the two.
- The phone needed three fix tickets, and its layout check still skipped the sent-back page, where this review found the page 1 px too wide. That page is now checked too, waiting and taken.

### 9. What clogged the factory line
- Add a note was planned on 26 November and built on 26 December. It depended on F267's lead ticket, which ran only on 25 December.

<!-- runner report -->
<!-- /runner report -->

# Review: F311, Undo a wrong merge in one press, and the lead merges less

- **Status:** reviewed on 2026-12-25 (round 1); waits for the owner's sign-off.

## Sign-off sheet

### In short
A wrong merge is undone with one button on either card's page, and the lead is now told to merge only cards that ask for the same thing.
It matches its plan and mock-up, after three fixes in this review.

### 1. What changed
- Every merge shows "Not a repeat: split it back", on the page of the card merged away and on the kept card's. Pressed, it turns at once into a dashed "Splitting back at the runner's next pick".
- At that pick, with no Claude job, the card comes back as it was, with its own thread open, and its notes leave the kept card. If the kept card has drafts, the lead is asked to check they still fit.
- The lead's instructions now say that a card which only leads into, builds on or relates to another is named in a point, not merged.
- The "Comment…" boxes that went nowhere are gone from a merged-away card's page.

Matches the mock-up, except that the kept card's button carries the full words "Not a repeat: split it back", as the plan's text asks. The pictures were taken before this review's fixes, so they still show stray corner marks on the hint.

### 2. How to test it yourself
1. Plant two related but different ideas and ask the lead about both. It should name the other card in a point and merge nothing.
2. For a merge to undo, plant the same idea twice in different words and let the lead merge them.
3. On your phone, open either card's page and press "Not a repeat: split it back". The dashed words replace it at once, and are still there after a reload.
4. After the runner's next pick, reload: both threads say the card was split back, and it is on the board again with its notes.
5. Write a message on the card that came back: the reply comes on its own thread.

### 3. Done when, as of now
- **Met:** the button is on both pages of a merge, and the dead comment boxes are gone (read on the live pages of F307 and F180).
- **Met:** a press shows the dashed words at once, and they stay after a reload (browser tests).
- **Met:** the card, the board, both threads and the kept card's notes are put back, and the lead is queued only when there are drafts (tests on a test project; no real merge has been split yet).
- **Not yet:** a reply that names a related card instead of merging it. The instruction is in place and tested as text, but no reply since then has met the case.
- **Your check:** the whole round on a real merge, on a phone too (steps 2 to 5).

### 5. Decisions made along the way
- **The button says which merge to undo.** F107 is one number used for two cards, merged into F73 and F95; the plan's "latest merge" would have split the wrong one from F73's page. *The review.*
- **No button when the number has a card again.** F65 was merged into F62 and its number was used again, so the runner would always refuse that split. *The review.*
- **When the merge's own card was merged on, the notes stay where they ended up.** F24 went into F16, then F16 into F51: splitting F24 brings its card back but leaves its text in F51. *The lead, on f311-02; kept by the review.*
- **The corner marks left every small hint, on all pages.** They belonged to the set-aside ticket's plate and had spread to all hint text. *The review.*

### 6. What next
- **Factory:** the split works from the page; what is left is what the page says afterwards, and the question that started this card.
  > When a split is done or refused while I'm on the kept card's page, update the "Merged here" lines in the header by themselves and say why if the runner refused it; today "Splitting back" stays until I reload (`readThread` in `factory_dashboard/templates/thread.html`).
  > How does one mould their taste in the factory? I asked it on F180, which was then planned as the factory's memory, so plan the taste question on its own, starting from what the Memory page does today.
  > When the lead names a related card in a point instead of merging it, show the two cards as related on both their pages, so I can go from one to the other.
  > Simpler: in runner/requests.py, `_send_back` writes, finds and finishes its message with the same lines as the new `_tell_the_lead`; make it call that one, about 8 lines less.
  > Simpler: runner/planner.py and factory_dashboard/merges.py each keep their own pattern for a merge's heading; keep one in the planner and use it in both, about 5 lines less.

### 7. Left for later
- Editing a card's notes in place isn't part of this card, by plan: once split back, you write on its own thread.
- Splitting F307 now would bring back a card whose question F180 has already built, so it isn't a useful one to test on.

### 8. How the work went
- All three tickets passed at the first attempt, in 17 minutes of agent time.
- The tests held one tidy merge. The two faults in the split only showed on the live pages, where old card numbers had been used twice.

<!-- runner report -->
<!-- /runner report -->

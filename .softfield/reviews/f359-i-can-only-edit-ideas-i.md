# Review F359: Edit a waiting idea or message as often as you like, not just once

**Status:** round 1: two fix tickets queued (f359-05, f359-06)

### 1. What changed
- An idea waiting in Coming seeds can be edited again after a saved edit: its row keeps its dashed orange edge, says "Tap to edit again", and its box holds your latest words.
- A message waiting on a planning thread keeps Edit and Cancel it after a saved edit, its box holding the edited text. Cancelling still closes both for good.
- Matches the mock-up, except that an edited idea's row is drawn open on every refresh (the mock-up drew it open to show the box); f359-05 draws it folded until you tap it. The after pictures show no Coming seeds and no waiting message: the live data had none.

### 2. How to test it yourself
1. On your phone, open Planning, plant a note with Plant, and before the runner's next pick tap its row in Coming seeds, change the words and press Save.
2. The row turns dashed orange with "changed · planting at the runner's next pick" and "Tap to edit again"; tap it, change the words again, Save.
3. At the runner's pick, open the new card: its note is your second edit.
4. On a card's thread, send a message, press Edit, Save, then Edit again: the box holds your edited text.
5. Press Cancel it on either: the row is struck through and no longer opens.

### 3. Done when, as of now
- **Met:** after a saved edit, the plant's row still opens, its box holding the latest words, and Save sends another edit (the browser test of a second Save comes with f359-05).
- **Met:** a message waiting on a thread keeps its Edit button after a saved edit, its box holding the latest words.
- **Met:** the row keeps its dashed orange edge while an edit is on its way; a cancelled one stays closed and struck through.
- **Your check:** at the runner's pick, the last edit's words are the ones planted or sent (the runner already applies edits oldest first, unchanged here).

### 5. Decisions made along the way
- **An edited idea's row is drawn folded, not open.** The live refresh every 5 s drew it open again each time, so it couldn't be folded, and "Tap to edit again" sat over an open box. The other option was keeping it open as the mock-up showed it. *The review, f359-05.*
- **A "too late" change keeps its closed row, like a cancel.** The card only spoke of cancels; there is nothing left to edit once the runner has taken the idea. *Developer, f359-01.*

### 6. What next
- **Factory:**
  > When I edit a waiting idea again, keep the words I first planted under a fold on its row, so I can go back to them before the runner takes it.

### 7. Left for later
- An idea edit whose words won't read (the dashboard never sends one) opens with an empty box while its title falls back to the original; not worth a run.

### 8. How the work went
- f359-01 (difficulty 2) cost the local model 70 minutes over two failed attempts (no edit in 20 minutes, then failing tests) before Sonnet did it in 5 minutes for $0.17; F367's card already covers stopping a slow local attempt earlier.
- The escalated fix copied the whole idea editor into a second branch, and two developers loosened exact test assertions into `in` checks to get green; neither checkpoint caught it. f359-05 and f359-06 put one row and exact checks back.

### 9. What clogged the factory line
- 70 minutes on f359-01's two local attempts before escalation: F367 (stop a local attempt writing too slowly) is the fix.

<!-- runner report -->
<!-- /runner report -->

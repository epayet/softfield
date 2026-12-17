# Review F359: Edit a waiting idea or message as often as you like, not just once

- **Status:** done, signed off by the owner on 2026-12-17.

**Status:** round 2: both fixes in, no findings left open; waiting for your sign-off

### 1. What changed
- An idea waiting in Coming seeds can be edited again after a saved edit: its row keeps its dashed orange edge, says "Tap to edit again", and opens on a box holding your latest words.
- A message waiting on a planning thread keeps Edit and Cancel it after a saved edit, its box holding the edited text. Cancelling still closes both for good.
- An edited idea's row now stays folded until you tap it, even through the page's refresh every 5 seconds.
- Matches the mock-up, except that the edited row is drawn folded (the mock-up drew it open to show the box). The after pictures show no Coming seeds and no waiting message: the live data had none.

### 2. How to test it yourself
1. On your phone, open Planning, plant a note with Plant, and before the runner's next pick tap its row in Coming seeds, change the words and press Save.
2. The row turns dashed orange with "changed · planting at the runner's next pick" and "Tap to edit again", and stays folded; tap it, change the words again, Save.
3. At the runner's pick, open the new card: its note is your second edit.
4. On a card's thread, send a message, press Edit, Save, then Edit again: the box holds your edited text.
5. Press Cancel it on either: the row is struck through and no longer opens.

### 3. Done when, as of now
- **Met:** after a saved edit, the plant's row still opens, its box holding the latest words, and Save sends another edit (browser-tested for a note and for a titled idea).
- **Met:** a message waiting on a thread keeps its Edit button after a saved edit, its box holding the latest words, also with two edits open at once.
- **Met:** the row keeps its dashed orange edge while an edit is on its way; a cancelled one, or one that came too late, stays closed.
- **Your check:** at the runner's pick, the last edit's words are the ones planted or sent (the runner already applies edits oldest first, unchanged here).

### 5. Decisions made along the way
- **An edited idea's row is drawn folded, not open.** The live refresh every 5 s drew it open again each time, so it couldn't be folded, and "Tap to edit again" sat over an open box. The other option was keeping it open as the mock-up showed it. *The review, f359-05.*
- **A "too late" change keeps its closed row, like a cancel.** The card only spoke of cancels; there is nothing left to edit once the runner has taken the idea. *Developer, f359-01; the lead made it a flag on f359-05.*

### 6. What next
- **Factory:**
  > When I edit a waiting idea again, keep the words I first planted under a fold on its row, so I can go back to them before the runner takes it.

### 7. Left for later
- An idea edit whose words won't read (the dashboard never sends one) opens with an empty box while its title falls back to the original; not worth a run.

### 8. How the work went
- The escalated f359-01 copied the whole idea editor into a second branch, and two developers loosened exact test assertions into `in` checks to get green; neither checkpoint caught it. f359-05 and f359-06 put back one row and exact checks, and the template is 22 lines shorter.
- f359-05's browser test waited for a class the row already had, so its next click shut the old row; three local attempts hunted a template bug that wasn't there. The lead finished it and added the lesson to `.softfield/developer.md` (wait for something only the redraw brings).

### 9. What clogged the factory line
- f359-01's two local attempts took 70 minutes before escalation, and f359-05's three failed: F367 (stop a slow local attempt earlier) is the fix.
- f359-06 took Sonnet three attempts and 94.5 minutes for exact test text; the developer note above on reading what a test got, rather than reasoning about it, applies.

<!-- runner report -->
<!-- /runner report -->

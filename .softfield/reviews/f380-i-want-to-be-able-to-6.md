# Review: F380, plant and build in the fast lane, from a Plant box that stays simple

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** the fast lane on review ideas, added after your message of 17 December, is reviewed (round 1): five should-fix findings and one nit fixed by the review, one nit left as a plant. Ready for sign-off.

### In short
You can now plant a review's idea in the fast lane from its own plate, as you can from the Plant box.
It matches its plan and mock-up, after this review fixed how the lane was drawn and two faults in the plate's buttons.

### 1. What changed
- **New: a Fast lane switch on every idea you can plant,** in reviews, on a card's page and in weekly reports. It starts off, and the four buttons then work as before.
- **New: with it on,** the first two buttons read "Ask · fast lane" and "Build · fast lane" in the lane's stripe, and Plant is off. Once pressed, the plate says "On its way · fast lane", after a reload too.
- **From the first review:** the Plant box's Ask the lead, Build or Just plant, its Fast lane switch and its single send button.
- Matches the mock-up after the review's fixes. The after pictures were taken before them, so they show the switch too wide; none shows it switched on.

### 2. How to test it yourself
1. On your phone, open the F121 thread in Planning, then "Ideas from this review". Idea 3 is still unplanted and shows the Fast lane switch.
2. Tap **Fast lane**: two buttons turn striped and Plant goes grey. Tap it again: the buttons are as before.
3. Turn it on, tap **Edit first** and change a word: Plant stays grey.
4. On an idea you want built, tap **Build · fast lane**: the plate says "On its way · fast lane", and still does after a reload.
5. After the runner's next pick, the new card's thread is starred. Once its plan is approved on its own, the card is first on the board.

### 3. Done when, as of now
- **Met:** the Plant box's lines (Build and Ask with the lane, the tag in Coming, the held plan's words, Just plant's calmer look, and what the other choices send), as in the first review. You have since planted several notes in the fast lane from it.
- **Your check:** a review's idea planted with Build · fast lane gets its reply next and goes first on the board. The press and what it sends are tested in the browser, and the runner treats it as a Plant box note, but no real idea has been planted this way yet.

### 5. Decisions made along the way
- **An idea on its way keeps saying "fast lane" after a reload.** The plan only asked for it at the press, and the words would have gone until the runner's next pick. *The review.*
- **A "Simpler:" idea has no Fast lane switch.** It joins a clean-up card with other lines instead of getting a plan of its own. *The lead, on F398.*

### 6. What next
- **Factory:**
  - Small fixes seen on the way:
    > On a weekly report, an idea's plate doesn't show its dashed "on its way" edge or its fast lane edge, because .report-read .idea in factory_dashboard/static/dashboard.css draws its own borders over them: drop those border lines so a report's plates look like a review's.
    > On /planning on a phone, the floating Bottom plate covers part of the Plant box, its send button in the latest picture: keep the plate clear of the box, or hide it while the box is on screen.
    > Simpler: in factory_dashboard/static/idea.js, memoryAskSend builds the quoted line again as memoryAsk does and closes the box again as memoryAskCancel does; share one function for each, about 15 lines less.
  - The pictures can't show a state that needs a tap:
    > Let a card's before and after pictures include a tap first (this switch on, this fold open), so a review sees the state the mock-up draws and not only the page as it opens.
  - A ticket that only tightens tests held this card for days (see 9):
    > When a card's last ticket only tightens tests after a checkpoint and has to wait for the lead, let the milestone's review do it instead of holding the review back.

### 8. How the work went
- The local model built the switch and both follow-ups at the first attempt, but the switch also changed the words on the Memory page's plates, which share its code. The Memory tests only checked that a line showed, not what it said.
  > Remember (engineering): When a change touches a function that several pages share, test what each of those pages shows, word for word, because a check that something is visible passes when its words are wrong.
- The two checkpoints found the missing stripe and the thin tests, and missed the six points this review fixed. Three of those were drawing differences that measuring against the mock-up shows; the tests now measure them.

### 9. What clogged the factory line
- **The last ticket, tests only, waited five days** (19 to 24 December) for the lead, then took under 2 minutes. Its fix is the last plant under 6.

<!-- runner report -->
<!-- /runner report -->

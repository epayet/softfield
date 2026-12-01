# Review: F320, a floating Top button, in the factory look, on every long page

**Status:** round 1 of 3: one fix ticket (f320-02) to run, then round 2.

### 1. What changed
- On every dashboard page, once you're more than a screen down, a Top plate shows at the bottom right: hazard stripe, notched corner, a yellow double chevron above the word "Top". One press takes you back up, smoothly (or at once if your phone asks for less motion).
- It stays hidden on short pages and on the floor's map. It goes again once you're back within half a screen of the top.
- Not yet right: the plate can cover the board's "Send new order" button just after a drag, and on a long thread on a computer it can go off the screen. Ticket f320-02 fixes both before sign-off.
- The pictures were taken at the top of each page, where the plate is hidden as designed, so they can't show it. Going by the code and the tests, the plate now matches the mock-up's bolder version. The review fixed the build's layout, which put the chevron and the word side by side with "Top" spilling out of the plate.

### 2. How to test it yourself
1. On your phone, open the Board, tap Planted and scroll to the last cards: the Top plate shows at the bottom right. Press it: you're back at the stage plots.
2. Scroll down again and drag a card: the plate moves up above the order bar and doesn't cover "Send new order" (after f320-02).
3. Open a long thread (F305) and scroll down to the Send box, then further, to "Earlier in this thread": the plate stays on the screen, above the Send box while it's pinned.
4. Open Projects: the plate never shows.
5. Do 1, 3 and 4 again on the computer.

### 3. Done when, as of now
- **Met:** a Top plate on every page through `base.html`, shown past one screen, hidden on the map page (D1, D2).
- **Met:** a press goes to the top, at once under reduced motion (D3).
- **Not yet:** it sits above the order bar, the thread's dock and the floor's card sheet, and never covers a button (D4). Ticket f320-02.
- **Met:** the look is the mock-up's bolder version, a `<button>` labelled "Back to the top", 56 × 64 px, existing tokens only (D5, after the review's fix).
- **Your check:** how the plate looks and feels on your phone.

### 5. Decisions made along the way
- **It shows past one screen and only goes again above half a screen.** Without that gap it would flicker on and off for someone scrolling around the one-screen line. *Developer, f320-01.*
- **No fade.** It appears and goes at once, which also covers reduced motion. D2 asked for a short fade, but the plate doesn't blink, and a fade wasn't worth a run. *Developer, f320-01; kept by the review.*
- **Its script is a block of its own, after the button.** The f42-02 script runs in the page's head, before the button exists. The board test that counts the page's scripts went from 2 to 3. *Developer, f320-01.*

### 6. What next
- **Factory:**
  > Long-pressing the Top plate on the board opens the stage plots as a small menu, so you can switch stage from deep in Planted without scrolling at all.

  > Make the developer's browser-test advice in runner/instructions say to assert what is drawn (is_visible, boxes) rather than an attribute like hidden, since F320's tests passed while checking only the attribute.

### 8. How the work went
- The local model built the whole ticket in one attempt, but it didn't copy the mock-up's plate rules. Its tests checked attributes and timings that can't fail, so a reduced-motion test passed against a smooth scroll. The review rewrote them to test what is drawn and when.
- The ticket asked for the dock "when it is stuck at the bottom", but its Done when didn't say so, and the build counted the dock everywhere. Positioning rules that depend on the page's state need their own Done-when line.

<!-- runner report -->
<!-- /runner report -->

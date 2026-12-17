# Review: F320, a floating Top button, in the factory look, on every long page

- **Status:** done, signed off by the owner on 2026-12-17.

**Status:** round 2 of 3: ready for sign-off. f320-02 fixed the plate's place above the bottom bars, and the review fixed one case it missed.

### 1. What changed
- On every dashboard page, once you're more than a screen down, a Top plate shows at the bottom right: hazard stripe, notched corner, a yellow double chevron above the word "Top". One press takes you back up, smoothly, or at once if your phone asks for less motion.
- It moves up above whatever covers the bottom of the screen: the board's order bar (from the moment you drop a card), the Send box pinned on a phone thread, and the floor's card sheet. It stays on the screen when a Send box scrolls away above it.
- It stays hidden on short pages and on the floor's map. It goes again once you're back within half a screen of the top.
- The pictures are full pages taken from the top, where the plate is hidden as designed, so they can't show it. Going by the code and the tests, it matches the mock-up's bolder version.

### 2. How to test it yourself
1. On your phone, open the Board, tap Planted and scroll to the last cards: the Top plate shows at the bottom right. Press it: you're back at the stage plots.
2. Scroll down again and drag a card to a new place: the order bar shows, and the plate moves up at once without covering "Send new order".
3. Open a long thread (F305) and scroll down to the Send box, then further, to "Earlier in this thread": the plate sits above the Send box while it's pinned, and stays on the screen after that.
4. Open Projects: the plate never shows.
5. Do 1, 3 and 4 again on the computer.

### 3. Done when, as of now
- **Met:** a Top plate on every page through `base.html`, shown past one screen, hidden on the map page (D1, D2).
- **Met:** a press goes to the top, at once under reduced motion (D3).
- **Met:** it sits above the order bar, the thread's dock and the floor's card sheet, and never covers their buttons (D4, after f320-02 and the review's fix).
- **Met:** the look is the mock-up's bolder version, a `<button>` labelled "Back to the top", 56 × 64 px, existing tokens only (D5).
- **Your check:** how the plate looks and feels on your phone.

### 5. Decisions made along the way
- **It shows past one screen and only goes again above half a screen.** Without that gap it would flicker for someone scrolling around the one-screen line. *Developer, f320-01.*
- **No fade.** It appears and goes at once, which also covers reduced motion. D2 asked for a short fade, but the plate doesn't blink, and a fade wasn't worth a run. *Developer, f320-01; kept by the review.*
- **A box counts as covering the bottom only while it reaches the window's bottom edge.** The plate rides the top of a Send box that is scrolling in from below, and stops 12 px below the window's top if that box is taller than the window. *f320-02 and the review.*

### 6. What next
- **Factory:**
  > Long-pressing the Top plate on the board opens the stage plots as a small menu, so you can switch stage from deep in Planted without scrolling at all.

  > Make the developer's browser-test advice in runner/instructions say to assert what is drawn (is_visible, boxes) rather than an attribute like hidden, since F320's tests passed while checking only the attribute.

  > Take each card's after pictures scrolled two screens down as well as from the top, when the card adds something that only shows after a scroll, so the review can compare it with the mock-up.

### 8. How the work went
- f320-02's local model built the fix right but timed out three attempts on one test: it made the page taller to pin the phone Send box, though a sticky box only sticks inside its parent. The escalation fixed the test and wrote that into the developers' notes (note 8).
- The finished fix then sat two weeks as a commit, because the escalation's decision went to the wrong run folder. F331 already fixes this (second time, after f256-02).
- Positioning rules need a test at the edges as well as the usual case: neither round's ticket tried a cover taller than the window. The review added that test.

### 9. What clogged the factory line
- 13.5 h: f320-02's escalation waited for a Claude limit (1 Dec 13:56 → 2 Dec 03:27), then lost its finish decision to the new run's folder and blocked the ticket. Fix: F331.
- 14 days: the replan to land finished commit `79614d42` was approved on 2 Dec but waited in the queue until 16 Dec. A lead ticket that only lands finished work could go to the front of the queue.

<!-- runner report -->
<!-- /runner report -->

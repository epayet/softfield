# Review: F391, the Top plate turns into Bottom near the top of a long page

- **Status:** done, signed off by the owner on 2026-12-17.

## Sign-off sheet

### 1. What changed
- At the top of a long page (the board with Planted's 109 cards, a long thread), the floating plate at the bottom right now says **Bottom**, chevrons pointing down. A press takes you to the end of the page.
- Once you're more than a screen down it's the **Top** plate again. It turns back into Bottom only when you're within half a screen of the top, so it never flickers in between. Short pages still show no plate at the top.
- Matches the mock-up, except the plate is 66 px wide instead of 62 (at 62, "Bottom" sticks out by 3 px). The after pictures are whole-page captures too tall to show the plate; the tests and the live page's HTML were used instead.

### 2. How to test it yourself
1. On your phone, open the board and press Planted. At the bottom right, the plate says Bottom with the chevrons pointing down.
2. Press it: you're at #109 and the plate says Top.
3. Press Top: you're back at the plots and it says Bottom again.
4. Scroll down slowly from the top: the plate changes to Top only after a full screen, and back to Bottom only within half a screen of the top.
5. Open a short page (Agents, for example): no plate at the top. Do steps 1–4 again on the laptop.

### 3. Done when, as of now
- **Met:** at 390 and 1280 px on a long page, the plate shows Bottom at the top (class, word and label), Top past one screen, keeps Top just under one screen, and shows Bottom again within half a screen (tests).
- **Met:** on a page no taller than two screens, the plate isn't drawn at the top (tests).
- **Met:** pressing Bottom reaches the end of the page within 2 px, at once with reduced motion; pressing Top still goes to 0 (tests).
- **Met:** the plate is at least 44 px each way and the page doesn't scroll sideways at 390 px; it stays clear of the order bar (test_board).
- **Your check:** on your phone, the board's Planted stage: Bottom reaches #109, and the wider plate doesn't cover anything you need.

### 5. Decisions made along the way
- **The plate is 66 px wide, not the card's 62.** The review set it back to 62 and measured: "Bottom" in Chakra Petch at today's letter spacing ran 3 px past the edge. *Developer (Claude Sonnet, last attempt), f391-01.*
- **The layout check skips the plate (`data-layout="overlay"`).** The plate now shows at the top of every long page, and a floating plate always lies over some content, so the overlap check would flag it everywhere. Its clearance from the order bar, the dock and the card sheet keeps its own test. *Developer, f391-01.*
- **The tests wait for the page's own scroll handling, not a fixed time.** The plate now shows from the first moment, so "wait until it shows" no longer waited for anything, and a Top press could land while the plate still said Bottom (it failed once in the full run). *The review.*

### 6. What next
- **Factory:**
  > Add a check that fails a dashboard test using `wait_for_timeout`, so browser tests wait for what the page does instead of sleeping.
  > Look at why the local model ran 75 minutes and 3M tokens on f391-01's first attempt before timing out, and stop a difficulty-2 attempt sooner when its tests keep failing the same way.

### 8. How the work went
- The local model spent 95 minutes on a two-file ticket: a 75-minute timeout, then 20 minutes with no edit. Claude Sonnet then finished it in 10 minutes for $0.43. The hard part was the browser tests' scroll timing, not the feature.
- Making the plate show at load quietly broke an older test's wait: it still passed most runs. Only a full run, and reading the unchanged tests around the edited ones, found it.

### 9. What clogged the factory line
- 95 minutes of local attempts on f391-01 (15:23–16:59) before the last attempt went to Sonnet. Fix: the second Factory plant above.

<!-- runner report -->
<!-- /runner report -->

# Review: F434, Before and after pictures can make a tap first

- **Status:** review round 1 done on 2026-12-25; four findings, three fixed by the review and one left as an idea; ready for your sign-off.

## Sign-off sheet

### In short
A card's plan can now ask for a page after a tap or two, and the runner makes them before each picture.
It matches its plan; the card needed no mock-up.

### 1. What changed
- A card's list of pages can name taps by the words on the control: `/planning`, tap "Build", then "Fast lane". Both the phone and the wide picture are taken after them.
- On the card's page, the plate under "Before and after" names the taps. A before whose old page lacked the control says so in a small line under the picture.
- When the new page lacks the control, the after counts as failed and names the words, and the review is told to correct them or report the missing control.
- This card's own after pictures show Build chosen and Fast lane on, on both screens. There is no mock-up to compare them with.

### 2. How to test it yourself
1. Open this card's page on your phone and go to "Before and after": the plate reads `/planning, tap "Build", then "Fast lane"`.
2. Look at After: in the Plant box, Build is chosen and Fast lane is on. Press Wide: the same.
3. Press Before: it shows the same state. That is expected, since this card changes nothing in Planning.
4. Tap the plate's address: Planning opens as it is now, with nothing tapped.

### 3. Done when, as of now
- **Met:** `/planning` with its two taps has after pictures with both on, on a phone and a wide screen.
- **Met:** a control the old code lacks gives a before without that tap, and says so (tests: no real card has had this case yet).
- **Met:** a control the new code lacks makes the after failed, with the words, and the review is told (tests, for the same reason).
- **Met:** a tapped button sends nothing, by a form, a script or a new window, to the app or to another address (tests in a real browser).
- **Met:** a card listing plain addresses gets the same pictures as before (tests).
- **Your check:** the plate on this page. It only shows once this sheet is stored, so the review read its code and its tests, not the live page.

### 5. Decisions made along the way
- **The tap presses the control itself, not a point on the screen.** It can't land on a link inside the control, and the page doesn't scroll before its picture. *The lead, on f434-01.*
- **A tap that leads to another page makes a failed picture, but a reload of the same page is fine.** Some switches work by reloading. *The lead, on f434-01.*
- **When a review corrects a tap's words in its last round, it says the picture is missing.** New pictures come only before another round until f85-07 is built, and that ticket now knows to change the sentence. *The review.*

### 6. What next
- **Factory:**
  - A small gap:
    > When a line under a card's Before and after says "tap" but isn't written in the form runner/shots.py reads (curly quotes, "and" instead of "then"), tell the review which line, because today the page is pictured without those taps and nothing says so.
  - Older code in a file it touched:
    > Simpler: in `factory_dashboard/card.py`, `shots_panel` and `_shot_pictures` read the list of pictures, build the file names and list the widths by hand; use `read_list`, `picture_file` and `WIDTHS` from `runner/shots.py`, and add the project to each picture's address once, about 10 lines less.
  - A feature idea:
    > Let a card's before and after pictures type words into a box first, as they can now tap, so a review sees the Plant box with an idea written in it and its send button lit.

### 8. How the work went
- All three tickets passed at the first attempt, in about 18 minutes of agents' work.
- The plan knew that corrected words get new pictures only at a next round, but the ticket left it out, so the review's instructions promised too much. Fixed here.

<!-- runner report -->
<!-- /runner report -->

# Review: F283, light up matching cards on the board as you type

> **Status:** round 1 done, ready for your sign-off.

### 1. What changed
- The board's box is now **Find**: typing lights up the cards whose number or title holds every word you typed. The others fade in their places, with no reload, and come back under the pointer, so you can drag a lit card past the ones it jumps over.
- `38` or `f38` lights F38 alone, never F380. Beside the box, "N lit" and **Next ›** take you from lit card to lit card. Each plot says how many of its cards are lit, and on a phone Next › opens the right stage.
- The light stays on through a drag, the ⋯ menu, the developer's view and the 10 s refresh. Esc or × clears it. **Show only these** is the old filter, reload included.
- The pictures show the board with an empty box, so the lit state isn't in them; the browser tests check it. The labels and buttons match the mock-up. The review added the lit card's faint fill, which the build had left out.

### 2. How to test it yourself
1. On the phone, open the board and type `top bar` in Find: the matching cards light up with the words marked, the rest fade, and the plots say "N lit".
2. Press Next › a few times: it opens the stage of the next lit card and brings that card to the middle, then starts again from the first.
3. Type `38`: only F38 lights up. Then drag a lit card above a faded one, press Cancel, and check that it's still lit.
4. Press × in the box: everything comes back. Type `shelf` and press Show only these: the page reloads with only the matching cards.

### 3. Done when, as of now
- **Met:** D1, one box two ways: typing and Enter light cards up without a request; Show only these sends the old form.
- **Met:** D2, what lights up: the key and title only, every word in any order, card numbers matched whole.
- **Met:** D3, how it looks: opacity .28 and .85, the `--lit` edge, glow, tag and marks, "N lit", Next ›, the plots' tags.
- **Met:** D4, it stays on through a drag, a refresh and the developer's view; a reload starts dark.
- **Your check:** how the light looks on your phone, in both themes.

### 5. Decisions made along the way
- **A faded card also comes back when it holds the focus, not only under the pointer.** That way someone using the keyboard, or Next ›, sees what they are on. *Developer, f283-01.*
- **A lit card's plate takes a faint wash, and a bug's stripe stays.** The mock-up drew it and the build had left it out. *The review.*

### 6. What next
- **Factory:**
  > On the board, let Next › also mark the lit card it went to, so I can tell which one I'm on after scrolling around.
  > On the board, remember what I typed in Find for the 10 minutes after a send, so a reload after Send new order keeps the same cards lit.

### 8. How the work went
- Both tickets passed only at their third attempt. The local model lost what it read in the 340-line board.js and the 3,500-line test_board.py; the checkpoint's notes on where `light()` runs and which helpers exist kept f283-02's last attempt short.
- The checkpoint read the light as sound but didn't compare the build with the mock-up's CSS line by line, so it missed the missing fill. A review that has a mock-up should diff its CSS rules against the build.

### 9. What clogged the factory line
- f283-02 took 2 h over three attempts: the first two failed (the first timed out). The test file's size is the cause; F342's split of the board tests is the fix, already planted.

<!-- runner report -->
<!-- /runner report -->

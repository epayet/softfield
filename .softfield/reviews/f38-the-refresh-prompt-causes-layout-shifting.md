# Review: F38, the new-version notice becomes a tag on the top bar

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** the two tickets added since the first review are reviewed (round 1), ready for sign-off.

### In short
A new version no longer moves the page: a small tag shows on the stripe, or the page updates itself and says so.
It does what the plan and both mock-ups ask, after one fix by this review.

### 1. What changed
- **New: a page that updated itself says so.** "✓ Updated 14:09" shows for 15 seconds where the tag hangs, in plate colours, with nothing to press. You had never seen the tag because pages were updating without a word.
- **It waits for you.** If the page updated in a tab at the back, the 15 seconds start when you come back to it.
- **From the first review:** the bar that pushed the page down is a yellow "↻ New version" tag on the stripe. A page you aren't looking at loads the new version by itself, unless you had something half typed.

### 2. How to test it yourself
1. On the laptop, open the Planning page and switch to another tab. After the next merge that touches the dashboard, wait a minute and switch back: "✓ Updated" and the time show on the right of the striped line, then go after 15 seconds. Nothing moves.
2. On the phone, open the Overview and lock it until such a merge. Unlock: the page reloads and shows the same note.
3. Keep the Planning page in front during a merge: within about 10 seconds the yellow "↻ New version" tag shows instead. Tap it: the page reloads, with no "Updated" note.
4. Type a few words in a reply box and switch tabs during a merge. When you come back, your words are still there and the yellow tag shows.

### 3. Done when, as of now
- **Met:** a page in front shows the yellow tag on the stripe, the page under it doesn't move, and a tap loads the new version (browser tests, wide and phone).
- **Met:** a tab at the back already shows the new version when you come back, unless a reply was half typed (browser tests).
- **Your check:** the "Updated" note on your real laptop and phone, steps 1 and 2. The tests only pretend that a tab is hidden.

### 5. Decisions made along the way
- **The 15 seconds count from when you first see the note.** The plan said 15 seconds after the reload; in a tab at the back, the note was gone before you returned. *The review.*
- **A reload you ask for leaves no note, even with the yellow tag showing.** A page being left also counts as hidden for a moment, which would have set the note off. *The lead on f38-02.*

### 6. What next
- **Factory:**
  > When a replan only brings finished work over from a kept branch, run its ticket before the other tickets, so work that is already done doesn't wait for weeks at its card's place on the board.
  > Simpler: in factory_dashboard/templates/base.html, let the theme button's update() listen to themechange and remove the copy of it in the system-theme listener at the top; it saves about 8 lines.
  > The "Updated" note names the last card that changed the dashboard, like "✓ Updated 14:09 · F65", so I know what to look at when I come back to a page.

### 8. How the work went
- The browser tests hid the page before its reload, but the page it loaded counted as visible, so they passed while a real tab at the back lost its note. The new test keeps the page hidden through the reload, and failed before the fix. The note for developers now says so.
- The 1-millisecond test failure that blocked the "Updated" note was mended in one fixture only. The same fault came back in another test file, and F399 then mended it for every test.

### 9. What clogged the factory line
- **The finished "Updated" note waited about 7 weeks,** from 5 November, when the test's clock was mended, to 25 December: its ticket kept the card's place on the board. The first suggestion above is the fix.
- **Failed attempts: about 3 hours.** The local model tried the "Updated" note three times on 3 November before Opus finished it.

<!-- runner report -->
<!-- /runner report -->

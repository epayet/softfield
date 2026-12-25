# Review: F256, the top bar on a wide screen: one line, one height, edges matched

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** the words ticket added after your message of 24 November is reviewed (round 1), ready for sign-off.

### In short
On a computer, every word in the top bar now sits on one line, and Job, On and Project are the same kind of plate.
It matches its plan and mock-up, after this review fixed the project plate's focus ring and long project names on a phone.

### 1. What changed
- **New: the words line up.** The name, the address, the status words and the words in each plate have the middle of their capitals on the row's centre line, in both themes.
- **New: one plate style.** "Job", "On" and "Project" share the same small key and the same value type. A click anywhere on the Project plate opens the list.
- **New on a phone:** the project's name is written in the plates' type, so "softfield" shows whole where it was cut to "soft"; a longer name ends in "…".
- **From the first review:** one row that never wraps, controls of one height, and edges that meet the stripe's. Matches the mock-up.

### 2. How to test it yourself
1. On the computer, in Chrome, Edge or Safari at full width, open the Overview: the name, the address, the status words, "ON" and its time, "PROJECT" and its name sit on one line.
2. While a job runs, look at the "JOB" plate too: its key and its time are on that same line.
3. Click the word "PROJECT", then the name: both open the list. Choose another project: the page reloads with it.
4. Press Tab until the Project plate is reached: a ring shows inside its edge. Then flip to the light theme and look at the row again.
5. On the phone, choose a project with a long name: it ends in "…", and the letters p, y and g are whole.

### 3. Done when, as of now
- **Met:** f256-02 is merged.
- **Met:** at 1280 px, in both themes, every word's capitals have their middle within 1 px of the row's centre, with a job running (browser test).
- **Met:** choosing another project from the plate reloads the page with it (browser test).
- **Your check:** the look on your own screen, in both themes. Firefox may not centre the letters: it couldn't when this was planned, and it then draws the words by their line box, as before.

### 5. Decisions made along the way
- **On a phone the plate has no small arrow.** There is room for about nine letters, and the arrow would have cut "softfield"; the other option was "softf…" with the arrow. *The review.*
- **The focus ring is drawn inside the plate, not around it as in the mock-up.** The plate's cut corner hides anything outside its edge. *The review.*
- **The words a tap on the dot opens on a phone keep their old spacing.** The new centring is for the top row only. *The review.*

### 6. What next
- **Factory:**
  > In factory_dashboard/static/dashboard.css, buttons with a cut corner (.btn.go, .btn.first, .star-btn, .skip-btn) likely never show their keyboard focus ring, because the cut hides anything outside the button; draw the ring inside them, as the Project plate does, and check it with a picture before and after focus.

### 8. How the work went
- The focus ring's test read the style and passed while nothing was drawn. It now compares pictures of the plate.
  > Remember (engineering): A test that something shows on a page checks what is drawn, by a picture or a measurement, not only its style, because a style can be set and still be hidden.
- The local model failed all three attempts, the last by sending the same refused command about 40 times. The developer notes now say to change a refused command (note 12).

### 9. What clogged the factory line
- **Finished work waited 29 days,** from 26 November to 25 December. The runner looked for the lead's answer in the wrong folder and blocked the ticket; F331 has since fixed that. Landing it took under 4 minutes.
- **Three failed local attempts took about 2 hours 20 minutes** before the lead finished the ticket.

<!-- runner report -->
<!-- /runner report -->

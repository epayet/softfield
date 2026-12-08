# F347: Projects page: its script in projects.js, one afterSwap listener

- **Status:** done, signed off by the owner on 2026-12-08.

> **Status:** review round 1 done, one test and one comment fixed by the review; ready for sign-off.

### 1. What changed
- Nothing you'll see: Pause, Archive, Unarchive and Start a project on the Projects page work as before.
- The page's inline script moved into `projects.js`, and the two "redraw once the runner took it" listeners are now one, which picks the plate or the whole section from the request's box.

### 2. How to test it yourself
1. On your phone, open Projects and press Pause on a project: once the runner takes it, only that plate turns to "Paused by you".
2. Drag a project to a new place without sending, then archive another: the archive waits to redraw, and your move stays.
3. Archive a project you don't need: once the runner takes it, it moves to the Archived bay without a reload; Unarchive brings it back.
4. Start a project with a name that already has a folder: Start it is off, with the line under the field.

### 3. Done when, as of now
- **Met:** `projects.html` has no `<script>` block of its own, only the `order.js` and `projects.js` tags, now checked by a test.
- **Met:** one `htmx:afterSwap` listener redraws the plate after a pause or resume, and the section after an archive or unarchive, not while a new order waits unsent. The live database has no request in flight, so the existing browser tests carry this.
- **Met:** the Projects browser tests pass unchanged; only the start form's guard test was rewritten (see 5).

### 5. Decisions made along the way
- **The start form's guard test now fires real bubbling events from inside `#start-sent`.** f347-02's version fired on an element outside the page and passed even with the guard removed. The review checked that the new one fails without the guard. The template check became a test of its own. *The review.*

### 8. How the work went
- Both tickets passed on the first local attempt, but the checkpoint's fix ticket swapped one weak test for another: an event fired on a detached element proves nothing, and the second checkpoint let it through. When a test is there to guard a behaviour, the review now breaks that behaviour once and checks the test fails.

<!-- runner report -->
<!-- /runner report -->

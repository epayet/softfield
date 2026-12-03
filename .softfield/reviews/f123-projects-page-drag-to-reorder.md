# Review: F123, Projects page: drag projects into order, as on the board

- **Status:** done, signed off by the owner on 2026-12-03.

**Status:** round 2 done, ready for your sign-off: every finding is fixed.

### 1. What changed
- On the Projects page you reorder projects as on the board: drag a project by its grip ⠿, or use its ⋯ (Top, Up, Down, Bottom). The number boxes are gone.
- A moved project shows the dashed hazard edge and "moved · was #N · not sent yet"; the bar at the foot says how many moved, with Cancel and Send new order. After a send every project reads "on its way", and you can still move and send again.
- The "on its way" marks now go by themselves within about 10 s of the runner taking the order, without a reload. The page doesn't refresh while you are moving something.
- The board and the Projects page now share one ordering script, so a later list (or a fix to the drag) works the same on both. The board works as before.

### 2. How to test it yourself
1. On your phone, open Projects and drag coucou by its grip to the top: it reads "moved · was #3 · not sent yet" and the bar says "1 project moved. Nothing is sent yet."
2. Drag it back to where it was: the mark and the bar go.
3. Use coucou's ⋯ → Top, then press Send new order: every project reads "on its way · at the runner's next pick", and still does a minute later.
4. Leave the page open until the runner's next pick: within about 10 s the marks go by themselves, coucou stays first, and Pause and Archive on a plate still work.
5. Open the Board and drag a card: it moves and sends as before.

### 3. Done when, as of now
- **Met:** drag to the top, the "moved · was #3" note, the bar's "1 project moved", dragging back, Cancel, and Send making every project "on its way" (browser tests).
- **Met:** the marks go by themselves once the runner takes the order, not before, and nothing is redrawn while a project is moved and not sent (browser tests; the live database has no order waiting now, so the tests stand in for it).
- **Your check:** all of it on your phone, on the five live projects.

### 5. Decisions made along the way
- **The grip and ⋯ stay 44 px wide on the Projects page at every width.** The board narrows them to 26 px at five columns; the Projects page has one column, so there's room to keep them easy to hit. *Developer, f123-02.*
- **The shared send takes extra fields (`subject`)** beyond D5's `Order.send(kind, project, value)`, so the board's Set aside posts through it too and only one script calls `/requests`. *Lead, f123-01-shared-order-script.*
- **The button that makes a grip or ⋯ lives in the shared script.** Both pages had their own copy. *The review.*
- **The list redraws itself every 10 s while an order is on its way, and never while you are moving something.** The send used to show its request until done; the new send lost that, leaving "on its way" until a reload. *The review, built in f123-03, then fixed by the review.*

### 6. What next
- **Factory:**
  > Simpler: in factory_dashboard/templates/projects.html, merge the two htmx:afterSwap listeners (pause redraw and archive redraw) into one that picks plate or section from the done line's id, and move the page's inline script into factory_dashboard/static/projects.js, about 10 lines fewer.
  > When a ticket's Done when says something changes "by itself" on a dashboard page, have task-format.md ask its test to check first that it hasn't changed too early, since every page's 5 s live poll can make such a test pass for the wrong reason.
  > On the Projects page, let me drag an archived project's crate from the Archived bay back into the list, so unarchiving puts it straight at the place I drop it.

### 8. How the work went
- f123-02 (difficulty 4) timed out twice on the local model, 76 minutes each, before Sonnet finished it in 7: a new script, a template rewrite and drag browser tests in one ticket is more than a 4. The review set `difficulty_corrected: 6`, so the router learns to send such tickets past the local model.
- The local model's f123-03 passed on its first try, but its test passed for the wrong reason: every page's 5 s live poll cleared the marks right after a send, so it never checked they stayed until the runner took the order. The review fixed the script and the test itself, and proposes a test rule under What next.

### 9. What clogged the factory line
- f123-02: two local timeouts, 03:49 to 06:21 on 2026-12-03 (2 h 32 min), on a ticket under-rated at 4; fixed by `difficulty_corrected: 6` on it.

<!-- runner report -->
<!-- /runner report -->

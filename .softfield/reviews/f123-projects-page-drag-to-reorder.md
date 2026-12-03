# Review: F123, Projects page: drag projects into order, as on the board

**Status:** round 1 done, ready for your sign-off (one fix ticket, f123-03, is queued).

### 1. What changed
- On the Projects page you reorder projects as on the board: drag a project by its grip ⠿, or use its ⋯ (Top, Up, Down, Bottom). The number boxes are gone.
- A moved project shows the dashed hazard edge and "moved · was #N · not sent yet"; the bar at the foot says how many moved, with Cancel and Send new order. After a send every project reads "on its way", and you can still move and send again.
- The board and the Projects page now share one ordering script, so a later list (or a fix to the drag) works the same on both. The board works as before.

### 2. How to test it yourself
1. On your phone, open Projects and drag coucou by its grip to the top: it reads "moved · was #3 · not sent yet" and the bar says "1 project moved. Nothing is sent yet."
2. Drag it back to where it was: the mark and the bar go.
3. Use coucou's ⋯ → Top, then press Send new order: every project reads "on its way · at the runner's next pick".
4. After the runner's next pick, reload the page: the marks are gone and the order stays (until f123-03 merges, they don't go by themselves).
5. Open the Board and drag a card: it moves and sends as before.

### 3. Done when, as of now
- **Met:** drag to the top, the "moved · was #3" note, the bar's "1 project moved", dragging back and Send making every project "on its way" (browser tests; the review added Cancel's).
- **Not yet:** the marks going by themselves after the runner's pick: today they go on a reload. f123-03 redraws the list while an order is on its way.
- **Your check:** all of it on your phone, on the five live projects.

### 5. Decisions made along the way
- **The grip and ⋯ stay 44 px wide on the Projects page at every width.** The board narrows them to 26 px at five columns; the Projects page has one column, so there's room to keep them easy to hit. *Developer, f123-02.*
- **The shared send takes extra fields (`subject`)** beyond D5's `Order.send(kind, project, value)`, so the board's Set aside posts through it too and only one script calls `/requests`. *Lead, f123-01-shared-order-script.*
- **The button that makes a grip or ⋯ lives in the shared script.** Both pages had their own copy. *The review.*
- **The list redraws by itself once the runner takes the order (f123-03).** The send used to show its request until done; the new send lost that, leaving "on its way" until a reload. *The review.*

### 6. What next
- **Factory:**
  > Simpler: in factory_dashboard/templates/projects.html, merge the two htmx:afterSwap listeners (pause redraw and archive redraw) into one that picks plate or section from the done line's id, and move the page's inline script into factory_dashboard/static/projects.js, about 10 lines fewer.
  > On the Projects page, let me drag an archived project's crate from the Archived bay back into the list, so unarchiving puts it straight at the place I drop it.

### 8. How the work went
- f123-02 (difficulty 4) timed out twice on the local model, 76 minutes each, before Sonnet finished it in 7: a new script, a template rewrite and drag browser tests in one ticket is more than a 4. The review set `difficulty_corrected: 6`, so the router learns to send such tickets past the local model.
- The lead's shared script landed in 4 minutes and the board's tests held unchanged, which is what keeping it the lead's ticket bought.

### 9. What clogged the factory line
- f123-02: two local timeouts, 03:49 to 06:21 on 2026-12-03 (2 h 32 min), on a ticket under-rated at 4; fixed by `difficulty_corrected: 6` on it.

<!-- runner report -->
<!-- /runner report -->

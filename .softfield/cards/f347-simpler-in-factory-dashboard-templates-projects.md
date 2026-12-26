# Milestone F347: Projects page: its script in projects.js, one afterSwap listener

> **State:** done · **Area:** factory · **Origin:** review · **From:** F123 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f347-simpler-in-factory-dashboard-templates-projects-start`. Report: [`.softfield/reviews/f347-simpler-in-factory-dashboard-templates-projects.md`](../reviews/f347-simpler-in-factory-dashboard-templates-projects.md).
> Planted by the owner on 2026-12-03.

## Notes
Simpler: in factory_dashboard/templates/projects.html, merge the two htmx:afterSwap listeners (pause redraw and archive redraw) into one that picks plate or section from the done line's id, and move the page's inline script into factory_dashboard/static/projects.js, about 10 lines fewer. From F123's review.

## Outcome
The Projects page has no inline `<script>` left: its start form and its "redraw once the runner took it" code live in `factory_dashboard/static/projects.js`, beside the order code, and the two `htmx:afterSwap` listeners are one. Nothing on the page looks or works differently.

## Done when
- `projects.html` has no `<script>` block of its own, only the `order.js` and `projects.js` tags.
- One `htmx:afterSwap` listener redraws one plate after a pause or resume, and the whole projects section after an archive or unarchive (not while moves wait unsent), as the two do today.
- The Projects page's browser tests pass unchanged.

## How to test
1. Open Projects, press Pause on a project: once the runner takes it, only that plate turns to "Paused by you", and a project dragged but not sent stays where you put it.
2. Archive a project: once the runner takes it, it moves to the Archived bay without a reload; Unarchive brings it back.
3. Start a project: its plate shows at once, and a name whose folder exists is refused under the field.

## Decisions
- **D1: one listener, the target from the done line's sent box id.** `pause-sent-…` redraws the plate (`li.proj`, selected by its `data-key`), `archive-sent-…` and `unarchive-sent-…` redraw `#projects-order` unless `#order-bar` shows; any other id (`forget-sent-…`, `start-sent`) does nothing, as today. It builds on the `.pause-sent` boxes and `htmx.ajax` that exist; it adds nothing and makes the second listener removable, which this ticket removes.
- **D2: the code goes into `projects.js` as its own IIFEs, before the order IIFE**, with their comments kept (cut where they repeat). No new file, no shared module: `projects.js` is already the page's script and is loaded last.
- **D3: the `hx-on` attributes stay in the template.** They are one-line markup behaviour per button and the owner's note names only the page's inline script; moving them would need ids and delegated listeners for every button, more lines, not fewer.
- **D4: whatever inline script the page holds when the ticket runs moves too.** F178, Backups on the dashboard (f178-02) and F265, Planning's top tiles refresh by themselves (f265-07) run earlier and touch this page; f178-02 may add a few lines of crate script to the template: those go into `projects.js` too.
- **D5: no mock-up.** Nothing on screen changes (F72's "work with nothing on screen").

## Tickets
- f347-01-projects-script-in-one-file (developer)

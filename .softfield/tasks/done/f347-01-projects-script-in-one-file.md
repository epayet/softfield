---
id: f347-01-projects-script-in-one-file
milestone: f347-simpler-in-factory-dashboard-templates-projects
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/projects.html
  - factory_dashboard/static/projects.js
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
The Projects page keeps all its script in `factory_dashboard/static/projects.js`: the inline `<script>` block at the foot of `factory_dashboard/templates/projects.html` moves there, and its two `htmx:afterSwap` listeners (redraw a plate after a pause, redraw the section after an archive) become one. The page looks and behaves exactly as before.

### Context
Read D1–D4 in `.softfield/cards/f347-simpler-in-factory-dashboard-templates-projects.md`.
- Today the inline block holds three IIFEs: the start form (input check, `htmx:configRequest`, `htmx:beforeRequest`), the pause redraw (sent box id `pause-sent-…`, redraws the `li.proj` by its `data-key`) and the archive redraw (ids `archive-sent-…` and `unarchive-sent-…`, redraws `#projects-order`, skipped while `#order-bar` shows). htmx fires `htmx:afterSwap` on the new `p.request.done` line inside its `.pause-sent` box.
- The merged listener returns early unless the event target matches `.pause-sent p.request.done`, then picks the plate or the section from its parent's id; every other id does nothing, as today.
- Put the moved code in `projects.js` above the order IIFE, as its own IIFEs, keeping the comments that explain why (the `event.target !== form` guards of bug-68, the order kept unsent). If the template holds any other inline script when you start (f178-02 may add some), move it the same way.
- Leave the `hx-on` attributes on the buttons as they are (D3), and keep the `<script src>` tags for `factory_dashboard/static/order.js` and `factory_dashboard/static/projects.js` in their order.

### Done when
- `projects.html` contains no inline `<script>` block, only the two `<script src>` tags
- `projects.js` registers exactly one `htmx:afterSwap` listener, which redraws one plate after a pause or resume and the whole projects section after an archive or unarchive, unless moves wait unsent
- the listed `tests:` pass unchanged (they cover the pause and archive redraws and the start form)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1136
gate_failures: []
tokens: 1568182
```

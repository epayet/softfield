---
id: f265-10-fix-selection-holds-live-parts
milestone: f265-the-factory-now-section-in-planning
difficulty: 3
depends_on: [f265-09-logs-box-scroll-holds-nothing]
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/_partials/app_row.html
tests:
  - tests/factory_dashboard/test_projects.py
finding: f265-checkpoint-3
---

## Goal
Text selected anywhere on a page holds its live parts again, and an app's Logs box waits only on its own open state and on text selected inside it.

## Context
- Read D5 and D9 in `.softfield/cards/f265-the-factory-now-section-in-planning.md`.
- f265-09 changed `window.liveIdle` in `factory_dashboard/templates/base.html`, which every live page shares. Before it, any selected text made it false. Now only a selection inside the first `.tail pre` does, and a page with no Logs box never holds for a selection: the next poll of a thread, the queue or the Overview replaces the text the owner selected. D5 keeps the selection hold.
- D9 is about the box only: it "doesn't wait on liveIdle". Its trigger in `factory_dashboard/templates/_partials/app_row.html` calls `window.liveIdle()`, so a page scroll, a half-typed field or an open fold holds its lines, and in a second app's box a selection is not seen at all.
- In `tests/factory_dashboard/test_projects.py`, `test_selected_text_outside_the_box_allows_new_lines` asserts `window.liveIdle()` is true with page text selected: that assertion is wrong, make it false. `test_a_running_row_carries_no_trigger` pins the trigger string. Say both changes in the commit.

## Done when
- in the browser, on a page with no Logs box open: with page text selected, `window.liveIdle()` is false; with the selection cleared (and 2 s after any scroll), true
- with text selected elsewhere on the page, a 5 s tick still brings an open box's new lines
- with a field holding unsent text, or within 2 s of a page scroll, a 5 s tick still brings an open box's new lines
- with two apps' boxes open, text selected inside the second leaves its lines as they were, and the first still gets new ones
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1513
gate_failures: []
tokens: 970715
```

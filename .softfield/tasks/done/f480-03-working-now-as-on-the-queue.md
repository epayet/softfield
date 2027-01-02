---
id: f480-03-working-now-as-on-the-queue
milestone: f480-the-planning-timing-slider-when-lead
area: factory
difficulty: 3
depends_on: [f480-02-no-guess-of-a-replys-time]
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_blocked.py
---

### Goal
The reply the lead is writing is marked on the Planning page and on its conversation as the queue marks the row it works on.

### Context
Read D3 and D4 in `.softfield/cards/f480-the-planning-timing-slider-when-lead.md`. The picture to build is the Proposed half of `.softfield/cards/f480-mockup/working-now.html`.
- The example is the queue's row: `.at-work.lead`, the rule `.queue-page .rows > li.at-work, .belt li.at-work`, and `.now-tag` in `factory_dashboard/static/dashboard.css`; its tag with `<i class="lamp lit"></i>` in `factory_dashboard/templates/_partials/queue.html`. Add the desk's box and the conversation's line to that rule's selectors; don't copy its declarations. The queue and the board look as today.
- In `factory_dashboard/templates/planning.html`, `writing` marks the row being written. The classes `at-work lead` go on the outer frame: the `article` of class `desk-box` when the row is boxed, else the `desk-item` link. The tag, "Working now", replaces `writing-label`. The tile's "Writing now:" becomes the same tag, with no frame around the tile.
- In `factory_dashboard/templates/thread.html`, `#waiting` takes the classes and the tag when `writing_now`, without "Next for the lead ·". Otherwise it reads as today.
- Rules that would win over the frame, all in `factory_dashboard/static/dashboard.css`: `.desk-item.on-its-way-item`, `.desk-box.on-its-way`, `.star-row.starred > .desk-item` and `.desk-box`, `.thread-page #waiting`. The frame beats them. `.is-blocked`'s red left side beats the frame.
- `.writing`, `.writing-label` and `#waiting.writing` go, with their uses in both templates. `.writing-now .key` stays, for the tile's link.
- Existing tests look for the class `writing` and the words "Writing now": they change to `at-work` and "Working now".

### Done when
- a browser test measures, on `/planning`: the row being written has a solid 6px left border and a tinted background, the same colours as the queue page's row at work, and a visible "Working now" tag
- the same holds for a boxed row (a card with open proposals) and for a starred one, which keeps its "Starred" stamp
- a row whose ticket is blocked keeps its red left side while the lead looks at it
- a row waiting in line stays dashed, with no tag
- the conversation being answered shows the tag and "the lead is writing this reply · 2 min in" in the same frame; another waiting one still reads "Next for the lead · 3rd in line"
- at 390 px wide neither page scrolls sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 418
gate_failures: []
tokens: 18346
```

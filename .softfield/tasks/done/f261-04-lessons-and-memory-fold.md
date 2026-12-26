---
id: f261-04-lessons-and-memory-fold
milestone: f261-the-review-notes-on-the-planning
difficulty: 4
depends_on: [f261-03-what-changed-fold-no-checks, f261-06-fix-gist-names-only-the-unshown]
agent: developer
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/milestone.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_card.py
tests:
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_card.py
---

### Goal
The review on a card's thread has a closed fold, "Lessons and memory", where the owner keeps or drops the review's memory suggestions and reads its lessons.

### Context
Read `.softfield/cards/f261-the-review-notes-on-the-planning.md` (D8) and build note 3 of Proposed in `.softfield/cards/f261-mockup/review-folds.html`. The mock-up draws the fold open; on the page it is closed.
- `_review` in `factory_dashboard/sheet.py` builds the section. `sheet_memories` gives every memory suggestion of a sheet, numbered; `memory_plate` in `factory_dashboard/card.py` draws one, and `state` in `runner/memory.py` says whether it is waiting, on its way, kept, dropped or refused. Don't import `memory_plate`: `factory_dashboard/card.py` imports `factory_dashboard/sheet.py`, and an import inside a function fails the `imports` check (ADR 55). `_to_html` in `factory_dashboard/markup.py`, which `_review` already calls, draws the plates: hand it the sheet's quoted memory lines, one per line and in the order of `sheet_memories`, with `memories`.
- **Each quoted line (`> …`) is drawn once on the thread:** a memory line in this fold, any other in Ideas from this review. So the lessons, What changed, How to test and Needs your answer are rendered without their quoted lines, and `_review` no longer hands `memories` to `_to_html`. Two plates of one suggestion would share an id, and its buttons would update the wrong one.
- `factory_dashboard/templates/thread.html`: the Ideas from this review fold is the example; the new one goes just under it. `.thread-page #review details.part > .idea` in `factory_dashboard/static/dashboard.css` already spaces the plates.
- `factory_dashboard/templates/milestone.html`: the fold `<details id="lessons">` is renamed "Lessons and memory"; its id, count and content stay. `tests/factory_dashboard/test_card.py` expects "Lessons 3" there.
- For the browser test, follow `test_pressing_keep_on_a_memory_plate_stores_it_and_shows_it_on_its_way` in `tests/factory_dashboard/test_card.py`. Open the fold first.

### Done when
- a sheet with memory suggestions or lessons has a closed fold "Lessons and memory" under Ideas from this review; a sheet with neither has none
- inside, the memory suggestions come first, with their usual buttons, then the lessons as a list
- the fold's count says "1 to keep or drop" while suggestions wait for the owner (waiting or refused); with none left, "3 lessons" ("1 lesson" for one); a kept or dropped suggestion still shows, saying so
- a memory suggestion in any section the sheet can hold one shows in this fold, and each suggestion's id is on the page once
- a quoted idea inside the lessons shows in Ideas from this review only
- pressing Remember in the fold stores one `remember` request and the plate turns "on its way" (browser test)
- on the card's own page the fold is called "Lessons and memory"
- no horizontal scroll at 390 px with the fold open
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 527
gate_failures: []
tokens: 22519
```

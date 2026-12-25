---
id: f402-02-plate-links-on-memory-only
milestone: f402-each-kept-memory-line-could-show
difficulty: 2
depends_on: []
files:
  - factory_dashboard/card.py
  - factory_dashboard/memory.py
  - factory_dashboard/templates/_partials/memory_line.html
tests:
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_thread_messages.py
area: factory
---

## Goal
A memory suggestion's "from …" is a link on the Memory page only. On a card's review, a planning thread and a weekly report it is plain words, since the link would open the page the owner is already on.

## Context
- Read D4 in `.softfield/cards/f402-each-kept-memory-line-could-show.md`.
- `memory_plate` in `factory_dashboard/card.py` draws every plate, and always links its "from …" through `source_link`. Give it a keyword argument `link_source: bool = False`. When it is false, `from_html` is the escaped words `from <words>`, with no lookup.
- `waiting_plates` in `factory_dashboard/memory.py` draws the Memory page's plates: the only caller that passes `link_source=True`.
- The other callers don't change: `factory_dashboard/markup.py` (a review), `factory_dashboard/thread.py` (a reply), `factory_dashboard/reports.py` (a report).
- `factory_dashboard/templates/_partials/memory_line.html`: only its top comment changes, to say `from_html` is a link on the Memory page only.
- The kept lines in the Memory page's files call `source_link` themselves: leave them alone.
- Tests to follow: `test_a_sheet_whose_lessons_hold_a_remember_shows_one_memory_plate` in `tests/factory_dashboard/test_card.py`, `test_a_remember_point_says_its_source_on_the_thread` in `tests/factory_dashboard/test_thread_messages.py`, `test_a_reports_memory_line_waits_on_the_memory_page` in `tests/factory_dashboard/test_reports.py`.

## Done when
- A plate on a card's review, on a planning thread and on a weekly report says "from …" with no link inside its `<span class="from">`: one test for each of the three. The review's test uses a card that is in the database, so it would link without the change.
- The same report's plate on `/memory` still links to `/reports/<day>` (a test in `tests/factory_dashboard/test_reports.py`).
- `tests/factory_dashboard/test_memory.py` passes unchanged.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1060
gate_failures: []
tokens: 2706220
```

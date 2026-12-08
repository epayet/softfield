---
id: f368-02-planted-to-build-in-the-list-and-thread
milestone: f368-show-planted-to-build-on-the
difficulty: 2
depends_on: [f368-01-planted-to-build-on-the-card-page]
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/milestones.html
  - factory_dashboard/thread.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
A card planted to build says "planted to build" in the Milestones list, before its title, and on its planning thread, beside the stamp, for good.

## Context
- The picture to build: `.softfield/cards/f368-mockup/planted-to-build-everywhere.html` (Proposed, the second and third parts).
- Read `.softfield/cards/f368-show-planted-to-build-on-the.md`, D1, D3, D4 and D5.
- The rule: `built_cards` in `factory_dashboard/board.py` (f368-01). `milestones.py` imports from `board` already; `thread.py` imports from `milestones`.
- The list: `MilestoneRow` and `milestone_rows` in `factory_dashboard/milestones.py` (`_short` gives a row's card key), and the Title cell in `factory_dashboard/templates/milestones.html`.
- The thread: the view that renders `thread.html` in `factory_dashboard/thread.py` (it passes `card_meta` and `build_plate`), and the `.stamp` in `factory_dashboard/templates/thread.html`. Leave the F321 "Planted to build" plate as it is.
- The tag: `.card-built` in `factory_dashboard/static/dashboard.css`, reused; only its margins in a table cell and a stamp are new.

## Done when
- `MilestoneRow` has `built: bool = False`, true for a milestone whose card is in `built_cards`; a built row's Title cell starts with a `card-built` tag "planted to build", and other rows have none.
- A thread whose card is in `built_cards` has the `card-built` tag inside its `.stamp` line, whether or not the "Planted to build" plate shows (the stamp is drawn for the tag alone when `card_meta` is empty); other threads have none.
- `built_cards` is called once per page, not once per row.
- It looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1999
gate_failures: []
tokens: 7446960
```

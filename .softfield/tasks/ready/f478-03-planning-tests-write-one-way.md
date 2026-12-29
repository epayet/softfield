---
id: f478-03-planning-tests-write-one-way
milestone: f478-clean-ups-from-reviews-19
area: factory
agent: developer
difficulty: 3
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_planning.py
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
The planning tests write their rows through `_write`, instead of opening and closing the database by hand.

### Context
D3 in `.softfield/cards/f478-clean-ups-from-reviews-19.md`. One file, about 2,760 lines: **search it for `metrics.open_db(` and change one place at a time; don't read it whole.** `def _write` is at its top.
- **A block that writes** (`conn = metrics.open_db(…)`, `try:`, the writes, `finally:`, `conn.close()`):
  - one call: `_write(db_path, lambda conn: …)`, as in `def _ask_archive`
  - several: a nested `def write(conn: sqlite3.Connection) -> None:` and `_write(db_path, write)`, as in `def _lead_says`
  - two blocks in a row become one
  - `test_empty_desk_heading_has_no_number_and_nothing_waits` and `test_the_factory_now_tile_updates_when_a_job_starts` write to `fresh_db`: pass that path
- **Two blocks are one call of `_review_at`:** the lead's reply in `test_the_lead_replied_shows_solid_row_with_reply_words` (59 minutes ago, no proposal) and the later reply in `test_a_later_lead_reply_updates_the_proposed_time` (30 minutes ago, `_TEST_PROPOSAL`).
- **A test that only reads** takes the `db` fixture and calls `desk(db, PROJECT, NOW)`, as `test_desk_returns_the_four_groups_in_order_empty_ones_too` does. There are six, all about stars: search for `desk(conn, PROJECT, NOW)`.
- **Four helpers keep opening it by hand,** since they return what they read: `_waiting_by_group`, `_values`, `_proposal_items` and `_waiting_proposals`.
- `conn.commit()` goes: `metrics.open_db` commits each statement by itself.
- Other test files import helpers from this one: keep every helper's name and arguments.

### Done when
- `metrics.open_db(` is in five places in the file: `_write` and the four helpers above
- `conn.commit()` is nowhere in the file
- no test is removed, and every assertion stays word for word (in the six star tests only the lines around them change)
- the listed `tests:` pass, before and after the change, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)

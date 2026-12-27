# Milestone F428: Clean-ups: archived threads, the Milestones list and a repeated logo test

> **State:** done · **Area:** factory · **Origin:** review · **From:** F324 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f428-clean-ups-from-reviews-5-start`. Report: [`.softfield/reviews/f428-clean-ups-from-reviews-5.md`](../reviews/f428-clean-ups-from-reviews-5.md).
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in factory_dashboard/planning.py, archived() and set_aside() each read and build the whole archived list to keep their part of it; build it once and split it in two, about 15 lines less and half the work on every Planning refresh. From F324's review.
- Simpler: in factory_dashboard/milestones.py, milestone_rows reads the project's milestones twice (milestone_meta, then no_data) and copies the first into two dictionaries; read them once and use the rows, about 20 lines less. From F228's review.
- Simpler: in tests/factory_dashboard/test_app.py, remove test_the_logo_themes_differ, since test_the_logo_follows_the_theme_tokens already checks each colour in both themes; it saves about 28 lines. From F68's review.

## Expected outcome
The Planning page builds its archived threads once, the Milestones list reads the project's milestones once, and one repeated browser test is gone. Nothing changes on any page.

## Done when
- one function in `factory_dashboard/planning.py` gives both the archived and the set-aside threads, from one pass (f428-01)
- `milestone_rows` in `factory_dashboard/milestones.py` reads the `milestones` table once (f428-02)
- `test_the_logo_themes_differ` is gone from `tests/factory_dashboard/test_app.py` (f428-03)
- all gates pass

## What I found (2026-12-25)
- **Archived threads:** `archived` and `set_aside` each call `_archived_threads`, which reads the cards' titles, the open proposals (`_put_aside`) and every archived thread, then keeps its part. Only the `/planning` route calls them, and it already reads the requests once for both (F324). The titles, proposals and threads are still read twice.
- **Milestones:** `milestone_rows` reads the table as `milestone_meta`, then as `no_data` with the title added. Every column of the first is in `meta` or `milestone_ids`. The second's `ORDER BY` has no effect, since each of the three sorts ends on the key.
- **Logo test:** `test_the_logo_follows_the_theme_tokens` runs in both themes and compares three colours to the theme's exact values. `test_the_logo_themes_differ` only asks that one of the three differs. The two themes do have different values for `--good` and `--warn-ink` in `factory_dashboard/static/dashboard.css`, so the first test fails whenever the second would, unless someone gives both themes the same colours.
- **Other tickets on these files:** f296-03-code-lines-in-the-milestones-table adds a column to the rows `milestone_rows` builds. Either can go first.

## Decisions
- **D1.** `archived_lists(conn, project, now)` returns the archived threads and those set aside, as two lists. It replaces `_archived_threads`, `archived` and `set_aside`, and the `requests` argument they passed down.
- **D2.** One query and one dictionary of rows by key in `milestone_rows`. Its groups and sorts stay.
- **D3.** The weaker logo test goes; the exact one stays as it is.

## Tickets
- f428-01-archived-lists-built-once (developer, refactor): D1
- f428-02-milestones-read-once (developer, refactor): D2
- f428-03-drop-the-logo-themes-test (developer, tests only): D3

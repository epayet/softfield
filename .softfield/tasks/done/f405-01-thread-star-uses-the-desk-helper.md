---
id: f405-01-thread-star-uses-the-desk-helper
milestone: f405-simpler-in-factory-dashboard-thread-py
difficulty: 1
depends_on: []
agent: developer
area: factory
refactor: true
files:
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread.py
---

## Goal
A card's thread page finds its open star request with the desk's own function, `_open_star_requests` in `factory_dashboard/planning.py`, instead of its own copy of the SQL. What the page shows stays the same.

## Context
- This is a refactor. Main's `thread_page` (`factory_dashboard/thread.py`) already picks the newest request by `created`, then `id`, as the desk does: f333-07 changed its `ORDER BY` on 2026-12-22, after this ticket was first written. Only the repeated SQL is left to remove.
- The function: `_open_star_requests(conn, project_id)` returns a dict from a card's short key in lower case to `"on"` or `"off"`.
- The behaviour is already guarded on main by `test_newest_open_star_request_wins_on_the_thread` in `tests/factory_dashboard/test_thread.py`: `created` against `id`, both ways round. So this ticket needs no new test.
- Leave the archive query just below the star block as it is.

## The branch so far
- `factory_dashboard/thread.py` is done: the import and the one-line call that replaces the SQL. Keep it.
- `tests/factory_dashboard/test_thread.py` gained `test_the_newest_open_star_request_by_created_wins_on_the_thread`. It repeats the second half of main's test named above. It was added on this branch and is not on main, so taking it out breaks no rule about existing tests.

## Done when
- `thread_page` holds no SQL for `kind = 'star'`; it calls `_open_star_requests`.
- `test_the_newest_open_star_request_by_created_wins_on_the_thread` is gone, and `tests/factory_dashboard/test_thread.py` is as main has it.
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: tests-fail-on-main)
attempts: 3
tokens: 724969
logs: .softfield/var/runs/20261223-162435/f405-01-thread-star-uses-the-desk-helper
```

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 409
gate_failures: []
tokens: 164802
```

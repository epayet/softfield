---
id: f468-03-one-test-client-second-half
milestone: f468-clean-ups-from-reviews-17
difficulty: 3
tests_only: true
depends_on: [f468-02-one-test-client-first-half]
files:
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_history.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_stacks_routes.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_away.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_history.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_stacks_routes.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_away.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
The other eleven of the dashboard's test files get their test client from the conftest's `_client` too.

### Context
D2 in `.softfield/cards/f468-clean-ups-from-reviews-17.md`. `_client(db, project=PROJECT, now=NOW)` in `tests/factory_dashboard/conftest.py` replaces three lines: `create_app`, `dependency_overrides[get_now]` and `TestClient(...)`. `tests/factory_dashboard/test_card.py` shows it in use. Search each listed file for `create_app(` (don't read them whole): 9 places in the projects' tests, 6 each in the meters' and the history's, 5 in the Overview's, 4 in the base page's, 3 each in the line's and the stacks', 2 each in the planning's and the away's, one each in the app's and the thread's.
- **Its own copy goes:** `def _client` in `tests/factory_dashboard/test_overview.py` is the same function; `tests/factory_dashboard/test_away.py` imports it from there. Both import the conftest's.
- **Another project** is passed as `project`: `APP`, `"empty"` or `SOFTFIELD`, as the place has it today.
- **Another clock** is passed as `now`: one place in the meters' and one in the history's tests (their `now`), and two in the line's (`UNTIL`, and `NOW.astimezone()`). In the projects' tests, `datetime(2026, 10, 2, 12, 0, tzinfo=UTC)` is `NOW`, so nothing is passed.
- **Leave two by hand** in `tests/factory_dashboard/test_app.py`: the app with a `/try-to-write` route of its own, and the one opened on another address. Neither sets a clock.
- The fixtures keep their names, docstrings and rows. `TestClient` stays imported where a type names it.

### Done when
- in the listed files, `create_app(` is called in the two places left in the app's tests only
- `_client` is defined once in `tests/factory_dashboard`, in its conftest
- the imports of `create_app`, `get_now` and `TestClient` that nothing uses any more are gone
- no test is removed and no assertion changes
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

---
id: f317-01-open-page-in-conftest
milestone: f317-simpler-tests-factory-dashboard-test-app
difficulty: 2
depends_on: []
area: factory
tests_only: true
files:
  - tests/factory_dashboard/conftest.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
The dashboard's browser tests open a page with one shared `open_page`, kept in their conftest, instead of importing a private helper from another test file.

### Context
- `.softfield/cards/f317-simpler-tests-factory-dashboard-test-app.md`, Decisions D1 and D2: the function's name, place and signature.
- `tests/factory_dashboard/test_planning.py`, `_open` (around line 416): move its body to `tests/factory_dashboard/conftest.py` as `open_page(page, client, path, *, origin=ORIGIN)`, beside `poll` and `watch_requests`, with `origin` used where it says `ORIGIN`. Move `ORIGIN` and `STATIC` there too; test files that define their own `ORIGIN` or `STATIC` keep theirs.
- `path` has no default: the calls that relied on `"/planning"` (in `test_planning.py` and `test_coming.py`) pass it.
- Remove `_open` from `test_planning.py`. Every file that imports it (`test_app.py` as `open_planning_page`, `test_board.py`, `test_milestones.py` and `test_projects.py` as `open_page`, `test_coming.py`, `test_proposal.py`, `test_thread.py` as `_open`) imports `open_page` from `tests.factory_dashboard.conftest` and calls it by that name.
- Only the helper moves: no test's steps or assertions change.

### Done when
- `open_page` is in `tests/factory_dashboard/conftest.py`, with a one-line docstring
- no test file defines or imports `_open` from `test_planning.py`
- the listed `tests:` pass with the same number of tests as before
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: task-tests)
attempts: 3
tokens: 2783188
logs: .softfield/var/runs/20261201-042416/f317-01-open-page-in-conftest
```

```yaml
# --- runner ---
result: done
finished_by: lead
```

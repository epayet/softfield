---
id: f317-04-origin-and-static-from-conftest
milestone: f317-simpler-tests-factory-dashboard-test-app
difficulty: 2
depends_on: []
area: factory
tests_only: true
finding: f317-simpler-tests-factory-dashboard-test-app-F1
files:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_agents.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_agents.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
`ORIGIN` and `STATIC` are defined once, in `tests/factory_dashboard/conftest.py`, and the test files F317 touched import them from there instead of keeping their own copies.

### Context
- `.softfield/cards/f317-simpler-tests-factory-dashboard-test-app.md`, D1: "`ORIGIN` and `STATIC` move into the conftest with it". f317-01 added them to the conftest (lines 136–137) but left the old copies.
- The copies to remove:
  - `tests/factory_dashboard/test_app.py`: `STATIC = Path(app_module.__file__).parent / "static"` (line 35) and `ORIGIN = "http://127.0.0.1:8765"` (line 2154). Add `ORIGIN` and `STATIC` to its existing `from tests.factory_dashboard.conftest import (...)` block. Keep `LAN`: it is a different address.
  - `tests/factory_dashboard/test_agents.py`: `STATIC = ...` (line 10) is no longer used anywhere in the file since f317-02: delete it. Keep `LAN` and `CHARTS_JS`.
  - `tests/factory_dashboard/test_planning.py` (lines 30–31) and `tests/factory_dashboard/test_proposal.py` (lines 42–43): delete both lines and import `ORIGIN` and `STATIC` from the conftest in the existing conftest import block.
  - `tests/factory_dashboard/test_coming.py` and `tests/factory_dashboard/test_thread.py` import `ORIGIN` from `tests.factory_dashboard.test_planning`: import it from the conftest instead.
- After the edit, drop any `from pathlib import Path` (or other import) that is no longer used; `uv run ruff check` says which.
- The conftest's `STATIC` is the same folder as `test_app.py`'s (`factory_dashboard/static`), so nothing a test reads changes.
- No test's assertions change. Don't touch `tests/factory_dashboard/test_overview.py`, `tests/factory_dashboard/test_line.py` or `tests/factory_dashboard/test_board.py`.

### Done when
- `ORIGIN =` and `STATIC =` appear in no file under `tests/factory_dashboard/` other than `tests/factory_dashboard/conftest.py`, `tests/factory_dashboard/test_overview.py` and `tests/factory_dashboard/test_line.py`
- no file imports `ORIGIN` or `STATIC` from `tests.factory_dashboard.test_planning`
- the listed `tests:` pass with the same number of tests as before
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 389
gate_failures: ['no-changes', 'no-changes']
tokens: 36615
```

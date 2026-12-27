---
id: f467-03-top-bar-status-read-once
milestone: f467-clean-ups-from-reviews-16
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/conftest.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
  - tests/factory_dashboard/test_base.py
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
  - tests/factory_dashboard/test_base.py
---

### Goal
The dashboard's tests read the top bar's status with one `_status`, the stricter of today's two.

### Context
D3 in `.softfield/cards/f467-clean-ups-from-reviews-16.md`. `def _status` is written twice, in `tests/factory_dashboard/test_app.py` and in `tests/factory_dashboard/test_overview.py`. The first also checks that the sign shows the right mark (`assert text == SIGNS[name[1]], text`); the rest is the same.
- **Move the one of `tests/factory_dashboard/test_app.py`, unchanged,** to `tests/factory_dashboard/conftest.py`, with `PAUSE_SIGN` and `SIGNS`, which it needs. Put the three beside `token_colour`.
- **Delete the other.**
- **Import from the conftest, not through another test file:** `_status` in `tests/factory_dashboard/test_app.py`, `tests/factory_dashboard/test_overview.py`, `tests/factory_dashboard/test_overview_page.py` and `tests/factory_dashboard/test_base.py`; `PAUSE_SIGN` in `tests/factory_dashboard/test_app.py` and `tests/factory_dashboard/test_base.py`.

### Done when
- `_status`, `PAUSE_SIGN` and `SIGNS` are each defined once in `tests/factory_dashboard`, in its conftest
- `_status` still checks the sign's mark, so the Overview's tests now check it too
- no test is removed and no assertion changes
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

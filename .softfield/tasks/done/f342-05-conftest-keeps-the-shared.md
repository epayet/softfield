---
id: f342-05-conftest-keeps-the-shared
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 4
max_diff: 4000                      # a move counts its lines twice: removed and added
depends_on: [f342-08-thread-since-own-module]
commands: [cp, sed -i]
tests_only: true                    # a move of fixtures: no code changes, so no test can fail on main
files:
  - tests/factory_dashboard/conftest.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_card.py
---

### Goal
`tests/factory_dashboard/conftest.py` holds only what two or more test files use; each page's own data writers and fixtures sit in that page's test file.

### Context
Read D4 and D5 in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md`.
- For each `def` in `tests/factory_dashboard/conftest.py` (fixtures, `write_*` writers, `_`-helpers), Grep `tests/` for its name. Used by one test file only (directly, or through a fixture that file alone uses): move it into that file, beside its first use. Autouse fixtures, `poll`, `watch_requests`, `requests_until`, `open_page`, the constants and every fixture two or more files use stay.
- A fixture used by one file stays a fixture there; a test imports nothing new from another test file for this.
- Move by `cp` and `sed -i 'A,Bd' <file>`; check with `git diff --stat`. The other test files under `tests/factory_dashboard/` may need their `from tests.factory_dashboard.conftest import` lines trimmed: that is the only edit they get.
- It changes files under `tests/` only (`tests_only`): the card doc's log of what moved is f342-06's. D5 for the moved names is f342-06's too, since tickets live outside `tests/`.

### Done when
- every `def` left in `tests/factory_dashboard/conftest.py` is used by two or more test files, or is autouse
- every test under `tests/factory_dashboard/` passes, none renamed and none edited beyond its imports
- no file outside `tests/` changes
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

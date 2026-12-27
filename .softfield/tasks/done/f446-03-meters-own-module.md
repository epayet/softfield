---
id: f446-03-meters-own-module
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 7000                      # a move counts its lines twice: removed and added
depends_on: [f446-02-base-page-tests]
commands: [cp, sed -i]
files:
  - factory_dashboard/overview.py
  - factory_dashboard/meters.py
  - factory_dashboard/planning.py
  - factory_dashboard/history.py
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_history.py
---

### Goal
Claude's and Copilot's meters (each window's reading, its forecast, its pace, the reserve's levers, the room to spare) live in `factory_dashboard/meters.py`, with their tests in `tests/factory_dashboard/test_meters.py`; no page changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8).
- To move from `factory_dashboard/overview.py`: the section "the allowance", from `class WindowAllowance` to the end of `def copilot_pace`, with the constants only it reads (`WEEK_MARK`, `FIVE_HOUR_MARK`, `MARK_LABEL`, `FIVE_HOUR`, `WEEK`, `WINDOW_LENGTH`, `SWITCH_OF`).
- `factory_dashboard/planning.py` and `factory_dashboard/history.py` import these names from the Overview today: from the new module now. `runner/allowance.py` is another thing: the new module is named for what the pages call it.
- D5: `def _runner_state` imports `line._config` inside the function, as `factory_dashboard/line.py` imports the Overview. The import moves with it: one for the new module in `[checks.imports_in_functions]`, one fewer for the Overview.
- Tests to move from `tests/factory_dashboard/test_overview.py`: the meters' rows and their readings, the forecast and "at this rate", the levers, the pace and its post, Copilot's month, the marked cards named under the meters, the bars on a phone and on a wide screen, the legend, the room plate. From `tests/factory_dashboard/test_planning.py`: the lead's window (its rows, its pace, its room plate).
- Other test files import helpers of these (`pace_client`, `_room_client`, `assert_green_pace`, `_reserve_client`, `_reserve_row`): from the new file, at the top (D4).

### Done when
- `factory_dashboard/meters.py` holds the meters and doesn't import `factory_dashboard/overview.py`
- their tests are in `tests/factory_dashboard/test_meters.py`, none renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- the total of `[checks.imports_in_functions]` hasn't risen
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

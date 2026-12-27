---
id: f447-08-field-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 2500                      # a move counts its lines twice: removed and added
depends_on: [f447-07-replan-before-the-dashboard]
commands: [cp, sed -i]
files:
  - factory_dashboard/line.py
  - factory_dashboard/field.py
  - factory_dashboard/queries.py
  - factory_dashboard/planning.py
  - factory_dashboard/jobs.py
  - factory_dashboard/board.py
  - factory_dashboard/overview.py
  - factory_dashboard/meters.py
  - factory_dashboard/app.py
  - factory_dashboard/sheet.py
  - factory_dashboard/card.py
  - runner/planner_job.py
  - .softfield/project.toml
tests:
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_field.py
  - tests/factory_dashboard/test_queries.py
  - tests/runner/test_planner_job.py
---

### Goal
A project's field (what is planted, ripe and in the stash) is read in `factory_dashboard/field.py`, below the map, the board and the planner job, with its tests in `tests/factory_dashboard/test_field.py`; the pages and the prompts say the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8) and its two Replans.
- To move from `factory_dashboard/line.py` to the new module: `def _project_field`, `def rounding`, `def _planting`, `def _natural`, `def _when` and `_LONG_AGO`. It imports `factory_dashboard/queries.py`, `runner/metrics.py` and `runner/tasks.py` only.
- To `factory_dashboard/queries.py`, where any page can read them: `def _config` and `DEVELOPER_ROLES` from `factory_dashboard/line.py`, `def _repo` from `factory_dashboard/planning.py`, `def _failed_gate` and the `def _parse_gates` it calls from `factory_dashboard/jobs.py`.
- Five imports go to the top: `_project_field` in `def waiting_sheet` of `runner/planner_job.py`, `_repo` in `factory_dashboard/board.py` and in `factory_dashboard/jobs.py`, `_config` in `def _runner_state` (in `factory_dashboard/meters.py` since F446), and `_config` with `DEVELOPER_ROLES` in `def factory_status` of `factory_dashboard/app.py`.
- `factory_dashboard/board.py` then imports nothing of `factory_dashboard/line.py` at its top.
- D6: `tests/factory_dashboard/test_queue.py` patches `queue._config`, which must still reach `factory_dashboard/queue.py`'s call; Grep the tests for any other patch of a moved name. Then D7 and D8; `.softfield/developer.md` names some of these.

### Done when
- `factory_dashboard/field.py` holds those functions, and `runner/planner_job.py` imports it at the top
- the table's total is 5 lower, and `runner/planner_job.py`, `factory_dashboard/jobs.py` and `factory_dashboard/meters.py` are off it
- the tests that call the moved functions are in the test files of their new modules, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

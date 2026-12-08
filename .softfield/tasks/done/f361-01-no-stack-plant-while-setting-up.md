---
id: f361-01-no-stack-plant-while-setting-up
milestone: f361
difficulty: 2
depends_on: []
files:
  - factory_dashboard/projects.py
  - factory_dashboard/templates/projects.html
tests:
  - tests/factory_dashboard/test_projects.py
area: factory
---

## Goal
On the Projects page, a project the lead is still setting up shows no "No stack yet" row and no "Plant and ask the lead for a stack" button: its setup makes the stack itself.

## Context
- `factory_dashboard/projects.py`: `project_cards` builds `stack_plant` and `stack_asked`; a project is being set up while `row.paused == metrics.SETTING_UP` (the same test that lights `setup_job`).
- `factory_dashboard/templates/projects.html`: the `app-row none` block under the links; `setting_up` is already set higher up in the same plate and hides Pause and Archive the same way.
- Decision (F361 D1): leave both values empty in `project_cards` while setting up, so the row has nothing to draw; the template needs no new state. The row comes back by itself when setup ends and the project still has no `[run]`.
- Example tests: `test_a_project_without_run_offers_a_stack_plant_and_no_run` in `tests/factory_dashboard/test_projects.py`, and the setting-up project built near its line 460 (`metrics.set_project_paused(conn, name, metrics.SETTING_UP)`).

## Done when
- A project without `[run]` that is setting up shows neither "No stack yet" nor the plant button on `/projects`.
- The same project, once no longer setting up (paused cleared), shows the row and the button again, as today.
- A setting-up project with an earlier stack plant on its way shows no "on its way" stack row either.
- Projects that are paused by the owner, or not paused, are unchanged.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 639
gate_failures: []
tokens: 793544
```

---
id: f59-20-fix-project-box-options
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: []
finding: f59-project-box-options
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page's project box lists "Whole factory" once, then the active projects, then the archived ones under one Archived group (F59 D17).

### Context
- What main draws today: "Whole factory" twice (the template writes one option and `project_options` in `_page`, `factory_dashboard/reports.py`, starts with another), the archived projects above the active ones, and one "Archived" `<optgroup>` around each archived project.
- `metrics.projects_in_order` and `metrics.is_archived` in `runner/metrics.py` say which projects are archived; `on_the_floor` in `factory_dashboard/overview.py` shows how. `_scope_is_archived` is a second copy of that rule with its own SQL: it goes.
- The box is in `factory_dashboard/templates/reports.html`, its script in `factory_dashboard/static/reports.js`.
- `test_a_scope_shows_only_its_project_and_an_unknown_one_the_whole_factory` only checks that each value is somewhere in the box, so it passed with all three faults. Compare the whole list, in order, with each option's text and its group.
- A test archives a project with `metrics.set_project_paused(conn, name, metrics.ARCHIVED)`. The browser tests in `tests/factory_dashboard/test_reports.py` open the page with `open_page`.

### Done when
- the box's options are exactly: Whole factory, the active projects in the owner's order, then the archived ones, each reading "<name> · archived", inside one `<optgroup label="Archived">`, also when an archived project is first in the owner's order and when two are archived
- with no archived project there is no Archived group
- exactly one option is selected: the project shown, or Whole factory
- a browser test chooses a project on an older week and lands on that week for that project, then chooses Whole factory and lands on that week for all of them
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1614
gate_failures: []
tokens: 3381625
```

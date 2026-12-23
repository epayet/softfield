---
id: f59-21-fix-project-box-tests
milestone: f59-periodic-review-of-the-factory
difficulty: 2
depends_on: []
finding: f59-project-box-tests
tests_only: true
files:
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The project box's tests fail when choosing a project stops changing the page's scope, or when an option sits in the wrong group.

### Context
- All in `tests/factory_dashboard/test_reports.py`. The page's code is right: change only tests.
- `test_changing_the_project_select_navigates` can't fail on the scope. The box's script (`factory_dashboard/static/reports.js`) sets `scope=` in the address; `project=softfield` is in every week address already, so that assertion holds whatever was chosen. Its last assertion is true of any address. It never checks the week.
- The `client` fixture of that file has two projects, `FACTORY` and `TRAVEL`; choosing `TRAVEL` gives a scope that differs from the page's project.
- `test_archived_projects_appear_in_one_optgroup_after_active` and the two tests after it count `<optgroup>` tags but never check which options are inside the group, nor which option is selected.

### Done when
- the browser test starts on the week of 19 Oct, chooses `TRAVEL`, and asserts the address's path is still that week, its `scope` is `TRAVEL`, and the box's one selected option is `TRAVEL`
- it then chooses Whole factory and asserts the same week, no `scope` in the address, and Whole factory selected
- the archived-group tests assert the exact options inside `<optgroup label="Archived">`, and the exact options outside it
- one test asserts exactly one option is selected when the project shown is archived
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 977
gate_failures: []
tokens: 718481
```

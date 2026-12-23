---
id: f59-22-fix-project-box-one-rule
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: [f59-21-fix-project-box-tests]
finding: f59-project-box-one-rule
refactor: true
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page's project box asks `metrics.is_archived` which projects are archived, and draws the active and archived ones without per-option group flags.

### Context
- `_page` in `factory_dashboard/reports.py` now holds the same hand-written `SELECT ... FROM projects` twice, once per group, each run once per project. That is a second and third copy of the archived rule.
- The rule is `metrics.is_archived` over `metrics.projects_in_order`, both in `runner/metrics.py` (protected: don't change it). `on_the_floor` in `factory_dashboard/overview.py` shows how.
- The loop after it sets `optgroup_open` and `optgroup_close` on every option for `factory_dashboard/templates/reports.html`. The template can draw one group from a list of the archived options alone.
- The box's output stays as it is: same options, order, texts, selection and group.

### Done when
- `factory_dashboard/reports.py` has no SQL of its own for whether a project is archived
- no option carries `optgroup_open` or `optgroup_close`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 874
gate_failures: []
tokens: 1087976
```

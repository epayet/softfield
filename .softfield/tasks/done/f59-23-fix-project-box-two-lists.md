---
id: f59-23-fix-project-box-two-lists
milestone: f59-periodic-review-of-the-factory
difficulty: 2
depends_on: []
finding: f59-project-box-two-lists
refactor: true
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page's project box is built from the active options and the archived options as two lists, so the template works out nothing about where the group starts or ends.

### Context
- `_page` in `factory_dashboard/reports.py` builds `project_options` from three parts. In each project part the text and `archived` are conditionals whose answer is already fixed by that part's filter.
- `factory_dashboard/templates/reports.html` finds the group's edges with `loop.index` lookups into the neighbouring options. Nothing but those lookups needs `archived_names` in the page's context, and no template reads an option's `archived`.
- The box's output stays as it is: same options, order, texts, selection, and one `Archived` group only when a project is archived.

### Done when
- `factory_dashboard/templates/reports.html` draws the box without `loop.index`, `loop.length` or `archived_names`
- no option carries an `archived` key, and no option's text is chosen by a test its list already made
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 668
gate_failures: []
tokens: 693036
```

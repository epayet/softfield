---
id: f59-24-fix-project-box-texts
milestone: f59-periodic-review-of-the-factory
difficulty: 1
depends_on: []
finding: f59-project-box-texts
refactor: true
files:
  - factory_dashboard/reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
In the Reports page's project box, each list writes its option's text directly, with no test the list's own filter already made.

### Context
- `_page` in `factory_dashboard/reports.py` builds `active_options` and `archived_options`. Both still write `"text": f"{p} · archived" if p in archived_names else p`.
- `active_options` only takes names not in `archived_names`, and `archived_options` only names in it, so each condition has one possible answer.
- The box's output stays as it is.

### Done when
- in `factory_dashboard/reports.py`, an `active_options` entry's `text` is the project's name, with no conditional
- an `archived_options` entry's `text` is the name followed by ` · archived`, with no conditional
- `archived_names` is read only by the two lists' filters
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 437
gate_failures: []
tokens: 205717
```

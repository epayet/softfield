---
id: f59-10-each-project-panel
milestone: f59-periodic-review-of-the-factory
difficulty: 4
depends_on: [f59-08-tiles-with-lines, f59-09-week-by-project, f59-15-fix-week-by-project-local-monday]
agent: lead
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page shows, right after The week in numbers, each project's share of the week's work and what it signed off, brief (F59 D13).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, "Each project this week".
- The data: `by_project` in `factory_dashboard/reports.py` (f59-09). f59-15 splits it so that `_page` can hand over the `_book` it already has, with the scope's projects: the page keeps its one read of the jobs (D10).
- Whole factory: one plate per project, in `by_project`'s order: its name, its share as a percent and a bar of that width in `--ink-2` (ornament colours only: a share is no status), one line of facts ("55 tickets merged · 12 milestones signed off · $142.15 of Claude · 47.1 h of agents' work"), then "Signed off · 12" folding its list (key, title), open when it has four or fewer. "Nothing signed off this week" when none.
- A project's own scope: the panel is titled "Signed off this week" and shows only that project's list, open.
- No new colour; the plate's notch and stripe come from `--notch` and `--stripe` in `factory_dashboard/static/dashboard.css`.

### Done when
- the whole factory's page lists every project that worked that week, most merged first, with its share, facts and signed-off titles
- a project's page shows only its own signed-off list
- a week where nothing was signed off says so in the panel
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

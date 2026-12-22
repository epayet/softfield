---
id: f59-09-week-by-project
milestone: f59-periodic-review-of-the-factory
difficulty: 4
depends_on: [f59-06-reports-one-pass]
files:
  - factory_dashboard/reports.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
One function gives a week's work split by project and what each project signed off that week, for the Reports page (F59 D13).

### Context
- Add `by_project(conn, projects, monday) -> list[ProjectWeek]` to `factory_dashboard/reports.py`; follow `who_did_what` in the same file, and its tests in `tests/factory_dashboard/test_reports.py`.
- `ProjectWeek`, frozen: `name`; `merged` (tickets merged, counted as `_numbers` counts them: a `passed` job of a role in `MERGING_ROLES`); `dollars` (Claude's, `queries.dollars` of Claude's jobs); `hours` (every agent's, `ended - started`); `signed_off`, a list of `(key, title)` for the project's milestones whose `state` is `done` and whose `ended` falls in the week, oldest first, the key short and upper case as `time_rows` writes it (`F350`, `M14`) and the title from `milestones.title`; and `share`, its `merged` over every listed project's, as a whole percent.
- A job counts in the week of its `started`, a milestone in the week of its `ended` (D2). Most merged first, then by name. A project with no job and nothing signed off that week is left out.

### Done when
- on a fixture of two projects, each project's merged, dollars, hours, share and signed-off list match its jobs and milestones; the project with more merged comes first
- a milestone ended that week but not `done` is not in `signed_off`; one ended the week before is not either
- a project with no work that week is not in the list
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2626
gate_failures: []
tokens: 4667868
```

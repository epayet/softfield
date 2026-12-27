---
id: f447-11-reports-page-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-10-web-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/reports.py
  - factory_dashboard/reports_page.py
  - factory_dashboard/overview.py
  - factory_dashboard/app.py
  - .softfield/project.toml
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_reports_page.py
  - tests/factory_dashboard/test_overview.py
---

### Goal
The Reports page is drawn in `factory_dashboard/reports_page.py`, and `factory_dashboard/reports.py` only counts the weeks, so the runner's prompts read them without loading a page; the page shows the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-10's commit.
- To move from `factory_dashboard/reports.py` to the new module: `router`, `def reports_page`, `def report_page`, `def _page`, and what only they use: `def ideas_from_read`, `def read_memories`, `def read_blocks`, `class Block`, `def factory_repo`, the tiles, the lines, the charts and the time rows (from `class Tile` to `def _folded`).
- To `factory_dashboard/overview.py`: `def unread_reports`, with `REPORT_ITEM` and `READ_REPORT` imported at the top. It already imports the runner's requests there.
- What stays: `class Week`, `def week`, `def weeks`, `def series`, `def owner_time`, `def by_project`, `def who_did_what` and what they count with. `runner/prompts.py` and `runner/planner_job.py` import this module, so it imports no page, no web module and nothing of the runner above `runner/metrics.py` and `runner/memory.py`.
- Grep `runner/` for `reports.` first: a name the runner reads stays.
- Six imports go; `factory_dashboard/reports.py` leaves the table, with its `TYPE_CHECKING` import. Then D8: `.softfield/developer.md` names `_rows`, which stays.

### Done when
- `factory_dashboard/reports.py` imports none of `factory_dashboard/app.py`, `factory_dashboard/web.py` and `factory_dashboard/overview.py`, nor FastAPI
- `factory_dashboard/reports.py` is off the table
- the tests that call the moved functions are in their new modules' test files, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

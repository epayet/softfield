---
id: f447-13-overview-and-planning-pages
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 5
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-12-board-and-map-pages]
commands: [cp, sed -i]
files:
  - factory_dashboard/overview.py
  - factory_dashboard/overview_page.py
  - factory_dashboard/planning.py
  - factory_dashboard/planning_page.py
  - factory_dashboard/coming.py
  - factory_dashboard/thread_since.py
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/app.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_planning_page.py
---

### Goal
The Overview and the Planning desk are drawn in `factory_dashboard/overview_page.py` and `factory_dashboard/planning_page.py`; `factory_dashboard/overview.py` and `factory_dashboard/planning.py` only read; both pages, and the live parts every page polls, show the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-12's commit.
- From `factory_dashboard/overview.py` to `factory_dashboard/overview_page.py`: `router`, `def overview`, `def live`, `def live_bar`, `def away_partial`, `def _live_context`, `def _phone_facts`, `def _bar_count`, `class _ProjectLive`, `def _project_live`. All thirteen imports left in that file are inside these.
- `def pause_words` goes with them: it calls `def factory_status`, and the desk imports `factory_dashboard/overview.py`, so it would reach the app.
- What stays: the running jobs and runs, `def queue`, `def needs_you`, `def notices`, `def open_changes`, `unread_reports` (there since f447-11), and `def has_work`, which the top bar reads too.
- From `factory_dashboard/planning.py` to `factory_dashboard/planning_page.py`: `router`, `def planning` and what only it uses, such as `def factory_now`. `def desk` and `def waiting_for_you` stay.
- `def reading_order`, `def _waiting_for_lead` and `def reviewed_at`, with what they call, go from `factory_dashboard/planning.py` to `factory_dashboard/coming.py`: `factory_dashboard/thread_proposals.py` and `factory_dashboard/thread_since.py` read them, and the desk then imports `card_since_review` at the top.
- D6: tests patch names on `overview` that `_live_context` calls: patch them on `overview_page`. A patch left on the old module checks nothing: Grep `setattr` in `tests/factory_dashboard/` for each moved caller.
- D5: a test that opens `/`, `/live` or `/planning` to check what a reader counted stays. Fourteen imports go, and both readers leave the table. Then D8: `.softfield/developer.md` names `overview.py` as the worked example of a page, and `_live_context`'s import inside the function.

### Done when
- `factory_dashboard/overview.py` and `factory_dashboard/planning.py` import neither `render` nor `factory_dashboard/app.py`, and hold no `TYPE_CHECKING` import of our own pages
- the table's total is 14 lower
- no test is renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

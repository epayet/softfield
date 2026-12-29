---
id: f475-01-needs-you-leaves-archived-out
milestone: f475-the-needs-you-on-overview-should
area: factory
difficulty: 1
depends_on: []
files:
  - factory_dashboard/overview_page.py
  - factory_dashboard/overview.py
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
The Overview's Needs you shows nothing from an archived project.

### Context
Read D1 to D4 in `.softfield/cards/f475-the-needs-you-on-overview-should.md`. The picture is Proposed in `.softfield/cards/f475-mockup/needs-you.html`.
- `_live_context` in `factory_dashboard/overview_page.py` builds `desks` and `needs` for `/` and `/live`. Only these two leave archived projects out; `jobs`, `line_stops`, `planning_count` and `_phone_facts` keep reading every project.
- `on_the_floor` in `factory_dashboard/overview.py` already works out the archived names with `metrics.is_archived`. Share that one line between the two; don't write it twice. `on_the_floor` itself is the wrong filter here: it keeps an archived project while its job runs.
- The comment in `_live_context` and the docstring of `on_the_floor` say Needs you keeps archived projects: correct both.
- In `tests/factory_dashboard/test_overview.py`, `test_an_archived_project_leaves_the_floor` pins the old behaviour (its last loop and its docstring), and a comment in `test_an_archived_projects_running_job_shows_until_it_ends` calls `every_project` "Needs you's list". `_factory` and `desk_plate` give you three projects with desks and an ADR item.

### Done when
- with travel-companion archived, `/` and `/live` have no `desk-entry-travel-companion`, and softfield's plate is still there
- with coucou archived, its "Coucou's decision." isn't in Needs you, whichever project is picked, coucou included
- with every project that has something waiting archived, the page has no `needs-you` section
- set back to running (`paused` NULL), the project's plate or line is in Needs you again
- softfield archived while its planner job runs: the job still shows in Now, and its desk plate is not in Needs you
- `data-notices` still carries an archived project's notice
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1714
gate_failures: []
tokens: 2712514
```

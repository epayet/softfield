---
id: f59-17-project-select-box
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: []
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/reports.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page picks its project from a select box, archived projects last and marked as archived (F59 D17).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v3.html`, Proposed, the first panel.
- The example to follow is the week's select box beside it: `weeks` in `_page` (`factory_dashboard/reports.py`), its markup in `factory_dashboard/templates/reports.html`, its script in `factory_dashboard/static/reports.js` and its look, `.week-pick select`, in `factory_dashboard/static/dashboard.css`. One script handler serves both boxes.
- The options: "Whole factory", then the projects that aren't archived, then the archived ones in an `<optgroup label="Archived">`, each reading "coucou · archived". Both groups keep the order `overview.every_project` gives, which is the owner's. `metrics.projects_in_order` and `metrics.is_archived` in `runner/metrics.py` say which are archived; `on_the_floor` in `factory_dashboard/overview.py` shows how. With no archived project there is no Archived group.
- The box is labelled "Whose numbers" (`aria-label`) and sits on its own line above the week's.
- It replaces the row of links: `nav.report-scope` and its CSS rules go. Two tests in `tests/factory_dashboard/test_reports.py` read those links (`test_a_scope_shows_only_its_project_and_an_unknown_one_the_whole_factory`, `test_the_scope_links_keep_each_other`): move what they check to the box.

### Done when
- the box lists Whole factory, the active projects in the owner's order, then the archived ones under Archived, also when an archived project is first in the owner's order
- the project shown is the one selected; when it is archived, the closed box says so
- in a browser, choosing a project opens the same week for that project, and choosing Whole factory opens it for all of them
- the page has no `report-scope` links and `factory_dashboard/static/dashboard.css` no rule for them
- on a phone, nothing but the table scrolls sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1324
gate_failures: []
tokens: 2936996
```

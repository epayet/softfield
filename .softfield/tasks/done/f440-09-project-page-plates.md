---
id: f440-09-project-page-plates
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: [f440-01-short-times, f440-02-page-plate-on-runs]
files:
  - factory_dashboard/projects_page.py
  - factory_dashboard/templates/project.html
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
A project's own page is drawn in panels like the rest, with its ten latest milestones instead of all of them.

### Context
The picture to build is Proposed under "/projects/softfield" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- The route is `def project_page` in `factory_dashboard/projects_page.py`; `def milestone_summaries` lists every milestone, and `def run_summaries` already stops at ten.
- `short_key` in `runner/tasks.py` gives F314 from the long key; it raises `TaskError` for a key that isn't a card's, which then prints as it is.
- The Projects page (`factory_dashboard/templates/projects.html`) is another page: leave it alone.

### Done when
- About, Milestones and Runs are `.panel` sections, like the savings one
- the page plate opens the page with the project's name; About shows the description and the folder, without repeating the name
- Milestones shows the ten latest, each with its short key, title and status, and a link "All milestones ›" to the project's Milestones page; with ten or fewer there is no link
- each run reads by its end, "26 Dec 10:43", or "running" when it has none, and links to the run with the project in the address
- a project with no milestones or runs says so, as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2348
gate_failures: []
tokens: 5519428
```

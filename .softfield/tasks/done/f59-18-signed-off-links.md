---
id: f59-18-signed-off-links
milestone: f59-periodic-review-of-the-factory
difficulty: 2
depends_on: [f59-17-project-select-box]
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
Each milestone listed as signed off on the Reports page links to its card's page (F59 D18).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v3.html`, Proposed, Each project this week.
- `_by_project` in `factory_dashboard/reports.py` fills `ProjectWeek.signed_off` with (short key, title); the `signed_list` macro in `factory_dashboard/templates/reports.html` draws it, for the whole factory's plates and for one project's own list. Carry the full key (`m["key"]`) too, since the short key alone doesn't open the page.
- The address is `/milestones/<full key>?project=<that milestone's project>`: the milestone's own project, not the page's `q`, because two projects can both have an M4.
- The key and the title together are one link, so it is easy to tap. The title keeps its colour; the key takes the link colour, `--accent`.
- Existing tests in `tests/factory_dashboard/test_reports.py` compare `signed_off` with (key, title) pairs, and `_signed_rows` reads the list's HTML: change them to the new shape, keeping what they check.

### Done when
- every signed-off line, for the whole factory and for one project, links to its card's page in its own project
- following a link of a project other than the page's opens that project's card, not a 404
- two projects with the same short key signed off in one week each link to their own card
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1352
gate_failures: []
tokens: 2787707
```

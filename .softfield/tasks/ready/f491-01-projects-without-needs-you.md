---
id: f491-01-projects-without-needs-you
milestone: f491-i-don-t-think-projects-needs
difficulty: 2
depends_on: []
agent: lead
files:
  - factory_dashboard/templates/projects.html
  - factory_dashboard/projects_page.py
  - factory_dashboard/stacks_routes.py
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_stacks_routes.py
tests:
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_stacks_routes.py
---

### Goal
The Projects page has no Needs you panel: the projects come right after Now.

### Context
Read D1 to D4 in `.softfield/cards/f491-i-don-t-think-projects-needs.md`. The picture is Proposed in `.softfield/cards/f491-mockup/projects.html`.
- The panel is `#projects-needs-you` in `factory_dashboard/templates/projects.html`; its comment at the top of the page names it too. `projects_page` in `factory_dashboard/projects_page.py` builds `for_you`, `needs_you` and `needs_you_count` for it alone.
- `ProjectCard.for_you` stays: the plates' "N for you", the setup stations and the Forget question read it.
- Only the panel read `needs_you` and `word_lower` of `AppRow` in `factory_dashboard/stacks_routes.py`, and `.needs li.app-broken` in `factory_dashboard/static/dashboard.css`. `BROKEN` and `.app-row.broken` stay.
- The Overview's own panel (`factory_dashboard/templates/_partials/needs_you.html`) doesn't change.
- In `tests/factory_dashboard/test_projects.py`, five tests pin the panel: the four from `test_a_crashed_project_adds_its_line_to_needs_you` to `test_running_or_stopped_adds_no_needs_you_line`, and `test_needs_you_still_lists_an_archived_project_s_items`. Replace them with the first Done when line's test. `test_the_forget_question_names_the_project_its_folder_and_how_to_bring_it_back` pins the old sentence.
- In `tests/factory_dashboard/test_stacks_routes.py`, four tests of a crashed app also read the panel through `_section`: drop those lines, keep what they say about the row, and remove `_section`.

### Done when
- `/projects` has no Needs you panel when a listed project has desk items and a crashed app, and an archived one has desk items
- a crashed app's plate still shows its reason, Logs and "Plant and ask the lead to fix it"
- the Forget question's first line is "It leaves every page: the Archived bay, its Planning and Board."
- nothing that only the panel used is left in the files above
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

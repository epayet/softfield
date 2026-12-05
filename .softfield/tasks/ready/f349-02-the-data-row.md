---
id: f349-02-the-data-row
milestone: f349-the-projects-page-should-show-each
difficulty: 4
depends_on: [f349-01-the-data-folder-facts]
files:
  - factory_dashboard/stacks_routes.py
  - factory_dashboard/templates/_partials/data_row.html
  - factory_dashboard/templates/projects.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_stacks_routes.py
  - tests/factory_dashboard/test_projects.py
---

### Goal
Each app plate on the Projects page has a Data row under its App row: the database a look reads, its size and why, the left-over files, and, opened, the folder, each file and the read file's tables with their rows.

### Context
The picture to build is Proposed in `.softfield/cards/f349-mockup/data-folder.html` (its four states). Read D2 to D5 in `.softfield/cards/f349-the-projects-page-should-show-each.md`.
- The facts come from `app_data` and `app_tables` in `runner/look.py` (`AppData`, `LookError`).
- Follow `AppRow`, `row_of`, `stack_of`, `plant_value`, `fix_text` and the `/projects/{name}/run` route in `factory_dashboard/stacks_routes.py`, and `factory_dashboard/templates/_partials/app_row.html`, which `projects.html` includes for `card.app`.
- The opened part comes from a new `GET /projects/{name}/data` partial, fetched by the `<details>` on its first open (`hx-trigger="toggle once"`); an unknown project or one without a stack answers 404.
- New shapes (the bay, the drums) join the Projects page's rules in `factory_dashboard/static/dashboard.css` with its tokens; ornament uses the ink, rules and hazard stripe only, and `--warn` appears only on the needs-naming row.

### Done when
- a project whose folder holds one database shows its name, size (KB or MB, one decimal) and "the only database"; one with `[run] db` says so; one whose code names the file says "named in <path>" and "+N left over"
- opening the row shows the folder, a drum per database file (the read one marked as the app's, the others "Left over · not read") with size and last write, and the read file's tables with their row counts; a failing read shows its one line instead
- several files and none named: the row has the warn edge, the refusal in plain words and "Plant and ask the lead to name it", which posts a `plant` request on that project whose text names the files, their sizes and last writes
- no folder or no database file: one line, "No database yet", nothing to open; a project without a stack has no Data row
- rendering `/projects` reads no database (only the route does)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

---
id: f447-14-bar-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 5
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-13-overview-and-planning-pages]
commands: [cp, sed -i]
files:
  - factory_dashboard/app.py
  - factory_dashboard/bar.py
  - factory_dashboard/web.py
  - factory_dashboard/projects.py
  - factory_dashboard/projects_page.py
  - factory_dashboard/overview_page.py
  - runner/cli.py
  - runner/look.py
  - AGENTS.md
  - .softfield/cards/f447-remove-the-imports-of-our-own.md
  - .softfield/developer.md
  - .softfield/project.toml
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_bar.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_projects_page.py
---

### Goal
The top bar and `render` live in `factory_dashboard/bar.py`, the Projects pages in `factory_dashboard/projects_page.py`, and `factory_dashboard/app.py` imports every page at its top, so no import of our own hides a cycle any more; every page shows the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-13's commit.
- From `factory_dashboard/projects.py` to `factory_dashboard/projects_page.py`: `router`, `def project_page`, `def projects_page`, `def project_cards`, `class ProjectCard` and what only they use, all that reads `factory_dashboard/stacks_routes.py` included, since that module draws pages.
- What stays in `factory_dashboard/projects.py`: `def setup_strip`, `class SetupStrip`, `def _setup_job`, `STATIONS` and what the bar needs. It imports the desk at the top.
- From `factory_dashboard/app.py` to `factory_dashboard/bar.py`: `class Status`, `def _clock`, `def _asked`, `def factory_wide_status`, `def factory_status`, `def top_bar`, `def render`, with `PAUSING`, `PICKING` and `IDLE`. `VERSION_POLL` and `def code_version`, which `render` reads, go to `factory_dashboard/web.py`.
- `def create_app` then imports the pages at the top of `factory_dashboard/app.py`: every page imports `render` from the bar, none from the app.
- D6: tests use the status on `app`: on `bar` now. `tests/factory_dashboard/test_base.py` patches `code_version`: the `/version` route and `render` call it through `web`. Tests patch `planning.desk`: `top_bar` and the Projects modules call it through `planning`. uvicorn's reloader imports the app by its module's name (`def serve`): it stays.
- Six imports go. The table keeps two lines, `runner/cli.py` and `runner/look.py`, 1 each, with their comments.
- Last: item 1 of `AGENTS.md` says in one sentence that a dashboard module that reads never imports one that draws a page (its name ends in `_page`); `.softfield/developer.md`'s worked example of a page names the page module and the reader; `## As built` in the card doc gives each new module's size and the table's total before and after.

### Done when
- `[checks.imports_in_functions]` in `.softfield/project.toml` holds `runner/cli.py` and `runner/look.py` only, 1 each
- no comment in `runner/` or `factory_dashboard/` says that a module "imports this module"
- no module of `factory_dashboard/` imports `factory_dashboard/app.py`
- no test is renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

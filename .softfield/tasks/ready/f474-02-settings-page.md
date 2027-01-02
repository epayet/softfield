---
id: f474-02-settings-page
milestone: f474-could-i-see-and-change-the
difficulty: 4
agent: lead
depends_on: [f474-01-save-settings-request]
files:
  - factory_dashboard/settings_page.py
  - factory_dashboard/templates/settings.html
  - factory_dashboard/app.py
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
  - runner/look.py
tests:
  - tests/runner/test_look.py
  - tests/factory_dashboard/test_settings_page.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_base.py
---

### Goal
A Settings page, last in the menu, shows this computer's settings and the picked project's in plain words, each part under the file it is in. Nothing changes from it yet.

### Context
The picture to build is Proposed in `.softfield/cards/f474-mockup/settings.html`, its lists and boxes drawn as plain values and its "Edit the whole file" buttons left out for now. Read D2, D6, D8 and D9 in `.softfield/cards/f474-could-i-see-and-change-the.md`.
- `settings.rows()` in `runner/settings.py` gives the groups, words, values and the line under each: write no setting's words in the template.
- `factory_dashboard/memory.py` is the page to follow: its router, `_repo`, and `render`. The page opens with `.page-plate`.
- `more_pages` in `factory_dashboard/templates/base.html` is the menu; `factory_dashboard/static/dashboard.css` gives each page a width and a step by its place (`data-i`). Settings takes the tenth place. `SUB_MENU` in `tests/factory_dashboard/test_app.py` lists the pages, and `tests/factory_dashboard/test_base.py` measures the menu.
- The owner copies the notification address from this page, so it is shown (ADR 69 item 4, as amended). Agents read pages with `softfield look page`: the element that holds the address carries `data-private`, and `_Text` in `runner/look.py` prints `(hidden)` for such an element.

### Done when
- `/settings` shows each group with every setting's words and value, under a heading that names this computer's file and says it is for every project
- each row has one value, and under it the line for that value, the one for nobody included
- a second heading names the picked project's file, says it is another file, in that project's repo, and shows it as text; each setting it replaces says so on this computer's row ("softfield uses its own: 20%")
- the notifications row says on or off and shows the whole address as text that can be selected and copied, from another device too
- `softfield look page /settings` prints `(hidden)` in place of the address, and every other row as the page has it
- a settings file that is missing or doesn't load shows the reason in place of the rows, and the page still opens; the same for a project whose file or folder can't be read
- Settings is last in the row and in the sub menu, and at every width the tests measure, nothing in the menu overlaps or moves between pages
- it looks as in the mock-up at 390 px and on a wide screen, dark and light, with nothing past the screen's edge
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

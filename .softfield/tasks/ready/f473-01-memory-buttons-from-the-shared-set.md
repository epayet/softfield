---
id: f473-01-memory-buttons-from-the-shared-set
milestone: f473-clean-ups-from-reviews-18
agent: developer
difficulty: 2
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/templates/memory.html
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
Edit, Save and Cancel on the Memory page's files wear the same button set as every other page.

### Context
D1 in `.softfield/cards/f473-clean-ups-from-reviews-18.md`.
- In `factory_dashboard/static/dashboard.css`, five rules start with `.mem-file .btn`: the plain one, `.go`, `.plain`, `.quiet` and `:disabled`. They all go. The shared `.btn`, `.btn.go`, `.btn.plain` and `.btn:disabled` rules in the same file then apply.
- The two `.mem-file .file-bar > .btn` rules stay: they place Edit beside "Read it".
- The shared set has no `quiet`. In `factory_dashboard/templates/memory.html`, Cancel's class becomes `btn plain`. Leave the `btn quiet` buttons of `factory_dashboard/templates/_partials/memory_line.html`: they sit outside `.mem-file` and don't change.
- Follow `def test_edit_opens_the_box_with_the_file_text_and_cancel_closes_it` in `tests/factory_dashboard/test_memory.py` to open the box, and `def token_colour` in `tests/factory_dashboard/conftest.py` for a token's colour.

### Done when
- no rule in `factory_dashboard/static/dashboard.css` starts with `.mem-file .btn`
- one new test measures what the browser draws, on one file of the page:
  - Edit has a solid edge in `--rule` and words in `--fg`; pressed, it reads "Editing" with a dashed edge and words in `--muted`
  - Save, once the text has changed, is filled with `--hazard` and has its cut corner (a `clip-path` that is a polygon); while off, it has a dashed `--muted` edge and no fill
  - Cancel has the same edge and words as Edit had
  - Edit, Save and Cancel are each at least 44 px high
- Edit still sits on the "Read it" line, to its right
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

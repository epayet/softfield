---
id: f359-01-edit-a-plant-again
milestone: f359-i-can-only-edit-ideas-i
agent: developer
difficulty: 2
files:
  - factory_dashboard/overview.py
  - factory_dashboard/coming.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_coming.py
---

### Goal
A plant waiting in Coming seeds can be edited again after a saved edit, its editor holding the latest words.

### Context
Read D1 to D4 in `.softfield/cards/f359-i-can-only-edit-ideas-i.md`, and the picture to build: `.softfield/cards/f359-mockup/edit-again.html` (Proposed). Then `Change` and `open_changes` in `factory_dashboard/overview.py`, `WaitingPlant` and `coming` in `factory_dashboard/coming.py`, and the `#desk-coming` section of `factory_dashboard/templates/planning.html`: today its `{% if item.change %}` branch draws a plain row that no longer opens. `tests/factory_dashboard/test_coming.py` shows how plant and change requests are added.
- `Change` gains the latest edit's text (`words.text` from the same `owners_words` read `open_changes` already does; "" for a cancel). A plant with an edit on its way puts that text, and the edit's title, into `WaitingPlant.text` and `title`, so the editor opens on the last saved words.
- In `planning.html`, a plant with an edit on its way (not a cancel) is drawn as the same `<details class="waiting-plant">` as an unchanged one, with the class `on-its-way-plant`, the words "changed · planting at the runner's next pick", a "Tap to edit again" tab, the editor and its Save and Cancel it, and the change's request status (`factory_dashboard/templates/_partials/request.html`) inside the box. A cancelled plant, and a change that came too late, keep today's closed row.
- Add the `.waiting-plant.on-its-way-plant` and `.again` rules to `dashboard.css` as the mock-up draws them, from the existing tokens only.

### Done when
- a plant with one edit on its way renders an openable row whose box holds the edit's words, not the plant's first words, with Save and Cancel it
- a plant with two edits on its way shows the later edit's title and words
- a plant with a cancel on its way still renders closed, struck through, with no Save
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 4480
gate_failures: ['stopped', 'task-tests']
tokens: 4327972
```

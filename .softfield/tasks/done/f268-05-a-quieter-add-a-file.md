---
id: f268-05-a-quieter-add-a-file
milestone: f268-having-the-ability-to-upload-files
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/_partials/add_file.html
  - factory_dashboard/templates/planning.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
"Add a file" becomes a small grey paperclip in the Plant box and in a thread's reply box, and the "Drop or paste a file here" strip shows only while a file is dragged over the box.

### Context
The picture to build: `.softfield/cards/f268-mockup/discreet.html` (Proposed); its `.clip` style and paperclip SVG can be used as they are, on the tokens of `factory_dashboard/static/dashboard.css`.

Today both templates write the same line: a `.btn.pic` button with `data-add-file`, then a hidden file input. Move that pair into the new `factory_dashboard/templates/_partials/add_file.html` and include it in both. `factory_dashboard/static/files.js` finds them by `data-add-file` and `input[type=file]` and already puts the class `dropping` on the form during a drag, so it needs no change.

In `tests/factory_dashboard/test_coming.py`, `test_six_files_and_the_buttons_fit_the_screen` expects the strip on a wide screen; in `tests/factory_dashboard/test_thread.py`, two tests expect the words "Add a file" in the reply box's text. Update them to the new behaviour.

### Done when
- both boxes show the paperclip with no words and no border: `aria-label` "Add a file", `title` "Add a file, or paste or drop one", at least 44 by 44 px, muted ink, the page's ink on hover and keyboard focus
- in the Plant box it sits at the right end of Fast lane's row; in the reply box (Add note too) it comes right after the send button
- with no file added, the tray takes no room at any width; while a file is dragged over the box it shows "Drop the file here" with a hazard dashed edge, and goes when the drag leaves
- once files are added, or one is refused, the tray shows as it does today
- the `.btn.pic` rules are gone from the style sheet
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1874
gate_failures: []
tokens: 3411075
```

---
id: f474-05-edit-the-whole-file
milestone: f474-could-i-see-and-change-the
difficulty: 4
agent: lead
depends_on: [f474-03-change-settings-on-the-page, f474-04-save-a-settings-file-whole]
files:
  - factory_dashboard/settings_page.py
  - factory_dashboard/templates/settings.html
  - factory_dashboard/templates/memory.html
  - factory_dashboard/static/file_editor.js
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_settings_page.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
On this computer, the Settings page has "Edit the whole file" for each of the two files, with the editor the Memory page has.

### Context
The picture to build is Proposed in `.softfield/cards/f474-mockup/settings.html`. Read D5, D6, D7, D9 and D10 in `.softfield/cards/f474-could-i-see-and-change-the.md`.
- The editor is `memoryFit` to `memorySent` in `factory_dashboard/templates/memory.html`, and `Editing` and `editing` in `factory_dashboard/memory.py`. Its script moves to `factory_dashboard/static/file_editor.js`, which both pages load; what only Memory needs (`memoryHold` for a kept line) stays there.
- The request is `save_settings_file` (f474-04). A refused one's stored text has its notification addresses hidden; `runner/settings.py` gives it back with the file's.

### Done when
- on this computer, each file has "Edit the whole file", opening a box with the file's text, its comments and the notification address; Save is off until it changes, and Cancel puts it back
- Save posts one `save_settings_file` for that file, the project's to the picked project; the text then shows as on its way, without a reload and after one
- a refused save shows its reason with the owner's text kept in the box, the file's address in it and never `(hidden)`, and Save again
- while either request for this computer's file is open, its lists, boxes and editor are all off; opening the editor with unsent changes in the lists asks to send or undo them first
- on another device there is no editor, and one line says the files change only on this computer
- `softfield look page /settings` still prints no notification address: this computer's text, in its box or on its way, is in an element with `data-private`
- Memory works as before: its tests pass, changed only where they name the script's place
- it looks as in the mock-up at 390 px and on a wide screen, dark and light
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

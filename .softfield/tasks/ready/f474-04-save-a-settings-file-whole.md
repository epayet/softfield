---
id: f474-04-save-a-settings-file-whole
milestone: f474-could-i-see-and-change-the
difficulty: 5
agent: lead
depends_on: [f474-01-save-settings-request]
files:
  - runner/settings.py
  - runner/requests.py
  - runner/switches.py
  - factory_dashboard/requests.py
  - factory_dashboard/queue.py
tests:
  - tests/runner/test_settings.py
  - tests/runner/test_requests.py
  - tests/factory_dashboard/test_requests.py
  - tests/factory_dashboard/test_queue.py
---

### Goal
The runner takes a `save_settings_file` request: this computer's settings file, or a project's, saved whole as text, and put back when it wouldn't load.

### Context
Read D4 to D7 in `.softfield/cards/f474-could-i-see-and-change-the.md`, and `.softfield/adr/69-the-settings-page-can-change-every-setting.md`.
- `save_settings` (f474-01) has the writing, the check and the return of the old bytes for this computer's file, the hiding of the address and the 403: use them, don't write them again.
- `_save_memory` and `_write_memory` in `runner/requests.py`, with `memory.fingerprint`, are the example for a file saved whole and a project's file committed alone on its main. `_COMMITS` in `runner/switches.py` makes a request wait for main: here only a project's does.
- `load_config`, `project_shots`, `project_run` and `PROJECT_TOML` are in `runner/config.py`. The metrics database files a project's history under its name.

### Done when
- saving a file's text unchanged leaves it byte for byte the same, its notification address included, and a new address in its place replaces it
- once a request is applied or refused, every notification address in its stored text, one commented out too, reads `(hidden)`, and nothing else differs; `runner/settings.py` gives a refused text back with the file's addresses in those places, in order
- this computer's file is saved with its permissions, through a link to the real file, and is never committed
- a project's file is saved and committed alone on that project's main, waits while the repo isn't on main, and is as it was when the commit fails
- each of these is refused with a plain reason and leaves the file's bytes unchanged: text that isn't TOML (the reason has the line), a file that wouldn't load, a blank text, a file changed since it was opened, another `[project] name` or `series`, an `ntfy` line that reads `(hidden)`, one commented out too, a subject that is neither `computer` nor the request's own project, a value not shaped as in D5
- no result or console line holds a notification address
- `POST /requests` answers 403 and stores nothing for this kind from another device
- the Queue page shows it on its way as "Settings file", linking to `/settings`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

# Working on Softfield's code

For anyone, with any agent or none. You don't need the factory to work here.

## Code
1. Keep rules as plain functions without side effects where practical: time and paths are parameters; git, SQLite, subprocesses and HTTP stay at the edges (`runner/session.py`, `runner/runs.py`, the `runner/*_job.py` modules, `runner/loop.py`, `runner/gitops.py`, `runner/metrics.py`, the dashboard's routes). A new job kind gets its own `runner/<kind>_job.py`; `runner/loop.py` only schedules. `runner/requests.py` reads and answers the owner's requests, and a kind with more than a small function goes to the module of what it changes. A dashboard module that reads never imports one that draws a page (it holds an `APIRouter`; one split from its reader ends in `_page`).
2. Type-hint everything. Code must pass ruff (lint + format) and mypy.
3. No third-party network calls, CDNs, fonts, analytics or trackers in the dashboard. Every asset is self-hosted (`factory_dashboard/static/vendor/`).
4. The dashboard writes only through `POST /requests` (ADR 18); the runner is git's one writer.

## Tests
5. **One test file per module:** `runner/<name>.py` → `tests/runner/test_<name>.py`, `factory_dashboard/<name>.py` → `tests/factory_dashboard/test_<name>.py`. A dashboard script, style sheet or template counts as a module too (`static/notify.js` → `test_notify.py`, `templates/base.html` → `test_base.py`). Add to the existing file; never create a second one. Tests use temporary git repos and databases, never the real ones. A file that is too big is split by what it does, along the edges in item 1, the new module named for its job with its own test file and no behaviour change; never a `_helpers`, `_utils`, `_2` or `_part` module, never comments deleted to fit. An import cycle is fixed by moving the shared code down to a module both can import, never by copying it or importing inside a function.
6. Write tests for what the task's "Done when" asks. They must fail without your change and pass with it.
7. Change an existing test only when the task changes that behaviour. Never skip, xfail or delete a test to make it pass.
8. A task is done when its `tests:` pass **and** the full suite still passes (`softfield check-all`).

## Reading further
How the factory works: `docs/how-it-works.md` and `docs/workflow.md`.

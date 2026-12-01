---
id: f317-02-test-app-uses-open-page
milestone: f317-simpler-tests-factory-dashboard-test-app
difficulty: 3
depends_on: [f317-01-open-page-in-conftest]
area: factory
tests_only: true
files:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_agents.py
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_agents.py
---

### Goal
`test_app.py` and `test_agents.py` open their pages with the conftest's `open_page` instead of writing the same `route` function in each test, about 400 lines fewer.

### Context
- `.softfield/cards/f317-simpler-tests-factory-dashboard-test-app.md`, Decisions D1, D3 and D4: which copies go and which stay.
- `open_page(page, client, path, *, origin=ORIGIN)` in `tests/factory_dashboard/conftest.py` does what each copy does: static files from disk, every other request answered by the client, then `page.goto`.
- A copy goes when its `route` only serves `/static/` from disk and the rest with `client.get(...)`: replace its `def route`, its `page.route(...)` and its `page.goto(...)` with one `open_page(page, client, "<the path it opened>")`. What the test does between `page.route` and `page.goto` (`page.clock.install()`, `page.emulate_media(...)`, `page.set_viewport_size(...)`) moves before the call, in the same order.
- In `test_app.py`, `_open_at(page, client, origin)` goes too: its callers set the viewport and call `open_page(page, client, "/", origin=LAN)` (or the origin they pass). In `test_agents.py`, the two copies on `LAN` (around lines 888 and 975) call `open_page(..., origin=LAN)`.
- A copy stays when its `route` answers some path its own way: it aborts `/live`, records the posts, answers 500 or 404 on purpose, or counts the loads (`_open_on_version_poll`).
- The copies answer every page with status 200; `open_page` passes the app's status on. If a test turns red only for that, keep its copy and add a one-line comment saying why.
- No test's assertions change.

### Done when
- `test_app.py` and `test_agents.py` hold no `route` function that only serves static files and `client.get`
- `_open_at` is gone from `test_app.py`
- the listed `tests:` pass with the same number of tests as before
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 4595
gate_failures: []
tokens: 4472832
```

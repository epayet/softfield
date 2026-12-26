# Milestone F317: Shared open_page helper for the dashboard's browser tests

> **State:** done · **Area:** factory · **Origin:** review · **From:** F291 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f317-simpler-tests-factory-dashboard-test-app-start`. Report: [`.softfield/reviews/f317-simpler-tests-factory-dashboard-test-app.md`](../reviews/f317-simpler-tests-factory-dashboard-test-app.md).
> Planted by the owner on 2026-11-28.

## Notes
Simpler: tests/factory_dashboard/test_app.py repeats the same eight-line `route` function in 47 Playwright tests; one shared `serve(page, client)` fixture in its conftest would save about 350 lines. From F291's review.

## What's there (2026-11-30)
- `tests/factory_dashboard/test_app.py` is 5,607 lines and holds 46 copies of the same `route` function (static files from disk, every other request answered by `client.get`), each followed by `page.route(f"{ORIGIN}/**", route)` and a `page.goto`.
- The shared helper already exists: `_open(page, client, path="/planning")` in `tests/factory_dashboard/test_planning.py` (line 416). It does the same and also forwards POSTs and status codes. Seven files import it from there (`test_app`, `test_board`, `test_coming`, `test_milestones`, `test_projects`, `test_proposal`, `test_thread`), some renamed `open_page`, one `open_planning_page`.
- `tests/factory_dashboard/test_agents.py` has two more copies, on the LAN address.
- The conftest already has a fixture called `serve` (a test client over the live rows), used across the suite: the name the note suggests is taken.

## Decisions
- **D1: one function, `open_page`, in `tests/factory_dashboard/conftest.py`,** beside `poll` and `watch_requests`: `open_page(page, client, path, *, origin=ORIGIN)`. A plain function, not a fixture: it takes the page and the client the test already has, as `poll` does. `path` has no default (every caller is edited anyway); `ORIGIN = "http://127.0.0.1:8765"` and `STATIC` move into the conftest with it. Its body is test_planning's `_open`, with `origin` in place of `ORIGIN`.
- **D2: it replaces `_open` in `test_planning.py`,** which is removed, and every import of it points at the conftest (f317-01). Builds on: test_planning's `_open`. Makes removable: that `_open`, the 46 copies in `test_app.py`, test_app's `_open_at`, and test_agents' two copies (f317-02).
- **D3: a copy that answers some path its own way stays.** Those that abort `/live`, record the posts, answer 500 or 404 on purpose, or count the loads (`_open_on_version_poll`) test exactly that; they keep their own `route`.
- **D4: no change to what any test checks.** The copies answer every page 200 whatever the app says, where `open_page` passes the app's status on. A test that turns red only for that keeps its copy, with a one-line comment saying why.

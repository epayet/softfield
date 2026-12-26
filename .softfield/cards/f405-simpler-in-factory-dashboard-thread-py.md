# Milestone F405: The thread page reuses the desk's open-star lookup

> **State:** done · **Area:** factory · **Origin:** review · **From:** F382 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f405-simpler-in-factory-dashboard-thread-py-start`. Report: [`.softfield/reviews/f405-simpler-in-factory-dashboard-thread-py.md`](../reviews/f405-simpler-in-factory-dashboard-thread-py.md).
> Planted by the owner on 2026-12-19.

## Notes
Simpler: in factory_dashboard/thread.py, thread_page's own query for the open star request repeats planning._open_star_requests; call that instead and drop about 7 lines. From F382's review.

## Plan
One developer ticket: `f405-01-thread-star-uses-the-desk-helper`.

### Decisions
- D1: `thread_page` calls `_open_star_requests(conn, project_id).get(thread.lower())` (`factory_dashboard/planning.py`); its own star SQL goes. Builds on the desk's function; adds no mechanism, removes one copy of the rule ("one rule, one place").
- D2: the newest open request is chosen by `created`, then `id`, on the thread as on the desk. Done on main by f333-07 (`963a1a77`, 2026-12-22), with its test, before f405-01 ran: f405-01 is now a refactor (`refactor: true`) that only removes the repeated SQL.
- D3: the archive query beside it stays (one theme; its two other copies in `board.py` and `proposal.py` ask different questions).

### What was found (2026-12-21)
- `factory_dashboard/thread.py` `thread_page`, block `# F333: the newest open star request for this thread`: `ORDER BY id DESC LIMIT 1`, exact `subject = ?`.
- `factory_dashboard/planning.py` `_open_star_requests`: all open star requests, `ORDER BY created DESC, id DESC`, keyed by lower-cased subject. The runner only accepts card short keys as a star's subject (`tests/runner/test_requests.py`), so `thread.lower()` finds the same rows.
- So the two pages disagree when an older `id` has the newer `created`: a real difference, not only a repeat. The new test pins it.
- `.softfield/tasks/ready/f333-07-fix-star-on-the-desk-tests.md` (tests only) asks for a thread test where `created` and `id` disagree and the newest `created` wins. On today's thread code that test fails, so f333-07 would be blocked unless f405-01 lands first or it reworks the test. Not edited here (another card's ticket).
- No mock-up: nothing on screen changes.

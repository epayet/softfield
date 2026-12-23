---
id: f405-01-thread-star-uses-the-desk-helper
milestone: f405-simpler-in-factory-dashboard-thread-py
difficulty: 1
depends_on: []
agent: developer
area: factory
files:
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread.py
---

## Goal
A card's thread page finds its open star request with the desk's own function, `_open_star_requests` in `factory_dashboard/planning.py`, instead of its own SQL, so both pages pick the same request: the newest by its `created` time.

## Context
- The repeat: in `thread_page` (`factory_dashboard/thread.py`), the block under the comment `# F333: the newest open star request for this thread` runs its own `SELECT value FROM owner_requests ... kind = 'star' ... ORDER BY id DESC LIMIT 1` and sets `asked_star` to the value or `None`.
- The function to call: `_open_star_requests(conn, project_id)` in `factory_dashboard/planning.py` returns a dict from a card's short key in lower case to `"on"` or `"off"`, newest by `created` then `id`. Replace the block with one line: `asked_star = _open_star_requests(conn, project_id).get(thread.lower())`, and add the name to the existing `from factory_dashboard.planning import (...)` list in `thread.py`.
- What changes on screen: nothing, except that when two open requests disagree, the one asked last (its `created`) wins on the thread as it already does on the desk. Today the thread picks the highest `id`, which the desk does not.
- Leave the archive query just below it as it is.
- Follow the star tests in `tests/factory_dashboard/test_thread.py` (section `# F333: starred threads on the thread head`, helper `_star` and `test_newest_open_star_request_wins_on_the_thread`).

## Done when
- `thread_page` holds no SQL for `kind = 'star'`; it calls `_open_star_requests`.
- A new test in `tests/factory_dashboard/test_thread.py`: two open star requests for `f6` where the one inserted first (lower `id`) has the later `created` time and says `"off"`, and the one inserted second has an earlier `created` and says `"on"`: the thread page shows `aria-pressed="false"` and `☆ Star</button>`. It fails on today's code, which picks the higher `id`.
- The existing F333 star tests in `tests/factory_dashboard/test_thread.py` pass unchanged.
- the listed `tests:` pass, and the new one fails without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: tests-fail-on-main)
attempts: 3
tokens: 724969
logs: .softfield/var/runs/20261223-162435/f405-01-thread-star-uses-the-desk-helper
```

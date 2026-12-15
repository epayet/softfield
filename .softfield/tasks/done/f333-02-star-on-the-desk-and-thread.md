---
id: f333-02-star-on-the-desk-and-thread
milestone: f333-i-would-like-to-star-or
difficulty: 4
depends_on:
  - f333-01-star-stored-and-first-in-line
files:
  - factory_dashboard/planning.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
The owner stars a planning thread from the desk or the thread's head, sees it starred at once, and finds starred threads first in To sign off and Your answers wanted.

## Context
- The picture to build: `.softfield/cards/f333-mockup/starred-threads.html` (Proposed).
- Read `.softfield/cards/f333-i-would-like-to-star-or.md`, D3 and D4.
- The request is `star` (subject the card's short key, value `on` or `off`), posted to `/requests` like the thread's Archive button in `factory_dashboard/templates/thread.html`; the stored value is `planner_threads.starred` (f333-01).
- The desk: `desk` and its groups in `factory_dashboard/planning.py`; the rows in `factory_dashboard/templates/planning.html` (`#desk`). A desk row is a link, so the star is a button beside it, not inside it.
- The Queue page's reply rows: `factory_dashboard/templates/queue.html`.
- New colours join the tokens at the top of `dashboard.css` first: `--star`, `--star-ink`, `--star-wash`, dark and light.

## Done when
- Each row of To sign off and Your answers wanted has a 44 px star button beside it, and the thread's head has one; pressing it posts `star` with the other value and shows the new state dashed at once, without a reload.
- The star a page shows is the newest open `star` request's value, else the stored one; an open request shows dashed.
- In each of those two groups, starred rows come first under a "★ Starred" rule, then "The rest", each part in today's order; with nothing starred the group reads as today.
- A starred row has the rose left edge, wash and "★ Starred" stamp; the Queue page's starred reply rows show a ★.
- Both look as in the mock-up on a phone (390 px) and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 10300
gate_failures: ['ruff', 'mypy']
tokens: 12366268
```

---
id: f381-02-skip-on-working-now
milestone: f381-i-want-the-ability-to-skip
difficulty: 3
depends_on:
  - f381-01-skip-stops-the-job
files:
  - factory_dashboard/queue.py
  - factory_dashboard/coming.py
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
The Queue page's Working now plate has a Skip button on the running job's row that sends the owner's `skip`, says what it does and what goes next, and shows the skip as asked at once.

## Context
- The picture to build: `.softfield/cards/f381-mockup/skip.html` (Proposed).
- Read `.softfield/cards/f381-i-want-the-ability-to-skip.md`, D5.
- The request is `skip` (subject the in-flight job's key: a ticket's id, or the job's kind and subject; no value), posted to `/requests` as the Pause sign in `factory_dashboard/templates/_partials/bar_status.html` does (f381-01 added the kind).
- The plate: `section.q-now` in `factory_dashboard/templates/queue.html` and `.q-now` in `dashboard.css`; its rows come from `working` in `factory_dashboard/queue.py`. The next line is the first line after it that can go.
- Open requests shown on the page: `pending` (the On its way bay) comes from `factory_dashboard/coming.py`; a skip shows on the row instead, never in that bay.
- The dashed on-its-way edge is `.way-row`'s in `dashboard.css`; new colours join the tokens at its top first.

## Done when
- The running row on Working now has a Skip button (44 px high at least) and the line "Stops it, keeps its work, and takes row N: <next line's id>", or "Stops it, keeps its work; nothing else can go, so it goes on" when nothing else can.
- Pressing it posts `skip` for that job and, without a reload, the row shows "Skipping…" with the dashed edge and the button goes; after a reload, an open `skip` for the job in flight shows the same.
- An open `skip` is not listed in On its way.
- No Skip button when nothing runs, or while the job waits for Claude (the held row).
- It looks as in the mock-up on a phone (390 px) and on a wide screen, dark and light.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 420
gate_failures: ['ruff', 'task-tests']
tokens: 25027
```

---
id: f343-01-row-at-work-on-the-queue
milestone: f343-the-queue-could-show-what-s
difficulty: 4
depends_on: []
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
On the queue page, the row being worked on right now keeps its place and gets a "Working now" tag in the colour of who works on it.

## Context
- The picture to build: `.softfield/cards/f343-mockup/working-now-row.html` (Proposed, the queue page and "other states").
- Read `.softfield/cards/f343-the-queue-could-show-what-s.md`, D1 to D4.
- The rows: `build` and `Row` in `factory_dashboard/queue.py`; the template `factory_dashboard/templates/queue.html` (macro `row`).
- The live jobs: `running_jobs` and `Running.live` in `factory_dashboard/overview.py`; the words: `attempt_words` there and `on_for_delta` in `factory_dashboard/machine.py`, as `factory_status` in `factory_dashboard/app.py` uses them for the top bar.
- The example to follow: the board's card at work, `Work` in `factory_dashboard/board.py` and the `.at-work` rules in `factory_dashboard/static/dashboard.css` (F209). Reuse `board.Work` for `Row.at_work`; no new type.
- `queue.live_jobs(conn, projects, now)` is new here; f343-02 calls it from `overview._queue_plan`, so keep that name and signature.

## Done when
- With a live ticket job, the first row of its project whose subject is that ticket shows "Working now · N min" (with "attempt 1 of 3" for a developer) before its id, a 6 px edge and a wash: `--opus` for the lead, `--dev` for a developer.
- With a live ticketless job (a planner on F343, subject `f343#2050`), the first job row of that kind and card is lit, and says "the lead" instead of "a job".
- A job whose run waits for Claude's limit shows the hollow, unlit "Waits for Claude until HH:MM" tag.
- A job that is not live, or no matching row, lights nothing; only one row per job; every other row is as today.
- The lamp breathes only without reduced motion; it looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 8585
gate_failures: ['ruff', 'task-tests']
tokens: 14196328
```

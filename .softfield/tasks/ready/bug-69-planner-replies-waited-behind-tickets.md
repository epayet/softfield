---
id: bug-69-planner-replies-waited-behind-tickets
milestone: bugs
difficulty: 6
depends_on: []
files:
  - runner/loop.py
  - runner/dispatch.py
tests:
  - tests/runner/test_loop.py
agent: lead
area: factory
---

## Goal
A queued planner reply goes before every ticket, as `dispatch.plan` orders it: find why softfield's replies waited about a day while tickets and reviews ran, and fix it.

## Context
- The facts, from the metrics database (2–3 Dec 2026): `work_queue` planner rows 1146–1148 (F298, F340, F341, created 2 Dec 08:19, no `not_before`) and 1164–1167 (F342–F345, created 3 Dec 00:04) had no `started_job` while softfield's runs 1482–1524 started ten tickets and five reviews (jobs 3174–3194). travel-companion's row 1143 (m14) waited the same, from 2 Dec 08:21. The first planner jobs started at 07:23 (job 3195) and 07:30 (3198), minutes after the owner sent a project order (request at 07:23:59, applied 07:26) and a board reorder.
- The order: `plan` and `pick` in `runner/dispatch.py` put `PLANNING` rows after the fast lane and before every ticket; the turns: `run_projects` and `work_queue` in `runner/loop.py`.
- The runs' logs are under `.softfield/var/runs/`; the dry run (`softfield run --dry-run`) shows the plan as the runner sees it.
- Look first at whether a run's turn re-reads the queue between its picks, and at the fast lane (F123 went in at 00:04).

## Done when
- The cause is named in the commit message, with the run and job that show it.
- A test reproduces it (a queued planner row and a ready ticket in the state that held it) and fails without the fix: the planner row is picked first.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

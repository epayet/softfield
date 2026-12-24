---
id: f420-01-a-stopped-job-is-no-attempt
milestone: f420-now-that-that-we-can-safely
difficulty: 3
depends_on: []
files:
  - runner/metrics.py
  - runner/session.py
  - runner/rating_store.py
  - runner/developer_job.py
  - factory_dashboard/queries.py
  - factory_dashboard/line.py
tests:
  - tests/runner/test_rating_store.py
  - tests/runner/test_developer_job.py
  - tests/factory_dashboard/test_queries.py
agent: lead
area: factory
---

### Goal
A job the owner stopped (Skip, Run this now) never counts as a failed attempt, and the attempt that goes on keeps its number.

### Context
- Read `.softfield/cards/f420-now-that-that-we-can-safely.md`: D6 and "What happens today".
- `COUNTED` in `runner/rating_store.py` is the SQL test the ratings and the planner's scores (`runner/planner_job.py`) share. Its comment says a skipped job isn't an attempt; its list of notes leaves "skipped by you" out.
- The same idea is written three more times: `NOT_ATTEMPTS`, `_ticket_owner` and the first-attempt loop in `factory_dashboard/queries.py`, and `_stopped_short` in `factory_dashboard/line.py`.
- `put_away_skipped` in `runner/session.py` writes the note `SKIPPED_BY_YOU` with outcome `failed`. An attempt that had finished gets its gates run again and the note "skipped by you; its gates ran again": that one is an attempt.
- `_develop` in `runner/developer_job.py` numbers a job's row with `next_number`, which counts jobs, so a stopped attempt 1 goes on as attempt 2 on the pages and in the scores (`j.attempt = 1`).
- Ticket f420-02 adds the note "paused by you": put both in the list now.

### Done when
- one list in `runner/` names the notes of jobs that stopped short (parked, interrupted, refused, transient, skipped by you, paused by you), and the four places above read it
- a ticket whose first job was "skipped by you" and whose second passed is rated as merged at the first attempt, with one game for that agent
- the planner's "first attempt" score counts that second job as the first attempt, and doesn't count the stopped one
- a job noted "skipped by you; its gates ran again" is still counted
- the dashboard's failed-attempt counts leave a stopped job out
- a local attempt stopped by a skip goes on, in the same run, with a job row of the same attempt number; its log doesn't overwrite the stopped one's
- a refused attempt that reruns on another agent, and an ordinary second attempt, are numbered as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

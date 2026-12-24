---
id: f324-03-requests-read-once
milestone: f324-the-planning-page-for-softfield-is
agent: lead
difficulty: 4
depends_on: [f324-02-one-desk-one-poll, f324-05-card-pages-one-desk, f228-03-indexes-and-measure]
files:
  - factory_dashboard/planning.py
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/thread_since.py
  - runner/requests.py
  - runner/metrics.py
  - tests/factory_dashboard/test_planning.py
  - tests/runner/test_metrics.py
  - .softfield/cards/f324-the-planning-page-for-softfield-is.md
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/runner/test_metrics.py
  - tests/runner/test_requests.py
---

### Goal
The Planning page reads the owner's requests once per request instead of once per thread, and a thread's latest message is found by an index.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` ("What happens today", "Measured before", D4, D5).
- `factory_dashboard/planning.py`: `_listed`, `_put_aside` and `_closing` each read every `owner_requests` row of the project and parse `created` for each thread. Read them once per page with their times parsed once, and hand them down as an optional argument (read as today when missing). `desk`, `archived` and `set_aside` are the three places that start it; `planning()` may build the rows once for all three.
- The desk has two more such reads: `get_blocked_info` in `factory_dashboard/planning.py`, once per blocked ticket, and `_since` in `factory_dashboard/thread_proposals.py`, once or more per ripe card (`_since_the_review` → `card_since_review` in `factory_dashboard/thread_since.py` → `_proposals` and `_reply_proposals`). Hand them the same optional rows.
- `runner/requests.py`, `_latest`: take the same optional rows; its runner callers (`_rejected` and others) pass nothing and behave as today.
- `runner/metrics.py`: append the next step to `MIGRATIONS`, an index on `planner_messages (thread_id)`. Follow the step f228-03 added for its shape; `tests/runner/test_metrics.py` asserts the number of migrations.
- Test by counting: one GET of `/planning` on a database with several threads, blocked tickets and reviewed ripe cards reads `owner_requests` a fixed number of times, whatever the number of each (count with `conn.set_trace_callback`).
- `_open_proposals` (which `_live_context` in `factory_dashboard/overview.py` calls once per project) goes through `_listed` too, so it gains the same: check that `/live` reads `owner_requests` a fixed number of times per project.

### Done when
- `owner_requests` is read a fixed number of times per Planning page, not once per thread, blocked ticket or ripe card, and the desk, Archived and Set aside show the same items as before
- a database at the previous version migrates, has the index, and its rows are unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

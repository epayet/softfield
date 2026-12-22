---
id: f59-11-new-report-on-the-desk
milestone: f59-periodic-review-of-the-factory
difficulty: 5
depends_on: []
agent: lead
files:
  - runner/planner_job.py
  - runner/notify.py
  - runner/requests.py
  - tests/runner/test_report.py
  - tests/runner/test_notify.py
  - tests/runner/test_requests.py
tests:
  - tests/runner/test_report.py
  - tests/runner/test_notify.py
  - tests/runner/test_requests.py
---

### Goal
A weekly report that lands opens an item on the owner's desk and sends the phone's notification; a new `read_report` request closes it (F59 D8, as changed by D14).

### Context
- `_commit_report` in `runner/planner_job.py` commits the report on main. Right after that commit, open an owner item with `metrics.upsert_owner_item`: kind `report`, subject the week's Monday (`2026-12-07`), on the job's project, text "A weekly report is in: the week of 7 Dec". A failed job, or one that wrote nothing, opens none.
- The notification comes as other items' do (`notify.item_message`, ADR 31): add `report` to `_KINDS` in `runner/notify.py` with the words "A weekly report is in", opening `/reports/<monday>` rather than a thread or the Overview. It names no number and no text of the report (ADR 31 item 1).
- `runner/requests.py`: a new kind `READ_REPORT = "read_report"`, subject the Monday, no value; it resolves the open `report` item of that subject with `metrics.resolve_owner_item`. Refused, with a reason, for a subject that is not a date; a week with no open item is done with nothing to do. Follow `_dismiss` for the shape.
- Test-first: write the failing tests before the code.

### Done when
- after a report job that committed its file, one open `report` item for that Monday exists and one notification was sent, opening `/reports/<monday>`
- a failed report job opens no item and sends nothing
- a `read_report` request for that Monday resolves the item; one for `not-a-date` is refused with its reason
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

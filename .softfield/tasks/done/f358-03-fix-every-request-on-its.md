---
id: f358-03-fix-every-request-on-its
milestone: f358-the-queue-page-has-a-couple
area: factory
difficulty: 3
depends_on: []
files:
- factory_dashboard/queue.py
tests:
- tests/factory_dashboard/test_queue.py
finding: f355-the-queue-page-put-jobs-go-C3411-1
---

### Goal
Fix a checkpoint finding on f358-01-every-request-on-its-way: pending does not implement all D2 request words, flags, and subject formats

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f358-01-every-request-on-its-way.md`. What it found is under Finding:
- f355-the-queue-page-put-jobs-go-C3411-1, blocking: in `factory_dashboard/queue.py`, line 461.

### Finding
f355-the-queue-page-put-jobs-go-C3411-1: pending does not implement all D2 request words, flags, and subject formats
> It breaks the ticket's Done requirement for table-accurate Pending rows. A plant produces `Plant · ` without the owner's title/text and does not set `joins=False` for `ask: false`; `send_back` and `reject` pass `<thread>/<proposal>` into `short_key`, which can crash instead of using the card/proposal parts; `new_project` labels the existing project rather than the owner's new project name; and `archive` cannot say "Bring back" for `value="off"`. These contradict the D2 wording and fields that `pending` must return.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 939
gate_failures: []
tokens: 2048116
```

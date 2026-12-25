---
id: f339-02-floor-and-card-read-the-plan
milestone: f339-simpler-once-every-factory-has-a
difficulty: 5
depends_on: [f339-01-queue-panel-plan-only]
area: factory
agent: lead
commands: [rm .softfield/tasks/later/bug-23-queued-jobs-say-paused-by-you.md, rm .softfield/tasks/later/bug-24-a-queued-look-shows-its-message.md, rm .softfield/tasks/later/bug-42-queue-count-and-next-agree.md, rm .softfield/tasks/later/bug-47-planning-row-tests-read-their-row.md]
files:
  - factory_dashboard/line.py
  - factory_dashboard/card.py
  - factory_dashboard/queries.py
tests:
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_queries.py
---

### Goal
The floor's crates and a card page's ticket list take their order from the runner's stored plan, so the dashboard orders no ticket itself and `queries.run_order` goes.

### Context
Read `.softfield/cards/f339-simpler-once-every-factory-has-a.md` (D2, D5) and `metrics.latest_queue_plan` in `runner/metrics.py` (each line has `project`, `kind`, `subject`, `group`, `waits`).
- The floor: `factory_dashboard/line.py` around line 788 builds the crates from `queries.run_order` per project, reviews from `_due_reviews`. Keep the same crates and markup; order them, and take their `waits`, from the plan's lines (`project` + `subject`). A ready ticket the plan doesn't list yet goes after the listed ones, by ticket number.
- The card page: `ticket_rows` in `factory_dashboard/card.py` sorts ready tickets by `run_order`: use the plan's place and `waits` instead, same rule for an unlisted one.
- Then delete `run_order` and `in_run_order` from `factory_dashboard/queries.py` and their tests in `tests/factory_dashboard/test_queries.py`; `runner.tasks.run_order` stays.
- Remove the four set-aside bug tickets named in `commands:`: each fixes code f339-01 deleted (the pre-plan panel, `queued_jobs`).

### Done when
- with a stored plan listing f-b before f-a, the floor draws f-b's crate first and the card page lists f-b above f-a
- a ticket the plan says "waiting on x" shows that wait on its crate and its card row
- a ready ticket the plan doesn't list comes after the listed ones on both
- `grep -rn "run_order" factory_dashboard/` finds nothing
- bug-23, bug-24, bug-42 and bug-47 are gone from `.softfield/tasks/later/`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

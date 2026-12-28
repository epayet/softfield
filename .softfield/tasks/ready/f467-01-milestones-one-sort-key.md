---
id: f467-01-milestones-one-sort-key
milestone: f467-clean-ups-from-reviews-16
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
`milestone_rows` groups and orders its rows with one sort key, instead of three lists of keys, three sort functions and a pass over every row per group.

### Context
D1 in `.softfield/cards/f467-clean-ups-from-reviews-16.md`. All in `def milestone_rows` in `factory_dashboard/milestones.py`.
- **What goes:** `in_progress_keys`, `not_started_keys` and `done_keys` with the loop that fills them, the three functions `_ip_key`, `_ns_key` and `_done_key`, and the three lists sorted and added at the end.
- **What comes:** one inner function that gives a row's place, starting with its group's number (0, 1 or 2), and one `sorted` over all the rows. The function still returns two lists (F296 D7), the done rows and the others: split the sorted rows by status `done`.
- **The groups, asked in this order:** status `done` is done (2), even with jobs; else a milestone with a job is in progress (0); else not started (1), whatever its status says.
- **Inside a group, as today:** in progress by latest job, newest first; not started by the queue's place, then `_natural` of the key; done by end date, newest first, those with no end date last. Each ends on the key.
- The three groups' keys hold different types after the number. That is safe, as two groups never share a number; type the function's return as `tuple[Any, ...]`.
- **The queries, the `MilestoneRow`s built and the function's arguments stay as they are.**

### Done when
- `milestone_rows` calls `sorted` once, and each row's group is worked out in one place
- a new test pins a case nothing covers: a milestone with a ticket and status "in progress" but no job is listed in the second list, after those with a job
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

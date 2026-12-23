---
id: f414-01-starred-reply-first-in-every-project
milestone: f414-i-m-not-sure-planting-on
agent: lead
difficulty: 4
depends_on: []
area: factory
files:
  - runner/loop.py
  - runner/dispatch.py
tests:
  - tests/runner/test_loop.py
---

### Goal
A starred thread's reply goes before the unstarred replies of every project, not only its own, and the Queue page lists it there.

### Context
- Read Today and D1–D3 in `.softfield/cards/f414-i-m-not-sure-planting-on.md`.
- `project_round` in `runner/loop.py` runs the passes: every project's fast lane, then one queued job by project order, then tickets. The starred pass goes between the first two, and is skipped while the owner pauses, as the lane's is.
- `work_queue` in `runner/loop.py` filters its rows for `lane_only`; `starred_only` filters them the same way, with `is_starred` from `runner/dispatch.py` and `_starred(s)`, and takes no ticket.
- `factory_plan` in `runner/loop.py` must list the order the round takes: its inner `place` sorts the projects' lines, and `_project_plan` already reads the project's starred threads.
- The row's words come from `WHY_HERE` in `runner/dispatch.py`, through `plan_line` in `_project_plan`.
- The round's tests in `tests/runner/test_loop.py` use stub turns with named arguments: they need the new one.

### Done when
- with an unstarred reply queued in the first project and a starred one in the second, `project_round` with real turns runs the starred one first, then the unstarred one
- fast-lane work in any project still goes before a starred reply
- starred replies in two projects go in the owner's project order
- a starred reply that waits (its `not_before` is ahead) holds nothing: the other project's reply goes
- a starred reply the owner skipped lets the other project's reply go first, once
- while the owner pauses, no starred reply runs; a project's own pause still lets its starred reply go, as its other replies do
- `factory_plan` lists and picks in that same order, and a starred planning row's reason is "starred: goes before your other replies; only the fast lane goes first"; an unstarred one's is unchanged
- the docstrings of `project_round`, `work_queue` and `factory_plan`, and the head of `runner/dispatch.py`, say the new order
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

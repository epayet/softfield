---
id: f380-01-lane-plant-goes-first
milestone: f380-i-want-to-be-able-to-6
agent: lead
difficulty: 5
depends_on: [f333-01-star-stored-and-first-in-line]
area: factory
files:
  - runner/planner.py
  - runner/requests.py
  - runner/planner_job.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_requests.py
  - tests/runner/test_planner_job.py
---

### Goal
A fast-lane plant (asked or built) stars its thread at planting; built, once its plan is approved on its own it goes first on the board in the fast lane; asked, its desk item says Approve first puts it there.

### Context
- Read `.softfield/adr/62-plant-and-build-in-the-fast-lane.md` and D2–D4 in `.softfield/cards/f380-i-want-to-be-able-to-6.md`.
- The build path to follow: `_plant`, `_approve_plan` and `_built` in `runner/requests.py`; `builds` in `runner/planner.py`; the `build` branch after the reply in `runner/planner_job.py` (it queues `approve_plan` with `planner.BUILD`, or holds via `build_hold`).
- Going first is F224's: `_approve_plan` with the value `FIRST` and `_goes_first`.
- The star is f333-01's: set `planner_threads.starred` the way its `star` request does.

### Done when
- a `plant` value with `build: true, lane: true` queues the `plan_message` with both in its words, and the card's thread is starred
- a value with `ask: true, lane: true` queues the `plan_message` with `lane` in its words and stars the thread; the lead's reply puts the usual "your answers are wanted" item on the desk, which adds that it was planted for the fast lane and Approve first puts it there; nothing is approved on its own
- `lane: true` with neither `ask` nor `build` plants a seed as today; the result line says the lane was left out
- a lane plant's reply that isn't held queues `approve_plan` with `build-first`; approving it merges the plan, marks the header `**Fast lane:** yes`, puts the card first in `.softfield/order.txt`, and the thread's runner line starts with `BUILT` and says it went in the fast lane
- a plain build plant is approved as today, last on the board
- a held lane plan's desk item says it was planted for the fast lane and Approve first puts it there
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

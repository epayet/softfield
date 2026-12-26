---
id: f357-05-move-the-idea-request-kinds
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 2
depends_on: [f357-01-turn-down-request]
agent: lead
refactor: true
files:
  - runner/planner.py
  - runner/requests.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
---

### Goal
Move the names of the two requests that answer a review's idea down to `runner/planner.py`, so `runner/review_job.py` can import them at its top. A move only: nothing behaves differently.

### Context
Read D7 in `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md`.
- `PLANT`, `TURN_DOWN` and `TURNED_DOWN` are defined in `runner/requests.py`, which imports the loop and, through it, `runner/review_job.py`. `runner/planner.py` imports none of them.
- Follow `PLAN_MESSAGE` and `APPROVE_PLAN`: defined in `runner/planner.py`, and named again in `runner/requests.py` as `PLAN_MESSAGE = planner.PLAN_MESSAGE`. The dashboard and the tests keep importing the three from `runner/requests.py`, unchanged.
- `runner/planner.py` also writes `"plant"` out by hand once, in the list it returns for a seed's requests: use `PLANT` there.
- Move no function, and don't touch `runner/review_job.py`: f357-03 does.

### Done when
- `PLANT`, `TURN_DOWN` and `TURNED_DOWN` have their values in `runner/planner.py` only, and `runner/requests.py` takes them from there
- no import is added in either file, at the top or inside a function
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

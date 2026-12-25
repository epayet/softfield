---
id: f357-01-turn-down-request
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 3
agent: lead
files:
  - runner/requests.py
  - factory_dashboard/requests.py
  - factory_dashboard/sheet.py
  - tests/runner/test_requests.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/runner/test_requests.py
  - tests/factory_dashboard/test_sheet.py
---

### Goal
The owner can turn down a review's idea: a `turn_down` request the runner records, and an idea state "turned down" that the plate can read.

### Context
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Done when, D1, D2, D5). Write the tests first.
- Request kinds live beside `PLANT` and `REJECT` in `runner/requests.py`, dispatched in the `if kind == …` chain near `DISMISS`; the dashboard accepts only the kinds in `KINDS` of `factory_dashboard/requests.py`.
- `turn_down` changes no file, so it stays out of `_COMMITS`. Keep the handler short: `runner/requests.py` is on the `over_limit` list of `.softfield/project.toml`.
- `review_ideas` and `_update_idea_state` in `factory_dashboard/sheet.py` decide an idea's state from its latest `plant` request today; make it the latest of the idea's `plant` and `turn_down` requests (by request id), with `Idea.said` the `why`.

### Done when
- a `turn_down` with subject `f343/2` and value `{"text": "…", "why": "not another gate"}` is done with result `turned down`; a value that isn't a JSON object with a string `text` is refused with a reason; a `why` over 500 characters is cut, not refused
- `review_ideas` gives that idea state `"turned down"` and `said` `"not another gate"`; an open `turn_down` gives `"on its way"`; a `plant` from the same idea sent after the turn-down wins, and a turn-down after a refused plant wins
- an idea with no request stays `"plant"`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

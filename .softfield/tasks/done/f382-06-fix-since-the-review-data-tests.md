---
id: f382-06-fix-since-the-review-data-tests
milestone: f382-on-a-planning-signoff-page-if
agent: lead
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_planning.py
finding: f180-how-does-one-mould-their-taste-C3768-3
tests_only: true
---

### Goal
Fix a checkpoint finding on f382-03-fix-since-the-review-data's tests: Since-review tests construct proposals instead of exercising real thread loading

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f382-03-fix-since-the-review-data.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3768-3, should-fix: in `tests/factory_dashboard/test_thread.py`, line 3132.

### Finding
f180-how-does-one-mould-their-taste-C3768-3: Since-review tests construct proposals instead of exercising real thread loading
> The test supplies hand-built `Proposal` objects with explicit message IDs and never checks `_proposals` against planner database rows. It does not prove the production page loads proposals from each lead reply, or that drafts before the review and answer-only replies remain answer-only.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

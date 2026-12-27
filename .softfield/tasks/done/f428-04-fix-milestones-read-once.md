---
id: f428-04-fix-milestones-read-once
milestone: f428-clean-ups-from-reviews-5
difficulty: 2
depends_on: []
files:
- factory_dashboard/milestones.py
tests:
- tests/factory_dashboard/test_milestones.py
finding: f428-clean-ups-from-reviews-5-C4724-1
---

### Goal
Fix a checkpoint finding on f428-02-milestones-read-once: Milestone trend rows ignore the canonical milestone title

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f428-02-milestones-read-once.md`. What it found is under Finding:
- f428-clean-ups-from-reviews-5-C4724-1, should-fix: in `factory_dashboard/milestones.py`, line 122.

### Finding
f428-clean-ups-from-reviews-5-C4724-1: Milestone trend rows ignore the canonical milestone title
> For a trend whose key has a milestones row, the code uses r.title instead of the title read from the milestones query. This can change the title cell from the project row. The ticket requires the list to keep the same milestone cells; Done when says the list shows the same cells. The implementation also copies row columns into a tuple in milestones_db at line 80, instead of keeping milestone rows by key without a column-copying dictionary.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1236
gate_failures: []
tokens: 2254485
```

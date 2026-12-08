---
id: f368-03-fix-planted-to-build-on
milestone: f368-show-planted-to-build-on-the
area: factory
difficulty: 2
depends_on: []
files:
- factory_dashboard/board.py
tests:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_milestones.py
finding: f368-show-planted-to-build-on-the-P3514-1
---

### Goal
Fix a checkpoint finding on f368-01-planted-to-build-on-the-card-page: built_cards neither normalizes keys nor excludes bugs

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f368-01-planted-to-build-on-the-card-page.md`. What it found is under Finding:
- f368-show-planted-to-build-on-the-P3514-1, blocking: in `factory_dashboard/board.py`, line 422.

### Finding
f368-show-planted-to-build-on-the-P3514-1: built_cards neither normalizes keys nor excludes bugs
> D1 requires a set of short card keys, lower case, and says bugs are never marked. The function returns raw thread keys, including bug-02-stale, and does not lower or shorten them.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 653
gate_failures: []
tokens: 384149
```

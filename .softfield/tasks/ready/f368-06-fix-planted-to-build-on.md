---
id: f368-06-fix-planted-to-build-on
milestone: f368-show-planted-to-build-on-the
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- factory_dashboard/board.py
tests:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_milestones.py
- tests/factory_dashboard/test_card.py
finding: f368-show-planted-to-build-on-the-C3518-1
---

### Goal
Fix a checkpoint finding on f368-03-fix-planted-to-build-on: Built-card normalization and bug exclusion break for mixed-case and standing bug keys

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f368-03-fix-planted-to-build-on.md`. What it found is under Finding:
- f368-show-planted-to-build-on-the-C3518-1, blocking: in `factory_dashboard/board.py`, line 434.

### Finding
f368-show-planted-to-build-on-the-C3518-1: Built-card normalization and bug exclusion break for mixed-case and standing bug keys
> The implementation checks `card.startswith("bug-")` before lowercasing and calls `short_key(card)` before lowercasing. Mixed-case or full-card keys such as `F23-Factory-Line` raise instead of normalizing to `f23`, while mixed-case bugs or the `bugs` standing key are not reliably excluded. This breaks D1: "Bugs are never marked" and the requirement that keys be short and lower case.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

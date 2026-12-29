---
id: f440-25-fix-board-says-it-once
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
- factory_dashboard/templates/board.html
tests:
- tests/factory_dashboard/test_board.py
finding: f440-let-s-find-opportunities-to-reduce-C4973-1
---

### Goal
Fix a checkpoint finding on f440-12-board-says-it-once: Harvested cards lose ticket progress

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-12-board-says-it-once.md`. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4973-1, should-fix: in `factory_dashboard/templates/board.html`, line 47.

### Finding
f440-let-s-find-opportunities-to-reduce-C4973-1: Harvested cards lose ticket progress
> The template excludes every harvested card when rendering `c.total`, because of `c.stage != "harvested"`. This breaks the Done rule: "every card with tickets keeps its progress bar and its count as today"; an empty bar and `0 of 2 tickets` must still render.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 993
gate_failures: []
tokens: 1542166
```

---
id: f440-27-fix-overview-one-line-each
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
- factory_dashboard/static/dashboard.css
tests:
- tests/factory_dashboard/test_overview.py
finding: f440-let-s-find-opportunities-to-reduce-C4973-3
---

### Goal
Fix a checkpoint finding on f440-13-overview-one-line-each: Worked and early rows still break one-line goals

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-13-overview-one-line-each.md`. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4973-3, blocking: in `factory_dashboard/static/dashboard.css`, line 357.

### Finding
f440-let-s-find-opportunities-to-reduce-C4973-3: Worked and early rows still break one-line goals
> `.belt li.at-work .goal` deliberately removes ellipsis and lets the goal wrap, violating "the goal is one line, cut with an ellipsis" and the 300-versus-60-character fixed-height rule. The goal also has no explicit second-column grid placement. Separately, `queue.html` uses `elif r.card` after `r.early_for`, so an early ticket loses its card name even though Done requires both the wait reason and card/project on the first line.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 994
gate_failures: []
tokens: 2093328
```

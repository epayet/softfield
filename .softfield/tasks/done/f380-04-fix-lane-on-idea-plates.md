---
id: f380-04-fix-lane-on-idea-plates
milestone: f380-i-want-to-be-able-to-6
area: factory
difficulty: 3
depends_on: []
files:
- factory_dashboard/templates/_partials/idea.html
tests:
- tests/factory_dashboard/test_thread.py
finding: f380-i-want-to-be-able-to-6-C4130-1
---

### Goal
Fix a checkpoint finding on f380-03-lane-on-idea-plates: Lane buttons lack the required striped marker

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f380-03-lane-on-idea-plates.md`. What it found is under Finding:
- f380-i-want-to-be-able-to-6-C4130-1, should-fix: in `factory_dashboard/templates/_partials/idea.html`, line 31.

### Finding
f380-i-want-to-be-able-to-6-C4130-1: Lane buttons lack the required striped marker
> The Done requirement says lane Ask/Build buttons are drawn as `.btn.first` “with the lane stripe.” The loop creates those buttons without any `<i>`, and `ideaLane` only changes their class/text, so CSS `.btn.first i` has no element to stripe.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 443
gate_failures: []
tokens: 257922
```

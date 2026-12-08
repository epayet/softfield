---
id: f360-02-fix-start-answers-in-place
milestone: f360-i-created-a-new-project-and
difficulty: 3
depends_on: []
files:
- factory_dashboard/static/projects.js
tests:
- tests/factory_dashboard/test_projects.py
finding: f360-i-created-a-new-project-and-P3459-1
---

### Goal
Fix a checkpoint finding on f360-01-start-answers-in-place: Done handling does not identify or finish the new start correctly

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f360-01-start-answers-in-place.md`. What it found is under Finding:
- f360-i-created-a-new-project-and-P3459-1, blocking: in `factory_dashboard/static/projects.js`, line 85.

### Finding
f360-i-created-a-new-project-and-P3459-1: Done handling does not identify or finish the new start correctly
> Goal: redraw the order and settle/refuse the slip from the new project; Done when: distinguish success and refusal and reset the form. The handler uses any li.proj-asked instead of recording pre-press data-key values, so a pre-existing dashed project or an actual refusal is misclassified. It also has no form variable in scope, hides the success slip, and does not replace the slipped request line structurally; factory_dashboard/templates/projects.html likewise keeps #start-sent outside the template/drawn slip, so hx-swap innerHTML removes the slip. This breaks success, refusal, form reset, and the result slip. Card: “on htmx:afterSwap ... redraw ... find the new li.proj whose data-key wasn't in the list before the press” and “D3 ... no new li.proj appears ... Not started ... form enabled with words kept.”

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 6158
gate_failures: ['ruff']
tokens: 6846385
```

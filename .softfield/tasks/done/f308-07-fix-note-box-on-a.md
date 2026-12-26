---
id: f308-07-fix-note-box-on-a
milestone: f308-when-an-adr-is-being-sent
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- factory_dashboard/static/dashboard.css
tests:
- tests/factory_dashboard/test_proposal.py
finding: f294-this-was-a-suggestion-card-is-C3065-1
---

### Goal
Fix a checkpoint finding on f308-06-fix-note-box-on-a-phone: Opened note box can remain in the phone button row instead of taking its own row.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f308-06-fix-note-box-on-a-phone.md`. What it found is under Finding:
- f294-this-was-a-suggestion-card-is-C3065-1, blocking: in `factory_dashboard/static/dashboard.css`, line 985.

### Finding
f294-this-was-a-suggestion-card-is-C3065-1: Opened note box can remain in the phone button row instead of taking its own row.
> The phone .action-buttons flex row has no flex-wrap rule for an opened note box, and overflow is hidden, so the 100%-basis .comment-box.note-open can be squeezed beside the buttons rather than laid out on a separate full-width row. This breaks the ticket's Done when: "Tapping Note… opens the box on its own row" and the 390 px phone layout requirement.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```

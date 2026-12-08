---
id: f359-02-edit-a-message-again
milestone: f359-i-can-only-edit-ideas-i
agent: developer
difficulty: 1
depends_on: [f359-01-edit-a-plant-again]
files:
  - factory_dashboard/templates/thread.html
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
A message waiting on a planning thread keeps its Edit button after a saved edit, so it can be edited again until the runner takes it.

### Context
Read D1 to D4 in `.softfield/cards/f359-i-can-only-edit-ideas-i.md` and the mock-up's legend in `.softfield/cards/f359-mockup/edit-again.html`. In `factory_dashboard/templates/thread.html`, the `draw` macro shows the Edit, Save and Cancel it buttons only when `msg.waiting and not msg.change`; `factory_dashboard/thread.py` already gives an edited message its latest text (`msg.text`). `tests/factory_dashboard/test_thread.py` shows how a waiting message and its change are added.
- Show the editor and its buttons when `msg.waiting` and the message has no change or an edit (not a cancel) on its way; keep the "changed · the runner picks it up at its next pick" line and the change's request status above them.
- A message with a cancel on its way stays as today: struck through, no buttons.

### Done when
- a waiting message with an edit on its way shows Edit, its box holding the edited text, and Cancel it
- a waiting message with a cancel on its way shows no Edit and no Cancel it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1167
gate_failures: []
tokens: 1910994
```

---
id: f326-01-one-plantable-condition
milestone: f326-simpler-factory-dashboard-templates-partials-idea
difficulty: 1
depends_on: []
files:
  - factory_dashboard/templates/_partials/idea.html
tests:
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
The idea plate decides "can still be planted" in one place: its if/elif/else uses the `plantable` it already sets, instead of spelling the same condition again.

## Context
- Read `.softfield/cards/f326-simpler-factory-dashboard-templates-partials-idea.md`, D1 and D2.
- The plate: `factory_dashboard/templates/_partials/idea.html`. Line 6 sets `plantable`; the chain below it tests `idea.state == "planted" and idea.card`, then `"on its way"`, then everything else.
- Reorder the chain to `{% if plantable %}` (today's else branch, unchanged), `{% elif idea.state == "on its way" %}`, `{% else %}` (the planted link). Leave the tag's "your words" span where it is.
- This changes no behaviour: change no test, and add none.

## Done when
- `factory_dashboard/templates/_partials/idea.html` tests the plantable condition once (in its `set`), and the if/elif/else reads `plantable`
- a planted plate, an on-its-way plate, a refused plate and a plantable plate render as they do today
- `tests/factory_dashboard/test_thread.py` passes unchanged
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 681
gate_failures: []
tokens: 491470
```

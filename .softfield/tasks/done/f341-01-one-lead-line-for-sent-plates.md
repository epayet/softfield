---
id: f341-01-one-lead-line-for-sent-plates
milestone: f341-simpler-factory-dashboard-templates-partials-idea-2
difficulty: 1
depends_on: []
files:
  - factory_dashboard/templates/_partials/idea.html
tests:
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
The idea plate draws the lead's line for a sent plate that can no longer be planted (on its way, or planted) once, instead of once in each of those two branches.

## Context
- Read `.softfield/cards/f341-simpler-factory-dashboard-templates-partials-idea-2.md`, D1 and D2.
- The plate: `factory_dashboard/templates/_partials/idea.html`. The `{% elif idea.state == "on its way" %}` branch and the `{% else %}` (planted) branch each start with the same `{% if idea.sent %}<span class="lead-words">{{ lead_line }}</span>{% endif %}`.
- Remove both, and put one `{% if idea.sent and not plantable %}<span class="lead-words">{{ lead_line }}</span>{% endif %}` just before `{% if plantable %}`. Leave the plantable branch's own `lead-words` span (with `data-editing` and "Put them back") as it is.
- This changes no behaviour: change no test, and add none.

## Done when
- `factory_dashboard/templates/_partials/idea.html` has one `lead-words` span outside the plantable branch, before the if/elif/else, and none inside the on-its-way or planted branches
- a planted, an on-its-way, a refused and a plantable plate, with and without the owner's words, render as they do today, the lead's line once and in the same place
- `tests/factory_dashboard/test_thread.py` passes unchanged
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 343
gate_failures: []
tokens: 154030
```

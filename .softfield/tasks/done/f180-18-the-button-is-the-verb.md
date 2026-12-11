---
id: f180-18-the-button-is-the-verb
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/_partials/memory_line.html
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
A memory plate's main button names what it will do: Remember, Forget or Change, instead of Keep.

### Context
The picture is the Proposed of `.softfield/cards/f180-mockup/suggestion-actions.html`, the three plates under Waiting for you. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D14.
- The plate is `factory_dashboard/templates/_partials/memory_line.html`. It gets `memory`, whose `verb` is `remember`, `forget` or `change`. Today its first button says "Keep", or "Keep again" after a refusal.
- Only the label changes. The button posts the same `hx-vals` as today (`vals_keep`, built by `memory_vals` in `factory_dashboard/milestones.py`), and Drop stays as it is.

### Done when
- a Remember plate's main button reads "Remember", a Forget's "Forget" and a Change's "Change"
- after a refusal they read "Remember again", "Forget again" and "Change again"
- each still posts the same request as before (assert the parsed `hx-vals`), and no plate says "Keep"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2679
gate_failures: []
tokens: 3865104
```
